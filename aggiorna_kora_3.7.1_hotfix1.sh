#!/usr/bin/env bash
# =============================================================================
# KORA STUDIO LIGHT 3.7.1-hotfix.1 — correzione della voce Cartesia (macOS)
#
# Cosa corregge
#   /identita-sonora diceva «nessun Voice ID Cartesia configurato per il profilo
#   brando» mentre /motori mostrava la voce del profilo. Due difetti distinti:
#     · la firma sonora leggeva le preferenze con una funzione inesistente e
#       l'errore veniva inghiottito: il Voice ID risultava sempre vuoto;
#     · la pulizia del testo spezzava i tag SSML: <break time="0.6s"/> arrivava
#       a Cartesia malformato.
#
# Cosa fa questo script, in ordine, senza chiedere nulla e senza cancellare dati
#   1-3   trova l'installazione, legge la versione, dice cosa va aggiornato
#   4     fotografia dei dati dell'utente (database, Media Vault, configurazioni)
#   5     chiude i processi KORA di questa installazione (TERM, poi KILL)
#   6     backup verificato dei soli file che vengono sostituiti
#   7     scarica gli 11 file corretti e confronta lo SHA-256 di ciascuno
#   8     sostituisce quei file, uno per uno, in modo atomico
#   9     controlli offline: tag conservati, voce unica, payload documentato
#   10    test di regressione offline (senza rete, senza chiamate a pagamento)
#   11    integrità dei dati: stessi conteggi, stesse configurazioni
#   12    riavvia KORA e verifica che il backend risponda col codice nuovo
#   13    riepilogo PASS/FAIL e cosa fare adesso
#
# Cosa NON fa
#   · nessuna chiamata Cartesia: nessuna sintesi, nessun costo (lo script non
#     chiede mai una voce; le verifiche sono offline);
#   · non tocca kora_data, il database, il Media Vault, i progetti, i Brand
#     Profile, i loghi, i preset, i profili vocali, la chiave API;
#   · non usa sudo e non modifica le impostazioni di sicurezza di macOS;
#   · nessuna credenziale viene stampata o scritta in chiaro.
#
# Uso
#   bash aggiorna_kora_3.7.1_hotfix1.sh
#   bash aggiorna_kora_3.7.1_hotfix1.sh --solo-verifica     # nessuna modifica
#   bash aggiorna_kora_3.7.1_hotfix1.sh --no-avvio
#   bash aggiorna_kora_3.7.1_hotfix1.sh --no-browser
#   bash aggiorna_kora_3.7.1_hotfix1.sh --cartella "$HOME/Documents/Kora Studio Light"
#   bash aggiorna_kora_3.7.1_hotfix1.sh --porta 8020
#   bash aggiorna_kora_3.7.1_hotfix1.sh --da-cartella ~/Scrivania/OpenMontage
#   bash aggiorna_kora_3.7.1_hotfix1.sh --rollback          # torna com'era prima
#   bash aggiorna_kora_3.7.1_hotfix1.sh --rollback DIR
# =============================================================================
set -uo pipefail

VERSIONE="3.7.1-hotfix.1"
COMMIT="8ce4306d39f2269fa2c35a1dae82d26c685f7e0a"
SORGENTE_API="https://api.github.com/repos/profdepaolis/OpenMontage/contents"
PORTA="${KORA_PORT:-8020}"
SERVER_URL="http://127.0.0.1:${PORTA}"
STAMP="$(date +%Y%m%d-%H%M%S)"

# percorso|sha256 — ogni file viene verificato prima e dopo la copia
FILE_ATTESI_ELENCO='kora_studio/agents/cartesia_client.py|5b2274149cb34bf0c0f77bc5250e3b4d3a816c5cc74f82d0bcd1bfb31235f446
kora_studio/agents/cartesia_tts.py|4c169f873b8604744b9d618d67d9490a91d1369ae82c74ad0b1ff7bb77f88bf9
kora_studio/agents/production_json.py|c4040b1460816d21ec79fe8c6d50ab331548a1f4c63309bef702b7534eabba8e
kora_studio/agents/sonic_signature.py|dc07e49c3b91c9d05a8f49dabed3fa79247f751245bfb80014eb81c63356618c
kora_studio/agents/voiceover_auto.py|16643de44c55bcdc3328ca3127f902741f9652beb646af42d5df8b70e0914670
kora_studio/api/app.py|b51c13b63b9565bf3bf0ef897960855b5d4efe4cece89d2d487a2f4f3d8620c1
kora_studio/frontend/static/identita_sonora.html|bde2ff09fa218d135d2d8e2fd4d9e7669a758613e36848954da25ae7810c8f0d
tests/kora_studio/test_cartesia_tts.py|7e5500baac24600cbb3ee56aa0bd6ed6f45686e4670c87ddbd17d0cfa446f5c7
tests/kora_studio/test_v370_cartesia_adapter.py|8ea3ec4deaf7573689b8360d6cb052d2c89016e34fde3e4c7d5c1f6f74925990
tests/kora_studio/test_v371_contrast_signature.py|d8ad6cbd48014e9957757eff5b4c56b6db731d4b9d9562acf28698e221a5f57d
tests/kora_studio/test_v371_hotfix1_voce_cartesia.py|0a5041e1de09827ed36306fd52cac93f2c48941ea78cfcfdba8fa325410143db'

