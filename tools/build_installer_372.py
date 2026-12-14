#!/usr/bin/env python3
"""Costruisce il pacchetto applicativo KORA Studio Light 3.7.2.

Il pacchetto contiene il codice che viene installato su macOS e un RELEASE.json
con il commit git di release: lo script di aggiornamento confronta questo valore
con il proprio COMMIT_RELEASE e si ferma se non coincidono.

Uso:
    python3 tools/build_installer_372.py --commit <sha> [--uscita file.zip]

L'ordine dei file è deterministico e gli orari sono normalizzati, così lo stesso
albero di lavoro produce sempre lo stesso archivio (a parità di commit).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import zipfile
from pathlib import Path

RADICE = Path(__file__).resolve().parents[1]

CARTELLE = ["kora_studio", "lib", "tools", "pipeline_defs", "docs"]
FILE_RADICE = [
    "start.sh",
    "setup.sh",
    "verifica.sh",
    "requirements.txt",
    "requirements-dev.txt",
    "README.md",
]
# "out" NON è escluso: è il pannello già compilato che viene servito da KORA.
ESCLUSI_DIR = {"__pycache__", "node_modules", ".next", "kora_data", ".venv", "venv"}


def _file_da_includere() -> list[Path]:
    scelti: list[Path] = []
    for cartella in CARTELLE:
        base = RADICE / cartella
        if not base.is_dir():
            continue
        for percorso in base.rglob("*"):
            if not percorso.is_file():
                continue
            if set(percorso.relative_to(RADICE).parts) & ESCLUSI_DIR:
                continue
            if percorso.suffix in {".pyc", ".pyo", ".DS_Store"}:
                continue
            if percorso.name == ".DS_Store":
                continue
            scelti.append(percorso)
    for nome in FILE_RADICE:
        percorso = RADICE / nome
        if percorso.is_file():
            scelti.append(percorso)
    return sorted(scelti, key=lambda p: p.relative_to(RADICE).as_posix())


def costruisci(commit: str, uscita: Path) -> tuple[str, int]:
    release = {
        "commit": commit,
        "versione": "3.7.2",
        # nome canonico: il percorso di uscita non deve cambiare il contenuto
        "pacchetto": "KORA_Studio_Light_3.7.2_installer.zip",
    }
    voci = _file_da_includere()
    uscita.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(uscita, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for percorso in voci:
            arco = zipfile.ZipInfo(percorso.relative_to(RADICE).as_posix(), date_time=(2026, 11, 19, 12, 0, 0))
            arco.compress_type = zipfile.ZIP_DEFLATED
            arco.external_attr = (0o644 & 0xFFFF) << 16
            zf.writestr(arco, percorso.read_bytes())
        arco = zipfile.ZipInfo("RELEASE.json", date_time=(2026, 11, 19, 12, 0, 0))
        arco.compress_type = zipfile.ZIP_DEFLATED
        arco.external_attr = (0o644 & 0xFFFF) << 16
        zf.writestr(arco, json.dumps(release, indent=2, ensure_ascii=False) + "\n")
    sha = hashlib.sha256(uscita.read_bytes()).hexdigest()
    return sha, len(voci) + 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", required=True, help="SHA completo del commit di release")
    ap.add_argument("--uscita", default=str(RADICE / "consegna_da_caricare" / "KORA_Studio_Light_3.7.2_installer.zip"))
    args = ap.parse_args()
    if len(args.commit) != 40 or any(c not in "0123456789abcdef" for c in args.commit):
        print("commit non valido: serve lo SHA completo di 40 caratteri esadecimali", file=sys.stderr)
        return 2
    uscita = Path(args.uscita)
    sha, n = costruisci(args.commit, uscita)
    dimensione = os.path.getsize(uscita) / 1e6
    print(f"pacchetto: {uscita}")
    print(f"file:      {n}")
    print(f"dimensione:{dimensione:.2f} MB")
    print(f"sha256:    {sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
