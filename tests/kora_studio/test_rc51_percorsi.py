"""RC5.1 — A-RC5-07: risoluzione dei percorsi e della versione.

Questi test provano gli strumenti su layout veri ma finti (repository, pacchetto
estratto, installazione) e su sessioni temporanee. Non riguardano il motore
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


# ------------------------------------------------------------- A-RC5-07
@pytest.mark.skipif(not (RADICE / ".git").exists(), reason="il layout del pacchetto rileva \"pacchetto\" per definizione; il caso repository si prova nel repository")
def test_percorsi_riconosce_il_repository():
    esito = _esegui(str(STRUMENTI / "percorsi_3753.py"), "--radice", str(RADICE), "--json")
    assert esito.returncode == 0, esito.stderr
    dati = json.loads(esito.stdout)
    assert dati["tipo"] == "repository"
    assert dati["versione"] == (RADICE / "VERSIONE").read_text(encoding="utf-8").strip()
    assert dati["versione_origine"] == str(RADICE / "VERSIONE")


def test_percorsi_trova_la_versione_nel_pacchetto_estratto(tmp_path: Path):
    """A-RC5-07: nel pacchetto VERSIONE sta sopra `app/`, non dentro."""
    base = _pacchetto_finto(tmp_path / "KORA_finto")
    app = base / "app"
    assert not (app / "VERSIONE").exists()

    esito = _esegui(str(app / "tools" / "collaudo_3753" / "percorsi_3753.py"), "--radice", str(app), "--json")
    assert esito.returncode == 0, esito.stderr
    dati = json.loads(esito.stdout)
    assert dati["tipo"] == "pacchetto"
    assert dati["versione"] == "3.7.5.3"
    assert dati["versione_origine"] == str(base / "VERSIONE")
    assert Path(dati["radice_app"]) == app


def test_percorsi_riconosce_un_installazione(tmp_path: Path):
    base = tmp_path / "Kora Studio Light"
    (base / "kora_studio").mkdir(parents=True)
    (base / "kora_data").mkdir()
    (base / "start.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    (base / "VERSIONE").write_text("3.7.5.3\n", encoding="utf-8")
    esito = _esegui(str(STRUMENTI / "percorsi_3753.py"), "--radice", str(base), "--json")
    dati = json.loads(esito.stdout)
    assert dati["tipo"] == "installazione"
    assert dati["installazione"] is True


def test_fase0_nel_pacchetto_estratto_non_dichiara_fail_di_versione(tmp_path: Path):
    """La fase 0 eseguita da app/tools/collaudo_3753 deve trovare il VERSIONE."""
    base = _pacchetto_finto(tmp_path / "KORA_finto")
    app = base / "app"
    strumenti = app / "tools" / "collaudo_3753"
    (strumenti / "collaudo_cumulativo_3753.sh").write_text(
        (STRUMENTI / "collaudo_cumulativo_3753.sh").read_text(encoding="utf-8"), encoding="utf-8"
    )
    # il pacchetto non ha kora_studio completo: la fase 0 deve degradare, non mentire
    esito = subprocess.run(
        ["bash", str(strumenti / "collaudo_cumulativo_3753.sh"), "--fase", "0",
         "--out", str(tmp_path / "fase0.json"), "--python", sys.executable],
        capture_output=True, text=True, timeout=300,
    )
    rapporto = json.loads((tmp_path / "fase0.json").read_text(encoding="utf-8"))
    prove = {voce["prova"]: voce for voce in rapporto["prove"]}
    assert "Versione dichiarata" in prove
    assert prove["Versione dichiarata"]["stato"] == "PASS", prove["Versione dichiarata"]
    assert "pacchetto" in prove["Contesto del collaudo"]["dettaglio"]
    assert esito.returncode in (0, 1)


