#!/usr/bin/env bash
# =============================================================================
#  KORA Studio Light 3.7.5.3 — collaudo cumulativo, UNA FASE = UN COMANDO
# =============================================================================
#  Uso:
#    bash collaudo_cumulativo_3753.sh --fase 0
#    bash collaudo_cumulativo_3753.sh --fase 1 --pacchetto ~/KORA_..._rc5.zip
#    bash collaudo_cumulativo_3753.sh --fase 2 --cartella "<copia isolata>"
#    bash collaudo_cumulativo_3753.sh --fase 3 --cartella "<installazione>"
#    bash collaudo_cumulativo_3753.sh --fase 4 --db "<copia db>" --progetto prj_… --logo "<LOGO KORA.PNG>"
#    bash collaudo_cumulativo_3753.sh --fase 4 --reale --installazione "<copia>" --db "<copia db>" \
#         --db-originale "<db originale, sola lettura>" --progetto prj_0614530f2c   # render VERO
#    bash collaudo_cumulativo_3753.sh --fase 5 --db "<copia db>" --progetto prj_…
#
#  Ogni fase è autosufficiente: non richiede di aver eseguito le precedenti,
#  non installa nulla, non scarica nulla, non chiama servizi a pagamento e non
#  scrive nell'installazione protetta (apre il database in sola lettura o su
#  un'istantanea).
#
#  Esiti: PASS · FAIL · WARN · NOT_TESTED
#    PASS        eseguito qui, superato, con la prova stampata
#    FAIL        eseguito qui, non superato (codice di uscita 1)
#    WARN        eseguito con una limitazione dichiarata (non blocca)
#    NOT_TESTED  non eseguibile in questo ambiente: **non** è un PASS
#
#  Codice di uscita: 0 se nessun FAIL, 1 se almeno un FAIL, 2 se la fase non è
#  eseguibile qui (prerequisiti mancanti: la fase dichiara NOT_TESTED).
# =============================================================================
set -uo pipefail

VERSIONE="3.7.5.3"
FASE=""
CARTELLA=""
DB=""
PROGETTO=""
LOGO=""
PACCHETTO=""
OUT=""
PY=""
SESSA=""
REALE=0
INSTALLAZIONE=""
DB_ORIGINALE=""
HOME_COLLAUDO=""

PASS=0; FAIL=0; WARN=0; NT=0
RIGHE=()

while [ $# -gt 0 ]; do
  case "$1" in
    --fase)      FASE="${2:-}"; shift 2 ;;
    --cartella)  CARTELLA="${2:-}"; shift 2 ;;
    --db)        DB="${2:-}"; shift 2 ;;
    --progetto)  PROGETTO="${2:-}"; shift 2 ;;
    --logo)      LOGO="${2:-}"; shift 2 ;;
    --pacchetto) PACCHETTO="${2:-}"; shift 2 ;;
    --out)       OUT="${2:-}"; shift 2 ;;
    --python)    PY="${2:-}"; shift 2 ;;
    --sessione)  SESSA="${2:-}"; shift 2 ;;
    --reale)     REALE=1; shift ;;
    --installazione) INSTALLAZIONE="${2:-}"; shift 2 ;;
    --db-originale) DB_ORIGINALE="${2:-}"; shift 2 ;;
    --home)      HOME_COLLAUDO="${2:-}"; shift 2 ;;
    -h|--help)   sed -n '1,32p' "$0" | sed 's/^#  \{0,2\}//'; exit 0 ;;
    *) echo "opzione sconosciuta: $1" >&2; exit 64 ;;
  esac
done

if [ -z "$FASE" ]; then
  echo "Serve --fase 0|1|2|3|4|5 (una fase per comando). Vedi --help." >&2
  exit 64
fi

QUI="$(cd "$(dirname "$0")" && pwd)"
# La radice dipende da dove ci hanno messo: nel repository gli strumenti stanno in
# tools/collaudo_3753/ (due livelli sotto la radice), nel pacchetto in collaudo/
# (uno solo, accanto a VERSIONE). Due livelli fissi sbagliavano il pacchetto e la
# fase 0 dichiarava «contesto non riconosciuto» per un pacchetto sano.
RADICE="$(cd "$QUI/.." && pwd)"
if [ -f "$RADICE/VERSIONE" ] && [ -d "$RADICE/app/kora_studio" ]; then
  : # pacchetto estratto: la radice è questa
