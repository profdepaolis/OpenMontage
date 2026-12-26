#!/bin/bash
# =============================================================================
#  KORA STUDIO — Launcher (doppio clic da Finder)
# =============================================================================
#  Destinatario: Product Owner — nessuna competenza terminale richiesta.
#  Cosa fa:
#    1  Avvia KORA Studio (in background, log in ~/Library/Logs/KORA Studio/)
#    2  Arresta KORA Studio (chiude il processo sulla porta 8020)
#    3  Mostra lo stato (processo, versione, dipendenze, spazio disco)
#    4  Apri KORA Studio nel browser (http://127.0.0.1:8020)
#    5  Mostra il log di avvio
#    6  Backup del database (in ~/Documents/KORA Studio Backups/)
#    9  Esci
#
#  Cosa NON fa MAI (per scelta di sicurezza):
#    · non installa, non aggiorna, non promuove nulla sulla baseline operativa
#    · non tocca la firma vocale, il brand kit, i progetti, i backup esistenti
#    · non chiama provider AI, non rigenera asset, non modifica il codice
#    · non esegue setup.sh: se l'ambiente non è pronto, si ferma e spiega
#
#  Installazione di riferimento: ~/Documents/Kora Studio Light  (override: KORA_HOME)
#  Porta di produzione: 8020 (override: KORA_PORT)
# =============================================================================
set -uo pipefail

KORA_HOME="${KORA_HOME:-$HOME/Documents/Kora Studio Light}"
PORTA="${KORA_PORT:-8020}"
LOG_DIR="$HOME/Library/Logs/KORA Studio"
BACKUP_DIR="$HOME/Documents/KORA Studio Backups"
BASE_URL="http://127.0.0.1:${PORTA}"

printf '\n\033[1mKORA Studio — Launcher\033[0m\n\n'
printf 'installazione: %s\nporta:         %s\n\n' "$KORA_HOME" "$PORTA"

pausa() {
  printf '\nPremi INVIO per chiudere…'
  read -r _ || true
}

# --- prerequisiti di sola lettura -------------------------------------------
versione_installata() {
  cat "$KORA_HOME/VERSIONE" 2>/dev/null | tr -d '[:space:]' || true
}

porta_occupata_da() {
  # PID del processo in ascolto sulla porta (macOS: lsof); vuoto se nessuno
  command -v lsof >/dev/null 2>&1 || return 1
  lsof -ti tcp:"$PORTA" -sTCP:LISTEN 2>/dev/null | head -1
}

http_ok() {
  curl -sf --max-time 2 "$BASE_URL/health" >/dev/null 2>&1
}

stato() {
  echo "— Stato —"
  VER="$(versione_installata)"
  echo "  versione installata : ${VER:-sconosciuta (VERSIONE assente)}"
  PID="$(porta_occupata_da || true)"
  if [ -n "$PID" ]; then
    echo "  processo            : in esecuzione (PID $PID)"
    if http_ok; then
      echo "  servizio            : http://127.0.0.1:$PORTA risponde (/health OK)"
    else
      echo "  servizio            : processo attivo ma /health non risponde ancora"
    fi
  else
    echo "  processo            : non in esecuzione"
  fi
  echo "  python3.12          : $(command -v python3.12 || echo 'non trovato')"
  if [ -x "$KORA_HOME/.venv/bin/python" ]; then
    echo "  ambiente .venv      : presente"
  else
    echo "  ambiente .venv      : ASSENTE — eseguire l'installazione autorizzata, non questo launcher"
  fi
  if [ -x "$KORA_HOME/.venv/bin/ffmpeg" ]; then
    echo "  ffmpeg (.venv)      : $("$KORA_HOME/.venv/bin/ffmpeg" -version 2>/dev/null | head -1)"
  else
    echo "  ffmpeg (.venv)      : ASSENTE"
  fi
  echo "  spazio libero       : $(df -h "$HOME" | awk 'NR==2 {print $4}')"
}

