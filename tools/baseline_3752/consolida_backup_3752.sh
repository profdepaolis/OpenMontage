#!/usr/bin/env bash
# ============================================================================
#  KORA Studio 3.7.5.2 — consolidamento del backup della baseline sul Mac
# ============================================================================
#  Crea un archivio datato e verificato dell'installazione stabile 3.7.5.2
#  (codice + kora_data + .env + config.yaml), con impronte SHA-256 e riepilogo.
#
#  NON modifica l'installazione: legge soltanto. Non usa Python, non apre la
#  rete, non chiama Cartesia.
#
#  Uso:
#     bash consolida_backup_3752.sh                      # mostra il piano
#     bash consolida_backup_3752.sh --applica            # crea l'archivio
#     bash consolida_backup_3752.sh --cartella ~/KORA --destinazione ~/Backup \
#          --applica
#
#  Opzioni:
#     --cartella DIR        installazione da consolidare (default: cerca)
#     --destinazione DIR    dove scrivere l'archivio (default: ~/KORA_backup_baseline)
#     --nome NOME           nome dell'archivio (default: automatico con la data)
#     --con-backup          include anche kora_data/backups (default: esclusi)
#     --applica             esegue davvero (senza, è solo un piano)
#     -h | --help           questo testo
# ============================================================================
set -u

Firma_attesa="d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2"
Versione_attesa="3.7.5.2"
Tag="v3.7.5.2-mac-intel-baseline"

CARTELLA=""
DESTINAZIONE="$HOME/KORA_backup_baseline"
NOME=""
APPLICA=0
CON_BACKUP=0
STAMP="$(date +%Y%m%d_%H%M)"

PASS=0
FAIL=0
WARN=0
RIGHE=""

esito() { # esito TIPO "titolo" ["dettaglio"]
  local tipo="$1" titolo="$2" dettaglio="${3:-}"
  printf '  [%s] %s%s\n' "$tipo" "$titolo" "${dettaglio:+ · $dettaglio}"
  RIGHE="${RIGHE}[$tipo] $titolo${dettaglio:+ · $dettaglio}"$'\n'
  case "$tipo" in
    PASS) PASS=$((PASS + 1)) ;;
    FAIL) FAIL=$((FAIL + 1)) ;;
    WARN) WARN=$((WARN + 1)) ;;
  esac
}

info() { printf '      %s\n' "$*"; }
titolo() { printf '\n== %s ==\n' "$*"; }

uso() { sed -n '2,26p' "$0" | sed 's/^# \{0,1\}//'; }

while [ $# -gt 0 ]; do
  case "$1" in
    --cartella)     CARTELLA="${2:-}"; shift 2 ;;
    --destinazione) DESTINAZIONE="${2:-}"; shift 2 ;;
    --nome)         NOME="${2:-}"; shift 2 ;;
    --con-backup)   CON_BACKUP=1; shift ;;
    --applica)      APPLICA=1; shift ;;
    -h|--help)      uso; exit 0 ;;
    *) echo "Opzione sconosciuta: $1" >&2; exit 2 ;;
  esac
done

sha_file() { [ -f "$1" ] && shasum -a 256 "$1" 2>/dev/null | awk '{print $1}' || echo ""; }
conta() { [ -d "$1" ] && find "$1" -type f 2>/dev/null | wc -l | tr -d ' ' || echo 0; }
grandezza() { du -sh "$1" 2>/dev/null | awk '{print $1}'; }

trova_installazione() {
  local c
  for c in "$HOME/Documents/Kora Studio Light" "$HOME/KORA" "$HOME/Kora" \
           "$HOME/kora" "$HOME/Desktop/KORA" "$HOME/Documents/KORA" \
           "$HOME/Applications/KORA"; do
    if [ -f "$c/start.sh" ] && [ -d "$c/kora_data" ]; then echo "$c"; return 0; fi
  done
  return 1
}

# ---------------------------------------------------------------- 1. cartella
if [ -z "$CARTELLA" ]; then
  CARTELLA="$(trova_installazione)" || {
    echo "Non trovo l'installazione KORA. Indicarla con --cartella DIR." >&2
    exit 3
  }
fi
[ -d "$CARTELLA" ] || { echo "Cartella inesistente: $CARTELLA" >&2; exit 3; }
CARTELLA="$(cd "$CARTELLA" && pwd)"
DATI="$CARTELLA/kora_data"
[ -n "$NOME" ] || NOME="KORA_backup_baseline_${Versione_attesa}_${STAMP}"
ARCHIVIO="$DESTINAZIONE/$NOME.tar.gz"

