#!/usr/bin/env bash
# =============================================================================
# KORA STUDIO LIGHT 3.7.1 — aggiornamento automatico da Terminale (macOS)
#
# Fa tutto, in ordine, senza chiedere nulla e senza cancellare dati:
#   1-2  trova l'installazione e legge la versione attuale
#   3    chiude i processi KORA in modo controllato (TERM, poi KILL)
#   4    elenca le directory dei dati dell'utente
#   5    backup completo (applicazione + dati + configurazioni), verificato
#   6-9  scarica il pacchetto 3.7.1, verifica md5, estrae, controlla la struttura
#   10   sostituisce SOLO l'applicazione: kora_data/ non viene mai toccata
#   11   installa le sole dipendenze necessarie (setup.sh + import mirati)
#   12   controlla Python, Node.js, FFmpeg, FFprobe davvero eseguibili
#   13   conserva .env, chiavi, Brand Profile, preset, preferenze
#   14   avvia KORA e attende che risponda
#   15-19 verifica versione, backend/frontend, DB, progetti/Vault, Cartesia,
#         Identità sonora, endpoint della firma, importatore JSON
#   20   apre il browser e stampa il riepilogo PASS/FAIL
#
# Nessuna chiamata Cartesia a pagamento: non viene mai richiesta una sintesi.
# Nessuna nuova firma sonora se ne esiste già una. Credenziali mai stampate.
# Nessun sudo, nessuna modifica alle impostazioni di sicurezza di macOS.
#
# Uso:
#   bash aggiorna_kora_3.7.1.sh
#   bash aggiorna_kora_3.7.1.sh --da-zip ~/Downloads/KORA_Studio_Light_3.7.1_installer.zip
#   bash aggiorna_kora_3.7.1.sh --cartella "$HOME/Documents/Kora Studio Light"
#   bash aggiorna_kora_3.7.1.sh --solo-verifica        # nessuna modifica
#   bash aggiorna_kora_3.7.1.sh --no-avvio             # aggiorna, non avvia
#   bash aggiorna_kora_3.7.1.sh --no-browser
#   bash aggiorna_kora_3.7.1.sh --rollback             # torna all'installazione precedente
#   bash aggiorna_kora_3.7.1.sh --rollback DIR --ripristina-dati
#   KORA_PORT=8021 bash aggiorna_kora_3.7.1.sh
# =============================================================================
set -uo pipefail

VERSIONE="3.7.1"
ZIP_ID="1ZBOGx81Jr3ZB9mRRcEXGIulYgPbgMqGF"
ZIP_NOME="KORA_Studio_Light_${VERSIONE}_installer.zip"
MD5_ATTESO="c0fef0ba785647b53ac3470df2bcbadc"
MD5_PACCHETTO=""
PORTA="${KORA_PORT:-8020}"
LAVORO="$(mktemp -d "${TMPDIR:-/tmp}/kora_371.XXXXXX")"
ESITI="$LAVORO/esiti.txt"
: >"$ESITI"
PASS=0
FAIL=0
ATTENZIONE=0
CARTELLA=""
DATI=""
ZIP_SCARICATO=""
SORGENTE=""
BACKUP_DIR=""
VECCHIA_VERSIONE=""
VERSIONE_REGISTRATA=""
SOLO_VERIFICA=0
AVVIA=1
BROWSER=1
ROLLBACK=0
RIPRISTINA_DATI=0
ROLLBACK_ARG=""
PRIMA_PROGETTI=0
PRIMA_VAULT=0
PRIMA_ENV_MD5=""
PRIMA_FIRMA=0
PRIMA_RIGHE_PROGETTI=0
PRIMA_RIGHE_ASSET=0
STAMP="$(date +%Y%m%d-%H%M%S)"
PY_OK="/usr/bin/true"
SERVER_ATTIVO=0

# --------------------------------------------------------------------- output
info()  { printf '  ·  %s\n' "$*"; }
ok_err()   { printf '  OK   %s\n' "$*" >&2; }
ko_err()   { printf '  KO   %s\n' "$*" >&2; }
info_err() { printf '  ·  %s\n' "$*" >&2; }
warn_err() { printf '  ..   %s\n' "$*" >&2; }
ok()    { printf '  OK   %s\n' "$*"; }
warn()  { printf '  ..   %s\n' "$*"; }
ko()    { printf '  KO   %s\n' "$*"; }
titolo(){ printf '\n[%s] %s\n' "$1" "$2"; }

pulizia() { [ -n "${LAVORO:-}" ] && [ -d "$LAVORO" ] && rm -rf "$LAVORO"; }
trap pulizia EXIT

esito() { # stato  etichetta  [dettaglio]
  local stato="$1" etichetta="$2" dettaglio="${3:-}"
  printf '%s\t%s\t%s\n' "$stato" "$etichetta" "$dettaglio" >>"$ESITI"
  case "$stato" in
    PASS) PASS=$((PASS + 1)); printf '  PASS  %s\n' "$etichetta" ;;
    FAIL) FAIL=$((FAIL + 1)); printf '  FAIL  %s%s\n' "$etichetta" "${dettaglio:+ — $dettaglio}" ;;
    WARN) ATTENZIONE=$((ATTENZIONE + 1)); printf '  WARN  %s%s\n' "$etichetta" "${dettaglio:+ — $dettaglio}" ;;
  esac
}

# ------------------------------------------------------------------ argomenti
while [ $# -gt 0 ]; do
  case "$1" in
    --cartella=*)      CARTELLA="${1#--cartella=}"; shift ;;
    --cartella)        CARTELLA="${2:-}"; shift 2 ;;
    --da-zip=*)        ZIP_SCARICATO="${1#--da-zip=}"; shift ;;
    --da-zip)          ZIP_SCARICATO="${2:-}"; shift 2 ;;
    --porta=*)         PORTA="${1#--porta=}"; shift ;;
    --porta)           PORTA="${2:-$PORTA}"; shift 2 ;;
    --solo-verifica)   SOLO_VERIFICA=1; shift ;;
    --no-avvio)        AVVIA=0; shift ;;
    --no-browser)      BROWSER=0; shift ;;
    --rollback)        ROLLBACK=1; shift
                       if [ $# -gt 0 ] && [ "${1#--}" = "$1" ]; then ROLLBACK_ARG="$1"; shift; fi ;;
    --ripristina-dati) RIPRISTINA_DATI=1; shift ;;
    -h|--help)         sed -n '2,30p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Argomento non riconosciuto: $1 (usa --help)" >&2; exit 2 ;;
  esac
done

echo "======================================================"
echo "  KORA STUDIO LIGHT ${VERSIONE} · aggiornamento"
echo "  applicazione aggiornata · dati dell'utente intatti"
echo "======================================================"
[ "$(uname -s)" = "Darwin" ] || warn "script pensato per macOS ($(uname -s) rilevato): proseguo con cautela"

# ------------------------------------------------------------- utilità comuni
spazio_libero_mb() { df -k "$1" 2>/dev/null | awk 'NR==2{print int($4/1024)}'; }
conta_file() { find "$1" -type f 2>/dev/null | wc -l | tr -d ' '; }
dimensione() { wc -c <"$1" 2>/dev/null | tr -d ' '; }
md5file() {
  if command -v md5 >/dev/null 2>&1; then md5 -q "$1" 2>/dev/null
  elif command -v md5sum >/dev/null 2>&1; then md5sum "$1" | awk '{print $1}'
  else printf ''; fi
}
sha256file() {
  if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | awk '{print $1}'
  elif command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | awk '{print $1}'
  else printf ''; fi
}
http_get() { curl -fsS --max-time 6 "$1" 2>/dev/null; }

