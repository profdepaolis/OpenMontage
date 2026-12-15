#!/usr/bin/env bash
# KORA Studio 3.7.2-hotfix.3 — anteprime stabili.
# Aggiorna l'installazione, con backup e rollback. Non tocca progetti, materiali,
# impostazioni artistiche, firma sonora, Voice ID o Cartesia.
#
#   bash aggiorna_kora_hotfix3.sh --verifica
#   bash aggiorna_kora_hotfix3.sh --applica
#   bash aggiorna_kora_hotfix3.sh --rollback "$HOME/KORA_backup_hotfix3_<data>"
#
# Facoltativo: --cartella "…" per indicare l'installazione, --progetto prj_… per
# eseguire subito un collaudo di concorrenza dopo il riavvio.

set -uo pipefail

VERSIONE="3.7.2-hotfix.3"
EDIZIONE="Arena"
PORTA=8020
CARTELLA="${HOME}/Documents/Kora Studio Light"
PACCHETTO="$(cd "$(dirname "$0")" && pwd)"
MODO="verifica"
BACKUP=""
PROGETTO=""
SCENE="1,2"

while [ $# -gt 0 ]; do
  case "$1" in
    --verifica|--applica) MODO="${1#--}"; shift ;;
    --rollback) MODO="rollback"; BACKUP="${2:-}"; shift 2 ;;
    --cartella) CARTELLA="${2:-}"; shift 2 ;;
    --progetto) PROGETTO="${2:-}"; shift 2 ;;
    --scene) SCENE="${2:-}"; shift 2 ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) echo "opzione sconosciuta: $1"; exit 2 ;;
  esac
done

ottimo() { printf '  ✓ %s\n' "$1"; }
problema() { printf '  ✗ %s\n' "$1"; }
titolo() { printf '\n%s\n' "$1"; }

# --------------------------------------------------------------------------- #
PY="$(command -v python3 || true)"
if [ -z "$PY" ]; then
  problema "python3 non trovato: serve per correggere e per avviare il backend"
  exit 2
fi

if [ ! -d "$CARTELLA" ]; then
  problema "installazione non trovata: $CARTELLA"
  echo "        indica il percorso giusto con --cartella"
  exit 3
fi

if [ ! -f "$PACCHETTO/patch_anteprime_stabili.py" ]; then
  problema "il pacchetto non contiene patch_anteprime_stabili.py"
  exit 2
fi

# il python dell'installazione conosce Pillow, ffmpeg e tutto il resto: si usa
# quello quando c'è, così la correzione e il collaudo girano nell'ambiente giusto
if [ -x "${CARTELLA}/.venv/bin/python" ]; then
  PY_APP="${CARTELLA}/.venv/bin/python"
else
  PY_APP="$PY"
fi

porta_libera() {
  "$PY" - "$PORTA" <<'PY'
import socket, sys
s = socket.socket()
s.settimeout(0.4)
try:
    s.connect(("127.0.0.1", int(sys.argv[1])))
except OSError:
    sys.exit(0)
finally:
    s.close()
sys.exit(1)
PY
}

pid_servizio() {
  local pid=""
  pid="$(curl -fsS -m 3 "http://127.0.0.1:${PORTA}/api/versione" 2>/dev/null | sed -n 's/.*"pid": *\([0-9][0-9]*\).*/\1/p')"
  if [ -z "$pid" ]; then
    pid="$(pgrep -f "kora_studio ser[v]e" 2>/dev/null | head -1)"
  fi
  if [ -z "$pid" ]; then
    pid="$(pgrep -f "kora_studio.*--port ${PORTA}" 2>/dev/null | head -1)"
  fi
  printf '%s' "$pid"
}

ferma_backend() {
  local pid
  pid="$(pid_servizio)"
  if [ -z "$pid" ]; then
    if porta_libera; then
      ottimo "nessun backend in esecuzione sulla porta ${PORTA}"
      return 0
    fi
    problema "la porta ${PORTA} è occupata ma non trovo il processo"
    return 1
  fi
  echo "        fermo il backend (PID ${pid})…"
  kill "$pid" 2>/dev/null
  local atteso=30
  while [ "$atteso" -gt 0 ]; do
    if porta_libera; then
      ottimo "backend fermato"
      return 0
    fi
    sleep 0.5
    atteso=$((atteso - 1))
  done
  echo "        non si fermava: forzo"
  kill -9 "$pid" 2>/dev/null
  sleep 1
  if porta_libera; then
    ottimo "backend fermato (forzato)"
    return 0
  fi
  problema "la porta ${PORTA} resta occupata"
  return 1
}

