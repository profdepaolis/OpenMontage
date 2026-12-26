"""A-RC4-07 / A-RC4-09 — la cache delle clip si misura, non si presume.

Il difetto che questo modulo chiude
-----------------------------------
Leggeva una clip dalla cache perché il **file esisteva** e superava i 1000 byte.
Una clip troncata (render interrotto, disco pieno, montaggio ammazzato) restava
quindi «valida» per sempre: il reel usciva da 624 fotogrammi invece di 625, e
nessuno se ne accorgeva, perché nessuno contava i fotogrammi davvero decodificati.

Le regole qui
-------------
* una clip è valida solo se **si decodifica** e il numero di fotogrammi
  decodificati è quello atteso, con fps, dimensioni e codec dichiarati uguali;
* accanto alla clip c'è un **contrassegno** (``<clip>.meta.json``) con l'impronta
  della sorgente, del contrassegno e dell'eseguibile: senza contrassegno la clip
  è ``non_tracciata`` e si rigenera una volta sola;
* ``diagnosi_frame()`` dice **in quale stadio** si perdono i fotogrammi: attesi,
  clip, finale — così la diagnosi non è un'ipotesi.

Confini: legge file, decodifica con PyAV, scrive **solo** i contrassegni delle
clip che il montaggio produce. Non tocca progetti, database o asset.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Mapping, Optional

PROTOCOLLO = "kora-scene-clip/1"
SUFFISSO_CONTRASSEGNO = ".meta.json"

#: Un margine umano: sotto questa differenza il conteggio non è «sbagliato», è
#: un arrotondamento. Oltre, la clip non è quella che il piano dichiara.
TOLLERANZA_FRAME = 0

MOTIVI = {
    "non_leggibile": "il file non si decodifica",
    "assente": "il file non esiste",
    "non_tracciata": "nessun contrassegno: la clip è di una versione precedente o di un altro strumento",
    "frame_diversi": "il numero di fotogrammi decodificati non è quello atteso",
    "fps_diverso": "il fps della clip non è quello del piano",
    "dimensioni_diverse": "larghezza o altezza diverse da quelle del piano",
    "codec_diverso": "il codec della clip non è h264",
    "sorgente_diversa": "la sorgente è cambiata: l'impronta non corrisponde",
    "eseguibile_diverso": "la clip è stata prodotta da un altro FFmpeg",
}


class AnomaliaClipFrame(RuntimeError):
    """Una clip non è quella che il piano dichiara: meglio fermarsi che consegnare."""


def sha256_file(percorso: Path, *, blocco: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with open(percorso, "rb") as maniglia:
        while True:
            pezzo = maniglia.read(blocco)
            if not pezzo:
                break
            digest.update(pezzo)
    return digest.hexdigest()


def impronta(valore: Mapping[str, Any]) -> str:
    testo = json.dumps(valore, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(testo.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------- misura
def misura_clip(percorso: Path, *, decodifica: bool = True) -> dict[str, Any]:
    """Misura una clip: presenti i fotogrammi **decodificati**, non solo quelli dichiarati.

    ``container.streams.video[0].frames`` è il numero che il contenitore dichiara e
    può essere assente o sbagliato: la verità è il conteggio dei frame che escono dal
    decodificatore. Con 25 fps e clip di pochi secondi costa decine di millisecondi.
    """
    file = Path(percorso)
    voce: dict[str, Any] = {
        "file": str(file),
        "esiste": file.is_file(),
        "byte": None,
        "leggibile": False,
        "frame_decodificati": None,
        "frame_dichiarati": None,
        "durata_sec": None,
        "fps": None,
        "larghezza": None,
        "altezza": None,
        "codec": None,
        "errore": None,
        "sha256": None,
    }
    if not voce["esiste"]:
        voce["errore"] = "file assente"
        return voce
    voce["byte"] = file.stat().st_size
    try:
        import av
    except Exception as errore:  # pragma: no cover - PyAV è una dipendenza dichiarata
        voce["errore"] = f"PyAV non disponibile: {errore}"
        return voce
    try:
        with av.open(str(file)) as contenitore:
            flusso = next((s for s in contenitore.streams if s.type == "video"), None)
            if flusso is None:
                voce["errore"] = "nessun flusso video"
                return voce
            voce["codec"] = flusso.codec_context.name if flusso.codec_context else None
            voce["larghezza"] = flusso.width
            voce["altezza"] = flusso.height
            tasso = flusso.average_rate or flusso.guessed_rate
            voce["fps"] = float(tasso) if tasso else None
            voce["frame_dichiarati"] = flusso.frames or None
            if contenitore.duration:
                voce["durata_sec"] = round(float(contenitore.duration / 1_000_000), 4)
            if decodifica:
                conteggio = 0
                for _ in contenitore.decode(video=0):
                    conteggio += 1
                voce["frame_decodificati"] = conteggio
            voce["leggibile"] = True
    except Exception as errore:  # file troncato, moov mancante, codec rotto
        voce["errore"] = f"{type(errore).__name__}: {errore}"
        return voce
    voce["sha256"] = sha256_file(file)
    return voce


# ------------------------------------------------------------------ contrassegno
def percorso_contrassegno(clip: Path) -> Path:
    clip = Path(clip)
    return clip.parent / (clip.name + SUFFISSO_CONTRASSEGNO)


def scrivi_contrassegno(clip: Path, dichiarato: Mapping[str, Any]) -> dict[str, Any]:
    """Scrive il contrassegno accanto alla clip e restituisce la voce (con impronta)."""
    clip = Path(clip)
    voce = dict(dichiarato)
    voce["protocollo"] = PROTOCOLLO
    voce["clip"] = clip.name
    voce.pop("impronta", None)
    voce["impronta"] = impronta({k: v for k, v in voce.items() if k not in ("impronta", "scritto_il")})
    destinazione = percorso_contrassegno(clip)
    destinazione.write_text(json.dumps(voce, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    return voce


def leggi_contrassegno(clip: Path) -> Optional[dict[str, Any]]:
    percorso = percorso_contrassegno(clip)
    if not percorso.is_file():
        return None
    try:
        dati = json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return dati if isinstance(dati, dict) else None


# ------------------------------------------------------------------ validazione
def valida(
    clip: Path,
    *,
    attesi_frame: int,
    fps: Optional[int] = None,
    larghezza: Optional[int] = None,
    altezza: Optional[int] = None,
    sorgente_sha: Optional[str] = None,
    eseguibile_sha: Optional[str] = None,
    tolleranza: int = TOLLERANZA_FRAME,
    decodifica: bool = True,
) -> dict[str, Any]:
    """La clip è quella che il piano dichiara? Ogni «no» ha il suo motivo."""
    misura = misura_clip(clip, decodifica=decodifica)
    motivi: list[str] = []
    if not misura["esiste"]:
        motivi.append("assente")
    elif not misura["leggibile"]:
        motivi.append("non_leggibile")
    else:
        decodificati = misura["frame_decodificati"]
        if decodificati is not None and abs(int(decodificati) - int(attesi_frame)) > tolleranza:
            motivi.append("frame_diversi")
        if fps is not None and misura["fps"] and abs(float(misura["fps"]) - float(fps)) > 0.01:
            motivi.append("fps_diverso")
        if larghezza is not None and misura["larghezza"] and int(misura["larghezza"]) != int(larghezza):
            motivi.append("dimensioni_diverse")
        if altezza is not None and misura["altezza"] and int(misura["altezza"]) != int(altezza):
            motivi.append("dimensioni_diverse")
        if misura["codec"] and misura["codec"] != "h264":
            motivi.append("codec_diverso")

    contrassegno = leggi_contrassegno(clip)
    if contrassegno is None:
        motivi.append("non_tracciata")
    else:
        if sorgente_sha and contrassegno.get("sorgente_sha") and contrassegno["sorgente_sha"] != sorgente_sha:
            motivi.append("sorgente_diversa")
        if eseguibile_sha and contrassegno.get("eseguibile_sha") and contrassegno["eseguibile_sha"] != eseguibile_sha:
            motivi.append("eseguibile_diverso")

    return {
        "valida": not motivi,
        "motivi": motivi,
        "spiegazione": [MOTIVI.get(m, m) for m in motivi],
        "misura": misura,
        "contrassegno": contrassegno,
    }


def diagnosi_frame(
    *,
    attesi: Optional[int],
    clip: Optional[int],
    finale: Optional[int],
    tolleranza: int = TOLLERANZA_FRAME,
) -> dict[str, Any]:
    """In quale stadio si perdono i fotogrammi: nel piano, nelle clip o nel montaggio.

    ``stadio`` vale ``nessuno`` quando i tre numeri coincidono, altrimenti il primo
    punto in cui divergono: ``piano`` (le clip non coprono il piano), ``clip``
    (una clip è più corta di quello che dichiara) o ``montaggio`` (le clip sono
    giuste ma il file finale no).
    """
    numeri = {"attesi": attesi, "clip": clip, "finale": finale}
    mancanti = [chiave for chiave, valore in numeri.items() if valore is None]
    if mancanti:
        return {
            "coerente": False,
            "stadio": "non_misurabile",
            "dettaglio": f"numeri mancanti: {', '.join(mancanti)}",
            **numeri,
        }
    attesi_i, clip_i, finale_i = int(attesi), int(clip), int(finale)
    if abs(clip_i - attesi_i) > tolleranza:
        stadio = "clip"
        dettaglio = (
            f"le clip sommano {clip_i} fotogrammi, il piano ne dichiara {attesi_i}: "
            f"differenza {clip_i - attesi_i}"
        )
    elif abs(finale_i - attesi_i) > tolleranza:
        stadio = "montaggio"
        dettaglio = (
            f"le clip sono coerenti ({clip_i}) ma il file finale ha {finale_i} fotogrammi: "
            f"differenza {finale_i - attesi_i}. Cause tipiche da verificare in ordine: "
            "(1) INPUT_CORTO — una clip rigenerata mentre il mux la leggeva (scrittura non atomica); "
            "(2) SEGNALE — ffmpeg terminato in anticipo da un segnale gestito (SIGINT/SIGTERM) o dalla "
            "stdin ereditata (controllare `montaggio_ffmpeg.log`: evento, pid, segnale, env_ammesse); "
            "(3) CONCORRENZA — un secondo processo ffmpeg ha scritto sullo stesso output (controllare i lock "
            "`.kora_produzione.lock` e `montaggio_ffmpeg.log`). La misura vale come prova, non come verdetto sulle cause."
        )
    else:
        stadio = "nessuno"
        dettaglio = f"{finale_i} fotogrammi: piano, clip e finale coincidono"
    return {"coerente": stadio == "nessuno", "stadio": stadio, "dettaglio": dettaglio, **numeri}


class AnomaliaInputPrecheck(RuntimeError):
    """Un input del montaggio non corrisponde più a ciò che lo ha prodotto.

    RC5.2 (P2): sollevata **prima** del lancio di ffmpeg quando la verifica
    degli input fallisce (contrassegno assente/diverso, `valida()` con motivi,
    byte/mtime/sha256 cambiati tra le due istantanee). Il montaggio non parte.
    """
