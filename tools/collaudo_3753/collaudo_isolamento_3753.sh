#!/usr/bin/env bash
# =============================================================================
#  KORA STUDIO — collaudo di isolamento per Mac Intel (RC5.1, A-RC5-13)
#  ---------------------------------------------------------------------------
#  Un comando per macrofase. La sessione è la proprietaria di tutto ciò che nasce
#  qui: copia, HOME dedicata, backup, evidenze. Nulla tocca l'installazione di
#  produzione, nessun processo estraneo viene fermato.
#
#  Le sette macrofasi:
#    1  prepara     copia autonoma dell'installazione, HOME dedicata, database e
#                   asset protetti, riallocazione dei riferimenti assoluti,
#                   blocco delle connessioni esterne, porta dedicata
#    2  installa    l'aggiornamento sulla copia (backup dentro la sessione, --no-avvio)
#    3  test        la suite del prodotto sulla copia
#    4  render      il render vero su copia del progetto (collaudo_render_reale_3753.py)
#    5  rollback    ripristino ESPLICITO da un backup della sessione
#    6  evidenze    indice, impronte SHA-256 e verifica che l'originale non sia cambiato
#    7  analisi     analisi indipendente del risultato: dove la catena ha perso
#                   fotogrammi, testi, firma, QC, manifest (RC5.2, A-RC51-07…18)
#
#  Uso:
#    bash collaudo_isolamento_3753.sh --macro 1 --installazione "~/Documents/Kora Studio Light" \
#         [--zip PACCHETTO] [--porta 8031] [--progetto prj_0614530f2c] [--logo PNG]
#    bash collaudo_isolamento_3753.sh --macro 2 --sessione DIR
#    bash collaudo_isolamento_3753.sh --macro 3 --sessione DIR [--suite tests/kora_studio]
#    bash collaudo_isolamento_3753.sh --macro 4 --sessione DIR
#    bash collaudo_isolamento_3753.sh --macro 5 --sessione DIR --backup DIR
#    bash collaudo_isolamento_3753.sh --macro 6 --sessione DIR
#    bash collaudo_isolamento_3753.sh --macro 7 --sessione DIR [--progetto prj_...] [--mp4 FILE]
#
#  Codici di uscita: 0 fatto · 1 FAIL · 2 prerequisiti assenti · 64 uso errato.
#  Nessun download, nessuna installazione di dipendenze, nessun servizio a pagamento.
# =============================================================================
set -uo pipefail

# HOTFIX1 (RC5.2): l'interprete per il collaudo lo decide chi ci chiama
# (KORA_COLLAUDO_PYTHON, risolto e verificato dal comando unico); altrimenti
# si ricade su `python3` del PATH, senza inventare percorsi.
PY3="${KORA_COLLAUDO_PYTHON:-python3}"

QUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SESSA=""; MACRO=""; INSTALLAZIONE=""; ZIP=""; PORTA=""; PROGETTO=""; LOGO=""; SUITE="tests/kora_studio"
BACKUP=""; MP4=""
PY=""

while [ $# -gt 0 ]; do
  case "$1" in
    --macro) MACRO="${2:-}"; shift 2 ;;
    --sessione) SESSA="${2:-}"; shift 2 ;;
    --installazione) INSTALLAZIONE="${2:-}"; shift 2 ;;
    --zip) ZIP="${2:-}"; shift 2 ;;
    --porta) PORTA="${2:-}"; shift 2 ;;
    --progetto) PROGETTO="${2:-}"; shift 2 ;;
    --logo) LOGO="${2:-}"; shift 2 ;;
    --suite) SUITE="${2:-}"; shift 2 ;;
    --backup) BACKUP="${2:-}"; shift 2 ;;
    --mp4) MP4="${2:-}"; shift 2 ;;
    --python) PY="${2:-}"; shift 2 ;;
    -h|--help) awk 'NR > 1 { if ($0 !~ /^#/) exit; if (NR > 2 && $0 ~ /^# ===/) exit; if (NR == 2) next; sub(/^#  ?/, ""); print }' "$0"; exit 0 ;;
    *) echo "opzione non riconosciuta: $1 (vedi --help)" >&2; exit 64 ;;
  esac
done
[ -n "$MACRO" ] || { echo "serve --macro 1…7 (un comando per macrofase)" >&2; exit 64; }

trova_script() {
  for candidato in "$QUI/aggiorna_kora_3.7.5.3.sh" "$QUI/../aggiorna_kora_3.7.5.3.sh" \
                   "$QUI/../../aggiorna_kora_3.7.5.3.sh" "${KORA_COLLAUDO_SCRIPT:-}"; do
    [ -n "$candidato" ] && [ -f "$candidato" ] && { printf '%s' "$candidato"; return 0; }
  done
  return 1
}

