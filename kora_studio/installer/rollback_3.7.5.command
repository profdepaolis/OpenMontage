#!/bin/bash
# KORA Studio 3.7.5 — rollback: rimette il progetto com'era, senza perdere revisioni.
set -euo pipefail
QUI="$(cd "$(dirname "$0")" && pwd)"
if [[ $# -lt 2 ]]; then
  echo "uso: $0 prj_XXXX <cartella_backup>"
  exit 1
fi
PY="$QUI/venv/bin/python"
[[ -x "$PY" ]] || PY="python3"
cd "$QUI/app"
"$PY" -m kora_studio.manutenzione rollback \
  --progetto "$1" --backup "$2" --giornale "$QUI/migrazione_3.7.5.jsonl" \
  --out "$QUI/rollback_$1_$(date +%Y%m%d_%H%M%S).json"
