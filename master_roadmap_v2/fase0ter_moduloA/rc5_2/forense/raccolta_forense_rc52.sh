#!/bin/bash
# =============================================================================
# KORA RC5.2 · Raccolta forense retrospettiva — job job_6f0ec873a9 (Mac Intel)
# =============================================================================
# Unico script cumulativo. Esclusivamente DIAGNOSTICO e RETROSPETTIVO.
#
# GARANZIE ASSOLUTE — questo script NON:
#   * installa, aggiorna o rimuove alcunché (nessun pip/brew/installer);
#   * renderizza, codifica, rigenera o riproduce file multimediali;
#   * esegue rollback o ripristini di qualsiasi tipo;
#   * chiama la rete o provider AI di qualsiasi genere;
#   * scrive, modifica o cancella file al di fuori della cartella di OUTPUT;
#   * modifica i progetti, il DB (aperto solo mode=ro), gli asset o la firma;
#   * richiede sudo.
#
# Compatibilità: Bash 3.2 (macOS /bin/bash), nessuna dipendenza GNU.
# Esecuzione:  bash raccolta_forense_rc52.sh
# Opzioni (env): SESSA OUT JOB_ID PRJ_DUP DUP_ROOT  — i default sono i percorsi RC5.1/RC5.2.
# Output: una cartella $OUT con SUMMARY.txt + sotto-cartelle raw/ e meta/ e logs/.
#   Inviare al PO l'intera cartella. Le sezioni non reperibili sono marcate NOT_TESTED:
#   NOT_TESTED NON è un difetto dello script, è la misura onesta dell'indisponibilità;
#   NON richiede e NON attiva ulteriori cicli di richieste al Product Owner.
# =============================================================================
set -u

JOB_ID="${JOB_ID:-job_6f0ec873a9}"
PRJ_DUP="${PRJ_DUP:-prj_62154ab84c}"
PRJ_SRC="${PRJ_SRC:-prj_0614530f2c}"
DUP_ROOT="${DUP_ROOT:-/Users/rapace/KORA_prova_3.7.5.3_RC51/evidenze/macro1_20261223-160755/tmp/kora_collaudo/KORA_COLLAUDO_20261223T150758Z_ccdea5}"
PRJ_DIR="${PRJ_DIR:-$DUP_ROOT/copia/installazione/kora_data/projects/$PRJ_DUP}"
DB="${DB:-$DUP_ROOT/copia/installazione/kora_data/kora_studio.db}"
SESSA="${SESSA:-/Users/rapace/KORA_AUDIT_RC52}"
OUT="${OUT:-$SESSA/forense_${JOB_ID}_$(date -u +%Y%m%dT%H%M%SZ)}"

if ! mkdir -p "$OUT/raw" "$OUT/meta" "$OUT/logs" 2>/dev/null; then
  echo "ERRORE FATALE: impossibile creare $OUT" >&2; exit 3
fi
SUMMARY="$OUT/SUMMARY.txt"
: > "$SUMMARY"
nota() { printf '%s\n' "$*" | tee -a "$SUMMARY"; }
sep()  { nota ""; nota "== $* =="; }
ok()   { nota "[OK] $*"; }
nt()   { nota "[NOT_TESTED] $*"; }
err()  { nota "[ERRORE] $*"; }

sep "KORA RC5.2 · forense retrospettiva · $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
nota "job_id=$JOB_ID  progetto=$PRJ_DUP (sorgente $PRJ_SRC)"
nota "output=$OUT"
nota "QUESTO SCRIPT È DIAGNOSTICO E RETROSPETTIVO. Nessuna installazione, render, rollback, rete o AI."

sep "0 · Ambiente (stato odierno, NON storico)"
{ uname -a; sw_vers 2>/dev/null; date; df -h / | tail -1; uptime; } > "$OUT/meta/ambiente.txt" 2>&1 && ok "ambiente registrato ($OUT/meta/ambiente.txt)"

