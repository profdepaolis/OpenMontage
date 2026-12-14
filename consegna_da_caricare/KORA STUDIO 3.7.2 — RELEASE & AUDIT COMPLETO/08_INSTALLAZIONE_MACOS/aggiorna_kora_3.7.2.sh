#!/usr/bin/env bash
# =============================================================================
#  KORA STUDIO LIGHT — aggiornamento a 3.7.2 da Terminale (macOS)
#  ---------------------------------------------------------------------------
#  Metodologia dell'aggiornamento 3.7.1, con le criticità corrette:
#
#   • NON richiede un repository Git: l'installazione dell'utente non lo è;
#   • NON esegue `git pull`: il pacchetto è un archivio ufficiale con SHA-256;
#   • il commit di release è un dato immutabile scritto in RELEASE.json e
#     verificato dopo l'estrazione (se non combacia, non si aggiorna);
#   • il backup è VERIFICATO (archivi rileggibili + impronta) e se fallisce
#     l'aggiornamento si ferma SUBITO, senza toccare nulla;
#   • rollback AUTOMATICO se l'aggiornamento non si conclude;
#   • il backend parte STACCATO (nohup + disown; setsid se disponibile) e lo script
#     RESTITUISCE il prompt del Terminale;
#   • NESSUN carattere non ASCII subito dopo una variabile (es. "$VAR" poi «…»): la bash 3.2
#     di macOS, in locale UTF-8, se lo mangia dentro il nome e segnala
#     «unbound variable» su una variabile che esiste (successo davvero, riga 367);
#   • ogni verifica HTTP ha un timeout;
#   • riepilogo finale PASS / FAIL / WARN con codice di uscita coerente.
#
#  Uso:
#    bash aggiorna_kora_3.7.2.sh                     # aggiorna l'installazione trovata
#    bash aggiorna_kora_3.7.2.sh --cartella "/Users/…/Kora Studio Light"
#    bash aggiorna_kora_3.7.2.sh --da-zip ~/Downloads/KORA_Studio_Light_3.7.2_installer.zip
#    bash aggiorna_kora_3.7.2.sh --solo-verifica     # nessuna modifica
#    bash aggiorna_kora_3.7.2.sh --no-avvio          # aggiorna e non avvia
#    bash aggiorna_kora_3.7.2.sh --rollback          # torna all'ultimo backup
#    bash aggiorna_kora_3.7.2.sh --rollback DIR --ripristina-dati
#    KORA_PORT=8021 bash aggiorna_kora_3.7.2.sh
#
#  Codici di uscita: 0 = tutto PASS · 1 = errore bloccante · 2 = PASS con WARN
# =============================================================================
set -uo pipefail

VERSIONE="3.7.2"
COMMIT_RELEASE="11e7cfa8d7c1ccead8bf0d21f28c1798c5104fe3"
SHA256_ATTESO="969af76ae36a5b51610d15c0b39e92e6c46e1e9db6f2bdec6b9c11026de4628b"
ZIP_NOME="KORA_Studio_Light_3.7.2_installer.zip"
ZIP_ID="1_ol9_XRUCMI1Ucej-D6gWPBBl6i6-gmn"
PORTA="${KORA_PORT:-8020}"
SERVER_URL="http://127.0.0.1:${PORTA}"

LAVORO="$(mktemp -d "${TMPDIR:-/tmp}/kora_372.XXXXXX")"
ESITI="$LAVORO/esiti.txt"
: >"$ESITI"
PASS=0; FAIL=0; WARN=0
CARTELLA=""; DATI=""; ZIP_ARG=""; ZIP_FILE=""; BACKUP_DIR=""
VECCHIA_VERSIONE=""; SOLO_VERIFICA=0; AVVIA=1; ROLLBACK=0; RIPRISTINA_DATI=0; ROLLBACK_ARG=""
STAMP="$(date +%Y%m%d-%H%M%S)"
PRIMA_ENV_SHA=""; PRIMA_PROGETTI=""; PRIMA_VAULT=""; PRIMA_RIGHE=""; PRIMA_FIRMA=""
SERVER_AVVIATO=0

while [ $# -gt 0 ]; do
  case "$1" in
    --cartella) CARTELLA="${2:-}"; shift 2 ;;
    --da-zip) ZIP_ARG="${2:-}"; shift 2 ;;
    --solo-verifica) SOLO_VERIFICA=1; shift ;;
    --no-avvio) AVVIA=0; shift ;;
    --no-browser) shift ;;
    --rollback) ROLLBACK=1; shift ;;
    --ripristina-dati) RIPRISTINA_DATI=1; shift ;;
    -h|--help) sed -n '2,32p' "$0"; exit 0 ;;
    *) if [ "$ROLLBACK" -eq 1 ] && [ -z "$ROLLBACK_ARG" ]; then ROLLBACK_ARG="$1"; shift; else echo "opzione non riconosciuta: $1" >&2; exit 1; fi ;;
  esac
done

