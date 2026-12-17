"""3.7.0 — verifica reale dell'audio di un Reel (Errore 01).

Perché esiste: un MP4 con una traccia AAC può essere **completamente muto**. Nel
3.6.x il montaggio usava `anullsrc` quando il mix non c'era e il file usciva
«con audio» solo perché lo stream esisteva. Qui si misura il suono: c'è lo stream,
c'è durata, c'è energia (RMS/LUFS), non è silenzio, non clippa.

Tutto passa da FFmpeg/FFprobe già usati dall'applicazione; se mancano, il risultato
è esplicitamente `non_verificato` e **non** un PASS.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any, Optional

from kora_studio.media_tools import find_ffmpeg, probe_media

#: sotto questa energia media il file è considerato muto (digitale, non «piano»)
SILENZIO_RMS_DB = -50.0
#: picco oltre il quale si considera clipping
CLIPPING_DB = -0.1


def stream_audio(percorso: Path) -> list[dict[str, Any]]:
    """Gli stream audio del file, secondo FFprobe (o PyAV se FFprobe manca)."""
    try:
        dati = probe_media(Path(percorso))
    except Exception:
        return []
    return [s for s in (dati.get("streams") or []) if s.get("codec_type") == "audio"]


def durata_file(percorso: Path) -> float:
    try:
        dati = probe_media(Path(percorso))
    except Exception:
        return 0.0
    try:
        return round(float((dati.get("format") or {}).get("duration") or 0.0), 3)
    except (TypeError, ValueError):
        return 0.0


def _esegui_ffmpeg(args: list[str], timeout: int = 180) -> str:
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        return ""
    try:
        esito = subprocess.run(
            [ffmpeg, "-hide_banner", "-nostats", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (subprocess.SubprocessError, OSError):
        return ""
    return f"{esito.stdout}\n{esito.stderr}"


def misura_loudness(percorso: Path) -> dict[str, Any]:
    """LUFS integrato e vero picco (EBU R128); ripiego su `volumedetect`."""
    percorso = Path(percorso)
    misure: dict[str, Any] = {
        "lufs": None,
        "picco_db": None,
        "rms_db": None,
        "metodo": "",
        "silenzio": None,
        "clipping": None,
    }
    if not percorso.is_file():
        return misure

    uscita = _esegui_ffmpeg(
        ["-i", str(percorso), "-af", "ebur128=peak=true", "-f", "null", "-"]
    )
    if uscita:
        sommarie = uscita.rsplit("Summary:", 1)[-1]
        lufs = re.search(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", sommarie)
        picco = re.search(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", sommarie)
        if lufs:
            misure["lufs"] = float(lufs.group(1))
            misure["metodo"] = "ebur128"
        if picco:
            misure["picco_db"] = float(picco.group(1))

    if misure["lufs"] is None:
        uscita = _esegui_ffmpeg(["-i", str(percorso), "-af", "volumedetect", "-f", "null", "-"])
        medio = re.search(r"mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", uscita or "")
        massimo = re.search(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", uscita or "")
        if medio:
            misure["rms_db"] = float(medio.group(1))
            misure["metodo"] = "volumedetect"
        if massimo:
            misure["picco_db"] = float(massimo.group(1))

    riferimento = misure["lufs"] if misure["lufs"] is not None else misure["rms_db"]
    if riferimento is not None:
        misure["silenzio"] = riferimento <= SILENZIO_RMS_DB
        misure["clipping"] = bool(
            misure["picco_db"] is not None and misure["picco_db"] >= CLIPPING_DB
        )
    return misure


def verifica_audio(percorso: Path, *, atteso_audio: bool = True) -> dict[str, Any]:
    """Esito completo, pronto per il report QC.

    `stato` vale:
      - ``ok``            audio presente e udibile;
      - ``muto``          stream presente ma energia da silenzio digitale;
      - ``assente``       nessuno stream audio;
      - ``non_verificato`` FFmpeg/FFprobe non disponibili o file illeggibile;
      - ``non_richiesto`` il Reel è dichiaratamente muto e lo è davvero.
    """
    percorso = Path(percorso)
    dati: dict[str, Any] = {
        "percorso": str(percorso),
        "esiste": percorso.is_file(),
        "stream": [],
        "ha_stream_audio": False,
        "durata_sec": 0.0,
        "lufs": None,
        "picco_db": None,
        "rms_db": None,
        "metodo": "",
        "silenzio": None,
        "clipping": None,
        "atteso_audio": bool(atteso_audio),
        "stato": "non_verificato",
        "messaggio": "",
    }
    if not dati["esiste"]:
        dati["messaggio"] = "File inesistente: impossibile verificare l'audio."
        return dati
    if not find_ffmpeg():
        dati["messaggio"] = "FFmpeg non disponibile: audio non verificato (nessun PASS per esclusione)."
        return dati

    stream = stream_audio(percorso)
    dati["stream"] = [
        {"codec": s.get("codec_name"), "canali": s.get("channels"), "freq": s.get("sample_rate")}
        for s in stream
    ]
    dati["ha_stream_audio"] = bool(stream)
    dati["durata_sec"] = durata_file(percorso)

    if not stream:
        dati["stato"] = "assente"
        dati["messaggio"] = (
            "Il file non contiene alcuno stream audio."
            if atteso_audio
            else "Reel muto come richiesto: nessuno stream audio."
        )
        if not atteso_audio:
            dati["stato"] = "non_richiesto"
        return dati

    misure = misura_loudness(percorso)
    dati.update(
        {
            "lufs": misure["lufs"],
            "picco_db": misure["picco_db"],
            "rms_db": misure["rms_db"],
            "metodo": misure["metodo"],
            "silenzio": misure["silenzio"],
            "clipping": misure["clipping"],
        }
    )
    if misure["metodo"] == "":
        dati["stato"] = "non_verificato"
        dati["messaggio"] = "Misura dell'energia non disponibile: audio non verificato."
        return dati
    if misure["silenzio"] is True:
        if atteso_audio:
            dati["stato"] = "muto"
            dati["messaggio"] = (
                "La traccia audio è silenzio digitale "
                f"({misure['lufs'] if misure['lufs'] is not None else misure['rms_db']} dB): "
                "il Reel è muto anche se lo stream esiste."
            )
        else:
            dati["stato"] = "non_richiesto"
            dati["messaggio"] = "Reel muto come richiesto."
        return dati
    dati["stato"] = "ok"
    dati["messaggio"] = (
        f"Audio udibile: {misure['lufs'] if misure['lufs'] is not None else misure['rms_db']} dB, "
        f"picco {misure['picco_db']} dB."
    )
    return dati


def sincronia_audio_video(percorso: Path, *, tolleranza_sec: float = 0.35) -> dict[str, Any]:
    """Audio e video finiscono insieme? Un Reel con audio troncato non è pronto."""
    percorso = Path(percorso)
    try:
        dati = probe_media(percorso)
    except Exception:
        return {"ok": None, "messaggio": "File illeggibile"}
    durate: dict[str, float] = {}
    for s in dati.get("streams") or []:
        tipo = s.get("codec_type")
        try:
            durate[tipo] = float(s.get("duration") or 0.0)
        except (TypeError, ValueError):
            continue
    if "audio" not in durate or "video" not in durate:
        return {"ok": None, "messaggio": "Manca uno dei due stream: sincronia non misurabile"}
    scarto = abs(durate["video"] - durate["audio"])
    return {
        "ok": scarto <= tolleranza_sec,
        "scarto_sec": round(scarto, 3),
        "video_sec": round(durate["video"], 3),
        "audio_sec": round(durate["audio"], 3),
        "messaggio": (
            "Audio e video hanno la stessa durata."
            if scarto <= tolleranza_sec
            else f"Audio e video differiscono di {scarto:.2f} s: il Reel è sbilanciato."
        ),
    }