sep "1 · Identità dell'eseguibile FFmpeg dichiarato (sola lettura)"
FF="/Users/rapace/Library/Python/3.9/lib/python/site-packages/static_ffmpeg/bin/darwin/ffmpeg"
{
  if [ -f "$FF" ]; then
    file "$FF" 2>/dev/null | head -1
    ls -lO@ "$FF" 2>/dev/null || ls -l "$FF"
    shasum -a 256 "$FF"
    "$FF" -version 2>&1 | head -4
    printf 'quale -a ffmpeg= '; which -a ffmpeg 2>&1 | tr '\n' ' '; printf '\n'
    printf 'comando -v ffprobe= '; command -v ffprobe 2>&1; printf '\n'
  else
    echo "FFMPEG ASSENTE: $FF"
  fi
} > "$OUT/meta/eseguibile.txt" 2>&1
grep -q ASSENTE "$OUT/meta/eseguibile.txt" && nt "binario dichiarato assente al path atteso (vedi meta/eseguibile.txt)" || ok "binario censito ($OUT/meta/eseguibile.txt)"

sep "2 · scene_cache: metadati temporali e impronte (sola lettura)"
SC="$PRJ_DIR/scene_cache"
if [ -d "$SC" ]; then
  i=0
  for f in "$SC"/*.mp4; do
    [ -f "$f" ] || continue
    i=$((i+1))
    { stat -f 'file=%N size=%z mtime_epoch=%m ctime_epoch=%c birth_epoch=%B' "$f"
      stat -f 'mtime=%Sm birth=%SB' -t '%Y-%m-%d %H:%M:%S' "$f"
      shasum -a 256 "$f"; } > "$OUT/meta/scene_cache_${i}.txt" 2>&1
  done
  cp -p "$SC"/*.meta.json "$OUT/meta/" 2>/dev/null
  ls -la "$SC" > "$OUT/meta/scene_cache_listing.txt" 2>&1
  ok "scene_cache: $i clip censite + $(ls "$SC"/*.meta.json 2>/dev/null | wc -l | tr -d ' ') contrassegni (meta/)"
else
  nt "scene_cache assente in $SC"
fi
# La preview difettosa: solo metadati, nessuna decodifica
if [ -f "$PRJ_DIR/${PRJ_DUP}_preview.mp4" ]; then
  { stat -f 'size=%z mtime_epoch=%m birth_epoch=%B' "$PRJ_DIR/${PRJ_DUP}_preview.mp4"
    stat -f 'mtime=%Sm birth=%SB' -t '%Y-%m-%d %H:%M:%S' "$PRJ_DIR/${PRJ_DUP}_preview.mp4"
    shasum -a 256 "$PRJ_DIR/${PRJ_DUP}_preview.mp4"
    "$FF" -hide_banner -i "$PRJ_DIR/${PRJ_DUP}_preview.mp4" 2>&1 | grep -iE 'Duration|Stream' | head -4; } > "$OUT/meta/preview_difettosa.txt" 2>&1
  ok "preview difettosa censita (meta/preview_difettosa.txt)"
else
  nt "preview difettosa assente"
fi

sep "3 · Correlazione temporale (H-B: input in transizione)"
{
  echo "ordine temporale atteso: clip generate → contrassegni → mux (render_graph.quando=2026-12-23T18:41:30+00:00)"
  echo "-- mtimes scena/contrassegni/preview (epoch):"
  for f in "$SC"/*; do stat -f '%m %N' "$f" 2>/dev/null; done | sort -n
  echo "-- mtimes subtitles PNG:"
  find "$PRJ_DIR/subtitles" -name '*.png' -exec stat -f '%m %N' {} \; 2>/dev/null | sort -n
  echo "-- presenza lock residui:"
  find "$PRJ_DIR" -maxdepth 2 \( -name '*.lock' -o -name '*.tmp' \) -exec ls -la {} \; 2>/dev/null
} > "$OUT/meta/correlazione.txt" 2>&1 && ok "correlazione temporale in meta/correlazione.txt"

sep "4 · Log applicativi del job $JOB_ID (ricerca bounded)"
: > "$OUT/logs/job_hits.txt"
ROOTS=("$HOME/Library/Logs" "$HOME/Library/Application Support" "$HOME/KORA_prova_3.7.5.3_RC51" "$HOME/KORA_AUDIT_RC52" "$HOME/Documents/Kora Studio Light/kora_data")
for ROOT in "${ROOTS[@]}"; do
  [ -d "$ROOT" ] || { nt "radice assente: $ROOT"; continue; }
  find "$ROOT" \( -path "*/node_modules" -o -path "*/.git" -o -path "*/.venv" -o -path "*/site-packages" \) -prune -o -type f -size -100M -print 2>/dev/null | \
  while IFS= read -r f; do
    if grep -l --binary-files=without-match -m1 -F "$JOB_ID" "$f" >/dev/null 2>&1; then
      printf '%s\n' "$f" >> "$OUT/logs/job_hits.txt"
    fi
  done
