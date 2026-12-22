#!/usr/bin/env bash
# =============================================================================
#  KORA STUDIO — prova della copia isolata (RC5.1: A-RC5-08, A-RC5-09, A-RC5-10)
#  ---------------------------------------------------------------------------
#  Cosa prova, su una copia finta creata da zero:
#
#   1. l'installazione finta parte da sola (ambiente Python autonomo, nessuna
#      dipendenza installata o aggiornata);
#   2. un aggiornamento che fallisce NON lascia la copia a metà;
#   3. l'applicazione sulla copia con --no-avvio e porta dedicata funziona;
#   4. il rollback riporta l'albero del codice identico byte per byte;
#   5. nessun riferimento assoluto punta all'installazione in uso;
#   6. i backup preesistenti nella HOME vera non vengono né usati né toccati.
#
#  Regola RC5.1: la sessione è l'unica proprietaria dei backup. La HOME vera
#  dell'utente si legge una volta, all'inizio, solo per contare i backup che ci
#  sono già; poi non si guarda più. I backup del collaudo nascono dentro la
#  sessione (HOME dedicata) e si usano solo quelli, per percorso registrato.
#
#  Uso (le stesse opzioni valgono quando lo chiama collaudo_cumulativo --fase 2):
#    bash prova_copia_isolata_3753.sh --cartella DIR [--zip FILE] [--script FILE] \
#         [--sessione DIR] [--out DIR] [--porta N] [--simula-fallimento] [--python FILE]
#
#    --cartella DIR   dove costruire la copia isolata (viene creata: DIR/installazione)
#    --zip FILE       pacchetto da applicare (default: quello accanto allo script)
#    --script FILE    script di aggiornamento (default: aggiorna_kora_3.7.5.3.sh accanto)
#    --sessione DIR   sessione esistente; se assente ne crea una nuova
#    --out DIR        dove scrivere le evidenze (default: <sessione>/evidenze)
#    --porta N        porta dedicata alla copia (default 8021; operativa 8020)
#    --simula-fallimento  prova un aggiornamento corrotto sulla copia
#    --python FILE    interprete da usare (default: risolto da ambiente_python_3753.py)
#    --conserva       non cancellare la copia e i backup della sessione alla fine
#
#  Codice di uscita: 0 se tutti i controlli passano, 1 altrimenti.
#  Non tocca alcuna installazione reale, non ferma processi estranei, non
#  installa nulla e non scarica nulla.
# =============================================================================
set -uo pipefail

QUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
trova() { for candidato in "$@"; do [ -e "$candidato" ] && { printf '%s' "$candidato"; return 0; }; done; return 1; }
RADICE_REALE="$(cd "$QUI/../.." 2>/dev/null && pwd || printf '%s' "$QUI")"

ZIP=""; SCRIPT=""; CARTELLA=""; SESSA=""; OUT=""; PY=""
PORTA_PROVA=8021; PORTA_OPERATIVA=8020
SIMULA_FALLIMENTO=0; CONSERVA=0; BASE_SESSIONE=""

while [ $# -gt 0 ]; do
  case "$1" in
    --zip) ZIP="${2:-}"; shift 2 ;;
    --script) SCRIPT="${2:-}"; shift 2 ;;
    --cartella) CARTELLA="${2:-}"; shift 2 ;;
    --sessione) SESSA="${2:-}"; shift 2 ;;
    --out) OUT="${2:-}"; shift 2 ;;
    --porta) PORTA_PROVA="${2:-}"; shift 2 ;;
    --porta-operativa) PORTA_OPERATIVA="${2:-}"; shift 2 ;;
    --python) PY="${2:-}"; shift 2 ;;
    --simula-fallimento) SIMULA_FALLIMENTO=1; shift ;;
    --conserva) CONSERVA=1; shift ;;
    -h|--help) sed -n '2,33p' "$0" | sed 's/^#  \{0,2\}//'; exit 0 ;;
    *) echo "opzione non riconosciuta: $1  (vedi --help)" >&2; exit 64 ;;
  esac
done