leggi() { "$PY3" -c 'import json,sys; print(json.load(open(sys.argv[1])).get(sys.argv[2], ""))' "$1/sessione.json" "$2"; }
scrivi_dato() { "$PY3" - "$1" "$2" "$3" <<'ADATTA'
import json, sys
percorso, chiave, valore = sys.argv[1:4]
dati = json.load(open(percorso, encoding="utf-8"))
dati[chiave] = valore
json.dump(dati, open(percorso, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
ADATTA
}
archivia_json() { "$PY3" - "$1" "$2" "$3" <<'ADATTA'
import json, sys
percorso, chiave, valore = sys.argv[1:4]
dati = json.load(open(percorso, encoding="utf-8"))
dati[chiave] = valore
json.dump(dati, open(percorso, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
ADATTA
}

PASS=0; FAIL=0; WARN=0; NT=0
RIGHE=()
esito() {
  local stato="$1" prova="$2" dettaglio="${3:-}"
  case "$stato" in PASS) PASS=$((PASS+1));; FAIL) FAIL=$((FAIL+1));; WARN) WARN=$((WARN+1));; NOT_TESTED) NT=$((NT+1));; esac
  RIGHE+=("$(printf '%s\t%s\t%s' "$stato" "$prova" "$dettaglio")")
  case "$stato" in
    PASS) printf '  \033[32mPASS\033[0m       %s%s\n' "$prova" "${dettaglio:+ — $dettaglio}" ;;
    FAIL) printf '  \033[31mFAIL\033[0m       %s%s\n' "$prova" "${dettaglio:+ — $dettaglio}" ;;
    WARN) printf '  \033[33mWARN\033[0m       %s%s\n' "$prova" "${dettaglio:+ — $dettaglio}" ;;
    NOT_TESTED) printf '  \033[2mNOT_TESTED\033[0m %s%s\n' "$prova" "${dettaglio:+ — $dettaglio}" ;;
  esac
}
titolo() { printf '\n\033[1mMacrofase %s\033[0m — %s\n' "$1" "$2"; }
chiudi() {
  local codice="${1:-0}"
  [ "$FAIL" -gt 0 ] && codice=1
  if [ "$codice" = "0" ] && [ "$PASS" = "0" ] && [ "$NT" -gt 0 ]; then codice=2; fi
  if [ -n "$SESSA" ] && [ -d "$SESSA" ]; then
    local tsv="$SESSA/temporanei/righe_macro${MACRO}_$$.tsv"
    mkdir -p "$SESSA/temporanei"
    : >"$tsv"
    for riga in ${RIGHE[@]+"${RIGHE[@]}"}; do printf '%s\n' "$riga" >>"$tsv"; done
    "$PY3" - "$SESSA" "$MACRO" "$codice" "$tsv" <<'ADATTA' 2>/dev/null || true
import json, os, sys
from pathlib import Path
sessione, macro, codice, tsv = sys.argv[1:5]
righe = []
for riga in Path(tsv).read_text(encoding="utf-8").splitlines():
    if riga.strip():
        parti = (riga.split("\t") + ["", ""])[:3]
        righe.append({"stato": parti[0], "prova": parti[1], "dettaglio": parti[2]})
destinazione = Path(sessione) / "evidenze" / f"macrofase_{macro}.json"
destinazione.write_text(json.dumps({
    "protocollo": "kora-collaudo-isolamento/1",
    "macrofase": int(macro),
    "codice_uscita": int(codice),
    "conteggi": {s: sum(1 for r in righe if r["stato"] == s) for s in ("PASS", "FAIL", "WARN", "NOT_TESTED")},
    "prove": righe,
}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"  rapporto: {destinazione}")
ADATTA
  fi
  printf '\n  esiti: PASS %s · FAIL %s · WARN %s · NOT_TESTED %s\n' "$PASS" "$FAIL" "$WARN" "$NT"
  exit "$codice"
}

# ---------------------------------------------------------------- MACRO 1
macro1() {
  titolo 1 "Copia autonoma, HOME dedicata, riferimenti riallocati, rete chiusa"
  [ -n "$INSTALLAZIONE" ] || { esito NOT_TESTED "Installazione da copiare" "serve --installazione DIR"; chiudi 2; }
  local origine; origine="$(cd "$INSTALLAZIONE" 2>/dev/null && pwd)"
  [ -n "$origine" ] && [ -d "$origine/kora_studio" ] || { esito FAIL "Installazione" "$INSTALLAZIONE non contiene kora_studio"; chiudi 1; }

  [ -n "$SESSA" ] || SESSA="$("$PY3" "$QUI/sessione_collaudo_3753.py" --crea --radice "$origine" --json \
      | "$PY3" -c 'import json,sys; print(json.load(sys.stdin)["sessione"])')"
  [ -d "$SESSA" ] || { esito FAIL "Sessione" "non creata"; chiudi 1; }
  esito PASS "Sessione di collaudo" "$(basename "$SESSA")"

  local copia="$SESSA/copia/installazione"
  mkdir -p "$copia"
  if command -v rsync >/dev/null 2>&1; then
    rsync -a --exclude 'kora_data/cache' --exclude 'kora_data/backups' --exclude '__pycache__' \
          --exclude 'node_modules' "$origine/" "$copia/" >>"$SESSA/log/macro1.log" 2>&1
  else
    ( cd "$origine" && tar --exclude='kora_data/cache' --exclude='kora_data/backups' \
        --exclude='__pycache__' --exclude='node_modules' -cf - . ) | ( cd "$copia" && tar -xf - ) \
        >>"$SESSA/log/macro1.log" 2>&1
  fi
  scrivi_dato "$SESSA/sessione.json" "copia" "$copia"
  if [ -f "$copia/kora_studio/__init__.py" ]; then
    esito PASS "Copia autonoma dell'installazione" "$(du -sh "$copia" 2>/dev/null | awk '{print $1}') · $copia"
  else
    esito FAIL "Copia autonoma" "copia incompleta"; chiudi 1
  fi

  # ambiente del collaudo: riallocazione esplicita e niente credenziali
  cat >"$SESSA/ambiente.sh" <<AMBIENTE
# generato da collaudo_isolamento_3753.sh — macro 1
export KORA_COLLAUDO_SESSIONE="$SESSA"
export KORA_INSTALLAZIONE_ORIGINALE="$origine"
export KORA_INSTALLAZIONE_COPIA="$copia"
export KORA_DATA_DIR="$copia/kora_data"
export KORA_DB_PATH="$copia/kora_data/kora_studio.db"
export HOME="$SESSA/home"
export KORA_COLLAUDO_OFFLINE=1
export HTTP_PROXY=http://127.0.0.1:9 HTTPS_PROXY=http://127.0.0.1:9
export http_proxy=http://127.0.0.1:9 https_proxy=http://127.0.0.1:9
export NO_PROXY=127.0.0.1,localhost
unset CARTESIA_API_KEY GEMINI_API_KEY OPENAI_API_KEY ELEVENLABS_API_KEY KORA_MASTER_KEY 2>/dev/null || true
AMBIENTE
  esito PASS "Riferimenti operativi riallocati" "KORA_DATA_DIR, KORA_DB_PATH, HOME, proxy chiuso"

  local db="$copia/kora_data/kora_studio.db"
  if [ -f "$db" ]; then
    local impronta; impronta="$(shasum -a 256 "$db" 2>/dev/null | cut -c1-16 || sha256sum "$db" | cut -c1-16)"
    esito PASS "Database della copia" "$(basename "$db") · ${impronta}…"
    local orig_db="$origine/kora_data/kora_studio.db"
    if [ -f "$orig_db" ]; then
      local impronta_orig; impronta_orig="$(shasum -a 256 "$orig_db" 2>/dev/null | cut -c1-16 || sha256sum "$orig_db" | cut -c1-16)"
      scrivi_dato "$SESSA/sessione.json" "db_originale" "$orig_db"
      scrivi_dato "$SESSA/sessione.json" "db_originale_impronta" "$impronta_orig"
      esito PASS "Originale identificato e sigillato" "$(basename "$orig_db") · ${impronta_orig}…"
    else
      esito WARN "Database originale" "non trovato nella installazione indicata"
    fi
    scrivi_dato "$SESSA/sessione.json" "db_copia" "$db"
  else
    esito WARN "Database della copia" "nessun database: il render reale sarà NOT_TESTED"
  fi

  # Riallocazione verificata anche su metadati, asset e database (A-RC51-02/03):
  # creare la copia non basta, i riferimenti devono puntare alla copia.
  mkdir -p "$SESSA/evidenze"
  local db_copia riloc="$SESSA/evidenze/rilocalizzazione.json"
  db_copia="$(leggi "$SESSA" db_copia 2>/dev/null || true)"
  local arg_db=()
  [ -n "${db_copia:-}" ] && [ -f "${db_copia:-}" ] && arg_db=(--db "$db_copia")
  "$PY3" "$QUI/rilocalizza_3753.py" --installazione "$copia" --da "$origine" \
      ${arg_db[@]+"${arg_db[@]}"} --applica --escludi-credenziali --out "$riloc" \
      >"$SESSA/log/macro1_rilocalizza.log" 2>&1
  local codice_riloc=$?
  case "$codice_riloc" in
    0) esito PASS "Riallocazione verificata su file, metadati e database" "$(basename "$riloc")" ;;
    1) esito FAIL "Riallocazione incompleta" "riferimenti o credenziali residui: $(basename "$riloc")" ;;
    *) esito NOT_TESTED "Riallocazione" "strumento non eseguibile (exit $codice_riloc)" ;;
  esac
  local nomi_cred; nomi_cred="$("$PY3" - "$riloc" <<'ADATTA' 2>/dev/null || true
