#!/bin/bash
# =============================================================================
#  KORA STUDIO 3.7.5.3 — COLLAUDO DEFINITIVO, UNICO COMANDO (C08, mandato C07–C10)
# =============================================================================
#  Destinatario: Mac Intel (x86_64) · Bash 3.2 · Python 3.12.10 ·
#  FFmpeg/FFprobe 8.0.1(-tessus) Mach-O x86_64 · volume «BACKUP-INTERNO» montato.
#
#  Cosa fa, nell'ordine, senza alcun intervento manuale tra una macrofase e la
#  successiva:
#    1  Verifica pacchetto, prerequisiti, architettura, toolchain e spazio sul
#       volume BACKUP-INTERNO (>= 10 Gi).
#    2  Sigillo della baseline 3.7.5.2 (mani festo SHA-256, sola lettura).
#    3  Selezione automatica di una porta locale libera.
#    4  Creazione dell'ambiente isolato SOTTO BACKUP-INTERNO (nessuna cartella
#       esistente viene sovrascritta; niente finisce sul volume principale).
#    5  Installazione e migrazione ESCLUSIVAMENTE sulla copia (mai sulla
#       baseline 3.7.5.2, mai sulla 3.7.5.2/8020 in uso).
#    6  Suite di regressione sulla copia (tests/kora_studio).
#    7  Duplicazione NATIVA del progetto prj_0614530f2c e render REALE 1080×1920
#       · 25 fps · 625 fotogrammi · 25.0 s · 7 scene · 5 testi · musica · firma
#       istituzionale · logo · payoff · nuovo project ID e job ID.
#    8  Validazione tecnica completa (render graph, manifest, QC, export bundle,
#       revisioni conservate, nessuna chiamata a provider AI).
#    9  Conservazione permanente su BACKUP-INTERNO di MP4, rapporti, log e
#       checksum (SHA256SUMS della intera sessione).
#    10 Rollback isolato e verifica finale della baseline (kill switch a
#        confronto byte per byte con il sigillo).
#    11 Apertura del nuovo Reel per l'accettazione audiovisiva del Product
#        Owner (nessun PASS audiovisivo viene dichiarato qui).
#
#  Esecuzione persistente: PID registrato, log completo su BACKUP-INTERNO,
#  exit code reale scritto in `ULTIMO_EXIT_CODE.txt`. Nessuna cancellazione
#  automatica: ciò che il collaudo crea RESTA dov'è; la pulizia, eventuale,
#  è una scelta esplicita del Product Owner con `sessione_collaudo_3753.py
#  --pulisci`.
#
#  BACKUP-INTERNO non costituisce un backup fisicamente indipendente dalla
#  baseline: è UNA destinazione autorizzata di collaudo, non una garanzia.
#
#  Uso (una riga da incollare in Terminal, oppure il doppio click su
#  `KORA_Collaudo_3753.command` accanto a questo script nel pacchetto):
#
#    bash collaudo_definitivo_3753.sh [ZIP]
#
#  Variabili riconosciute:
#    KORA_BACKUP_INTERNO   percorso del volume BACKUP-INTERNO (se non è quello
#                          predefinito /Volumes/BACKUP-INTERNO)
#    KORA_COLLAUDO_ZIP     ZIP del pacchetto Consolidato (alternativa al primo
#                          argomento; altrimenti si cercano in ~/Downloads e
#                          ~/Desktop «KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato.zip»)
#    KORA_BASELINE         installazione operativa 3.7.5.2 (default
#                          ~/Documents/Kora Studio Light)
#    KORA_PROGETTO         progetto di riferimento (default prj_0614530f2c)
#    KORA_LOGO             logo KORA di riferimento (PNG)
#
#  EXIT CODE: 0 = tutte le fasi PASS · 1 = almeno un FAIL (evidenze conservate,
#  baseline intatta) · 3 = prerequisito assente / volume BACKUP-INTERNO non
#  trovato · 64 = argomenti errati.
# =============================================================================
set -uo pipefail

QUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd)"

# ---------------------------------------------------------------- parametri --
ZIP="${1:-${KORA_COLLAUDO_ZIP:-}}"
if [ -z "$ZIP" ]; then
  for candidato in \
    "$HOME/Downloads/KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato.zip" \
    "$HOME/Desktop/KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato.zip" \
    "$(cd "$QUI/.." 2>/dev/null && pwd)/KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato.zip" \
    "$(cd "$QUI/../.." 2>/dev/null && pwd)/KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato.zip"; do
    [ -f "$candidato" ] && ZIP="$candidato" && break
  done
fi
CARTELLA="${KORA_BASELINE:-$HOME/Documents/Kora Studio Light}"
PROGETTO="${KORA_PROGETTO:-prj_0614530f2c}"

# ------------------------------------------------------- volume dedicato -----
VOLUME=""
if [ -n "${KORA_BACKUP_INTERNO:-}" ] && [ -d "${KORA_BACKUP_INTERNO:-}" ]; then
  VOLUME="$KORA_BACKUP_INTERNO"
else
  for candidato in "/Volumes/BACKUP-INTERNO" "/Volumes/Backup Interno" "/Volumes/BACKUP_INTERNO" "$HOME/BACKUP-INTERNO"; do
    [ -d "$candidato" ] && VOLUME="$candidato" && break
  done
