"""3.7.0 — produzione da JSON esterno: KORA come motore, non come autore.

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
import shutil
from pathlib import Path
from typing import Any, Optional

from kora_studio.agents.audio_qc import verifica_audio
from kora_studio.agents.reel_qc import FAIL, NOT_TESTED, PASS, WARNING, qc_reel
from kora_studio.config import EXPORTS_DIR
from kora_studio.media_tools import find_ffmpeg


def _esito(nome: str, esito: str, dettaglio: str, *, bloccante: bool = False) -> dict[str, Any]:
    return {"controllo": nome, "esito": esito, "dettaglio": dettaglio, "bloccante": bloccante}


def preflight(
    project: dict[str, Any],
    scenes: list[Any],
    *,
    vault: Any,
    project_dir: Path,
    voiceover_path: Optional[Path] = None,
) -> dict[str, Any]:
    """Tutto ciò che deve essere vero PRIMA del render."""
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

    # --- audio -------------------------------------------------------------- #
    ha_voce = bool(voiceover_path and Path(voiceover_path).is_file())
    musica = (reel_spec or {}).get("musica") or {}
    if senza_audio:
        controlli.append(_esito("Audio", PASS, "Reel dichiaratamente muto (senza_audio)"))
    else:
        if voiceover_abilitato and not ha_voce:
            controlli.append(
                _esito(
                    "Voiceover",
                    FAIL,
                    "voiceover richiesto dal JSON ma nessun file audio nel progetto: "
                    "genera la voce oppure disattiva il voiceover",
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

    bloccanti = [c for c in controlli if c["esito"] == FAIL and c["bloccante"]]
    return {

        "ok": not bloccanti,
        "controlli": controlli,
        "blocchi": [{"controllo": c["controllo"], "dettaglio": c["dettaglio"]} for c in bloccanti],
        "durata_scene_sec": durata,
        "testi_richiesti": len(testi),
        "senza_audio": senza_audio,
        "voiceover_abilitato": voiceover_abilitato,
    }


def produci_da_json(
    director: Any,
    project_id: str,
    *,
    include_subtitles: bool = False,
    voiceover_path: Optional[Path] = None,
    job_id: Optional[str] = None,
) -> dict[str, Any]:
    """Pipeline completa in modalità «motore di produzione» (nessun agente creativo)."""
    proj = director.get_project(project_id)
    if not proj:
        raise KeyError(f"Progetto {project_id} non trovato")
    _, scenes = director._project_scenes(project_id)
    project_dir = director.project_dir_for(project_id)
    project_dir.mkdir(parents=True, exist_ok=True)
    prefs = proj.get("preferences") or {}
    reel_spec = prefs.get("reel_spec") or {}

    if voiceover_path is None:
        candidato = project_dir / "voiceover.mp3"
        voiceover_path = candidato if candidato.is_file() else None

    esito_pre = preflight(
        proj, scenes, vault=director.vault, project_dir=project_dir, voiceover_path=voiceover_path
    )
    risultato: dict[str, Any] = {"ok": False, "project_id": project_id, "preflight": esito_pre}
    if not esito_pre["ok"]:
        risultato["errore"] = "Preflight fallito: " + "; ".join(
            f"{b['controllo']} — {b['dettaglio']}" for b in esito_pre["blocchi"]
        )
        return risultato

    fps = int(proj.get("fps") or 25)
    durata_totale = sum(float(s.duration_sec) for s in scenes)
    senza_audio = bool(prefs.get("senza_audio"))

    # --- audio -------------------------------------------------------------- #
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
    )
    mix_wav = project_dir / "audio_mix.wav"
    director.sound_designer.render_mix(
        total_duration_sec=durata_totale,
        audio_plan=piano,
        voice_audio_path=voiceover_path,
        output_wav=mix_wav,
    )

    # --- montaggio ---------------------------------------------------------- #
    output_mp4 = project_dir / f"{project_id}_reel.mp4"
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
    )

    # --- logo: la chiusura monta SEMPRE il logo originale del Vault ---------- #
    # Regola KORA (e istruzione permanente): il logo è quello originale del brand,
    # mai una copia che sostituisce l'originale. Se la scena di chiusura punta a
    # una copia «logo…» fornita con i materiali, si usa l'originale del Vault e
    # la sostituzione viene dichiarata.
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

    # --- controllo qualità -------------------------------------------------- #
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
    )

    # --- esportazione ------------------------------------------------------- #
    export_dir = EXPORTS_DIR / project_id
    export_dir.mkdir(parents=True, exist_ok=True)
    esportato = export_dir / output_mp4.name
    shutil.copy2(output_mp4, esportato)
    manifest = {
        "project_id": project_id,
        "titolo": proj.get("title"),
        "modalita": "produzione_da_json",
        "fps": fps,
        "durata_sec": round(durata_totale, 3),
        "file": str(esportato),
        "audio_plan": {k: piano.get(k) for k in ("music", "include_music", "sfx_cues", "silenzio_esplicito")},
        "mix_verifica": piano.get("mix_verifica"),
        "screen_texts": edit.get("screen_texts"),
        "logo": {"originale_usato": logo_originale, "sostituzione": logo_applicato},
        "qc": qc,
    }
    (export_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    risultato.update(
        {
            "ok": bool(qc["pronto_per_pubblicazione"]),
            "mp4": str(esportato),
            "qc": qc,
            "audio": piano.get("mix_verifica"),
            "screen_texts_rendered": edit.get("screen_texts_rendered"),
            "screen_texts": edit.get("screen_texts"),
            "logo": {"originale_usato": logo_originale, "sostituzione": logo_applicato},
            "render_seconds": edit.get("render_seconds"),
            "manifest": str(export_dir / "manifest.json"),
        }
    )
    return risultato