# ================================================================ 1. cartella
trova_installazione() {
  local candidate
  for candidate in \
    "$CARTELLA" \
    "$HOME/Documents/Kora Studio Light" \
    "$HOME/Documenti/Kora Studio Light" \
    "$HOME/Desktop/Kora Studio Light" \
    "$HOME/Kora Studio Light" \
    "/Applications/Kora Studio Light" \
    "$(pwd)"
  do
    [ -n "$candidate" ] || continue
    if [ -f "$candidate/kora_studio/api/app.py" ]; then printf '%s' "$candidate"; return 0; fi
  done
  find "$HOME" -maxdepth 5 -type f -path "*/kora_studio/api/app.py" 2>/dev/null | head -1 | sed 's#/kora_studio/api/app.py$##'
}

versione_in() { # cartella -> versione dichiarata in api/app.py
  sed -n 's/.*version="\([0-9][0-9.]*\)".*/\1/p' "$1/kora_studio/api/app.py" 2>/dev/null | head -1
}

titolo "1/20" "Installazione esistente"
[ -z "$CARTELLA" ] && CARTELLA="$(trova_installazione)"
if [ -n "$CARTELLA" ] && [ -f "$CARTELLA/kora_studio/api/app.py" ]; then
  CARTELLA="$(cd "$CARTELLA" && pwd)"
  ok "installazione: $CARTELLA"
else
  ko "nessuna installazione KORA trovata (cercata in ~/Documents, ~/Documenti, Desktop, /Applications)"
  echo "       Indicala a mano:  bash $0 --cartella \"\$HOME/Documents/Kora Studio Light\""
  exit 1
fi
DATI="$CARTELLA/kora_data"

# python per i conteggi: quello dell'ambiente KORA se c'è
if [ -x "$CARTELLA/.venv/bin/python" ]; then PY_OK="$CARTELLA/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then PY_OK="$(command -v python3)"
fi

if [ -x "$CARTELLA/.venv/bin/python" ]; then PYV="$CARTELLA/.venv/bin/python"; else PYV="$PY_OK"; fi

db_conta() { # db tabella -> righe, oppure -1 se la tabella non esiste
  [ -f "$1" ] || { printf '0'; return 0; }
  "$PY_OK" - "$1" "$2" <<'PY' 2>/dev/null || printf '0'
import sqlite3, sys
db, tabella = sys.argv[1], sys.argv[2]
try:
    conn = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
    esiste = conn.execute(
        "SELECT count(*) FROM sqlite_master WHERE type='table' AND name=?", (tabella,)
    ).fetchone()[0]
    print(conn.execute("SELECT count(*) FROM %s" % tabella).fetchone()[0] if esiste else -1)
except Exception:
    print(0)
PY
}

db_valore() { # db sql -> primo valore (stringa vuota se non leggibile)
  [ -f "$1" ] || { printf ''; return 0; }
  "$PY_OK" - "$1" "$2" <<'PY' 2>/dev/null || printf ''
import sqlite3, sys
db, sql = sys.argv[1], sys.argv[2]
try:
    conn = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
    riga = conn.execute(sql).fetchone()
    print("" if riga is None else riga[0])
except Exception:
    print("")
PY
}

# processi KORA legati a questa installazione
porta_pid() {
  if command -v lsof >/dev/null 2>&1; then
    lsof -ti "tcp:$PORTA" 2>/dev/null | head -1
    return 0
  fi
  pgrep -f "kora_studio serve .*--port ${PORTA}" 2>/dev/null | head -1
}

processi_kora() {
  {
    porta_pid
    if command -v lsof >/dev/null 2>&1; then
      local pid cwd
      for pid in $(pgrep -f "python -m kora_studio serve" 2>/dev/null); do
        [ "$pid" = "$$" ] && continue
        cwd="$(lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p' | head -1)"
        [ -n "$cwd" ] && [ "$cwd" = "$CARTELLA" ] && echo "$pid"
      done
    fi
  } | sort -u | grep -v '^$'
}

ferma_processi() {
  local pid pids atteso
  pids="$(processi_kora)"
  if [ -z "$pids" ]; then ok "nessun processo KORA attivo"; return 0; fi
  info "processi da chiudere: $(echo "$pids" | tr '\n' ' ')"
  for pid in $pids; do kill -TERM "$pid" 2>/dev/null; done
  atteso=0
  while [ "$atteso" -lt 20 ]; do
    pids="$(processi_kora)"
    [ -z "$pids" ] && break
    sleep 0.5; atteso=$((atteso + 1))
  done
  pids="$(processi_kora)"
  if [ -n "$pids" ]; then
    warn "chiusura ordinata non sufficiente: SIGKILL ai residui"
    for pid in $pids; do kill -KILL "$pid" 2>/dev/null; done
    sleep 1
  fi
  if [ -z "$(processi_kora)" ]; then ok "processi KORA chiusi"; else ko "restano processi attivi: $(processi_kora | tr '\n' ' ')"; fi
}

# ================================================================ 2. versione
titolo "2/20" "Versione installata"
VECCHIA_VERSIONE="$(versione_in "$CARTELLA")"
[ -f "$DATI/installed_version.txt" ] && VERSIONE_REGISTRATA="$(tr -d '[:space:]' <"$DATI/installed_version.txt")"
if [ -n "$VECCHIA_VERSIONE" ]; then
  ok "codice: ${VECCHIA_VERSIONE}$([ -n "$VERSIONE_REGISTRATA" ] && printf ' · registrata: %s' "$VERSIONE_REGISTRATA")"
else
  warn "versione non leggibile in kora_studio/api/app.py: aggiornamento conservativo"
fi
if [ "$VECCHIA_VERSIONE" = "$VERSIONE" ] && [ "$SOLO_VERIFICA" -eq 0 ] && [ "$ROLLBACK" -eq 0 ]; then
  warn "la ${VERSIONE} risulta già installata: eseguo solo le verifiche"
  SOLO_VERIFICA=1
fi

# ================================================================ 3. processi
if [ "$SOLO_VERIFICA" -eq 0 ] && [ "$ROLLBACK" -eq 0 ]; then
  titolo "3/20" "Chiusura controllata dei processi"
  ferma_processi
fi

# ============================================================ 4. dati utente
titolo "4/20" "Directory dei dati dell'utente"
DATI_PRESENTI=""
for d in "$DATI" "$DATI/vault" "$DATI/projects" "$DATI/brand" "$DATI/voices" \
         "$DATI/sound_library" "$DATI/backups" "$DATI/cache" "$DATI/logs" "$DATI/exports"; do
  if [ -d "$d" ]; then
    info "${d#"$CARTELLA"/} · $(conta_file "$d") file"
    DATI_PRESENTI="$DATI_PRESENTI $d"
  fi
done
for f in .env .env.local .kora_master.key kora_data/kora_studio.db; do
  [ -f "$CARTELLA/$f" ] && info "${f} presente (contenuto mai stampato)"
done
[ -z "$DATI_PRESENTI" ] && warn "kora_data non ancora popolata: aggiornamento su installazione nuova"

