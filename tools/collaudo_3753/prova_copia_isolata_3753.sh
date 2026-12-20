#!/usr/bin/env bash
# =============================================================================
#  KORA STUDIO 3.7.5.3 — prova della copia isolata (addendum correttivo RC)
#  ---------------------------------------------------------------------------
#  Verifica, su una COPIA finta, le quattro cose che l'addendum corregge:
#
#   1. non interferenza: con un processo estraneo sulla porta operativa (8020)
#      lo script si ferma SENZA inviargli alcun segnale e senza toccare il codice;
#   2. applicazione sulla copia con --no-avvio e porta dedicata (8021), senza
#      start.sh/setup.sh: nessuna dipendenza installata o aggiornata;
#   3. rollback realmente verificabile: l'albero del codice torna identico
#      byte per byte a quello di partenza;
#   4. nessun riferimento assoluto dalla copia all'installazione in uso.
#
#  Uso:
#    bash tools/collaudo_3753/prova_copia_isolata_3753.sh [--zip FILE] [--out DIR] \
#         [--installazione-in-uso PERCORSO]
#
#  Non tocca /home/user/OpenMontage (a parte la lettura), non tocca alcuna
#  installazione reale: lavora in una cartella temporanea e cancella solo ciò
#  che ha creato lui (i backup di prova sotto $HOME).
# =============================================================================
set -uo pipefail

# la prova vive sia nel repository sia dentro il pacchetto (collaudo/): i percorsi
# si cercano, non si danno per scontati.
QUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
trova() { for candidato in "$@"; do [ -e "$candidato" ] && { printf '%s' "$candidato"; return 0; }; done; return 1; }
RADICE="$(cd "$QUI/../.." 2>/dev/null && pwd || printf '%s' "$QUI")"
SCRIPT="${SCRIPT:-$(trova "$QUI/aggiorna_kora_3.7.5.3.sh" "$QUI/../aggiorna_kora_3.7.5.3.sh" "$RADICE/aggiorna_kora_3.7.5.3.sh")}"
ZIP="${ZIP:-$(trova "$RADICE/consegna_3.7.5.3/KORA_3.7.5.3_aggiornamento_macOS_Intel.zip" \
                    "$QUI/../KORA_3.7.5.3_aggiornamento_macOS_Intel.zip" \
                    "$QUI/../consegna_3.7.5.3/KORA_3.7.5.3_aggiornamento_macOS_Intel.zip")}"
OUT="${TMPDIR:-/tmp}/prova_copia_isolata_3753"
IN_USO=""
PORTA_PROVA=8021
PORTA_OPERATIVA=8020

while [ $# -gt 0 ]; do
  case "$1" in
    --zip) ZIP="${2:-}"; shift 2 ;;
    --script) SCRIPT="${2:-}"; shift 2 ;;
    --out) OUT="${2:-}"; shift 2 ;;
    --installazione-in-uso) IN_USO="${2:-}"; shift 2 ;;
    -h|--help) sed -n '2,27p' "$0"; exit 0 ;;
    *) echo "opzione non riconosciuta: $1" >&2; exit 1 ;;
  esac
done

[ -f "${ZIP:-}" ] || { echo "pacchetto assente: usa --zip FILE" >&2; exit 1; }
[ -f "${SCRIPT:-}" ] || { echo "script di aggiornamento assente: usa --script FILE" >&2; exit 1; }
mkdir -p "$OUT"
LOG="$OUT/prova.log"
: >"$LOG"
ESITI="$OUT/esiti.tsv"
: >"$ESITI"
PASS=0; FAIL=0