LAVORO="$(mktemp -d "${TMPDIR:-/tmp}/kora_hotfix1.XXXXXX")"
ESITI="$LAVORO/esiti.txt"
: >"$ESITI"
PASS=0
FAIL=0
ATTENZIONE=0
CARTELLA=""
DATI=""
SORGENTE_LOCALE=""
SOLO_VERIFICA=0
AVVIA=1
BROWSER=1
ROLLBACK=0
ROLLBACK_ARG=""
BACKUP_DIR=""
DA_FARE=0
GIA_FATTI=0
APPLICATI=""
PYV=""
PY_OK="/usr/bin/true"
SERVER_ATTIVO=0
PRIMA_RIGHE_PROGETTI=0
PRIMA_RIGHE_ASSET=0
PRIMA_ENV_MD5=""
PRIMA_MOTORI_MD5=""
PRIMA_FIRMA=0
PRIMA_VOCE_BRANDO=""

# --------------------------------------------------------------------- output
ok()    { printf '  OK    %s\n' "$*"; }
warn()  { printf '  ..    %s\n' "$*"; }
ko()    { printf '  KO    %s\n' "$*"; }
info()  { printf '  ·     %s\n' "$*"; }
titolo() { printf '\n[%s] %s\n' "$1" "$2"; }

pulizia() { [ -n "${LAVORO:-}" ] && [ -d "$LAVORO" ] && rm -rf "$LAVORO"; }
trap pulizia EXIT

esito() { # stato etichetta [dettaglio]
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
    --cartella=*)    CARTELLA="${1#--cartella=}"; shift ;;
    --cartella)      CARTELLA="${2:-}"; shift 2 ;;
    --porta=*)       PORTA="${1#--porta=}"; shift ;;
    --porta)         PORTA="${2:-$PORTA}"; shift 2 ;;
    --da-cartella=*) SORGENTE_LOCALE="${1#--da-cartella=}"; shift ;;
    --da-cartella)   SORGENTE_LOCALE="${2:-}"; shift 2 ;;
    --solo-verifica) SOLO_VERIFICA=1; shift ;;
    --no-avvio)      AVVIA=0; shift ;;
    --no-browser)    BROWSER=0; shift ;;
    --rollback)      ROLLBACK=1; shift
                     if [ $# -gt 0 ] && [ "${1#--}" = "$1" ]; then ROLLBACK_ARG="$1"; shift; fi ;;
    -h|--help)       sed -n '2,52p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Argomento non riconosciuto: $1 (usa --help)" >&2; exit 2 ;;
  esac
done
SERVER_URL="http://127.0.0.1:${PORTA}"

echo "======================================================"
echo "  KORA STUDIO LIGHT ${VERSIONE} · hotfix voce Cartesia"
echo "  si aggiorna il codice · i dati dell'utente restano"
echo "======================================================"
[ "$(uname -s)" = "Darwin" ] || warn "script pensato per macOS ($(uname -s) rilevato): proseguo con cautela"

# ------------------------------------------------------------- utilità comuni
sha256file() {
  if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" 2>/dev/null | awk '{print $1}'
  elif command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" 2>/dev/null | awk '{print $1}'
  else printf ''; fi
}
md5file() {
  if command -v md5 >/dev/null 2>&1; then md5 -q "$1" 2>/dev/null
  elif command -v md5sum >/dev/null 2>&1; then md5sum "$1" 2>/dev/null | awk '{print $1}'
  else printf ''; fi
}
conta_file() { find "$1" -type f 2>/dev/null | wc -l | tr -d ' '; }
spazio_libero_mb() { df -k "$1" 2>/dev/null | awk 'NR==2{print int($4/1024)}'; }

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

versione_in() { sed -n 's/.*version="\([0-9][0-9.]*\)".*/\1/p' "$1/kora_studio/api/app.py" 2>/dev/null | head -1; }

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
  if [ -n "$pids" ]; then
    warn "chiusura ordinata non sufficiente: SIGKILL ai residui"
    for pid in $pids; do kill -KILL "$pid" 2>/dev/null; done
    sleep 1
  fi
  [ -z "$(processi_kora)" ] && ok "processi KORA chiusi" || ko "restano processi attivi"
}

attendi_server() {
  local atteso=0
  while [ "$atteso" -lt "$1" ]; do
    curl -fsS --max-time 3 "$SERVER_URL/api/health" >/dev/null 2>&1 && return 0
    sleep 1; atteso=$((atteso + 1))
  done
  return 1
}

avvia_kora() {
  [ "$AVVIA" -eq 0 ] && { warn "--no-avvio: KORA non viene avviato"; return 1; }
  if [ -n "$(porta_pid)" ] && curl -fsS --max-time 3 "$SERVER_URL/api/health" >/dev/null 2>&1; then
    ok "KORA è già in ascolto su ${SERVER_URL}"; return 0
  fi
  [ -f "$CARTELLA/start.sh" ] || { ko "start.sh non trovato in $CARTELLA"; return 1; }
  mkdir -p "$DATI/logs"
  ( cd "$CARTELLA" && KORA_PORT="$PORTA" nohup bash start.sh >"$DATI/logs/server_hotfix1.log" 2>&1 & )
  info "attendo che il backend risponda…"
  if attendi_server 90; then
    ok "backend attivo: ${SERVER_URL}"
    return 0
  fi
  ko "il backend non risponde dopo 90 s"
  tail -12 "$DATI/logs/server_hotfix1.log" 2>/dev/null | sed 's/^/        /'
  return 1
}