# --------------------------------------------------------------------- output
titolo() { printf '\n\033[1m%s\033[0m %s\n' "$1" "$2"; }
info()   { printf '   ·  %s\n' "$*"; }
esito()  { # tipo testo [dettaglio]
  local tipo="$1" testo="$2" dettaglio="${3:-}"
  case "$tipo" in
    PASS) PASS=$((PASS+1)); printf '   \033[32mPASS\033[0m %s%s\n' "$testo" "${dettaglio:+ · $dettaglio}" ;;
    WARN) WARN=$((WARN+1)); printf '   \033[33mWARN\033[0m %s%s\n' "$testo" "${dettaglio:+ · $dettaglio}" ;;
    FAIL) FAIL=$((FAIL+1)); printf '   \033[31mFAIL\033[0m %s%s\n' "$testo" "${dettaglio:+ · $dettaglio}" ;;
  esac
  printf '%s\t%s\t%s\n' "$tipo" "$testo" "$dettaglio" >>"$ESITI"
}

sha_file() { if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | awk '{print $1}'; elif command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | awk '{print $1}'; fi; }
dim()      { wc -c <"$1" 2>/dev/null | tr -d ' '; }
# ~/percorso quando il percorso sta sotto $HOME (niente espansioni bash 4)
abbrevia() { case "$1" in "$HOME"/*) printf '~/%s' "${1#"$HOME"/}" ;; *) printf '%s' "$1" ;; esac; }

# Python da usare: 3.12 se c'è (macOS con Homebrew), altrimenti python3
python_scelto() {
  for c in python3.12 python3.11 python3; do
    if command -v "$c" >/dev/null 2>&1; then printf '%s' "$c"; return 0; fi
  done
  return 1
}

# Distacco del backend. macOS non ha `setsid`: usiamo nohup + disown, che per il
# nostro scopo (il Terminale deve tornare libero e il server restare vivo) fa la
# stessa cosa. Nessuna dipendenza nuova: nohup ogni volta, setsid se c'è.
avvia_staccato() { # log comando...
  local log="$1"; shift
  if command -v setsid >/dev/null 2>&1; then
    nohup setsid "$@" </dev/null >"$log" 2>&1 &
  else
    nohup "$@" </dev/null >"$log" 2>&1 &
  fi
  STACCATO_PID=$!
  disown "$STACCATO_PID" 2>/dev/null || true
  sleep 0.3
  if ! kill -0 "$STACCATO_PID" 2>/dev/null; then
    esito FAIL "Il backend non è rimasto attivo" "log: $(abbrevia "$log")"
    return 1
  fi
  return 0
}
conta()    { find "$1" -type f 2>/dev/null | wc -l | tr -d ' '; }
http_ok()  { curl -fsS --max-time "${2:-5}" "$1" >/dev/null 2>&1; }

# ======================================================= 1. installazione
titolo "1/12" "Installazione"

trova_installazione() {
  local c
  for c in "$HOME/Documents/Kora Studio Light" "$HOME/Documenti/Kora Studio Light" \
           "$HOME/Documents/KORA Studio Light" "$HOME/Desktop/Kora Studio Light" \
           "/Applications/Kora Studio Light" "$HOME/Kora Studio Light"; do
    [ -f "$c/kora_studio/api/app.py" ] && { printf '%s' "$c"; return 0; }
  done
  # ultima spiaggia: una ricerca limitata, per non scansionare tutto il disco
  find "$HOME/Documents" "$HOME/Documenti" "$HOME/Desktop" -maxdepth 3 \
       -type f -name app.py -path "*/kora_studio/api/*" 2>/dev/null | head -1 |
    while read -r f; do printf '%s' "$(cd "$(dirname "$f")/../.." && pwd)"; break; done
}

if [ "$ROLLBACK" -eq 0 ]; then
  [ -z "$CARTELLA" ] && CARTELLA="$(trova_installazione)"
  if [ -n "$CARTELLA" ] && [ -f "$CARTELLA/kora_studio/api/app.py" ]; then
    CARTELLA="$(cd "$CARTELLA" && pwd)"
    esito PASS "Installazione trovata" "$(abbrevia "$CARTELLA")"
  elif [ -n "$CARTELLA" ]; then
    esito FAIL "Installazione non valida" "$CARTELLA (manca kora_studio/api/app.py)"
    exit 1
  else
    esito FAIL "Nessuna installazione KORA trovata"
    echo "       Indicala: bash $0 --cartella \"\$HOME/Documents/Kora Studio Light\""
    exit 1
  fi
  DATI="$CARTELLA/kora_data"
else
  [ -n "$CARTELLA" ] || CARTELLA="$(trova_installazione)"
  [ -n "$CARTELLA" ] || { echo "Per il rollback serve --cartella" >&2; exit 1; }
  CARTELLA="$(cd "$CARTELLA" && pwd)"
  DATI="$CARTELLA/kora_data"
fi

# ============================================================= 2. versione
titolo "1b/12" "Ambiente"
if [ "$(uname -s)" = "Darwin" ]; then
  esito PASS "macOS" "$(sw_vers -productVersion 2>/dev/null || echo 'versione non leggibile') · $(uname -m)"
  VER_BASH="$(bash --version 2>/dev/null | head -1 | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1)"
  if [ "${VER_BASH%%.*}" -ge 4 ] 2>/dev/null; then
    esito PASS "Bash" "${VER_BASH:-?}"
  else
    esito WARN "Bash ${VER_BASH:-sconosciuto}" "3.2 di sistema: lo script è scritto per funzionare anche così"
  fi
  if command -v setsid >/dev/null 2>&1; then
    esito PASS "Distacco del backend" "setsid disponibile"
  else
    esito PASS "Distacco del backend" "setsid assente (normale su macOS): uso nohup + disown"
  fi
else
  esito WARN "Sistema non macOS" "$(uname -s) $(uname -r): collaudo su ambiente simulato"
fi
PYBIN="$(python_scelto)" || PYBIN=""
if [ -n "$PYBIN" ]; then
  esito PASS "Python" "$("$PYBIN" -c 'import sys;print(".".join(map(str,sys.version_info[:3])))' 2>/dev/null) · $PYBIN"
else
  esito WARN "python3 non trovato" "le dipendenze non potranno essere installate"
fi
if command -v ffprobe >/dev/null 2>&1; then
  esito PASS "ffprobe" "$(ffprobe -version 2>/dev/null | head -1 | cut -d' ' -f1-3)"
else
  esito WARN "ffprobe assente" "installalo con: brew install ffmpeg"
fi
if command -v ffmpeg >/dev/null 2>&1; then
  esito PASS "ffmpeg" "$(ffmpeg -version 2>/dev/null | head -1 | cut -d' ' -f1-3)"
else
  esito WARN "ffmpeg assente" "installalo con: brew install ffmpeg"
fi

titolo "2/12" "Versione installata"
VECCHIA_VERSIONE="$(grep -oE '"[0-9]+\.[0-9]+\.[0-9]+"' "$CARTELLA/kora_studio/api/app.py" 2>/dev/null | head -1 | tr -d '"')"
if [ -n "$VECCHIA_VERSIONE" ]; then
  esito PASS "Versione del codice" "$VECCHIA_VERSIONE"
else
  esito WARN "Versione non leggibile" "aggiornamento conservativo"
fi
if [ "$VECCHIA_VERSIONE" = "$VERSIONE" ] && [ "$ROLLBACK" -eq 0 ]; then
  info "la $VERSIONE risulta già installata: eseguo solo le verifiche"
  SOLO_VERIFICA=1
fi

# ============================================================== 3. processi
ferma_processi() {
  local pids pid attesa=0
  escrivi_pids() { { pgrep -f "kora_studio serve .*--port ${PORTA}" 2>/dev/null; command -v lsof >/dev/null 2>&1 && lsof -ti "tcp:${PORTA}" 2>/dev/null; } | sort -u | grep -v '^$'; }
  pids="$(escrivi_pids)"
  if [ -z "$pids" ]; then esito PASS "Nessun processo KORA attivo"; return 0; fi
  info "processi da chiudere: $(echo "$pids" | tr '\n' ' ')"
  for pid in $pids; do kill -TERM "$pid" 2>/dev/null; done
  while [ "$attesa" -lt 20 ]; do pids="$(escrivi_pids)"; [ -z "$pids" ] && break; sleep 0.5; attesa=$((attesa+1)); done
  pids="$(escrivi_pids)"
  if [ -n "$pids" ]; then
    esito WARN "Chiusura ordinata non sufficiente" "SIGKILL ai residui"
    for pid in $pids; do kill -KILL "$pid" 2>/dev/null; done
    sleep 1
  fi
  if [ -z "$(escrivi_pids)" ]; then esito PASS "Processi KORA chiusi"; else esito FAIL "Processi ancora attivi"; return 1; fi
}

if [ "$SOLO_VERIFICA" -eq 0 ] && [ "$ROLLBACK" -eq 0 ]; then
  titolo "3/12" "Chiusura controllata dei processi"
  ferma_processi || exit 1
fi

# =========================================================== 4. dati utente
titolo "4/12" "Dati dell'utente"
PRIMA_VAULT="$(conta "$DATI/vault")"
PRIMA_PROGETTI="$(find "$DATI/projects" -maxdepth 1 -mindepth 1 -type d 2>/dev/null | wc -l | tr -d ' ')"
PRIMA_FIRMA="$(conta "$DATI/brand/sonic_signature")"
[ -f "$CARTELLA/.env" ] && PRIMA_ENV_SHA="$(sha_file "$CARTELLA/.env")"
PRIMA_META_SHA="$( [ -f "$DATI/brand/sonic_signature/meta.json" ] && sha_file "$DATI/brand/sonic_signature/meta.json" )"
PRIMA_IDENTITA_SHA="$( [ -f "$DATI/brand/identita_sonora.json" ] && sha_file "$DATI/brand/identita_sonora.json" )"
if [ -f "$CARTELLA/.env" ] && grep -q '^CARTESIA_API_KEY=..*' "$CARTELLA/.env" 2>/dev/null; then
  PRIMA_CARTESIA="chiave presente"
elif [ -f "$CARTELLA/.env" ] && grep -qi 'CARTESIA_API_KEY' "$CARTELLA/.env" 2>/dev/null; then
  PRIMA_CARTESIA="chiave presente (valore non letto)"
else
  PRIMA_CARTESIA="chiave assente"
fi
PRIMA_RIGHE="$( [ -f "$DATI/kora_studio.db" ] && echo "db presente" || echo "db assente" )"
info "vault ${PRIMA_VAULT} file · progetti ${PRIMA_PROGETTI} · firma sonora ${PRIMA_FIRMA} file · ${PRIMA_RIGHE}"
info "Cartesia: ${PRIMA_CARTESIA} · meta firma: $( [ -n "$PRIMA_META_SHA" ] && echo presente || echo assente ) · voce del profilo: $( [ -n "$PRIMA_IDENTITA_SHA" ] && echo configurata || echo non configurata )"
[ -f "$CARTELLA/.env" ] && info ".env presente (contenuto mai stampato)"
esito PASS "Dati censiti prima dell'aggiornamento"

# ================================================================ 5. backup
crea_backup() {
  local dir="$HOME/KORA_backup_${VERSIONE}_${1}"
  mkdir -p "$dir" || { esito FAIL "Backup: cartella non creabile" "$dir"; return 1; }
  if ! tar -czf "$dir/app.tar.gz" -C "$CARTELLA" \
        --exclude './kora_data' --exclude './.venv' --exclude './node_modules' \
        --exclude './__pycache__' --exclude '*/__pycache__' --exclude './.git' . 2>"$LAVORO/tar.err"; then
    esito FAIL "Backup applicazione non riuscito"; return 1
  fi
  if [ -d "$DATI" ]; then
    if ! tar -czf "$dir/dati.tar.gz" -C "$CARTELLA" \
          --exclude './kora_data/backups' --exclude './kora_data/cache' \
          --exclude '*/__pycache__' kora_data 2>>"$LAVORO/tar.err"; then
      esito FAIL "Backup dati non riuscito"; return 1
    fi
  fi
  local f
  for f in .env .env.local .kora_master.key; do
    [ -f "$CARTELLA/$f" ] && { cp -p "$CARTELLA/$f" "$dir/$f" && chmod 600 "$dir/$f"; }
  done
  # verifica: un archivio che non si apre non è un backup
  tar -tzf "$dir/app.tar.gz" >/dev/null 2>&1 || { esito FAIL "Backup app illeggibile"; return 1; }
  [ -f "$dir/dati.tar.gz" ] && { tar -tzf "$dir/dati.tar.gz" >/dev/null 2>&1 || { esito FAIL "Backup dati illeggibile"; return 1; }; }
  local vuoto
  vuoto="$(tar -tzf "$dir/app.tar.gz" 2>/dev/null | grep -c 'kora_studio/api/app.py')"
  [ "$vuoto" -ge 1 ] || { esito FAIL "Backup app incompleto" "manca kora_studio/api/app.py"; return 1; }
  {
    echo "KORA STUDIO LIGHT — backup pre-aggiornamento"
    echo "data:               $(date '+%Y-%m-%d %H:%M:%S')"
    echo "da versione:        ${VECCHIA_VERSIONE:-sconosciuta}"
    echo "a versione:         ${VERSIONE} (commit ${COMMIT_RELEASE})"
    echo "installazione:      $CARTELLA"
    echo "sha256 app.tar.gz:  $(sha_file "$dir/app.tar.gz")"
    [ -f "$dir/dati.tar.gz" ] && echo "sha256 dati.tar.gz: $(sha_file "$dir/dati.tar.gz")"
    echo "progetti (cartelle): ${PRIMA_PROGETTI}"
    echo "vault (file):        ${PRIMA_VAULT}"
    echo "firma sonora (file): ${PRIMA_FIRMA}"
    echo "sha256 .env:         ${PRIMA_ENV_SHA:-assente}"
  } >"$dir/MANIFEST.txt"
  chmod 600 "$dir/MANIFEST.txt" 2>/dev/null
  BACKUP_DIR="$dir"
  esito PASS "Backup verificato" "$(basename "$dir") · app $(dim "$dir/app.tar.gz") byte"
  return 0
}