else
  RADICE="$(cd "$QUI/../.." && pwd)"
fi
[ -z "$OUT" ] && OUT="${TMPDIR:-/tmp}/kora_collaudo_fase${FASE}_$(date -u '+%Y%m%dT%H%M%SZ').json"

# L'interprete si risolve una volta per tutte le fasi: se un .venv non c'è
# (pacchetto estratto) lo strumento crea un ambiente autonomo SENZA pip, così
# nessuna dipendenza può essere installata o aggiornata (A-RC5-09).
SESSA="${SESSA:-}"
if [ -z "$PY" ]; then
  PY="$("$QUI/ambiente_python_3753.py" --radice "$RADICE" --cartella "${CARTELLA:-}" \
        --sessione "${SESSA:-}" --richiede sqlite3 --json 2>/dev/null \
        | "$(command -v python3 || echo python3)" -c 'import json,sys
try: print(json.load(sys.stdin).get("python") or "")
except Exception: print("")' 2>/dev/null)"
fi
[ -n "$PY" ] || { echo "nessun interprete Python con sqlite3: fase non eseguibile" >&2; exit 3; }

esito() { # stato · prova · dettaglio
  local stato="$1" prova="$2" dettaglio="${3:-}"
  case "$stato" in
    PASS) PASS=$((PASS+1)) ;;
    FAIL) FAIL=$((FAIL+1)) ;;
    WARN) WARN=$((WARN+1)) ;;
    NOT_TESTED) NT=$((NT+1)) ;;
  esac
  RIGHE+=("$(printf '%s\t%s\t%s' "$stato" "$prova" "$dettaglio")")
  case "$stato" in
    PASS) printf '  \033[32mPASS\033[0m       %s%s\n' "$prova" "${dettaglio:+ — $dettaglio}" ;;
    FAIL) printf '  \033[31mFAIL\033[0m       %s%s\n' "$prova" "${dettaglio:+ — $dettaglio}" ;;
    WARN) printf '  \033[33mWARN\033[0m       %s%s\n' "$prova" "${dettaglio:+ — $dettaglio}" ;;
    NOT_TESTED) printf '  \033[2mNOT_TESTED\033[0m %s%s\n' "$prova" "${dettaglio:+ — $dettaglio}" ;;
  esac
}

titolo() { printf '\n\033[1mFase %s\033[0m — %s\n' "$1" "$2"; }

scrivi_rapporto() { # codice
  local codice="$1" tsv="${TMPDIR:-/tmp}/kora_collaudo_righe_$$.tsv"
  : >"$tsv"
  for riga in ${RIGHE[@]+"${RIGHE[@]}"}; do printf '%s\n' "$riga" >>"$tsv"; done
  "$PY" - "$OUT" "$VERSIONE" "$FASE" "$codice" "$tsv" <<'PY' 2>/dev/null || true
import json, sys, os
out, versione, fase, codice, tsv = sys.argv[1:6]
righe = []
with open(tsv, encoding="utf-8") as maniglia:
    for linea in maniglia.read().splitlines():
        if not linea.strip():
            continue
        stato, prova, dettaglio = (linea.split("\t") + ["", ""])[:3]
        righe.append({"stato": stato, "prova": prova, "dettaglio": dettaglio})
conteggi = {s: sum(1 for r in righe if r["stato"] == s) for s in ("PASS", "FAIL", "WARN", "NOT_TESTED")}
os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
open(out, "w", encoding="utf-8").write(json.dumps({
    "protocollo": "kora-collaudo-fase/1",
    "versione": versione, "fase": int(fase), "codice_uscita": int(codice),
    "conteggi": conteggi, "prove": righe,
}, ensure_ascii=False, indent=2) + "\n")
PY
  printf '\n  esiti: PASS %s · FAIL %s · WARN %s · NOT_TESTED %s\n' "$PASS" "$FAIL" "$WARN" "$NT"
  printf '  rapporto: %s\n' "$OUT"
}