json_leggi() { # url  chiave.punto  -> valore (stringa vuota se assente)
  "$PY_OK" - "$1" "${2:-}" <<'PY' 2>/dev/null || printf ''
import json, sys, urllib.request
url, chiave = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "")
try:
    with urllib.request.urlopen(url, timeout=8) as risposta:
        dati = json.loads(risposta.read().decode("utf-8", "replace"))
except Exception:
    print("")
    raise SystemExit(0)
for pezzo in [p for p in chiave.split(".") if p]:
    if isinstance(dati, dict):
        dati = dati.get(pezzo)
    elif isinstance(dati, list) and pezzo.isdigit():
        dati = dati[int(pezzo)] if int(pezzo) < len(dati) else None
    else:
        dati = None
print("" if dati is None else (json.dumps(dati) if isinstance(dati, (dict, list)) else dati))
PY
}

stato_http() { curl -s -o /dev/null -w '%{http_code}' --max-time 8 "$1" 2>/dev/null || printf '000'; }

# ================================================================ 1. cartella
titolo "1/13" "Installazione esistente"
CARTELLA_INDICATA="$CARTELLA"
[ -z "$CARTELLA" ] && CARTELLA="$(trova_installazione)"
if [ -n "$CARTELLA" ] && [ -f "$CARTELLA/kora_studio/api/app.py" ]; then
  CARTELLA="$(cd "$CARTELLA" && pwd)"
  ok "installazione: $CARTELLA"
else
  if [ -n "$CARTELLA_INDICATA" ]; then
    ko "nella cartella indicata non c'è KORA: $CARTELLA_INDICATA"
    echo "        Serve una cartella che contenga kora_studio/api/app.py."
  else
    ko "nessuna installazione KORA trovata (cercata in ~/Documents, ~/Documenti, Desktop, /Applications)"
    echo "        Indicala a mano:  bash $0 --cartella \"\$HOME/Documents/Kora Studio Light\""
  fi
  exit 1
fi
DATI="$CARTELLA/kora_data"

if [ -x "$CARTELLA/.venv/bin/python" ]; then
  PYV="$CARTELLA/.venv/bin/python"; PY_OK="$PYV"
elif command -v python3 >/dev/null 2>&1; then
  PYV="$(command -v python3)"; PY_OK="$PYV"
else
  ko "python3 non trovato: impossibile verificare l'installazione"
  exit 1
fi
info "python: $("$PYV" -c 'import sys; print(sys.version.split()[0])' 2>/dev/null || echo "sconosciuto")"
[ -d "$DATI" ] && ok "dati utente: $DATI" || warn "kora_data non trovata: verrà creata dall'applicazione"
LIBERO="$(spazio_libero_mb "$CARTELLA")"
[ -n "$LIBERO" ] && [ "$LIBERO" -lt 50 ] && warn "spazio libero basso: ${LIBERO} MB" || true

# ================================================================== 2. versione
titolo "2/13" "Versione e stato del codice"
VECCHIA_VERSIONE="$(versione_in "$CARTELLA")"
[ -n "$VECCHIA_VERSIONE" ] && ok "versione del codice: ${VECCHIA_VERSIONE}" || warn "versione non leggibile in api/app.py"
[ -f "$DATI/installed_version.txt" ] && info "versione registrata: $(tr -d '[:space:]' <"$DATI/installed_version.txt")"
if [ "$VECCHIA_VERSIONE" != "3.7.1" ]; then
  warn "l'hotfix è pensato per la 3.7.1 (trovata: ${VECCHIA_VERSIONE:-sconosciuta})"
fi

# ============================================== 3. cosa va aggiornato, file per file
titolo "3/13" "File da aggiornare"
while IFS='|' read -r percorso atteso; do
  [ -n "$percorso" ] || continue
  attuale="$(sha256file "$CARTELLA/$percorso")"
  if [ ! -f "$CARTELLA/$percorso" ]; then
    if [ "${percorso#tests/}" != "$percorso" ]; then
      info "assente (facoltativo): $percorso"
      GIA_FATTI=$((GIA_FATTI + 1))
    else
      ko "assente: $percorso"; DA_FARE=$((DA_FARE + 1)); FAIL=$((FAIL + 1))
      printf 'FAIL\tFile presente\t%s\n' "$percorso" >>"$ESITI"
    fi
  elif [ "$attuale" = "$atteso" ]; then
    info "già corretto: $percorso"; GIA_FATTI=$((GIA_FATTI + 1))
  else
    info "da aggiornare: $percorso"; DA_FARE=$((DA_FARE + 1))
  fi
done <<<"$FILE_ATTESI_ELENCO"
if [ "$DA_FARE" -eq 0 ]; then
  ok "nessun file da sostituire: l'hotfix risulta già applicato"
  [ "$SOLO_VERIFICA" -eq 0 ] && { warn "eseguo solo le verifiche (nessuna modifica)"; SOLO_VERIFICA=1; }
else
  ok "${DA_FARE} file da sostituire, ${GIA_FATTI} già a posto"
fi