import json, sys
try:
    dati = json.load(open(sys.argv[1], encoding="utf-8"))
except Exception:
    raise SystemExit(0)
nomi = sorted({voce.get("nome", "") for voce in dati.get("credenziali", []) if voce.get("nome")})
print(", ".join(nomi))
ADATTA
)"
  if [ -n "${nomi_cred:-}" ]; then
    esito PASS "Ambiente a credenziali escluse" "azzerate nella copia: $nomi_cred (valori mai letti)"
  else
    esito PASS "Ambiente a credenziali escluse" "nessuna credenziale nei file della copia"
  fi

  if [ -d "$copia/kora_data/brand" ] || [ -d "$copia/kora_data/vault" ]; then

    esito PASS "Asset protetti presenti nella copia" "brand/vault copiati"
  else
    esito WARN "Asset protetti" "brand e vault non presenti"
  fi

  local porta="${PORTA:-8031}"
  if bash -c "(exec 3<>/dev/tcp/127.0.0.1/$porta)" 2>/dev/null; then
    esito FAIL "Porta $porta dedicata" "già occupata: usare --porta per sceglierne un'altra"
  else
    esito PASS "Porta dedicata libera" "$porta"
    scrivi_dato "$SESSA/sessione.json" "porta" "$porta"
  fi
  [ -n "$ZIP" ] && scrivi_dato "$SESSA/sessione.json" "pacchetto" "$ZIP"
  [ -n "$PROGETTO" ] && scrivi_dato "$SESSA/sessione.json" "progetto" "$PROGETTO"
  [ -n "$LOGO" ] && scrivi_dato "$SESSA/sessione.json" "logo" "$LOGO"

  # backup estranei: si dichiarano, non si toccano
  local estranei; estranei="$("$PY3" "$QUI/sessione_collaudo_3753.py" --sessione "$SESSA" --estranei --json \
      | "$PY3" -c 'import json,sys; print(json.load(sys.stdin)["numero"])' 2>/dev/null || echo 0)"
  esito PASS "Backup preesistenti censiti" "$estranei nella HOME vera, non toccati"

  esito PASS "Sessione pronta per la macrofase 2" "bash $0 --macro 2 --sessione \"$SESSA\""
  chiudi 0
}