# --------------------------------------------------------------- 0. sessioni
crea_sessione() {
  local strumento="$QUI/sessione_collaudo_3753.py"
  [ -f "$strumento" ] || { echo "sessione_collaudo_3753.py assente accanto allo script" >&2; exit 1; }
  local base="${BASE_SESSIONE:-${TMPDIR:-/tmp}/kora_collaudo}"
  python3 "$strumento" --crea --base "$base" --radice "$RADICE_REALE" --json 2>/dev/null \
    | python3 -c 'import json,sys; print(json.load(sys.stdin)["sessione"])'
}
if [ -n "$SESSA" ]; then
  [ -f "$SESSA/sessione.json" ] || { echo "$SESSA non è una sessione di collaudo" >&2; exit 21; }
else
  SESSA="$(crea_sessione)" || exit 21
  [ -n "$SESSA" ] || { echo "sessione non creata" >&2; exit 21; }
fi
HOME_SESSA="$SESSA/home"
REGISTRO="$SESSA/backups.tsv"
SESSA_ID="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' "$SESSA/sessione.json")"
[ -n "$OUT" ] || OUT="$SESSA/evidenze"
mkdir -p "$OUT" "$HOME_SESSA" "$SESSA/backups" "$SESSA/copia"
LOG="$OUT/prova.log"; : >"$LOG"
ESITI="$OUT/esiti.tsv"; : >"$ESITI"

