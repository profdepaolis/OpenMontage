#!/bin/bash
# =============================================================================
#  KORA Studio 3.7.2 — installazione su macOS
#  ATTENZIONE: questo script NON è stato eseguito su un Mac durante l'audit.
#  Verificato solo per sintassi (bash -n). Non installa nulla al posto tuo:
#  se manca un prerequisito, si ferma e ti dice cosa fare.
# =============================================================================
set -euo pipefail

ROSSO="\033[31m"; VERDE="\033[32m"; GIALLO="\033[33m"; NORMALE="\033[0m"
ok()   { printf "${VERDE}[OK]${NORMALE} %s\n" "$1"; }
info() { printf "[..] %s\n" "$1"; }
att()  { printf "${GIALLO}[!]${NORMALE} %s\n" "$1"; }
err()  { printf "${ROSSO}[X]${NORMALE} %s\n" "$1" >&2; }

RADICE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$RADICE"
KORA_HOME="${HOME}/.kora"
PORTA="${KORA_PORTA:-8020}"
BACKUP="${KORA_HOME}/backup_$(date +%Y%m%d-%H%M)"

err "Questo script presuppone di trovarsi nella cartella della release."
info "Cartella corrente: ${RADICE}"

# ---------------------------------------------------------------- 1. sistema
if [[ "$(uname -s)" != "Darwin" ]]; then
  err "Questo script è per macOS. Su Linux usa setup.sh."
  exit 1
fi
ok "macOS $(sw_vers -productVersion 2>/dev/null || echo 'versione non rilevata')"

# ------------------------------------------------------------ 2. prerequisiti
MANCANTI=0

if command -v python3 >/dev/null 2>&1; then
  PY_VER="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
  case "$PY_VER" in
    3.11|3.12|3.13|3.14) ok "python3 ${PY_VER}" ;;
    *) att "python3 ${PY_VER}: consigliato 3.11 o 3.12"; MANCANTI=1 ;;
  esac
else
  err "python3 assente. Installa con: brew install python@3.12"; MANCANTI=1
fi

if command -v node >/dev/null 2>&1; then
  ok "node $(node -v)"
else
  err "node assente. Installa con: brew install node@20"; MANCANTI=1
fi

if command -v ffmpeg >/dev/null 2>&1 && command -v ffprobe >/dev/null 2>&1; then
  ok "ffmpeg e ffprobe presenti"
else
  err "ffmpeg/ffprobe assenti. Installa con: brew install ffmpeg"; MANCANTI=1
fi

if command -v brew >/dev/null 2>&1; then ok "homebrew presente"; else att "homebrew assente (serve solo per installare i prerequisiti)"; fi

if [[ "${MANCANTI}" -ne 0 ]]; then
  err "Mancano prerequisiti: installali e rilancia questo script."
  exit 2
fi

# ------------------------------------------------------------------ 3. venv
if [[ ! -d "${RADICE}/.venv" ]]; then
  info "Creo l'ambiente Python (.venv)…"
  python3 -m venv "${RADICE}/.venv"
fi
# shellcheck disable=SC1091
source "${RADICE}/.venv/bin/activate"
ok "venv attivo: $(python3 -V)"

info "Aggiorno pip…"
python3 -m pip install -q --upgrade pip wheel

REQ_STUDIO="${RADICE}/kora_studio/requirements.txt"
REQ_KORA="${RADICE}/kora_studio/requirements_kora.txt"
for f in "$REQ_STUDIO" "$REQ_KORA"; do
  if [[ -f "$f" ]]; then info "Installo $(basename "$f")…"; python3 -m pip install -q -r "$f"; else att "assente: $f"; fi
done
ok "dipendenze Python installate"

# --------------------------------------------------------------- 4. frontend
FRONT="${RADICE}/kora_studio/frontend"
if [[ -d "${FRONT}" ]]; then
  if [[ -f "${FRONT}/package-lock.json" ]]; then
    info "npm ci…"; ( cd "${FRONT}" && npm ci --silent )
  else
    att "package-lock.json assente: uso npm install"
    ( cd "${FRONT}" && npm install --silent )
  fi
  info "Compilo il pannello (npm run build)…"
  ( cd "${FRONT}" && npm run build )
  ok "frontend compilato"
else
  att "frontend non trovato in ${FRONT}: il pannello non sarà disponibile"
fi

# ----------------------------------------------------------------- 5. backup
mkdir -p "${KORA_HOME}"
if [[ -f "${KORA_HOME}/preferences.json" ]]; then
  mkdir -p "${BACKUP}"
  cp "${KORA_HOME}/preferences.json" "${BACKUP}/preferences.json"
  ok "backup preferenze in ${BACKUP}"
else
  info "Nessuna preferenza esistente: niente da salvare"
fi
ok "Nessuna migrazione del database: la 3.7.2 legge lo stesso preferences_json"

# --------------------------------------------------------------- 6. verifica
info "Verifica dei moduli…"
python3 - <<'PY'
import importlib, sys
mods = ["kora_studio.api.app", "kora_studio.agents.typography",
        "kora_studio.agents.typography_studio", "kora_studio.agents.text_contrast",
        "kora_studio.agents.text_overlay", "kora_studio.agents.qa_finale",
        "kora_studio.agents.cinematic_editor", "kora_studio.agents.reel_designer"]
falliti = []
for m in mods:
    try:
        importlib.import_module(m)
    except Exception as e:
        falliti.append(f"{m}: {e}")
if falliti:
    print("IMPORT FALLITI:"); [print("  -", f) for f in falliti]; sys.exit(1)
print(f"   {len(mods)} moduli importati")
PY
ok "moduli importabili"

if python3 -c "
import subprocess,sys
r=subprocess.run(['ffprobe','-version'],capture_output=True)
sys.exit(0 if r.returncode==0 and b'ffprobe' in r.stdout.lower() else 1)"; then
  ok "ffprobe risponde correttamente"
else
  err "ffprobe non risponde: verifica 'brew install ffmpeg'"; exit 3
fi

if lsof -nP -iTCP:"${PORTA}" -sTCP:LISTEN >/dev/null 2>&1; then
  att "porta ${PORTA} già occupata: usa KORA_PORTA=8021 ./start.sh"
else
  ok "porta ${PORTA} libera"
fi

# --------------------------------------------------------------- 7. riepilogo
echo
ok "INSTALLAZIONE COMPLETATA"
echo "   Avvia con:   ./start.sh"
echo "   Apri:        http://localhost:${PORTA}"
echo "   Preferenze:  ${KORA_HOME}/preferences.json"
echo "   Backup:      ${BACKUP}"
echo
echo "Nota: questa installazione non è stata collaudata su macOS durante l'audit 3.7.2."
echo "      Se un passo fallisce, copia l'output: indica sempre quale controllo non è passato."
