"""RC5.2 · compatibilità Bash 3.2 (A-RC51-01).

Sul Mac Intel bash è la 3.2.57. L'espansione `$NOME` seguita da un carattere
accentato è stata indicata dal PO fra le cause del collaudo respinto: qui si
verifica che il controllo la trovi, e che **tutti** gli script del pacchetto
siano puliti — altrimenti il pacchetto RC5.2 non si costruisce.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
STRUMENTO = RADICE / "tools" / "collaudo_3753" / "verifica_bash32_3753.py"


def _esegui(*argomenti: str) -> tuple[int, str]:
    esito = subprocess.run(
        [sys.executable, str(STRUMENTO), *argomenti], capture_output=True, text=True, timeout=120
    )
    return esito.returncode, esito.stdout


def test_trova_variabile_seguita_da_unicode(tmp_path):
    script = tmp_path / "esempio.sh"
    script.write_text(
        'echo "cercato «$rel» nel pacchetto"\necho "ok ${rel}»"\nexport A=1\n', encoding="utf-8"
    )
    codice, uscita = _esegui(str(script), "--json")
    assert codice == 1
    rapporto = json.loads(uscita)
    assert len(rapporto["violazioni"]) == 1
    violazione = rapporto["violazioni"][0]
    assert violazione["riga"] == 1
    assert "scrivere ${rel}" in violazione["dettaglio"]


def test_trova_costrutti_di_bash4(tmp_path):
    script = tmp_path / "moderno.sh"
    script.write_text("declare -A mappa\nmapfile -t righe < file\n", encoding="utf-8")
    codice, uscita = _esegui(str(script), "--json")
    assert codice == 1
    tipi = {voce["tipo"] for voce in json.loads(uscita)["violazioni"]}
    assert tipi == {"P2"}


def test_script_del_pacchetto_puliti():
    codice, uscita = _esegui("--cartella", str(RADICE), "--json")
    rapporto = json.loads(uscita)
    assert rapporto["violazioni"] == [], rapporto["violazioni"]
    assert codice == 0
    assert rapporto["file"] >= 20