PASS=0; FAIL=0; WARN=0
esito() {
  printf '%-4s %s%s\n' "$1" "$2" "${3:+ · $3}" | tee -a "$LOG"
  printf '%s\t%s\t%s\n' "$1" "$2" "${3:-}" >>"$ESITI"
  case "$1" in PASS) PASS=$((PASS+1)) ;; FAIL) FAIL=$((FAIL+1)) ;; WARN) WARN=$((WARN+1)) ;; esac
}
sha256() {
  if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | awk '{print $1}'
  else sha256sum "$1" | awk '{print $1}'; fi
}
porta_libera() {
  if command -v lsof >/dev/null 2>&1; then
    [ -z "$(lsof -nP -iTCP:"$1" -sTCP:LISTEN -t 2>/dev/null)" ]
  else
    (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null && return 1 || return 0
  fi
}
impronta_codice() {
  local dir="$1" d
  (
    cd "$dir" || exit 1
    for d in kora_studio lib tools pipeline_defs schemas skills styles tests \
             start.sh setup.sh verifica.sh requirements.txt requirements-dev.txt README.md VERSIONE; do
      [ -e "$d" ] || continue
      if [ -d "$d" ]; then
        find "$d" -type f ! -path '*/__pycache__/*' ! -name '*.pyc' ! -path '*/node_modules/*'
      else
        printf '%s\n' "$d"
      fi
    done | LC_ALL=C sort | tr '\n' '\0' | xargs -0 -r shasum -a 256
  ) | shasum -a 256 | awk '{print $1}'
}
# elenco stabile dei backup fuori sessione: nome, dimensione, data
censimento_esterni() {
  local home="${HOME:-}" voce
  [ -d "$home" ] || return 0
  for voce in "$home"/KORA_backup_*; do
    [ -e "$voce" ] || continue
    printf '%s\t%s\n' "$(basename "$voce")" "$(du -sk "$voce" 2>/dev/null | awk '{print $1}')"
  done | LC_ALL=C sort
}

# ------------------------------------------------- 1. interprete e pacchetto
if [ -z "$PY" ]; then
  RISOLTO="$("$QUI/ambiente_python_3753.py" --radice "$RADICE_REALE" --cartella "${CARTELLA:-}" \
             --sessione "$SESSA" --richiede sqlite3 --json 2>/dev/null)"
  PY="$(printf '%s' "$RISOLTO" | python3 -c 'import json,sys
try: print(json.load(sys.stdin).get("python") or "")
except Exception: print("")' 2>/dev/null)"
fi
[ -n "$PY" ] && [ -x "$PY" ] || { echo "nessun interprete Python con sqlite3: collaudo non eseguibile" >&2; exit 3; }

SCRIPT="${SCRIPT:-$(trova "$QUI/aggiorna_kora_3.7.5.3.sh" "$QUI/../aggiorna_kora_3.7.5.3.sh" "$RADICE_REALE/aggiorna_kora_3.7.5.3.sh")}"
if [ -z "${ZIP:-}" ]; then
  ZIP="$(trova "$QUI/../"KORA_*_rc5*.zip "$QUI/../"KORA_*aggiornamento_macOS_Intel*.zip \
                "$RADICE_REALE/consegna_3.7.5.3/aggiorna"*.zip 2>/dev/null | head -1)"
fi
[ -f "${SCRIPT:-}" ] || { echo "script di aggiornamento assente: usa --script FILE" >&2; exit 1; }
[ -f "${ZIP:-}" ] || { echo "pacchetto assente: usa --zip FILE" >&2; exit 1; }

LAVORO="$(mktemp -d "$SESSA/temporanei/prova.XXXXXX")" || exit 1
FINTA="${CARTELLA:-$SESSA/copia}/installazione"
ASSETS_IN_USO="$LAVORO/installazione_in_uso"
DUMMY_PID=""

echo "== prova della copia isolata · pacchetto $(basename "$ZIP")" | tee -a "$LOG"
echo "   sessione $SESSA_ID · HOME dedicata $HOME_SESSA" | tee -a "$LOG"

# backup che esistevano PRIMA della sessione: si contano e non si toccano più
ESTERNI_PRIMA="$(censimento_esterni)"
NUM_ESTERNI=0
[ -n "$ESTERNI_PRIMA" ] && NUM_ESTERNI="$(printf '%s\n' "$ESTERNI_PRIMA" | wc -l | tr -d ' ')"

pulizia() {
  [ -n "$DUMMY_PID" ] && kill -TERM "$DUMMY_PID" 2>/dev/null
  rm -rf "$LAVORO" 2>/dev/null
  if [ "$CONSERVA" -eq 0 ]; then
    # solo la sessione sa cosa può cancellare: nessun rm -rf a mano
    python3 "$QUI/sessione_collaudo_3753.py" --sessione "$SESSA" --pulisci --conferma \
      >>"$LOG" 2>&1 || true
  fi
}
trap pulizia EXIT

if [ "$NUM_ESTERNI" -gt 0 ]; then
  esito PASS "Backup preesistenti dichiarati e lasciati stare" \
    "$NUM_ESTERNI nella HOME vera: la sessione non li usa e non li cancella"
else
  esito PASS "Nessun backup preesistente nella HOME vera" "niente da preservare"
fi
esito PASS "HOME dedicata alla sessione" "$HOME_SESSA"

# --------------------------------------------------- 2. copia finta iniziale
mkdir -p "$FINTA/assets/kora/audio" "$FINTA/kora_data/brand/sonic_signature"
mkdir -p "$ASSETS_IN_USO/kora_data/brand/sonic_signature" "$ASSETS_IN_USO/assets/kora/audio"
printf 'kora-data-dell-installazione-in-uso\n' >"$ASSETS_IN_USO/kora_data/brand/sonic_signature/kora_sonic_signature.mp3"

ORIGINE="$RADICE_REALE"
for d in kora_studio lib tools pipeline_defs schemas skills styles tests; do
  [ -d "$ORIGINE/$d" ] && cp -R "$ORIGINE/$d" "$FINTA/$d"
done
for f in start.sh setup.sh verifica.sh requirements.txt requirements-dev.txt README.md config.yaml; do
  [ -f "$ORIGINE/$f" ] && cp -p "$ORIGINE/$f" "$FINTA/$f"
done

# la versione di partenza: si legge dove sta davvero, non dove si spera
VERSIONE_PRIMA="$("$QUI/percorsi_3753.py" --radice "$ORIGINE" --versione 2>/dev/null | cut -f1)"
[ -n "$VERSIONE_PRIMA" ] || VERSIONE_PRIMA="0.0.0"
# la copia non deve partire già alla versione nuova, altrimenti il rollback non prova nulla
if [ "$VERSIONE_PRIMA" = "3.7.5.3" ]; then
  VERSIONE_PRIMA="3.7.5.2"
fi
printf '%s\n' "$VERSIONE_PRIMA" >"$FINTA/VERSIONE"
# una installazione 3.7.5.2 vera dichiara 3.7.5.2 anche nel codice: se solo il
# file VERSIONE fosse vecchio, l'installer direbbe «già in cartella» e non ci
# sarebbe niente da aggiornare né da riportare indietro.
if [ -f "$FINTA/kora_studio/versione.py" ]; then
  "$PY" - "$FINTA/kora_studio/versione.py" "$VERSIONE_PRIMA" <<'ADATTA' 2>>"$LOG"
import re, sys
percorso, versione = sys.argv[1], sys.argv[2]
testo = open(percorso, encoding="utf-8").read()
nuovo = re.sub(r'''(VERSIONE\s*=\s*["\'])[^"\']+(["'])''',
               lambda m: m.group(1) + versione + m.group(2), testo, count=1)
open(percorso, "w", encoding="utf-8").write(nuovo)
ADATTA
fi
if [ -f "$FINTA/kora_studio/installer/VERSIONE" ]; then
  printf '%s\n' "$VERSIONE_PRIMA" >"$FINTA/kora_studio/installer/VERSIONE"
fi

# ambiente Python autonomo DENTRO la copia: nessun collegamento a .venv che non c'è
if "$PY" -m venv --without-pip --system-site-packages "$FINTA/.venv" >>"$LOG" 2>&1 \
   && [ -x "$FINTA/.venv/bin/python" ]; then
  VENV_V="$("$FINTA/.venv/bin/python" -V 2>&1)"
  esito PASS "Ambiente Python autonomo della copia" "venv --without-pip · $VENV_V"
  # le dipendenze già presenti nell'ambiente di collaudo si rendono visibili con
  # un file .pth: si riusa ciò che c'è, non si installa niente (A-RC5-09)
  SITE_AUDIT="$("$PY" -c 'import site; print(site.getsitepackages()[0])' 2>/dev/null)"
  SITE_COPIA="$(find "$FINTA/.venv/lib" -maxdepth 2 -type d -name site-packages 2>/dev/null | head -1)"
  if [ -n "$SITE_AUDIT" ] && [ -n "$SITE_COPIA" ] && [ -d "$SITE_AUDIT" ]; then
    printf '%s\n' "$SITE_AUDIT" >"$SITE_COPIA/_collaudo_3753.pth"
    if "$FINTA/.venv/bin/python" -c 'import yaml, pydantic, PIL, numpy' >/dev/null 2>&1; then
      esito PASS "Dipendenze visibili nella copia senza installarle" ".pth verso $SITE_AUDIT"
    else
      esito WARN "Dipendenze della copia parziali" "l'installer dichiarerà gli import mancanti"
    fi
  else
    esito WARN "Dipendenze della copia non collegate" "nessun site-packages da riusare"
  fi
else
  esito FAIL "Ambiente Python autonomo della copia" "venv non creabile in $FINTA/.venv"
fi

printf 'firma-di-prova-non-ufficiale\n' >"$FINTA/kora_data/brand/sonic_signature/kora_sonic_signature.mp3"
printf '{"file": "kora_sonic_signature.mp3", "voce": "prova"}\n' >"$FINTA/kora_data/brand/sonic_signature/meta.json"
printf 'KORA_TEST=1\n' >"$FINTA/.env"
# Il database della copia si costruisce con lo SCHEMA DEL PRODOTTO, non con una
# tabella inventata: un finto database con colonne mancanti farebbe fallire il
# collaudo dell'installer per un difetto della finzione, non del prodotto.
"$PY" - "$FINTA/kora_data/kora_studio.db" "$RADICE_REALE" <<'ADATTA' 2>>"$LOG"
import sqlite3, sys
from pathlib import Path
db_path, radice = sys.argv[1], sys.argv[2]
sys.path.insert(0, radice)
schema_del_prodotto = False
try:
    from kora_studio.db.database import Database

    Database(Path(db_path))
    schema_del_prodotto = True
except Exception:
    schema_del_prodotto = False
c = sqlite3.connect(db_path)
if not schema_del_prodotto:
    c.execute(
        "CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, title TEXT, "
        "storyboard_json TEXT, current_version INTEGER)"
    )
    c.execute(
        "INSERT OR REPLACE INTO projects VALUES (?,?,?,?)",
        ("prj_5a32d5e07a", "Progetto di prova", "{}", 6),
    )
else:
    c.execute(
        "INSERT OR REPLACE INTO projects (id, title, theme, mode, preset, status, "
        "current_version, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
        (
            "prj_5a32d5e07a",
            "Progetto di prova",
            "collaudo",
            "AUTO",
            "kora_reel",
            "pronto",
            6,
            "2026-01-01T00:00:00Z",
            "2026-01-01T00:00:00Z",
        ),
    )
c.commit()
c.close()
print("schema_del_prodotto" if schema_del_prodotto else "schema_minimo")
ADATTA
SCHEMA_DB="$("$PY" - "$FINTA/kora_data/kora_studio.db" <<'ADATTA' 2>/dev/null || echo 0
import sqlite3, sys
c = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
print(c.execute("SELECT COUNT(*) FROM pragma_table_info('projects')").fetchone()[0])
c.close()
ADATTA
)"
esito PASS "Database della copia" "progetto prj_5a32d5e07a · $SCHEMA_DB colonne nella tabella projects"
FINTA="$(cd "$FINTA" && pwd)"
IMPRONTA_PRIMA="$(impronta_codice "$FINTA")"
FIRMA_PRIMA_SHA="$(sha256 "$FINTA/kora_data/brand/sonic_signature/kora_sonic_signature.mp3")"
DATI_PRIMA_SHA="$(sha256 "$FINTA/kora_data/kora_studio.db")"
esito PASS "Installazione finta pronta" "codice $VERSIONE_PRIMA · impronta ${IMPRONTA_PRIMA:0:12}…"