# ------------------------------------------------------------------- rollback
rollback_hotfix() { # dir_backup
  local dir="$1" percorso atteso attuale esito_rb=0 sep
  sep="$(printf '\t')"
  if [ -z "$dir" ] || [ ! -d "$dir" ]; then
    ko "backup non trovato: ${dir:-nessun percorso}"
    return 1
  fi
  [ -f "$dir/manifest.tsv" ] || { ko "manifest.tsv assente in $dir"; return 1; }
  info "backup usato: $dir"
  ferma_processi >/dev/null 2>&1 || true
  while IFS="$sep" read -r percorso atteso; do
    [ -n "$percorso" ] || continue
    [ -f "$dir/files/$percorso" ] || { warn "manca nel backup: $percorso"; continue; }
    mkdir -p "$(dirname "$CARTELLA/$percorso")"
    cp -p "$dir/files/$percorso" "$CARTELLA/$percorso.tmp" 2>/dev/null &&
      mv -f "$CARTELLA/$percorso.tmp" "$CARTELLA/$percorso" || { ko "ripristino fallito: $percorso"; esito_rb=1; continue; }
    attuale="$(sha256file "$CARTELLA/$percorso")"
    [ "$attuale" = "$atteso" ] && info "ripristinato: $percorso" || { ko "hash diverso dopo il ripristino: $percorso"; esito_rb=1; }
  done <"$dir/manifest.tsv"
  return "$esito_rb"
}

if [ "$ROLLBACK" -eq 1 ]; then
  titolo "RO" "Ripristino dell'installazione precedente"
  if [ -z "$ROLLBACK_ARG" ]; then
    ROLLBACK_ARG="$(ls -1dt "$DATI"/backups/hotfix-3.7.1.1-* 2>/dev/null | head -1)"
  fi
  if rollback_hotfix "$ROLLBACK_ARG"; then
    esito PASS "Codice precedente ripristinato" "$ROLLBACK_ARG"
    avvia_kora && esito PASS "Backend riavviato" "$SERVER_URL" || esito WARN "Backend non riavviato"
  else
    esito FAIL "Ripristino non completato" "i dati utente non sono stati toccati"
  fi
  printf '\n  Riepilogo: %d PASS · %d FAIL · %d WARN\n' "$PASS" "$FAIL" "$ATTENZIONE"
  [ "$FAIL" -eq 0 ] && exit 0 || exit 1
fi

# ------------------------------------------------------------ 4. dati: fotografia
titolo "4/13" "Fotografia dei dati dell'utente (prima)"
DB="$DATI/kora_studio.db"
PRIMA_RIGHE_PROGETTI="$("$PYV" - "$DB" <<'PY' 2>/dev/null || printf '0'
import sqlite3, sys
try:
    conn = sqlite3.connect("file:%s?mode=ro" % sys.argv[1], uri=True)
    print(conn.execute("SELECT count(*) FROM projects").fetchone()[0])
except Exception:
    print(0)
PY
)"
PRIMA_RIGHE_ASSET="$("$PYV" - "$DB" <<'PY' 2>/dev/null || printf '0'
import sqlite3, sys
try:
    conn = sqlite3.connect("file:%s?mode=ro" % sys.argv[1], uri=True)
    print(conn.execute("SELECT count(*) FROM media_assets").fetchone()[0])
except Exception:
    print(0)
PY
)"
PRIMA_ENV_MD5="$( [ -f "$CARTELLA/.env" ] && md5file "$CARTELLA/.env" || printf 'assente')"
PRIMA_MOTORI_MD5="$( [ -f "$DATI/settings/motori.json" ] && md5file "$DATI/settings/motori.json" || printf 'assente')"
PRIMA_FIRMA="$( [ -f "$DATI/brand/sonic_signature/meta.json" ] && printf '1' || printf '0')"
PRIMA_VOCE_BRANDO="$("$PYV" - "$DATI/settings/motori.json" <<'PY' 2>/dev/null || printf ''
import json, sys
try:
    dati = json.load(open(sys.argv[1], "r", encoding="utf-8"))
    print(((dati.get("voce") or {}).get("cartesia") or {}).get("voci", {}).get("brando", ""))
except Exception:
    print("")
PY
)"
ok "progetti: ${PRIMA_RIGHE_PROGETTI} · asset: ${PRIMA_RIGHE_ASSET} · firma in libreria: $([ "$PRIMA_FIRMA" = "1" ] && echo sì || echo no)"
info "voce Cartesia di brando in Motori: ${PRIMA_VOCE_BRANDO:-non configurata}"

if [ "$SOLO_VERIFICA" -eq 1 ]; then
  titolo "5/13" "--solo-verifica: nessun file viene modificato"
else

# --------------------------------------------------------------- 5. processi
titolo "5/13" "Chiusura controllata dei processi"
ferma_processi