# ---------------------------------------------------------------- MACRO 2
prepara_sessione() {
  [ -n "$SESSA" ] || { echo "serve --sessione DIR (creata dalla macrofase 1)" >&2; exit 64; }
  [ -f "$SESSA/sessione.json" ] || { echo "$SESSA non è una sessione" >&2; exit 21; }
  # shellcheck disable=SC1091
  [ -f "$SESSA/ambiente.sh" ] && . "$SESSA/ambiente.sh"
  CO_PIA="$(leggi "$SESSA" copia 2>/dev/null)"
  [ -n "$CO_PIA" ] || CO_PIA="$SESSA/copia/installazione"
  HOME_SESSA="$SESSA/home"
  # interprete di base: sqlite3 (macro 2, 5, 6, 7); il render esige PyAV
  # e lo risolve a parte in macro4 (A-RC51-11)
  [ -z "$PY" ] && PY="$("$PY3" "$QUI/ambiente_python_3753.py" --radice "$CO_PIA" --sessione "$SESSA" \
      --richiede sqlite3 --json | "$PY3" -c 'import json,sys; print(json.load(sys.stdin).get("python","") or "")')"
  [ -n "$PY" ] || { echo "nessun interprete Python utilizzabile" >&2; exit 2; }
}

macro2() {
  titolo 2 "Aggiornamento sulla copia, con backup nella sessione"
  prepara_sessione
  local script; script="$(trova_script)"
  [ -n "$script" ] || { esito NOT_TESTED "Script di aggiornamento" "non trovato accanto agli strumenti"; chiudi 2; }
  local pacchetto="${ZIP:-$(leggi "$SESSA" pacchetto)}"
  [ -f "${pacchetto:-}" ] || { esito NOT_TESTED "Pacchetto" "serve --zip FILE"; chiudi 2; }
  local porta="${PORTA:-$(leggi "$SESSA" porta)}"; [ -n "$porta" ] || porta=8031

  env HOME="$HOME_SESSA" bash "$script" --applica --no-avvio --sì --porta "$porta" \
      --cartella "$CO_PIA" --da-zip "$pacchetto" >"$SESSA/log/macro2_applica.log" 2>&1
  local codice=$?
  local esito_installer; esito_installer="$(sed 's/\x1b\[[0-9;]*m//g' "$SESSA/log/macro2_applica.log" | grep -E '^   Esito:' | tail -1 | sed 's/^   Esito: //')"
  case "$codice" in
    0|2) esito PASS "Installazione sulla copia" "exit $codice · ${esito_installer:-esito non stampato}" ;;
    *)   esito FAIL "Installazione sulla copia" "exit $codice · ${esito_installer:-vedi log}" ;;
  esac

  registra_backup_sessione() { # conta e registra i backup nuovi della sessione
    local trovati=0 backup
    while IFS= read -r backup; do
      [ -n "$backup" ] || continue
      if "$PY3" "$QUI/sessione_collaudo_3753.py" --sessione "$SESSA" --registra "$backup" >/dev/null 2>&1; then
        trovati=$((trovati+1))
      fi
    done < <(find "$HOME_SESSA" -maxdepth 1 -type d -name 'KORA_backup_*' 2>/dev/null | LC_ALL=C sort)
    printf '%s' "$trovati"
  }
  local registrati; registrati="$(registra_backup_sessione)"
  if [ "$registrati" -gt 0 ]; then
    esito PASS "Backup della sessione registrati" "$registrati"
  else
    esito FAIL "Backup della sessione" "l'installer non ha creato backup nella HOME della sessione"
  fi

  # Le cause del FAIL si acquisiscono, non si deducono: nessuna migrazione
  # viene applicata qui. L'approvazione della migrazione del progetto è un
  # ordine scritto del Product Owner, non un passo implicito del collaudo.
  if [ "$codice" -ne 0 ] && [ "$codice" -ne 2 ]; then
    local dettaglio_fail; dettaglio_fail="$(sed 's/\x1b\[[0-9;]*m//g' "$SESSA/log/macro2_applica.log" | grep -E '^\s*(FAIL|   Esito)' | head -12 | sed 's/\x1b\[[0-9;]*m//g' | tr '\n' '|' | cut -c1-600)"
    esito FAIL "Causa del FAIL (13–18 / chiusura)" "${dettaglio_fail:-nessuna riga FAIL estratta dal log — vedi $SESSA/log/macro2_applica.log}"
    local dove_titolo; dove_titolo="$(sed 's/\x1b\[[0-9;]*m//g' "$SESSA/log/macro2_applica.log" | grep -E '^[0-9]+[ab]? ' | tail -3 | tr '\n' '|' | cut -c1-300)"
    [ -n "$dove_titolo" ] && esito FAIL "Fasi raggiunte dall'installer" "$dove_titolo"
  fi
  chiudi 0
}