# ------------------------- 3. aggiornamento corrotto non deve lasciare tracce
if [ "$SIMULA_FALLIMENTO" -eq 1 ]; then
  ROTTO="$LAVORO/pacchetto_corrotto.zip"
  printf 'non sono uno zip\n' >"$ROTTO"
  env HOME="$HOME_SESSA" "${BASH:-bash}" "$SCRIPT" --applica --no-avvio --sì \
      --cartella "$FINTA" --da-zip "$ROTTO" >"$OUT/fallimento.log" 2>&1
  CODICE_ROTTO=$?
  if [ "$CODICE_ROTTO" -ne 0 ]; then
    esito PASS "Aggiornamento corrotto rifiutato" "exit $CODICE_ROTTO"
  else
    esito FAIL "Aggiornamento corrotto accettato" "exit 0 con un pacchetto illeggibile"
  fi
  if [ "$(impronta_codice "$FINTA")" = "$IMPRONTA_PRIMA" ]; then
    esito PASS "Codice della copia intatto dopo il fallimento" "impronta invariata"
  else
    esito FAIL "Il codice della copia è cambiato dopo un fallimento" "--"
  fi
  if [ "$(sha256 "$FINTA/kora_data/kora_studio.db")" = "$DATI_PRIMA_SHA" ]; then
    esito PASS "Database della copia intatto dopo il fallimento" "${DATI_PRIMA_SHA:0:12}…"
  else
    esito FAIL "Database della copia modificato dopo un fallimento" "--"
  fi
