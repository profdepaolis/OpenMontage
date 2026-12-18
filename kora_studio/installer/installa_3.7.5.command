#!/bin/bash
# KORA Studio 3.7.5 — installazione su macOS Intel (x86_64).
#
# L'installazione NON migra i dati: la migrazione è un comando separato.
# Non cancella niente: se una versione precedente è presente, la copia in
# `app/` viene spostata in `app_<data>/` e resta lì.
#
# Uso:  ./installa_3.7.5.command [/percorso/di/destinazione]
set -euo pipefail

QUI="$(cd "$(dirname "$0")" && pwd)"
VERSIONE="$(cat "$QUI/VERSIONE")"
DESTINAZIONE="${1:-$HOME/KORA Studio}"
LOG="$QUI/installazione_$(date +%Y%m%d_%H%M%S).log"

exec > >(tee -a "$LOG") 2>&1

echo "KORA Studio $VERSIONE — installazione"
echo "destinazione: $DESTINAZIONE"
echo "log: $LOG"
echo

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "ATTENZIONE: questo installer è pensato per macOS. Su $(uname -s) i comandi"
  echo "macOS (open, launchctl) non esistono: si può comunque provare con --dry-run."
fi

ARCH="$(uname -m)"
if [[ "$ARCH" != "x86_64" ]]; then
  echo "ATTENZIONE: Mac $ARCH (Apple Silicon). Il pacchetto è costruito per Intel:"
  echo "Rosetta 2 funziona, ma la build nativa non è inclusa in questa consegna."
fi

# --- Python: 3.11 o successivo ------------------------------------------------
PY=""
for candidato in /usr/local/bin/python3.12 /usr/local/bin/python3.11 /opt/homebrew/bin/python3.12 /opt/homebrew/bin/python3.11 python3; do
  if command -v "$candidato" >/dev/null 2>&1; then
    if "$candidato" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)' 2>/dev/null; then
      PY="$candidato"; break
    fi
  fi
done
if [[ -z "$PY" ]]; then
  echo "ERRORE: serve Python 3.11 o successivo (python.org o Homebrew)."
  exit 2
fi
echo "Python: $PY ($("$PY" -V 2>&1))"

# --- copia dell'applicazione, senza toccare i dati ---------------------------
if [[ ! -d "$QUI/app" ]]; then
  echo "ERRORE: cartella app/ assente accanto all'installer."
  exit 2
fi
mkdir -p "$DESTINAZIONE"
if [[ -d "$DESTINAZIONE/app" ]]; then
  PRECEDENTE="$DESTINAZIONE/app_$(date +%Y%m%d_%H%M%S)"
  echo "versione precedente conservata in: $PRECEDENTE"
  mv "$DESTINAZIONE/app" "$PRECEDENTE"
fi
mkdir -p "$DESTINAZIONE/app"
cp -R "$QUI/app/." "$DESTINAZIONE/app/"
find "$DESTINAZIONE/app" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
echo "$VERSIONE" > "$DESTINAZIONE/VERSIONE"

# --- ambiente Python isolato --------------------------------------------------
"$PY" -m venv "$DESTINAZIONE/venv"
"$DESTINAZIONE/venv/bin/python" -m pip install --upgrade pip >/dev/null
if [[ -d "$QUI/ruote" ]] && ls "$QUI"/ruote/*.whl >/dev/null 2>&1; then
  echo "installazione dalle ruote incluse (nessuna rete)"
  "$DESTINAZIONE/venv/bin/python" -m pip install --no-index --find-links "$QUI/ruote" -r "$DESTINAZIONE/app/requirements.txt"
else
  echo "installazione delle dipendenze dalla rete"
  "$DESTINAZIONE/venv/bin/python" -m pip install -r "$DESTINAZIONE/app/requirements.txt"
fi

# --- verifica, senza avviare nulla -------------------------------------------
# l'import deve trovare `app/`: la cartella corrente non è affidabile (chi lancia
# il comando può stare in qualunque punto del disco)
KORA_APP="$DESTINAZIONE/app" "$DESTINAZIONE/venv/bin/python" - <<'PY'
import json, os, sys
sys.path.insert(0, os.environ["KORA_APP"])
import kora_studio
from kora_studio import versione
assert kora_studio.__version__ == versione.VERSIONE, (kora_studio.__version__, versione.VERSIONE)
print(json.dumps({"versione": versione.VERSIONE, "ok": True}))
PY

FRONTEND="$DESTINAZIONE/app/kora_studio/frontend/out"
if [[ -f "$FRONTEND/index.html" ]]; then
  echo "interfaccia compilata presente: $FRONTEND"
else
  echo "ATTENZIONE: interfaccia compilata assente in $FRONTEND"
fi

for comando in verifica backup dry-run migra rollback; do
  if [[ -f "$QUI/${comando}_3.7.5.command" ]]; then
    cp "$QUI/${comando}_3.7.5.command" "$DESTINAZIONE/"
  fi
done
chmod +x "$DESTINAZIONE"/*.command 2>/dev/null || true

cat <<EOF

Installazione completata.

  avvio:      cd "$DESTINAZIONE/app" && "$DESTINAZIONE/venv/bin/python" -m kora_studio.api.app
  verifica:   "$DESTINAZIONE/verifica_3.7.5.command"
  backup:     "$DESTINAZIONE/backup_3.7.5.command"
  dry-run:    "$DESTINAZIONE/dry-run_3.7.5.command"
  migrazione: "$DESTINAZIONE/migra_3.7.5.command"   (solo dopo aver letto il dry-run)

I dati NON sono stati toccati.
EOF
