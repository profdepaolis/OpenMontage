"""RC5.1 — A-RC5-08 e A-RC5-10: prova della copia isolata e contratto della fase 2.

Questi test non eseguono un'installazione vera (servirebbe il pacchetto e un Mac):
provano il **contratto** degli strumenti, cioè che le opzioni documentate siano
accettate, che il rollback non scelga mai un backup implicito e che la fase 2 del
collaudo cumulativo parli con la prova usando i parametri che la prova conosce.
La prova completa sulla copia è registrata a parte, con il pacchetto reale.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
STRUMENTI = RADICE / "tools" / "collaudo_3753"
PROVA = STRUMENTI / "prova_copia_isolata_3753.sh"
CUMULATIVO = STRUMENTI / "collaudo_cumulativo_3753.sh"


def _bash(*argomenti: str, env: dict | None = None, timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", *argomenti],
        capture_output=True,
        text=True,
        timeout=timeout,
        env={**os.environ, **(env or {})},
    )


def test_la_prova_dichiara_il_contratto_che_la_fase_2_usa():
    """A-RC5-10: --cartella deve essere un'opzione vera, non un errore."""
    esito = _bash(str(PROVA), "--help")
    assert esito.returncode == 0, esito.stderr
    for opzione in ("--cartella", "--zip", "--script", "--sessione", "--out",
                    "--porta", "--python", "--simula-fallimento"):
        assert opzione in esito.stdout, f"opzione documentata assente: {opzione}"


def test_opzione_sconosciuta_viene_rifiutata_con_codice_dichiarato():
    esito = _bash(str(PROVA), "--cartella", "/tmp/qualcosa", "--opzione-inventata")
    assert esito.returncode == 64
    assert "opzione non riconosciuta" in esito.stderr


def test_la_prova_non_cerca_piu_il_backup_piu_recente():
    """A-RC5-08: nessuna selezione implicita, nessun rm -rf su percorsi trovati."""
    testo = PROVA.read_text(encoding="utf-8")
    assert not re.search(r'ls\s+-dt\s+"\$HOME"/KORA_backup', testo), "selezione implicita del backup"
    assert "rm -rf \"$d\"" not in testo, "cancellazione di un percorso trovato per nome"
    assert "sessione_collaudo_3753.py" in testo, "la proprietà dei backup deve passare dalla sessione"
    assert "--simula-fallimento" in testo


def test_fase_2_parla_con_la_prova_usando_i_suoi_parametri(tmp_path: Path):
    """A-RC5-10: la fase 2 non deve più passare opzioni che lo strumento ignora."""
    finto_zip = tmp_path / "pacchetto_non_valido.zip"
    with zipfile.ZipFile(finto_zip, "w") as archivio:
        archivio.writestr("leggimi.txt", "non è un pacchetto KORA\n")
    cartella = tmp_path / "copia"
    cartella.mkdir()
    sessione = tmp_path / "sessione"
    esito_sessione = subprocess.run(
        [sys.executable, str(STRUMENTI / "sessione_collaudo_3753.py"), "--crea",
         "--base", str(tmp_path / "sessioni"), "--json"],
        capture_output=True, text=True, timeout=120,
    )
    assert esito_sessione.returncode == 0, esito_sessione.stderr
    sessione = Path(json.loads(esito_sessione.stdout)["sessione"])

    rapporto = tmp_path / "fase2.json"
    esito = _bash(
        str(CUMULATIVO), "--fase", "2",
        "--cartella", str(cartella),
        "--pacchetto", str(finto_zip),
        "--sessione", str(sessione),
        "--python", sys.executable,
        "--out", str(rapporto),
        timeout=900,
    )
    testo = esito.stdout + esito.stderr
    assert "opzione non riconosciuta" not in testo, testo[-2000:]
    assert esito.returncode in (0, 1), testo[-2000:]
    dati = json.loads(rapporto.read_text(encoding="utf-8"))
    prove = [voce["prova"] for voce in dati["prove"]]
    assert any("copia isolata" in prova.lower() for prova in prove), prove
