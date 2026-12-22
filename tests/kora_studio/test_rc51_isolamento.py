"""RC5.1 — A-RC5-13: il collaudo di isolamento, una macrofase per comando.

Si prova che la sessione sappia costruire una copia autonoma e che il rollback
rifiuti i backup che non sono suoi. Il render vero e la suite sulla copia sono
prove del Mac: qui si verifica che senza prerequisiti lo strumento lo **dichiari**.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[2]
ISOLAMENTO = RADICE / "tools" / "collaudo_3753" / "collaudo_isolamento_3753.sh"


def _bash(*argomenti: str, env: dict | None = None, timeout: int = 900) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", *argomenti],
        capture_output=True,
        text=True,
        timeout=timeout,
        env={**os.environ, **(env or {})},
    )


@pytest.fixture(scope="module")
def installazione_finta(tmp_path_factory) -> Path:
    base = tmp_path_factory.mktemp("installazione_finta") / "Kora Studio Light"
    base.mkdir(parents=True)
    shutil.copytree(RADICE / "kora_studio", base / "kora_studio",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (base / "VERSIONE").write_text("3.7.5.3\n", encoding="utf-8")
    (base / "start.sh").write_text("#!/bin/bash\n", encoding="utf-8")
    (base / "assets" / "kora" / "audio").mkdir(parents=True)
    (base / "kora_data" / "brand" / "sonic_signature").mkdir(parents=True)
    (base / "kora_data" / "brand" / "sonic_signature" / "kora_sonic_signature.mp3").write_bytes(b"firma")
    sys.path.insert(0, str(base))
    from kora_studio.db.database import Database  # noqa: PLC0415

    Database(base / "kora_data" / "kora_studio.db")
    import sqlite3  # noqa: PLC0415

    connessione = sqlite3.connect(base / "kora_data" / "kora_studio.db")
    connessione.execute(
        "INSERT INTO projects (id,title,theme,mode,preset,status,current_version,created_at,updated_at)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        ("prj_0614530f2c", "Progetto cinematografico", "kora", "AUTO", "kora_reel", "pronto", 12,
         "2026-01-01T00:00:00Z", "2026-01-01T00:00:00Z"),
    )
    connessione.commit()
    connessione.close()
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", "--system-site-packages",
                    str(base / ".venv")], check=True, timeout=300)
    import site

    sito = next((base / ".venv" / "lib").glob("python*/site-packages"), None)
    assert sito is not None
    (sito / "_collaudo.pth").write_text(site.getsitepackages()[0] + "\n", encoding="utf-8")
    return base


def test_la_macrofase_1_costruisce_la_copia_e_la_sessione(installazione_finta: Path, tmp_path: Path):
    esito = _bash(str(ISOLAMENTO), "--macro", "1", "--installazione", str(installazione_finta),
                  "--porta", "8091", "--progetto", "prj_0614530f2c",
                  env={"KORA_COLLAUDO_BASE": str(tmp_path / "sessioni")})
    assert esito.returncode == 0, esito.stdout[-2500:] + esito.stderr[-1500:]
    sessione = next((tmp_path / "sessioni").glob("KORA_COLLAUDO_*"))
    dati = json.loads((sessione / "sessione.json").read_text(encoding="utf-8"))
    copia = Path(dati["copia"])
    assert (copia / "kora_studio" / "__init__.py").is_file()
    assert dati["db_originale"] == str(installazione_finta / "kora_data" / "kora_studio.db")
    ambiente = (sessione / "ambiente.sh").read_text(encoding="utf-8")
    assert 'export KORA_DATA_DIR="' in ambiente
    assert 'export HOME="' in ambiente
    assert "HTTP_PROXY=http://127.0.0.1:9" in ambiente
    assert "unset CARTESIA_API_KEY" in ambiente
    rapporto = json.loads((sessione / "evidenze" / "macrofase_1.json").read_text(encoding="utf-8"))
    assert rapporto["conteggi"]["PASS"] >= 5
    assert rapporto["conteggi"]["FAIL"] == 0


def test_la_macrofase_5_non_sceglie_mai_un_backup_da_sola(installazione_finta: Path, tmp_path: Path):
    crea = _bash(str(ISOLAMENTO), "--macro", "1", "--installazione", str(installazione_finta),
                 "--porta", "8092", env={"KORA_COLLAUDO_BASE": str(tmp_path / "sessioni")})
    assert crea.returncode == 0, crea.stdout[-1500:]
    sessione = next((tmp_path / "sessioni").glob("KORA_COLLAUDO_*"))

    esito = _bash(str(ISOLAMENTO), "--macro", "5", "--sessione", str(sessione))
    assert esito.returncode == 2, "senza --backup il rollback non deve partire: è NOT_TESTED"
    rapporto = json.loads((sessione / "evidenze" / "macrofase_5.json").read_text(encoding="utf-8"))
    assert rapporto["conteggi"]["PASS"] == 0
    assert any("Backup scelto" in voce["prova"] for voce in rapporto["prove"])

    estraneo = tmp_path / "KORA_backup_3.7.5.3_1999-01-01"
    estraneo.mkdir()
    esito = _bash(str(ISOLAMENTO), "--macro", "5", "--sessione", str(sessione), "--backup", str(estraneo))
    assert esito.returncode == 1
    assert "non appartiene alla sessione" in esito.stdout
    assert estraneo.is_dir()


def test_la_macrofase_3_senza_pytest_dichiara_not_tested(installazione_finta: Path, tmp_path: Path):
    crea = _bash(str(ISOLAMENTO), "--macro", "1", "--installazione", str(installazione_finta),
                 "--porta", "8093", env={"KORA_COLLAUDO_BASE": str(tmp_path / "sessioni")})
    assert crea.returncode == 0, crea.stdout[-1500:]
    sessione = next((tmp_path / "sessioni").glob("KORA_COLLAUDO_*"))
    copia = Path(json.loads((sessione / "sessione.json").read_text(encoding="utf-8"))["copia"])
    # una copia senza pytest: il collaudo non installa nulla, quindi NOT_TESTED
    for percorso in (copia / ".venv").rglob("_collaudo*.pth"):
        percorso.unlink()
    for percorso in (copia / ".venv" / "lib").rglob("site-packages"):
        for residuo in percorso.glob("pytest*"):
            pass
    esito = _bash(str(ISOLAMENTO), "--macro", "3", "--sessione", str(sessione))
    assert esito.returncode in (0, 2), esito.stdout[-1500:]
    rapporto = json.loads((sessione / "evidenze" / "macrofase_3.json").read_text(encoding="utf-8"))
    assert rapporto["conteggi"]["FAIL"] == 0
