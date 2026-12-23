#!/usr/bin/env python3
"""Risoluzione dei percorsi del collaudo (addendum RC5.1, A-RC5-07).

Il collaudo gira in tre contesti diversi e ognuno ha i file in un posto diverso:

    repository            /…/OpenMontage            VERSIONE accanto a kora_studio/
    pacchetto estratto    /…/KORA_…_rc5.1/          VERSIONE in radice, codice in app/
    installazione         ~/Documents/Kora Studio Light
                                                    VERSIONE in radice, .venv e kora_data/

La RC5 cercava `VERSIONE` in un solo punto, cioè `radice/VERSIONE`: dentro il
pacchetto estratto la radice del collaudo è `app/`, dove quel file non c'è, e la
fase 0 dichiarava un FAIL per un file che nel pacchetto c'era. Questo strumento
dice **dove** si trova ogni cosa e **perché**: la versione non si presume e non si
copia da una costante.

Uso:
    python3 percorsi_3753.py --radice DIR [--json]
    python3 percorsi_3753.py --radice DIR --versione      # solo "3.7.5.3<TAB>origine"
    python3 percorsi_3753.py --radice DIR --app           # solo la radice del codice
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

MARCATORI_PACCHETTO = ("SHA256SUMS", "aggiorna_kora_3.7.5.3.sh")
MARCATORI_INSTALLAZIONE = ("kora_data", "start.sh")


def _primo_esistente(candidati: list[Path]) -> Path | None:
    for candidato in candidati:
        if candidato.exists():
            return candidato
    return None


def tipo_di(radice: Path) -> str:
    """Classifica una radice: repository, pacchetto, installazione o sconosciuta."""
    radice = Path(radice)
    if not radice.exists():
        return "assente"
    if (radice / ".git").exists():
        return "repository"
    # pacchetto estratto: la radice del collaudo è app/, il pacchetto è il suo padre
    if (radice / "kora_studio").is_dir() and (radice.parent / "SHA256SUMS").is_file():
        return "pacchetto"
    if (radice / "kora_studio").is_dir() and (radice / "SHA256SUMS").is_file():
        return "pacchetto"
    # pacchetto come lo costruiamo noi: radice con VERSIONE e SHA256SUMS, codice in app/
    # (senza questa riga, invocato dalla radice del pacchetto si dichiarava «sconosciuta»
    # e la fase 0 dava due FAIL per un pacchetto che era a posto)
    if (radice / "SHA256SUMS").is_file() and (radice / "app" / "kora_studio").is_dir():
        return "pacchetto"
    if (radice / "kora_studio").is_dir() and (
        all((radice / m).exists() for m in MARCATORI_INSTALLAZIONE)
    ):
        return "installazione"
    if (radice / "kora_studio").is_dir():
        return "codice"
    return "sconosciuta"


def radice_app(radice: Path) -> Path:
    """La cartella che contiene kora_studio/: nella radice, o in `app/` nel pacchetto."""
    radice = Path(radice)
    if (radice / "kora_studio").is_dir():
        return radice
    if (radice / "app" / "kora_studio").is_dir():
        return radice / "app"
    return radice


def candidati_versione(radice: Path) -> list[Path]:
    """I posti in cui il file VERSIONE può stare, nell'ordine in cui ha senso cercarlo."""
    radice = Path(radice)
    app = radice_app(radice)
    visti: list[Path] = []
    for candidato in (
        radice / "VERSIONE",                       # repository e installazione
        radice.parent / "VERSIONE",                # pacchetto estratto (radice = app/)
        app / "VERSIONE",
        app.parent / "VERSIONE",
        app / "kora_studio" / "installer" / "VERSIONE",
        radice / "kora_studio" / "installer" / "VERSIONE",  # repository
    ):
        if candidato not in visti:
            visti.append(candidato)
    return visti


def trova_versione(radice: Path) -> tuple[str, str]:
    """(versione, origine). L'origine è il percorso reale o "kora_studio/versione.py"."""
    trovato = _primo_esistente(candidati_versione(radice))
    if trovato is not None:
        try:
            valore = trovato.read_text(encoding="utf-8").strip()
        except OSError:
            valore = ""
        if valore:
            return valore.splitlines()[0].strip(), str(trovato)
    versione_py = radice_app(radice) / "kora_studio" / "versione.py"
    if versione_py.is_file():
        try:
            testo = versione_py.read_text(encoding="utf-8")
        except OSError:
            testo = ""
        riscontro = re.search(r"""VERSIONE\s*=\s*["']([^"']+)["']""", testo)
        if riscontro:
            return riscontro.group(1), str(versione_py)
    return "", ""


def descrivi(radice: Path) -> dict:
    radice = Path(radice).resolve()
    app = radice_app(radice)
    versione, origine = trova_versione(radice)
    return {
        "radice": str(radice),
        "tipo": tipo_di(radice),
        "radice_app": str(app),
        "versione": versione,
        "versione_origine": origine,
        "cercati": [str(p) for p in candidati_versione(radice)],
        "installazione": (app / "kora_data").is_dir(),
        "venv": str(app / ".venv") if (app / ".venv").is_dir() else "",
        "database": str(app / "kora_data" / "kora_studio.db")
        if (app / "kora_data" / "kora_studio.db").is_file()
        else "",
    }


def main(argv: list[str] | None = None) -> int:
    analizzatore = argparse.ArgumentParser(description="Percorsi del collaudo KORA")
    analizzatore.add_argument("--radice", required=True, help="dove gira il collaudo")
    analizzatore.add_argument("--json", action="store_true", help="rapporto completo")
    analizzatore.add_argument("--versione", action="store_true", help="solo versione e origine")
    analizzatore.add_argument("--app", action="store_true", help="solo la radice del codice")
    argomenti = analizzatore.parse_args(argv)

    dati = descrivi(Path(argomenti.radice))
    if argomenti.app:
        print(dati["radice_app"])
        return 0
    if argomenti.versione:
        if not dati["versione"]:
            print("\t".join(["", "assente"]))
            return 1
        print("\t".join([dati["versione"], dati["versione_origine"]]))
        return 0
    if argomenti.json:
        print(json.dumps(dati, ensure_ascii=False, indent=2))
    else:
        print(f"radice           : {dati['radice']}")
        print(f"tipo             : {dati['tipo']}")
        print(f"codice in        : {dati['radice_app']}")
        print(f"versione         : {dati['versione'] or 'assente'}")
        print(f"versione da      : {dati['versione_origine'] or '—'}")
        print(f"installazione    : {'sì' if dati['installazione'] else 'no'}")
        print(f".venv            : {dati['venv'] or 'assente'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