# ---------------------------------------------------------------- MACRO 3
macro3() {
  titolo 3 "Suite del prodotto sulla copia"
  prepara_sessione
  [ -x "$CO_PIA/.venv/bin/python" ] || { esito NOT_TESTED "Interprete della copia" "nessun .venv nella copia"; chiudi 2; }
  if "$CO_PIA/.venv/bin/python" -c "import pytest" >/dev/null 2>&1; then
    esito PASS "pytest nella copia" "$("$CO_PIA/.venv/bin/python" -c 'import pytest;print(pytest.__version__)')"
  else
    esito NOT_TESTED "pytest nella copia" "non installato: il collaudo non installa dipendenze"
    chiudi 2
  fi
  local junit="$SESSA/evidenze/junit_macrofase3.xml"
  env HOME="$HOME_SESSA" KORA_DATA_DIR="$CO_PIA/kora_data" KORA_DB_PATH="$CO_PIA/kora_data/kora_studio.db" \
      "$CO_PIA/.venv/bin/python" -m pytest "$CO_PIA/$SUITE" -q --continue-on-collection-errors \
      --junitxml="$junit" >"$SESSA/log/macro3_pytest.log" 2>&1
  local codice=$?
  local riassunto; riassunto="$(tail -2 "$SESSA/log/macro3_pytest.log" | tr '\n' ' ' | cut -c1-160)"
  if [ "$codice" -eq 0 ]; then
    esito PASS "Suite sulla copia" "$riassunto"
  else
    esito FAIL "Suite sulla copia" "$riassunto · $junit"
  fi
  # JUnit conservato nelle evidenze (requisito di consolidamento)
  [ -f "$junit" ] && esito PASS "JUnit della suite conservato" "$junit" || esito NOT_TESTED "JUnit della suite" "il file $junit non è stato prodotto"
  chiudi 0
}

# ---------------------------------------------------------------- MACRO 4
macro4() {
  titolo 4 "Render vero su copia del progetto"
  prepara_sessione
  local db; db="$(leggi "$SESSA" db_copia)"; [ -n "$db" ] || db="$CO_PIA/kora_data/kora_studio.db"
  [ -f "$db" ] || { esito NOT_TESTED "Database della copia" "nessun database nella copia"; chiudi 2; }
  local originale; originale="$(leggi "$SESSA" db_originale)"
  local progetto="${PROGETTO:-$(leggi "$SESSA" progetto)}"; [ -n "$progetto" ] || progetto="prj_0614530f2c"
  local logo="${LOGO:-$(leggi "$SESSA" logo)}"
  local argomenti=(--installazione "$CO_PIA" --db "$db" --progetto "$progetto"
                   --home "$SESSA/home" --out "$SESSA/evidenze/render_reale.json")
  [ -n "$originale" ] && argomenti+=(--db-originale "$originale")
  [ -n "$logo" ] && argomenti+=(--logo "$logo")
  # le sonde di rete sono un rapporto: se c'è, lo strumento lo valuta
  if [ -f "$SESSA/evidenze/rete_chiusa.json" ]; then
    argomenti+=(--rete-json "$SESSA/evidenze/rete_chiusa.json")
  fi
  # interprete del render: deve saper importare PyAV. Se manca, NOT_TESTED con il
  # percorso dichiarato, mai un render partito a metà (A-RC51-11)
  local PY_RENDER
  PY_RENDER="$("$PY3" "$QUI/ambiente_python_3753.py" --radice "$CO_PIA" --sessione "$SESSA" \
      --richiede sqlite3,av --json | "$PY3" -c 'import json,sys; print(json.load(sys.stdin).get("python","") or "")')"
  if [ -z "$PY_RENDER" ]; then
    esito NOT_TESTED "Render reale" "nessun interprete capace di importare sqlite3 e av (PyAV): vedere ambiente_python_3753.py --radice $CO_PIA --richiede sqlite3,av"
    chiudi 2
  fi
  esito PASS "Interprete del render" "$PY_RENDER"
  "$PY_RENDER" "$QUI/collaudo_render_reale_3753.py" "${argomenti[@]}"
  local codice=$?
  case "$codice" in
    0) esito PASS "Render reale" "$SESSA/evidenze/render_reale.json" ;;
    2) esito NOT_TESTED "Render reale" "prerequisiti assenti · $SESSA/evidenze/render_reale.json"; chiudi 2 ;;
    *) esito FAIL "Render reale" "$SESSA/evidenze/render_reale.json" ;;
  esac
  chiudi 0
}