PRIMA_VAULT="$(conta_file "$DATI/vault")"
PRIMA_PROGETTI="$(find "$DATI/projects" -maxdepth 1 -mindepth 1 -type d 2>/dev/null | wc -l | tr -d ' ')"
PRIMA_FIRMA="$(conta_file "$DATI/brand/sonic_signature")"
[ -f "$CARTELLA/.env" ] && PRIMA_ENV_MD5="$(md5file "$CARTELLA/.env")"
PRIMA_RIGHE_PROGETTI="$(db_conta "$DATI/kora_studio.db" projects)"
PRIMA_RIGHE_ASSET="$(db_conta "$DATI/kora_studio.db" media_assets)"
[ "$PRIMA_RIGHE_PROGETTI" -lt 0 ] 2>/dev/null && PRIMA_RIGHE_PROGETTI=0
[ "$PRIMA_RIGHE_ASSET" -lt 0 ] 2>/dev/null && PRIMA_RIGHE_ASSET=0
info "prima: progetti ${PRIMA_RIGHE_PROGETTI} (cartelle ${PRIMA_PROGETTI}) · asset ${PRIMA_RIGHE_ASSET} · vault ${PRIMA_VAULT} file · firma ${PRIMA_FIRMA} file"

# ================================================================ 5. backup
crea_backup() { # stamp
  local dir="$HOME/KORA_backup_${VERSIONE}_${1}"
  mkdir -p "$dir" || { ko "impossibile creare $dir"; return 1; }

  local libero
  libero="$(spazio_libero_mb "$HOME")"
  if [ -n "$libero" ] && [ "$libero" -lt 400 ]; then
    warn "spazio libero ${libero} MB: il backup potrebbe non bastare"
  fi

  if tar -czf "$dir/app.tar.gz" -C "$CARTELLA" \
       --exclude './kora_data' --exclude './.venv' --exclude './node_modules' \
       --exclude './__pycache__' --exclude '*/__pycache__' --exclude './.git' . \
       2>"$LAVORO/tar_app.err"; then
    ok "applicazione: $dir/app.tar.gz ($(dimensione "$dir/app.tar.gz") byte)"
  else
    ko "backup dell'applicazione non riuscito"
    tail -3 "$LAVORO/tar_app.err" | sed 's/^/       /'
    return 1
  fi

  if [ -d "$DATI" ]; then
    if tar -czf "$dir/dati.tar.gz" -C "$CARTELLA" \
         --exclude './kora_data/backups' --exclude './kora_data/cache' \
         --exclude '*/__pycache__' kora_data 2>"$LAVORO/tar_dati.err"; then
      ok "dati: $dir/dati.tar.gz ($(dimensione "$dir/dati.tar.gz") byte)"
    else
      ko "backup dei dati non riuscito"
      tail -3 "$LAVORO/tar_dati.err" | sed 's/^/       /'
      return 1
    fi
  fi

  local f
  for f in .env .env.local .kora_master.key; do
    if [ -f "$CARTELLA/$f" ]; then cp -p "$CARTELLA/$f" "$dir/$f" 2>/dev/null && chmod 600 "$dir/$f"; fi
  done
  [ -f "$DATI/brand/identita_sonora.json" ] && cp -p "$DATI/brand/identita_sonora.json" "$dir/identita_sonora.json" && chmod 600 "$dir/identita_sonora.json"

  # un archivio rotto non è un backup: leggo l'indice prima di fidarmi
  if ! tar -tzf "$dir/app.tar.gz" >/dev/null 2>&1; then ko "archivio applicazione illeggibile"; return 1; fi
  if [ -f "$dir/dati.tar.gz" ] && ! tar -tzf "$dir/dati.tar.gz" >/dev/null 2>&1; then ko "archivio dati illeggibile"; return 1; fi
  ok "archivi verificati (indice leggibile)"

  {
    echo "KORA STUDIO LIGHT — backup pre-aggiornamento"
    echo "data:                $(date '+%Y-%m-%d %H:%M:%S')"
    echo "versione precedente: ${VECCHIA_VERSIONE:-sconosciuta}"
    echo "versione nuova:      ${VERSIONE}"
    echo "installazione:       $CARTELLA"
    echo "md5 app.tar.gz:      $(md5file "$dir/app.tar.gz")"
    [ -f "$dir/dati.tar.gz" ] && echo "md5 dati.tar.gz:     $(md5file "$dir/dati.tar.gz")"
    echo "progetti (DB):       ${PRIMA_RIGHE_PROGETTI}"
    echo "asset (DB):          ${PRIMA_RIGHE_ASSET}"
    echo "file nel Vault:      ${PRIMA_VAULT}"
    echo "file firma sonora:   ${PRIMA_FIRMA}"
    echo "md5 .env:            ${PRIMA_ENV_MD5:-assente}"
    echo
    echo "RIPRISTINO DEL CODICE (i dati non si toccano):"
    echo "  bash \"$0\" --rollback \"$dir\""
    echo "RIPRISTINO ANCHE DEI DATI (la kora_data attuale viene spostata, non cancellata):"
    echo "  bash \"$0\" --rollback \"$dir\" --ripristina-dati"
  } >"$dir/MANIFEST.txt"
  chmod 600 "$dir/MANIFEST.txt" 2>/dev/null
  ok "manifest: $dir/MANIFEST.txt"
  BACKUP_DIR="$dir"
  return 0
}