chiudi() { # codice
  local codice="$1"
  # il codice riflette ciò che è stato **provato**, non ciò che si sperava:
  # FAIL vince su tutto; se nulla è stato provato (solo NOT_TESTED) l'uscita è 2
  if [ "$FAIL" -gt 0 ]; then
    codice=1
  elif [ "$codice" = "0" ] && [ "$PASS" = "0" ] && [ "$NT" -gt 0 ]; then
    codice=2
  fi
  scrivi_rapporto "$codice"
  exit "$codice"
}

# =============================================================== FASE 0
fase0() {
  titolo 0 "Ambiente di collaudo: che cosa c'è davvero su questa macchina"
  if [ -x "$PY" ] || command -v "$PY" >/dev/null 2>&1; then
    esito PASS "Interprete Python" "$("$PY" -V 2>&1)"
  else
    esito FAIL "Interprete Python" "non trovato: nessuna prova può girare"
  fi
  if "$PY" -c "import pytest" >/dev/null 2>&1; then
    esito PASS "pytest disponibile" "$("$PY" -c 'import pytest; print(pytest.__version__)')"
  else
    esito WARN "pytest non disponibile" "la suite non gira qui: si dichiara, non si finge"
  fi

  # FFmpeg: la fonte di verità è il motore (`find_ffmpeg`), non il PATH
  local ffmpeg_info
  ffmpeg_info="$(cd "$RADICE" && "$PY" - "$RADICE" <<'PY' 2>/dev/null
import sys
sys.path.insert(0, sys.argv[1])
try:
    from kora_studio.media_tools import find_ffmpeg, find_ffprobe
except Exception as errore:
    print("errore", errore); raise SystemExit(0)
f = find_ffmpeg()
print("ffmpeg", f or "assente")
print("ffprobe", find_ffprobe() or "assente")
PY
)"
  local ffmpeg ffprobe
  ffmpeg="$(printf '%s\n' "$ffmpeg_info" | awk '/^ffmpeg /{ $1=""; sub(/^ /,""); print }')"
  ffprobe="$(printf '%s\n' "$ffmpeg_info" | awk '/^ffprobe /{ $1=""; sub(/^ /,""); print }')"
  if [ -n "${ffmpeg:-}" ] && [ "$ffmpeg" != "assente" ] && [ -f "$ffmpeg" ]; then
    esito PASS "ffmpeg trovato dal motore" "$("$ffmpeg" -version 2>&1 | head -1 | cut -c1-80)"
  else
    esito FAIL "ffmpeg" "il motore non lo trova: nessun render è possibile"
  fi
  if [ -n "${ffprobe:-}" ] && [ "$ffprobe" != "assente" ] && [ -f "$ffprobe" ]; then
    esito PASS "ffprobe presente" "$ffprobe"
  else
    esito WARN "ffprobe assente" "il motore usa PyAV: le prove che dipendono dal binario saranno NOT_TESTED"
  fi
  if command -v ffmpeg >/dev/null 2>&1; then
    esito PASS "ffmpeg nel PATH" "$(command -v ffmpeg)"
  else
    esito WARN "ffmpeg non nel PATH" "si usa quello del motore (imageio-ffmpeg o .venv): non è un errore"
  fi

  # Il contesto (repository / pacchetto estratto / installazione) e la versione
  # si leggono dai percorsi reali: nel pacchetto VERSIONE sta in radice, il codice
  # in app/, e nessuno dei due va cercato «dove sarebbe comodo» (A-RC5-07).
  local contesto versione_file origine_file
  contesto="$("$PY" "$QUI/percorsi_3753.py" --radice "$RADICE" --json 2>/dev/null)"
  versione_file="$(printf '%s' "$contesto" | "$PY" -c 'import json,sys
try: print(json.load(sys.stdin).get("versione",""))
except Exception: print("")' 2>/dev/null)"
  origine_file="$(printf '%s' "$contesto" | "$PY" -c 'import json,sys
try: print(json.load(sys.stdin).get("versione_origine",""))
except Exception: print("")' 2>/dev/null)"
  local tipo_contesto
  tipo_contesto="$(printf '%s' "$contesto" | "$PY" -c 'import json,sys