avvia() {
  echo "— Avvio —"
  if [ -n "$(porta_occupata_da || true)" ]; then
    echo "Già in esecuzione sulla porta $PORTA — apro il browser."
    open "$BASE_URL" 2>/dev/null || echo "Apri nel browser: $BASE_URL"
    pausa
    return 0
  fi
  if [ ! -x "$KORA_HOME/.venv/bin/python" ]; then
    echo "ERRORE: ambiente .venv assente in $KORA_HOME"
    echo "Questo launcher non installa nulla: serve l'installazione autorizzata del pacchetto."
    pausa
    return 1
  fi
  mkdir -p "$LOG_DIR"
  LOG="$LOG_DIR/kora-studio.log"
  ( cd "$KORA_HOME" && nohup ./start.sh >"$LOG" 2>&1 & ) || {
    echo "ERRORE: impossibile avviare start.sh"
    pausa
    return 1
  }
  echo "Avviato in background; attendo che il servizio risponda…"
  SALTO=0
  while [ "$SALTO" -lt 40 ]; do
    if http_ok; then
      echo "KORA Studio è in esecuzione: $BASE_URL"
      open "$BASE_URL" 2>/dev/null || echo "Apri nel browser: $BASE_URL"
      pausa
      return 0
    fi
    sleep 1
    SALTO=$((SALTO + 1))
  done
  echo "ATTENZIONE: il servizio non ha risposto entro 40 secondi."
  echo "Log di avvio: $LOG   (apri il file con un doppio clic)"
  pausa
  return 1
}

arresta() {
  echo "— Arresto —"
  PID="$(porta_occupata_da || true)"
  if [ -z "$PID" ]; then
    echo "Nessun processo in ascolto sulla porta $PORTA."
    pausa
    return 0
  fi
  COMANDO="$(ps -p "$PID" -o command= 2>/dev/null)"
  echo "Processo: PID $PID — $COMANDO"
  kill "$PID" 2>/dev/null
  SALTO=0
  while [ "$SALTO" -lt 15 ]; do
    if [ -z "$(porta_occupata_da || true)" ]; then
      echo "Arrestato."
      pausa
      return 0
    fi
    sleep 1
    SALTO=$((SALTO + 1))
  done
  echo "ATTENZIONE: il processo non si è fermato con SIGTERM; non forzo altri segnali."
  echo "Se KORA non si chiude, avvisare il Product Owner prima di interventi manuali."
  pausa
  return 1
}

log_avvio() {
  echo "— Log —"
  LOG="$LOG_DIR/kora-studio.log"
  if [ -f "$LOG" ]; then
    tail -n 40 "$LOG"
  else
    echo "Log non ancora presente: $LOG"
  fi
  pausa
}

backup_db() {
  echo "— Backup del database —"
  DB="$KORA_HOME/kora_data/kora_studio.db"
  if [ ! -f "$DB" ]; then
    echo "Database non trovato in $DB — nulla da copiare."
    pausa
    return 1
  fi
  mkdir -p "$BACKUP_DIR"
  TIMBRO="$(date +%Y%m%d-%H%M%S)"
  DEST="$BACKUP_DIR/kora_studio-${TIMBRO}.db"
  if [ -e "$DEST" ]; then
    echo "Destinazione già esistente: $DEST — non sovrascrivo."
    pausa
    return 1
  fi
  if cp "$DB" "$DEST"; then
    if command -v shasum >/dev/null 2>&1; then
      echo "copia: $DEST"
      echo "sha256: $(shasum -a 256 "$DEST" | awk '{print $1}')"
    fi
    echo "Backup completato ($(wc -c <"$DEST" | tr -d ' ') byte)."
  else
    echo "ERRORE nella copia."
  fi
  pausa
}

# doppio clic = menu interattivo; argomenti = azione diretta
AZIONE="${1:-}"
if [ -z "$AZIONE" ]; then
  cat <<'MENU'
  1  Avvia KORA Studio
  2  Arresta KORA Studio
  3  Stato
  4  Apri nel browser
  5  Mostra il log di avvio
  6  Backup del database
  9  Esci

MENU
  printf 'Scelta: '
  read -r AZIONE
fi

case "$AZIONE" in
  1) avvia ;;
  2) arresta ;;
  3) stato; pausa ;;
  4) open "$BASE_URL" 2>/dev/null || echo "Apri nel browser: $BASE_URL"; pausa ;;
  5) log_avvio ;;
  6) backup_db ;;
  9|q|Q|exit|esci) exit 0 ;;
  *) echo "Scelta non riconosciuta: $AZIONE"; pausa; exit 64 ;;
esac