fi

# ------------------------------- 4. NON interferenza col backend operativo
if porta_libera "$PORTA_PROVA"; then
  esito PASS "Porta $PORTA_PROVA libera" "porta dedicata alla copia"
else
  esito FAIL "Porta $PORTA_PROVA già occupata" "la prova non può partire"
  exit 1
fi
PORTA_ASCOLTO="$LAVORO/dummy"
mkdir -p "$PORTA_ASCOLTO"
( cd "$PORTA_ASCOLTO" && exec "$PY" -m http.server "$PORTA_OPERATIVA" --bind 127.0.0.1 >/dev/null 2>&1 ) &
DUMMY_PID=$!
for _ in 1 2 3 4 5 6 7 8 9 10; do porta_libera "$PORTA_OPERATIVA" || break; sleep 0.5; done
if porta_libera "$PORTA_OPERATIVA"; then
  esito FAIL "Il finto backend sulla porta $PORTA_OPERATIVA non è partito" "--"
else
  esito PASS "Finto backend operativo in ascolto" "porta $PORTA_OPERATIVA · pid $DUMMY_PID"
fi
env HOME="$HOME_SESSA" "${BASH:-bash}" "$SCRIPT" --applica --no-avvio --sì \
    --cartella "$FINTA" --da-zip "$ZIP" >"$OUT/applica_senza_porta.log" 2>&1
