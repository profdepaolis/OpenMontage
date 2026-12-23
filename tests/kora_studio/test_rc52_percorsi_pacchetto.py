"""RC5.2 · il pacchetto si riconosce dalla sua radice (fase 0).

Invocata dalla radice del pacchetto estratto, la fase 0 dichiarava «contesto non
riconosciuto» perché il codice sta in `app/`: due FAIL per un pacchetto sano.
Il riconoscimento ora guarda anche quel caso.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
STRUMENTO = RADICE / "tools" / "collaudo_3753" / "percorsi_3753.py"


def _pacchetto(tmp_path: Path) -> Path:
    base = tmp_path / "KORA_3.7.5.3_aggiornamento_macOS_Intel_rc5.2"
    (base / "app" / "kora_studio").mkdir(parents=True)
    (base / "app" / "kora_studio" / "__init__.py").write_text("", encoding="utf-8")
    (base / "collaudo").mkdir()
    (base / "VERSIONE").write_text("3.7.5.3\n", encoding="utf-8")
    (base / "SHA256SUMS").write_text("", encoding="utf-8")
    return base


def _percorsi(radice: Path) -> dict:
    esito = subprocess.run(
        [sys.executable, str(STRUMENTO), "--radice", str(radice), "--json"],
        capture_output=True, text=True, timeout=120,
    )
    return json.loads(esito.stdout)


def test_radice_del_pacchetto_riconosciuta(tmp_path):
    base = _pacchetto(tmp_path)
    dati = _percorsi(base)
    assert dati["tipo"] == "pacchetto"
    assert dati["versione"] == "3.7.5.3"
    assert Path(dati["radice_app"]) == base / "app"


def test_radice_app_continua_a_funzionare(tmp_path):
    base = _pacchetto(tmp_path)
    dati = _percorsi(base / "app")
    assert dati["tipo"] == "pacchetto"


def test_cartella_qualsiasi_resta_sconosciuta(tmp_path):
    (tmp_path / "vuota").mkdir()
    assert _percorsi(tmp_path / "vuota")["tipo"] == "sconosciuta"