done
if [ -s "$OUT/logs/job_hits.txt" ]; then
  n=0
  while IFS= read -r f; do
    n=$((n+1)); [ $n -gt 50 ] && break
    cp -p "$f" "$OUT/logs/$(basename "$f" | tr '/ ' '__').$n" 2>/dev/null
  done < "$OUT/logs/job_hits.txt"
  ok "log applicativi: $n file candidati copiati in logs/ (lista completa in logs/job_hits.txt)"
else
  nt "nessun log applicativo contenente $JOB_ID trovato nelle radici note (vedi §7: se unified log è disponibile, può bastare)"
fi

sep "5 · Unified Log macOS, 2026-12-23, intervallo pertinente (orario LOCALE)"
# Nota oraria: il 23/12/2026 in Italia è CET (UTC+1): le 18:41 UTC = 19:41 locali.
# La finestra 15:00–23:59 locali copre 17:00–22:59 UTC con ampio margine.
if command -v log >/dev/null 2>&1; then
  : > "$OUT/raw/unified_job_exact.log"
  log show --start "2026-12-23 15:00:00" --end "2026-12-23 23:59:59" --style compact \
    --predicate "eventMessage CONTAINS \"$JOB_ID\"" > "$OUT/raw/unified_job_exact.log" 2>"$OUT/raw/unified_job_exact.err"
  if [ ! -s "$OUT/raw/unified_job_exact.log" ]; then
    log show --start "2026-12-23 15:00:00" --end "2026-12-23 23:59:59" --style compact \
      --predicate "eventMessage CONTAINS[c] \"kora\" OR processImagePath CONTAINS[c] \"ffmpeg\" OR process CONTAINS[c] \"ffmpeg\"" \
      > "$OUT/raw/unified_kora_ampi.log" 2>"$OUT/raw/unified_kora_ampi.err"
    ok "nessun evento con job_id esatto; acquisita vista ampia kora/ffmpeg (raw/unified_kora_ampi.log)"
  else
    ok "unified log con job_id esatto acquisito (raw/unified_job_exact.log)"
  fi
  for w in jetsam memorystatus ENOSPC "no space" "killed" "Terminated" "TimeoutExpired" "cancell" "KORA_RENDER_TIMEOUT" "signal"; do
    log show --start "2026-12-23 15:00:00" --end "2026-12-23 23:59:59" --style compact \
      --predicate "eventMessage CONTAINS[c] \"$w\"" > "$OUT/raw/unified_${w// /_}.log" 2>/dev/null
  done
  ok "finestra jetsam/memorystatus/ENOSPC/killed/timeout/cancell acquisita (raw/unified_*.log)"
else
  nt "comando 'log' assente o permessi insufficienti (serve accesso completo al disco per il terminale): unified log non acquisito — la sezione resta NOT_TESTED; nessun altro giro di richieste è necessario"
fi

sep "6 · Crash report e segnalazioni di terminazione"
: > "$OUT/logs/crash_hits.txt"
for d in "$HOME/Library/Logs/DiagnosticReports" "/Library/Logs/DiagnosticReports"; do
  [ -d "$d" ] || continue
  find "$d" -type f \( -iname '*ffmpeg*' -o -iname '*kora*' -o -iname '*KORA*' -o -iname '*montaggio*' \) -print 2>/dev/null >> "$OUT/logs/crash_hits.txt"