# ----------------------------------------------------------------- 6. backup
titolo "6/13" "Backup dei file che verranno sostituiti"
BACKUP_DIR="$DATI/backups/hotfix-3.7.1.1-$STAMP"
if mkdir -p "$BACKUP_DIR/files" 2>/dev/null; then
  : >"$BACKUP_DIR/manifest.tsv"
  backup_ok=1
  while IFS='|' read -r percorso atteso; do
    [ -n "$percorso" ] || continue
    [ -f "$CARTELLA/$percorso" ] || continue
    mkdir -p "$BACKUP_DIR/files/$(dirname "$percorso")"
    if cp -p "$CARTELLA/$percorso" "$BACKUP_DIR/files/$percorso" 2>/dev/null; then
      prima="$(sha256file "$CARTELLA/$percorso")"
      dopo="$(sha256file "$BACKUP_DIR/files/$percorso")"
      if [ -n "$prima" ] && [ "$prima" = "$dopo" ]; then
        printf '%s\t%s\n' "$percorso" "$prima" >>"$BACKUP_DIR/manifest.tsv"
      else
        ko "copia non verificata: $percorso"; backup_ok=0
      fi
    else
      ko "copia fallita: $percorso"; backup_ok=0
    fi
  done <<<"$FILE_ATTESI_ELENCO"
  printf 'versione_prima=%s\nhotfix=%s\ncommit=%s\ndata=%s\n' \
    "${VECCHIA_VERSIONE:-sconosciuta}" "$VERSIONE" "$COMMIT" "$(date '+%Y-%m-%d %H:%M:%S')" \
    >"$BACKUP_DIR/info.txt"
  if [ "$backup_ok" -eq 1 ]; then
    esito PASS "Backup verificato" "$BACKUP_DIR ($(wc -l <"$BACKUP_DIR/manifest.tsv" | tr -d ' ') file)"
  else
    esito FAIL "Backup non verificato" "nessun file è stato modificato"
    echo "        Per sicurezza mi fermo qui: l'installazione è intatta."
    avvia_kora >/dev/null 2>&1 || true
    printf '\n  Riepilogo: %d PASS · %d FAIL · %d WARN\n' "$PASS" "$FAIL" "$ATTENZIONE"
    exit 1
  fi
else
  esito FAIL "Cartella di backup non creabile" "$BACKUP_DIR"
  echo "        Per sicurezza mi fermo qui: nessun file è stato modificato."
  exit 1
fi

# ---------------------------------------------------------------- 7. scarica
titolo "7/13" "Download e verifica dei file corretti"
mkdir -p "$LAVORO/nuovi"
scarica_ok=1
while IFS='|' read -r percorso atteso; do
  [ -n "$percorso" ] || continue
  destinazione="$LAVORO/nuovi/$percorso"
  mkdir -p "$(dirname "$destinazione")"
  if [ -n "$SORGENTE_LOCALE" ]; then
    cp "$SORGENTE_LOCALE/$percorso" "$destinazione" 2>/dev/null || { ko "assente in $SORGENTE_LOCALE: $percorso"; scarica_ok=0; continue; }
  else
    curl -fsSL --max-time 45 \
      -H "Accept: application/vnd.github.raw" \
      -H "User-Agent: KORA-hotfix-3.7.1.1" \
      "$SORGENTE_API/$percorso?ref=$COMMIT" -o "$destinazione" 2>/dev/null \
      || { ko "download non riuscito: $percorso"; scarica_ok=0; continue; }
  fi
  ottenuto="$(sha256file "$destinazione")"
  if [ -n "$ottenuto" ] && [ "$ottenuto" = "$atteso" ]; then
    info "verificato: $percorso"
  else
    ko "SHA-256 diverso da quello atteso: $percorso"; scarica_ok=0
  fi
done <<<"$FILE_ATTESI_ELENCO"

if [ "$scarica_ok" -ne 1 ]; then
  esito FAIL "File non scaricati o non corrispondenti" "nessun file è stato modificato"
  echo "        L'installazione è intatta. Controlla la connessione e rilancia lo script;"
  echo "        se il download resta bloccato, scarica il repository e usa --da-cartella."
  avvia_kora >/dev/null 2>&1 || true
  printf '\n  Riepilogo: %d PASS · %d FAIL · %d WARN\n' "$PASS" "$FAIL" "$ATTENZIONE"
  exit 1
fi
esito PASS "File scaricati e verificati" "$(printf '%s' "$FILE_ATTESI_ELENCO" | grep -c '|') file"

# ------------------------------------------------------------------ 8. applica
titolo "8/13" "Sostituzione dei file (uno per uno, in modo atomico)"
applica_ok=1
while IFS='|' read -r percorso atteso; do
  [ -n "$percorso" ] || continue
  sorgente="$LAVORO/nuovi/$percorso"
  destinazione="$CARTELLA/$percorso"
  [ -f "$sorgente" ] || continue
  if [ -f "$destinazione" ] && [ "$(sha256file "$destinazione")" = "$atteso" ]; then
    info "già corretto: $percorso"
    continue
  fi
  mkdir -p "$(dirname "$destinazione")"
  if cp "$sorgente" "$destinazione.hotfix.tmp" 2>/dev/null && mv -f "$destinazione.hotfix.tmp" "$destinazione"; then
    if [ "$(sha256file "$destinazione")" = "$atteso" ]; then
      APPLICATI="$APPLICATI $percorso"
    else
      ko "hash diverso dopo la copia: $percorso"; applica_ok=0
    fi
  else
    ko "sostituzione non riuscita: $percorso"; applica_ok=0
    rm -f "$destinazione.hotfix.tmp" 2>/dev/null
  fi
done <<<"$FILE_ATTESI_ELENCO"