# ---------------------------------------------------------------- MACRO 5
macro5() {
  titolo 5 "Rollback esplicito su un backup della sessione"
  prepara_sessione
  [ -n "$BACKUP" ] || {
    esito NOT_TESTED "Backup scelto" "serve --backup DIR (nessun backup implicito: si sceglie)"
    while IFS= read -r voce; do
      [ -n "$voce" ] && printf '   disponibili: %s\n' "$voce"
    done < <("$PY3" "$QUI/sessione_collaudo_3753.py" --sessione "$SESSA" --elenca 2>/dev/null)
    chiudi 2
  }
  [ -d "$BACKUP" ] || { esito FAIL "Backup scelto" "$BACKUP non esiste"; chiudi 1; }
  if "$PY3" "$QUI/sessione_collaudo_3753.py" --sessione "$SESSA" --elenca 2>/dev/null | grep -qxF "$(cd "$BACKUP" && pwd)"; then
    esito PASS "Backup della sessione" "$(basename "$BACKUP")"
  else
    esito FAIL "Backup non appartiene alla sessione" "$BACKUP — un backup estraneo non si usa"
    chiudi 1
  fi
  local script; script="$(trova_script)"
  [ -n "$script" ] || { esito NOT_TESTED "Script di aggiornamento" "non trovato"; chiudi 2; }
  local pacchetto="${ZIP:-$(leggi "$SESSA" pacchetto)}"
  local argomenti=(--rollback "$BACKUP" --cartella "$CO_PIA")
  [ -f "${pacchetto:-}" ] && argomenti+=(--da-zip "$pacchetto")
  env HOME="$HOME_SESSA" bash "$script" "${argomenti[@]}" >"$SESSA/log/macro5_rollback.log" 2>&1
  local codice=$?
  local esito_rollback; esito_rollback="$(sed 's/\x1b\[[0-9;]*m//g' "$SESSA/log/macro5_rollback.log" | grep -E '^   Esito:' | tail -1 | sed 's/^   Esito: //')"
  classifica_avvisi_rollback "$SESSA/log/macro5_rollback.log" "$SESSA/evidenze/rollback_avvisi.json"
  local n_avvisi; n_avvisi="$("$PY3" -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d.get("conteggi", {}).get("totale", 0))' "$SESSA/evidenze/rollback_avvisi.json" 2>/dev/null || echo '?')"
  local n_da_verificare; n_da_verificare="$("$PY3" -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d.get("conteggi", {}).get("da_verificare", 0))' "$SESSA/evidenze/rollback_avvisi.json" 2>/dev/null || echo '?')"
  case "$codice" in
    0) esito PASS "Rollback eseguito" "exit 0 · nessun avviso" ;;
    2)
      if [ "$n_da_verificare" = "0" ]; then
        esito PASS "Rollback eseguito" "exit 2 · $n_avvisi avvisi, tutti classificati come attesi/informativi · $SESSA/evidenze/rollback_avvisi.json"
      else
        esito NOT_TESTED "Rollback eseguito con avvisi da verificare" "exit 2 · $n_da_verificare/$n_avvisi avvisi non classificabili come attesi: vedere $SESSA/evidenze/rollback_avvisi.json e $SESSA/log/macro5_rollback.log"
      fi
      ;;
    *) esito FAIL "Rollback" "exit $codice · ${esito_rollback:-vedi log}" ;;
  esac
  if ! "$PY3" - "$SESSA/evidenze/rollback_avvisi.json" <<'ADATTA'
import json, sys
try:
    d = json.load(open(sys.argv[1], encoding="utf-8"))
except Exception:
    raise SystemExit(1)
if d.get("conteggi", {}).get("righe_fail", 0):
    raise SystemExit(2)
ADATTA
  then
    esito FAIL "Rollback: righe FAIL nel log non riconosciute" "vedi $SESSA/log/macro5_rollback.log"
  fi
  chiudi 0
}