esito() { # PASS|FAIL testo dettaglio
  printf '%-4s %s%s\n' "$1" "$2" "${3:+ · $3}" | tee -a "$LOG"
  printf '%s\t%s\t%s\n' "$1" "$2" "${3:-}" >>"$ESITI"
  case "$1" in PASS) PASS=$((PASS+1)) ;; FAIL) FAIL=$((FAIL+1)) ;; esac
}
sha256() {
  if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | awk '{print $1}'
  else sha256sum "$1" | awk '{print $1}'; fi
}
porta_libera() { # porta → 0 se nessuno ascolta
  if command -v lsof >/dev/null 2>&1; then
    [ -z "$(lsof -nP -iTCP:"$1" -sTCP:LISTEN -t 2>/dev/null)" ]
  else
    (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null && return 1 || return 0
  fi
}
impronta_codice() { # dir → impronta stabile dell'albero del codice (nomi + sha)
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

PY_INST="$(trova "$RADICE/.venv/bin/python" "$QUI/../.venv/bin/python" "$(command -v python3 2>/dev/null || true)")"
[ -n "$PY_INST" ] || { echo "nessun interprete python disponibile" >&2; exit 1; }

LAVORO="$(mktemp -d "${TMPDIR:-/tmp}/copiaisolata3753.XXXXXX")"
FINTA="$LAVORO/installazione_finta"
ASSETS_IN_USO="$LAVORO/installazione_in_uso"
DUMMY_PID=""
BACKUP_PRIMA=""
BACKUP_APPLICA=""
pulizia() {
  [ -n "$DUMMY_PID" ] && kill -TERM "$DUMMY_PID" 2>/dev/null
  # via solo i backup creati da questa prova
  for d in "$BACKUP_PRIMA" "$BACKUP_APPLICA"; do
    case "$d" in "$HOME"/KORA_backup_3.7.5.3_*) rm -rf "$d" ;; esac
  done
  rm -rf "$LAVORO"
}
trap pulizia EXIT

echo "== prova della copia isolata · pacchetto $(basename "$ZIP")" | tee -a "$LOG"

# ---------------------------------------------------------------- 0. ambiente
if porta_libera "$PORTA_PROVA"; then
  esito PASS "Porta $PORTA_PROVA libera" "porta dedicata alla copia"
else
  esito FAIL "Porta $PORTA_PROVA già occupata" "la prova non può partire"
  exit 1
fi
if porta_libera "$PORTA_OPERATIVA"; then
  echo "   nota: la porta $PORTA_OPERATIVA è libera in questa sandbox; il controllo di non interferenza usa comunque un finto backend" | tee -a "$LOG"
fi

# ------------------------------------------- 1. installazione finta (partenza)
mkdir -p "$FINTA/assets/kora/audio" "$FINTA/kora_data/brand/sonic_signature" "$ASSETS_IN_USO/kora_data/brand/sonic_signature"
mkdir -p "$ASSETS_IN_USO/assets/kora/audio"
printf 'kora-data-dell-installazione-in-uso\n' >"$ASSETS_IN_USO/kora_data/brand/sonic_signature/kora_sonic_signature.mp3"
ORIGINE=""
if [ -d "$RADICE/.git" ]; then
  mkdir -p "$LAVORO/pre"
  git -C "$RADICE" archive a68ac49 2>/dev/null | tar -x -C "$LAVORO/pre" 2>/dev/null && ORIGINE="$LAVORO/pre"
fi
[ -n "$ORIGINE" ] || ORIGINE="$RADICE"
for d in kora_studio lib tools pipeline_defs schemas skills styles tests; do
  [ -d "$ORIGINE/$d" ] && cp -R "$ORIGINE/$d" "$FINTA/$d"
done
for f in start.sh setup.sh verifica.sh requirements.txt requirements-dev.txt README.md config.yaml; do
  [ -f "$ORIGINE/$f" ] && cp -p "$ORIGINE/$f" "$FINTA/$f"
done
# la versione di partenza è quella del codice copiato: non si inventa
if [ -f "$ORIGINE/VERSIONE" ]; then cp -p "$ORIGINE/VERSIONE" "$FINTA/VERSIONE"
elif [ -f "$ORIGINE/kora_studio/installer/VERSIONE" ]; then cp -p "$ORIGINE/kora_studio/installer/VERSIONE" "$FINTA/VERSIONE"
elif [ -f "$ORIGINE/kora_studio/versione.py" ]; then
  "$PY_INST" -c "import re,sys\nprint(re.search(r'VERSIONE *= *[\"\x27]([^\"\x27]+)', open(sys.argv[1]).read()).group(1))" \
      "$ORIGINE/kora_studio/versione.py" >"$FINTA/VERSIONE"
else
  printf '0.0.0\n' >"$FINTA/VERSIONE"
fi
VERSIONE_PRIMA="$(tr -d '[:space:]' <"$FINTA/VERSIONE")"
# la .venv della copia: nella sandbox è un collegamento all'ambiente di collaudo;
# sul Mac la procedura ne crea una vera DENTRO la copia (mai quella in uso).
ln -sfn "$RADICE/.venv" "$FINTA/.venv"
printf 'firma-di-prova-non-ufficiale\n' >"$FINTA/kora_data/brand/sonic_signature/kora_sonic_signature.mp3"
printf '{"file": "kora_sonic_signature.mp3", "voce": "prova"}\n' >"$FINTA/kora_data/brand/sonic_signature/meta.json"
printf 'KORA_TEST=1\n' >"$FINTA/.env"
"$PY_INST" - "$FINTA/kora_data/kora_studio.db" <<'PY' 2>>"$LOG"
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
c.execute("CREATE TABLE projects (id TEXT PRIMARY KEY, title TEXT, storyboard_json TEXT, current_version INTEGER)")
c.execute("INSERT INTO projects VALUES (?,?,?,?)", ("prj_5a32d5e07a", "Progetto di prova", "{}", 6))
c.commit(); c.close()
PY
FINTA="$(cd "$FINTA" && pwd)"
IMPRONTA_PRIMA="$(impronta_codice "$FINTA")"
FIRMA_PRIMA_SHA="$(sha256 "$FINTA/kora_data/brand/sonic_signature/kora_sonic_signature.mp3")"
DATI_PRIMA_SHA="$(sha256 "$FINTA/kora_data/kora_studio.db")"
esito PASS "Installazione finta pronta" "codice $VERSIONE_PRIMA · impronta ${IMPRONTA_PRIMA:0:12}…"

# ------------------------------- 2. NON interferenza con il backend operativo
PORTA_ASCOLTO="$(mktemp -d "$LAVORO/dummy.XXXXXX")"
( cd "$PORTA_ASCOLTO" && exec "$PY_INST" -m http.server "$PORTA_OPERATIVA" --bind 127.0.0.1 >/dev/null 2>&1 ) &
DUMMY_PID=$!
for _ in 1 2 3 4 5 6 7 8 9 10; do porta_libera "$PORTA_OPERATIVA" || break; sleep 0.5; done
if porta_libera "$PORTA_OPERATIVA"; then
  esito FAIL "Il finto backend sulla porta $PORTA_OPERATIVA non è partito" "--"
else
  esito PASS "Finto backend operativo in ascolto" "porta $PORTA_OPERATIVA · pid $DUMMY_PID"
fi
BASHPID_PRIMA="$DUMMY_PID"
"${BASH:-bash}" "$SCRIPT" --applica --no-avvio --sì \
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
BACKUP_PRIMA="$("$(command -v python3 || echo python3)" - "$OUT/applica_senza_porta.log" <<'PY' 2>/dev/null
import re, sys
testo = open(sys.argv[1], encoding="utf-8", errors="replace").read()
m = re.findall(r"(/Users/[^\s]*/KORA_backup_3\.7\.5\.3_[0-9-]+)", testo)
print(m[-1] if m else "")
PY
)"
if [ -z "$BACKUP_PRIMA" ]; then
  BACKUP_PRIMA="$(ls -dt "$HOME"/KORA_backup_3.7.5.3_* 2>/dev/null | head -1)"
