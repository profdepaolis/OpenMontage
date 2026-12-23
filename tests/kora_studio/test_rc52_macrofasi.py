"""RC5.2 · le macrofasi del collaudo cumulativo (A-RC51-07…18).

La RC5.2 aggiunge due punti alla catena: la rialocazione **verificata** dentro la
macrofase 1 e la macrofase 7 di analisi indipendente. Qui si verifica che la
sequenza resti «un comando per macrofase», che una macrofase senza prerequisiti
dica NOT_TESTED invece di fingere un PASS, e che la settima esista davvero.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
COLLAUDO = RADICE / "tools" / "collaudo_3753" / "collaudo_isolamento_3753.sh"


def _esegui(*argomenti: str, lavoro: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(COLLAUDO), *argomenti], capture_output=True, text=True, timeout=300,
        cwd=str(lavoro or RADICE),
    )


def _pulito(esito: subprocess.CompletedProcess) -> str:
    """Senza codici colore: i verdi e i rossi non devono entrare nelle asserzioni."""
    return re.sub(r"\x1b\[[0-9;]*m", "", esito.stdout)


def test_aiuto_elenca_le_sette_macrofasi():
    esito = _esegui("--help")
    testo = _pulito(esito)
    assert esito.returncode == 0
    assert "7  analisi" in testo
    assert "Le sette macrofasi" in testo
    # il testo di aiuto si ferma prima del codice, non porta dentro set -uo pipefail
    assert "set -uo pipefail" not in testo
    assert testo.lstrip().startswith("KORA STUDIO")


def test_ottava_macrofase_rifiutata():
    esito = _esegui("--macro", "8")
    assert esito.returncode == 64
    assert "1…7" in esito.stderr


def test_macrofase_7_senza_sessione_non_finge(tmp_path):
    esito = _esegui("--macro", "7", "--sessione", str(tmp_path / "vuota"), lavoro=tmp_path)
    assert esito.returncode in (2, 21)
    assert "PASS" not in esito.stdout or "Sessione" not in esito.stdout


def test_macrofase_7_senza_progetto_dichiara_not_tested(tmp_path):
    sessione = tmp_path / "sessione"
    (sessione / "copia" / "installazione" / "kora_studio").mkdir(parents=True)
    (sessione / "log").mkdir()
    (sessione / "evidenze").mkdir()
    (sessione / "sessione.json").write_text(
        json.dumps({"copia": str(sessione / "copia" / "installazione")}), encoding="utf-8"
    )
    esito = _esegui("--macro", "7", "--sessione", str(sessione), lavoro=tmp_path)
    assert esito.returncode == 2
    assert "NOT_TESTED Progetto da analizzare" in _pulito(esito)
