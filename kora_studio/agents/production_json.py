"""3.7.0 → 3.7.1 — produzione da JSON esterno: KORA come motore, non come autore.

Quando il Reel arriva da ChatGPT (`kora-reel/1` o `/2`) KORA non deve più:
rigenerare il concept, rifare lo storyboard, cambiare materiali, testi, durata o CTA.
Deve validare, riconoscere i materiali, montare, fare l'audio, renderizzare,
controllare e esportare. Esattamente questo fa questo modulo.

Ordine (come richiesto):
    JSON → validazione → materiali → preflight → timeline → audio → render → QC → MP4

Il preflight ferma la produzione **prima** del montaggio: un Reel che non può
uscire bene non deve consumare dieci minuti di CPU per fallire alla fine.
"""

from __future__ import annotations

import copy
import json
import os
import shutil
from pathlib import Path
from typing import Any, Optional

from kora_studio.agents import render_state as _render_state
from kora_studio.agents import sonic_signature, voiceover_auto
from kora_studio.agents.audio_qc import verifica_audio
from kora_studio.agents.reel_qc import FAIL, NOT_TESTED, PASS, WARNING, qc_reel
from kora_studio.config import EXPORTS_DIR
from kora_studio.media_tools import find_ffmpeg


def _esito(nome: str, esito: str, dettaglio: str, *, bloccante: bool = False) -> dict[str, Any]:
    return {"controllo": nome, "esito": esito, "dettaglio": dettaglio, "bloccante": bloccante}



# --------------------------------------------------------------------------- #
# 3.7.1 — pezzi nuovi: firma sonora, voce automatica, audio delle clip,
#          intro/outro, sorgenti per la misura del contrasto.
# --------------------------------------------------------------------------- #
def _client_cartesia(director: Any) -> tuple[Any, str]:
    """L'unico adapter Cartesia, costruito con la chiave già in cassaforte."""
    from kora_studio.agents import cartesia_tts

    chiave = ""
    try:
        chiave = (director.providers.get_decrypted_key("cartesia_api") or "").strip()
    except Exception:
        chiave = ""
    chiave = chiave or (os.environ.get("CARTESIA_API_KEY") or "").strip()
    pronto, motivo = cartesia_tts.disponibile(chiave)
    if not pronto:
        return None, motivo
    return cartesia_tts._client(chiave), motivo


def _voce_del_progetto(reel_spec: dict[str, Any], proj: dict[str, Any]) -> str:
    # 3.7.5 — la voce è una decisione persistente (`preferences.voce`), con il
    # profilo del progetto come ripiego: il `reel_spec` non decide più.
    from kora_studio.agents import preferenze as _preferenze

    preferenze = proj.get("preferences") or {}
    dichiarata = preferenze.get("voce")
    profilo = str(
        (dichiarata.get("profilo") if isinstance(dichiarata, dict) else dichiarata)
        or proj.get("voice_id")
        or "brando"
    ).strip().lower()
    if not profilo or len(profilo) > 24:
        return "brando"
    return profilo


def _voice_id_profilo(profilo: str) -> str:
    """Voice ID del profilo: passa dall'unica risoluzione dell'applicazione.

    3.7.2 — niente `except` che restituisce `""`: se la risoluzione fallisce,
    il preflight deve dirlo, non fingere che il profilo non abbia voce.
    """
    from kora_studio.agents import cartesia_tts

    return str(cartesia_tts.voce_per_profilo(profilo) or "").strip()


def _sorgenti_testo(scenes: list[Any], vault: Any) -> dict[int, dict[str, Any]]:
    """Per ogni scena: il file che sta sotto al testo (per misurare la luminanza).

    3.7.4.3 — la definizione vive in `preferenze`: il percorso di produzione da
    interfaccia e questo devono vedere la stessa sorgente, altrimenti il
    contrasto viene misurato su due fotogrammi diversi.
    """
    from kora_studio.agents import preferenze as _preferenze

    return _preferenze.sorgenti_testo(scenes, vault)


def _asset_con_audio(percorso: Path) -> Optional[bool]:
    """True/False se la clip ha una traccia audio; None se non è verificabile."""
    try:
        from kora_studio.media_tools import probe_media

        flussi = (probe_media(Path(percorso)) or {}).get("streams") or []
    except Exception:
        return None
    if not flussi:
        return None
    return any(f.get("codec_type") == "audio" for f in flussi)


