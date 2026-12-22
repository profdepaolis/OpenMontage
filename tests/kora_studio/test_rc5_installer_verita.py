"""RC5 · A-RC4-02 — `.env` assente non significa «credenziali assenti».

Il difetto: senza `.env` l'installer scriveva «chiave assente» e «nessuna
credenziale». Non era una misura: era un'assenza inventata, perché la chiave può
stare nell'ambiente del processo. Qui si prova che i tre stati sono distinti e
che il valore della chiave **non finisce da nessuna parte**.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[2]
INSTALLER = RADICE / "aggiorna_kora_3.7.5.3.sh"

pytestmark = pytest.mark.skipif(not INSTALLER.is_file(), reason="installer 3.7.5.3 assente")


def _finta_installazione(tmp_path: Path) -> Path:
    """Una cartella che passa il riconoscimento senza essere un'installazione vera."""
    cartella = tmp_path / "installazione"
    for pezzo in ("kora_studio/api", "kora_data", "assets", ".venv/bin"):
        (cartella / pezzo).mkdir(parents=True, exist_ok=True)
    (cartella / "kora_studio" / "api" / "app.py").write_text("", encoding="utf-8")
    (cartella / "kora_studio" / "__init__.py").write_text("", encoding="utf-8")
    (cartella / "VERSIONE").write_text("3.7.5.3\n", encoding="utf-8")
    (cartella / "start.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    (cartella / "start.sh").chmod(0o755)
    # l'installer riusa la .venv esistente e si ferma senza: qui punta all'interprete
    # del test, così il controllo arriva alla sezione delle credenziali
    (cartella / ".venv" / "bin" / "python").symlink_to(sys.executable)
    return cartella


def _esegui(tmp_path: Path, cartella: Path, ambiente: dict) -> tuple[subprocess.CompletedProcess, Path]:
    evidenze = tmp_path / "evidenze"
    base = {
        chiave: valore
        for chiave, valore in os.environ.items()
        if not chiave.endswith("_API_KEY")  # niente chiavi ereditate dal test runner
    }
    esito = subprocess.run(
        [
            "bash",
            str(INSTALLER),
            "--verifica",
            "--cartella",
            str(cartella),
            "--evidenze",
            str(evidenze),
        ],
        capture_output=True,
        text=True,
        timeout=180,
        env={**base, "HOME": str(tmp_path / "casa"), **ambiente},
    )
    return esito, evidenze


def _rapporto(evidenze: Path) -> dict:
    percorso = evidenze / "rapporto_installer.json"
    assert percorso.is_file(), "le evidenze vanno conservate anche quando la verifica fallisce"
    return json.loads(percorso.read_text(encoding="utf-8"))


def test_senza_env_lo_stato_delle_credenziali_non_si_dichiara_assente(tmp_path):
    cartella = _finta_installazione(tmp_path)
    esito, evidenze = _esegui(tmp_path, cartella, {})
    credenziali = _rapporto(evidenze)["credenziali"]

    assert credenziali["env_presente"] is False
    assert "non determinabile" in credenziali["cartesia"], (
        "senza .env e senza chiave nell'ambiente la risposta onesta è «non determinabile»"
    )
    assert credenziali["in_ambiente"]["CARTESIA_API_KEY"] == "assente"
    riepilogo = (evidenze / "riepilogo.txt").read_text(encoding="utf-8")
    assert "non determinabile" in riepilogo
    # la vecchia frase assoluta non deve più comparire
    assert "nessuna chiave, nessun .env" not in riepilogo
    assert esito.returncode == 1, "la verifica su una cartella finta deve fallire, non sorridere"


def test_una_chiave_nell_ambiente_si_vede_senza_stamparla(tmp_path):
    cartella = _finta_installazione(tmp_path)
    segreto = "segreto-di-prova-123456"
    esito, evidenze = _esegui(tmp_path, cartella, {"CARTESIA_API_KEY": segreto})

    credenziali = _rapporto(evidenze)["credenziali"]
    assert credenziali["env_presente"] is False
    assert credenziali["in_ambiente"]["CARTESIA_API_KEY"] == "presente"
    assert "ambiente" in credenziali["cartesia"]
    assert "non determinabile" not in credenziali["cartesia"]

    # il valore non deve finire né sullo schermo né nelle evidenze
    testi = [esito.stdout, esito.stderr] + [
        percorso.read_text(encoding="utf-8", errors="ignore")
        for percorso in evidenze.rglob("*")
        if percorso.is_file()
    ]
    for testo in testi:
        assert segreto not in testo, "la chiave è stata letta o stampata: non deve accadere"


def test_con_env_senza_chiave_si_dice_non_dichiarata_e_non_assente(tmp_path):
    cartella = _finta_installazione(tmp_path)
    (cartella / ".env").write_text("ALTRA_VARIABILE=1\n", encoding="utf-8")

    esito, evidenze = _esegui(tmp_path, cartella, {})
    credenziali = _rapporto(evidenze)["credenziali"]
    assert credenziali["env_presente"] is True
    assert "non dichiarata" in credenziali["cartesia"], (
        "con il .env presente e senza la chiave, lo stato è «non dichiarata», non «assente»"
    )
    assert "assente" not in credenziali["cartesia"]
