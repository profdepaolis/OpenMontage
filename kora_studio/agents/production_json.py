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

import json
import os
import shutil
from pathlib import Path
from typing import Any, Optional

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
    profilo = str((reel_spec or {}).get("voce") or proj.get("voice_id") or "brando").strip().lower()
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
    """Per ogni scena: il file che sta sotto al testo (per misurare la luminanza)."""
    sorgenti: dict[int, dict[str, Any]] = {}
    for scena in scenes:
        asset_id = getattr(scena, "selected_asset_id", None)
        if not asset_id:
            continue
        try:
            asset = vault.get_asset(asset_id) or {}
        except Exception:
            continue
        percorso = asset.get("original_path") or asset.get("working_path")
        if percorso and Path(str(percorso)).is_file():
            sorgenti[scena.scene_number] = {"percorso": str(percorso), "asset_id": asset_id}
    return sorgenti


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


def _componi_timeline(
    scenes: list[Any], intro: dict[str, Any], outro: dict[str, Any], *, vault: Any, fps: int
) -> tuple[list[Any], dict[str, Any]]:
    """Intro e outro entrano nella timeline solo se dichiarate; numerazione coerente."""
    apertura = _scene_identita(intro, numero=0, is_outro=False, vault=vault, fps=fps)
    chiusura = _scene_identita(outro, numero=0, is_outro=True, vault=vault, fps=fps)
    elenco = ([apertura] if apertura else []) + list(scenes) + ([chiusura] if chiusura else [])
    cursore = 0.0
    for indice, scena in enumerate(elenco, start=1):
        scena.scene_number = indice
        scena.start_sec = round(cursore, 3)
        scena.end_sec = round(cursore + float(scena.duration_sec), 3)
        cursore = scena.end_sec
    return elenco, {
        "intro_montata": bool(apertura),
        "outro_montata": bool(chiusura),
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
    firma_cfg = sonic_signature.normalizza_config((reel_spec or {}).get("firma_vocale"))
    if firma_cfg.get("abilitata"):
        asset = sonic_signature.asset_attuale()
        if asset and asset.get("approvato"):
            controlli.append(
                _esito(
                    "Firma sonora",
                    PASS,
                    f"asset approvato in libreria ({asset.get('durata_sec')} s): sarà riusato, nessuna chiamata",
                )
            )
        else:
            voce_firma = _voice_id_profilo(str(firma_cfg.get("profilo") or "brando"))
            controlli.append(
                _esito(
                    "Firma sonora",
                    WARNING,
                    "nessun asset approvato in libreria: "
                    + (
                        f"verrà generata con il profilo «{firma_cfg.get('profilo')}»"
                        if voce_firma
                        else "serve un Voice ID Cartesia per il profilo dichiarato"
                    ),
                )
            )
    else:
        controlli.append(_esito("Firma sonora", PASS, "non richiesta dal progetto"))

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
    firma_cfg = sonic_signature.normalizza_config(reel_spec.get("firma_vocale"))
    firma = {"richiesta": bool(firma_cfg.get("abilitata"))}
    if firma_cfg.get("abilitata"):
        risoluzione = sonic_signature.risolvi_per_reel(firma_cfg, client=client)
        durata_firma = float(risoluzione.get("durata_sec") or 0.0)
        ultima = scenes[-1] if scenes else None
        inizio = (
            round(float(ultima.start_sec) + float(firma_cfg.get("ingresso_secondi") or 0.0), 3)
            if (ultima is not None and getattr(ultima, "is_outro", False))
            else round(max(0.0, durata_totale - durata_firma - 0.15), 3)
        )
        firma.update(
            {
                "montata": bool(risoluzione.get("montabile")),
                "file": risoluzione.get("file"),
                "durata_sec": durata_firma,
                "start_sec": inizio,
                "volume": firma_cfg.get("volume"),
                "ducking_musica": firma_cfg.get("ducking_musica"),
                "dissolvenza_musica_sec": firma_cfg.get("dissolvenza_musica_sec"),
                "testo": risoluzione.get("testo") or firma_cfg.get("testo"),
                "posizione": firma_cfg.get("posizione"),
                "riuso": bool(risoluzione.get("riuso")),
                "chiamate_api": risoluzione.get("chiamate_api", 0),
                "motivo": risoluzione.get("motivo", ""),
                "profilo": firma_cfg.get("profilo"),
            }
        )
        if firma["montata"]:
            fine_firma = inizio + durata_firma
            disponibile = max(0.0, durata_totale - inizio)
            firma["fine_sec"] = round(fine_firma, 3)
            firma["oltre_scena_sec"] = round(max(0.0, durata_firma - disponibile), 3)
        firma["config"] = firma_cfg

    # --- 4. audio: piano con clip originali, musica, ambienti, firma -------- #
    clip_cues, clip_senza_traccia = _clip_audio(scenes, director.vault)
    music_id = None
    preferenza = reel_spec.get("musica") or {}
    if preferenza.get("brano") or preferenza.get("id"):
        music_id = preferenza.get("id")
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
    from kora_studio.agents import typography as _typography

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
        screen_texts=True,
        sorgenti_testo=sorgenti,
        contrasto_auto=bool((reel_spec.get("testi_contrasto") or {}).get("automatico", True)),
        rapporto_contrasto_minimo=float(
            (reel_spec.get("testi_contrasto") or {}).get("rapporto_minimo", 4.5)
        ),
        # lo stile deciso nello Studio, non un secondo insieme di costanti
        tipografia=_typography.leggi_impianto(proj.get("preferences") or {}),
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
        "versione_motore": "3.7.2",
        "fps": fps,
        "durata_sec": round(durata_totale, 3),
        "timeline": timeline,
        "file": str(esportato),
        "audio_plan": {
            k: piano.get(k)
            for k in ("music", "include_music", "sfx_cues", "clip_audio", "firma", "silenzio_esplicito")
        },
        "mix_verifica": piano.get("mix_verifica"),
        "voiceover": {k: vo_info.get(k) for k in ("richiesto", "generato", "chiamate_api", "motivo", "file")},
        "firma": {k: firma.get(k) for k in (
            "richiesta", "montata", "testo", "durata_sec", "start_sec", "fine_sec", "posizione",
            "riuso", "chiamate_api", "volume", "ducking_musica", "motivo", "profilo",
        )},
        "screen_texts": edit.get("screen_texts"),
        "testi_contrasto": (testi_contrasto or {}).get("riassunto"),
        "clip_senza_audio": clip_senza_traccia,
        "logo": {"originale_usato": logo_originale, "sostituzione": logo_applicato},
        "qc": qc,
        "qa_finale": qa,
    }
    (export_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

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
        }
    )
    return risultato
