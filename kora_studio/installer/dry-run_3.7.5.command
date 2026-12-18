#!/bin/bash
# KORA Studio 3.7.5 — dry-run della migrazione: legge, riferisce, NON scrive.
set -euo pipefail
QUI="$(cd "$(dirname "$0")" && pwd)"
PY="$QUI/venv/bin/python"
[[ -x "$PY" ]] || PY="python3"
if [[ -z "${1:-}" ]]; then
  echo "uso: $0 prj_XXXXXXXX"
  echo
  echo "progetti disponibili:"
  cd "$QUI/app" && "$PY" - <<'PY'
import sqlite3
from kora_studio.config import DB_PATH
conn = sqlite3.connect(str(DB_PATH))
for riga in conn.execute("SELECT id, title, current_version FROM projects ORDER BY updated_at DESC LIMIT 20"):
    print(f"  {riga[0]}  v{riga[2]}  {riga[1]}")
conn.close()
PY
  exit 1
fi
cd "$QUI/app"
OUT="$QUI/dry-run_$1_$(date +%Y%m%d_%H%M%S).json"
"$PY" -m kora_studio.manutenzione dry-run --progetto "$1" --out "$OUT"
echo
echo "piano scritto in: $OUT"
echo "per applicare:  ./migra_3.7.5.command $1 --revisione <dal piano> --impronta <dal piano> --backup <cartella>"
