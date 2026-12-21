#!/usr/bin/env python3
"""Collaudo dell'installazione 3.7.5.3 — versione attesa **non** presa dall'installazione.

MAC-02 · Il difetto: `collaudo_installazione_3752.py` dichiara `VERSIONE = "3.7.5.2"`
come costante; su un'installazione aggiornata alla 3.7.5.3 la prova «versione del
codice» fallisce per costruzione, e con lei due prove a valle. La costante non è
un dettaglio: è l'attesa contro cui si misura l'installazione.

Questo strumento **non riscrive il collaudo**: carica il 3.7.5.2, gli passa
l'attesa corretta e ne conserva tutti i controlli di non regressione. L'attesa
viene, in quest'ordine, da:

1. `--versione-attesa X.Y.Z` (parametro esplicito, quello che usa il pacchetto);
2. `KORA_VERSIONE_ATTESA` nell'ambiente;
3. un file `VERSIONE` accanto allo strumento (dentro il pacchetto), **solo se non
   sta dentro l'installazione sottoposta a verifica**.

Se nessuna delle tre è disponibile, lo strumento **non indovina**: dichiara FAIL
con il motivo, perché un'attesa presa dall'installazione verificata non misura
niente.

In più applica il contratto MAC-03 ai conteggi del rapporto: 0 nessun FAIL e
nessun WARN · 2 WARN · 1 FAIL.

Uso::

    .venv/bin/python collaudo_installazione_3753.py --cartella "$HOME/Documents/Kora Studio Light" \\
        --fixtures ./fixtures --out collaudo.json [--versione-attesa 3.7.5.3]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

VERSIONE_STRUMENTO = "3.7.5.3"
STRUMENTO_3752 = Path("collaudo_installazione_3752.py")
FORMA_VERSIONE = re.compile(r"^[0-9]+([.][0-9]+){2,3}$")


def carica_modulo(percorso: Path, nome: str) -> Any:
    specifica = importlib.util.spec_from_file_location(nome, percorso)
    if specifica is None or specifica.loader is None:  # pragma: no cover - difesa
        raise RuntimeError(f"impossibile caricare {percorso}")
    modulo = importlib.util.module_from_spec(specifica)
    specifica.loader.exec_module(modulo)
    return modulo


def percorso_3752(nome: str) -> Path | None:
    """Il collaudo 3.7.5.2 sta accanto (pacchetto piatto) oppure in tools/collaudo_3752 (repo)."""
    qui = Path(__file__).resolve().parent
    for candidato in (qui / nome, qui.parent / "collaudo_3752" / nome):
        if candidato.is_file():
            return candidato
    return None


def fonte_attesa(esplicita: str | None, installazione: Path) -> tuple[str | None, str]:
    """L'attesa e la sua provenienza. Mai dall'installazione verificata."""

    if esplicita:
        if not FORMA_VERSIONE.match(esplicita.strip()):
            return None, f"parametro --versione-attesa non valido: {esplicita!r}"
        return esplicita.strip(), "parametro --versione-attesa"

    ambiente = (os.environ.get("KORA_VERSIONE_ATTESA") or "").strip()
    if ambiente:
        if not FORMA_VERSIONE.match(ambiente):
            return None, f"KORA_VERSIONE_ATTESA non valido: {ambiente!r}"
        return ambiente, "variabile KORA_VERSIONE_ATTESA"

    for cartella in [Path(__file__).resolve().parent, *Path(__file__).resolve().parents]:
        file_versione = cartella / "VERSIONE"
        if not file_versione.is_file():
            continue
        try:
            dentro_installazione = file_versione.resolve().is_relative_to(installazione)
        except (ValueError, OSError):  # pragma: no cover - difesa su percorsi strani
            dentro_installazione = False
        if dentro_installazione:
            # il pacchetto sta *dentro* l'installazione: quella non è una fonte attendibile
            continue
        valore = file_versione.read_text(encoding="utf-8").strip()
        if FORMA_VERSIONE.match(valore):
            return valore, f"file VERSIONE del pacchetto ({file_versione})"
        return None, f"file VERSIONE del pacchetto illeggibile o non valido: {file_versione}"

    return None, "nessuna fonte dell'attesa: usa --versione-attesa o KORA_VERSIONE_ATTESA"


def main(argv: list[str] | None = None) -> int:
    argomenti = list(sys.argv[1:] if argv is None else argv)
    opzioni = argparse.ArgumentParser(
        description="Collaudo dell'installazione KORA 3.7.5.3 (attesa esplicita, controlli del 3.7.5.2)"
    )
    opzioni.add_argument("--versione-attesa", default=None, help="X.Y.Z attesa (default: VERSIONE del pacchetto)")
    opzioni.add_argument("--cartella", type=Path, required=True)
    opzioni.add_argument("--fixtures", type=Path, default=None)
    opzioni.add_argument("--out", type=Path, default=None)
    noto, passanti = opzioni.parse_known_args(argomenti)

    installazione = noto.cartella.expanduser().resolve()
    attesa, fonte = fonte_attesa(noto.versione_attesa, installazione)
    if attesa is None:
        print(f"collaudo installazione 3.7.5.3: {fonte}", file=sys.stderr)
        return 1

    percorso = percorso_3752(STRUMENTO_3752.name)
    if percorso is None:
        print(f"strumento 3.7.5.2 assente accanto a {Path(__file__).name}", file=sys.stderr)
        return 1
    strumento = carica_modulo(str(percorso), "collaudo_installazione_3752_per_3753")

    print(f"versione attesa: {attesa} — fonte: {fonte}")
    print(f"controlli: quelli del collaudo 3.7.5.2, invariati (strumento: {percorso.name})")
    print()

    precedente = getattr(strumento, "VERSIONE", None)
    strumento.VERSIONE = attesa
    argv_originale = sys.argv
    sys.argv = [str(percorso), *passanti, "--cartella", str(installazione)]
    if noto.fixtures is not None:
        sys.argv += ["--fixtures", str(noto.fixtures)]
    if noto.out is not None:
        sys.argv += ["--out", str(noto.out)]
    try:
        codice_3752 = strumento.main()
    finally:
        sys.argv = argv_originale
        if precedente is not None:
            strumento.VERSIONE = precedente

    # il rapporto del 3.7.5.2 non sa da dove viene l'attesa: lo si dichiara qui
    if noto.out is not None and noto.out.is_file():
        try:
            dati = json.loads(noto.out.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            dati = {}
        if isinstance(dati, dict):
            dati["versione_attesa"] = attesa
            dati["fonte_versione_attesa"] = fonte
            dati["versione_strumento"] = VERSIONE_STRUMENTO
            conteggi = dati.get("conteggi") or {}
            warn = int(conteggi.get("WARN") or 0)
            fail = int(conteggi.get("FAIL") or 0)
            codice = 1 if (fail or codice_3752 not in (0, 2)) else (2 if warn else 0)
            dati["codice_uscita"] = codice
            noto.out.write_text(json.dumps(dati, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print()
            print(f"contratto di uscita: PASS={conteggi.get('PASS')} FAIL={fail} WARN={warn} → codice {codice}")
            return codice

    return 1 if codice_3752 not in (0, 2) else (2 if codice_3752 == 2 else 0)


if __name__ == "__main__":
    raise SystemExit(main())