avvia_backend() {
  "$PY" - "$CARTELLA" "$PORTA" <<'PY'
import os, subprocess, sys

cartella, porta = sys.argv[1], sys.argv[2]
avvio = os.path.join(cartella, "start.sh")
if os.path.isfile(avvio):
    comando = ["bash", avvio]
else:
    comando = [sys.executable, "-m", "kora_studio", "serve", "--host", "127.0.0.1", "--port", str(porta)]
registro = open("/tmp/kora_avvio_hotfix3.log", "wb")
subprocess.Popen(
    comando, cwd=cartella, stdout=registro, stderr=subprocess.STDOUT,
    stdin=subprocess.DEVNULL, start_new_session=True, env=dict(os.environ),
)
print("        avviato: " + " ".join(comando))
PY
}

attendi_backend() {
  local atteso=90
  while [ "$atteso" -gt 0 ]; do
    if curl -fsS -m 2 "http://127.0.0.1:${PORTA}/api/versione" >/tmp/kora_versione_hotfix3.json 2>/dev/null; then
      return 0
    fi
    sleep 1
    atteso=$((atteso - 1))
  done
  return 1
}

# --------------------------------------------------------------------------- #
titolo "KORA Studio ${VERSIONE} (${EDIZIONE}) · anteprime stabili"
echo "        installazione: ${CARTELLA}"

if [ "$MODO" = "rollback" ]; then
  if [ -z "$BACKUP" ] || [ ! -d "$BACKUP" ]; then
    problema "backup non trovato: ${BACKUP:-<vuoto>}"
    exit 3
  fi
  titolo "Ripristino"
  ferma_backend || exit 4
  "$PY_APP" "$PACCHETTO/patch_anteprime_stabili.py" --rollback "$BACKUP" --cartella "$CARTELLA" || exit 5
  if [ -d "${BACKUP}/kora_studio/frontend/out" ] && [ -d "${CARTELLA}/kora_studio/frontend" ]; then
    rm -rf "${CARTELLA}/kora_studio/frontend/out"
    cp -R "${BACKUP}/kora_studio/frontend/out" "${CARTELLA}/kora_studio/frontend/out"
    ottimo "ripristinata la build dell'interfaccia"
  fi
  titolo "Riavvio"
  avvia_backend
  if attendi_backend; then
    ottimo "backend di nuovo attivo · $(cat /tmp/kora_versione_hotfix3.json | head -c 120)"
  else
    problema "il backend non risponde dopo 90 s · vedi /tmp/kora_avvio_hotfix3.log"
    exit 4
  fi
  echo
  echo "Ripristino completato. Il modulo precedente è in esecuzione."
  exit 0
fi

if [ "$MODO" = "verifica" ]; then
  titolo "Verifica (non modifica nulla)"
  "$PY_APP" "$PACCHETTO/patch_anteprime_stabili.py" --verifica --cartella "$CARTELLA"
  esito=$?
  echo
  if [ "$esito" -eq 0 ]; then
    echo "Tutto individuato. Per correggere:"
    echo "  bash aggiorna_kora_hotfix3.sh --applica"
  else
    echo "Il file non è quello atteso (codice $esito): non applicare, invia l'output."
  fi
  exit "$esito"
fi

# --------------------------------------------------------------------------- #
titolo "1/5 · stop del backend"
if porta_libera; then
  ottimo "porta ${PORTA} libera, nessun processo da fermare"
else
  ferma_backend || exit 4
fi

titolo "2/5 · backup"
TIMBRO="$(date +%Y%m%d-%H%M%S)"
DESTINAZIONE="${HOME}/KORA_backup_hotfix3_${TIMBRO}"
mkdir -p "${DESTINAZIONE}/kora_studio/agents" "${DESTINAZIONE}/kora_studio/frontend/src/components"
for relativo in \
  "kora_studio/agents/typography_studio.py" \
  "kora_studio/frontend/src/components/TypographyStudio.tsx"; do
  if [ -f "${CARTELLA}/${relativo}" ]; then
    cp -p "${CARTELLA}/${relativo}" "${DESTINAZIONE}/${relativo}"
    ottimo "salvato ${relativo}"
  fi
done
if [ -d "${CARTELLA}/kora_studio/frontend/out" ]; then
  mkdir -p "${DESTINAZIONE}/kora_studio/frontend"
  cp -R "${CARTELLA}/kora_studio/frontend/out" "${DESTINAZIONE}/kora_studio/frontend/out"
  ottimo "salvata la build dell'interfaccia"
