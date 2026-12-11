"""Motore voce locale Kokoro-82M (Apache 2.0) — adattatore per KORA Studio Light.

Kokoro **affianca** ElevenLabs, non lo sostituisce: ElevenLabs resta nella catena,
Kokoro è il motore predefinito perché costa zero per chiamata.

Questo modulo è volutamente sottile e **non importa `kora_tts` all'avvio**: il
modulo si carica solo quando serve, così l'app parte anche su una macchina dove
il motore locale non è installato (e in quel caso la catena esistente resta al
suo posto, con la sostituzione dichiarata come sempre in KORA).

Contratto usato (INTEGRAZIONE.md v4):

    voce = VoceKora()                              # im_nicola, fp32, stessa_voce=True
    manifest, audio = voce.produci(frasi, percorso_mp3=..., durata_reel=...)

    manifest -> {engine, voice, stessa_voce, total_duration, speed,
                 adattamento_durata, segments:[{text, lang, voice, duration,
                 start, end, pause_after}], mp3}
    impronta(testo, voce, lang, speed, variante) -> 20 caratteri esadecimali

Nessun parametro artistico viene scelto qui: voce, variante, timbro del payoff e
pause sono i default del modulo (già approvati all'ascolto). Non esiste alcun
menu, alcun interruttore e nessuna conferma da chiedere all'utente.
"""

from __future__ import annotations

import importlib
import os
from pathlib import Path
from typing import Any, Iterable, Optional

#: file indispensabili perché il motore possa lavorare (leggono il modello)
FILE_MODELLO = ("voices-v1.0.bin",)
FILE_ONNX = ("kokoro-v1.0.onnx", "kokoro-v1.0.int8.onnx")


class KokoroNonDisponibile(RuntimeError):
    """Modulo o pesi mancanti: la catena esistente resta al suo posto."""


class ErroreDurataVoce(ValueError):
    """Il testo non entra nella durata vincolante del reel.

    Va mostrato nel preflight **prima** del render: un reel fuori tema scoperto
    a fine montaggio è esattamente ciò che la durata vincolante evita.
    """


# --------------------------------------------------------------------------- #
# Dove stanno modulo e pesi
# --------------------------------------------------------------------------- #
def cartelle_candidate(dati_app: Optional[Path] = None) -> list[Path]:
    """Cartelle in cui cercare i pesi, in ordine di priorità.

    I pesi (~337 MB) non stanno nel repository: si cercano dove l'utente li ha
    già scaricati e, se serve, accanto ai dati dell'app.
    """
    candidate: list[Path] = []
    env = os.environ.get("KORA_TTS_DIR")
    if env:
        candidate.append(Path(env).expanduser())
    casa = Path.home()
    candidate += [
        casa / "Downloads" / "kora_tts_voce" / "modelli-tts",
        casa / "Downloads" / "kora_tts_voce",
        casa / "modelli-tts",
    ]
    if dati_app is not None:
        candidate.append(Path(dati_app).expanduser().parent / "modelli-tts")
    return candidate


def _cartella_con_pesi(candidate: Iterable[Path]) -> Optional[Path]:
    for cartella in candidate:
        try:
            if not cartella.is_dir():
                continue
            nomi = {p.name for p in cartella.iterdir() if p.is_file()}
        except OSError:
            continue
        if any(f in nomi for f in FILE_ONNX) and all(f in nomi for f in FILE_MODELLO):
            return cartella
    return None


def _carica_modulo(dati_app: Optional[Path] = None):
    """Importa `kora_tts` (una volta) e punta KORA_TTS_DIR sui pesi trovati."""
    cartella = _cartella_con_pesi(cartelle_candidate(dati_app))
    if cartella is not None and not os.environ.get("KORA_TTS_DIR"):
        os.environ["KORA_TTS_DIR"] = str(cartella)
    try:
        return importlib.import_module("kora_tts")
    except Exception as exc:  # ImportError, ma anche errori di import interni
        raise KokoroNonDisponibile(
            "Motore voce locale non disponibile: kora_tts.py non è importabile "
            f"({type(exc).__name__}: {exc}). Kokoro resta spento, la voce usa la "
            "catena esistente (ElevenLabs o le altre sorgenti configurate)."
        ) from exc


#: un'istanza per processo: il modello ONNX si carica in ~1,5 s e resta in memoria
_MOTORE: Any = None


