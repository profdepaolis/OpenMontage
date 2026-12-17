"""3.7.0 — normalizzazione dei campi testuali dei concept (Errore 02).

Perché esiste: un motore AI esterno risponde spesso con una **lista** dove lo
schema prevede una **stringa** (`narrative_arc`, `visual_mood`). Pydantic, giustamente,
rifiuta la lista e la produzione si ferma con:

    Input should be a valid string  [type=string_type, input_value=[...], input_type=list]

Qui c'è una sola regola, applicata sia al validatore del modello sia al parser
della risposta AI: il contenuto non si butta e non si inventa, si unisce in una
stringa leggibile **nell'ordine dato**.

Nessuna dipendenza: questo modulo importa solo la libreria standard, così il
modello Pydantic può usarlo senza cicli.
"""

from __future__ import annotations

from typing import Any, Iterable

#: separatore usato quando la lista diventa una frase (leggibile a schermo e in voce)
SEPARATORE = " → "


def _stringa_pulita(valore: Any) -> str:
    if valore is None:
        return ""
    if isinstance(valore, str):
        return valore.strip()
    if isinstance(valore, bool):
        return ""  # un booleano qui non significa nulla: meglio vuoto che "True"
    if isinstance(valore, (int, float)):
        numero = float(valore)
        return str(int(numero)) if numero.is_integer() else str(valore)
    return ""


def testo_da_valore(valore: Any) -> str:
    """Trasforma qualsiasi valore *ragionevole* nella stringa che lo rappresenta.

    - stringa → la stringa, senza spazi ai bordi;
    - lista/tupla → elementi non vuoti uniti con ``→`` nell'ordine originale;
    - insieme → elementi ordinati alfabeticamente (un insieme non ha ordine: si
      sceglie quello stabile, così due esecuzioni danno lo stesso testo);
    - dizionario → valori testuali in ordine di chiave inserita;
    - numeri → la loro rappresentazione;
    - niente (None, booleano, oggetti strani) → stringa vuota.

    Non solleva mai: il chiamante deve poter proseguire con il resto del concept.
    """
    if isinstance(valore, (list, tuple)):
        parti = [p for p in (_stringa_pulita(v) for v in valore) if p]
        return SEPARATORE.join(parti)
    if isinstance(valore, (set, frozenset)):
        parti = sorted(p for p in (_stringa_pulita(v) for v in valore) if p)
        return SEPARATORE.join(parti)
    if isinstance(valore, dict):
        parti = [p for p in (_stringa_pulita(v) for v in valore.values()) if p]
        return SEPARATORE.join(parti)
    return _stringa_pulita(valore)


def lista_di_testi(valore: Any) -> list[str]:
    """Lista di stringhe pulite da qualsiasi ingresso (stringa singola inclusa)."""
    if valore in (None, ""):
        return []
    if isinstance(valore, str):
        singolo = valore.strip()
        return [singolo] if singolo else []
    if isinstance(valore, (list, tuple, set, frozenset)):
        elementi: Iterable[Any] = valore
        puliti = [p for p in (_stringa_pulita(v) for v in elementi) if p]
        return puliti if not isinstance(valore, (set, frozenset)) else sorted(puliti)
    if isinstance(valore, dict):
        return [p for p in (_stringa_pulita(v) for v in valore.values()) if p]
    singolo = _stringa_pulita(valore)
    return [singolo] if singolo else []


def normalizza_payload_concept(grezzo: dict[str, Any]) -> dict[str, Any]:
    """Copia del payload con i campi testuali già coerenti con lo schema.

    Si toccano solo i campi che nello schema sono stringhe o liste di stringhe:
    tutto il resto (durate, punteggi, richiesta creativa) passa invariato.
    """
    if not isinstance(grezzo, dict):
        return {}
    dati = dict(grezzo)
    for campo in CAMPI_TESTO:
        if campo in dati:
            dati[campo] = testo_da_valore(dati[campo])
    for campo in CAMPI_LISTA:
        if campo in dati:
            dati[campo] = lista_di_testi(dati[campo])
    return dati


#: campi di `CreativeConcept` che devono essere stringhe
CAMPI_TESTO = (
    "id",
    "title",
    "central_idea",
    "message",
    "primary_emotion",
    "hook",
    "narrative_arc",
    "ending",
    "voiceover_script",
    "visual_mood",
    "objective",
    "recommended_voice_id",
    "preset",
    "generation_engine",
)

#: campi di `CreativeConcept` che devono essere liste di stringhe
CAMPI_LISTA = (
    "moodboard_tags",
    "required_materials",
    "available_asset_ids",
    "missing_materials",
    "anti_repetition_notes",
)