fi
echo "        backup: ${DESTINAZIONE}"

titolo "3/5 · correzione"
"$PY_APP" "$PACCHETTO/patch_anteprime_stabili.py" --applica --cartella "$CARTELLA"
if [ $? -ne 0 ]; then
  problema "correzione non applicata"
  echo "        il backend è fermo: per riaccenderlo, bash aggiorna_kora_hotfix3.sh --rollback \"${DESTINAZIONE}\""
  exit 5
fi

titolo "4/5 · interfaccia"
FRONTEND="${CARTELLA}/kora_studio/frontend"
if [ -f "${FRONTEND}/package.json" ] && command -v npm >/dev/null 2>&1; then
  if [ -d "${FRONTEND}/node_modules" ]; then
    echo "        ricompilo l'interfaccia (può richiedere un minuto)…"
    if (cd "${FRONTEND}" && npm run build >/tmp/kora_build_hotfix3.log 2>&1); then
      ottimo "interfaccia ricompilata"
    else
      problema "build fallita · vedi /tmp/kora_build_hotfix3.log"
      echo "        il backend corretto funziona lo stesso; il pannello resta quello di prima"
    fi
  else
    echo "        node_modules assente: salto la ricompilazione."
    echo "        il backend è corretto; per la protezione nel pannello, in ${FRONTEND}:"
    echo "          npm ci && npm run build"
  fi
else
  echo "        npm non disponibile: interfaccia non ricompilata (il backend è corretto)"
fi

titolo "5/5 · riavvio e verifica"
avvia_backend
if ! attendi_backend; then
  problema "il backend non risponde dopo 90 s · vedi /tmp/kora_avvio_hotfix3.log"
  echo "        torna indietro con: bash aggiorna_kora_hotfix3.sh --rollback \"${DESTINAZIONE}\""
  exit 4
fi
ottimo "backend attivo"

"$PY" - "$CARTELLA" "$PORTA" <<'PY'
import hashlib, json, sys, urllib.request
from pathlib import Path

cartella, porta = Path(sys.argv[1]), sys.argv[2]
dati = json.load(urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/versione", timeout=10))
print(f"        versione {dati.get('versione')} · canale {dati.get('canale')} · PID {dati.get('pid')}")
hotfix = dati.get("hotfix")
if hotfix is not None:
    print(f"        hotfix dichiarato dal processo: {hotfix}")
moduli = dati.get("moduli") or {}
file_motore = cartella / "kora_studio/agents/typography_studio.py"
if moduli:
    locale = hashlib.sha256(file_motore.read_bytes()).hexdigest()
    caricato = None
    for chiave, impronta in moduli.items():
        if "typography_studio" in chiave:
            caricato = impronta
            break
    if caricato is None:
        print("        modulo in memoria non elencato da /api/versione")
    elif caricato == locale:
        print("        ✓ il processo in esecuzione usa il modulo corretto")
    else:
        print("        ✗ il processo usa ancora il modulo vecchio: ferma e riavvia il backend")
        sys.exit(6)
else:
    print("        /api/versione non elenca i moduli (versione precedente all'hotfix.2):")
    print("        la verifica dell'impronta verrà possibile dopo l'hotfix.2")
PY
esito_verifica=$?
if [ "$esito_verifica" -eq 6 ]; then
  problema "il processo in memoria non ha caricato la correzione"
  exit 4
fi

if [ -n "$PROGETTO" ]; then
  titolo "Collaudo di concorrenza sul progetto ${PROGETTO}"
  "$PY_APP" "$PACCHETTO/collaudo_anteprime_concorrenza.py" \
    --base "http://127.0.0.1:${PORTA}" --progetto "$PROGETTO" --scene "$SCENE" \
    --richieste 100 --concorrenze 1,2,5,10
  esito_collaudo=$?
  echo
  if [ "$esito_collaudo" -ne 0 ]; then
    problema "il collaudo ha trovato errori (codice ${esito_collaudo}): non è «a posto»"
    echo "        il backup è in ${DESTINAZIONE} e il rollback è a una riga di distanza"
    exit 7
  fi
  echo "Collaudo superato: zero PNG corrotti, zero errori, nessuna divergenza."
fi

echo
echo "Fatto. ${VERSIONE} installato in ${CARTELLA}."
echo "Backup:  ${DESTINAZIONE}"
echo "Rollback: bash aggiorna_kora_hotfix3.sh --rollback \"${DESTINAZIONE}\""
exit 0