CODICE_SENZA_PORTA=$?
if kill -0 "$DUMMY_PID" 2>/dev/null; then
  esito PASS "Il backend operativo non è stato fermato" "pid $DUMMY_PID ancora vivo"
else
  esito FAIL "Il backend operativo è stato fermato" "pid $DUMMY_PID non risponde più"
fi
if grep -q "estraneo a questa cartella" "$OUT/applica_senza_porta.log"; then
  esito PASS "Lo script si è fermato dichiarando il processo estraneo" "exit $CODICE_SENZA_PORTA"
else
  esito FAIL "Lo script non ha riconosciuto il processo estraneo" "exit $CODICE_SENZA_PORTA"
fi
if [ "$(impronta_codice "$FINTA")" = "$IMPRONTA_PRIMA" ]; then
  esito PASS "Codice della copia intatto dopo lo STOP" "nessuna sostituzione avvenuta"
else
  esito FAIL "Il codice della copia è cambiato nonostante lo STOP" "--"
fi
kill -TERM "$DUMMY_PID" 2>/dev/null; wait "$DUMMY_PID" 2>/dev/null; DUMMY_PID=""

# ------------------------------ 5. applicazione sulla copia, porta dedicata
env HOME="$HOME_SESSA" "${BASH:-bash}" "$SCRIPT" --applica --no-avvio --sì --porta "$PORTA_PROVA" \
    --cartella "$FINTA" --da-zip "$ZIP" >"$OUT/applica.log" 2>&1
CODICE_APPLICA=$?
VERSIONE_DOPO="$("$QUI/percorsi_3753.py" --radice "$FINTA" --versione 2>/dev/null | cut -f1)"
if [ -n "$VERSIONE_DOPO" ] && [ "$VERSIONE_DOPO" != "$VERSIONE_PRIMA" ]; then
  esito PASS "Codice sostituito sulla copia" "VERSIONE $VERSIONE_DOPO · exit $CODICE_APPLICA"
else
  esito FAIL "Sostituzione non avvenuta" "VERSIONE ${VERSIONE_DOPO:-assente}"
fi
ESITO_APPLICA="$(sed 's/\x1b\[[0-9;]*m//g' "$OUT/applica.log" | grep -E '^   Esito:' | tail -1 | sed 's/^   Esito: //')"
case "$CODICE_APPLICA" in
  0|2) esito PASS "Applicazione senza FAIL dichiarati" "exit $CODICE_APPLICA · ${ESITO_APPLICA:-esito non stampato}" ;;
  *)   esito FAIL "Applicazione chiusa con exit $CODICE_APPLICA" "${ESITO_APPLICA:-vedi applica.log}" ;;
esac
if grep -q 'Avvio saltato (--no-avvio)' "$OUT/applica.log"; then
  esito PASS "--no-avvio rispettato" "nessun backend avviato"
else
  esito FAIL "--no-avvio non riconosciuto nel log" "vedi applica.log"
fi
if grep -qi 'pip install\|Collecting \|Successfully installed' "$OUT/applica.log"; then
  esito FAIL "Lo script ha toccato le dipendenze" "pip install nel log"
else
  esito PASS "Nessuna dipendenza installata o aggiornata" "nessuna riga di pip nel log"
fi
if [ -d "$FINTA/tests/kora_studio" ] && [ -n "$(find "$FINTA/tests/kora_studio" -name 'test_*.py' -print -quit)" ]; then
  esito PASS "Test arrivati sulla copia" "$(find "$FINTA/tests" -type f | wc -l | tr -d ' ') file"