if [ "$applica_ok" -ne 1 ]; then
  esito FAIL "Sostituzione parziale" "ripristino i file dal backup"
  rollback_hotfix "$BACKUP_DIR" >/dev/null 2>&1 || true
  avvia_kora >/dev/null 2>&1 || true
  printf '\n  Riepilogo: %d PASS · %d FAIL · %d WARN\n' "$PASS" "$FAIL" "$ATTENZIONE"
  exit 1
fi
esito PASS "File sostituiti" "$(echo "$APPLICATI" | wc -w | tr -d ' ') file aggiornati"
{ printf '%s  %s  commit %s  backup %s\n' "$VERSIONE" "$(date '+%Y-%m-%d %H:%M:%S')" \
    "$(printf '%s' "$COMMIT" | cut -c1-9)" "$(basename "$BACKUP_DIR")"; } \
  >>"$DATI/hotfix_applicati.txt" 2>/dev/null || true
fi

# ------------------------------------------------------ 9. controlli offline
titolo "9/13" "Controlli offline sul codice installato"
"$PYV" - "$CARTELLA" <<'PY' >"$LAVORO/controlli.tsv" 2>"$LAVORO/controlli.err"
import sys

cartella = sys.argv[1]
sys.path.insert(0, cartella)

def riga(stato, etichetta, dettaglio=""):
    print("%s\t%s\t%s" % (stato, etichetta, dettaglio.replace("\t", " ")[:180]))

try:
    from kora_studio.agents import cartesia_client, cartesia_tts, production_json, sonic_signature
except Exception as errore:
    riga("FAIL", "Moduli importabili", "import: %r" % (errore,))
    raise SystemExit(0)
riga("PASS", "Moduli importabili", "cartesia_client, cartesia_tts, sonic_signature, production_json")

# 1. i tag documentati arrivano intatti
try:
    prova = cartesia_client.prepara_testo('KORA. <break time="0.6s"/> The Art of Being.', velocita=0.98)
    testo = prova["testo"]
    if '<break time="0.6s"/>' in testo:
        riga("PASS", "Tag <break> conservato", testo)
    else:
        riga("FAIL", "Tag <break> conservato", "risultato: %r" % (testo,))
    if testo.startswith('<speed ratio="0.98"/>'):
        riga("PASS", "Velocità come tag documentato", testo[:40])
    else:
        riga("FAIL", "Velocità come tag documentato", testo[:60])
except Exception as errore:
    riga("FAIL", "Pulizia del testo", repr(errore))

# 2. una sola voce per profilo
voce = ""
try:
    voce = cartesia_tts.voce_per_profilo("brando")
    firma = sonic_signature._voce_per_profilo("brando")
    produzione = production_json._voice_id_profilo("brando")
    if voce and voce == firma == produzione:
        riga("PASS", "Voce unica per profilo", "brando → %s" % voce)
    else:
        riga("FAIL", "Voce unica per profilo", "motori=%r firma=%r json=%r" % (voce, firma, produzione))
    risoluzione = cartesia_tts.risolvi_voce("brando")
    riga("PASS", "Origine della voce dichiarata", "%s · %s" % (risoluzione.get("origine"), risoluzione.get("motivo")))
    stato = sonic_signature.stato()
    if (stato.get("risoluzione") or {}).get("voice_id"):
        riga("PASS", "Stato firma con risoluzione", "profilo %s" % stato["risoluzione"].get("profilo"))
    else:
        riga("FAIL", "Stato firma con risoluzione", "campo assente")
except Exception as errore:
    riga("FAIL", "Risoluzione della voce", repr(errore))

# 3. payload e intestazioni secondo il contratto
try:
    client = cartesia_client.CartesiaClient(
        cartesia_client.CartesiaSettings(api_key="sk_car_controllo_offline", model=cartesia_tts.modello())
    )
    payload = client.payload("KORA. The Art of Being.", voice_id=voce or "uuid", speed=0.98)
    intestazioni = client.intestazioni()
    if "generation_config" not in payload and payload["voice"]["mode"] == "id":
        riga("PASS", "Payload senza campi di versione incerti", "model_id=%s" % payload["model_id"])
    else:
        riga("FAIL", "Payload senza campi di versione incerti", str(sorted(payload)))
    if intestazioni.get("Authorization", "").startswith("Bearer ") and intestazioni.get("Cartesia-Version"):
        riga("PASS", "Intestazioni Cartesia", "versione %s" % intestazioni["Cartesia-Version"])
    else:
        riga("FAIL", "Intestazioni Cartesia", "mancano Authorization o versione")
except Exception as errore:
    riga("FAIL", "Contratto HTTP Cartesia", repr(errore))

# 4. la pagina ha il lettore e i pulsanti prudenti
try:
    from pathlib import Path

    pagina = (Path(cartella) / "kora_studio/frontend/static/identita_sonora.html").read_text("utf-8")
    if '<audio id="lettore"' in pagina and 'id="ascolta" disabled' in pagina:
        riga("PASS", "Pagina Identità sonora", "lettore integrato, pulsanti spenti senza asset")
    else:
        riga("FAIL", "Pagina Identità sonora", "lettore o pulsanti non aggiornati")
except Exception as errore:
    riga("FAIL", "Pagina Identità sonora", repr(errore))