def _clip_audio(scenes: list[Any], vault: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Cue dell'audio originale delle clip + l'elenco di quelle senza traccia."""
    cues: list[dict[str, Any]] = []
    senza_traccia: list[dict[str, Any]] = []
    for scena in scenes:
        if not getattr(scena, "original_audio", False):
            continue
        asset_id = getattr(scena, "selected_asset_id", None)
        asset = {}
        if asset_id:
            try:
                asset = vault.get_asset(asset_id) or {}
            except Exception:
                asset = {}
        percorso = asset.get("original_path") or asset.get("working_path")
        if not percorso or not Path(str(percorso)).is_file():
            senza_traccia.append({"scena": scena.scene_number, "motivo": "file assente"})
            continue
        ha_audio = _asset_con_audio(Path(str(percorso)))
        if ha_audio is False:
            # la clip non ha traccia audio: si dichiara, non si blocca il progetto
            senza_traccia.append({"scena": scena.scene_number, "motivo": "la clip non ha traccia audio"})
            continue
        cues.append(
            {
                "scene_number": scena.scene_number,
                "file_path": str(percorso),
                "start_sec": round(float(scena.start_sec), 3),
                "duration_sec": round(
                    max(0.05, float(scena.duration_sec) - float(scena.trim_in_sec or 0.0)), 3
                )
                if float(scena.trim_in_sec or 0.0) < float(scena.duration_sec)
                else round(float(scena.duration_sec), 3),
                "trim_in_sec": float(scena.trim_in_sec or 0.0),
                "gain": float(scena.original_audio_volume or 0.35),
            }
        )
    return cues, senza_traccia


def _scene_identita(
    descrizione: dict[str, Any],
    *,
    numero: int,
    is_outro: bool,
    vault: Any,
    fps: int,
) -> Optional[Any]:
    """Una scena di intro/outro costruita dal JSON: logo originale o materiale dichiarato."""
    from kora_studio.db.models import StoryboardScene

    tipo = str((descrizione or {}).get("tipo") or "nessuna").lower()
    if tipo in ("", "nessuna", "none"):
        return None
    durata = float((descrizione or {}).get("durata_secondi") or 0.0)
    if durata <= 0:
        return None
    materiale = str((descrizione or {}).get("materiale") or "").strip()
    asset: dict[str, Any] = {}
    if materiale:
        try:
            for candidato in vault.list_assets() if hasattr(vault, "list_assets") else []:
                if str(candidato.get("filename") or "").lower() == materiale.lower():
                    asset = candidato
                    break
        except Exception:
            asset = {}
    if not asset:
        try:
            asset = vault.get_logo_asset() or {}
        except Exception:
            asset = {}
    if not asset:
        return None
    testo = str((descrizione or {}).get("testo") or "").strip()
    testi = (
        [{"testo": testo, "inizio": 0.0, "fine": round(durata, 3), "posizione": "center"}]
        if testo
        else []
    )
    frame = max(1, int(round(durata * fps)))
    return StoryboardScene(
        scene_number=numero,
        start_frame=0,
        end_frame=frame,
        duration_frames=frame,
        start_sec=0.0,
        end_sec=round(frame / fps, 3),
        duration_sec=round(frame / fps, 3),
        narrative_goal=("chiusura" if is_outro else "apertura") + " dichiarata nel JSON",
        voiceover_enabled=False,
        is_outro=is_outro,
        asset_mode="outro" if is_outro else "original",
        selected_asset_id=asset.get("id"),
        camera_motion="none",
        transition="none",
        screen_texts=testi,
        scene_uid=os.urandom(8).hex(),
    )


def _opzioni_outro(reel_spec: dict[str, Any], proj: dict[str, Any]) -> dict[str, Any]:
    """Testi e dissolvenza della chiusura: una sola definizione (3.7.3, C6)."""
    return _render_state.opzioni_outro(reel_spec, proj)


def _ha_intro(scenes: list[Any]) -> bool:
    for scena in scenes:
        if bool(getattr(scena, "is_outro", False)):
            continue
        if str(getattr(scena, "asset_mode", "") or "").lower() == "intro":
            return True
        if str(getattr(scena, "narrative_goal", "") or "").lower().startswith("apertura"):
            return True
    return False


def _ha_outro(scenes: list[Any]) -> bool:
    return any(bool(getattr(scena, "is_outro", False)) for scena in scenes)


def _copia(scena: Any) -> Any:
    """Una copia della scena: la numerazione è un fatto della timeline, non della scena.

    3.7.3 (C3) — prima `_componi_timeline` riscriveva `scene_number` e i tempi
    **sugli oggetti ricevuti**: chi li aveva in mano (l'editor, l'anteprima, il
    salvataggio) vedeva i numeri cambiati senza saperlo.
    """
    try:
        return copy.copy(scena)
    except Exception:
        return scena


def _componi_timeline(
    scenes: list[Any], intro: dict[str, Any], outro: dict[str, Any], *, vault: Any, fps: int
) -> tuple[list[Any], dict[str, Any]]:
    """Intro e outro entrano nella timeline **solo se non ci sono già**.

    3.7.3 (C3) — il JSON è la sorgente *iniziale*: dopo l'import la timeline del
    progetto è la verità. Prima ogni render ricostruiva intro/outro dal file,
    aggiungendo una seconda chiusura accanto a quella (eventualmente modificata)
    del progetto. Una modifica dell'utente spariva, e la durata tornava quella
    del JSON.
    """
    apertura_dal_json = _scene_identita(intro, numero=0, is_outro=False, vault=vault, fps=fps)
    chiusura_dal_json = _scene_identita(outro, numero=0, is_outro=True, vault=vault, fps=fps)
    intro_presente = _ha_intro(scenes)
    outro_presente = _ha_outro(scenes)
    apertura = None if intro_presente else apertura_dal_json
    chiusura = None if outro_presente else chiusura_dal_json

    elenco = ([apertura] if apertura else []) + [_copia(scena) for scena in scenes] + (
        [chiusura] if chiusura else []
    )
    cursore = 0.0
    for indice, scena in enumerate(elenco, start=1):
        scena.scene_number = indice
        scena.start_sec = round(cursore, 3)
        scena.end_sec = round(cursore + float(scena.duration_sec), 3)
        cursore = scena.end_sec
    return elenco, {
        "intro_montata": bool(apertura),
        "outro_montata": bool(chiusura),
        "intro_dal_json": bool(apertura),
        "outro_dal_json": bool(chiusura),
        "intro_dalla_timeline": intro_presente,
        "outro_dalla_timeline": outro_presente,
        "json_ignorato": [
            etichetta
            for etichetta, ricostruita, presente in (
                ("intro", bool(apertura_dal_json), intro_presente),
                ("outro", bool(chiusura_dal_json), outro_presente),
            )
            if ricostruita and presente
        ],
        "scene_totali": len(elenco),
        "durata_sec": round(cursore, 3),
    }


def preflight(
    project: dict[str, Any],
    scenes: list[Any],
    *,
    vault: Any,
    project_dir: Path,
    voiceover_path: Optional[Path] = None,
    clip_durations: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Tutto ciò che deve essere vero PRIMA del render.

    `clip_durations` è una cache per non riaprire le clip a ogni chiamata.
    """
    prefs = project.get("preferences") or {}
    reel_spec = prefs.get("reel_spec") or {}
    senza_audio = bool(prefs.get("senza_audio"))
    voiceover_abilitato = bool(prefs.get("voiceover_abilitato", not prefs.get("senza_voce")))
    controlli: list[dict[str, Any]] = []

    controlli.append(
        _esito(
            "Storyboard",
            PASS if scenes else FAIL,
            f"{len(scenes)} scene" if scenes else "Nessuna scena nel progetto",
            bloccante=True,
        )
    )

    if not find_ffmpeg():
        controlli.append(_esito("FFmpeg", FAIL, "FFmpeg non trovato: il montaggio non è possibile", bloccante=True))

    # --- materiali ---------------------------------------------------------- #
    mancanti: list[str] = []
    fuori_vault: list[str] = []
    for scena in scenes:
        asset_id = getattr(scena, "selected_asset_id", None)
        if not asset_id:
            mancanti.append(f"scena {scena.scene_number}: nessun materiale abbinato")
            continue
        try:
            asset = vault.get_asset(asset_id)
        except Exception:
            asset = None
        if not asset:
            fuori_vault.append(f"scena {scena.scene_number}: asset {asset_id} non nel Vault")
            continue
        percorso = asset.get("original_path") or asset.get("working_path")
        if not percorso or not Path(percorso).is_file():
            fuori_vault.append(f"scena {scena.scene_number}: file assente ({percorso})")
    if mancanti or fuori_vault:
        controlli.append(
            _esito(
                "Materiali",
                FAIL,
                "; ".join(mancanti + fuori_vault)[:400],
                bloccante=True,
            )
        )
    else:
        controlli.append(_esito("Materiali", PASS, f"{len(scenes)} scene con file presenti su disco"))

    # --- durata ------------------------------------------------------------- #
    durata = round(sum(float(getattr(s, "duration_sec", 0) or 0) for s in scenes), 3)
    dichiarata = float((reel_spec or {}).get("durata_secondi") or 0.0)
    if dichiarata and abs(durata - dichiarata) > 0.35:
        controlli.append(
            _esito("Durata", WARNING, f"montaggio {durata} s contro {dichiarata} s nel JSON")
        )
    else:
        controlli.append(_esito("Durata", PASS, f"{durata} s"))

    # --- testi -------------------------------------------------------------- #
    testi = [t for s in scenes for t in (getattr(s, "screen_texts", None) or [])]
    if testi:
        fuori_scena = [
            t
            for s in scenes
            for t in (getattr(s, "screen_texts", None) or [])
            if float(t.get("fine") or 0) > float(s.duration_sec) + 0.01
        ]
        controlli.append(
            _esito(
                "Testi a schermo",
                WARNING if fuori_scena else PASS,
                f"{len(testi)} testi" + (f", {len(fuori_scena)} oltre la scena" if fuori_scena else ""),
            )
        )
    else:
        controlli.append(_esito("Testi a schermo", PASS, "nessun testo richiesto"))

    # --- trim dentro la clip -------------------------------------------------- #
    # 3.7.2 — un trim oltre la fine della clip (4–8 s su 5,26 s) non è un
    # dettaglio: il montaggio ripete o congela l'ultimo fotogramma e la misura
    # del contrasto campiona istanti che nel reel non esistono. Meglio dirlo.
    fuori_clip: list[str] = []
    for scena in scenes:
        asset_id = getattr(scena, "selected_asset_id", None)
        if not asset_id:
            continue
        try:
            asset = vault.get_asset(asset_id) or {}
        except Exception:
            continue
        percorso = Path(str(asset.get("original_path") or asset.get("working_path") or ""))
        if not percorso.is_file() or percorso.suffix.lower() not in (".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi"):
            continue
        durata_clip = clip_durations.get(str(percorso)) if clip_durations is not None else None
        if durata_clip is None:
            try:
                from kora_studio.media_tools import probe_media

                dati_clip = probe_media(percorso) or {}
                valore = dati_clip.get("duration_sec") or dati_clip.get("duration")
                durata_clip = float(valore) if valore else None
            except Exception:
                durata_clip = None
            if clip_durations is not None:
                clip_durations[str(percorso)] = durata_clip
        if not durata_clip:
            continue
        trim_out = float(getattr(scena, "trim_in_sec", 0) or 0.0) + float(scena.duration_sec or 0)
        if trim_out > durata_clip + 0.05:
            fuori_clip.append(
                f"scena {scena.scene_number}: servono {round(trim_out, 2)} s ma la clip ne ha {round(durata_clip, 2)}"
            )
    if fuori_clip:
        controlli.append(
            _esito(
                "Trim dentro la clip",
                WARNING,
                "; ".join(fuori_clip)[:300] + " — il montaggio ripete o congela l'ultimo fotogramma",
            )
        )
    else:
        controlli.append(_esito("Trim dentro la clip", PASS, "ogni scena sta nella durata del suo materiale"))

    # --- audio -------------------------------------------------------------- #
    ha_voce = bool(voiceover_path and Path(voiceover_path).is_file())
    musica = (reel_spec or {}).get("musica") or {}
    profilo = _voce_del_progetto(reel_spec, project)
    voice_id = _voice_id_profilo(profilo)
    if senza_audio:
        controlli.append(_esito("Audio", PASS, "Reel dichiaratamente muto (senza_audio)"))
    else:
        if voiceover_abilitato and not ha_voce:
            if voice_id:
                controlli.append(
                    _esito(
                        "Voiceover",
                        PASS,
                        f"assente ma generabile: profilo «{profilo}» con Voice ID configurato "
                        "(Cartesia, alla produzione)",
                    )
                )
            else:
                controlli.append(
                    _esito(
                        "Voiceover",
                        FAIL,
                        f"voiceover richiesto dal JSON ma nessun file audio e nessun Voice ID per "
                        f"il profilo «{profilo}»: configuralo in Motori → Cartesia oppure disattiva il voiceover",
                        bloccante=True,
                    )
                )
        elif ha_voce:
            verifica = verifica_audio(Path(voiceover_path))
            controlli.append(
                _esito(
                    "Voiceover",
                    PASS if verifica["stato"] == "ok" else WARNING,
                    verifica["messaggio"] or str(voiceover_path),
                )
            )
        else:
            controlli.append(_esito("Voiceover", PASS, "disattivato: nessuna chiamata TTS"))
        controlli.append(
            _esito(
                "Musica",
                PASS if musica.get("brano") else WARNING,
                f"richiesta: {musica.get('brano') or 'nessuna'}",
            )
        )

    # --- identità ----------------------------------------------------------- #
    try:
        logo = vault.get_logo_asset()
    except Exception:
        logo = None
    controlli.append(
        _esito(
            "Logo KORA",
            PASS if logo else WARNING,
            (logo or {}).get("original_path", "logo originale non trovato nel Vault"),
        )
    )

    # --- audio originale delle clip ---------------------------------------- #
    clip_cues, senza_traccia = _clip_audio(scenes, vault)
    richieste_clip = [s for s in scenes if getattr(s, "original_audio", False)]
    if richieste_clip:
        dettaglio = f"{len(clip_cues)} clip nel mix"
        if senza_traccia:
            dettaglio += "; " + ", ".join(
                f"scena {v['scena']}: {v['motivo']}" for v in senza_traccia
            )
        controlli.append(
            _esito("Audio delle clip", PASS if clip_cues else WARNING, dettaglio)
        )

    # --- firma sonora ------------------------------------------------------- #
    # 3.7.5.2 — la stessa decisione della pipeline e del Mixer: prima il preflight
    # leggeva il reel_spec e poteva dire «firma ok» mentre il render la saltava.
    from kora_studio.agents import firma as _firma

    decisione_firma = _firma.decisione(project)
    if decisione_firma.get("abilitata") and decisione_firma.get("montabile"):
        firma_asset = decisione_firma.get("firma") or {}
        controlli.append(
            _esito(
                "Firma sonora",
                PASS,
                "asset approvato in libreria "
                f"({firma_asset.get('durata_sec')} s): sarà riusato, nessuna chiamata "
                f"(stato: {decisione_firma.get('stato')}, origine: {decisione_firma.get('origine')})",
            )
        )
    elif decisione_firma.get("abilitata"):
        controlli.append(
            _esito(
                "Firma sonora",
                WARNING,
                "la firma è richiesta ma non è montabile: "
                + str((decisione_firma.get("coerenza") or {}).get("note") or decisione_firma.get("motivo")),
            )
        )
    else:
        controlli.append(
            _esito(
                "Firma sonora",
                PASS,
                "non montata: "
                + str(decisione_firma.get("motivo"))
                + f" (stato: {decisione_firma.get('stato')}, origine: {decisione_firma.get('origine')})",
            )
        )

    bloccanti = [c for c in controlli if c["esito"] == FAIL and c["bloccante"]]
    return {

        "ok": not bloccanti,
        "controlli": controlli,
        "blocchi": [{"controllo": c["controllo"], "dettaglio": c["dettaglio"]} for c in bloccanti],
        "durata_scene_sec": durata,
        "testi_richiesti": len(testi),
        "senza_audio": senza_audio,
        "voiceover_abilitato": voiceover_abilitato,
        "profilo_voce": profilo,
    }


def produci_da_json(
    director: Any,
    project_id: str,
    *,
    include_subtitles: bool = False,
    voiceover_path: Optional[Path] = None,
    job_id: Optional[str] = None,
    forza_firma: bool = False,
) -> dict[str, Any]:
    """Pipeline completa in modalità «motore di produzione» (nessun agente creativo).

    3.7.1 aggiunge quattro cose che nella 3.7.0 mancavano o erano promesse e non
    mantenute: voiceover generato quando il JSON lo chiede, firma sonora montata
    anche senza voce narrante, audio originale delle clip nel mix, intro/outro
    realmente in timeline.
    """
    proj = director.get_project(project_id)
    if not proj:
        raise KeyError(f"Progetto {project_id} non trovato")
    _, scenes = director._project_scenes(project_id)
    project_dir = director.project_dir_for(project_id)
    project_dir.mkdir(parents=True, exist_ok=True)
    prefs = proj.get("preferences") or {}
    reel_spec = prefs.get("reel_spec") or {}
    fps = int(proj.get("fps") or 25)
    senza_audio = bool(prefs.get("senza_audio"))
    voiceover_abilitato = bool(prefs.get("voiceover_abilitato", not prefs.get("senza_voce")))
    profilo = _voce_del_progetto(reel_spec, proj)

    risultato: dict[str, Any] = {"ok": False, "project_id": project_id}

    # --- 1. timeline: intro/outro dichiarate entrano davvero ------------------ #
    scenes, timeline = _componi_timeline(
        scenes, prefs.get("intro") or {}, prefs.get("outro") or {}, vault=director.vault, fps=fps
    )
    durata_totale = timeline["durata_sec"]

    # --- 2. voiceover: file esistente oppure generato ------------------------ #
    if voiceover_path is None:
        candidato = project_dir / "voiceover.mp3"
        voiceover_path = candidato if candidato.is_file() else None
        if voiceover_path is None:
            composto = project_dir / "voce" / "voiceover.wav"
            voiceover_path = composto if composto.is_file() else None

    client, motivo_motore = (None, "")
    if not senza_audio:
        client, motivo_motore = _client_cartesia(director)

    vo_info: dict[str, Any] = {"richiesto": voiceover_abilitato, "file": str(voiceover_path or ""),
                               "generato": False, "chiamate_api": 0}
    if not senza_audio and voiceover_abilitato and not (voiceover_path and Path(voiceover_path).is_file()):
        if client is None:
            vo_info["motivo"] = motivo_motore
        else:
            genera = voiceover_auto.genera_voiceover(
                scenes,
                client=client,
                voice_id=_voice_id_profilo(profilo),
                cartella=project_dir / "voce",
                profilo=profilo,
            )
            vo_info.update(
                {
                    "generato": bool(genera.get("ok")),
                    "chiamate_api": genera.get("chiamate_api", 0),
                    "motivo": genera.get("motivo", ""),
                    "segmenti": genera.get("segmenti", []),
                    "estensione": voiceover_auto.proponi_estensione(
                        genera.get("segmenti", []), durata_totale
                    ),
                }
            )
            if genera.get("ok"):
                voiceover_path = Path(genera["file"])
            else:
                vo_info["errore"] = genera.get("motivo")
    elif senza_audio:
        vo_info["motivo"] = "Reel dichiaratamente muto: nessuna sintesi"
    elif not voiceover_abilitato:
        vo_info["motivo"] = "voiceover narrativo disattivato: nessuna chiamata di narrazione"

    # --- preflight ---------------------------------------------------------- #
    esito_pre = preflight(
        proj, scenes, vault=director.vault, project_dir=project_dir, voiceover_path=voiceover_path
    )
    risultato["preflight"] = esito_pre
    risultato["timeline"] = timeline
    if not esito_pre["ok"]:
        risultato["errore"] = "Preflight fallito: " + "; ".join(
            f"{b['controllo']} — {b['dettaglio']}" for b in esito_pre["blocchi"]
        )
        risultato["voiceover"] = vo_info
        return risultato

    # --- 3. firma sonora: riuso prima, sintesi solo se serve ---------------- #
    # 3.7.5.2 — una sola fonte per la decisione (`agents.firma`), la stessa del
    # Mixer, del preflight e del montaggio. E `client=None`: la firma si riusa o
    # non si monta, **non** si sintetizza durante un render (nessuna spesa, nessuna
    # sostituzione silenziosa dell'asset approvato).
    from kora_studio.agents import firma as _firma

    decisioni_firma = _firma.decisione(proj)
    firma_cfg = decisioni_firma.get("config") or {}
    firma = {
        "richiesta": bool(decisioni_firma.get("abilitata")),
        "stato": decisioni_firma.get("stato"),
        "origine": decisioni_firma.get("origine"),
        "motivo": decisioni_firma.get("motivo"),
        "chiamate_api": 0,
    }
    # 3.7.5.3 — la risoluzione resta visibile ai contratti del core anche se la
    # firma è spenta: `None` significa «nessuna decisione», non «nessun asset»
    risoluzione: Optional[dict[str, Any]] = None
    if firma_cfg.get("abilitata"):
        # 3.7.5.3 (Fase 0-ter) — il render non risolve la firma per conto suo: chiede
        # al resolver canonico, che verifica l'hash e dichiara gli eventuali blocchi
        from kora_studio.core import firma_resolver

        risoluzione = firma_resolver.risolvi_per_reel(decisioni_firma, client=None)
        durata_firma = float(risoluzione.get("durata_sec") or 0.0)
        ultima = scenes[-1] if scenes else None
        # 3.7.5.2 — la posizione (intro, outro, fine, secondo) la decide `agents.firma`
        inizio = _firma.posizione_secondi(
            decisioni_firma,
            durata_totale=float(durata_totale),
            inizio_outro=(
                float(ultima.start_sec)
                if (ultima is not None and getattr(ultima, "is_outro", False))
                else None
            ),
            durata_firma=durata_firma,
        )
        firma.update(
            {
                "montata": bool(risoluzione.get("montabile")),
                "file": risoluzione.get("file"),
                "durata_sec": durata_firma,
                "start_sec": inizio,
                "volume": risoluzione.get("volume"),
                "ducking_musica": risoluzione.get("ducking_musica"),
                "dissolvenza_musica_sec": firma_cfg.get("dissolvenza_musica_sec"),
                "testo": risoluzione.get("testo") or firma_cfg.get("testo"),
                "posizione": risoluzione.get("posizione") or firma_cfg.get("posizione"),
                "riuso": bool(risoluzione.get("riuso")),
                "chiamate_api": risoluzione.get("chiamate_api", 0),
                "motivo": risoluzione.get("blocco", {}).get("messaggio")
                if risoluzione.get("blocco")
                else risoluzione.get("motivo", ""),
                "profilo": firma_cfg.get("profilo"),
                "bloccato": bool(risoluzione.get("bloccato")),
                "blocco": risoluzione.get("blocco"),
                "sha256_verificato": bool(risoluzione.get("sha256_verificato")),
                "sha256": risoluzione.get("sha256"),
                "sha256_atteso": risoluzione.get("sha256_atteso"),
                "coerenza_brand": risoluzione.get("coerenza_brand"),
                "contratto_risoluzione": risoluzione.get("contratto"),
            }
        )
        if firma["montata"]:
            fine_firma = inizio + durata_firma
            disponibile = max(0.0, durata_totale - inizio)
            firma["fine_sec"] = round(fine_firma, 3)
            firma["oltre_scena_sec"] = round(max(0.0, durata_firma - disponibile), 3)
        # 3.7.3 (C12) — l'integrità della firma si dichiara nel manifest:
        # SHA-256 effettivo del file montato, durata reale, impronta dei parametri:
        # i valori arrivano dal resolver (già verificati), non da un secondo controllo
        firma["integrita"] = bool(risoluzione.get("sha256_verificato"))
        firma["integrita_messaggio"] = (risoluzione.get("blocco") or {}).get("messaggio") or (
            "hash verificato dal resolver canonico"
            if risoluzione.get("sha256_verificato")
            else risoluzione.get("motivo")
        )
        firma["impronta_parametri"] = sonic_signature.impronta_parametri(firma_cfg)
        firma["parametri_diversi_dall_approvato"] = bool(risoluzione.get("parametri_diversi"))
        firma["impronta_attesa"] = sonic_signature.IMPRONTA_APPROVATA
        firma["parametri_approvati"] = firma["impronta_parametri"] == sonic_signature.IMPRONTA_APPROVATA
        firma["transformations"] = {
            "volume": firma_cfg.get("volume"),
            "ducking_musica": firma_cfg.get("ducking_musica"),
            "dissolvenza_musica_sec": firma_cfg.get("dissolvenza_musica_sec"),
            "ingresso_secondi": firma_cfg.get("ingresso_secondi"),
        }
        firma["config"] = firma_cfg

    # --- 4. audio: piano con clip originali, musica, ambienti, firma -------- #
    clip_cues, clip_senza_traccia = _clip_audio(scenes, director.vault)
    # 3.7.5 — un solo piano audio: la musica che il Mixer mostra è quella montata
    from kora_studio.agents import piano_composizione as _piano

    decisioni_audio = _piano.audio_del_progetto(proj, scenes)
    music_id = None
    preferenza = reel_spec.get("musica") or {}
    if preferenza.get("brano") or preferenza.get("id"):
        music_id = preferenza.get("id")
    if (decisioni_audio.get("musica") or {}).get("id"):
        music_id = decisioni_audio["musica"]["id"]
    piano = director.sound_designer.plan_audio(
        scenes=scenes,
        preset=proj.get("preset") or "cinematic_identity",
        preferred_music_id=music_id,
        include_music=not senza_audio,
        music_start_sec=float(preferenza.get("inizio_secondi") or 0.0),
        music_volume=preferenza.get("volume"),
        voice_volume=float(preferenza.get("volume_voce") or 1.05),
        consenti_silenzio=senza_audio,
        ambienti=(reel_spec.get("ambienti") or {}),
        firma=firma,
        clip_audio=clip_cues,
    )
    # 3.7.4 — il mixer del progetto scrive i suoi valori nel piano: volumi, muti,
    # dissolvenze e ducking scelti nel pannello arrivano al render. Se il progetto
    # non ha mai salvato un mixer, i valori sono quelli storici: il suono non cambia.
    from kora_studio.agents import mixer as _mixer

    mixer_progetto = _mixer.leggi(proj)
    piano = _mixer.applica_al_piano(
        piano,
        mixer_progetto,
        volume_progetto=float((piano.get("firma") or {}).get("config_volume") or 0.9),
    )
    mix_wav = project_dir / "audio_mix.wav"
    director.sound_designer.render_mix(
        total_duration_sec=durata_totale,
        audio_plan=piano,
        voice_audio_path=voiceover_path,
        output_wav=mix_wav,
    )

    # --- 5. montaggio ------------------------------------------------------- #
    output_mp4 = project_dir / f"{project_id}_reel.mp4"
    sorgenti = _sorgenti_testo(scenes, director.vault)
    # 3.7.5 — il montaggio riceve **il** piano, non una copia di argomenti:
    # anteprima, export e produzione da JSON passano dallo stesso oggetto.
    argomenti_testi = _preferenze.argc_render(proj, scenes=scenes)
    piano_composizione = argomenti_testi.pop("piano")
    piano_audio = argomenti_testi.pop("piano_audio", None)
    argomenti_testi.pop("tipografia", None)
    argomenti_testi.pop("opzioni_outro", None)
    argomenti_testi.pop("contrasto_auto", None)
    argomenti_testi.pop("rapporto_contrasto_minimo", None)
    argomenti_testi.pop("screen_texts", None)

    edit = director.editor.render_reel(
        project_id=project_id,
        title=proj.get("title") or "",
        scenes=scenes,
        preset=proj.get("preset") or "cinematic_identity",
        project_dir=project_dir,
        audio_mix_path=mix_wav,
        output_mp4=output_mp4,
        include_subtitles=include_subtitles,
        fps=fps,
        sorgenti_testo=sorgenti,
        piano=piano_composizione,
        piano_audio=piano_audio or (piano_composizione.get("audio") if piano_composizione else None),
        **argomenti_testi,
    )

    # --- 6. logo: la chiusura monta SEMPRE il logo originale del Vault ------- #
    logo_applicato = None
    try:
        logo_asset = director.vault.get_logo_asset() or {}
        if logo_asset.get("id"):
            for scena in scenes:
                if not getattr(scena, "is_outro", False) or not scena.selected_asset_id:
                    continue
                asset = director.vault.get_asset(scena.selected_asset_id) or {}
                nome = str(asset.get("filename") or "")
                e_un_logo = "logo" in nome.lower() or str(asset.get("category") or "") == "Logo"
                if e_un_logo and asset.get("id") != logo_asset.get("id"):
                    logo_applicato = {
                        "scene_number": scena.scene_number,
                        "da": nome,
                        "a": Path(str(logo_asset.get("original_path"))).name,
                    }
                    scena.selected_asset_id = logo_asset["id"]
    except Exception:
        pass

    logo_originale = None
    try:
        logo_asset = director.vault.get_logo_asset() or {}
        logo_path = Path(str(logo_asset.get("original_path") or "")).resolve()
        for scena in scenes:
            if not getattr(scena, "is_outro", False) or not scena.selected_asset_id:
                continue
            asset = director.vault.get_asset(scena.selected_asset_id) or {}
            usato = Path(str(asset.get("original_path") or "")).resolve()
            if logo_path and usato and usato == logo_path:
                logo_originale = str(logo_path)
                break
    except Exception:
        pass

    # --- 7. controllo qualità ---------------------------------------------- #
    testi_contrasto = edit.get("testi_contrasto")
    qc = qc_reel(
        output_mp4,
        scenes=scenes,
        expected_duration_sec=durata_totale,
        atteso_audio=not senza_audio,
        testi_richiesti=esito_pre["testi_richiesti"],
        testi_disegnati=int(edit.get("screen_texts_rendered") or 0),
        logo_richiesto=True,
        logo_originale=logo_originale,
        fps=fps,
        testi_contrasto=testi_contrasto,
        firma=firma,
    )

    # --- 7b. QA sul file finale --------------------------------------------- #
    from kora_studio.agents import qa_finale as _qa

    qa = _qa.verifica_output(
        output_mp4,
        testi=(edit.get("screen_texts") or []),
        durata_dichiarata=durata_totale,
        scene_attese=len(scenes),
        fps_atteso=fps,
        logo_path=Path(logo_originale) if logo_originale else None,
        logo_sha256=(director.vault.get_logo_asset() or {}).get("sha256") if logo_originale else None,
        firma=firma,
        mix_path=mix_wav,
        rapporto_minimo=float((reel_spec.get("testi_contrasto") or {}).get("rapporto_minimo", 4.5)),
    )

    # --- 8. esportazione ---------------------------------------------------- #
    export_dir = EXPORTS_DIR / project_id
    export_dir.mkdir(parents=True, exist_ok=True)
    esportato = export_dir / output_mp4.name
    shutil.copy2(output_mp4, esportato)
    manifest = {
        "project_id": project_id,
        "titolo": proj.get("title"),
        "modalita": "produzione_da_json",
        "versione_motore": "3.7.4.3",
        "fps": fps,
        "durata_sec": round(durata_totale, 3),
        "timeline": timeline,
        "file": str(esportato),
        "audio_plan": {
            k: piano.get(k)
            for k in ("music", "include_music", "sfx_cues", "clip_audio", "firma", "silenzio_esplicito")
        },
        "mixer": {
            "tracce": {
                ident: {
                    "volume": valori.get("volume"),
                    "muto": valori.get("muto"),
                    "fade_in_sec": valori.get("fade_in_sec"),
                    "fade_out_sec": valori.get("fade_out_sec"),
                    "ducking": valori.get("ducking"),
                }
                for ident, valori in (piano.get("mixer", {}).get("tracce") or {}).items()
            },
            "applicato": True,
            "nota": "i valori del pannello Mixer arrivano a questo mix",
        },
        "mix_verifica": piano.get("mix_verifica"),
        "voiceover": {k: vo_info.get(k) for k in ("richiesto", "generato", "chiamate_api", "motivo", "file")},
        "firma": {k: firma.get(k) for k in (
            "richiesta", "montata", "testo", "durata_sec", "start_sec", "fine_sec", "posizione",
            "riuso", "chiamate_api", "volume", "ducking_musica", "motivo", "profilo",
            "file", "sha256", "sha256_atteso", "impronta_parametri", "integrita", "transformations",
            "parametri_diversi_dall_approvato",
        )},
        "screen_texts": edit.get("screen_texts"),
        "testi_contrasto": (testi_contrasto or {}).get("riassunto"),
        "clip_senza_audio": clip_senza_traccia,
        "logo": {"originale_usato": logo_originale, "sostituzione": logo_applicato},
        "qc": qc,
        "qa_finale": qa,
    }
    # --- 8b. contrassegno del render: impronta di ciò che è finito nei pixel -- #
    # 3.7.3 (C8) — senza questo, un video vecchio continuava a passare per
    # aggiornato dopo qualunque modifica (testi, colori, durate, materiali).
    progetto_render = director.get_project(project_id) or proj
    revisione_render = None
    try:
        versioni = director.get_project_versions(project_id)
        revisione_render = int(versioni[0]["version"]) if versioni else None
    except Exception:
        revisione_render = None
    contrassegno = _render_state.scrivi(
        project_dir,
        project=progetto_render,
        impronta_usata=_render_state.impronta_progetto(
            progetto_render,
            impianto=_typography.leggi_impianto(progetto_render.get("preferences") or {}),
            opzioni_outro=_opzioni_outro(reel_spec, progetto_render),
        ),
        mp4=esportato,
        revisione=revisione_render,
        extra={
            "firma_sha256": firma.get("sha256"),
            "firma_integra": firma.get("integrita"),
            "firma_chiamate_api": firma.get("chiamate_api"),
            "voiceover_chiamate_api": vo_info.get("chiamate_api"),
            "durate_modificate": (piano.get("durate_modificate") or []),
        },
    )
    manifest["render"] = contrassegno
    manifest["revisione"] = revisione_render
    (export_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    risultato.update(
        {
            # pronto solo se il QC di piano **e** il QA sul file sono puliti
            "ok": bool(qc["pronto_per_pubblicazione"]) and bool(qa.get("pronto")),
            "mp4": str(esportato),
            "qc": qc,
            "qa_finale": qa,
            "audio": piano.get("mix_verifica"),
            "timeline": timeline,
            "voiceover": vo_info,
            "firma": firma,
            "screen_texts_rendered": edit.get("screen_texts_rendered"),
            "screen_texts": edit.get("screen_texts"),
            "testi_contrasto": testi_contrasto,
            "clip_senza_audio": clip_senza_traccia,
            "logo": {"originale_usato": logo_originale, "sostituzione": logo_applicato},
            "render_seconds": edit.get("render_seconds"),
            "manifest": str(export_dir / "manifest.json"),
            "revisione": revisione_render,
            "impronta_render": contrassegno.get("impronta"),
        }
    )

    # --- 9. contratti del core nei percorsi operativi (3.7.5.3, Fase 0-ter) --- #
    # Timeline canonica, elementi testuali e impronte per nodo non restano più
    # moduli «da collaudo»: si calcolano su questo progetto, si registrano nel
    # risultato e producono il manifest canonico dell'export. Sola lettura.
    try:
        from kora_studio.agents import integrazione_core

        contratti = integrazione_core.stato(
            progetto_render, scene=scenes, firma=risoluzione, fps=fps
        )
        revisioni_export = {
            "corrente": int(progetto_render.get("current_version") or 0) or None,
            "generazione": revisione_render,
            "export": revisione_render,
        }
        manifest_core = integrazione_core.manifest_di_export(
            contratti,
            export_file=esportato,
            revisioni=revisioni_export,
            asset=[
                {"file": voce.get("file") or voce.get("percorso")}
                for voce in (piano.get("firma"), piano.get("musica"))
                if isinstance(voce, dict) and (voce.get("file") or voce.get("percorso"))
            ],
            misure={
                "durata_sec": float(durata_totale),
                # la timeline storica dichiara solo la durata: i frame si ricavano dal
                # fps del progetto, senza inventare un totale diverso da quello montato
                "frame_totali": int(round(float(durata_totale) * float(fps))),
                "firma_sha256": firma.get("sha256"),
                "firma_verificata": firma.get("sha256_verificato"),
            },
            impronta_render=contrassegno.get("impronta"),
            note="manifest canonico generato dai contratti del core (kora-export-manifest/1)",
        )
        (export_dir / "manifest_core.json").write_text(
            json.dumps(manifest_core, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        risultato["contratti_core"] = contratti
        risultato["manifest_core"] = str(export_dir / "manifest_core.json")
        risultato["revisioni_export"] = revisioni_export
        if contratti.get("avvisi"):
            risultato.setdefault("avvisi_core", list(contratti["avvisi"]))
    except Exception as errore:  # dichiarato: il render non nasconde un contratto rotto
        risultato["contratti_core"] = {
            "protocollo": "kora-integrazione-core/1",
            "ok": False,
            "errore": f"{type(errore).__name__}: {errore}",
        }
    return risultato