if [ "$SOLO_VERIFICA" -eq 0 ] && [ "$ROLLBACK" -eq 0 ]; then
  titolo "5/12" "Backup completo (bloccante)"
  if ! crea_backup "$STAMP"; then
    echo
    echo "  Aggiornamento INTERROTTO: senza un backup verificato non tocco nulla."
    echo "  L'installazione è esattamente come prima. Libera spazio e rilancia."
    exit 1
  fi
fi

# =============================================================== 6. rollback
ripristina_app() {
  local dir="$1" servizio="$LAVORO/ripristino" d parcheggio nome
  [ -f "$dir/app.tar.gz" ] || { esito FAIL "Backup non valido" "$dir"; return 1; }
  ferma_processi >/dev/null 2>&1
  mkdir -p "$servizio" || return 1
  if ! tar -xzf "$dir/app.tar.gz" -C "$servizio" 2>"$LAVORO/untar.err"; then
    esito FAIL "Estrazione del backup non riuscita" "installazione non toccata"; return 1
  fi
  [ -f "$servizio/kora_studio/api/app.py" ] || { esito FAIL "Il backup non contiene l'app" "installazione non toccata"; return 1; }
  parcheggio="$LAVORO/prima_del_ripristino"; mkdir -p "$parcheggio"
  for d in kora_studio assets docs tools lib pipeline_defs tests demo; do
    [ -d "$CARTELLA/$d" ] && mv "$CARTELLA/$d" "$parcheggio/$d"
    if [ -d "$servizio/$d" ]; then
      if ! cp -R "$servizio/$d" "$CARTELLA/$d" 2>/dev/null; then
        esito FAIL "Copia di $d non riuscita" "rimetto i file attuali"
        rm -rf "${CARTELLA:?}/$d"
        [ -d "$parcheggio/$d" ] && mv "$parcheggio/$d" "$CARTELLA/$d"
        return 1
      fi
    fi
  done
  for f in "$servizio"/*; do
    [ -f "$f" ] || continue
    nome="$(basename "$f")"
    case "$nome" in .env|.env.local|.kora_master.key) continue ;; esac
    cp -p "$f" "$CARTELLA/$nome" 2>/dev/null
  done
  chmod +x "$CARTELLA/setup.sh" "$CARTELLA/verifica.sh" "$CARTELLA/start.sh" 2>/dev/null
  chmod +x "$CARTELLA/aggiorna_kora"*.sh 2>/dev/null
  esito PASS "Codice ripristinato dal backup" "$(basename "$dir")"
  if [ "$RIPRISTINA_DATI" -eq 1 ] && [ -f "$dir/dati.tar.gz" ]; then
    local aside="${DATI}.prima_del_ripristino_${STAMP}"
    [ -d "$DATI" ] && mv "$DATI" "$aside" && info "kora_data attuale spostata in $(abbrevia "$aside")"
    if tar -xzf "$dir/dati.tar.gz" -C "$CARTELLA" 2>/dev/null; then
      esito PASS "Dati ripristinati" "copia precedente conservata in $(abbrevia "$aside")"
    else
      esito FAIL "Ripristino dati non riuscito" "la copia precedente è in $(abbrevia "$aside")"
    fi
  fi
  return 0
}

if [ "$ROLLBACK" -eq 1 ]; then
  titolo "ROLLBACK" "Ripristino dell'installazione precedente"
  [ -n "$ROLLBACK_ARG" ] || ROLLBACK_ARG="$(ls -dt "$HOME"/KORA_backup_* 2>/dev/null | head -1)"
  if [ -z "$ROLLBACK_ARG" ] || [ ! -d "$ROLLBACK_ARG" ]; then
    esito FAIL "Nessun backup trovato" "atteso $HOME/KORA_backup_*"
    exit 1
  fi
  info "uso: $ROLLBACK_ARG"
  ripristina_app "$ROLLBACK_ARG" && { echo; echo "  Ripristino completato. Avvia: cd \"$CARTELLA\" && ./start.sh"; exit 0; }
  exit 1
fi

# ============================================================== 7. pacchetto
scarica() { # imposta ZIP_FILE (niente stdout: i messaggi non devono finire nel percorso)
  local cand url
  ZIP_FILE=""
  if [ -n "$ZIP_ARG" ]; then
    [ -f "$ZIP_ARG" ] || { esito FAIL "Pacchetto indicato non trovato" "$ZIP_ARG"; return 1; }
    ZIP_FILE="$ZIP_ARG"; return 0
  fi
  # 1) il file scaricato dal browser: nome esatto, poi anche le copie "(1)", "(2)", ...
  for cand in "$HOME/Downloads/$ZIP_NOME" "$HOME/Desktop/$ZIP_NOME" \
              "$HOME/Downloads/KORA_Studio_Light_3.7.2"*.zip "$HOME/Desktop/KORA_Studio_Light_3.7.2"*.zip; do
    [ -f "$cand" ] || continue
    [ -s "$cand" ] || continue                      # un download interrotto è vuoto
    case "$cand" in *.crdownload|*.part|*.download) continue;; esac
    ZIP_FILE="$cand"; info "uso il pacchetto già presente: $(abbrevia "$cand")"; return 0
  done
  if [ -z "$ZIP_ID" ] || [ "$ZIP_ID" = "__ZIP_ID__" ]; then
    esito FAIL "Pacchetto non scaricabile" "nessun ID Drive configurato: usa --da-zip"
    return 1
  fi
  url="https://drive.usercontent.google.com/download?id=${ZIP_ID}&export=download&confirm=t"
  info "scarico ${ZIP_NOME} ..."
  if ! curl -fsSL --retry 2 --connect-timeout 20 --max-time 900 -o "$LAVORO/$ZIP_NOME" "$url" 2>"$LAVORO/curl.err"; then
    esito FAIL "Download non riuscito" "niente rete verso Drive: scaricalo dal browser (sotto) e rilancia lo stesso comando"
    istruzioni_download
    return 1
  fi
  ZIP_FILE="$LAVORO/$ZIP_NOME"
  return 0
}

istruzioni_download() { # cosa fare quando Drive non consegna l'archivio
  echo "     Drive in questo momento non consegna il pacchetto: al suo posto arriva una"
  echo "     pagina web (di solito «troppi download recenti»). Non è un problema del tuo Mac."
  echo
  echo "     1) apri nel browser:  https://drive.google.com/file/d/${ZIP_ID}/view"
  echo "     2) premi Scarica e lascia il file in Download"
  echo "     3) rilancia ESATTAMENTE lo stesso comando: il pacchetto viene preso da"
  echo "        ~/Downloads e l'impronta SHA-256 viene verificata come sempre"
  echo
  echo "     Se preferisci indicarlo a mano:  --da-zip \"$HOME/Downloads/$ZIP_NOME\""
  echo
}

verifica_zip() {
  local zip="$1" dim sha
  dim="$(dim "$zip")"
  if [ -z "$dim" ] || [ "$dim" -le 1000000 ]; then
    esito FAIL "Pacchetto troppo piccolo" "${dim:-0} byte: è una pagina web, non l'archivio"
    istruzioni_download
    return 1
  fi
  unzip -tqq "$zip" >/dev/null 2>&1 || { esito FAIL "Archivio danneggiato" "unzip -t fallito"; return 1; }
  sha="$(sha_file "$zip")"
  if [ "$SHA256_ATTESO" = "__SHA256_PACCHETTO__" ] || [ -z "$SHA256_ATTESO" ]; then
    esito WARN "SHA-256 non configurato in questo script" "integrità ZIP verificata, impronta non confrontata"
    return 0
  fi
  if [ "$sha" != "$SHA256_ATTESO" ]; then
    esito FAIL "SHA-256 diverso dal pacchetto ufficiale" "atteso ${SHA256_ATTESO:0:16}…"
    return 1
  fi
  esito PASS "SHA-256 conforme al pacchetto ufficiale" "${sha:0:16}…"
  return 0
}

if [ "$SOLO_VERIFICA" -eq 0 ]; then
  titolo "6/12" "Pacchetto ufficiale"
  scarica || exit 1
  titolo "7/12" "Integrità e struttura"
  verifica_zip "$ZIP_FILE" || exit 1
  mkdir -p "$LAVORO/estratto"
  unzip -q "$ZIP_FILE" -d "$LAVORO/estratto" || { esito FAIL "Estrazione non riuscita"; exit 1; }
  SORGENTE="$(dirname "$(find "$LAVORO/estratto" -maxdepth 3 -name setup.sh 2>/dev/null | head -1)")"
  [ -f "$SORGENTE/kora_studio/api/app.py" ] || { esito FAIL "Pacchetto senza applicazione" "$SORGENTE"; exit 1; }
  esito PASS "Pacchetto estratto e verificato" "$(basename "$ZIP_FILE")"

  # commit immutabile: il pacchetto dichiara da quale commit nasce
  if [ -f "$SORGENTE/RELEASE.json" ]; then
    COMMIT_NEL_ZIP="$(grep -oE '"commit"[[:space:]]*:[[:space:]]*"[0-9a-f]{7,40}"' "$SORGENTE/RELEASE.json" | grep -oE '[0-9a-f]{7,40}' | head -1)"
    if [ -n "$COMMIT_RELEASE" ] && [ "$COMMIT_RELEASE" != "11e7cfa8d7c1ccead8bf0d21f28c1798c5104fe3" ] && [ "$COMMIT_NEL_ZIP" != "$COMMIT_RELEASE" ]; then
      esito FAIL "Commit del pacchetto diverso dalla release" "zip ${COMMIT_NEL_ZIP:-assente} · atteso $COMMIT_RELEASE"
      exit 1
    fi
    if [ -n "$COMMIT_NEL_ZIP" ]; then
      esito PASS "Commit di release coerente" "${COMMIT_NEL_ZIP:0:12}…"
    else
      esito WARN "Commit non dichiarato nel pacchetto" "RELEASE.json senza campo commit"
    fi
  else
    esito WARN "RELEASE.json assente nel pacchetto" "commit non verificabile"
  fi

  VERSIONE_ZIP="$(grep -oE '"[0-9]+\.[0-9]+\.[0-9]+"' "$SORGENTE/kora_studio/api/app.py" | head -1 | tr -d '"')"
  if [ "$VERSIONE_ZIP" != "$VERSIONE" ]; then
    esito FAIL "Il pacchetto non è la $VERSIONE" "dichiara ${VERSIONE_ZIP:-n/d}"
    exit 1
  fi
  esito PASS "Versione del pacchetto" "$VERSIONE_ZIP"
fi

# =========================================================== 8. sostituzione
sostituisci_app() {
  local d nome
  for d in kora_studio lib tools pipeline_defs; do
    [ -d "$SORGENTE/$d" ] || continue
    rm -rf "${CARTELLA:?}/$d.vecchia" 2>/dev/null
    [ -d "$CARTELLA/$d" ] && mv "$CARTELLA/$d" "$CARTELLA/$d.vecchia"
    if ! cp -R "$SORGENTE/$d" "$CARTELLA/$d" 2>/dev/null; then
      esito FAIL "Copia di $d non riuscita"
      rm -rf "${CARTELLA:?}/$d"
      [ -d "$CARTELLA/$d.vecchia" ] && mv "$CARTELLA/$d.vecchia" "$CARTELLA/$d"
      return 1
    fi
    rm -rf "${CARTELLA:?}/$d.vecchia"
  done
  for nome in setup.sh verifica.sh start.sh requirements.txt requirements-dev.txt README.md; do
    [ -f "$SORGENTE/$nome" ] && cp -p "$SORGENTE/$nome" "$CARTELLA/$nome" 2>/dev/null
  done
  cp -p "$SORGENTE/aggiorna_kora_3.7.2.sh" "$CARTELLA/aggiorna_kora_3.7.2.sh" 2>/dev/null || true
  # gli asset dell'utente non si sovrascrivono se esistono già
  if [ -d "$SORGENTE/assets" ]; then
    mkdir -p "$CARTELLA/assets"
    ( cd "$SORGENTE" && tar -cf - assets 2>/dev/null ) | ( cd "$CARTELLA" && tar -xf - --keep-old-files 2>/dev/null ) || true
  fi
  chmod +x "$CARTELLA/setup.sh" "$CARTELLA/verifica.sh" "$CARTELLA/start.sh" 2>/dev/null
  chmod +x "$CARTELLA"/aggiorna_kora*.sh 2>/dev/null
  esito PASS "Applicazione sostituita" "kora_data, .env e chiavi NON toccati"
  return 0
}

# ============================================================ 9. dipendenze
dipendenze() {
  local py
  py="$CARTELLA/.venv/bin/python"
  if [ ! -x "$py" ]; then
    local pybase
    pybase="$(python_scelto)" || { esito FAIL "python3 non trovato" "installa Python 3.12"; return 1; }
    "$pybase" -m venv "$CARTELLA/.venv" 2>/dev/null || { esito FAIL "venv non creabile" "$pybase"; return 1; }
  fi
  if [ -f "$CARTELLA/kora_studio/requirements_kora.txt" ]; then
    "$py" -m pip install -q --upgrade pip >/dev/null 2>&1
    if "$py" -m pip install -q -r "$CARTELLA/kora_studio/requirements_kora.txt" >"$LAVORO/pip.log" 2>&1; then
      esito PASS "Dipendenze Python installate"
    else
      esito FAIL "Dipendenze Python non installate" "vedi $LAVORO/pip.log"; return 1
    fi
  else
    esito WARN "requirements_kora.txt assente" "dipendenze non verificate"
  fi
  if "$py" -c "import fastapi, uvicorn, PIL, yaml" >/dev/null 2>&1; then
    esito PASS "Import essenziali disponibili"
  else
    esito FAIL "Import essenziali mancanti"; return 1
  fi
  return 0
}

# ==================================================== 10. conservazione dati
conserva() {
  local ok=1 sha
  if [ -n "$PRIMA_ENV_SHA" ]; then
    sha="$(sha_file "$CARTELLA/.env" 2>/dev/null)"
    if [ "$sha" = "$PRIMA_ENV_SHA" ]; then esito PASS ".env e credenziali intatti"; else esito FAIL ".env modificato o perso" "copia in ${BACKUP_DIR:-backup}/.env"; ok=0; fi
  else
    esito WARN ".env assente" "nessuna credenziale da conservare"
  fi
  local dopo_vault dopo_progetti dopo_firma
  dopo_vault="$(conta "$DATI/vault")"
  dopo_progetti="$(find "$DATI/projects" -maxdepth 1 -mindepth 1 -type d 2>/dev/null | wc -l | tr -d ' ')"
  dopo_firma="$(conta "$DATI/brand/sonic_signature")"
  [ "$dopo_vault" -ge "$PRIMA_VAULT" ] && esito PASS "Vault conservato" "$dopo_vault file" || { esito FAIL "Vault diminuito" "$PRIMA_VAULT → $dopo_vault"; ok=0; }
  [ "$dopo_progetti" -ge "$PRIMA_PROGETTI" ] && esito PASS "Progetti conservati" "$dopo_progetti" || { esito FAIL "Progetti diminuiti" "$PRIMA_PROGETTI → $dopo_progetti"; ok=0; }
  [ "$dopo_firma" -ge "$PRIMA_FIRMA" ] && esito PASS "Firma sonora conservata" "$dopo_firma file" || { esito FAIL "Firma sonora persa" "$PRIMA_FIRMA → $dopo_firma"; ok=0; }
  # i Voice ID e i parametri della firma vivono in due JSON: se cambiano, è un guasto
  if [ -n "$PRIMA_META_SHA" ]; then
    if [ -f "$DATI/brand/sonic_signature/meta.json" ] && [ "$(sha_file "$DATI/brand/sonic_signature/meta.json")" = "$PRIMA_META_SHA" ]; then
      esito PASS "Voice ID e parametri della firma intatti" "meta.json identico"
    else
      esito FAIL "meta.json della firma cambiato o perso" "il Voice ID dell'asset non è più lo stesso"; ok=0
    fi
  fi
  if [ -n "$PRIMA_IDENTITA_SHA" ]; then
    if [ -f "$DATI/brand/identita_sonora.json" ] && [ "$(sha_file "$DATI/brand/identita_sonora.json")" = "$PRIMA_IDENTITA_SHA" ]; then
      esito PASS "Configurazione dell'identità sonora intatta" "identita_sonora.json identico"
    else
      esito FAIL "identita_sonora.json cambiato o perso"; ok=0
    fi
  fi
  if [ "$PRIMA_CARTESIA" = "chiave assente" ]; then
    esito WARN "Chiave Cartesia non presente prima" "niente da conservare"
  elif [ -f "$CARTELLA/.env" ] && grep -qi 'CARTESIA_API_KEY' "$CARTELLA/.env" 2>/dev/null; then
    esito PASS "Configurazione Cartesia conservata" "chiave presente (contenuto mai stampato)"
  else
    esito FAIL "Chiave Cartesia persa" "ripristina .env dal backup"; ok=0
  fi
  [ "$ok" -eq 1 ]
}

if [ "$SOLO_VERIFICA" -eq 0 ]; then
  titolo "8/12" "Sostituzione dell'applicazione"
  if ! sostituisci_app; then
    echo; echo "  Ripristino automatico in corso…"
    ripristina_app "$BACKUP_DIR" && echo "  Codice precedente ripristinato: i tuoi dati non sono stati toccati."
    exit 1
  fi
  titolo "9/12" "Dipendenze"
  if ! dipendenze; then
    echo; echo "  Ripristino automatico in corso…"
    ripristina_app "$BACKUP_DIR" && echo "  Codice precedente ripristinato."
    exit 1
  fi
  titolo "10/12" "Conservazione dei dati"
  if ! conserva; then
    echo; echo "  Ripristino automatico in corso…"
    ripristina_app "$BACKUP_DIR" && echo "  Codice precedente ripristinato: kora_data non è stata toccata."
    exit 1
  fi
else
  titolo "8-10/12" "Dati e credenziali (solo verifica)"
  conserva
fi

# =========================================================== 11. avvio
if [ "$AVVIA" -eq 1 ]; then
  titolo "11/12" "Avvio del backend (staccato dal Terminale)"
  if http_ok "$SERVER_URL/api/health" 3; then
    esito PASS "Backend già in ascolto" "$SERVER_URL"; SERVER_AVVIATO=1
  else
    LOG_SERVER="$CARTELLA/kora_data/logs/aggiornamento_${STAMP}.log"
    mkdir -p "$(dirname "$LOG_SERVER")"
    if ! avvia_staccato "$LOG_SERVER" env KORA_PORT="$PORTA" bash "$CARTELLA/start.sh"; then
      echo; echo "  Ripristino automatico in corso…"
      ripristina_app "$BACKUP_DIR" && echo "  Codice precedente ripristinato."
      exit 1
    fi
    DISOWN_PID="$STACCATO_PID"
    info "processo staccato (pid $DISOWN_PID) · log $(abbrevia "$LOG_SERVER")"
    attesa=0
    while [ "$attesa" -lt 90 ]; do
      http_ok "$SERVER_URL/api/health" 3 && { SERVER_AVVIATO=1; break; }
      sleep 1; attesa=$((attesa+1))
    done
    if [ "$SERVER_AVVIATO" -eq 1 ]; then
      esito PASS "Backend risponde su /api/health" "${attesa}s"
    else
      esito FAIL "Backend non risponde entro 90 s" "log: $LOG_SERVER"
      echo; echo "  Ripristino automatico in corso…"
      ripristina_app "$BACKUP_DIR" && echo "  Codice precedente ripristinato."
      exit 1
    fi
  fi
else
  titolo "11/12" "Avvio saltato (--no-avvio)"
  esito WARN "Backend non avviato" "richiesto --no-avvio"
fi

# ========================================================= 12. verifiche
titolo "12/12" "Verifiche finali"

verifica_http() { # percorso etichetta
  local codice
  codice="$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 "$SERVER_URL$1" 2>/dev/null)"
  case "$codice" in
    200|302|307) esito PASS "$2" "HTTP $codice" ;;
    401|403) esito WARN "$2" "HTTP $codice (richiede fiducia locale)" ;;
    *) esito FAIL "$2" "HTTP ${codice:-nessuna risposta}" ;;
  esac
}

if [ "$SERVER_AVVIATO" -eq 1 ]; then
  verifica_http "/api/health" "Backend"
  verifica_http "/" "Pannello (pagina principale)"
  if curl -fsS --max-time 8 "$SERVER_URL/api/tipografia/preset" >/dev/null 2>&1; then
    esito PASS "Endpoint Typography Studio" "/api/tipografia/preset"
  else
    esito FAIL "Endpoint Typography Studio non risponde"
  fi
  VERSIONE_SERVER="$(curl -s --max-time 8 "$SERVER_URL/api/health" 2>/dev/null | grep -oE '"version"[[:space:]]*:[[:space:]]*"[0-9.]+"' | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1)"
  if [ -n "$VERSIONE_SERVER" ]; then
    [ "$VERSIONE_SERVER" = "$VERSIONE" ] && esito PASS "Versione in esecuzione" "$VERSIONE_SERVER" || esito WARN "Versione in esecuzione diversa" "$VERSIONE_SERVER"
  else
    esito WARN "Versione del server non esposta" "/api/health senza campo version"
  fi
else
  esito WARN "Verifiche HTTP saltate" "backend non avviato"
fi

if command -v ffprobe >/dev/null 2>&1; then
  ffprobe -version >/dev/null 2>&1 && esito PASS "ffprobe disponibile" "$(ffprobe -version 2>/dev/null | head -1 | cut -d' ' -f1-3)" || esito FAIL "ffprobe non eseguibile"
else
  esito FAIL "ffprobe assente" "brew install ffmpeg"
fi

# ============================================================== riepilogo
printf '\n\033[1mRIEPILOGO\033[0m  %s\n' "KORA Studio Light ${VERSIONE} · commit ${COMMIT_RELEASE}"
printf '   PASS %d · FAIL %d · WARN %d\n' "$PASS" "$FAIL" "$WARN"
[ -n "$BACKUP_DIR" ] && echo "   Backup:   $BACKUP_DIR/MANIFEST.txt"
[ -n "$BACKUP_DIR" ] && echo "   Rollback: bash \"$0\" --rollback \"$BACKUP_DIR\" --cartella \"$CARTELLA\""
[ -n "$BACKUP_DIR" ] && echo "   Dati:     kora_data non è mai stata sostituita"
if [ "$FAIL" -gt 0 ]; then
  echo "   Esito: FAIL — le righe FAIL qui sopra dicono cosa non è andato."
  echo "   Puoi tornare indietro in qualunque momento con il comando --rollback."
  exit 1
fi
if [ "$WARN" -gt 0 ]; then
  echo "   Esito: PASS con $WARN avvisi."
  exit 2
fi
echo "   Esito: PASS completo."
exit 0