PY
if [ -s "$LAVORO/controlli.tsv" ]; then
  while IFS="$(printf '\t')" read -r stato etichetta dettaglio; do
    esito "$stato" "$etichetta" "$dettaglio"
  done <"$LAVORO/controlli.tsv"
else
  esito FAIL "Controlli offline" "$(head -2 "$LAVORO/controlli.err" 2>/dev/null | tr '\n' ' ')"
fi

# --------------------------------------------------- 10. test di regressione
titolo "10/13" "Test di regressione (offline, nessuna rete)"
if [ -f "$CARTELLA/tests/kora_studio/test_v371_hotfix1_voce_cartesia.py" ] &&
   "$PYV" -c 'import pytest' >/dev/null 2>&1; then
  if ( cd "$CARTELLA" && "$PYV" -m pytest tests/kora_studio/test_v371_hotfix1_voce_cartesia.py -q \
        -p no:cacheprovider >"$LAVORO/pytest.log" 2>&1 ); then
    RIGA="$(grep -E '[0-9]+ passed' "$LAVORO/pytest.log" | tail -1 | sed 's/^ *//')"
    esito PASS "Test dell'hotfix" "${RIGA:-eseguiti}"
  else
    esito FAIL "Test dell'hotfix" "$(grep -E '[0-9]+ (failed|error)' "$LAVORO/pytest.log" | tail -1 | sed 's/^ *//')"
    tail -15 "$LAVORO/pytest.log" | sed 's/^/        /'
  fi
  if ( cd "$CARTELLA" && "$PYV" -m pytest tests/kora_studio/test_cartesia_tts.py tests/kora_studio/test_v370_cartesia_adapter.py \
        tests/kora_studio/test_v371_contrast_signature.py -q -p no:cacheprovider >"$LAVORO/pytest2.log" 2>&1 ); then
    RIGA="$(grep -E '[0-9]+ passed' "$LAVORO/pytest2.log" | tail -1 | sed 's/^ *//')"
    esito PASS "Test esistenti di Cartesia e firma" "${RIGA:-eseguiti}"
  else
    esito WARN "Test esistenti" "$(grep -E '[0-9]+ (failed|error)' "$LAVORO/pytest2.log" | tail -1 | sed 's/^ *//')"
  fi
else
  esito WARN "Test di regressione" "pytest non disponibile: salto i test automatici"
fi

# --------------------------------------------------------- 11. dati: confronto
titolo "11/13" "Integrità dei dati dell'utente (dopo)"
DOPO_RIGHE_PROGETTI="$("$PYV" - "$DB" <<'PY' 2>/dev/null || printf '0'
import sqlite3, sys
try:
    conn = sqlite3.connect("file:%s?mode=ro" % sys.argv[1], uri=True)
    print(conn.execute("SELECT count(*) FROM projects").fetchone()[0])
except Exception:
    print(0)
PY
)"
DOPO_RIGHE_ASSET="$("$PYV" - "$DB" <<'PY' 2>/dev/null || printf '0'
import sqlite3, sys
try:
    conn = sqlite3.connect("file:%s?mode=ro" % sys.argv[1], uri=True)
    print(conn.execute("SELECT count(*) FROM media_assets").fetchone()[0])
except Exception:
    print(0)
PY
)"
DOPO_ENV_MD5="$( [ -f "$CARTELLA/.env" ] && md5file "$CARTELLA/.env" || printf 'assente')"
DOPO_MOTORI_MD5="$( [ -f "$DATI/settings/motori.json" ] && md5file "$DATI/settings/motori.json" || printf 'assente')"
DOPO_FIRMA="$( [ -f "$DATI/brand/sonic_signature/meta.json" ] && printf '1' || printf '0')"
DOPO_VOCE_BRANDO="$("$PYV" - "$DATI/settings/motori.json" <<'PY' 2>/dev/null || printf ''
import json, sys
try:
    dati = json.load(open(sys.argv[1], "r", encoding="utf-8"))
    print(((dati.get("voce") or {}).get("cartesia") or {}).get("voci", {}).get("brando", ""))
except Exception:
    print("")
PY
)"
[ "$DOPO_RIGHE_PROGETTI" = "$PRIMA_RIGHE_PROGETTI" ] && esito PASS "Progetti intatti" "${DOPO_RIGHE_PROGETTI}" \
  || esito FAIL "Progetti cambiati" "prima ${PRIMA_RIGHE_PROGETTI}, dopo ${DOPO_RIGHE_PROGETTI}"
[ "$DOPO_RIGHE_ASSET" = "$PRIMA_RIGHE_ASSET" ] && esito PASS "Media Vault intatto" "${DOPO_RIGHE_ASSET} asset" \
  || esito FAIL "Media Vault cambiato" "prima ${PRIMA_RIGHE_ASSET}, dopo ${DOPO_RIGHE_ASSET}"
[ "$DOPO_ENV_MD5" = "$PRIMA_ENV_MD5" ] && esito PASS ".env intatto" "chiave API non toccata" \
  || esito FAIL ".env cambiato" "prima ${PRIMA_ENV_MD5}, dopo ${DOPO_ENV_MD5}"
[ "$DOPO_MOTORI_MD5" = "$PRIMA_MOTORI_MD5" ] && esito PASS "Preferenze vocali intatte" "motori.json identico" \
  || esito FAIL "Preferenze vocali cambiate" "motori.json diverso"
