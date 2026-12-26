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
   e si dichiarano, non si ignorano. Se nessun repository git è raggiungibile
   (caso normale fuori dal repository, ad esempio sul Mac del Product Owner),
   il controllo è dichiarato **NON_APPLICABILE** con il motivo, mai un crash e
   mai un falso fallimento: i controlli 1 e 2 (autosufficienti) restano vincolanti.

Uso:

    python tools/collaudo_3753/verifica_pacchetto.py --zip PERCORSO.zip \
        [--commit HEAD] [--out rapporto.json]

Codice di uscita: 0 se tutti e tre i controlli passano, 1 altrimenti.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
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


def trova_radice_repo(esplicita: str | None) -> Path | None:
    """Repo git utilizzabile per il confronto con il commit, se esiste.

    Ordine: --repo, poi KORA_REPO, poi la risalita da cwd, poi la risalita
    dalla posizione di questo script (utile se il pacchetto è un repository).
    Restituisce None se nessuna radice è un repository valido.
    """
    candidati: list[Path] = []
    if esplicita:
        candidati.append(Path(esplicita))
    env = os.environ.get("KORA_REPO")
    if env:
        candidati.append(Path(env))
    corrente = Path.cwd()
    for _ in range(40):
        candidati.append(corrente)
        if corrente.parent == corrente:
            break
        corrente = corrente.parent
    for candidato in candidati:
        radice = candidato / ".git"
        if radice.is_dir() or radice.is_file():
            return candidato if radice.is_file() else radice.parent
    return None


def albero_del_commit(commit: str, destinazione: Path, radice_repo: Path) -> set[str]:
    archivio = subprocess.run(
        ["git", "archive", commit], check=True, capture_output=True, cwd=str(radice_repo)
    ).stdout
    percorso_tar = destinazione / "commit.tar"
    percorso_tar.write_bytes(archivio)
    with tarfile.open(percorso_tar) as tar:
        tar.extractall(destinazione / "albero")
    albero = destinazione / "albero"
    return {
        str(file.relative_to(albero))
        for file in albero.rglob("*")
        if file.is_file()
    }


def confronta_con_commit(pacchetto: Path, commit: str, lavoro: Path, repo: str | None) -> dict:
    app = pacchetto / "app"
    if not app.is_dir():
        return {"ok": False, "stato": "FAIL", "errore": "app/ assente dal pacchetto"}
    radice_repo = trova_radice_repo(repo)
    if radice_repo is None:
        return {
            "ok": True,
            "stato": "NON_APPLICABILE",
            "motivo": "nessun repository git raggiungibile (atteso fuori dal repository: il controllo di corrispondenza col commit non si applica)",
            "commit": commit,
            "file_nel_pacchetto": sum(1 for f in app.rglob("*") if f.is_file()),
            "esclusi_per_progetto": None,
        }
    controllo = subprocess.run(
        ["git", "cat-file", "-e", f"{commit}^{{commit}}"],
        capture_output=True,
        cwd=str(radice_repo),
    )
    if controllo.returncode != 0:
        return {
            "ok": True,
            "stato": "NON_APPLICABILE",
            "motivo": f"commit «{commit}» non risolvibile in {radice_repo}",
            "commit": commit,
            "file_nel_pacchetto": sum(1 for f in app.rglob("*") if f.is_file()),
            "esclusi_per_progetto": None,
        }
    try:
        commit_files = albero_del_commit(commit, lavoro, radice_repo)
    except Exception as errore:  # git archive fallito per ragioni inattese
        return {
            "ok": False,
            "stato": "FAIL",
            "errore": f"git archive {commit} fallito in {radice_repo}: {errore}",
            "commit": commit,
        }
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
        "stato": "PASS" if not diversi and not assenti else "FAIL",
        "repo": str(radice_repo),
        "commit": commit,
        "file_nel_pacchetto": len(identici) + len(diversi) + len(assenti),
        "identici": len(identici),
        "diversi": diversi[:20],
        "non_nel_commit": assenti[:20],
        "esclusi_per_progetto": len(esclusi),
    }


def main() -> int:
    try:
        return _esegui()
    except Exception as errore:  # mai un traceback: un rapporto, un codice di uscita
        print(json.dumps({"protocollo": "kora-verifica-pacchetto/1", "ok": False, "errore": f"{tipo_errore(errore)}: {errore}"}, ensure_ascii=False))
        return 1


def tipo_errore(errore: Exception) -> str:
    return type(errore).__name__


def _esegui() -> int:
    argomenti = argparse.ArgumentParser(description=__doc__)
    argomenti.add_argument("--zip", required=True, type=Path)
    argomenti.add_argument("--commit", default="HEAD")
    argomenti.add_argument("--out", type=Path, default=None)
    argomenti.add_argument(
        "--repo",
        default=None,
        help="radice del repository git per il confronto col commit (default: risalita da cwd, poi KORA_REPO)",
    )
    opzioni = argomenti.parse_args()

    with tempfile.TemporaryDirectory(prefix="verifica_pacchetto_") as temporaneo:
        lavoro = Path(temporaneo)
        with zipfile.ZipFile(opzioni.zip) as archivio:
            archivio.extractall(lavoro / "estratto")
            voci = len(archivio.namelist())
        radici = [p for p in (lavoro / "estratto").iterdir() if p.is_dir()]
        if len(radici) != 1:
            print(json.dumps({"protocollo": "kora-verifica-pacchetto/1", "ok": False,
                              "errore": f"il pacchetto deve avere una sola cartella radice, trovate {len(radici)}"},
                             ensure_ascii=False))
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
            "commit": confronta_con_commit(pacchetto, opzioni.commit, lavoro, opzioni.repo),
        }
        verifiche = [rapporto["manifest"].get("ok", False), rapporto["somme"].get("ok", False)]
        if rapporto["commit"].get("stato") in ("PASS", "FAIL"):
            verifiche.append(rapporto["commit"].get("ok", False))
        rapporto["ok"] = all(verifiche)

    testo = json.dumps(rapporto, ensure_ascii=False, indent=2)
    if opzioni.out:
        opzioni.out.parent.mkdir(parents=True, exist_ok=True)
        opzioni.out.write_text(testo + "\n", encoding="utf-8")
    print(testo)
    return 0 if rapporto["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