rollback_app() { # dir_backup
  local dir="$1" d parcheggio ripristino
  if [ ! -f "$dir/app.tar.gz" ]; then ko "backup non valido: manca $dir/app.tar.gz"; return 1; fi
  ferma_processi

  # estraggo in una cartella di servizio: se il backup è rotto, l'installazione
  # attuale non è ancora stata toccata
  ripristino="$LAVORO/ripristino"
  mkdir -p "$ripristino" || return 1
  if ! tar -xzf "$dir/app.tar.gz" -C "$ripristino" 2>"$LAVORO/untar.err"; then
    ko "estrazione del backup non riuscita: non ho toccato nulla"
    tail -3 "$LAVORO/untar.err" | sed 's/^/       /'
    return 1
  fi
  if [ ! -f "$ripristino/kora_studio/api/app.py" ]; then
    ko "il backup non contiene l'applicazione: non ho toccato nulla"
    return 1
  fi

  parcheggio="$LAVORO/prima_del_ripristino"
  mkdir -p "$parcheggio"
  for d in kora_studio assets docs tests demo; do
    if [ -d "$CARTELLA/$d" ]; then mv "$CARTELLA/$d" "$parcheggio/$d"; fi
    if [ -d "$ripristino/$d" ]; then
      if ! cp -R "$ripristino/$d" "$CARTELLA/$d" 2>/dev/null; then
        ko "copia di $d non riuscita: rimetto i file attuali"
        rm -rf "${CARTELLA:?}/$d"
        [ -d "$parcheggio/$d" ] && mv "$parcheggio/$d" "$CARTELLA/$d"
        return 1
      fi
    fi
  done

  # script e documenti di primo livello; credenziali e dati NON vengono toccati
  local f nome
  for f in "$ripristino"/*; do
    [ -f "$f" ] || continue
    nome="$(basename "$f")"
    case "$nome" in
      .env|.env.local|.kora_master.key) continue ;;
    esac
    cp -p "$f" "$CARTELLA/$nome" 2>/dev/null
  done
  chmod +x "$CARTELLA/setup.sh" "$CARTELLA/verifica.sh" "$CARTELLA/start.sh" 2>/dev/null
  chmod +x "$CARTELLA/aggiorna_kora"*.sh 2>/dev/null

  if [ "$RIPRISTINA_DATI" -eq 1 ] && [ -f "$dir/dati.tar.gz" ]; then
    local aside="${DATI}.prima_del_ripristino_${STAMP}"
    if mv "$DATI" "$aside"; then ok "kora_data attuale spostata in ${aside#"$HOME"/} (non cancellata)"; fi
    if tar -xzf "$dir/dati.tar.gz" -C "$CARTELLA"; then ok "dati ripristinati dal backup"; else ko "ripristino dati non riuscito: la copia precedente è in $aside"; fi
    for d in .env .env.local .kora_master.key; do
      if [ -f "$dir/$d" ]; then cp -p "$dir/$d" "$CARTELLA/$d" && chmod 600 "$CARTELLA/$d"; fi
    done
  fi

  ok "codice ripristinato: versione $(versione_in "$CARTELLA")"
  return 0
}

if [ "$ROLLBACK" -eq 1 ]; then
  titolo "ROLLBACK" "Ripristino dell'installazione precedente"
  if [ -z "$ROLLBACK_ARG" ]; then
    ROLLBACK_ARG="$(ls -dt "$HOME"/KORA_backup_* 2>/dev/null | head -1)"
  fi
  if [ -z "$ROLLBACK_ARG" ] || [ ! -d "$ROLLBACK_ARG" ]; then
    ko "nessun backup trovato in \$HOME (KORA_backup_*)"
    exit 1
  fi
  info "uso il backup: $ROLLBACK_ARG"
  if rollback_app "$ROLLBACK_ARG"; then
    echo
    echo "  Ripristino completato. Avvia KORA con:  cd \"$CARTELLA\" && ./start.sh"
    exit 0
  fi
  exit 1
fi

if [ "$SOLO_VERIFICA" -eq 0 ]; then
  titolo "5/20" "Backup completo prima di toccare qualunque file"
  if crea_backup "$STAMP"; then
    esito PASS "Backup applicazione + dati + configurazioni" "$(basename "$BACKUP_DIR")"
  else
    esito FAIL "Backup non riuscito"
    echo
    echo "  Aggiornamento interrotto: senza backup non tocco nulla."
    echo "  I tuoi dati sono intatti."
    exit 1
  fi
fi

# =============================================================== 6. pacchetto
scarica_pacchetto() { # su stdout il percorso del file
  local destinazione="$LAVORO/$ZIP_NOME" candidato url url2

  if [ -n "$ZIP_SCARICATO" ]; then
    [ -f "$ZIP_SCARICATO" ] || { ko_err "file non trovato: $ZIP_SCARICATO"; return 1; }
    ok_err "uso il pacchetto indicato: $ZIP_SCARICATO"
    printf '%s' "$ZIP_SCARICATO"; return 0
  fi

  for candidato in "$HOME/Downloads/$ZIP_NOME" "$HOME/Desktop/$ZIP_NOME" \
                   "$HOME/Downloads/KORA_Studio_Light_${VERSIONE}"*.zip \
                   "$HOME/Desktop/KORA_Studio_Light_${VERSIONE}"*.zip; do
    if [ -f "$candidato" ]; then
      ok_err "uso il pacchetto già scaricato: ${candidato#"$HOME"/}"
      printf '%s' "$candidato"; return 0
    fi
  done

  url="https://drive.google.com/uc?export=download&id=${ZIP_ID}"
  info_err "scarico ${ZIP_NOME} da Google Drive…"
  if ! curl -fsSL --retry 3 --retry-delay 2 --connect-timeout 20 -o "$destinazione" "$url" 2>"$LAVORO/curl.err"; then
    warn_err "primo tentativo non riuscito: provo il link di conferma di Drive"
    url2="https://drive.usercontent.google.com/download?id=${ZIP_ID}&export=download&confirm=t"
    if ! curl -fsSL --retry 2 --connect-timeout 20 -o "$destinazione" "$url2" 2>>"$LAVORO/curl.err"; then
      ko_err "download non riuscito"
      echo "       Il file su Drive richiede l'accesso: nessun aggiramento delle autorizzazioni."
      echo "       Scaricalo dal browser e rilancia:"
      echo "         bash $0 --da-zip \"\$HOME/Downloads/${ZIP_NOME}\""
      return 1
    fi
    ok_err "secondo tentativo riuscito"
  fi
  ok_err "download completato ($(dimensione "$destinazione") byte)"
  printf '%s' "$destinazione"
}

verifica_pacchetto() { # zip
  local zip="$1" dim md5
  dim="$(dimensione "$zip")"
  if [ -z "$dim" ] || [ "$dim" -lt 1000000 ]; then
    ko "file troppo piccolo ($dim byte): è quasi certamente una pagina HTML, non il pacchetto"
    return 1
  fi
  if ! unzip -tqq "$zip" >/dev/null 2>&1; then
    ko "archivio ZIP danneggiato (unzip -t fallito)"
    return 1
  fi
  ok "archivio integro · $dim byte"
  md5="$(md5file "$zip")"
  if [ -z "$md5" ]; then
    warn "md5 non calcolabile: salto il confronto (l'integrità ZIP è già verificata)"
    return 0
  fi
  info "md5: $md5"
  MD5_PACCHETTO="$md5"
  if [ "$md5" != "$MD5_ATTESO" ]; then
    ko "checksum diverso dal pacchetto ufficiale (atteso ${MD5_ATTESO})"
    echo "       Non installo un pacchetto non verificato: non ho toccato nulla."
    echo "       Scarica di nuovo il pacchetto ufficiale e rilancia con --da-zip."
    return 1
  fi
  ok "checksum conforme al pacchetto ufficiale ${VERSIONE}"
  return 0
}

estrai_pacchetto() { # zip -> radice su stdout
  local estratto="$LAVORO/estratto" radice
  mkdir -p "$estratto" || return 1
  unzip -q "$1" -d "$estratto" || { ko_err "estrazione non riuscita"; return 1; }
  radice="$(find "$estratto" -maxdepth 2 -type f -name setup.sh 2>/dev/null | head -1)"
  [ -n "$radice" ] || { ko_err "nel pacchetto non trovo setup.sh"; return 1; }
  printf '%s' "$(dirname "$radice")"
}

controlla_struttura() { # radice
  local r="$1" mancanti="" f v
  for f in setup.sh start.sh verifica.sh kora_studio/api/app.py \
           kora_studio/frontend/out/index.html kora_studio/requirements_kora.txt \
           assets/kora/PlayfairDisplay.ttf assets/kora/SpaceGrotesk.ttf \
           kora_studio/agents/text_contrast.py kora_studio/agents/sonic_signature.py \
           kora_studio/agents/voiceover_auto.py \
           kora_studio/frontend/static/identita_sonora.html; do
    [ -e "$r/$f" ] || mancanti="$mancanti $f"
  done
  if [ -n "$mancanti" ]; then ko "pacchetto incompleto:$mancanti"; return 1; fi
  v="$(versione_in "$r")"
  if [ "$v" != "$VERSIONE" ]; then ko "il pacchetto dichiara '${v}', attesa ${VERSIONE}"; return 1; fi
  ok "struttura completa · versione ${VERSIONE} · $(conta_file "$r") file"
  return 0
}

if [ "$SOLO_VERIFICA" -eq 0 ]; then
  titolo "6/20" "Pacchetto ufficiale ${VERSIONE}"
  if ZIP_FILE="$(scarica_pacchetto)"; then
    esito PASS "Pacchetto disponibile" "$(basename "$ZIP_FILE")"
  else
    echo
    echo "  Aggiornamento interrotto prima di modificare qualsiasi file."
    exit 1
  fi

  titolo "7/20" "Integrità dell'archivio e checksum"
  if verifica_pacchetto "$ZIP_FILE"; then
    esito PASS "Integrità archivio e md5" "${MD5_PACCHETTO:0:12}…"
  else
    esito FAIL "Integrità archivio o md5"
    echo
    echo "  Aggiornamento interrotto: nessun file modificato."
    exit 1
  fi

  titolo "8/20" "Estrazione in directory temporanea"
  if SORGENTE="$(estrai_pacchetto "$ZIP_FILE")"; then
    ok "estratto in $SORGENTE"
  else
    exit 1
  fi

  titolo "9/20" "Struttura del pacchetto"
  if controlla_struttura "$SORGENTE"; then
    esito PASS "Struttura del pacchetto" "versione ${VERSIONE}"
  else
    esito FAIL "Struttura del pacchetto"
    echo
    echo "  Aggiornamento interrotto: nessun file modificato."
    exit 1
  fi
fi

# ========================================================= 10. aggiornamento
copia_albero() { # sorgente destinazione — sostituisce l'intero albero
  local sorgente="$1" destinazione="$2"
  [ -d "$sorgente" ] || return 0
  [ -n "$destinazione" ] || return 1
  rm -rf "$destinazione" && mkdir -p "$destinazione" || return 1
  ( cd "$sorgente" && tar -cf - . ) | ( cd "$destinazione" && tar -xf - )
}

integra_albero() { # come sopra, senza cancellare file esistenti
  local sorgente="$1" destinazione="$2"
  [ -d "$sorgente" ] || return 0
  mkdir -p "$destinazione" || return 1
  ( cd "$sorgente" && tar -cf - . ) | ( cd "$destinazione" && tar -xf - )
}

aggiorna_file() { # radice_pacchetto
  local s="$1" f io
  copia_albero "$s/kora_studio" "$CARTELLA/kora_studio" || return 1
  [ -d "$s/assets/kora" ] && { copia_albero "$s/assets/kora" "$CARTELLA/assets/kora" || return 1; }
  [ -d "$s/docs" ] && { copia_albero "$s/docs" "$CARTELLA/docs" || return 1; }
  [ -d "$s/tests" ] && { copia_albero "$s/tests" "$CARTELLA/tests" || return 1; }
  [ -d "$s/demo" ] && { integra_albero "$s/demo" "$CARTELLA/demo" || return 1; }

  # Solo script e documenti di primo livello. Mai kora_data, .venv, .env, chiavi.
  # aggiorna_kora.sh del pacchetto è la 3.6.23: NON la copio (altrimenti un
  # prossimo giro tornerebbe indietro); la sostituisco con questo script.
  for f in setup.sh verifica.sh start.sh ripristina.sh diagnostica_ai.sh \
           diagnostica_motori.sh diagnostica_sync.sh installa_asr.sh verifica_test.sh \
           "Installa KORA.command" "Avvia KORA.command" \
           LEGGIMI.txt INSTALLAZIONE.md KORA_3.6_REPORT.md \
           requirements.txt requirements-dev.txt; do
    [ -f "$s/$f" ] && cp -p "$s/$f" "$CARTELLA/$f"
  done

  io="$(cd "$(dirname "$0")" 2>/dev/null && pwd)/$(basename "$0")"
  if [ -f "$io" ]; then
    cp -p "$io" "$CARTELLA/aggiorna_kora_3.7.1.sh" 2>/dev/null
    cp -p "$io" "$CARTELLA/aggiorna_kora.sh" 2>/dev/null
  else
    warn "aggiornatore non copiato nell'installazione (eseguito da un flusso): resta in /tmp"
  fi

  chmod +x "$CARTELLA/setup.sh" "$CARTELLA/verifica.sh" "$CARTELLA/start.sh" \
           "$CARTELLA/ripristina.sh" "$CARTELLA/diagnostica_ai.sh" \
           "$CARTELLA/diagnostica_motori.sh" "$CARTELLA/diagnostica_sync.sh" \
           "$CARTELLA/installa_asr.sh" "$CARTELLA/verifica_test.sh" \
           "$CARTELLA/aggiorna_kora.sh" "$CARTELLA/aggiorna_kora_3.7.1.sh" 2>/dev/null
  chmod +x "$CARTELLA/Installa KORA.command" "$CARTELLA/Avvia KORA.command" 2>/dev/null
  return 0
}

if [ "$SOLO_VERIFICA" -eq 0 ]; then
  titolo "10/20" "Aggiornamento dell'applicazione (kora_data intatta)"
  if ! aggiorna_file "$SORGENTE"; then
    ko "copia dei file non riuscita"
    rollback_app "$BACKUP_DIR" && echo "  Codice precedente ripristinato."
    esito FAIL "Aggiornamento applicazione"
    exit 1
  fi
  if [ "$(versione_in "$CARTELLA")" = "$VERSIONE" ]; then
    ok "kora_studio aggiornato · versione ${VERSIONE} in api/app.py"
    esito PASS "Applicazione aggiornata a ${VERSIONE}" "${VECCHIA_VERSIONE:-?} → ${VERSIONE}"
  else
    ko "la versione installata non è ${VERSIONE}: annullo"
    rollback_app "$BACKUP_DIR" && echo "  Codice precedente ripristinato."
    esito FAIL "Versione non aggiornata dopo la copia"
    exit 1
  fi
  ok "kora_data non toccata ($(conta_file "$DATI") file)"

  titolo "11/20" "Dipendenze necessarie"
  cd "$CARTELLA" || { ko "cartella non accessibile"; exit 1; }
  info "setup.sh: ambiente virtuale, dipendenze, FFmpeg/FFprobe, seed, diagnostica…"
  bash setup.sh >"$LAVORO/setup.log" 2>&1
  SETUP_ESITO=$?
  if [ "$SETUP_ESITO" -eq 0 ]; then
    ok "setup completato"
    esito PASS "Dipendenze installate (setup.sh)" "esito 0"
  else
    warn "setup.sh chiude con esito ${SETUP_ESITO}: guardo cosa manca davvero"
    grep -E "XX|!!" "$LAVORO/setup.log" | tail -6 | sed 's/^/       /'
    esito WARN "setup.sh con avvisi" "esito ${SETUP_ESITO}"
  fi
  grep -E "Installazione precedente|Versione .* registrata|Setup completato" "$LAVORO/setup.log" | tail -3 | sed 's/^/       /'
  info "nota: il setup.sh del pacchetto dichiara la propria versione (3.6.23);"
  info "      la versione effettiva è ${VERSIONE}, e viene riscritta qui sotto"

  # il setup.sh del pacchetto registra la propria versione (3.6.23): scrivo quella vera
  mkdir -p "$DATI"
  printf '%s\n' "$VERSIONE" >"$DATI/installed_version.txt"
  ok "versione ${VERSIONE} registrata in kora_data/installed_version.txt"

  PYV="$CARTELLA/.venv/bin/python"
  if [ -x "$PYV" ]; then
    MANCANTI=""
    for m in fastapi uvicorn pydantic PIL numpy requests multipart dotenv yaml; do
      "$PYV" -c "import $m" 2>/dev/null || MANCANTI="$MANCANTI $m"
    done
    if [ -z "$MANCANTI" ]; then
      esito PASS "Moduli Python richiesti importabili" "8/8"
    else
      info "moduli mancanti:$MANCANTI — installo solo questi"
      PACCHETTI=""
      for m in $MANCANTI; do
        case "$m" in
          PIL) PACCHETTI="$PACCHETTI pillow" ;;
          dotenv) PACCHETTI="$PACCHETTI python-dotenv" ;;
          multipart) PACCHETTI="$PACCHETTI python-multipart" ;;
          *) PACCHETTI="$PACCHETTI $m" ;;
        esac
      done
      if "$PYV" -m pip install --prefer-binary $PACCHETTI >"$LAVORO/pip.log" 2>&1; then
        esito PASS "Dipendenze mancanti installate" "$PACCHETTI"
      else
        ko "installazione mirata non riuscita"
        tail -3 "$LAVORO/pip.log" | sed 's/^/       /'
        esito FAIL "Dipendenze Python mancanti" "$PACCHETTI"
      fi
    fi
    if "$PYV" -c "from kora_studio.agents import text_contrast, sonic_signature, voiceover_auto" 2>/dev/null; then
      esito PASS "Moduli 3.7.1 importabili" "contrasto · firma · voiceover"
    else
      esito FAIL "Moduli 3.7.1 non importabili"
    fi
  else
    esito FAIL "Ambiente virtuale .venv assente"
  fi
fi

# ====================================================== 12. strumenti esterni
titolo "12/20" "Python, Node.js, FFmpeg, FFprobe"

controlla_binario() { # etichetta percorso
  local etichetta="$1" exe="$2" v
  [ -n "$exe" ] && [ -x "$exe" ] || return 1
  "$exe" -version >/dev/null 2>&1 || return 1
  v="$("$exe" -version 2>&1 | head -1 | cut -c1-62)"
  esito PASS "$etichetta" "$v"
  return 0
}

PY_VER="$(python3 -c 'import sys;print("%d.%d.%d"%sys.version_info[:3])' 2>/dev/null)"
if [ -n "$PY_VER" ]; then
  if python3 -c 'import sys; raise SystemExit(0 if sys.version_info[:2] >= (3,9) else 1)'; then
    esito PASS "Python di sistema" "$PY_VER"
  else
    esito FAIL "Python troppo vecchio" "$PY_VER (serve 3.9+)"
  fi
else
  esito FAIL "python3 non trovato" "installa Python 3.11+"
fi
if [ -x "$CARTELLA/.venv/bin/python" ]; then
  esito PASS "Python dell'ambiente KORA" "$("$CARTELLA/.venv/bin/python" -V 2>&1)"
else
  esito FAIL "Python dell'ambiente KORA (.venv)" "assente"
fi

if command -v node >/dev/null 2>&1; then
  esito PASS "Node.js" "$(node -v 2>&1) · npm $(npm -v 2>&1)"
else
  esito WARN "Node.js assente" "non serve: l'interfaccia viaggia già compilata"
fi

FFMPEG="$CARTELLA/.venv/bin/ffmpeg"
FFPROBE="$CARTELLA/.venv/bin/ffprobe"
[ -x "$FFMPEG" ] || FFMPEG="$(command -v ffmpeg 2>/dev/null)"
[ -x "$FFPROBE" ] || FFPROBE="$(command -v ffprobe 2>/dev/null)"
controlla_binario "FFmpeg" "$FFMPEG" || esito FAIL "FFmpeg non disponibile" "brew install ffmpeg"
controlla_binario "FFprobe" "$FFPROBE" || esito FAIL "FFprobe non disponibile" "brew install ffmpeg"

# ================================================ 13. configurazioni utente
if [ "$SOLO_VERIFICA" -eq 0 ]; then
  titolo "13/20" "Configurazioni e identità preservate"
  if [ -n "$PRIMA_ENV_MD5" ]; then
    if [ -f "$CARTELLA/.env" ] && [ "$(md5file "$CARTELLA/.env")" = "$PRIMA_ENV_MD5" ]; then
      esito PASS ".env intatto" "stesse credenziali, mai stampate"
    else
      esito FAIL ".env modificato o perso" "copia in ${BACKUP_DIR:-backup}/.env"
    fi
  else
    esito WARN ".env assente" "nessuna credenziale da preservare"
  fi
  [ -f "$CARTELLA/.kora_master.key" ] && esito PASS "Chiave locale presente" ".kora_master.key · contenuto mai letto"
  if [ -d "$DATI/brand" ]; then
    esito PASS "Brand Profile KORA presente" "$(conta_file "$DATI/brand") file in kora_data/brand"
  else
    esito WARN "Brand Profile non trovato" "lo ricrea il seed"
  fi
  if [ -d "$CARTELLA/assets/kora" ]; then
    esito PASS "Loghi e font originali" "$(conta_file "$CARTELLA/assets/kora") file in assets/kora"
  else
    esito FAIL "assets/kora mancante" "loghi e font"
  fi
  if [ -d "$DATI/brand/sonic_signature" ]; then
    DOPO_FIRMA="$(conta_file "$DATI/brand/sonic_signature")"
    if [ "$DOPO_FIRMA" -ge "$PRIMA_FIRMA" ]; then
      esito PASS "Firma sonora esistente conservata" "${DOPO_FIRMA} file · nessuna rigenerazione"
    else
      esito FAIL "Firma sonora ridotta" "${PRIMA_FIRMA} → ${DOPO_FIRMA}"
    fi
  else
    esito WARN "Nessun asset di firma sonora" "il pannello Identità sonora può generarlo quando vorrai"
  fi
  [ -f "$DATI/brand/identita_sonora.json" ] && esito PASS "Preferenze firma conservate" "identita_sonora.json"
fi

# ================================================================== 14. avvio
SERVER_URL="http://127.0.0.1:${PORTA}"
attendi_server() { # secondi
  local atteso=0
  while [ "$atteso" -lt "$1" ]; do
    curl -fsS --max-time 3 "$SERVER_URL/api/health" >/dev/null 2>&1 && return 0
    sleep 1; atteso=$((atteso + 1))
  done
  return 1
}

titolo "14/20" "Avvio dell'applicazione"
if [ -n "$(porta_pid)" ] && curl -fsS --max-time 3 "$SERVER_URL/api/health" >/dev/null 2>&1; then
  ok "KORA già in ascolto su ${SERVER_URL}"
elif [ "$AVVIA" -eq 0 ]; then
  warn "--no-avvio: non avvio (le verifiche HTTP seguiranno solo se è attivo)"
else
  cd "$CARTELLA" || { ko "cartella non accessibile"; exit 1; }
  mkdir -p "$DATI/logs"
  LOG_SERVER="$DATI/logs/server_${VERSIONE}.log"
  KORA_PORT="$PORTA" nohup bash start.sh >"$LOG_SERVER" 2>&1 &
  info "attendo che risponda…"
  if attendi_server 60; then
    ok "server attivo: ${SERVER_URL}"
    esito PASS "Backend avviato" "$SERVER_URL"
  else
    ko "il server non risponde dopo 60 s"
    tail -15 "$LOG_SERVER" 2>/dev/null | sed 's/^/       /'
    esito FAIL "Backend non avviato"
    if [ "$SOLO_VERIFICA" -eq 0 ]; then
      echo
      echo "  Ripristino l'installazione precedente…"
      rollback_app "$BACKUP_DIR" && echo "  Codice precedente ripristinato: kora_data non è stata toccata."
      echo "  Rilancia KORA con:  cd \"$CARTELLA\" && ./start.sh"
      exit 1
    fi
  fi
fi

curl -fsS --max-time 4 "$SERVER_URL/api/health" >/dev/null 2>&1 && SERVER_ATTIVO=1

# ========================================================= 15-19. verifiche
titolo "15/20" "Versione ${VERSIONE} effettivamente installata"
V_INSTALLATA="$(versione_in "$CARTELLA")"
if [ "$V_INSTALLATA" = "$VERSIONE" ]; then
  esito PASS "Versione ${VERSIONE} in api/app.py" "letta dal codice installato"
else
  esito FAIL "Versione in api/app.py" "${V_INSTALLATA:-illeggibile}"
fi
V_FILE="$(tr -d '[:space:]' <"$DATI/installed_version.txt" 2>/dev/null)"
if [ "$V_FILE" = "$VERSIONE" ]; then
  esito PASS "Versione registrata nell'installazione" "$V_FILE"
else
  esito WARN "installed_version.txt" "${V_FILE:-assente} (attesa ${VERSIONE})"
fi
if [ "$SERVER_ATTIVO" = "1" ]; then
  APP_API="$(http_get "$SERVER_URL/api/health" | sed -n 's/.*"app":"\([^"]*\)".*/\1/p')"
  [ -n "$APP_API" ] && esito PASS "Backend coerente" "app: $APP_API"
fi

titolo "16/20" "Backend e frontend"
if [ "$SERVER_ATTIVO" = "1" ]; then
  esito PASS "Backend (/api/health)" "risponde su ${SERVER_URL}"
  CODICE_HOME="$(curl -s -o "$LAVORO/home.html" -w '%{http_code}' --max-time 8 "$SERVER_URL/")"
  if [ "$CODICE_HOME" = "200" ] && [ -s "$LAVORO/home.html" ]; then
    esito PASS "Frontend (/)" "HTTP 200 · $(dimensione "$LAVORO/home.html") byte"
  else
    esito FAIL "Frontend (/)" "HTTP ${CODICE_HOME}"
  fi
  CODICE_MOTORI="$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 "$SERVER_URL/motori")"
  if [ "$CODICE_MOTORI" = "200" ]; then
    esito PASS "Pannello Motori (/motori)" "HTTP 200"
  else
    esito FAIL "Pannello Motori (/motori)" "HTTP ${CODICE_MOTORI}"
  fi
else
  esito WARN "Backend/frontend non verificati" "server non attivo"
fi

titolo "17/20" "Database, progetti e Media Vault"
DB="$DATI/kora_studio.db"
if [ -f "$DB" ]; then
  INTEGRITA="$(db_valore "$DB" 'PRAGMA integrity_check')"
  if [ "$INTEGRITA" = "ok" ]; then
    esito PASS "Database integro" "PRAGMA integrity_check = ok"
  else
    esito FAIL "Database" "integrity_check: ${INTEGRITA:-illeggibile}"
  fi
  RIGHE_PROGETTI="$(db_conta "$DB" projects)"
  [ "$RIGHE_PROGETTI" -lt 0 ] 2>/dev/null && RIGHE_PROGETTI=0
  if [ "$RIGHE_PROGETTI" -ge "$PRIMA_RIGHE_PROGETTI" ]; then
    esito PASS "Progetti preservati" "${RIGHE_PROGETTI} nel DB (prima ${PRIMA_RIGHE_PROGETTI}) · ${PRIMA_PROGETTI} cartelle"
  else
    esito FAIL "Progetti diminuiti" "${PRIMA_RIGHE_PROGETTI} → ${RIGHE_PROGETTI}"
  fi
  RIGHE_ASSET="$(db_conta "$DB" media_assets)"
  [ "$RIGHE_ASSET" -lt 0 ] 2>/dev/null && RIGHE_ASSET=0
  if [ "$RIGHE_ASSET" -ge "$PRIMA_RIGHE_ASSET" ]; then
    esito PASS "Asset del Vault nel database" "${RIGHE_ASSET} (prima ${PRIMA_RIGHE_ASSET})"
  else
    esito FAIL "Asset diminuiti" "${PRIMA_RIGHE_ASSET} → ${RIGHE_ASSET}"
  fi
  SCHEMA="$(db_valore "$DB" 'SELECT max(version) FROM schema_migrations')"
  esito PASS "Migrazioni dello schema" "versione ${SCHEMA:-assente}"
else
  esito WARN "Database non presente" "prima installazione"
fi

FILE_VAULT="$(conta_file "$DATI/vault")"
if [ -d "$DATI/vault" ]; then
  if [ "$FILE_VAULT" -ge "$PRIMA_VAULT" ]; then
    esito PASS "Media Vault accessibile" "${FILE_VAULT} file (prima ${PRIMA_VAULT})"
  else
    esito FAIL "Media Vault ridotto" "${PRIMA_VAULT} → ${FILE_VAULT}"
  fi
else
  esito WARN "Media Vault non ancora creato" "kora_data/vault"
fi
if [ "$SERVER_ATTIVO" = "1" ]; then
  if http_get "$SERVER_URL/api/media/voices" >/dev/null; then
    esito PASS "API del Vault e delle voci" "/api/media/voices risponde"
  else
    esito WARN "API delle voci non risponde" "/api/media/voices"
  fi
fi

titolo "18/20" "Pannello Cartesia"
if [ "$SERVER_ATTIVO" = "1" ]; then
  if http_get "$SERVER_URL/api/impostazioni/motori-voce" >"$LAVORO/motori.json"; then
    if grep -q '"cartesia"' "$LAVORO/motori.json" 2>/dev/null; then
      esito PASS "Cartesia tra i motori vocali" "configurazione preservata"
    else
      esito WARN "Cartesia non elencata" "controlla Motori › Cartesia"
    fi
  else
    esito FAIL "API motori-voce non risponde" "/api/impostazioni/motori-voce"
  fi
  STATO_CARTESIA="$("$PYV" - "$LAVORO/motori.json" <<'PY' 2>/dev/null
import json, sys
try:
    dati = json.load(open(sys.argv[1]))
    voce = ((dati.get("disponibilita") or {}).get("cartesia") or {})
    motivo = (voce.get("motivo") or "").strip().replace("\n", " ")[:110]
    print("pronto" if voce.get("pronto") else "nonpronto")
    print(motivo)
except Exception:
    print("sconosciuto")
    print("")
PY
)"
  STATO_CHIAVE="$(printf '%s' "$STATO_CARTESIA" | head -1)"
  MOTIVO_CARTESIA="$(printf '%s' "$STATO_CARTESIA" | tail -n +2 | head -1)"
  case "$STATO_CHIAVE" in
    pronto)     esito PASS "Cartesia pronta (chiave configurata)" "$MOTIVO_CARTESIA" ;;
    nonpronto)  esito WARN "Cartesia non pronta" "${MOTIVO_CARTESIA:-chiave API non configurata}" ;;
    *)          esito WARN "Stato Cartesia non determinabile" "controlla Motori › Cartesia" ;;
  esac
  esito PASS "Nessuna chiamata Cartesia a pagamento" "solo letture: nessuna sintesi richiesta"