echo "KORA Studio — consolidamento del backup della baseline $Versione_attesa"
echo "  installazione : $CARTELLA"
echo "  dati          : $DATI"
echo "  archivio      : $ARCHIVIO"
echo "  modalità      : $([ "$APPLICA" -eq 1 ] && echo 'APPLICA (scrive solo nella destinazione)' || echo 'PIANO (non scrive niente)')"

# ------------------------------------------------------- 2. riconoscimento
titolo "1. Riconoscimento dell'installazione"
for pezzo in start.sh kora_studio kora_data; do
  [ -e "$CARTELLA/$pezzo" ] && esito PASS "$pezzo presente" || esito FAIL "$pezzo mancante" "$CARTELLA/$pezzo"
done
if [ -f "$CARTELLA/VERSIONE" ]; then
  V="$(tr -d '[:space:]' <"$CARTELLA/VERSIONE")"
  [ "$V" = "$Versione_attesa" ] && esito PASS "VERSIONE è $V" || esito WARN "VERSIONE è $V, attesa $Versione_attesa"
else
  esito WARN "File VERSIONE assente" "installazione non marcata"
fi
if [ -f "$CARTELLA/aggiorna_kora_3.7.5.2.sh" ]; then
  esito PASS "Installer 3.7.5.2 presente" "ripristino possibile sul posto"
else
  esito WARN "Installer 3.7.5.2 assente dalla cartella" "conservarlo a parte"
fi

# ------------------------------------------------ 3. punti di fedeltà (sola lettura)
titolo "2. Punti di fedeltà (letti, mai scritti)"
FIRMA_FILE=""
for f in "$DATI/brand/sonic_signature"/*.wav "$DATI/brand/sonic_signature"/*.mp3 \
         "$DATI/brand/sonic_signature"/*.m4a "$CARTELLA/assets/kora/audio"/*.wav; do
  [ -f "$f" ] || continue
  if [ "$(sha_file "$f")" = "$Firma_attesa" ]; then FIRMA_FILE="$f"; break; fi
done
if [ -n "$FIRMA_FILE" ]; then
  esito PASS "Firma sonora istituzionale intatta" "sha-256 d7d6ebae…52b2 · $(basename "$FIRMA_FILE")"
  RIGHE="${RIGHE}firma_asset=${FIRMA_FILE#$CARTELLA/}"$'\n'
else
  esito FAIL "Firma sonora istituzionale non trovata con l'impronta attesa" "d7d6ebae…52b2"
fi
DB="$DATI/kora_studio.db"
if [ -f "$DB" ]; then
  DB_SHA="$(sha_file "$DB")"
  esito PASS "Database presente" "$(grandezza "$DB") · sha-256 ${DB_SHA:0:16}…"
  RIGHE="${RIGHE}db_sha256=$DB_SHA"$'\n'
else
  esito WARN "Database assente" "$DB"
  DB_SHA=""
fi
[ -f "$CARTELLA/.env" ] && esito PASS ".env presente" "sha-256 $(sha_file "$CARTELLA/.env" | cut -c1-16)…" \
                       || esito WARN ".env assente" "credenziali non incluse nell'archivio"
[ -f "$CARTELLA/config.yaml" ] && esito PASS "config.yaml presente" || esito WARN "config.yaml assente"
PROGETTI="$(find "$DATI/projects" -maxdepth 1 -mindepth 1 -type d 2>/dev/null | wc -l | tr -d ' ')"
VAULT="$(conta "$DATI/vault")"
esito PASS "Progetti e materiali contati" "$PROGETTI progetti · $VAULT file nel Vault"
RIGHE="${RIGHE}progetti=$PROGETTI"$'\n'
RIGHE="${RIGHE}vault_file=$VAULT"$'\n'

# -------------------------------------------------------- 4. contenuto previsto
titolo "3. Contenuto dell'archivio"
ESCLUSIONI=(
  --exclude './.venv' --exclude './kora_data/logs' --exclude './kora_data/cache'
  --exclude '*/__pycache__' --exclude './.git'
  --exclude './node_modules' --exclude '*/node_modules' --exclude './.DS_Store'
  --exclude '*/.DS_Store'
)
[ "$CON_BACKUP" -eq 1 ] || ESCLUSIONI+=(--exclude './kora_data/backups')
info "codice: $CARTELLA/{kora_studio,lib,tools,assets,start.sh,...}"
info "dati  : $DATI/{kora_studio.db,projects,vault,brand,settings,...}"
if [ "$CON_BACKUP" -eq 1 ]; then
  info "incluso: anche kora_data/backups (i backup degli aggiornamenti precedenti)"