done
if [ -s "$OUT/logs/crash_hits.txt" ]; then
  n=0; while IFS= read -r f; do n=$((n+1)); [ $n -gt 20 ] && break; cp -p "$f" "$OUT/logs/crash_$(basename "$f" | tr '/ ' '__')" 2>/dev/null; done < "$OUT/logs/crash_hits.txt"
  grep -iE 'signal|terminated|killed|EXC_|JetsamEvent|memory' "$OUT"/logs/crash_* 2>/dev/null | head -50 > "$OUT/logs/crash_segnali.txt"
  ok "crash/terminazioni: $n file censiti (logs/crash_*, estratto segnali in logs/crash_segnali.txt)"
else
  nt "nessun crash report pertinente trovato (se il Mac richiede consenso TCC/Full Disk Access, rilanciare UNA volta il terminale con accesso completo; altrimenti la sezione resta NOT_TESTED)"
fi

sep "7 · Timeout, cancellazione, esaurimento risorse (nei log acquisiti)"
: > "$OUT/raw/pattern_hits.txt"
grep -iEh 'timeout|TimeoutExpired|cancell|jetsam|memorystatus|enospc|no space|uccis|kill|terminat|signal|scadut' "$OUT"/logs/* "$OUT"/raw/unified_*.log 2>/dev/null | sort | uniq -c | sort -rn | head -80 >> "$OUT/raw/pattern_hits.txt"
if [ -s "$OUT/raw/pattern_hits.txt" ]; then ok "pattern di timeout/cancellazione/risorsa: raw/pattern_hits.txt"; else nt "nessun pattern trovato nelle fonti disponibili (o fonti assenti): vedi §4–6"; fi

sep "8 · Informazioni sui processi (OGGI, non storiche) e lock presenti"
{ ps aux 2>/dev/null | grep -iE 'kora|ffmpeg|python' | grep -v grep
  echo "-- lock/tmp sotto il progetto di collaudo:"
  find "$PRJ_DIR" -maxdepth 2 \( -name '*.lock' -o -name '*.tmp' \) -exec ls -la {} \; 2>/dev/null
} > "$OUT/meta/processi_oggi.txt" 2>&1 && ok "stato odierno registrato (meta/processi_oggi.txt); lo storico dei processi NON è recuperabile se non via unified log (§5)"

sep "9 · DB in sola lettura (se sqlite3 disponibile)"
if command -v sqlite3 >/dev/null 2>&1 && [ -f "$DB" ]; then
  { sqlite3 "file:$DB?mode=ro" "SELECT id,title,status,created_at,updated_at FROM projects WHERE id IN ('$PRJ_DUP','$PRJ_SRC');" 2>&1
    echo "-- tabelle (solo elenco):"
    sqlite3 "file:$DB?mode=ro" ".tables" 2>&1 | head -40
    echo "-- tentative job/render tables (sola intestazione):"
    sqlite3 "file:$DB?mode=ro" ".tables" 2>/dev/null | tr -s ' ' '\n' | grep -iE 'job|render|montaggio' | while read -r t; do [ -n "$t" ] && sqlite3 "file:$DB?mode=ro" ".schema $t" 2>&1 | head -5; done
  } > "$OUT/meta/db_ro.txt" 2>&1 && ok "DB censito in sola lettura (meta/db_ro.txt)" || nt "lettura DB fallita: dettagli in meta/db_ro.txt"
else
  nt "sqlite3 assente o DB non trovato: sezione NOT_TESTED"
fi

sep "10 · Esito complessivo"
{
  echo "Sezioni con NOT_TESTED:"
  grep -c 'NOT_TESTED' "$SUMMARY"
  echo "Nota obbligatoria: NOT_TESTED non è PASS e non genera nuovi cicli di richieste."
  echo "Consegna: archiviare $OUT nel Drive RC5.2 (o consegnare la cartella al PO)."
  echo "Nessuna azione correttiva è implicita in questa acquisizione."
} | tee -a "$SUMMARY"

sep "FINE — $OUT"
nota "Verifiche post-consegna: i file in raw/ e logs/ possono contenere dati locali dell'utente; consegnare solo nel Drive RC5.2 condiviso."
exit 0
