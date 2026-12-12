"""Cartesia (Sonic) — voce italiana via API, accanto a Kokoro e ElevenLabs.

Perché c'è: Edge TTS suona sintetico e non permette di scegliere davvero il timbro.
Cartesia espone voci con timbro naturale e un controllo esplicito della voce
(`voice.id`), quindi KORA può usare la voce italiana indicata dall'utente.

Regole di questa unità:
- nessuna rete all'import: la chiave e il modulo si toccano solo quando si sintetizza;
- nessun segreto stampato nei log o nei manifest;
- se manca la chiave o la chiamata fallisce, si alza `CartesiaNonDisponibile` con un
  messaggio leggibile: la catena vocale decide cosa fare, non questo modulo;
- il payload è costruito da una funzione pura (`costruisci_payload`) così è
  verificabile senza rete.

Endpoint e intestazioni seguono la documentazione pubblica Cartesia:
POST https://api.cartesia.ai/tts/bytes con `X-API-Key` e `Cartesia-Version`.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

API_URL = "https://api.cartesia.ai/tts/bytes"

#: versione dell'API per modello (Cartesia la richiede esplicita nell'header)
VERSIONE_API = {
    "sonic-3": "2025-04-16",
    "sonic-2": "2024-06-10",
}
VERSIONE_API_DEFAULT = "2024-06-10"

#: voce italiana scelta dall'utente (Cartesia voice id)
VOCE_IT_DEFAULT = "c8403b5c-6465-4396-9065-a440d376528a"

MODELLO_DEFAULT = "sonic-3"

#: genere dichiarato per profilo: serve al controllo «voce giusta per il profilo».
#: se non è dichiarato, il profilo accetta la voce di default.
GENERE_VOCE_DEFAULT = os.environ.get("KORA_CARTESIA_VOICE_GENERE", "").strip().lower()


class CartesiaNonDisponibile(RuntimeError):
    """Cartesia non è utilizzabile (chiave assente, rete, risposta non audio)."""


def modello() -> str:
    return (os.environ.get("KORA_CARTESIA_MODEL") or MODELLO_DEFAULT).strip()


def versione_api(model_id: Optional[str] = None) -> str:
    model = (model_id or modello()).strip()
    return VERSIONE_API.get(model, VERSIONE_API_DEFAULT)


def _da_preferenze(profilo: str) -> str:
    """Voce dichiarata in KORA → /motori (3.6.18). Nessun errore se il file manca."""
    try:
        from kora_studio import prefs

        return prefs.voce_cartesia(profilo)
    except Exception:
        return ""


def voce_per_profilo(profilo: str = "") -> str:
    """Voice id per un profilo (brando, tiziana, felice…).

    Ordine: `/motori` (motori.json) → `KORA_CARTESIA_VOICE_<PROFILO>` →
    `KORA_CARTESIA_VOICE_ID` → default. Così una voce femminile si assegna a
    Tiziana dall'interfaccia, senza toccare il codice e senza riavviare.
    """
    da_motori = _da_preferenze(profilo)
    if da_motori:
        return da_motori
    chiave = f"KORA_CARTESIA_VOICE_{(profilo or '').upper()}"
    for nome in (chiave, "KORA_CARTESIA_VOICE_ID"):
        valore = (os.environ.get(nome) or "").strip()
        if valore:
            return valore
    return VOCE_IT_DEFAULT


#: genere della voce italiana predefinita (`c8403b5c…`): maschile, verificato
#: dall'utente il 10/12/2026. Serve a non assegnarla a un profilo femminile.
GENERE_VOCE_IT_DEFAULT = "masculine"


def genere_voce(profilo: str = "") -> str:
    """Genere dichiarato della voce usata per quel profilo (`""` se sconosciuto)."""
    try:
        from kora_studio import prefs

        da_motori = prefs.genere_cartesia(profilo)
    except Exception:
        da_motori = ""
    if da_motori:
        return da_motori
    specifico = (os.environ.get(f"KORA_CARTESIA_VOICE_GENERE_{(profilo or '').upper()}") or "").strip()
    if specifico:
        return specifico.lower()
    if GENERE_VOCE_DEFAULT:
        return GENERE_VOCE_DEFAULT
    if voce_per_profilo(profilo) == VOCE_IT_DEFAULT:
        return GENERE_VOCE_IT_DEFAULT
    return ""


def disponibile(api_key: Optional[str]) -> tuple[bool, str]:
    """(pronto, motivo) — non fa chiamate di rete."""
    if not (api_key or "").strip():
        return False, (
            "Cartesia non configurata: apri KORA → Provider AI → «Cartesia Voice API», "
            "incolla la chiave e salva (oppure avvia con CARTESIA_API_KEY=...). "
            "Senza chiave la voce resta su Kokoro, che non costa nulla."
        )
    return True, f"Cartesia pronta (modello {modello()}, voce {voce_per_profilo()})."


def velocita() -> float:
    """Velocità di lettura (0.6–1.5). 1.0 = quella naturale della voce."""
    try:
        valore = float((os.environ.get("KORA_CARTESIA_SPEED") or "1.0").strip())
    except ValueError:
        return 1.0
    return min(1.5, max(0.6, valore))


def costruisci_payload(
    testo: str,
    *,
    voice_id: Optional[str] = None,
    language: str = "it",
    model_id: Optional[str] = None,
    sample_rate: int = 44100,
    bit_rate: int = 128000,
    speed: Optional[float] = None,
) -> dict[str, Any]:
    """Corpo della richiesta `/tts/bytes` (funzione pura, verificabile nei test)."""
    testo = (testo or "").strip()
    if not testo:
        raise ValueError("Testo vuoto: niente da sintetizzare.")
    payload: dict[str, Any] = {
        "model_id": (model_id or modello()).strip(),
        "transcript": testo,
        "voice": {"mode": "id", "id": (voice_id or voce_per_profilo()).strip()},
        "language": (language or "it").strip(),
        "output_format": {
            "container": "mp3",
            "sample_rate": int(sample_rate),
            "bit_rate": int(bit_rate),
        },
    }
    valore_speed = velocita() if speed is None else float(speed)
    if abs(valore_speed - 1.0) > 0.001:
        payload["generation_config"] = {"speed": round(valore_speed, 3)}
    return payload


def intestazioni(api_key: str, model_id: Optional[str] = None) -> dict[str, str]:
    return {
        "X-API-Key": (api_key or "").strip(),
        "Cartesia-Version": versione_api(model_id),
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }


def sintetizza(
    api_key: str,
    testo: str,
    dest: Path,
    *,
    voice_id: Optional[str] = None,
    language: str = "it",
    model_id: Optional[str] = None,
    speed: Optional[float] = None,
    timeout: float = 90.0,
) -> Path:
    """Genera l'MP3 della frase e lo scrive in `dest`. Solleva `CartesiaNonDisponibile`."""
    import requests

    pronto, motivo = disponibile(api_key)
    if not pronto:
        raise CartesiaNonDisponibile(motivo)

    payload = costruisci_payload(
        testo, voice_id=voice_id, language=language, model_id=model_id, speed=speed
    )
    try:
        risposta = requests.post(
            API_URL,
            headers=intestazioni(api_key, model_id),
            json=payload,
            timeout=timeout,
        )
    except Exception as exc:  # rete assente, DNS, timeout
        raise CartesiaNonDisponibile(f"Cartesia non raggiungibile: {exc}") from exc

    if risposta.status_code >= 400:
        dettaglio = ""
        try:
            dettaglio = risposta.text[:300]
        except Exception:
            dettaglio = ""
        raise CartesiaNonDisponibile(
            f"Cartesia ha risposto {risposta.status_code}: {dettaglio or 'nessun dettaglio'}"
        )

    contenuto = risposta.content or b""
    if len(contenuto) < 1000:
        raise CartesiaNonDisponibile(
            f"Cartesia ha restituito {len(contenuto)} byte: non è audio utilizzabile."
        )

    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(contenuto)
    return dest


