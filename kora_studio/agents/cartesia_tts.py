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


def _genere_dichiarato(profilo: str) -> str:
    """Genere dalla configurazione (Motori o ambiente): nessuna deduzione, nessuna ricorsione."""
    nome = (profilo or "").strip().lower()
    try:
        from kora_studio import prefs

        da_motori = prefs.genere_cartesia(nome)
    except Exception:
        da_motori = ""
    if da_motori:
        return da_motori
    specifico = (os.environ.get(f"KORA_CARTESIA_VOICE_GENERE_{nome.upper()}") or "").strip()
    if specifico:
        return specifico.lower()
    return GENERE_VOCE_DEFAULT


def _genere_effettivo(profilo: str, voice_id: str) -> str:
    """Genere dichiarato; se non c'è, si deduce solo per la voce predefinita."""
    dichiarato = _genere_dichiarato(profilo)
    if dichiarato:
        return dichiarato
    return GENERE_VOCE_IT_DEFAULT if (voice_id or "").strip() == VOCE_IT_DEFAULT else ""


def risolvi_voce(profilo: str = "") -> dict[str, Any]:
    """**Unica fonte autorevole** del Voice ID Cartesia di un profilo.

    Tutti i punti dell'applicazione (pannello Motori, anteprima, voiceover
    automatico, firma sonora, produzione da JSON, preflight, rendering) passano
    da qui: un solo ordine di risoluzione, un solo significato di «voce del
    profilo». Se il Voice ID viene salvato in Motori, è immediatamente
    disponibile ovunque, senza riavvii e senza configurazioni duplicate.

    Ordine: Motori (`kora_data/settings/motori.json`) →
    `KORA_CARTESIA_VOICE_<PROFILO>` → `KORA_CARTESIA_VOICE_ID` → voce
    predefinita dell'account. `origine` dice sempre da dove arriva il valore,
    così l'interfaccia lo mostra invece di indovinarlo.
    """
    nome = (profilo or "").strip().lower()

    def esito(voice_id: str, origine: str, dichiarata: bool, motivo: str) -> dict[str, Any]:
        return {
            "profilo": nome,
            "voice_id": (voice_id or "").strip(),
            "origine": origine,
            "dichiarata": bool(dichiarata),
            "genere": _genere_effettivo(nome, voice_id),
            "modello": modello(),
            "motivo": motivo,
        }

    da_motori = ""
    try:
        da_motori = _da_preferenze(nome)
    except Exception:  # preferenze illeggibili: non è un errore fatale
        da_motori = ""
    if da_motori:
        return esito(da_motori, "motori", True, "voce scelta in KORA → Motori → Cartesia")

    chiave = f"KORA_CARTESIA_VOICE_{nome.upper()}"
    da_profilo = (os.environ.get(chiave) or "").strip()
    if da_profilo:
        return esito(da_profilo, "ambiente:profilo", False, f"impostata dalla variabile {chiave}")

    da_ambiente = (os.environ.get("KORA_CARTESIA_VOICE_ID") or "").strip()
    if da_ambiente:
        return esito(da_ambiente, "ambiente:generale", False, "impostata da KORA_CARTESIA_VOICE_ID")

    return esito(
        VOCE_IT_DEFAULT,
        "predefinita",
        False,
        "nessuna voce scelta in Motori: si usa la voce predefinita dell'account",
    )


def voce_per_profilo(profilo: str = "") -> str:
    """Voice id per un profilo (brando, tiziana, felice…).

    Compatibilità: resta il nome storico, ma il valore arriva solo da
    `risolvi_voce`, che è l'unica funzione che decide.
    """
    return str(risolvi_voce(profilo).get("voice_id") or "")


#: genere della voce italiana predefinita (`c8403b5c…`): maschile, verificato
#: dall'utente il 10/12/2026. Serve a non assegnarla a un profilo femminile.
GENERE_VOCE_IT_DEFAULT = "masculine"


