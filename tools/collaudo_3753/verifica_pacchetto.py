#!/usr/bin/env python3
"""Verifica l'integrità di un pacchetto KORA e la sua corrispondenza a un commit.

Fa tre controlli, con lo stesso criterio dei documenti di consegna:

1. **manifest interno** — ``MANIFEST_SHA256.md``: le righe si contano con la regex
   ``^[0-9a-f]{64}  \\./`` e si verificano una per una. Un file mancante o alterato
   è un FAIL, non un avviso.
2. **elenco delle impronte** — ``SHA256SUMS``: verifica con lo stesso algoritmo.
3. **corrispondenza con il commit** — ogni file di ``app/`` deve essere identico
   byte per byte al file con lo stesso percorso nell'albero del commit dichiarato
   (estratto con ``git archive``). I file non presenti nel pacchetto sono
   *esclusi per progetto* (dati, materiali, consegne, ``consegna_*``): si contano
   e si dichiarano, non si ignorano.

Uso:

    python tools/collaudo_3753/verifica_pacchetto.py --zip PERCORSO.zip \
        [--commit HEAD] [--out rapporto.json]

Codice di uscita: 0 se tutti e tre i controlli passano, 1 altrimenti.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

RIGA = re.compile(r"^[0-9a-f]{64}  \./")


def sha256_file(percorso: Path) -> str:
    impronta = hashlib.sha256()
    with percorso.open("rb") as file:
        for blocco in iter(lambda: file.read(1 << 20), b""):
            impronta.update(blocco)
    return impronta.hexdigest()


def verifica_manifest(radice: Path) -> dict:
    manifest = radice / "MANIFEST_SHA256.md"
    if not manifest.is_file():
        return {"presente": False, "ok": False, "righe": 0, "errori": ["manifest assente"]}
    righe, errori = [], []
    for numero, riga in enumerate(manifest.read_text(encoding="utf-8").splitlines(), 1):
        if not RIGA.match(riga):
            continue
        atteso, percorso = riga.split("  ", 1)
        file = radice / percorso[2:]
        if not file.is_file():
            errori.append(f"riga {numero}: file assente {percorso}")
            continue
        if sha256_file(file) != atteso:
            errori.append(f"riga {numero}: impronta diversa per {percorso}")
        righe.append(percorso)
    return {
        "presente": True,
        "ok": bool(righe) and not errori,
        "righe": len(righe),
        "errori": errori[:20],
    }


def verifica_somme(radice: Path) -> dict:
    somme = radice / "SHA256SUMS"
    if not somme.is_file():
        return {"presente": False, "ok": False, "righe": 0, "errori": ["SHA256SUMS assente"]}
    righe, errori = [], []
    for riga in somme.read_text(encoding="utf-8").splitlines():
        if not riga.strip():
            continue
        atteso, _, percorso = riga.partition("  ")
        file = radice / percorso
        if not file.is_file() or sha256_file(file) != atteso:
            errori.append(percorso)
        righe.append(percorso)
    return {"presente": True, "ok": bool(righe) and not errori, "righe": len(righe), "errori": errori[:20]}


def albero_del_commit(commit: str, destinazione: Path) -> set[str]:
    archivio = subprocess.run(
        ["git", "archive", commit], check=True, capture_output=True, cwd=str(Path.cwd())
    ).stdout
    percorso_tar = destinazione / "commit.tar"
    percorso_tar.write_bytes(archivio)
    with tarfile.open(percorso_tar) as tar:
        tar.extractall(destinazione / "albero")
    radice = destinazione / "albero"
    return {
        str(file.relative_to(radice))
        for file in radice.rglob("*")
        if file.is_file()
    }


def confronta_con_commit(pacchetto: Path, commit: str, lavoro: Path) -> dict:
    app = pacchetto / "app"
    if not app.is_dir():
        return {"ok": False, "errore": "app/ assente dal pacchetto"}
    commit_files = albero_del_commit(commit, lavoro)
    identici, diversi, assenti = [], [], []
    for file in sorted(app.rglob("*")):
        if not file.is_file():
            continue
        relativo = str(file.relative_to(app))
        if relativo not in commit_files:
            assenti.append(relativo)
            continue
        riferimento = lavoro / "albero" / relativo
        if sha256_file(file) == sha256_file(riferimento):
            identici.append(relativo)
        else:
            diversi.append(relativo)
    esclusi = sorted(commit_files - {str(f.relative_to(app)) for f in app.rglob("*") if f.is_file()})
    return {
        "ok": not diversi and not assenti,
        "commit": commit,
        "file_nel_pacchetto": len(identici) + len(diversi) + len(assenti),
        "identici": len(identici),
        "diversi": diversi[:20],
        "non_nel_commit": assenti[:20],
        "esclusi_per_progetto": len(esclusi),
    }


def main() -> int:
    argomenti = argparse.ArgumentParser(description=__doc__)
    argomenti.add_argument("--zip", required=True, type=Path)
    argomenti.add_argument("--commit", default="HEAD")
    argomenti.add_argument("--out", type=Path, default=None)
    opzioni = argomenti.parse_args()

    with tempfile.TemporaryDirectory(prefix="verifica_pacchetto_") as temporaneo:
        lavoro = Path(temporaneo)
        with zipfile.ZipFile(opzioni.zip) as archivio:
            archivio.extractall(lavoro / "estratto")
            voci = len(archivio.namelist())
        radici = [p for p in (lavoro / "estratto").iterdir() if p.is_dir()]
        if len(radici) != 1:
            print(f"il pacchetto deve avere una sola cartella radice, trovate {len(radici)}", file=sys.stderr)
            return 1
        pacchetto = radici[0]

        rapporto = {
            "protocollo": "kora-verifica-pacchetto/1",
            "pacchetto": opzioni.zip.name,
            "sha256_pacchetto": sha256_file(opzioni.zip),
            "byte": opzioni.zip.stat().st_size,
            "voci_archivio": voci,
            "cartella_radice": pacchetto.name,
            "manifest": verifica_manifest(pacchetto),
            "somme": verifica_somme(pacchetto),
            "commit": confronta_con_commit(pacchetto, opzioni.commit, lavoro),
        }
        rapporto["ok"] = all(
            rapporto[chiave].get("ok") for chiave in ("manifest", "somme", "commit")
        )

    testo = json.dumps(rapporto, ensure_ascii=False, indent=2)
    if opzioni.out:
        opzioni.out.parent.mkdir(parents=True, exist_ok=True)
        opzioni.out.write_text(testo + "\n", encoding="utf-8")
    print(testo)
    return 0 if rapporto["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