else
  esito WARN "Pannello Cartesia non verificato" "server non attivo"
fi

titolo "19/20" "Identità sonora, firma vocale, importatore JSON"
if [ "$SERVER_ATTIVO" = "1" ]; then
  CODICE_IS="$(curl -s -o "$LAVORO/id.html" -w '%{http_code}' --max-time 8 "$SERVER_URL/identita-sonora")"
  if [ "$CODICE_IS" = "200" ] && grep -qi "sonic" "$LAVORO/id.html" 2>/dev/null; then
    esito PASS "Sezione Identità sonora" "pagina /identita-sonora · HTTP 200"
  else
    esito FAIL "Sezione Identità sonora" "HTTP ${CODICE_IS}"
  fi
  if http_get "$SERVER_URL/api/brand/firma" >"$LAVORO/firma.json" 2>/dev/null; then
    if grep -q "The Art of Being" "$LAVORO/firma.json" 2>/dev/null; then
      esito PASS "Endpoint firma vocale" "GET /api/brand/firma · stato e testo corretti"
    else
      esito WARN "Endpoint firma vocale" "risponde ma senza il payoff atteso"
    fi
  else
    esito FAIL "Endpoint firma vocale" "GET /api/brand/firma"
  fi
  if http_get "$SERVER_URL/api/brand/palette" | grep -q 'blu_kora' 2>/dev/null; then
    esito PASS "Palette KORA" "GET /api/brand/palette"
  else
    esito WARN "Palette KORA" "GET /api/brand/palette non conforme"
  fi
  if [ "$(conta_file "$DATI/brand/sonic_signature")" -gt 0 ]; then
    esito PASS "Firma sonora approvata disponibile" "riusata, non rigenerata"
  else
    esito WARN "Nessuna firma sonora approvata" "il Teaser resta provvisorio finché non approvi una voce"
  fi
