#!/usr/bin/env bash
# Audit RC5.1 in sola lettura: un solo comando, Bash 3.2 compatible.
# Non installa, non rende, non esegue rollback e non avvia sonde di rete.
set -uo pipefail

RADICE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EVIDENZE=""
INSTALLAZIONE=""
DB=""
DB_ORIGINALE=""
RENDER_JSON=""
CARTELLA_PROGETTO=""
MP4=""
ASSET_FIRMA=""
WORKDIR=""
OUT=""
PYTHON=""

usage() {
  printf '%s\n' \
    'Uso: bash audit_pre_rollback_3753.sh --evidenze DIR [--installazione DIR] [opzioni]' \
    '  --db FILE --db-originale FILE --render-json FILE --mp4 FILE' \
    '  --cartella-progetto DIR --asset-firma FILE --workdir DIR --out FILE --python FILE' \
    'ID fissi: prj_62154ab84c / job_6f0ec873a9; canonico: prj_0614530f2c.'
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --evidenze) EVIDENZE="$2"; shift 2 ;;
    --installazione) INSTALLAZIONE="$2"; shift 2 ;;
    --db) DB="$2"; shift 2 ;;
    --db-originale) DB_ORIGINALE="$2"; shift 2 ;;
    --render-json) RENDER_JSON="$2"; shift 2 ;;
    --cartella-progetto) CARTELLA_PROGETTO="$2"; shift 2 ;;
    --mp4) MP4="$2"; shift 2 ;;
    --asset-firma) ASSET_FIRMA="$2"; shift 2 ;;
    --workdir) WORKDIR="$2"; shift 2 ;;
    --out) OUT="$2"; shift 2 ;;
    --python) PYTHON="$2"; shift 2 ;;
    --help|-h) usage; exit 0 ;;
    *) printf 'opzione sconosciuta: %s\n' "$1" >&2; usage >&2; exit 64 ;;
  esac
done

EVIDENZE="${EVIDENZE:-$HOME/KORA_COLLAUDO_RC51/evidenze}"
INSTALLAZIONE="${INSTALLAZIONE:-$HOME/Documents/Kora Studio Light}"
RENDER_JSON="${RENDER_JSON:-$EVIDENZE/render_reale.json}"
if [ -z "$DB" ]; then
  if [ -f "$INSTALLAZIONE/kora_data/kora_studio.db" ]; then
    DB="$INSTALLAZIONE/kora_data/kora_studio.db"
  else
    DB="$EVIDENZE/kora_studio.db"
  fi
fi
WORKDIR="${WORKDIR:-$EVIDENZE/audit_pre_rollback}"
OUT="${OUT:-$WORKDIR/audit_pre_rollback.json}"
if [ -z "$PYTHON" ]; then
  if [ -x "$INSTALLAZIONE/.venv/bin/python" ]; then
    PYTHON="$INSTALLAZIONE/.venv/bin/python"
  else
    PYTHON="python3"
  fi
fi

COMANDO=(
  "$PYTHON" "$RADICE/audit_pre_rollback_3753.py"
  --installazione "$INSTALLAZIONE"
  --db "$DB"
  --render-json "$RENDER_JSON"
  --progetto prj_62154ab84c
  --job job_6f0ec873a9
  --progetto-canonico prj_0614530f2c
  --workdir "$WORKDIR"
  --out "$OUT"
  --cartella-bash "$RADICE"
)
if [ -n "$DB_ORIGINALE" ]; then COMANDO+=(--db-originale "$DB_ORIGINALE"); fi
if [ -n "$CARTELLA_PROGETTO" ]; then COMANDO+=(--cartella-progetto "$CARTELLA_PROGETTO"); fi
if [ -n "$MP4" ]; then COMANDO+=(--mp4 "$MP4"); fi
if [ -n "$ASSET_FIRMA" ]; then COMANDO+=(--asset-firma "$ASSET_FIRMA"); fi

"${COMANDO[@]}"