fi
kill -TERM "$DUMMY_PID" 2>/dev/null; wait "$DUMMY_PID" 2>/dev/null; DUMMY_PID=""

# ------------------------------ 3. applicazione sulla copia, porta dedicata
"${BASH:-bash}" "$SCRIPT" --applica --no-avvio --sì --porta "$PORTA_PROVA" \
      --cartella "$FINTA" --da-zip "$ZIP" >"$OUT/applica.log" 2>&1
CODICE_APPLICA=$?
VERSIONE_DOPO="$(tr -d '[:space:]' <"$FINTA/VERSIONE" 2>/dev/null)"
if [ "$VERSIONE_DOPO" = "3.7.5.3" ]; then
  esito PASS "Codice sostituito sulla copia" "VERSIONE $VERSIONE_DOPO · exit $CODICE_APPLICA"
else
  esito FAIL "Sostituzione non avvenuta" "VERSIONE ${VERSIONE_DOPO:-assente}"
fi
if grep -q 'Avvio saltato (--no-avvio)' "$OUT/applica.log"; then
  esito PASS "--no-avvio rispettato" "nessun backend avviato"
else
  esito FAIL "--no-avvio non riconosciuto nel log" "vedi applica.log"
fi
if grep -q 'setup\.sh' "$OUT/applica.log" && grep -qi 'pip install' "$OUT/applica.log"; then
  esito FAIL "Lo script ha toccato le dipendenze" "pip install nel log"
