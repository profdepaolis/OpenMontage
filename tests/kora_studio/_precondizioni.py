"""Precondizioni dichiarate per la suite (A06).

Alcuni test esercitano contenuti che NON viaggiano nel pacchetto di
aggiornamento (il pacchetto contiene solo codice: `assets/` è dato del PO e
l'installer non lo distribuisce né lo applica) oppure richiede un binario che
su una macchina conforme installa il"installer tessus 8.0.1".

In assenza di tali precondizioni i test vanno saltati con motivazione tecnica
verificabile: mai fallire con errori fuorvianti, mai passare senza la prova.
Nel repository/installazione le asserzioni restano invariate.
"""

from __future__ import annotations

import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ASSETS_KORA = REPO_ROOT / "assets" / "kora"
ASSETS_MANCANTI = not ASSETS_KORA.is_dir()
MOTIVO_ASSETS = (
    "assets/kora assente in questo layout (pacchetto estratto: l'installer non "
    "distribuisce i dati KORA); si prova nel repository o sull'installazione reale"
)
FFPROBE_ASSENTE = shutil.which("ffprobe") is None
MOTIVO_FFPROBE = (
    "ffprobe assente: su una installazione conforme la coppia ffmpeg/ffprobe 8.0.1 "
    "(tessus x86_64) è un prerequisito verificato dall'installer; la prova richiede il binario"
)


def interprete_conforme() -> bool:
    """True se l'ambiente in cui gira la suite possiede un interprete con i requisiti.

    Il collaudo cumulativo (fase 0) risolve il proprio interprete in questo ordine:
    `KORA_COLLAUDO_PYTHON` (installazione reale) → `<RADICE>/.venv` → venv di sessione.
    In un estratto nudo cade sull'interprete di sistema, che non ha i requisiti:
    il collaudo stesso dichiara FAIL per ffmpeg (by design), quindi questa prova —
    che esige rc=0 — non è eseguibile lì.
    """
    import os
    import subprocess

    esplicito = os.environ.get("KORA_COLLAUDO_PYTHON", "").strip()
    if esplicito and Path(esplicito).is_file():
        return True
    if (REPO_ROOT / ".venv" / "bin" / "python").is_file():
        return True
    try:
        esito = subprocess.run(
            ["python3", "-c", "import dotenv, fastapi, jsonschema, pydantic"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30,
        )
        return esito.returncode == 0
    except Exception:
        return False

MOTIVO_INTERPRETE = (
    "fase 0 del collaudo cumulativo: richiede un interprete con i requisiti installati "
    "(installazione reale o RADICE/.venv); in un estratto nudo il collaudo stesso dichiara "
    "FAIL per ffmpeg — by design — e questa prova, che esige rc=0, non è eseguibile"
)