[ "$DOPO_VOCE_BRANDO" = "$PRIMA_VOCE_BRANDO" ] && esito PASS "Voice ID di Brando conservato" "${DOPO_VOCE_BRANDO:-non configurato}" \
  || esito FAIL "Voice ID di Brando cambiato" "prima ${PRIMA_VOCE_BRANDO}, dopo ${DOPO_VOCE_BRANDO}"
[ "$DOPO_FIRMA" = "$PRIMA_FIRMA" ] && esito PASS "Libreria della firma intatta" "$([ "$DOPO_FIRMA" = "1" ] && echo "asset presente" || echo "nessun asset")" \
  || esito WARN "Libreria della firma cambiata" "verifica manuale"

# --------------------------------------------------------------- 12. avvio
titolo "12/13" "Riavvio e verifiche dal vivo (nessuna sintesi)"
if avvia_kora; then
  esito PASS "Backend avviato" "$SERVER_URL"
  SERVER_ATTIVO=1
  CODICE="$(stato_http "$SERVER_URL/api/brand/firma")"
  [ "$CODICE" = "200" ] && esito PASS "Endpoint /api/brand/firma" "HTTP 200" \
    || esito FAIL "Endpoint /api/brand/firma" "HTTP $CODICE"
  VOCE_API="$(json_leggi "$SERVER_URL/api/brand/firma?profilo=brando" "voce_effettiva")"
  if [ -n "$VOCE_API" ]; then
    if [ -n "$PRIMA_VOCE_BRANDO" ] && [ "$VOCE_API" = "$PRIMA_VOCE_BRANDO" ]; then
      esito PASS "La firma vede la voce di Motori" "brando → ${VOCE_API}"
    else
      esito PASS "La firma dichiara la voce" "brando → ${VOCE_API}"
    fi
  else
    esito FAIL "La firma dichiara la voce" "campo voce_effettiva assente"
  fi
  MOTIVO_API="$(json_leggi "$SERVER_URL/api/brand/firma" "voce_motivo")"
  [ -n "$MOTIVO_API" ] && esito PASS "Motivo della voce dichiarato" "$MOTIVO_API" \
    || esito WARN "Motivo della voce non dichiarato"
  TESTO_API="$(json_leggi "$SERVER_URL/api/brand/firma" "testo_inviato")"
  case "$TESTO_API" in
    *"<break"*|*"KORA."*) esito PASS "Testo inviato leggibile" "$TESTO_API" ;;
    *) esito WARN "Testo inviato non leggibile" "${TESTO_API:-vuoto}" ;;
  esac
  CODICE_AUDIO="$(stato_http "$SERVER_URL/api/brand/firma/audio")"
  case "$CODICE_AUDIO" in
    200) esito PASS "Audio della firma servito" "HTTP 200, lettore pronto" ;;
    404) esito PASS "Audio assente dichiarato" "HTTP 404 con istruzioni, nessuna pagina bianca" ;;
    *)   esito FAIL "Endpoint audio" "HTTP $CODICE_AUDIO" ;;
  esac
  PAGINA="$(curl -fsS --max-time 8 "$SERVER_URL/identita-sonora" 2>/dev/null || printf '')"
  case "$PAGINA" in
    *'id="lettore"'*) esito PASS "Pagina Identità sonora aggiornata" "lettore integrato" ;;
    *) esito FAIL "Pagina Identità sonora" "lettore non presente" ;;
  esac
else
  esito WARN "Backend non avviato" "l'hotfix è applicato: avvia KORA quando vuoi"
fi

# ---------------------------------------------------------- 13. riepilogo
titolo "13/13" "Riepilogo"
printf '\n  ------------------------------------------------------------\n'
printf '  KORA STUDIO LIGHT %s\n' "$VERSIONE"
printf '  installazione: %s\n' "$CARTELLA"
[ -n "$BACKUP_DIR" ] && [ -d "$BACKUP_DIR" ] && printf '  backup: %s\n' "$BACKUP_DIR"
printf '  PASS %d · FAIL %d · WARN %d\n' "$PASS" "$FAIL" "$ATTENZIONE"
printf '  ------------------------------------------------------------\n'

if [ "$FAIL" -gt 0 ]; then
  printf '\n  Alcuni controlli non sono passati. I dati dell\047utente non sono stati toccati.\n'
  printf '  Per tornare esattamente a com\047era prima:\n'
  printf '    bash %s --rollback\n' "$(basename "$0")"
  exit 1
fi

printf '\n  Adesso, in KORA:\n'
printf '    1. apri Identità sonora (pagina già pronta nel browser)\n'
printf '    2. scegli il profilo Brando e premi «Genera / riusa»\n'
printf '       — è l\047unica chiamata a Cartesia di questa operazione\n'
printf '    3. ascolta nel lettore della pagina\n'
printf '    4. se ti convince, premi «Approva questa versione»\n'
printf '    5. la firma approvata si riusa senza altre chiamate\n'
printf '\n  Se qualcosa non torna:\n'
printf '    bash %s --rollback\n' "$(basename "$0")"
if [ "$SERVER_ATTIVO" -eq 1 ] && [ "$BROWSER" -eq 1 ]; then
  ( command -v open >/dev/null 2>&1 && open "$SERVER_URL/identita-sonora" >/dev/null 2>&1 & ) || true
fi
printf '\n'
exit 0