try: print(json.load(sys.stdin).get("tipo","sconosciuto"))
except Exception: print("sconosciuto")' 2>/dev/null)"
  case "$tipo_contesto" in
    repository|pacchetto|installazione)
      esito PASS "Contesto del collaudo" "$tipo_contesto · codice in $(printf '%s' "$contesto" | "$PY" -c 'import json,sys; print(json.load(sys.stdin).get("radice_app",""))' 2>/dev/null)" ;;
    *)
      esito FAIL "Contesto del collaudo" "non riconosciuto ($tipo_contesto): né repository, né pacchetto, né installazione" ;;
  esac
  if [ "$versione_file" = "$VERSIONE" ]; then
    esito PASS "Versione dichiarata" "$versione_file · da ${origine_file:-?}"
  else
    esito FAIL "Versione dichiarata" "attesa $VERSIONE, trovata ${versione_file:-nessuna}${origine_file:+ (in $origine_file)}"
  fi

  local spazio
  spazio="$(df -h "$RADICE" 2>/dev/null | awk 'NR==2{print $4}')"
  esito PASS "Spazio libero" "${spazio:-non misurabile}"

  if [ -d "$RADICE/kora_data" ]; then
    local impronte
    impronte="$(cd "$RADICE" && "$PY" - "$RADICE" <<'PY' 2>/dev/null
import hashlib, json, os, sys
from pathlib import Path
radice = Path(sys.argv[1])
def sha(p, pezzo=1 << 20):
    d = hashlib.sha256()
    with open(p, "rb") as f:
        for blocco in iter(lambda: f.read(pezzo), b""):
            d.update(blocco)
    return d.hexdigest()[:16]
db = radice / "kora_data" / "kora_studio.db"
progetti = radice / "kora_data" / "projects"
firma = radice / "kora_data" / "brand" / "sonic_signature"
print(json.dumps({
    "database": sha(db) if db.is_file() else None,
    "progetti": sum(1 for p in progetti.glob("*") if p.is_dir()) if progetti.is_dir() else 0,
    "firma": sum(1 for p in firma.glob("*") if p.is_file()) if firma.is_dir() else 0,
}, sort_keys=True))
PY
)"
    esito PASS "Impronte dei dati (sola lettura)" "${impronte:-non misurabile}"
  else
    esito NOT_TESTED "Impronte dei dati" "nessuna cartella kora_data in questo ambiente"
  fi

  local strumenti
  strumenti="$(ls -1 "$QUI" 2>/dev/null | wc -l | tr -d ' ')"
  esito PASS "Strumenti di collaudo presenti" "$strumenti file in tools/collaudo_3753"

  [ "$FAIL" -gt 0 ] && chiudi 1
  chiudi 0
}

# =============================================================== FASE 1
fase1() {
  titolo 1 "Integrità del pacchetto: byte, SHA-256 e contenuto"
  [ -n "$PACCHETTO" ] || { esito NOT_TESTED "Pacchetto indicato" "serve --pacchetto <zip>"; chiudi 2; }
  [ -f "$PACCHETTO" ] || { esito FAIL "Pacchetto presente" "$PACCHETTO non esiste"; chiudi 1; }

  esito PASS "Pacchetto presente" "$(basename "$PACCHETTO") · $(wc -c <"$PACCHETTO" | tr -d ' ') byte"
  local dichiarato effettivo
  if [ -f "$PACCHETTO.sha256" ]; then
    dichiarato="$(awk '{print $1}' "$PACCHETTO.sha256")"
    effettivo="$("$PY" -c "
import hashlib,sys
d=hashlib.sha256()
with open(sys.argv[1],'rb') as f:
    for b in iter(lambda: f.read(1<<20), b''): d.update(b)
print(d.hexdigest())" "$PACCHETTO")"
    if [ "$dichiarato" = "$effettivo" ]; then
      esito PASS "SHA-256 del pacchetto" "$effettivo"
    else
      esito FAIL "SHA-256 del pacchetto" "dichiarato ${dichiarato:0:16}… · effettivo ${effettivo:0:16}…"
      chiudi 1
    fi
  else
    esito WARN "File .sha256 accanto al pacchetto" "assente: l'impronta non ha un riferimento esterno"
  fi

  # l'elenco si legge UNA volta su file: `set -o pipefail` fa fallire la pipeline
  # quando `grep -q` esce al primo riscontro e `unzip` muore di SIGPIPE
  local elenco_file="${TMPDIR:-/tmp}/kora_elenco_pacchetto_$$.txt"
  unzip -Z1 "$PACCHETTO" >"$elenco_file" 2>/dev/null
  if [ -s "$elenco_file" ]; then
    esito PASS "Archivio leggibile" "$(wc -l <"$elenco_file" | tr -d ' ') file"
  else
    esito FAIL "Archivio leggibile" "unzip non riesce ad aprire il pacchetto"
    chiudi 1
  fi
  # l'archivio ha una cartella di primo livello: si cerca la voce, non il percorso
  for atteso in VERSIONE app/kora_studio/__init__.py aggiorna_kora_3.7.5.3.sh SHA256SUMS collaudo/collaudo_cumulativo_3753.sh collaudo/collaudo_render_3753.py; do
    if grep -qE "(^|/)$atteso$" "$elenco_file"; then
      esito PASS "Contiene $atteso"
    else
      esito FAIL "Contiene $atteso" "assente dal pacchetto"
    fi
  done
  [ "$FAIL" -gt 0 ] && chiudi 1
  chiudi 0
}