else
  esito FAIL "Test non arrivati sulla copia" "tests/kora_studio"
fi
if [ "$(sha256 "$FINTA/kora_data/brand/sonic_signature/kora_sonic_signature.mp3")" = "$FIRMA_PRIMA_SHA" ]; then
  esito PASS "Asset della firma della copia intatto" "${FIRMA_PRIMA_SHA:0:12}…"
else
  esito FAIL "Asset della firma della copia cambiato" "--"
fi
if [ -f "$FINTA/kora_data/kora_studio.db" ]; then
  esito PASS "Database della copia presente dopo l'aggiornamento" "verificato dal collaudo dell'installer"
else
  esito FAIL "Database della copia sparito" "--"
fi

# ------------------------------------- 6. backup della sessione: solo suoi
BACKUP_SESSIONE=()
while IFS= read -r voce; do
  [ -n "$voce" ] || continue
  BACKUP_SESSIONE+=("$voce")
done < <(find "$HOME_SESSA" -maxdepth 1 -type d -name 'KORA_backup_*' 2>/dev/null | LC_ALL=C sort)

if [ "${#BACKUP_SESSIONE[@]}" -gt 0 ]; then
  esito PASS "Backup creati dentro la sessione" "${#BACKUP_SESSIONE[@]} in $HOME_SESSA"
  for voce in "${BACKUP_SESSIONE[@]}"; do
    python3 "$QUI/sessione_collaudo_3753.py" --sessione "$SESSA" --registra "$voce" >>"$LOG" 2>&1 \
      && esito PASS "Backup registrato nella sessione" "$(basename "$voce")" \
      || esito FAIL "Backup non registrabile" "$(basename "$voce")"
  done
else
  esito FAIL "Nessun backup creato nella HOME della sessione" "l'installer non ha fatto il backup"
fi

# ---------------------------------------------------- 7. rollback esplicito
BACKUP_ROLLBACK="$(python3 "$QUI/sessione_collaudo_3753.py" --sessione "$SESSA" --elenca 2>/dev/null | tail -1)"
if [ -n "$BACKUP_ROLLBACK" ] && [ -d "$BACKUP_ROLLBACK" ]; then
  esito PASS "Backup della sessione usato per il rollback" "$(basename "$BACKUP_ROLLBACK")"
  # la verifica preventiva dell'installer cerca anche il pacchetto: senza
  # --da-zip dichiara «Pacchetto non trovato» e chiude con 1 pur avendo
  # ripristinato il codice. Il rollback si dichiara con tutti i suoi parametri.
  env HOME="$HOME_SESSA" "${BASH:-bash}" "$SCRIPT" --rollback "$BACKUP_ROLLBACK" \
      --cartella "$FINTA" --da-zip "$ZIP" >"$OUT/rollback.log" 2>&1
  CODICE_ROLLBACK=$?
  # contratto dell'installer: 0 = PASS, 2 = PASS con avvisi, 1 = FAIL.
  # Non basta «ha riportato la versione»: serve che non abbia dichiarato FAIL.
  ESITO_ROLLBACK="$(sed 's/\x1b\[[0-9;]*m//g' "$OUT/rollback.log" | grep -E '^   Esito:' | tail -1 | sed 's/^   Esito: //')"
  case "$CODICE_ROLLBACK" in
    0|2) esito PASS "Rollback senza FAIL dichiarati" "exit $CODICE_ROLLBACK · ${ESITO_ROLLBACK:-esito non stampato}" ;;
    *)   esito FAIL "Rollback chiuso con exit $CODICE_ROLLBACK" "${ESITO_ROLLBACK:-vedi rollback.log}" ;;
  esac
  VERSIONE_ROLLBACK="$("$QUI/percorsi_3753.py" --radice "$FINTA" --versione 2>/dev/null | cut -f1)"
  if [ "$VERSIONE_ROLLBACK" = "$VERSIONE_PRIMA" ]; then
    esito PASS "Rollback riporta la versione di partenza" "VERSIONE $VERSIONE_ROLLBACK · exit $CODICE_ROLLBACK"
  else
    esito FAIL "Rollback non riporta la versione di partenza ($VERSIONE_PRIMA)" "VERSIONE ${VERSIONE_ROLLBACK:-assente}"
  fi
  if [ "$(impronta_codice "$FINTA")" = "$IMPRONTA_PRIMA" ]; then
    esito PASS "Albero del codice identico a prima, byte per byte" "$(impronta_codice "$FINTA" | cut -c1-12)…"
  else
    esito FAIL "L'albero dopo il rollback non coincide" "$(impronta_codice "$FINTA" | cut -c1-12)…"
  fi
  if [ "$(sha256 "$FINTA/kora_data/brand/sonic_signature/kora_sonic_signature.mp3")" = "$FIRMA_PRIMA_SHA" ]; then
    esito PASS "Firma della copia intatta anche dopo il rollback" "${FIRMA_PRIMA_SHA:0:12}…"
  else
    esito FAIL "Firma della copia cambiata dopo il rollback" "--"
  fi