def genere_voce(profilo: str = "") -> str:
    """Genere della voce usata per quel profilo (`""` se sconosciuto).

    Prima la dichiarazione esplicita (Motori o ambiente); solo se manca si
    deduce dal fatto che la voce sia quella predefinita dell'account.
    """
    dichiarato = _genere_dichiarato(profilo)
    if dichiarato:
        return dichiarato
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
    emotion: Optional[str] = None,
) -> dict[str, Any]:
    """Corpo della richiesta `/tts/bytes` (funzione pura, verificabile nei test).

    Non è una seconda implementazione: delega all'unico adapter, così velocità,
    emozione e pulizia del testo hanno un solo comportamento in tutta l'app.
    """
    from kora_studio.agents import cartesia_client as cc

    if not (testo or "").strip():
        raise ValueError("Testo vuoto: niente da sintetizzare.")
    impostazioni = cc.CartesiaSettings(
        api_key="",
        model=(model_id or modello()).strip(),
        language=(language or "it").strip(),
        sample_rate=int(sample_rate),
        bit_rate=int(bit_rate),
    )
    client = cc.CartesiaClient(impostazioni)
    return client.payload(
        testo,
        voice_id=(voice_id or voce_per_profilo()).strip(),
        speed=velocita() if speed is None else speed,
        emotion=emotion,
    )


def intestazioni(api_key: str, model_id: Optional[str] = None) -> dict[str, str]:
    return {
        "X-API-Key": (api_key or "").strip(),
        "Cartesia-Version": versione_api(model_id),
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }


def _client(api_key: Optional[str] = None, **override: Any):
    """Costruisce l'unico adapter Cartesia con la configurazione corrente di KORA."""
    from kora_studio.agents import cartesia_client as cc

    impostazioni = cc.CartesiaSettings.da_ambiente(api_key=api_key)
    for chiave, valore in override.items():
        if valore is not None:
            setattr(impostazioni, chiave, valore)
    return cc.CartesiaClient(impostazioni)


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
    emotion: Optional[str] = None,
) -> Path:
    """Genera l'MP3 della frase e lo scrive in `dest`.

    Da 3.7.0 il lavoro vero lo fa `agents/cartesia_client.py`: retry controllati,
    errori tipizzati, scrittura atomica, misura della durata e cache SHA-256.
    Qui resta la compatibilità con i chiamanti storici.
    """
    from kora_studio.agents import cartesia_client as cc

    pronto, motivo = disponibile(api_key)
    if not pronto:
        raise CartesiaNonDisponibile(motivo)

    client = _client(api_key, model=model_id, language=language, timeout=timeout)
    try:
        esito = client.sintetizza(
            testo,
            Path(dest),
            voice_id=voice_id or voce_per_profilo(),
            speed=speed,
            emotion=emotion,
        )
    except cc.CartesiaError as exc:
        raise CartesiaNonDisponibile(str(exc)) from exc
    return esito.percorso


def elenca_voci(api_key: Optional[str] = None, timeout: float = 30.0) -> list[dict[str, Any]]:
    """Voci disponibili sull'account Cartesia (per sceglierne una dal pannello Motori).

    Passa dall'adapter unico: stessi errori tipizzati, stessi retry, stessa
    intestazione `Cartesia-Version`. Restituisce solo i campi utili all'interfaccia.
    """
    from kora_studio.agents import cartesia_client as cc

    chiave = (api_key or os.environ.get("CARTESIA_API_KEY") or "").strip()
    pronto, motivo = disponibile(chiave)
    if not pronto:
        raise CartesiaNonDisponibile(motivo)
    try:
        return _client(chiave, timeout=timeout).voci()
    except cc.CartesiaError as exc:
        raise CartesiaNonDisponibile(str(exc)) from exc


def diagnostica(api_key: Optional[str] = None) -> dict[str, Any]:
    """Stato del provider per l'interfaccia: non solleva mai."""
    from kora_studio.agents import cartesia_client as cc

    chiave = (api_key or os.environ.get("CARTESIA_API_KEY") or "").strip()
    try:
        client = _client(chiave)
    except Exception as exc:  # configurazione illeggibile
        return {"ok": False, "configurata": bool(chiave), "raggiungibile": False, "errore": str(exc)}
    stato = client.stato()
    stato["voce_predefinita"] = voce_per_profilo()
    stato["voci_profili"] = {
        profilo: voce_per_profilo(profilo) for profilo in ("brando", "tiziana", "felice")
    }
    return stato


def stima_costo_eur(numero_caratteri: int, per_1k_caratteri_eur: float = 0.05) -> float:
    """Stima prudente per il Cost Guard (dichiarata anche nel catalogo provider)."""
    return round(max(0.01, (max(0, numero_caratteri) / 1000.0) * per_1k_caratteri_eur), 4)