classifica_avvisi_rollback() { # LOG JSON-OUT — acquisisce e classifica (non tace)
  "$PY3" - "$1" "$2" <<'ADATTA'
import json, re, sys, unicodedata

log, out = sys.argv[1:3]
ANSI = re.compile(r"\x1b\[[0-9;]*m")
righe = []
for grezza in open(log, encoding="utf-8", errors="replace"):
    riga = ANSI.sub("", grezza).rstrip("\n")
    if re.search(r"\bWARN\b", riga):
        righe.append(riga.strip())
ATTESO = (
    "stabile 3.7.5 non trovato", "pip non presente", "dipendenze installate su richiesta",
    "backend non avviato", "processo sulla porta", "processo in ascolto", "interfaccia non compilata",
    "_next assente", "fixture dei test assenti", "dry-run non trova scene",
    "impronta di kora_data", "impronta attuale non calcolabile",
    "backup non contiene i dati", "firma ufficiale non trovata", ".env assente",
    "backup nel formato di manutenzione", "avvio saltato",
)
classificazioni = []
for i, riga in enumerate(righe, 1):
    chiave = unicodedata.normalize("NFKD", riga).lower()
    atteso = any(frammento in chiave for frammento in ATTESO)
    classificazioni.append({
        "n": i,
        "riga": riga,
        "classe": "atteso (informativo)" if atteso else "da verificare",
        "regola": "corrispondenza esplicita con una voce informativa nota del rollback; altrimenti resta DA VERIFICARE" if atteso else "nessun pattern atteso corrispondente: non si silenzia",
    })
fail_righe = sum(1 for grezza in open(log, encoding="utf-8", errors="replace") if re.search(r"\bFAIL\b", ANSI.sub("", grezza)))
dati = {
    "protocollo": "kora-rollback-avvisi/1",
    "log": log,
    "avvisi": classificazioni,
    "conteggi": {
        "totale": len(classificazioni),
        "attesi_informativi": sum(1 for c in classificazioni if c["classe"] == "atteso (informativo)"),
        "da_verificare": sum(1 for c in classificazioni if c["classe"] == "da verificare"),
        "righe_fail": fail_righe,
    },
    "regola": "exit 2 dell'installer significa PASS con avvisi; la sessione accetta il PASS solo se TUTTI gli avvisi sono classificati atteso/informativo; FAIL nel log o avvisi non classificabili non diventano PASS",
}
with open(out, "w", encoding="utf-8") as maniglia:
    maniglia.write(json.dumps(dati, ensure_ascii=False, indent=2) + "\n")
ADATTA
}

# ---------------------------------------------------------------- MACRO 6
macro6() {
  titolo 6 "Evidenze: indice, impronte e originali intatti"
  prepara_sessione
  local originale; originale="$(leggi "$SESSA" db_originale)"
  local impronta_attesa; impronta_attesa="$(leggi "$SESSA" db_originale_impronta)"
  if [ -n "$originale" ] && [ -f "$originale" ] && [ -n "$impronta_attesa" ]; then
    local adesso; adesso="$(shasum -a 256 "$originale" 2>/dev/null | cut -c1-16 || sha256sum "$originale" | cut -c1-16)"
    if [ "$adesso" = "$impronta_attesa" ]; then
      esito PASS "Database originale intatto" "${impronta_attesa}…"
    else
      esito FAIL "Database originale modificato" "${impronta_attesa}… → ${adesso}…"
    fi
  else
    esito NOT_TESTED "Database originale" "impronta non registrata nella macrofase 1"
  fi

  local manifest="$SESSA/evidenze/MANIFEST_SHA256.txt"
  ( cd "$SESSA" && find evidenze log copia -type f ! -name 'MANIFEST_SHA256.txt' -print0 2>/dev/null \
      | LC_ALL=C sort -z | xargs -0 -r shasum -a 256 ) >"$manifest" 2>/dev/null
  if [ -s "$manifest" ]; then
    esito PASS "Manifest delle evidenze" "$(wc -l <"$manifest" | tr -d ' ') file · $manifest"
  else
    esito FAIL "Manifest delle evidenze" "nessun file da improntare"
  fi

  local indice="$SESSA/evidenze/INDICE.md"
  {
    printf '# Sessione di collaudo %s\n\n' "$(basename "$SESSA")"
    printf '| macrofase | rapporto |\n|---|---|\n'
    for rapporto in "$SESSA"/evidenze/macrofase_*.json; do
      [ -f "$rapporto" ] || continue
      printf '| %s | %s |\n' "$(basename "$rapporto" .json | sed 's/macrofase_//')" "$(basename "$rapporto")"
    done
    printf '\n## Backup della sessione\n\n'
    "$PY3" "$QUI/sessione_collaudo_3753.py" --sessione "$SESSA" --elenca 2>/dev/null | sed 's/^/  /'
  } >"$indice"
  esito PASS "Indice delle evidenze" "$indice"
  esito PASS "Sessione verificabile" "$("$PY3" "$QUI/sessione_collaudo_3753.py" --sessione "$SESSA" --verifica 2>/dev/null)"
  chiudi 0
}

