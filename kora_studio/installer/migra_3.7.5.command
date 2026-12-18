#!/bin/bash
# KORA Studio 3.7.5 — applica la migrazione, una volta sola, con le guardie.
# Richiede: revisione e impronta lette dal dry-run, e un backup verificato.
set -euo pipefail
QUI="$(cd "$(dirname "$0")" && pwd)"
PROGETTO="${1:-}"; shift || true
REVISIONE=""; IMPRONTA=""; BACKUP=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --revisione) REVISIONE="$2"; shift 2 ;;
    --impronta)  IMPRONTA="$2"; shift 2 ;;
    --backup)    BACKUP="$2"; shift 2 ;;
    *) echo "opzione sconosciuta: $1"; exit 1 ;;
  esac
done
if [[ -z "$PROGETTO" || -z "$BACKUP" || -z "$REVISIONE" ]]; then
  echo "uso: $0 prj_XXXX --revisione 61 --impronta <sha> --backup <cartella>"
  exit 1
fi
PY="$QUI/venv/bin/python"
[[ -x "$PY" ]] || PY="python3"
cd "$QUI/app"
"$PY" -m kora_studio.manutenzione migra \
  --progetto "$PROGETTO" --revisione "$REVISIONE" --impronta "$IMPRONTA" \
  --backup "$BACKUP" --giornale "$QUI/migrazione_3.7.5.jsonl" \
  --out "$QUI/migrazione_${PROGETTO}_$(date +%Y%m%d_%H%M%S).json"