# =============================================================== FASE 2
fase2() {
  titolo 2 "Rollback su copia isolata: si prova dove si può sbagliare"
  [ -n "$CARTELLA" ] || { esito NOT_TESTED "Copia isolata indicata" "serve --cartella <copia>"; chiudi 2; }
  [ -d "$CARTELLA" ] || { esito FAIL "Copia presente" "$CARTELLA non esiste"; chiudi 1; }
  local strumento="$QUI/prova_copia_isolata_3753.sh"
  if [ ! -f "$strumento" ]; then
    esito NOT_TESTED "Strumento di prova isolata" "prova_copia_isolata_3753.sh assente"
    chiudi 2
  fi
  local log="${TMPDIR:-/tmp}/kora_prova_isolata_$$.log"
  # Il contratto è quello dichiarato da `prova_copia_isolata_3753.sh --help`:
  # --cartella (dove costruire la copia), --zip, --sessione, --out, --python.
  # Prima le si passava solo --cartella, che lo strumento non conosceva (A-RC5-10).
  local argomenti=(--cartella "$CARTELLA" --out "${TMPDIR:-/tmp}/kora_prova_isolata_out_$$")
  [ -n "${PACCHETTO:-}" ] && argomenti+=(--zip "$PACCHETTO")
  [ -n "${SESSA:-}" ] && argomenti+=(--sessione "$SESSA")
  [ -n "${PY:-}" ] && argomenti+=(--python "$PY")
  if bash "$strumento" "${argomenti[@]}" >"$log" 2>&1; then
    esito PASS "Prova su copia isolata" "$(grep -c '^\s*PASS' "$log" 2>/dev/null || echo 0) controlli superati · log $log"
  else
    esito FAIL "Prova su copia isolata" "vedi $log"
  fi
  [ "$FAIL" -gt 0 ] && chiudi 1
  chiudi 0
}

# =============================================================== FASE 3
fase3() {
  titolo 3 "Installazione: struttura, database, tipografia, firma (sola lettura)"
  if [ -n "$CARTELLA" ]; then
    local mancanti=""
    for pezzo in kora_studio kora_data assets .venv start.sh; do
      [ -e "$CARTELLA/$pezzo" ] || mancanti="$mancanti $pezzo"
    done
    if [ -z "$mancanti" ]; then
      esito PASS "Struttura dell'installazione" "$CARTELLA"
    else
      esito FAIL "Struttura dell'installazione" "mancano:$mancanti"
    fi
    if [ -f "$CARTELLA/VERSIONE" ]; then
      local v; v="$(cat "$CARTELLA/VERSIONE" 2>/dev/null | tr -d ' \n')"
      [ "$v" = "$VERSIONE" ] && esito PASS "Versione dell'installazione" "$v" \
        || esito FAIL "Versione dell'installazione" "attesa $VERSIONE, trovata $v"
    fi
    if [ -x "$CARTELLA/.venv/bin/python" ]; then
      esito PASS ".venv riusabile" "$("$CARTELLA/.venv/bin/python" -V 2>&1)"
    else
      esito FAIL ".venv riusabile" "nessun interprete eseguibile"
    fi
  else
    esito NOT_TESTED "Struttura dell'installazione" "serve --cartella <installazione>"
  fi

  local db="${DB:-}"
  [ -z "$db" ] && [ -n "$CARTELLA" ] && db="$CARTELLA/kora_data/kora_studio.db"
  if [ -n "$db" ] && [ -f "$db" ]; then
    local integrita
    integrita="$("$PY" - "$db" <<'PY' 2>&1
import sqlite3, sys
try:
    conn = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True, timeout=15)
    print(conn.execute("PRAGMA integrity_check").fetchone()[0])
    conn.close()