else
  esito WARN "Identità sonora non verificata" "server non attivo"
fi

# --------------------- importatore JSON su un'istanza separata (dati temporanei)
importa_json_prova() {
  local json_prova="$CARTELLA/docs/KORA_Teaser_01_Il_Vento_v2.json" dati_prova="" porta_prova p atteso risposta
  [ -f "$json_prova" ] || json_prova="$(ls "$CARTELLA"/docs/KORA_Teaser_*.json 2>/dev/null | head -1)"
  [ -f "$json_prova" ] || { ko "nessun JSON di esempio nel pacchetto"; return 1; }
  [ -x "$PYV" ] || { ko "ambiente Python assente"; return 1; }

  dati_prova="$LAVORO/dati_prova"
  mkdir -p "$dati_prova" || return 1

  # porta libera: si controlla rispondendo, non con lsof (che su alcuni Mac manca)
  for p in 8917 8918 8919 8920; do
    if ! curl -fsS --max-time 2 "http://127.0.0.1:${p}/api/health" >/dev/null 2>&1; then
      porta_prova="$p"; break
    fi
  done
  [ -n "$porta_prova" ] || { ko "nessuna porta libera per l'istanza di prova"; return 1; }

  # istanza usa-e-getta: dati in una cartella temporanea, nessun contatto con i tuoi
  ( cd "$CARTELLA" || exit 1
    KORA_DATA_DIR="$dati_prova" KORA_DB_PATH="$dati_prova/prova.db" \
      exec "$PYV" -m kora_studio serve --host 127.0.0.1 --port "$porta_prova" ) \
      >"$LAVORO/prova.log" 2>&1 &
  PROVA_PID=$!

  atteso=0
  while [ "$atteso" -lt 60 ]; do
    curl -fsS --max-time 2 "http://127.0.0.1:${porta_prova}/api/health" >/dev/null 2>&1 && break
    sleep 1; atteso=$((atteso + 1))
  done
  if ! curl -fsS --max-time 3 "http://127.0.0.1:${porta_prova}/api/health" >/dev/null 2>&1; then
    ko "istanza di prova non avviata"
    tail -5 "$LAVORO/prova.log" 2>/dev/null | sed 's/^/       /'
    chiudi_istanza_prova "$porta_prova"
    return 1
  fi

  risposta="$(curl -s --max-time 25 -X POST "http://127.0.0.1:${porta_prova}/api/reel/importa" \
      -H 'Content-Type: application/json' --data-binary @"$json_prova" 2>/dev/null)"
  chiudi_istanza_prova "$porta_prova"
  rm -rf "$dati_prova"

  [ -n "$risposta" ] || { ko "l'importatore non ha risposto"; return 1; }
  printf '%s' "$risposta" >"$LAVORO/import.json"
  IMPORTOK="$("$PYV" - "$LAVORO/import.json" <<'PY' 2>/dev/null