else
  esito PASS "Nessuna dipendenza installata o aggiornata" "nessun pip install nel log"
fi
if [ -d "$FINTA/tests/kora_studio" ] && [ -f "$FINTA/tests/kora_studio/test_moduloA_v22.py" ]; then
  esito PASS "Test e fixture arrivati sulla copia" "$(find "$FINTA/tests" -type f | wc -l | tr -d ' ') file"
else
  esito FAIL "Test non arrivati sulla copia" "tests/kora_studio"
fi
if [ "$(sha256 "$FINTA/kora_data/brand/sonic_signature/kora_sonic_signature.mp3")" = "$FIRMA_PRIMA_SHA" ]; then
  esito PASS "Asset della firma della copia intatto" "${FIRMA_PRIMA_SHA:0:12}…"
else
  esito FAIL "Asset della firma della copia cambiato" "--"
fi
if [ "$(sha256 "$FINTA/kora_data/kora_studio.db")" = "$DATI_PRIMA_SHA" ]; then
  esito PASS "Database della copia identico byte per byte" "${DATI_PRIMA_SHA:0:12}…"
else
  esito FAIL "Database della copia modificato" "--"
fi
if [ -f "$FINTA/tools/collaudo_3753/aggiorna_manifest.py" ] && [ -f "$FINTA/tools/collaudo_3753/confronta_rapporti.py" ]; then
  esito PASS "Strumenti 3753 presenti sulla copia" "diagnosi · confronto · manifest"
else
  esito FAIL "Strumenti 3753 assenti dalla copia" "--"
fi
BACKUP_APPLICA="$(ls -dt "$HOME"/KORA_backup_3.7.5.3_* 2>/dev/null | head -1)"

# ------------------------------------------------- 4. rollback verificabile
if [ -n "$BACKUP_APPLICA" ] && [ -d "$BACKUP_APPLICA" ]; then
  esito PASS "Backup dell'applicazione disponibile" "$(basename "$BACKUP_APPLICA")"
  "$BASH" "${RADICE}/aggiorna_kora_3.7.5.3.sh" --rollback "$BACKUP_APPLICA" \
        --cartella "$FINTA" >"$OUT/rollback.log" 2>&1
  CODICE_ROLLBACK=$?
  VERSIONE_ROLLBACK="$(tr -d '[:space:]' <"$FINTA/VERSIONE" 2>/dev/null)"
  if [ "$VERSIONE_ROLLBACK" = "$VERSIONE_PRIMA" ]; then
    esito PASS "Rollback riporta la versione di partenza" "VERSIONE $VERSIONE_ROLLBACK · exit $CODICE_ROLLBACK"
  else
    esito FAIL "Rollback non riporta la versione di partenza ($VERSIONE_PRIMA)" "VERSIONE ${VERSIONE_ROLLBACK:-assente}"
  fi
  IMPRONTA_DOPO_ROLLBACK="$(impronta_codice "$FINTA")"
  if [ "$IMPRONTA_DOPO_ROLLBACK" = "$IMPRONTA_PRIMA" ]; then
    esito PASS "Albero del codice identico a prima, byte per byte" "${IMPRONTA_DOPO_ROLLBACK:0:12}…"
  else
    esito FAIL "L'albero dopo il rollback non coincide" "prima ${IMPRONTA_PRIMA:0:12}… · dopo ${IMPRONTA_DOPO_ROLLBACK:0:12}…"
  fi
  if [ "$(sha256 "$FINTA/kora_data/brand/sonic_signature/kora_sonic_signature.mp3")" = "$FIRMA_PRIMA_SHA" ]; then
    esito PASS "Firma della copia intatta anche dopo il rollback" "${FIRMA_PRIMA_SHA:0:12}…"
  else
    esito FAIL "Firma della copia cambiata dopo il rollback" "--"
  fi