fi
STAMPA_ERRORE() { printf '\033[31m%s\033[0m\n' "$*" >&2; }

if [ -z "$VOLUME" ]; then
  STAMPA_ERRORE "BACKUP-INTERNO non trovato."
  STAMPA_ERRORE "Montare il volume BACKUP-INTERNO (o esportare KORA_BACKUP_INTERNO=/percorso/del/volume) e riprovare."
  STAMPA_ERRORE "Nessuna scrittura è stata avviata; il volume principale non è stato usato."
  exit 3
fi
VOLUME_KB="$(df -k "$VOLUME" | awk 'NR==2 {print $4}')"
if [ "${VOLUME_KB:-0}" -lt 10485760 ]; then
  STAMPA_ERRORE "BACKUP-INTERNO troppo pieno: $(( ${VOLUME_KB:-0} / 1024 / 1024 )) Gi liberi, ne servono almeno 10 Gi."
  STAMPA_ERRORE "Nessuna scrittura è stata avviata."
  exit 3
fi
# mai sovrascrivere: base e log con nome univoco al secondo
COLLAUDO_BASE="$VOLUME/KORA_COLLAUDO_3753"
LOG_BASE="$VOLUME/KORA_COLLAUDO_3753_LOG"
mkdir -p "$COLLAUDO_BASE" "$LOG_BASE" || { STAMPA_ERRORE "impossibile creare la base del collaudo in $VOLUME"; exit 3; }
LOGFILE="$LOG_BASE/collaudo_$(date +%Y%m%d-%H%M%S)_$$.log"
PID_FILE="$LOG_BASE/ultimo_pid.txt"
ESITO_FILE="$LOG_BASE/ULTIMO_EXIT_CODE.txt"
echo "$$" >"$PID_FILE"

VERSIONE_PKG="$(cat "$QUI/../VERSIONE" 2>/dev/null | tr -d '[:space:]')"
{
  echo "=============================================================="
  echo "KORA STUDIO 3.7.5.3 — collaudo definitivo"
  echo "data:      $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "pid:       $$"
  echo "volume:    $VOLUME (liberi: $(( VOLUME_KB / 1024 / 1024 )) Gi)"
  echo "pacchetto: ${ZIP:-non scelto}"
  echo "baseline:  $CARTELLA (3.7.5.2, non toccata)"
  echo "progetto:  $PROGETTO (duplicato nativamente)"
  echo "log:       $LOGFILE"
  echo "=============================================================="
} | tee "$LOGFILE"

# ------------------------------------------------------------ esecuzione -----
INIZIO_EPOCH="$(date +%s)"
# tutto il flusso di collaudo passa da qui: il tee garantisce il log completo
# anche se il Terminal viene chiuso; il PID resta in $PID_FILE e il codice di
# uscita in $ESITO_FILE.
bash "$QUI/collaudo_mac_intel_rc52.sh" \
  --base "$COLLAUDO_BASE" \
  ${ZIP:+--zip "$ZIP"} \
  --cartella "$CARTELLA" \
  --progetto "$PROGETTO" \
  ${KORA_LOGO:+--logo "$KORA_LOGO"} \
  "$@" 2>&1 | tee -a "$LOGFILE"
RC=${PIPESTATUS[0]}
echo "$RC" >"$ESITO_FILE"

# ------------------------------------- conservazione permanente (macrofase 9) --
# SHA256SUMS di TUTTA la sessione appena creata su BACKUP-INTERNO: MP4, rapporti,
# log, revisioni, export, checksum. Niente viene cancellato.
SESSIONE="$(ls -dt "$COLLAUDO_BASE"/*/ 2>/dev/null | head -1 | sed 's:/*$::')"
if [ -n "$SESSIONE" ] && [ -d "$SESSIONE" ]; then
  # il log di questo wrapper entra nella sessione: unica copia di riferimento
  cp "$LOGFILE" "$SESSIONE/evidenze/log_collaudo_definitivo.txt" 2>/dev/null || true
  MANIFEST="$SESSIONE/evidenze/SHA256SUMS_SESSIONE.txt"
  {
    printf '# KORA Studio 3.7.5.3 — conservazione sessione (SHA256SUMS)\n'
    printf '# sessione: %s\n# generato: %s\n' "$SESSIONE" "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    ( cd "$SESSIONE" && find . -type f ! -path './evidenze/SHA256SUMS_SESSIONE.txt' -print | LC_ALL=C sort | while IFS= read -r f; do
        if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$f"; else sha256sum "$f"; fi
      done )
  } >"$MANIFEST" 2>/dev/null || true
  if [ -f "$MANIFEST" ]; then
    printf '  SHA256SUMS della sessione: %s\n' "$MANIFEST" | tee -a "$LOGFILE"
    echo "$MANIFEST" >>"$ESITO_FILE.manifest"
  fi
  printf '  evidenze conservate in:    %s\n' "$SESSIONE/evidenze" | tee -a "$LOGFILE"
  printf '  sessione di lavoro in:     %s\n' "$SESSIONE" | tee -a "$LOGFILE"
else
  printf '  ATTENZIONE: nessuna sessione trovata in %s — il log resta in %s\n' "$COLLAUDO_BASE" "$LOGFILE" | tee -a "$LOGFILE"
fi

printf '\n  exit code: %s · pid: %s · log: %s\n' "$RC" "$$" "$LOGFILE" | tee -a "$LOGFILE"
exit "$RC"