else
  info "esclusi: .venv (reinstallabile), log, cache, kora_data/backups, __pycache__"
fi
info "dimensione stimata: $(grandezza "$CARTELLA") (installazione intera, .venv compresa)"

if [ "$APPLICA" -ne 1 ]; then
  titolo "PIANO"
  echo "  Nessun file scritto. Per creare l'archivio:"
  echo "     bash \"$0\" --cartella \"$CARTELLA\" --destinazione \"$DESTINAZIONE\" --applica"
  echo
  echo "  Esito del piano: $PASS PASS · $FAIL FAIL · $WARN WARN"
  [ "$FAIL" -eq 0 ] || exit 1
  exit 0
fi

# ------------------------------------------------------------- 5. scrittura
titolo "4. Creazione dell'archivio"
mkdir -p "$DESTINAZIONE" || { echo "Non riesco a creare $DESTINAZIONE" >&2; exit 4; }
[ -e "$ARCHIVIO" ] && { echo "Esiste già: $ARCHIVIO (non lo sovrascrivo)" >&2; exit 4; }

if tar -czf "$ARCHIVIO" -C "$CARTELLA" "${ESCLUSIONI[@]}" . 2>/tmp/consolida_backup.err; then
  esito PASS "Archivio creato" "$ARCHIVIO"
else
  esito FAIL "Creazione dell'archivio non riuscita" "vedi /tmp/consolida_backup.err"
  sed -n '1,10p' /tmp/consolida_backup.err | sed 's/^/      /'
fi

if [ -f "$ARCHIVIO" ]; then
  if tar -tzf "$ARCHIVIO" >/dev/null 2>&1; then
    N_FILE="$(tar -tzf "$ARCHIVIO" | wc -l | tr -d ' ')"
    esito PASS "Archivio leggibile" "$N_FILE voci · $(grandezza "$ARCHIVIO")"
  else
    esito FAIL "Archivio illeggibile" "$ARCHIVIO"
  fi
  ARCH_SHA="$(sha_file "$ARCHIVIO")"
  printf '%s  %s\n' "$ARCH_SHA" "$(basename "$ARCHIVIO")" >"$ARCHIVIO.sha256"
  esito PASS "Impronta dell'archivio" "${ARCH_SHA:0:16}… · $(basename "$ARCHIVIO").sha256"
  if tar -tzf "$ARCHIVIO" | grep -q 'brand/sonic_signature'; then
    esito PASS "La firma sonora è nell'archivio" "brand/sonic_signature"
  else
    esito WARN "La firma sonora non compare nell'archivio" "verificare il percorso"
  fi
  if [ -n "$DB_SHA" ]; then
    if tar -xzOf "$ARCHIVIO" ./kora_data/kora_studio.db 2>/dev/null | shasum -a 256 | grep -q "^$DB_SHA"; then
      esito PASS "Il database nell'archivio è identico all'originale" "${DB_SHA:0:16}…"
    else
      esito FAIL "Il database nell'archivio differisce dall'originale" "non usare questo archivio"
    fi
  fi
fi

# -------------------------------------------------------------- 6. riepilogo
RIEPILOGO="$DESTINAZIONE/$NOME.txt"
{
  echo "KORA Studio — baseline $Versione_attesa consolidata"
  echo "data            : $(date '+%Y-%m-%d %H:%M:%S')"
  echo "installazione   : $CARTELLA"
  echo "archivio        : $(basename "$ARCHIVIO")"
  [ -f "$ARCHIVIO.sha256" ] && echo "impronta        : $(cat "$ARCHIVIO.sha256")"
  echo "tag di codice   : $Tag"
  echo "firma attesa    : $Firma_attesa"
  echo
  echo "— controlli —"
  printf '%s' "$RIGHE"
  echo
  echo "esito: $PASS PASS · $FAIL FAIL · $WARN WARN"
  echo
  echo "ripristino: scompattare l'archivio in una cartella nuova e avviare start.sh;"
  echo "            oppure rilanciare l'installer 3.7.5.2 con --rollback."
} >"$RIEPILOGO"
echo
echo "  riepilogo: $RIEPILOGO"
echo
echo "  Esito: $PASS PASS · $FAIL FAIL · $WARN WARN"
[ "$FAIL" -eq 0 ] || exit 1
exit 0