else
  esito FAIL "Nessun backup della sessione per il rollback" "nessun percorso registrato"
fi

# -------------------------- 8. nessun riferimento assoluto all'installazione
BERSAGLIO="${IN_USO:-$ASSETS_IN_USO}"
RIFERIMENTI="$(grep -rIl --exclude-dir=.venv --exclude-dir=node_modules --exclude-dir=__pycache__ \
      --exclude-dir=logs -F "$BERSAGLIO" "$FINTA/config.yaml" "$FINTA/.env" "$FINTA/kora_data" 2>/dev/null | head -20)"
if [ -z "$RIFERIMENTI" ]; then
  esito PASS "Nessun riferimento assoluto all'installazione in uso" "$(basename "$BERSAGLIO") non citato"
else
  esito FAIL "La copia cita l'installazione in uso" "$(printf '%s' "$RIFERIMENTI" | tr '\n' ' ')"
fi

# ------------------------- 9. i backup estranei sono ancora tutti lì, uguali
ESTERNI_DOPO="$(censimento_esterni)"
if [ "$ESTERNI_PRIMA" = "$ESTERNI_DOPO" ]; then
  esito PASS "Backup estranei alla sessione intatti" "${NUM_ESTERNI} prima e dopo, stessi nomi e dimensioni"
else
  esito FAIL "I backup estranei sono cambiati" "prima: ${NUM_ESTERNI} voci · dopo: $(printf '%s' "$ESTERNI_DOPO" | grep -c . || echo 0)"
fi

# ------------------------------------------------------------- 10. resoconto
TOTALE=$((PASS+FAIL))
printf '\n%d controlli · %d PASS · %d FAIL · %d WARN\n' "$TOTALE" "$PASS" "$FAIL" "$WARN" | tee -a "$LOG"
"$PY" - "$ESITI" "$OUT/prova.json" "$(basename "$ZIP")" "$IMPRONTA_PRIMA" "$SESSA_ID" "$HOME_SESSA" <<'PY' 2>>"$LOG"
import json, sys
esiti_file, out, pacchetto, impronta, sessione, home = sys.argv[1:7]
voci = []
for riga in open(esiti_file, encoding="utf-8"):
    parti = riga.rstrip("\n").split("\t")
    if len(parti) >= 2 and parti[1]:
        voci.append({"esito": parti[0], "prova": parti[1], "dettaglio": parti[2] if len(parti) > 2 else ""})
dati = {
    "protocollo": "kora-prova-copia-isolata/2",
    "versione": "3.7.5.3",
    "pacchetto": pacchetto,
    "sessione": sessione,
    "home_sessione": home,
    "impronta_codice_partenza": impronta,
    "pass": sum(1 for v in voci if v["esito"] == "PASS"),
    "fail": sum(1 for v in voci if v["esito"] == "FAIL"),
    "esiti": voci,
}
open(out, "w", encoding="utf-8").write(json.dumps(dati, ensure_ascii=False, indent=2) + "\n")
print("resoconto:", out)
PY
[ "$FAIL" -eq 0 ]
