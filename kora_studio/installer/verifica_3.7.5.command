#!/bin/bash
# KORA Studio 3.7.5 — verifica dell'installazione. Non scrive nei dati, non avvia nulla.
set -euo pipefail
QUI="$(cd "$(dirname "$0")" && pwd)"
PY="$QUI/venv/bin/python"
[[ -x "$PY" ]] || PY="python3"
cd "$QUI/app"
"$PY" - <<'PY'
import json
import shutil
from pathlib import Path

esito = {"ok": True, "controlli": []}


def controllo(nome, valore, atteso=None):
    ok = bool(valore) if atteso is None else valore == atteso
    esito["controlli"].append({"controllo": nome, "valore": valore, "atteso": atteso, "ok": ok})
    if not ok:
        esito["ok"] = False


import kora_studio
from kora_studio import versione

controllo("versione pacchetto", kora_studio.__version__, versione.VERSIONE)
controllo("versione dichiarata", versione.VERSIONE, "3.7.5")
controllo("interfaccia compilata", Path("kora_studio/frontend/out/index.html").is_file(), True)
controllo("ffmpeg nel PATH", bool(shutil.which("ffmpeg")))

try:
    from kora_studio.config import DB_PATH

    controllo("database presente", Path(DB_PATH).is_file(), True)
    if Path(DB_PATH).is_file():
        import sqlite3

        conn = sqlite3.connect(str(DB_PATH))
        controllo("database integro", conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        controllo("progetti", conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0])
        conn.close()
except Exception as errore:  # pragma: no cover - diagnosi, non collaudo
    esito["controlli"].append({"controllo": "database", "errore": str(errore), "ok": False})
    esito["ok"] = False

try:
    from kora_studio.agents import sonic_signature

    asset = sonic_signature.asset_attuale() or {}
    controllo("firma presente", bool(asset.get("file")))
    controllo("firma approvata", bool(asset.get("approvato")))
    controllo(
        "firma ufficiale (sha256)",
        str(asset.get("sha256") or "")[:16],
        "d7d6ebae185d64c8",
        )
except Exception as errore:  # pragma: no cover
    esito["controlli"].append({"controllo": "firma", "errore": str(errore), "ok": False})

print(json.dumps(esito, ensure_ascii=False, indent=2))
raise SystemExit(0 if esito["ok"] else 1)
PY
