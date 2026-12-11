"""Preferenze dei motori (voce e non solo), salvate in `kora_data/settings/motori.json`.

Perché esiste: l'ordine della catena non deve essere l'unico modo di scegliere.
Qui l'utente **accende e spegne** i motori e dichiara quello preferito; il resto di
KORA legge solo questo file. Nessun segreto: le chiavi restano nel vault cifrato.

Regole:
- il file è leggibile e modificabile a mano (JSON semplice);
- un motore spento non viene mai chiamato, nemmeno come ripiego;
- `KORA_TTS_ENGINE` nell'ambiente ha la precedenza sulla preferenza salvata.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from kora_studio.config import DATA_DIR

FILE_PREFERENZE = DATA_DIR / "settings" / "motori.json"

MOTORI_VOCE = ("kokoro", "elevenlabs", "cartesia", "openai", "piper", "edge")

ETICHETTE = {
    "kokoro": "Kokoro (locale, gratis)",
    "elevenlabs": "ElevenLabs (API)",
    "cartesia": "Cartesia Sonic (API)",
    "openai": "OpenAI TTS (API)",
    "piper": "Piper (locale, offline)",
    "edge": "Edge TTS (gratuito, voce sintetica)",
}

#: Edge parte spento: è la voce che l'utente ha giudicato innaturale.
DEFAULT: dict[str, Any] = {
    "voce": {
        "preferito": "",
        "abilitati": {
            "kokoro": True,
            "elevenlabs": True,
            "cartesia": True,
            "openai": True,
            "piper": True,
            "edge": False,
        },
    }
}


def _percorso(percorso: Path | None = None) -> Path:
    return Path(percorso) if percorso is not None else FILE_PREFERENZE


def leggi(percorso: Path | None = None) -> dict[str, Any]:
    """Preferenze correnti, con i default applicati ai campi mancanti."""
    dati = json.loads(json.dumps(DEFAULT))  # copia profonda
    p = _percorso(percorso)
    if p.is_file():
        try:
            salvato = json.loads(p.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            salvato = {}
        voce = dict(salvato.get("voce") or {})
        preferito = str(voce.get("preferito") or "").strip().lower()
        if preferito in MOTORI_VOCE:
            dati["voce"]["preferito"] = preferito
        abilitati = voce.get("abilitati") or {}
        for nome in MOTORI_VOCE:
            if nome in abilitati:
                dati["voce"]["abilitati"][nome] = bool(abilitati[nome])
    return dati


def scrivi(nuove: dict[str, Any], percorso: Path | None = None) -> dict[str, Any]:
    """Salva solo ciò che conosce, scartando valori non validi."""
    voce = dict((nuove or {}).get("voce") or {})
    preferito = str(voce.get("preferito") or "").strip().lower()
    if preferito not in MOTORI_VOCE:
        preferito = ""
    abilitati_in = voce.get("abilitati") or {}
    abilitati = {nome: bool(abilitati_in.get(nome, DEFAULT["voce"]["abilitati"][nome])) for nome in MOTORI_VOCE}
    if preferito and not abilitati.get(preferito):
        raise ValueError(f"Il motore preferito '{preferito}' è spento: accendilo o scegline un altro.")
    if not any(abilitati.values()):
        raise ValueError("Almeno un motore vocale deve restare acceso.")
    dati = {"voce": {"preferito": preferito, "abilitati": abilitati}}
    p = _percorso(percorso)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(dati, ensure_ascii=False, indent=2), encoding="utf-8")
    return dati


def abilitato(nome: str, percorso: Path | None = None) -> bool:
    return bool(leggi(percorso)["voce"]["abilitati"].get(nome, False))


def preferito(percorso: Path | None = None) -> str:
    """Motore preferito: l'ambiente vince sulla preferenza salvata."""
    da_env = (os.environ.get("KORA_TTS_ENGINE") or "").strip().lower()
    if da_env in MOTORI_VOCE:
        return da_env
    return str(leggi(percorso)["voce"].get("preferito") or "")


def riepilogo(percorso: Path | None = None) -> dict[str, Any]:
    """Forma pronta per l'interfaccia: elenco ordinato con etichette e stato."""
    dati = leggi(percorso)
    preferito_ora = preferito(percorso)
    return {
        "preferito": preferito_ora,
        "preferito_da_ambiente": bool((os.environ.get("KORA_TTS_ENGINE") or "").strip()),
        "motori": [
            {
                "id": nome,
                "etichetta": ETICHETTE.get(nome, nome),
                "abilitato": bool(dati["voce"]["abilitati"][nome]),
                "preferito": preferito_ora == nome,
            }
            for nome in MOTORI_VOCE
        ],
    }