import json, sys
try:
    dati = json.load(open(sys.argv[1]))
    print("ok" if dati.get("ok") else "ko")
    print(dati.get("scene", ""))
    print(dati.get("progetto", ""))
except Exception:
    print("ko")
    print("")
    print("")
PY
)"
  if [ "$(printf '%s' "$IMPORTOK" | head -1)" = "ok" ]; then
    SCENE_IMPORT="$(printf '%s' "$IMPORTOK" | sed -n 2p)"
    PROGETTO_PROVA="$(printf '%s' "$IMPORTOK" | sed -n 3p)"
    ok "import OK · ${SCENE_IMPORT:-?} scene · progetto di prova ${PROGETTO_PROVA:-temporaneo}"
    return 0
  fi
  ko "risposta inattesa: $(head -c 200 "$LAVORO/import.json")"
  return 1
}

chiudi_istanza_prova() { # porta
  local porta="$1" q atteso=0
  [ -n "${PROVA_PID:-}" ] && kill "$PROVA_PID" 2>/dev/null
  while [ "$atteso" -lt 10 ]; do
    curl -fsS --max-time 2 "http://127.0.0.1:${porta}/api/health" >/dev/null 2>&1 || return 0
    sleep 0.5; atteso=$((atteso + 1))
  done
  # rete di sicurezza: nessun processo di prova deve restare in ascolto
  for q in $(pgrep -f "kora_studio serve --host 127.0.0.1 --port ${porta}$" 2>/dev/null); do
    [ "$q" = "$$" ] || kill -TERM "$q" 2>/dev/null
  done
  sleep 1
  for q in $(pgrep -f "kora_studio serve --host 127.0.0.1 --port ${porta}$" 2>/dev/null); do
    [ "$q" = "$$" ] || kill -KILL "$q" 2>/dev/null
  done
  return 0
}