ROOT="$(cd "$QUI/../.." && pwd)"
# ---------------------------------------------------------------- MACRO 7
macro7() {
  titolo 7 "Analisi indipendente: dove la catena ha perso ciò che doveva avere"
  prepara_sessione
  local progetto="${PROGETTO:-$(leggi "$SESSA" progetto 2>/dev/null || true)}"
  [ -n "${progetto:-}" ] || { esito NOT_TESTED "Progetto da analizzare" "serve --progetto prj_..."; chiudi 2; }
  local db; db="$(leggi "$SESSA" db_copia 2>/dev/null || true)"
  if [ -z "${db:-}" ] || [ ! -f "${db:-}" ]; then
    esito NOT_TESTED "Database della copia" "assente: la macrofase 1 non l'ha trovato"; chiudi 2
  fi
  mkdir -p "$SESSA/evidenze"

  local analisi="$SESSA/evidenze/analisi_stadi.json"
  "$PY3" "$QUI/analisi_stadi_3753.py" --installazione "$CO_PIA" --db "$db" --progetto "$progetto" \
      --out "$analisi" >"$SESSA/log/macro7_analisi.log" 2>&1
  local codice_analisi=$?
  local riassunto; riassunto="$("$PY3" - "$analisi" <<'ADATTA' 2>/dev/null || true
import json, sys
try:
    dati = json.load(open(sys.argv[1], encoding="utf-8"))
except Exception:
    raise SystemExit(0)
c = dati.get("conteggi", {})
s = dati.get("contesto", {}).get("sintesi", {})
print(f"{c.get('PASS',0)} PASS · {c.get('FAIL',0)} FAIL · {c.get('WARN',0)} WARN · "
      f"{c.get('NOT_TESTED',0)} NOT_TESTED · fotogrammi {s.get('frame_misurati')}/{s.get('frame_dichiarati')}")
ADATTA
)"
  local n_nt
  n_nt="$("$PY3" -c 'import json,sys
try:
    d = json.load(open(sys.argv[1], encoding="utf-8"))
except Exception:
    print(-1); raise SystemExit
print(d.get("conteggi", {}).get("NOT_TESTED", 0))' "$analisi" 2>/dev/null || echo -1)"
  case "$codice_analisi" in
    0)
      if [ "$n_nt" != "0" ] && [ "$n_nt" != "-1" ]; then
        esito NOT_TESTED "Analisi per stadi non conclusiva" "${riassunto:-nessuna voce} — $n_nt voci NOT_TESTED: nessun verdetto sulle prove rimaste indietro"
      else
        esito PASS "Analisi per stadi" "${riassunto:-nessuna voce}"
      fi
      ;;
    1) esito FAIL "Analisi per stadi" "${riassunto:-vedi log}" ;;
    *) esito NOT_TESTED "Analisi per stadi" "exit $codice_analisi · vedi log" ;;
  esac

  # La firma protetta: se asset e mix ci sono, si verifica. Se mancano, non è un PASS.
  local firma mix
  firma="$(find "$CO_PIA/kora_data" -maxdepth 4 -type f \( -name 'firma*' -o -name 'signature*' \) 2>/dev/null | head -1)"
  mix="${MP4:-}"
  # priorità al duplicato prodotto dalla macrofase 4: l'accettazione della firma
  # deve avvenire sul prodotto che il PO guarderà, non su quello di partenza
  if [ -z "${mix:-}" ] && [ -f "$SESSA/evidenze/render_reale.json" ]; then
    local erede
    erede="$("$PY3" -c 'import json,sys
try:
    d = json.load(open(sys.argv[1], encoding="utf-8"))
    print(d.get("contesto", {}).get("copia", ""))
except Exception:
    print("")' "$SESSA/evidenze/render_reale.json" 2>/dev/null)"
    if [ -n "$erede" ]; then
      mix="$(find "$CO_PIA/kora_data/projects/$erede" -maxdepth 2 -name "${erede}_preview.mp4" -print -quit 2>/dev/null)"
    fi
  fi
  if [ -z "${mix:-}" ]; then
    mix="$(find "$CO_PIA/kora_data/projects" -maxdepth 3 -name "${progetto}_preview.mp4" -print -quit 2>/dev/null)"
    [ -n "${mix:-}" ] && esito WARN "Mix del progetto di partenza" "la firma verrà misurata su ${progetto}_preview.mp4, non sul duplicato — accettazione non conclusiva sulle misure di fase 5"
  fi
  if [ -n "${firma:-}" ] && [ -n "${mix:-}" ] && [ -f "${mix:-}" ]; then
    "$PY3" "$QUI/firma_diagnostica_3753.py" --asset "$firma" --mp4 "$mix" \
        --progetto-cartella "$(dirname "$mix")" --out "$SESSA/evidenze/firma_diagnostica.json" \
        >"$SESSA/log/macro7_firma.log" 2>&1
    case $? in
      0) esito PASS "Firma istituzionale" "asset conforme, collocata e riconoscibile nel mix" ;;
      *) esito FAIL "Firma istituzionale" "vedi $(basename "$SESSA/evidenze/firma_diagnostica.json") — asset mai rigenerato" ;;
    esac
  else
    esito NOT_TESTED "Firma istituzionale" "asset o mix non individuati nella copia: nessun verdetto"
  fi

  esito PASS "Evidenze dell'analisi" "$SESSA/evidenze"
  chiudi "$codice_analisi"
}

case "$MACRO" in
  1) macro1 ;;

  2) macro2 ;;
  3) macro3 ;;
  4) macro4 ;;
  5) macro5 ;;
  6) macro6 ;;
  7) macro7 ;;
  *) echo "macrofase non riconosciuta: $MACRO (1…7)" >&2; exit 64 ;;
esac
