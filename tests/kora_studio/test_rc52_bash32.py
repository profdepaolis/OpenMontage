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
    radici = [RADICE]
    # nel pacchetto estratto servono anche gli script della radice (collaudo/,
    # il .command, aggiorna_*.sh): il controllo vale su entrambi i layout
    if (RADICE / "app").is_dir() is False and (RADICE.parent / "VERSIONE").is_file():
        radici.append(RADICE.parent)
    tot = 0
    for rad in radici:
        codice, uscita = _esegui("--cartella", str(rad), "--json")
        rapporto = json.loads(uscita)
        assert rapporto["violazioni"] == [], (rad, rapporto["violazioni"])
        assert codice == 0
        tot += rapporto["file"]
    assert tot >= 20

def test_cartella_scende_nelle_sottocartelle(tmp_path):
    """Il pacchetto mette gli script in collaudo/: cercare solo in radice li mancherebbe."""
    (tmp_path / "collaudo").mkdir()
    (tmp_path / "aggiorna.sh").write_text("echo ok\n", encoding="utf-8")
    (tmp_path / "collaudo" / "strumento.sh").write_text('echo «$x»\n', encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "estraneo.sh").write_text("declare -A m\n", encoding="utf-8")
    codice, uscita = _esegui("--cartella", str(tmp_path), "--json")
    rapporto = json.loads(uscita)
    assert codice == 1
    assert rapporto["file"] == 2  # node_modules escluso
    file_violati = [voce["file"] for voce in rapporto["violazioni"]]
    assert len(file_violati) == 1
    assert file_violati[0].endswith("collaudo/strumento.sh")
