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

#: profili vocali di KORA: ognuno può avere una voce Cartesia con il suo timbro
PROFILI_VOCE = ("brando", "tiziana", "felice")

#: generi ammessi per una voce (giusto per non fidarsi di stringhe libere)
GENERI_VOCE = ("masculine", "feminine", "neutral")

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
        # 3.6.18 — una voce Cartesia per profilo: Tiziana non deve mai
        # prendere in prestito la voce maschile di Brando.
        "cartesia": {"voci": {}, "generi": {}},
    }
}


def _cartesia_pulita(blocco: Any) -> dict[str, Any]:
    """Tiene solo profili noti, id plausibili e generi ammessi."""
    blocco = blocco if isinstance(blocco, dict) else {}
    voci_in = blocco.get("voci") if isinstance(blocco.get("voci"), dict) else {}
    generi_in = blocco.get("generi") if isinstance(blocco.get("generi"), dict) else {}
    voci: dict[str, str] = {}
    generi: dict[str, str] = {}
    for profilo in PROFILI_VOCE:
        valore = str(voci_in.get(profilo) or "").strip()
        if valore and len(valore) <= 64 and valore.isprintable():
            voci[profilo] = valore
        genere = str(generi_in.get(profilo) or "").strip().lower()
        if genere in GENERI_VOCE:
            generi[profilo] = genere
    return {"voci": voci, "generi": generi}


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
        dati["voce"]["cartesia"] = _cartesia_pulita(voce.get("cartesia"))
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
    # le voci Cartesia già dichiarate non si perdono salvando i soli interruttori
    cartesia = _cartesia_pulita(voce.get("cartesia") if "cartesia" in voce else leggi(percorso)["voce"].get("cartesia"))
    dati = {"voce": {"preferito": preferito, "abilitati": abilitati, "cartesia": cartesia}}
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


def voce_cartesia(profilo: str, percorso: Path | None = None) -> str:
    """Voice id Cartesia dichiarato per quel profilo (`""` se non c'è)."""
    return str(
        (leggi(percorso)["voce"]["cartesia"]["voci"] or {}).get((profilo or "").strip().lower()) or ""
    )


def genere_cartesia(profilo: str, percorso: Path | None = None) -> str:
    """Genere dichiarato per la voce di quel profilo (`""` se non c'è)."""
    return str(
        (leggi(percorso)["voce"]["cartesia"]["generi"] or {}).get((profilo or "").strip().lower()) or ""
    )


def imposta_cartesia(
    profilo: str, voice_id: str = "", genere: str = "", percorso: Path | None = None
) -> dict[str, Any]:
    """Assegna (o cancella, con stringa vuota) la voce Cartesia di un profilo."""
    profilo = (profilo or "").strip().lower()
    if profilo not in PROFILI_VOCE:
        raise ValueError(f"Profilo sconosciuto: usa {', '.join(PROFILI_VOCE)}.")
    attuale = leggi(percorso)["voce"]["cartesia"]
    voci = dict(attuale["voci"])
    generi = dict(attuale["generi"])
    id_pulito = str(voice_id or "").strip()
    if id_pulito:
        voci[profilo] = id_pulito
    else:
        voci.pop(profilo, None)
    genere_pulito = str(genere or "").strip().lower()
    if genere_pulito:
        if genere_pulito not in GENERI_VOCE:
            raise ValueError(f"Genere non valido: usa {', '.join(GENERI_VOCE)}.")
        generi[profilo] = genere_pulito
    elif not id_pulito:
        generi.pop(profilo, None)
    dati = leggi(percorso)
    dati["voce"]["cartesia"] = _cartesia_pulita({"voci": voci, "generi": generi})
    p = _percorso(percorso)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(dati, ensure_ascii=False, indent=2), encoding="utf-8")
    return dati["voce"]["cartesia"]


# --------------------------------------------------------------------------
# 3.6.22 — cartella principale di lavoro per i materiali.
# File separato: `motori.json` resta la preferenza dei motori vocali, e chi
# legge l'uno non deve rischiare di sovrascrivere l'altro.
# --------------------------------------------------------------------------

FILE_IMPORTAZIONE = DATA_DIR / "settings" / "importazione.json"


def importazione(percorso: Path | None = None) -> dict[str, Any]:
    """Preferenze di importazione: per ora la cartella principale di lavoro."""
    p = Path(percorso) if percorso is not None else FILE_IMPORTAZIONE
    dati: dict[str, Any] = {"cartella_lavoro": "", "ultima_cartella": ""}
    if p.is_file():
        try:
            salvato = json.loads(p.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            salvato = {}
        for chiave in dati:
            valore = str(salvato.get(chiave) or "").strip()
            if valore and len(valore) <= 512:
                dati[chiave] = valore
    return dati


def imposta_importazione(**campi: str) -> dict[str, Any]:
    """Salva la cartella di lavoro. Percorsi non validi vengono rifiutati."""
    p = FILE_IMPORTAZIONE
    dati = importazione()
    for chiave, valore in campi.items():
        if chiave not in ("cartella_lavoro", "ultima_cartella"):
            continue
        testo = str(valore or "").strip()
        if not testo:
            dati[chiave] = ""
            continue
        if len(testo) > 512:
            raise ValueError("Percorso troppo lungo.")
        candidata = Path(os.path.expanduser(testo))
        if not candidata.is_dir():
            raise ValueError(f"Cartella non accessibile: {testo}")
        dati[chiave] = str(candidata.resolve())
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(dati, ensure_ascii=False, indent=2), encoding="utf-8")
    return dati


def cartella_lavoro() -> str:
    return str(importazione().get("cartella_lavoro") or "")