except Exception as errore:
    print(f"errore: {errore}")
PY
)"
    [ "$integrita" = "ok" ] && esito PASS "Integrità del database (mode=ro)" "ok" \
      || esito FAIL "Integrità del database" "$integrita"

    if [ -f "$QUI/diagnosi_progetti_tipografia.py" ]; then
      local out_tip="${TMPDIR:-/tmp}/kora_tipografia_$$.json"
      if "$PY" "$QUI/diagnosi_progetti_tipografia.py" --db "$db" --out "$out_tip" >/dev/null 2>&1; then
        esito PASS "Diagnostica tipografia progetti" "$out_tip"
      else
        esito WARN "Diagnostica tipografia progetti" "non eseguibile su questo database"
      fi
    fi
  else
    esito NOT_TESTED "Integrità del database" "nessun database indicato (--db o --cartella)"
  fi

  if [ -f "$QUI/collaudo_installazione_3753.py" ]; then
    if [ -n "$CARTELLA" ]; then
      if "$PY" "$QUI/collaudo_installazione_3753.py" --cartella "$CARTELLA" >/dev/null 2>&1; then
        esito PASS "Collaudo di installazione" "struttura e dati coerenti"
      else
        esito WARN "Collaudo di installazione" "esito non PASS: vedi il rapporto dello strumento"
      fi
    else
      esito NOT_TESTED "Collaudo di installazione" "serve --cartella"
    fi
  fi

  if [ -n "$CARTELLA" ] && [ -x "$CARTELLA/.venv/bin/python" ]; then
    if "$CARTELLA/.venv/bin/python" -c "import kora_studio.core.firma_resolver as f; print(f.SHA_ISTITUZIONALE)" >/dev/null 2>&1; then
      esito PASS "Contratto A della firma leggibile" "SHA_ISTITUZIONALE dichiarato"
    else
      esito WARN "Contratto A della firma" "non leggibile da questa installazione"
    fi
  else
    esito NOT_TESTED "Contratto A della firma" "serve un'installazione con .venv"
  fi

  [ "$FAIL" -gt 0 ] && chiudi 1
  chiudi 0
}

# =============================================================== FASI 4 e 5
fase_render_reale() {
  titolo 4 "Render vero su copia isolata del progetto: 625 fotogrammi, 25 fps, 25 s, QC"
  local strumento="$QUI/collaudo_render_reale_3753.py"
  [ -f "$strumento" ] || { esito NOT_TESTED "Strumento di render reale" "collaudo_render_reale_3753.py assente"; chiudi 2; }
  local installazione="${INSTALLAZIONE:-$CARTELLA}"
  [ -n "$installazione" ] || { esito NOT_TESTED "Installazione isolata" "serve --installazione (o --cartella)"; chiudi 2; }
  [ -d "$installazione" ] || { esito FAIL "Installazione isolata" "$installazione non esiste"; chiudi 1; }
  [ -n "$DB" ] || { esito NOT_TESTED "Database di lavoro" "serve --db con una COPIA del database"; chiudi 2; }

  local argomenti=(--installazione "$installazione" --db "$DB" --progetto "${PROGETTO:-prj_0614530f2c}")
  [ -n "$DB_ORIGINALE" ] && argomenti+=(--db-originale "$DB_ORIGINALE")
  [ -n "$LOGO" ] && argomenti+=(--logo "$LOGO")
  [ -n "$HOME_COLLAUDO" ] && argomenti+=(--home "$HOME_COLLAUDO")
  local out_render="${TMPDIR:-/tmp}/kora_render_reale_$$.json"
  argomenti+=(--out "$out_render")
  "$PY" "$strumento" "${argomenti[@]}"
  local codice=$?
  local conteggi
  conteggi="$("$PY" - "$out_render" <<'ADATTA' 2>/dev/null
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
c = d.get("conteggi", {})
print(f"PASS {c.get('PASS',0)} · FAIL {c.get('FAIL',0)} · WARN {c.get('WARN',0)} · NOT_TESTED {c.get('NOT_TESTED',0)}")
ADATTA
)"
  case "$codice" in
    0) esito PASS "Render reale e verifiche" "${conteggi:-nessun conteggio} · $out_render" ;;
    2) esito NOT_TESTED "Render reale" "prerequisiti assenti · ${conteggi:-} · $out_render"; chiudi 2 ;;
    *) esito FAIL "Render reale e verifiche" "${conteggi:-nessun conteggio} · $out_render" ;;
  esac
  [ "$FAIL" -gt 0 ] && chiudi 1
  chiudi 0
}