else
  esito FAIL "Nessun backup trovato per il rollback" "niente da verificare"
fi

# ------------------------------------ 5. nessun riferimento assoluto all'uso
BERSAGLIO="${IN_USO:-$ASSETS_IN_USO}"
RIFERIMENTI="$(grep -rIl --exclude-dir=.venv --exclude-dir=node_modules \
      --exclude-dir=__pycache__ --exclude-dir=logs -F "$BERSAGLIO" \
      "$FINTA/config.yaml" "$FINTA/.env" "$FINTA/kora_data" 2>/dev/null | head -20)"
if [ -z "$RIFERIMENTI" ]; then
  esito PASS "Nessun riferimento assoluto all'installazione in uso" "$(basename "$BERSAGLIO") non citato"
else
  esito FAIL "La copia cita l'installazione in uso" "$(printf '%s' "$RIFERIMENTI" | tr '\n' ' ')"
fi
if [ -f "$FINTA/config.yaml" ]; then
  ASSOLUTI="$(grep -nE "^[[:space:]]*[a-z_]+:[[:space:]]*/(Users|home|Volumes)/" "$FINTA/config.yaml" | head -5)"
  if [ -z "$ASSOLUTI" ]; then
    esito PASS "config.yaml della copia senza percorsi assoluti" "nessuna chiave con /Users o /home"
  else
    printf '   nota: percorsi assoluti in config.yaml:\n%s\n' "$ASSOLUTI" | tee -a "$LOG"
    esito FAIL "config.yaml della copia contiene percorsi assoluti" "vedi sopra"
  fi
fi

# ------------------------------------------------------------------ 6. resoconto
TOTALE=$((PASS+FAIL))
printf '\n%d controlli · %d PASS · %d FAIL\n' "$TOTALE" "$PASS" "$FAIL" | tee -a "$LOG"
"$PY_INST" - "$ESITI" "$OUT/prova.json" "$(basename "$ZIP")" "$IMPRONTA_PRIMA" <<'PY' 2>>"$LOG"
import json, sys
esiti_file, out, pacchetto, impronta = sys.argv[1:5]
voci = []
for riga in open(esiti_file, encoding="utf-8"):
    parti = riga.rstrip("\n").split("\t")
    if len(parti) >= 2:
        voci.append({"esito": parti[0], "prova": parti[1], "dettaglio": parti[2] if len(parti) > 2 else ""})
dati = {
    "protocollo": "kora-prova-copia-isolata/1",
    "versione": "3.7.5.3",
    "pacchetto": pacchetto,
    "impronta_codice_partenza": impronta,
    "pass": sum(1 for v in voci if v["esito"] == "PASS"),
    "fail": sum(1 for v in voci if v["esito"] == "FAIL"),
    "esiti": voci,
}
open(out, "w", encoding="utf-8").write(json.dumps(dati, ensure_ascii=False, indent=2) + "\n")
print("resoconto:", out)
PY
[ "$FAIL" -eq 0 ]