if importa_json_prova; then
  esito PASS "Importatore JSON funzionante" "kora-reel/2 · ${SCENE_IMPORT:-?} scene · dati temporanei"
else
  esito FAIL "Importatore JSON"
fi

# ============================================== 20. browser e riepilogo finale
titolo "20/20" "Apertura nel browser"
if [ "$SERVER_ATTIVO" = "1" ] && [ "$BROWSER" -eq 1 ]; then
  if command -v open >/dev/null 2>&1; then
    if open "$SERVER_URL" 2>/dev/null; then ok "aperto ${SERVER_URL}"; else warn "apri a mano ${SERVER_URL}"; fi
  else
    warn "comando open assente: apri ${SERVER_URL} a mano"
  fi
elif [ "$SERVER_ATTIVO" = "1" ]; then
  info "apertura disattivata (--no-browser): ${SERVER_URL}"
else
  warn "server non attivo: apri ${SERVER_URL} dopo l'avvio"
fi

echo
echo "======================================================"
echo "  RIEPILOGO — KORA STUDIO LIGHT ${VERSIONE}"
echo "======================================================"
printf '  PASS: %s   FAIL: %s   WARN: %s\n\n' "$PASS" "$FAIL" "$ATTENZIONE"
awk -F'\t' '{printf "  %-4s  %s%s\n", $1, $2, ($3 != "" ? "  — " $3 : "")}' "$ESITI"
echo
echo "  Installazione: $CARTELLA"
echo "  Versione:      $(versione_in "$CARTELLA")"
[ -n "$BACKUP_DIR" ] && echo "  Backup:        $BACKUP_DIR/MANIFEST.txt"
echo "  Applicazione:  $SERVER_URL"
echo
if [ "$FAIL" -eq 0 ]; then
  echo "  Esito: aggiornamento riuscito. I tuoi dati non sono stati toccati."
  [ -n "$BACKUP_DIR" ] && echo "  Per tornare indietro:  bash \"$CARTELLA/aggiorna_kora.sh\" --rollback"
  exit 0
fi
echo "  Esito: aggiornamento applicato, ${FAIL} controlli da sistemare (vedi FAIL sopra)."
echo "  I tuoi dati non sono stati toccati."
[ -n "$BACKUP_DIR" ] && echo "  Per tornare indietro:  bash \"$CARTELLA/aggiorna_kora.sh\" --rollback"
exit 1
