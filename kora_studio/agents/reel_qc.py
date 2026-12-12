"""3.7.0 — controllo qualità di un Reel: PASS / FAIL / WARNING / NOT TESTED.

Il QC di 3.6.x verificava che il file esistesse e poco altro; un MP4 muto poteva
passare. Qui ogni controllo ha un esito esplicito e **NOT TESTED** non è un PASS:
se FFmpeg non c'è, il controllo non è stato fatto e lo dice.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable, Optional

from kora_studio.agents import audio_qc
from kora_studio.media_tools import probe_media

PASS = "PASS"
FAIL = "FAIL"
WARNING = "WARNING"
NOT_TESTED = "NOT TESTED"


def _controllo(nome: str, esito: str, dettaglio: str, *, critico: bool = False) -> dict[str, Any]:
    return {"controllo": nome, "esito": esito, "dettaglio": dettaglio, "critico": critico}


def _streams(percorso: Path) -> list[dict[str, Any]]:
    try:
        return list((probe_media(Path(percorso)) or {}).get("streams") or [])
    except Exception:
        return []


def _rapporto_fps(valore: Any) -> float:
    testo = str(valore or "0/1")
    if "/" in testo:
        num, _, den = testo.partition("/")
        try:
            return float(num) / float(den or 1)
        except (TypeError, ValueError):
            return 0.0
    try:
        return float(testo)
    except (TypeError, ValueError):
        return 0.0


def qc_reel(
    mp4_path: Path,
    *,
    scenes: Iterable[Any] = (),
    expected_duration_sec: float = 0.0,
    atteso_audio: bool = True,
    testi_richiesti: int = 0,
    testi_disegnati: Optional[int] = None,
    logo_richiesto: bool = False,
    logo_originale: Optional[str] = None,
    fps: int = 25,
    larghezza: int = 1080,
    altezza: int = 1920,
    tolleranza_durata: float = 0.35,
    testi_contrasto: Optional[dict[str, Any]] = None,
    firma: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Esito completo del Reel, pronto per il report di accettazione."""
    percorso = Path(mp4_path)
    controlli: list[dict[str, Any]] = []

    if not percorso.is_file():
        controlli.append(_controllo("File esportato", FAIL, f"Non esiste: {percorso}", critico=True))
        return _riepiloga(controlli, percorso)

    dimensione = percorso.stat().st_size
    controlli.append(
        _controllo(
            "File esportato",
            PASS if dimensione > 1_000 else FAIL,
            f"{dimensione / 1_048_576:.2f} MB",
            critico=True,
        )
    )

    stream = _streams(percorso)
    video = [s for s in stream if s.get("codec_type") == "video"]
    if not stream:
        controlli.append(_controllo("Integrità video", NOT_TESTED, "FFprobe non disponibile", critico=True))
    elif not video:
        controlli.append(_controllo("Integrità video", FAIL, "Nessuno stream video", critico=True))
    else:
        controlli.append(
            _controllo("Integrità video", PASS, f"codec {video[0].get('codec_name')}", critico=True)
        )
        larg = int(video[0].get("width") or 0)
        alt = int(video[0].get("height") or 0)
        controlli.append(
            _controllo(
                "Risoluzione",
                PASS if (larg, alt) == (larghezza, altezza) else FAIL,
                f"{larg}×{alt} (atteso {larghezza}×{altezza})",
                critico=True,
            )
        )
        fps_reale = _rapporto_fps(video[0].get("r_frame_rate") or video[0].get("avg_frame_rate"))
        controlli.append(
            _controllo(
                "Frame rate",
                PASS if abs(fps_reale - fps) < 0.5 else FAIL,
                f"{fps_reale:.2f} fps (atteso {fps})",
                critico=True,
            )
        )

    durata = audio_qc.durata_file(percorso)
    if durata <= 0:
        controlli.append(_controllo("Durata", NOT_TESTED, "Durata non misurabile", critico=True))
    elif expected_duration_sec <= 0:
        controlli.append(_controllo("Durata", WARNING, f"{durata:.2f} s, attesa non dichiarata"))
    else:
        scarto = abs(durata - float(expected_duration_sec))
        controlli.append(
            _controllo(
                "Durata",
                PASS if scarto <= tolleranza_durata else FAIL,
                f"{durata:.2f} s (attesi {float(expected_duration_sec):.2f} s, scarto {scarto:.2f} s)",
                critico=True,
            )
        )

    scene = list(scenes)
    if not scene:
        controlli.append(_controllo("Numero di scene", WARNING, "Storyboard non fornito al QC"))
    else:
        controlli.append(_controllo("Numero di scene", PASS, f"{len(scene)} scene"))

    # --- audio: la presenza dello stream non basta --------------------------- #
    audio = audio_qc.verifica_audio(percorso, atteso_audio=atteso_audio)
    if audio["stato"] == "ok":
        controlli.append(_controllo("Audio udibile", PASS, audio["messaggio"], critico=True))
    elif not atteso_audio and audio["stato"] in ("non_richiesto", "assente", "muto"):
        # silenzio dichiarato: nessuna traccia è il risultato giusto, non un difetto
        controlli.append(
            _controllo("Audio", PASS, "Reel muto come dichiarato (nessuna traccia richiesta)")
        )
    elif audio["stato"] in ("muto", "assente"):
        controlli.append(_controllo("Audio udibile", FAIL, audio["messaggio"], critico=True))
    else:
        controlli.append(_controllo("Audio udibile", NOT_TESTED, audio["messaggio"], critico=True))

    sincronia = audio_qc.sincronia_audio_video(percorso)
    if sincronia.get("ok") is None:
        controlli.append(_controllo("Sincronia audio/video", NOT_TESTED, sincronia.get("messaggio", "")))
    else:
        controlli.append(
            _controllo(
                "Sincronia audio/video",
                PASS if sincronia["ok"] else FAIL,
                sincronia["messaggio"],
            )
        )

    # --- testi editoriali ---------------------------------------------------- #
    if testi_richiesti <= 0:
        controlli.append(_controllo("Testi a schermo", PASS, "Nessun testo richiesto dal Reel"))
    elif testi_disegnati is None:
        controlli.append(
            _controllo("Testi a schermo", NOT_TESTED, f"{testi_richiesti} richiesti, disegno non dichiarato")
        )
    else:
        controlli.append(
            _controllo(
                "Testi a schermo",
                PASS if testi_disegnati >= testi_richiesti else FAIL,
                f"{testi_disegnati} disegnati su {testi_richiesti} richiesti",
                critico=True,
            )
        )

    # --- leggibilità dei testi (3.7.1) -------------------------------------- #
    if testi_richiesti <= 0:
        pass
    elif not testi_contrasto or not testi_contrasto.get("stili"):
        controlli.append(
            _controllo(
                "Contrasto testi",
                NOT_TESTED,
                "nessuna misura di luminanza disponibile: il contrasto non è stato verificato",
            )
        )
    else:
        riassunto = testi_contrasto.get("riassunto") or {}
        misurati = int(riassunto.get("misurati") or 0)
        sotto = int(riassunto.get("sotto_soglia") or 0)
        peggiore = riassunto.get("rapporto_peggiore")
        minimo = float(riassunto.get("rapporto_minimo") or 4.5)
        if misurati == 0:
            controlli.append(
                _controllo(
                    "Contrasto testi",
                    NOT_TESTED,
                    "testi disegnati ma nessun fondo misurabile (sorgente assente)",
                )
            )
        elif sotto == 0:
            controlli.append(
                _controllo(
                    "Contrasto testi",
                    PASS,
                    f"{misurati} testi misurati, peggiore {peggiore}:1 (soglia {minimo:g}:1)",
                )
            )
        else:
            controlli.append(
                _controllo(
                    "Contrasto testi",
                    WARNING,
                    f"{sotto} testi su {misurati} sotto {minimo:g}:1 (peggiore {peggiore}:1): "
                    "serve un intervento manuale",
                )
            )

    # --- firma sonora (3.7.1) ----------------------------------------------- #
    if firma is not None:
        richiesta = bool(firma.get("richiesta"))
        montata = bool(firma.get("montata"))
        if not richiesta:
            controlli.append(_controllo("Firma sonora", PASS, "non richiesta dal progetto"))
        elif montata:
            controlli.append(
                _controllo(
                    "Firma sonora",
                    PASS,
                    f"«{firma.get('testo') or 'KORA. The Art of Being.'}» montata in {firma.get('posizione') or 'outro'} "
                    f"({firma.get('durata_sec')} s, asset riusato: {'sì' if firma.get('riuso') else 'no'})",
                )
            )
        else:
            controlli.append(
                _controllo(
                    "Firma sonora",
                    WARNING,
                    f"richiesta ma non montata: {firma.get('motivo') or 'asset non disponibile'}",
                )
            )

    if logo_richiesto:
        if logo_originale:
            controlli.append(
                _controllo(
                    "Logo originale",
                    PASS,
                    f"la scena finale monta il logo originale del Vault: {logo_originale}",
                    critico=True,
                )
            )
        else:
            controlli.append(
                _controllo(
                    "Logo originale",
                    WARNING,
                    "logo presente nel Vault ma non montato nella scena finale",
                    critico=True,
                )
            )
        controlli.append(
            _controllo(
                "Impaginazione logo",
                NOT_TESTED,
                "Dimensione e posizione del logo nel fotogramma vanno guardate: nessun test automatico",
            )
        )

    return _riepiloga(controlli, percorso, durata=durata)


def _riepiloga(controlli: list[dict[str, Any]], percorso: Path, durata: float = 0.0) -> dict[str, Any]:
    fail = [c for c in controlli if c["esito"] == FAIL]
    warning = [c for c in controlli if c["esito"] == WARNING]
    non_testati = [c for c in controlli if c["esito"] == NOT_TESTED]
    critici_falliti = [c for c in fail if c["critico"]]
    pronto = not critici_falliti
    return {
        "file": str(percorso),
        "durata_sec": durata,
        "pronto_per_pubblicazione": pronto,
        "esito": FAIL if fail else (WARNING if (warning or non_testati) else PASS),
        "controlli": controlli,
        "passati": [c["controllo"] for c in controlli if c["esito"] == PASS],
        "falliti": [{"controllo": c["controllo"], "dettaglio": c["dettaglio"]} for c in fail],
        "avvisi": [{"controllo": c["controllo"], "dettaglio": c["dettaglio"]} for c in warning],
        "non_testati": [{"controllo": c["controllo"], "dettaglio": c["dettaglio"]} for c in non_testati],
        "motivo_blocco": (
            "; ".join(f"{c['controllo']}: {c['dettaglio']}" for c in critici_falliti) if critici_falliti else ""
        ),
    }
