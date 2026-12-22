"""RC5.1 — A-RC5-08, A-RC5-09, A-RC5-13: sessione isolata e ambiente Python.

Questi test provano la sessione di collaudo (HOME dedicata, backup registrati,
pulizia che rifiuta ciò che non è suo) e la risoluzione dell'interprete Python. Non riguardano il motore
creativo: l'addendum RC5.1 corregge il collaudo, non il prodotto.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[2]
STRUMENTI = RADICE / "tools" / "collaudo_3753"


def _esegui(*argomenti: str, cwd: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    ambiente = {**os.environ, **(env or {})}
    return subprocess.run(
        [sys.executable, *argomenti],
        cwd=str(cwd or RADICE),
        capture_output=True,
        text=True,
        timeout=300,
        env=ambiente,
    )


def _pacchetto_finto(base: Path) -> Path:
    """Layout del pacchetto estratto: radice con VERSIONE, codice in app/."""
    base.mkdir(parents=True, exist_ok=True)
    (base / "VERSIONE").write_text("3.7.5.3\n", encoding="utf-8")
    (base / "SHA256SUMS").write_text("0000  app/kora_studio/__init__.py\n", encoding="utf-8")
    (base / "aggiorna_kora_3.7.5.3.sh").write_text("#!/usr/bin/env bash\n", encoding="utf-8")
    app = base / "app"
    (app / "kora_studio" / "installer").mkdir(parents=True)
    (app / "kora_studio" / "__init__.py").write_text("", encoding="utf-8")
    (app / "kora_studio" / "installer" / "VERSIONE").write_text("3.7.5.3\n", encoding="utf-8")
    (app / "tools" / "collaudo_3753").mkdir(parents=True)
    for nome in ("percorsi_3753.py", "sessione_collaudo_3753.py", "ambiente_python_3753.py"):
        (app / "tools" / "collaudo_3753" / nome).write_text(
            (STRUMENTI / nome).read_text(encoding="utf-8"), encoding="utf-8"
        )
    return base


# ------------------------------------------------------- A-RC5-08 / A-RC5-13
def test_sessione_crea_home_dedicata_e_registro(tmp_path: Path):
    esito = _esegui(str(STRUMENTI / "sessione_collaudo_3753.py"), "--crea",
                    "--base", str(tmp_path), "--json")
    assert esito.returncode == 0, esito.stderr
    dati = json.loads(esito.stdout)
    sessione = Path(dati["sessione"])
    assert sessione.is_dir()
    for nome in ("home", "backups", "evidenze", "copia", "log"):
        assert (sessione / nome).is_dir()
    assert dati["home"].startswith(str(sessione))
    assert (sessione / "backups.tsv").read_text(encoding="utf-8").startswith("backup\tsessione")


def test_sessione_rifiuta_un_backup_fuori_dalla_sessione(tmp_path: Path):
    """Un backup preesistente non si registra: quindi non si può nemmeno cancellare."""
    esito = _esegui(str(STRUMENTI / "sessione_collaudo_3753.py"), "--crea", "--base", str(tmp_path), "--json")
    sessione = Path(json.loads(esito.stdout)["sessione"])
    estraneo = tmp_path / "KORA_backup_3.7.5.3_1999-01-01"
    estraneo.mkdir()

    esito = _esegui(str(STRUMENTI / "sessione_collaudo_3753.py"),
                    "--sessione", str(sessione), "--registra", str(estraneo))
    assert esito.returncode == 20
    assert "fuori dalla sessione" in esito.stderr
    assert estraneo.is_dir()

    esito = _esegui(str(STRUMENTI / "sessione_collaudo_3753.py"),
                    "--sessione", str(sessione), "--pulisci", "--conferma", "--json")
    assert esito.returncode == 0
    assert estraneo.is_dir(), "un backup estraneo non deve essere cancellato dalla pulizia"


def test_sessione_registra_e_pulisce_solo_i_propri_backup(tmp_path: Path):
    esito = _esegui(str(STRUMENTI / "sessione_collaudo_3753.py"), "--crea", "--base", str(tmp_path), "--json")
    sessione = Path(json.loads(esito.stdout)["sessione"])
    proprio = sessione / "home" / "KORA_backup_3.7.5.3_2026-01-01"
    proprio.mkdir(parents=True)
    (proprio / "MANIFEST.txt").write_text("backup di prova\n", encoding="utf-8")

    esito = _esegui(str(STRUMENTI / "sessione_collaudo_3753.py"),
                    "--sessione", str(sessione), "--registra", str(proprio), "--json")
    assert esito.returncode == 0, esito.stderr
    assert json.loads(esito.stdout)["registrato"] is True

    esito = _esegui(str(STRUMENTI / "sessione_collaudo_3753.py"),
                    "--sessione", str(sessione), "--pulisci", "--conferma", "--json")
    assert esito.returncode == 0, esito.stderr
    dati = json.loads(esito.stdout)
    assert not proprio.exists()
    assert any("KORA_backup_3.7.5.3_2026-01-01" in voce for voce in dati["rimossi"])


def test_sessione_elenca_i_backup_estranei_senza_toccarli(tmp_path: Path):
    esito = _esegui(str(STRUMENTI / "sessione_collaudo_3753.py"), "--crea", "--base", str(tmp_path), "--json")
    sessione = Path(json.loads(esito.stdout)["sessione"])
    home = tmp_path / "home_utente"
    home.mkdir()
    (home / "KORA_backup_3.7.5.3_2025-12-01").mkdir()

    esito = _esegui(str(STRUMENTI / "sessione_collaudo_3753.py"), "--sessione", str(sessione),
                    "--estranei", "--home-utente", str(home), "--json")
    dati = json.loads(esito.stdout)
    assert dati["numero"] == 1
    assert dati["estranei"][0]["toccato"] is False
    assert (home / "KORA_backup_3.7.5.3_2025-12-01").is_dir()


# ------------------------------------------------------------ A-RC5-09
def test_ambiente_python_risolve_un_interprete_con_sqlite3(tmp_path: Path):
    esito = _esegui(str(STRUMENTI / "ambiente_python_3753.py"),
                    "--radice", str(RADICE), "--sessione", str(tmp_path), "--richiede", "sqlite3", "--json")
    assert esito.returncode == 0, esito.stderr
    dati = json.loads(esito.stdout)
    assert dati["ok"] is True
    assert Path(dati["python"]).exists()


def test_ambiente_python_non_installa_nulla_e_dichiara_i_moduli_mancanti(tmp_path: Path):
    esito = _esegui(str(STRUMENTI / "ambiente_python_3753.py"),
                    "--radice", str(tmp_path / "inesistente"), "--sessione", str(tmp_path / "sessione"),
                    "--richiede", "modulo_che_non_esiste_rc51", "--json")
    assert esito.returncode == 3
    dati = json.loads(esito.stdout)
    assert dati["ok"] is False
    assert "modulo_che_non_esiste_rc51" in dati["mancanti"]
    venv = tmp_path / "sessione" / "venv"
    assert venv.is_dir(), "l'ambiente autonomo deve esistere anche quando il modulo manca"
    assert not (venv / "bin" / "pip").exists(), "l'ambiente è creato senza pip: nulla può essere installato"


def test_la_prova_isolata_non_collega_venv_inesistenti():
    """A-RC5-09: nel pacchetto RADICE/.venv non esiste; non si creano collegamenti appesi."""
    testo = (STRUMENTI / "prova_copia_isolata_3753.sh").read_text(encoding="utf-8")
    assert "ln -sfn" not in testo
    assert "--without-pip" in testo
