#!/usr/bin/env python3
"""Compatibilità Bash 3.2 dei nostri script (RC5.2, A-RC51-01).

Sul Mac Intel `bash` è la 3.2.57: non è una preferenza, è il vincolo. La RC5.1 è
stata respinta anche per questo — «espansione variabili seguite da Unicode»:

    printf '%s…' "$impronta…"     # in Bash 3.2 il nome della variabile
                                  # può assorbire i byte del carattere accentato

Il rimedio è meccanico e non cambia il comportamento: le graffe.

    printf '%s…' "${impronta}…"

Questo strumento cerca i due gruppi di problemi:

* **P1** `$NOME` seguito subito da un carattere non ASCII  → va scritto `${NOME}`;
* **P2** costrutti che in Bash 3.2 non esistono (`mapfile`, `readarray`,
  `declare -A`, `${v,,}`, `${v^^}`, `&>`, `local -n`, `wait -n`, `[[ -v … ]]`,
  globstar `**`).

Uso:
    python3 verifica_bash32_3753.py FILE [FILE…] [--json]
    python3 verifica_bash32_3753.py --cartella DIR [--solo-distribuiti] [--json]

Codici di uscita: 0 nessuna violazione · 1 violazioni trovate · 64 uso errato.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# P1: $NOME (senza graffe) immediatamente seguito da un byte >= 0x80
P1 = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)(?=[^\x00-\x7F])")

# P2: (etichetta, espressione regolare, perché)
P2 = [
    ("mapfile", re.compile(r"(^|[;|&(]\s*)mapfile\b"), "mapfile è di Bash 4"),
    ("readarray", re.compile(r"(^|[;|&(]\s*)readarray\b"), "readarray è di Bash 4"),
    ("declare -A", re.compile(r"\bdeclare\s+-A\b"), "gli array associativi sono di Bash 4"),
    ("local -n", re.compile(r"\blocal\s+-n\b"), "i nameref sono di Bash 4.3"),
    ("${v,,}", re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*,\}"), "modifica di maiuscole: Bash 4"),
    ("${v^^}", re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*\^\}"), "modifica di maiuscole: Bash 4"),
    ("&>", re.compile(r"(?<![0-9])&>\s*\S"), "&> non è portabile: usare >FILE 2>&1"),
    ("wait -n", re.compile(r"\bwait\s+-n\b"), "wait -n è di Bash 4.3"),
    ("[[ -v", re.compile(r"\[\[\s+-v\s"), "-v dentro [[ ]] è di Bash 4.2"),
    ("globstar **", re.compile(r"\*\*/"), "globstar è di Bash 4 (serve shopt)"),
]

# Cartelle che non contengono script nostri.
ESCLUSE = {".git", "node_modules", ".venv", "__pycache__", "venv", ".rilocalizza_backup"}

# I file che finiscono nel pacchetto e girano sul Mac.
DISTRIBUITI = [
    "aggiorna_kora_3.7.5.3.sh",
    "start.sh",
    "setup.sh",
    "verifica.sh",
    "installa_asr.sh",
    "tools/collaudo_3753/collaudo_cumulativo_3753.sh",
    "tools/collaudo_3753/prova_copia_isolata_3753.sh",
    "tools/collaudo_3753/collaudo_isolamento_3753.sh",
    "tools/collaudo_3753/costruisci_pacchetto_3753.sh",
    "tools/collaudo_3753/prova_copia_isolata_3753.sh",
    "tools/collaudo_3753/collaudo_mac_intel_rc52.sh",
    "tools/collaudo_3753/risolvi_binari_3753.sh",
]


def controlla(percorso: Path) -> list[dict]:
    violazioni: list[dict] = []
    try:
        testo = percorso.read_text(encoding="utf-8", errors="replace")
    except OSError as errore:
        return [{"file": str(percorso), "riga": 0, "tipo": "P0", "dettaglio": str(errore)}]
    for numero, riga in enumerate(testo.splitlines(), 1):
        spoglia = riga.strip()
        if spoglia.startswith("#"):
            # un commento non si espande, ma la riga si corregge lo stesso per pulizia
            pass
        for riscontro in P1.finditer(riga):
            nome = riscontro.group(1)
            violazioni.append(
                {
                    "file": str(percorso),
                    "riga": numero,
                    "tipo": "P1",
                    "dettaglio": f"${nome} seguito da carattere non ASCII: scrivere ${{{nome}}}",
                    "testo": riga.strip()[:160],
                }
            )
        for etichetta, espressione, perche in P2:
            if espressione.search(riga):
                violazioni.append(
                    {
                        "file": str(percorso),
                        "riga": numero,
                        "tipo": "P2",
                        "dettaglio": f"{etichetta}: {perche}",
                        "testo": riga.strip()[:160],
                    }
                )
    return violazioni


def main(argv: list[str] | None = None) -> int:
    analizzatore = argparse.ArgumentParser(description="Compatibilità Bash 3.2 (RC5.2)")
    analizzatore.add_argument("file", nargs="*")
    analizzatore.add_argument("--cartella", default="")
    analizzatore.add_argument("--solo-distribuiti", action="store_true")
    analizzatore.add_argument("--json", action="store_true")
    argomenti = analizzatore.parse_args(argv)

    if argomenti.cartella:
        base = Path(argomenti.cartella)
        if argomenti.solo_distribuiti:
            percorsi = [base / nome for nome in DISTRIBUITI if (base / nome).is_file()]
        else:
            # si scende in tutte le cartelle: il pacchetto mette gli strumenti in
            # collaudo/, il repository in tools/: cercare in un posto solo
            # lascerebbe fuori proprio gli script che girano sul Mac.
            percorsi = sorted(
                percorso
                for percorso in base.rglob("*.sh")
                if not ESCLUSE.intersection(percorso.parts)
            )
    elif argomenti.file:
        percorsi = [Path(nome) for nome in argomenti.file]
    else:
        analizzatore.error("servono FILE… oppure --cartella DIR")

    violazioni: list[dict] = []
    for percorso in percorsi:
        violazioni.extend(controlla(Path(percorso)))

    if argomenti.json:
        print(json.dumps({"file": len(percorsi), "violazioni": violazioni}, ensure_ascii=False, indent=2))
    else:
        for voce in violazioni:
            print(f"{voce['file']}:{voce['riga']}: [{voce['tipo']}] {voce['dettaglio']}")
            if voce.get("testo"):
                print(f"    {voce['testo']}")
        if not violazioni:
            print(f"Bash 3.2: {len(percorsi)} script, nessuna violazione")
    return 0 if not violazioni else 1


if __name__ == "__main__":
    sys.exit(main())
