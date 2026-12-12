"""3.7.1 — voiceover automatico nella produzione da JSON.

Nella 3.7.0 il voiceover poteva entrare nella produzione solo come file già
presente nel progetto. Se il JSON diceva `voiceover_abilitato: true` e l'audio
non c'era, il preflight si fermava con «genera la voce oppure disattivala».
Qui quella generazione viene fatta: con il Voice ID del profilo dichiarato nel
JSON, con il testo esatto approvato, con la cache dell'adapter Cartesia.

Cosa NON fa questo modulo:

- non tocca il testo (nessuna riscrittura, nessuna sintesi «creativa»);
- non chiama agenti creativi;
- non inventa una voce: se il profilo non ha Voice ID, si ferma e lo dice;
- non allunga il Reel di nascosto: se la voce non ci sta, propone l'estensione.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from kora_studio.media_tools import find_ffmpeg, run_ffmpeg

#: la voce non parte a zero: come per il resto della pipeline, 150 ms di aria
INGRESSO_SCENA_SEC = 0.15

#: margine di sicurezza prima della fine della scena
MARGINE_FINE_SEC = 0.10


def scene_da_doppiare(scene: list[Any]) -> list[Any]:
    """Solo le scene con voce abilitata **e** testo: nessun testo, nessuna chiamata."""
    return [
        s
        for s in scene
        if bool(getattr(s, "voiceover_enabled", True)) and str(getattr(s, "spoken_text", "") or "").strip()
    ]


def genera_voiceover(
    scene: list[Any],
    *,
    client: Any,
    voice_id: str,
    cartella: Path,
    profilo: str = "",
    margine_fine: float = MARGINE_FINE_SEC,
) -> dict[str, Any]:
    """Sintetizza scena per scena e compone una traccia voce allineata alla timeline."""
    cartella = Path(cartella)
    cartella.mkdir(parents=True, exist_ok=True)
    da_doppiare = scene_da_doppiare(scene)
    if not da_doppiare:
        return {
            "ok": False,
            "motivo": "nessuna scena con voce abilitata e testo: nessuna chiamata al motore",
            "chiamate_api": 0,
            "segmenti": [],
        }
    voce = str(voice_id or "").strip()
    if not voce and str(profilo or "").strip():
        # 3.7.2 — la voce del profilo viene dall'unica fonte di risoluzione,
        # la stessa che alimenta Motori, la firma e la produzione da JSON.
        from kora_studio.agents import cartesia_tts

        voce = str(cartesia_tts.risolvi_voce(profilo).get("voice_id") or "").strip()
    if not voce:
        return {
            "ok": False,
            "motivo": (
                f"nessun Voice ID Cartesia per il profilo «{profilo or 'non dichiarato'}»: "
                "configuralo in KORA → Motori → Cartesia"
            ),
            "chiamate_api": 0,
            "segmenti": [],
        }

    segmenti: list[dict[str, Any]] = []
    chiamate = 0
    for scena in da_doppiare:
        testo = str(scena.spoken_text).strip()
        uscita = cartella / f"vo_s{scena.scene_number}.mp3"
        try:
            esito = client.sintetizza(testo, uscita, voice_id=voce)
        except Exception as errore:
            return {
                "ok": False,
                "motivo": f"scena {scena.scene_number}: sintesi non riuscita ({errore})",
                "chiamate_api": chiamate + 1,
                "segmenti": segmenti,
            }
        if not getattr(esito, "da_cache", False):
            chiamate += 1
        durata = float(getattr(esito, "durata", 0.0) or 0.0)
        inizio = round(float(scena.start_sec) + INGRESSO_SCENA_SEC, 3)
        disponibile = max(0.2, float(scena.duration_sec) - INGRESSO_SCENA_SEC - margine_fine)
        segmenti.append(
            {
                "scene_number": scena.scene_number,
                "file": str(getattr(esito, "percorso", uscita)),
                "testo": testo,
                "durata_sec": round(durata, 3),
                "start_sec": inizio,
                "disponibile_sec": round(disponibile, 3),
                "oltre_scena_sec": round(max(0.0, durata - disponibile), 3),
                "da_cache": bool(getattr(esito, "da_cache", False)),
            }
        )

    traccia = cartella / "voiceover.wav"
    esito_montaggio = _componi_traccia(segmenti, traccia, durata_totale=_durata_timeline(scene))
    return {
        "ok": bool(esito_montaggio.get("ok")),
        "file": str(traccia) if esito_montaggio.get("ok") else None,
        "motivo": esito_montaggio.get("motivo", ""),
        "chiamate_api": chiamate,
        "segmenti": segmenti,
        "scene_oltre_timeline": [s for s in segmenti if s["oltre_scena_sec"] > 0],
        "durata_voce_sec": round(
            max([s["start_sec"] + s["durata_sec"] for s in segmenti], default=0.0), 3
        ),
    }


def _durata_timeline(scene: list[Any]) -> float:
    return round(max((float(getattr(s, "end_sec", 0.0) or 0.0) for s in scene), default=0.0), 3)


def _componi_traccia(segmenti: list[dict[str, Any]], uscita: Path, *, durata_totale: float) -> dict[str, Any]:
    """Mette le voci ai loro tempi su un letto silenzioso: ordine esatto della timeline."""
    if not segmenti:
        return {"ok": False, "motivo": "nessun segmento da montare"}
    if not find_ffmpeg():
        return {"ok": False, "motivo": "FFmpeg non disponibile: traccia voce non composta"}
    uscita.parent.mkdir(parents=True, exist_ok=True)
    totale = max(float(durata_totale or 0.0), max(s["start_sec"] + s["durata_sec"] for s in segmenti) + 0.05)

    ingresso = ["-f", "lavfi", "-t", f"{totale:.3f}", "-i", "anullsrc=channel_layout=mono:sample_rate=48000"]
    filtri: list[str] = ["[0:a]volume=1.0[base]"]
    etichette = ["[base]"]
    for indice, segmento in enumerate(segmenti, start=1):
        ingresso.extend(["-i", segmento["file"]])
        ritardo = max(0, int(round(float(segmento["start_sec"]) * 1000)))
        filtri.append(
            f"[{indice}:a]aresample=48000,aformat=channel_layouts=mono,"
            f"atrim=0:{float(segmento['durata_sec']):.3f},asetpts=PTS-STARTPTS,"
            f"adelay={ritardo}|{ritardo}[vo{indice}]"
        )
        etichette.append(f"[vo{indice}]")
    filtri.append(
        f"{''.join(etichette)}amix=inputs={len(etichette)}:duration=first:normalize=0,"
        f"alimiter=limit=0.95[mix]"
    )
    try:
        run_ffmpeg(
            [
                "-y",
                "-loglevel",
                "error",
                *ingresso,
                "-filter_complex",
                ";".join(filtri),
                "-map",
                "[mix]",
                "-t",
                f"{totale:.3f}",
                "-ar",
                "48000",
                "-ac",
                "1",
                str(uscita),
            ],
            timeout=180,
        )
    except Exception as errore:
        return {"ok": False, "motivo": f"montaggio traccia voce fallito: {errore}"}
    return {"ok": uscita.is_file(), "motivo": "" if uscita.is_file() else "file voce non scritto"}


def proponi_estensione(segmenti: list[dict[str, Any]], durata_attuale: float) -> Optional[dict[str, Any]]:
    """Se la voce non ci sta, si propone l'allungamento minimo: mai accelerare la voce."""
    oltre = [s for s in segmenti if s.get("oltre_scena_sec", 0) > 0.02]
    if not oltre:
        return None
    necessario = max(s["start_sec"] + s["durata_sec"] + MARGINE_FINE_SEC for s in oltre)
    return {
        "durata_attuale_sec": round(float(durata_attuale), 3),
        "durata_necessaria_sec": round(necessario, 3),
        "estensione_sec": round(max(0.0, necessario - float(durata_attuale)), 3),
        "scene": [s["scene_number"] for s in oltre],
        "nota": "la voce non viene accelerata: si allunga la scena (o si accorcia il testo approvato)",
    }
