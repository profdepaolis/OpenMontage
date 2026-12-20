#!/usr/bin/env python3
"""Rigenera il MANIFEST SHA-256 di una consegna — 3.7.5.3, Modulo A (A.8).

Difetto della 3.7.5.2: il comando di verifica suggerito filtrava con ``grep -v '^#'``
invece che con la forma vera delle righe (``^[0-9a-f]{64}  ``), e il generatore non
si accorgeva di un manifest vuoto o con meno file dell'atteso. Qui:

* le righe sono prodotte e verificate con la **stessa** espressione regolare;
* se le righe non tornano (0 o diverse dall'atteso) il generatore esce in errore
  **senza** scrivere il manifest: un manifest sbagliato è peggio di nessun manifest;
* il conteggio atteso si dichiara con ``--attesi N`` oppure si calcola dai file.

Uso:

    python tools/collaudo_3753/aggiorna_manifest.py consegna_3.7.5.3 <commit> [--attesi N]
    python tools/collaudo_3753/aggiorna_manifest.py --verifica consegna_3.7.5.3
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

#: la forma di una riga valida del manifest: sha256, due spazi, percorso
RIGA = re.compile(r"^[0-9a-f]{64}  \.\/")
ESCLUSI = {"MANIFEST_SHA256.md"}


def righe_manifest(radice: Path) -> list[str]:
    righe: list[str] = []
    for file in sorted(radice.rglob("*")):
        if not file.is_file():
            continue
        rel = "./" + file.relative_to(radice).as_posix()
        if rel[2:] in ESCLUSI:
            continue
        righe.append(f"{hashlib.sha256(file.read_bytes()).hexdigest()}  {rel}")
    return righe


def componi(radice: Path, righe: list[str], motore: str, attesi: int | None) -> str:
    elenco = "\n".join(righe)
    return f"""# MANIFEST SHA-256 — {radice.name}

Fase 0-ter e Modulo A della release **3.7.5.3** (manutenzione e affidabilità) sulla
baseline 3.7.5.2 verificata su Mac Intel · motore di questa consegna: commit `{motore}`
· ramo `arena/36db4987-openmontage`.

Le impronte qui sotto sono quelle dei file **di questa cartella**. Il commit del motore è
fisso di proposito: un manifest che cita il proprio commit cambierebbe ogni volta che lo
si rigenera, e non sarebbe più verificabile.

Verifica (la stessa espressione regolare con cui le righe sono state prodotte):

```
grep -E '^[0-9a-f]{{64}}  \\./' MANIFEST_SHA256.md | shasum -a 256 -c
```

Righe valide attese: {attesi if attesi is not None else len(righe)} · righe scritte: {len(righe)}.

```
{elenco}
```
"""


def verifica(radice: Path) -> int:
    manifest = radice / "MANIFEST_SHA256.md"
    if not manifest.is_file():
        print(f"manifest assente: {manifest}", file=sys.stderr)
        return 2
    valide = [r for r in manifest.read_text(encoding="utf-8").splitlines() if RIGA.match(r)]
    if not valide:
        print("nessuna riga valida nel manifest: il manifest è corrotto", file=sys.stderr)
        return 1
    mancanti = 0
    for riga in valide:
        atteso, relativo = riga.split("  ", 1)
        percorso = radice / relativo[2:]
        if not percorso.is_file():
            print(f"manca: {relativo}", file=sys.stderr)
            mancanti += 1
            continue
        effettivo = hashlib.sha256(percorso.read_bytes()).hexdigest()
        if effettivo != atteso:
            print(f"sha256 diverso: {relativo}", file=sys.stderr)
            mancanti += 1
    dichiarate = re.search(r"Righe valide attese: (\d+)", manifest.read_text(encoding="utf-8"))
    if dichiarate and int(dichiarate.group(1)) != len(valide):
        print(
            f"conteggio incoerente: dichiarate {dichiarate.group(1)}, valide {len(valide)}",
            file=sys.stderr,
        )
        return 1
    print(f"{len(valide) - mancanti}/{len(valide)} file verificati")
    return 0 if mancanti == 0 else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Manifest SHA-256 della consegna (A.8)")
    parser.add_argument("cartella", type=Path)
    parser.add_argument("motore", nargs="?", default="n/d")
    parser.add_argument("--attesi", type=int, default=None)
    parser.add_argument("--verifica", action="store_true")
    args = parser.parse_args(argv[1:])
    radice = args.cartella.resolve()
    if not radice.is_dir():
        print(f"cartella non trovata: {radice}", file=sys.stderr)
        return 2
    if args.verifica:
        return verifica(radice)
    righe = righe_manifest(radice)
    if not righe:
        print("nessun file da elencare: manifest non scritto", file=sys.stderr)
        return 1
    if args.attesi is not None and len(righe) != args.attesi:
        print(
            f"conteggio inatteso: {len(righe)} righe contro {args.attesi} attese — manifest non scritto",
            file=sys.stderr,
        )
        return 1
    (radice / "MANIFEST_SHA256.md").write_text(
        componi(radice, righe, args.motore, args.attesi), encoding="utf-8"
    )
    print(f"manifest aggiornato: {len(righe)} file in {radice}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