def motore(dati_app: Optional[Path] = None):
    """Restituisce l'istanza unica di `VoceKora()` (default approvati)."""
    global _MOTORE
    if _MOTORE is not None:
        return _MOTORE
    modulo = _carica_modulo(dati_app)
    try:
        voce = modulo.VoceKora()  # nessun parametro: i default sono quelli approvati
    except Exception as exc:
        raise KokoroNonDisponibile(f"VoceKora() non istanziabile: {exc}") from exc
    _MOTORE = voce
    return voce


def disponibile(dati_app: Optional[Path] = None) -> tuple[bool, str]:
    """(disponibile, motivo) — non solleva mai: serve al preflight e ai log."""
    try:
        voce = motore(dati_app)
    except KokoroNonDisponibile as exc:
        return False, str(exc)
    presenti = getattr(voce, "modelli_presenti", None)
    if callable(presenti) and not presenti():
        return False, (
            "Pesi Kokoro mancanti: scaricali con `python kora_tts.py --scarica-modello` "
            "oppure imposta KORA_TTS_DIR sulla cartella che li contiene."
        )
    return True, "Kokoro disponibile (motore locale, costo zero per chiamata)."


def azzera_cache_motore() -> None:
    """Solo per i test: dimentica l'istanza tenuta in memoria."""
    global _MOTORE
    _MOTORE = None


# --------------------------------------------------------------------------- #
# Sintesi
# --------------------------------------------------------------------------- #
def _spezza(modulo, frasi: list[str]) -> list[str]:
    """Le frasi arrivano già dal chiamante; se vuote si spezza il testo unico."""
    pulite = [f.strip() for f in frasi if (f or "").strip()]
    if pulite:
        return pulite
    raise ValueError("Nessuna frase da sintetizzare: la fonte unica del testo è vuota.")


def produci_reel(
    frasi: list[str],
    *,
    percorso_mp3: Optional[Path] = None,
    percorso_wav: Optional[Path] = None,
    durata_reel: Optional[float] = None,
    reel_id: str = "reel",
    dati_app: Optional[Path] = None,
) -> dict[str, Any]:
    """Genera la voce del reel e restituisce il manifest con i tempi.

    `lingue` non viene passato: il modulo le rileva da sé, e il payoff inglese
    resta sulla stessa voce con la propria fonetica (`stessa_voce=True`, default
    approvato all'ascolto).

    Solleva `ErroreDurataVoce` se il testo non entra nella durata vincolante:
    il chiamante deve mostrarlo nel preflight, non a render fatto.
    """
    voce = motore(dati_app)
    pezzi = _spezza(None, frasi)
    kwargs: dict[str, Any] = {"reel_id": reel_id}
    if percorso_mp3 is not None:
        kwargs["percorso_mp3"] = str(percorso_mp3)
    if percorso_wav is not None:
        kwargs["percorso_wav"] = str(percorso_wav)
    if durata_reel is not None:
        kwargs["durata_reel"] = float(durata_reel)
    try:
        risultato = voce.produci(pezzi, **kwargs)
    except ValueError as exc:
        # il modulo alza ValueError quando servirebbe una velocità irrealistica
        raise ErroreDurataVoce(str(exc)) from exc
    except KokoroNonDisponibile:
        raise
    except Exception as exc:
        raise KokoroNonDisponibile(f"Generazione Kokoro fallita: {exc}") from exc

    manifest = risultato[0] if isinstance(risultato, tuple) else risultato
    if not isinstance(manifest, dict):
        raise KokoroNonDisponibile("Il motore non ha restituito un manifest leggibile.")
    return manifest


def impronta_audio(
    testo: str,
    *,
    voce: Optional[str] = None,
    lingua: str = "it",
    speed: float = 1.0,
    variante: Optional[str] = None,
    dati_app: Optional[Path] = None,
) -> str:
    """Chiave di cache della v3.3: **la stessa** funzione del modulo, non una seconda.

    Include voce, lingua, velocità e variante del modello: cambiare il trattamento
    del payoff o passare da int8 a fp32 cambia l'impronta e non riusa audio vecchio.
    """
    modulo = _carica_modulo(dati_app)
    voce = voce or os.environ.get("KORA_TTS_VOICE") or getattr(modulo, "VOCE_DEFAULT", "im_nicola")
    variante = variante or os.environ.get("KORA_TTS_VARIANTE") or "fp32"
    return modulo.impronta(testo, voce, lingua, speed, variante)


