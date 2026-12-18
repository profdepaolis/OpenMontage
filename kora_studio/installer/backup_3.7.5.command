#!/bin/bash
# KORA Studio 3.7.5 — backup completo e verificato. Non migra, non modifica i dati.
set -euo pipefail
QUI="$(cd "$(dirname "$0")" && pwd)"
DATA="$(date +%Y%m%d_%H%M%S)"
DESTINAZIONE="${1:-$HOME/KORA Backup 3.7.5 $DATA}"
PY="$QUI/venv/bin/python"
[[ -x "$PY" ]] || PY="python3"
cd "$QUI/app"
mkdir -p "$DESTINAZIONE"
echo "backup in corso: $DESTINAZIONE"
"$PY" -m kora_studio.manutenzione backup --destinazione "$DESTINAZIONE" \
  --out "$DESTINAZIONE/backup_$DATA.json"
echo
echo "verifica del backup:"
"$PY" -m kora_studio.manutenzione verifica --backup "$DESTINAZIONE"