def elenca_voci(api_key: Optional[str] = None, timeout: float = 30.0) -> list[dict[str, Any]]:
    """Voci disponibili sull'account Cartesia, per sceglierne una femminile.

    Serve a rispondere a «quale id ha una voce donna?» senza aprire il sito di
    Cartesia. Restituisce solo i campi utili; se la risposta è diversa da quella
    attesa, solleva `CartesiaNonDisponibile` con il motivo leggibile.
    """
    import requests

    chiave = (api_key or os.environ.get("CARTESIA_API_KEY") or "").strip()
    pronto, motivo = disponibile(chiave)
    if not pronto:
        raise CartesiaNonDisponibile(motivo)

    url = "https://api.cartesia.ai/voices"
    try:
        risposta = requests.get(
            url,
            headers={
                "X-API-Key": chiave,
                "Cartesia-Version": versione_api(),
                "Accept": "application/json",
            },
            params={"limit": 100},
            timeout=timeout,
        )
    except Exception as exc:
        raise CartesiaNonDisponibile(f"Cartesia non raggiungibile: {exc}") from exc

    if risposta.status_code >= 400:
        dettaglio = ""
        try:
            dettaglio = risposta.text[:300]
        except Exception:
            dettaglio = ""
        raise CartesiaNonDisponibile(
            f"Cartesia ha risposto {risposta.status_code} all'elenco voci: {dettaglio or 'nessun dettaglio'}"
        )

    try:
        corpo = risposta.json()
    except Exception as exc:
        raise CartesiaNonDisponibile("Cartesia ha restituito un elenco voci non leggibile.") from exc

    grezzo = corpo.get("data") if isinstance(corpo, dict) else corpo
    if not isinstance(grezzo, list):
        raise CartesiaNonDisponibile("Formato elenco voci inatteso: manca la lista delle voci.")

    voci: list[dict[str, Any]] = []
    for voce in grezzo:
        if not isinstance(voce, dict):
            continue
        identificativo = str(voce.get("id") or "").strip()
        if not identificativo:
            continue
        voci.append(
            {
                "id": identificativo,
                "nome": str(voce.get("name") or "").strip(),
                "genere": str(voce.get("gender") or "").strip().lower(),
                "lingua": str(voce.get("language") or "").strip(),
                "descrizione": str(voce.get("description") or "").strip()[:160],
                "pubblica": bool(voce.get("is_public")) if "is_public" in voce else None,
            }
        )
    return voci


def stima_costo_eur(numero_caratteri: int, per_1k_caratteri_eur: float = 0.05) -> float:
    """Stima prudente per il Cost Guard (dichiarata anche nel catalogo provider)."""
    return round(max(0.01, (max(0, numero_caratteri) / 1000.0) * per_1k_caratteri_eur), 4)