# --------------------------------------------------------------------------- #
# Manifest -> scene
# --------------------------------------------------------------------------- #
def durate_per_frase(manifest: dict[str, Any], numero_frasi: int | None = None) -> list[dict[str, float]]:
    """Una voce per frase, nell'ordine in cui è stata sintetizzata.

    `produci()` sintetizza una frase per volta e le concatena: i segmenti del
    manifest sono quindi 1:1 con le frasi passate. Niente ripartizione
    proporzionale, niente stime: i tempi vengono da chi ha generato l'audio.
    """
    segmenti = list(manifest.get("segments") or [])
    if numero_frasi is not None and len(segmenti) != numero_frasi:
        raise ValueError(
            f"Il manifest dichiara {len(segmenti)} segmenti per {numero_frasi} frasi: "
            "i tempi non sono affidabili, la scena non va sincronizzata a caso."
        )
    return [
        {
            "duration": float(s.get("duration") or 0.0),
            "start": float(s.get("start") or 0.0),
            "end": float(s.get("end") or 0.0),
            "pause_after": float(s.get("pause_after") or 0.0),
        }
        for s in segmenti
    ]


def durate_per_scena(
    manifest: dict[str, Any],
    frasi_per_scena: list[int],
) -> dict[int, float]:
    """Durata vocale di ogni scena (numerata da 1) dalle frasi che le appartengono.

    `frasi_per_scena[i]` = quante frasi del reel appartengono alla scena i+1,
    nell'ordine di montaggio: la stessa sequenza usata per generare l'audio.
    """
    frase = durate_per_frase(manifest)
    if sum(frasi_per_scena) != len(frase):
        raise ValueError(
            f"Le frasi per scena sommano {sum(frasi_per_scena)} ma il manifest ne ha "
            f"{len(frase)}: la sequenza del testo non coincide con quella dell'audio."
        )
    per_scena: dict[int, float] = {}
    cursore = 0
    for indice, quante in enumerate(frasi_per_scena, start=1):
        totale = 0.0
        for _ in range(quante):
            totale += frase[cursore]["duration"] + frase[cursore]["pause_after"]
            cursore += 1
        per_scena[indice] = round(totale, 3)
    return per_scena


def messaggio_preflight(errore: ErroreDurataVoce) -> str:
    """Testo pronto per il preflight esistente, in italiano e con il rimedio."""
    return (
        "La voce non entra nella durata del reel: "
        f"{errore}. Riduci il testo (taglia almeno una frase) oppure allunga la "
        "durata del reel. KORA non accorcia la voce oltre il limite perché il "
        "risultato suonerebbe affrettato."
    )


def genere_voce_default() -> str:
    """Genere della voce Kokoro in uso ("masculine"/"feminine"/"").

    Kokoro v1.0 per l'italiano offre due voci: `im_nicola` (maschile, default
    approvato) e `if_sara` (femminile). Il profilo scelto dall'utente deve
    corrispondere: se chiede Tiziana non si usa una voce maschile.
    """
    voce = (os.environ.get("KORA_TTS_VOICE") or getattr(_carica_modulo(None), "VOCE_DEFAULT", "im_nicola")).strip()
    if voce.startswith("im_"):
        return "masculine"
    if voce.startswith("if_"):
        return "feminine"
    return ""


def frasi_di(testo: str, dati_app: Optional[Path] = None) -> list[str]:
    """Spezza il testo in frasi **con la funzione del motore** (stessa prosodia).

    Se il modulo non c'è, il chiamante usa il proprio spezzatore: qui non si
    reinventa niente.
    """
    modulo = _carica_modulo(dati_app)
    return list(modulo.spezza(testo or ""))


def sintetizza_scena(
    testo: str,
    *,
    percorso_wav: Path,
    dati_app: Optional[Path] = None,
) -> dict[str, Any]:
    """Voce di **una** scena: il testo viene spezzato in frasi e concatenato dal motore.

    È la forma che serve a KORA: le scene si agganciano alle frasi, e la cache per
    segmento (CACHE_DIR/voice_segments) resta la stessa di sempre — cambia solo la
    chiave, che è `impronta()` del motore.
    """
    frasi = frasi_di(testo, dati_app)
    manifest = produci_reel(frasi, percorso_wav=percorso_wav, reel_id="scena")
    return manifest


def chiave_scena(
    testo: str,
    *,
    lingua: Optional[str] = None,
    dati_app: Optional[Path] = None,
) -> str:
    """Chiave di cache per la scena: l'impronta del motore, non un secondo schema."""
    modulo = _carica_modulo(dati_app)
    lingua = lingua or modulo.lingua_di(testo or "")
    return impronta_audio(testo, lingua=lingua, dati_app=dati_app)