fase_render() { # numero
  local numero="$1" nome
  [ "$numero" = "4" ] && nome="Render integrale: 625 fotogrammi, 1080×1920, 25 fps, QC, export" \
                       || nome="Storyboard reale: Teaser01/02 sullo storyboard certificato"
  titolo "$numero" "$nome"
  if [ "$numero" = "4" ]; then
    esito NOT_TESTED "Render eseguito da questo collaudo" \
      "questa fase MISURA un file esistente: la correzione si prova con --reale (collaudo_render_reale_3753.py)"
  fi
  local strumento="$QUI/collaudo_render_3753.py"
  if [ ! -f "$strumento" ]; then
    esito NOT_TESTED "Strumento di render" "collaudo_render_3753.py assente"
    chiudi 2
  fi
  if [ -z "$DB" ]; then
    esito NOT_TESTED "Database di lavoro indicato" "serve --db <copia del database>: l'originale non si tocca"
    chiudi 2
  fi
  if [ ! -f "$DB" ]; then
    esito FAIL "Database di lavoro" "$DB non esiste"
    chiudi 1
  fi

  local argomenti=(--fase "$numero" --db "$DB")
  [ -n "$PROGETTO" ] && argomenti+=(--progetto "$PROGETTO")
  [ -n "$LOGO" ] && argomenti+=(--logo "$LOGO")
  local out_render="${TMPDIR:-/tmp}/kora_render_fase${numero}_$$.json"
  argomenti+=(--out "$out_render")

  if "$PY" "$strumento" "${argomenti[@]}"; then
    local conteggi
    conteggi="$("$PY" - "$out_render" <<'PY' 2>/dev/null
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
c = d.get("conteggi", {})
print(f"PASS {c.get('PASS',0)} · FAIL {c.get('FAIL',0)} · WARN {c.get('WARN',0)} · NOT_TESTED {c.get('NOT_TESTED',0)}")
PY
)"
    if printf '%s' "$conteggi" | grep -q "FAIL 0"; then
      esito PASS "Collaudo del render (fase $numero)" "${conteggi:-nessun conteggio} · $out_render"
    else
      esito FAIL "Collaudo del render (fase $numero)" "${conteggi:-nessun conteggio} · $out_render"
    fi
  else
    local codice=$?
    if [ "$codice" = "2" ]; then
      esito NOT_TESTED "Collaudo del render (fase $numero)" "prerequisiti assenti · rapporto $out_render"
      chiudi 2
    fi
    esito FAIL "Collaudo del render (fase $numero)" "uscita $codice · rapporto $out_render"
  fi
  [ "$FAIL" -gt 0 ] && chiudi 1
  chiudi 0
}

case "$FASE" in
  0) fase0 ;;
  1) fase1 ;;
  2) fase2 ;;
  3) fase3 ;;
  4) if [ "$REALE" -eq 1 ]; then fase_render_reale; else fase_render 4; fi ;;
  5) fase_render 5 ;;
  *) echo "fase non riconosciuta: $FASE (0…5)" >&2; exit 64 ;;
esac
