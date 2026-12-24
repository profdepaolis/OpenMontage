"""RC5.2 · la rete non viene dedotta dai proxy o da un report incompleto."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[2]
STRUMENTO = RADICE / "tools" / "collaudo_3753" / "rete_chiusa_3753.py"


def _modulo():
    specifica = importlib.util.spec_from_file_location("rete_chiusa_3753", STRUMENTO)
    modulo = importlib.util.module_from_spec(specifica)
    specifica.loader.exec_module(modulo)
    return modulo


def _report(**extra) -> dict:
    dati = {
        "installazione": "/tmp/installazione",
        "sufficiente": True,
        "codice_uscita": 0,
        "conteggi": {"PASS": 1, "FAIL": 0, "WARN": 0, "NOT_TESTED": 0},
        "prove": [{"stato": "PASS", "prova": "Blocco della rete con sandbox-exec"}],
    }
    dati.update(extra)
    return dati


@pytest.mark.skipif(sys.platform != "linux", reason="il ramo Linux va provato solo su Linux")
def test_su_linux_le_sonde_non_fingono_pass(tmp_path: Path):
    installation = tmp_path / "installazione"
    installation.mkdir()
    uscita = tmp_path / "rete.json"
    esito = subprocess.run(
        [sys.executable, str(STRUMENTO), "--installazione", str(installation), "--sonde", "--out", str(uscita)],
        capture_output=True, text=True, timeout=120,
    )
    assert esito.returncode == 2
    rapporto = json.loads(uscita.read_text(encoding="utf-8"))
    assert rapporto["conteggi"]["PASS"] == 0
    assert rapporto["conteggi"]["NOT_TESTED"] >= 1


def test_proxy_non_e_una_prova_di_blocco():
    modulo = _modulo()
    rapporto = _report(prove=[{"stato": "PASS", "prova": "Proxy verso 127.0.0.1:9"}])
    stato, _ = modulo.evalua_report(rapporto)
    assert stato == "NOT_TESTED"


def test_report_con_sonde_complete_puo_passare():
    modulo = _modulo()
    stato, _ = modulo.evalua_report(_report())
    assert stato == "PASS"


def test_solo_controllo_esterno_non_basta():
    modulo = _modulo()
    rapporto = _report(
        sufficiente=False,
        prove=[{"stato": "PASS", "prova": "Controllo esterno raggiunto"}],
    )
    stato, _ = modulo.evalua_report(rapporto)
    assert stato == "NOT_TESTED"


def test_sonda_ancora_aperta_e_fail():
    modulo = _modulo()
    rapporto = _report(
        sufficiente=False, codice_uscita=1,
        conteggi={"PASS": 0, "FAIL": 1, "WARN": 0, "NOT_TESTED": 0},
        prove=[{"stato": "FAIL", "prova": "Rete ancora raggiungibile"}],
    )
    stato, _ = modulo.evalua_report(rapporto)
    assert stato == "FAIL"


def test_report_vuoto_non_diventa_pass():
    modulo = _modulo()
    stato, _ = modulo.evalua_report({})
    assert stato == "NOT_TESTED"
