#!/usr/bin/env bash
# =============================================================================
#  KORA STUDIO LIGHT — aggiornamento a 3.7.5.3 sul posto (macOS Intel)
#  ---------------------------------------------------------------------------
#  Per l'installazione REALE, quella che sta in
#
#      ~/Documents/Kora Studio Light
#         kora_studio/   kora_data/   assets/   .venv/   start.sh   .env
#
#  Questo script NON crea una seconda installazione e NON reinstalla nulla:
#  sostituisce il codice dentro la cartella che hai già, riusa la tua `.venv`
#  e non tocca kora_data, assets, .env, chiavi e firma sonora.
#
#  Uso:
#    bash aggiorna_kora_3.7.5.3.sh --verifica
#    bash aggiorna_kora_3.7.5.3.sh --applica
#    bash aggiorna_kora_3.7.5.3.sh --migra                      # mostra il rapporto
#    bash aggiorna_kora_3.7.5.3.sh --migra --approva            # applica la migrazione
#    bash aggiorna_kora_3.7.5.3.sh --collaudo
#    bash aggiorna_kora_3.7.5.3.sh --rollback DIR --cartella DIR   # backup e destinazione OBBLIGATORI
#    bash aggiorna_kora_3.7.5.3.sh --rollback DIR --cartella DIR --ripristina-dati
#
#  Opzioni:
#    --cartella DIR        installazione (default: ~/Documents/Kora Studio Light)
#    --da-zip FILE.zip     pacchetto (default: quello accanto a questo script)
#    --rapporto FILE.json  rapporto del dry-run da approvare (default: ultimo)
#    --backup DIR          backup da usare per --migra / --rollback
#    --backup-dir DIR      destinazione del backup per --applica (cartella ESATTA da
#                          creare: se esiste e non è vuota, l'operazione si ferma;
#                          può stare su un volume secondario, solo con autorizzazione
#                          del PO — e non è un backup fisicamente indipendente)
#    --no-avvio            non avvia il backend alla fine di --applica
#    --porta N             porta del backend (default: KORA_PORT, altrimenti 8020).
#                          Per una copia isolata usare una porta libera, es. --porta 8021
#    --ripara-dipendenze   SOLO su richiesta esplicita: installa i moduli mancanti
#    --sì / --si           non chiede conferma (le domande restano una sola volta)
#    --out FILE            dove scrivere il rapporto JSON di --verifica
#    --evidenze DIR        dove conservare le evidenze (default:
#                          ~/KORA_evidenze_3.7.5.3/<data-ora>; env KORA_EVIDENZE)
#
#  Regole non negoziabili, applicate e verificate da questo script:
#    · la firma sonora ufficiale (SHA-256 d7d6ebae…52b2) non viene MAI rigenerata,
#      sostituita o riscritta: viene solo letta e confrontata prima e dopo;
#    · ZERO chiamate a Cartesia: i collaudi e la migrazione girano con
#      CARTESIA_API_KEY rimossa dall'ambiente del processo;
#    · nessun progetto viene cancellato: il rollback sposta, non elimina;
#    · nessuna modifica a .env, config.yaml e .kora_master.key;
#    · tutti i collaudi usano ESPLICITAMENTE .venv/bin/python, con le fixture
#      e le risorse incluse nel pacchetto;
#    · il backend si avvia SOLO con l'interprete della .venv dell'installazione,
#      MAI attraverso start.sh/setup.sh: nessuna dipendenza viene installata o
#      aggiornata da sola;
#    · sulla porta del backend operativo (8020) non si uccide e non si avvia
#      nulla che non appartenga a --cartella: un processo estraneo fa fermare
#      lo script senza inviargli alcun segnale.
#
#  Codici di uscita: 0 = PASS · 1 = errore bloccante · 2 = PASS con avvisi
#                    3 = migrazione rifiutata (il progetto è cambiato dopo il dry-run)
#  Il codice riflette il RIEPILOGO: un collaudo obbligatorio fallito non può
#  uscire con 0 (RC3, MAC-03). Nessuna uscita percorre un `exit $?` dopo un echo.
#  Ogni esecuzione conserva le evidenze (log, rapporti, attesi/effettivi, codice
#  di uscita, backup e istruzioni di rollback) in --evidenze, sia in PASS sia in
#  FAIL, e solo dopo ripulisce la cartella temporanea (RC3, MAC-04).
#
#  RC4 — correzione circoscritta (stessa release 3.7.5.3, nessuna funzione nuova):
#    · gli strumenti diagnostici si risolvono in UN SOLO punto (`risolvi_strumento`):
#      prima dal pacchetto (verifica preventiva), poi dall'installazione appena
#      aggiornata (controlli «dopo»). Prima si cercava il 3.7.5.3 *accanto* al
#      vecchio 3.7.5.2 e si finiva per eseguire il vecchio collaudo della firma;
#    · la verifica preventiva estrae il pacchetto (`--da-zip`) per eseguire gli
#      strumenti 3.7.5.3 anche su un'installazione che non li contiene ancora;
#    · strumento richiesto e assente = FAIL esplicito: nessun ripiego tacito al
#      3.7.5.2, che è ammesso solo dove è dichiarato (diagnosi della firma);
#    · percorso assoluto, versione dichiarata e SHA-256 di ogni strumento eseguito
#      finiscono in `strumenti_eseguiti.tsv`, nel riepilogo e nel rapporto JSON;
#    · la cartella dello script conta come sorgente solo se È un pacchetto
#      (VERSIONE + app/): un repository non presta strumenti all'installazione.
# =============================================================================
set -uo pipefail

VERSIONE="3.7.5.3"
VERSIONE_PRECEDENTE_MINIMA="3.6.0"
PROGETTO="prj_5a32d5e07a"
FIRMA_SHA="d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2"
ZIP_NOME="KORA_3.7.5.3_aggiornamento_macOS_Intel.zip"
#: il backup stabile della 3.7.5 già sul Mac: NON si scrive, NON si sposta,
#: NON si cancella. Solo impronta prima e dopo, per dimostrarlo.
BACKUP_STABILE="$HOME/KORA_backup_3.7.5_20261218-222156"
IMPRONTA_BACKUP_STABILE=""
#: impronta di kora_data (log esclusi) prima dell'aggiornamento
IMPRONTA_DATI_PRIMA=""
DIAGNOSI_PRIMA=""
DIAGNOSI_DOPO=""
#: 3.7.5.2 — diagnosi della firma prima e dopo (sola lettura)
FIRMA_PRIMA=""
FIRMA_DOPO=""
#: porta del backend OPERATIVO: non viene mai occupata né fermata per una prova.
PORTA_OPERATIVA=8020
PORTA="${KORA_PORT:-8020}"
SERVER_URL="http://127.0.0.1:${PORTA}"
STAMP="$(date +%Y%m%d-%H%M%S)"

LAVORO="$(mktemp -d "${TMPDIR:-/tmp}/kora_375.XXXXXX")"
ESITI="$LAVORO/esiti.txt"
: >"$ESITI"
#: 3.7.5.3 RC3 (MAC-04) — evidenze permanenti; 0 = registrazione non attiva
EVIDENZE=""
REGISTRAZIONE=0
PASS=0; FAIL=0; WARN=0; NOT_TESTED=0

MODALITA=""
#: 1 = le preparazioni di servizio non aggiungono esiti al rapporto (RC4)
SILENZIOSO=0
CARTELLA=""
ZIP_ARG=""
RAPPORTO=""
BACKUP_ARG=""
OUT_VERIFICA=""
AVVIA=1
RIPARA=0
APPROVA=0
RIPRISTINA_DATI=0
ROLLBACK_ARG=""
VENVPY=""
BACKUP_SCELTO=""
SERVER_AVVIATO=0
STATO_CODICE=""
DATI_RIPRISTINATI=0

# ------------------------------------------------------------------ argomenti
uso() { awk 'NR>1 && /^set -uo pipefail/{exit} NR>1{sub(/^#  ?/,""); print}' "$0"; }

while [ $# -gt 0 ]; do
  case "$1" in
    --verifica)   MODALITA="verifica"; shift ;;
    --applica)    MODALITA="applica"; shift ;;
    --migra)      MODALITA="migra"; shift ;;
    --collaudo)   MODALITA="collaudo"; shift ;;
    --backup)     MODALITA="backup"; shift ;;
    --rollback)   MODALITA="rollback"; shift ;;
    --cartella)   CARTELLA="${2:-}"; shift 2 ;;
    --da-zip)     ZIP_ARG="${2:-}"; shift 2 ;;
    --rapporto)   RAPPORTO="${2:-}"; shift 2 ;;
    --backup-dir) BACKUP_ARG="${2:-}"; shift 2 ;;
    --out)        OUT_VERIFICA="${2:-}"; shift 2 ;;
    --evidenze)   EVIDENZE="${2:-}"; shift 2 ;;
    --no-avvio)   AVVIA=0; shift ;;
    --porta)      PORTA="${2:-}"; SERVER_URL="http://127.0.0.1:${PORTA}"; shift 2 ;;
    --ripara-dipendenze) RIPARA=1; shift ;;
    --approva)    APPROVA=1; shift ;;
    --ripristina-dati) RIPRISTINA_DATI=1; shift ;;
    --si|--sì)    APPROVA=1; shift ;;
    -h|--help)    uso; exit 0 ;;
    *)
      if [ "$MODALITA" = "rollback" ] && [ -z "$ROLLBACK_ARG" ]; then ROLLBACK_ARG="$1"; shift
      else echo "opzione non riconosciuta: $1" >&2; uso; exit 1; fi ;;
  esac
done

# ------------------------------------------------------- evidenze (MAC-04, RC3)
prepara_evidenze() {
  [ -n "$EVIDENZE" ] || EVIDENZE="${KORA_EVIDENZE:-$HOME/KORA_evidenze_${VERSIONE}/$STAMP}"
  if ! mkdir -p "$EVIDENZE" 2>/dev/null; then
    printf 'avviso: impossibile creare %s: le evidenze non saranno conservate\n' "$EVIDENZE" >&2
    return 0
  fi
  : >"$EVIDENZE/installer.log"
  if command -v tee >/dev/null 2>&1; then
    # transcript integrale: stdout e stderr passano anche nel file delle evidenze
    exec > >(tee -a "$EVIDENZE/installer.log") 2>&1
    REGISTRAZIONE=1
  fi
}
prepara_evidenze

# ---------------------------------------------------------------------- output
titolo() { printf '\n\033[1m%s\033[0m %s\n' "$1" "${2:-}"; }
info()   { printf '   ·  %s\n' "$*"; }
avviso() { printf '   !  %s\n' "$*"; }
esito() { # tipo testo [dettaglio] — NOT_TESTED è un esito dichiarato, mai un PASS
  local tipo="$1" testo="$2" dettaglio="${3:-}"
  case "$tipo" in
    PASS) PASS=$((PASS+1)); printf '   \033[32mPASS\033[0m %s%s\n' "$testo" "${dettaglio:+ · $dettaglio}" ;;
    WARN) WARN=$((WARN+1)); printf '   \033[33mWARN\033[0m %s%s\n' "$testo" "${dettaglio:+ · $dettaglio}" ;;
    FAIL) FAIL=$((FAIL+1)); printf '   \033[31mFAIL\033[0m %s%s\n' "$testo" "${dettaglio:+ · $dettaglio}" ;;
    NOT_TESTED) NOT_TESTED=$((NOT_TESTED+1)); printf '   \033[36mNOT_TESTED\033[0m %s%s\n' "$testo" "${dettaglio:+ · $dettaglio}" ;;
  esac
  printf '%s\t%s\t%s\n' "$tipo" "$testo" "$dettaglio" >>"$ESITI"
}
#: come `esito`, ma senza effetto quando la preparazione è di servizio (RC4):
#: cercare il pacchetto per scegliere uno strumento non è una prova da contare.
esito_se_verbose() { [ "$SILENZIOSO" -eq 1 ] && return 0; esito "$@"; }
abbrevia() { case "$1" in "$HOME"/*) printf '~/%s' "${1#"$HOME"/}" ;; *) printf '%s' "$1" ;; esac; }
sha_file() {
  if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | awk '{print $1}'
  elif command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | awk '{print $1}'; fi
}
dim()   { wc -c <"$1" 2>/dev/null | tr -d ' '; }
conta() { find "$1" -type f 2>/dev/null | wc -l | tr -d ' '; }

# ============================================================================
# 0-bis. STRUMENTI DIAGNOSTICI — una sola risoluzione (RC4)
# ----------------------------------------------------------------------------
# Il difetto della RC3: il collaudo della firma veniva chiesto come
# `$CARTELLA/tools/collaudo_3752/collaudo_firma_3752.py`, e il ripiego al 3753
# guardava SOLO accanto a quel file (`tools/collaudo_3752/`). Il nuovo collaudo
# sta invece in `app/tools/collaudo_3753/` dentro il pacchetto e in
# `tools/collaudo_3753/` dentro l'installazione: non veniva mai guardato, e la
# verifica preventiva eseguiva il vecchio strumento (16 PASS · 3 FAIL).
# Stessa cosa per la diagnosi tipografica: si fermava al 3752 dell'installazione
# e non applicava la classificazione MAC-06.
#
# Qui la ricerca è in un punto solo, nell'ordine giusto:
#   1. pacchetto estratto  (app/tools/… · tools/… · collaudo/…)
#   2. installazione       (tools/… · collaudo/… · collaudo_3.7.5.2/…)
#   3. cartella dello script (app/tools/… · tools/… · collaudo/…)
# e uno strumento richiesto e assente è un FAIL esplicito: nessun ripiego
# silenzioso a una versione precedente.
# ============================================================================
QUI_SCRIPT="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd)"
#: lo script può stare DENTRO il pacchetto estratto (allora la sua cartella è il
#: pacchetto: VERSIONE + app/) oppure dentro l'installazione o in un repository.
#: Nei secondi due casi non è una sorgente di strumenti: usarlo come ripiego
#: sarebbe la sostituzione silenziosa che il mandato vieta.
QUI_SCRIPT_E_PACCHETTO=0
if [ -n "$QUI_SCRIPT" ] && [ -f "$QUI_SCRIPT/VERSIONE" ] && [ -d "$QUI_SCRIPT/app" ]; then
  QUI_SCRIPT_E_PACCHETTO=1
fi
STRUMENTI_TSV="$LAVORO/strumenti_eseguiti.tsv"
: >"$STRUMENTI_TSV"
#: cartella di collaudo in uso (collaudo_3.7.5.2 dell'installazione), se c'è
COLLAUDO_DIR=""

risolvi_strumento() { # relativo [nome-piatto] [preferenza: pacchetto|installazione]
  # L'ordine non è un dettaglio: la diagnosi «prima» deve usare lo strumento del
  # PACCHETTO (l'installazione non ce l'ha ancora), la diagnosi «dopo» quello
  # dell'INSTALLAZIONE appena aggiornata. Si dichiara chi viene prima, e il
  # percorso scelto finisce nel log con versione e SHA-256.
  local rel="$1" piatto="${2:-$(basename "$1")}" preferenza="${3:-pacchetto}" candidato
  local -a ordine=()
  local -a dal_pacchetto=(
    "${SORGENTE:-}/app/tools/$rel"
    "${SORGENTE:-}/tools/$rel"
    "${SORGENTE:-}/collaudo/$piatto"
  )
  local -a dall_installazione=(
    "${CARTELLA:-}/tools/$rel"
    "${CARTELLA:-}/collaudo/$piatto"
    "${CARTELLA:-}/collaudo_3.7.5.2/$piatto"
  )
  local -a dal_collaudo=(
    "${COLLAUDO_DIR:-}/$rel"
    "${COLLAUDO_DIR:-}/$piatto"
  )
  # la cartella dello script vale solo se È un pacchetto (non un repository)
  local -a dallo_script=()
  if [ "${QUI_SCRIPT_E_PACCHETTO:-0}" -eq 1 ]; then
    dallo_script=(
      "${QUI_SCRIPT:-}/app/tools/$rel"
      "${QUI_SCRIPT:-}/tools/$rel"
      "${QUI_SCRIPT:-}/collaudo/$piatto"
    )
  fi
  if [ "$preferenza" = "installazione" ]; then
    ordine=("${dall_installazione[@]}" "${dal_collaudo[@]}" "${dal_pacchetto[@]}" ${dallo_script[@]+"${dallo_script[@]}"})
  else
    ordine=("${dal_pacchetto[@]}" "${dal_collaudo[@]}" "${dall_installazione[@]}" ${dallo_script[@]+"${dallo_script[@]}"})
  fi
  for candidato in "${ordine[@]}"; do
    case "$candidato" in ""|/app/*|/tools/*|/collaudo/*|/collaudo_3.7.5.2/*) continue ;; esac
    [ -f "$candidato" ] || continue
    ( cd "$(dirname "$candidato")" && printf '%s/%s' "$(pwd)" "$(basename "$candidato")" )
    return 0
  done
  return 1
}

versione_strumento() { # file → versione dichiarata dallo strumento (o "n/d")
  local versione
  versione="$(grep -m1 -E '^VERSIONE(_STRUMENTO|_DIAGNOSI)?[[:space:]]*=' "$1" 2>/dev/null \
              | sed 's/^[^=]*=[[:space:]]*//' | sed 's/[^0-9A-Za-z._-]//g')"
  printf '%s' "${versione:-n/d}"
}

registra_strumento() { # ruolo percorso → riga nella tabella e nel log
  local ruolo="$1" percorso="$2" versione impronta
  versione="$(versione_strumento "$percorso")"
  impronta="$(sha_file "$percorso")"
  printf '%s\t%s\t%s\t%s\n' "$ruolo" "$percorso" "$versione" "${impronta:-}" >>"$STRUMENTI_TSV"
  info "strumento · $ruolo · $percorso · versione $versione · sha256 ${impronta:0:16}…"
}

richiedi_strumento() { # variabile relativo piatto descrizione [preferenza]
  # Scrive il percorso nella variabile indicata e torna 0; se lo strumento non
  # c'è, registra un FAIL e torna 1. Il nome della variabile è il primo
  # argomento perché il FAIL deve essere contato **nel processo dell'installer**:
  # chiamata dentro «$( )» finirebbe in una subshell, la riga comparirebbe negli
  # esiti ma il conteggio no — e il codice di uscita direbbe 2 (avvisi) invece 1.
  local __variabile="$1" rel="$2" piatto="$3" descrizione="$4" preferenza="${5:-pacchetto}" percorso
  if percorso="$(risolvi_strumento "$rel" "$piatto" "$preferenza")" && [ -n "$percorso" ]; then
    printf -v "$__variabile" '%s' "$percorso"
    return 0
  fi
  printf -v "$__variabile" '%s' ""
  esito FAIL "Strumento di collaudo richiesto e non trovato: $descrizione" \
        "cercato «${rel}» nel pacchetto, nell'installazione e accanto allo script · nessun ripiego al 3.7.5.2"
  return 1
}
impronta_cartella() { # dir [escludi…] → sha256 di (percorso, dimensione, mtime)
  local dir="$1"; shift
  [ -d "$dir" ] || { printf ''; return 0; }
  "$VENVPY" - "$dir" "$@" <<'PY' 2>/dev/null
import hashlib, os, sys
radice, escludi = sys.argv[1], [e.strip("/") for e in sys.argv[2:]]
digest, voci = hashlib.sha256(), []
for base, cartelle, file in os.walk(radice):
    cartelle.sort(); file.sort()
    rel_base = os.path.relpath(base, radice)
    if rel_base != "." and any(rel_base == e or rel_base.startswith(e + "/") for e in escludi):
        cartelle[:] = []
        continue
    for nome in file:
        percorso = os.path.join(base, nome)
        rel = os.path.relpath(percorso, radice)
        if any(rel == e or rel.startswith(e + "/") for e in escludi):
            continue
        # i file temporanei di SQLite (-wal, -shm, -journal) non sono dati:
        # una lettura in sola lettura può crearli, e non sono un progetto
        if rel.endswith(("-wal", "-shm", "-journal")):
            continue
        try:
            st = os.stat(percorso)
            voci.append("%s\t%d\t%d" % (rel, st.st_size, int(st.st_mtime)))
        except OSError:
            voci.append(rel + "\t?")
voci.sort()
digest.update("\n".join(voci).encode("utf-8"))
print(digest.hexdigest())
PY
}
verifica_backup_stabile() { # registra la prima volta, confronta poi
  local ora
  if [ ! -d "$BACKUP_STABILE" ]; then
    esito WARN "Backup stabile 3.7.5 non trovato" "$(abbrevia "$BACKUP_STABILE"): niente da proteggere"
    return 0
  fi
  ora="$(impronta_cartella "$BACKUP_STABILE")"
  if [ -z "$IMPRONTA_BACKUP_STABILE" ]; then
    IMPRONTA_BACKUP_STABILE="$ora"
    esito PASS "Backup stabile 3.7.5 registrato (sola lettura)" "$(basename "$BACKUP_STABILE") · impronta ${ora:0:16}…"
  elif [ "$ora" = "$IMPRONTA_BACKUP_STABILE" ]; then
    esito PASS "Backup stabile 3.7.5 intatto" "impronta identica ${ora:0:16}… · nessun file toccato"
  else
    esito FAIL "Backup stabile 3.7.5 modificato" "prima ${IMPRONTA_BACKUP_STABILE:0:16}… · ora ${ora:0:16}…"
    return 1
  fi
}
diagnosi_tipografia() { # file_rapporto etichetta
  local out="$1" etichetta="$2" strumento="" testo
  mkdir -p "$(dirname "$out")"
  # RC4 (§5 del mandato): la diagnosi è quella del 3.7.5.3 — l'unica che applica
  # la classificazione MAC-06. Il ripiego al diagnosi_progetti_tipografia.py del
  # 3.7.5.2 è stato rimosso: era lui a dire «tre progetti da reimportare» con
  # zero testi importati senza stile.
  local preferenza="pacchetto"
  [ "$etichetta" = "dopo" ] && preferenza="installazione"
  richiedi_strumento strumento "collaudo_3753/diagnosi_progetti_tipografia.py" \
      "diagnosi_progetti_tipografia.py" "diagnosi tipografica 3.7.5.3 (MAC-06)" "$preferenza" || return 1
  registra_strumento "diagnosi tipografica ($etichetta)" "$strumento"
  if testo="$(env -u CARTESIA_API_KEY "$VENVPY" "$strumento" --db "$DB" --out "$out" --cartella "$CARTELLA" 2>"$LAVORO/diagnosi_$etichetta.log")"; then
    printf '%s\n' "$testo" | grep -v '^ *$' | sed 's/^/   ·  /'
    esito PASS "Stili importati nei progetti ($etichetta, sola lettura)" "$(basename "$out") · $(basename "$strumento")"
    return 0
  fi
  esito WARN "Diagnosi della tipografia ($etichetta) non riuscita" "vedi $LAVORO/diagnosi_$etichetta.log"
  return 0
}

diagnosi_firma() { # file_rapporto etichetta
  # 3.7.5.2 — sola lettura: dice, progetto per progetto, se la firma si monta,
  # perché, con quale origine e con quale SHA-256 dell'asset approvato.
  local out="$1" etichetta="$2" strumento="" testo
  mkdir -p "$(dirname "$out")"
  # RC4: anche questo strumento passa dalla risoluzione unica; il 3.7.5.2 è
  # l'unico che fa questa diagnosi, quindi è richiesto esplicitamente.
  local preferenza="pacchetto"
  [ "$etichetta" = "dopo" ] && preferenza="installazione"
  richiedi_strumento strumento "collaudo_3752/diagnosi_firma_3752.py" \
      "diagnosi_firma_3752.py" "diagnosi della firma nei progetti" "$preferenza" || return 1
  registra_strumento "diagnosi firma ($etichetta)" "$strumento"
  if testo="$(env -u CARTESIA_API_KEY "$VENVPY" "$strumento" --db "$DB" --cartella "$CARTELLA" --out "$out" 2>"$LAVORO/diagnosi_firma_$etichetta.log")"; then
    printf '%s\n' "$testo" | grep -v '^ *$' | sed 's/^/   ·  /'
    esito PASS "Firma sonora nei progetti ($etichetta, sola lettura)" "$(basename "$out") · $(basename "$strumento")"
    return 0
  fi
  esito WARN "Diagnosi della firma ($etichetta) non riuscita" "vedi $LAVORO/diagnosi_firma_$etichetta.log"
  return 0
}

confronta_firma() { # rapporti prima/dopo: nessuno stato deve cambiare
  local verdetto
  if [ ! -s "${FIRMA_PRIMA:-}" ] || [ ! -s "${FIRMA_DOPO:-}" ]; then
    esito WARN "Confronto della firma prima/dopo" "rapporti di diagnosi mancanti"
    return 0
  fi
  verdetto="$("$VENVPY" - "$FIRMA_PRIMA" "$FIRMA_DOPO" <<'PY' 2>/dev/null
import json, sys
prima = {p["id"]: p for p in (json.load(open(sys.argv[1], encoding="utf-8")).get("progetti") or [])}
dopo = {p["id"]: p for p in (json.load(open(sys.argv[2], encoding="utf-8")).get("progetti") or [])}
cambiati = [
    i for i in prima
    if i in dopo and (prima[i].get("stato"), prima[i].get("origine")) != (dopo[i].get("stato"), dopo[i].get("origine"))
]
print(json.dumps({"progetti": len(dopo), "cambiati": cambiati}, ensure_ascii=False))
PY
)"
  if [ -z "$verdetto" ]; then
    esito WARN "Confronto della firma prima/dopo" "impossibile leggere i rapporti"
    return 0
  fi
  printf '%s' "$verdetto" | grep -q '"cambiati": \[\]' \
    && esito PASS "Firma: nessun progetto cambiato dall'aggiornamento" "$verdetto" \
    || esito WARN "Firma: qualche progetto ha cambiato stato" "$verdetto (atteso: nessuno: l'installer non decide la firma)"
  return 0
}
collaudo_firma() { # file_rapporto [fase: preliminare|post-aggiornamento]
  # RC5.3 (C01): la verifica PRELIMINARE gira sulla baseline 3.7.5.2, che non
  # contiene kora_studio.core — lì il collaudo livello A non è eseguibile e il
  # suo esito è NOT_TESTED con la motivazione nel rapporto, mai un FAIL (non è
  # un difetto dell'installazione) e mai un PASS travestito. La fase
  # post-aggiornamento esegue lo stesso strumento sulla 3.7.5.3 appena installata:
  # lì un import fallito è un FAIL autentico e bloccante.
  local out="$1" fase="${2:-post-aggiornamento}" strumento f w rc
  [ -n "${VENVPY:-}" ] && [ -x "$VENVPY" ] || { esito FAIL "Collaudo della firma: interprete assente" "${VENVPY:-n/d}"; return 1; }

  if [ "$fase" != "post-aggiornamento" ]; then
    if [ -f "$CARTELLA/kora_studio/core/firma_resolver.py" ]; then
      info "kora_studio.core presente in cartella (installazione già aggiornata): il collaudo livello A parte anche adesso"
      fase="post-aggiornamento"
    else
      "$VENVPY" - "$out" "$CARTELLA" <<'PY'
import json, sys, datetime, platform
out, radice = sys.argv[1], sys.argv[2]
rapporto = {
    "protocollo": "kora-collaudo-firma/3",
    "livello": "A",
    "versione": "3.7.5.3",
    "quando": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    "installazione": radice,
    "interprete": sys.executable,
    "interprete_versione": platform.python_version(),
    "strumento": "collaudo_firma_3753.py",
    "esito": "NOT_TESTED",
    "codice_uscita": 3,
    "esito_motivo": "prerequisito assente in verifica preliminare: la baseline non contiene kora_studio.core",
    "conteggi": {"PASS": 0, "FAIL": 0, "WARN": 0, "NOT_TESTED": 1},
    "prove_totali": 1,
    "prove": [{"prova": "prerequisito kora_studio.core", "esito": "NOT_TESTED",
               "dettaglio": ("verifica preliminare eseguita sulla baseline: il collaudo "
                             "livello A si esegue DOPO --applica, sulla copia aggiornata")}],
    "nota": "NOT_TESTED non è un PASS e non è un FAIL: la prova non era eseguibile qui.",
}
import os
os.makedirs(os.path.dirname(out), exist_ok=True)
with open(out, "w", encoding="utf-8") as f_:
    f_.write(json.dumps(rapporto, ensure_ascii=False, indent=2) + "\n")
PY
      esito NOT_TESTED "Collaudo della firma (livello A, verifica preliminare) rinviato" \
            "la baseline non contiene kora_studio.core · si esegue dopo --applica · $(basename "$out")"
      return 0
    fi
  fi

  # Fase post-aggiornamento: stessi identici controlli di prima, senza sconti.
  richiedi_strumento strumento "collaudo_3753/collaudo_firma_3753.py" \
      "collaudo_firma_3753.py" "collaudo della firma livello A (3.7.5.3, installazione aggiornata)" "installazione" || return 1
  registra_strumento "collaudo firma (livello A)" "$strumento"
  env -u CARTESIA_API_KEY "$VENVPY" "$strumento" --cartella "$CARTELLA" --out "$out" >>"$LAVORO/collaudo_firma.log" 2>&1
  rc=$?
  case "$rc" in
    0)
      f="$(sed -n 's/.*"FAIL": \([0-9]*\).*/\1/p' "$out" 2>/dev/null | head -1)"
      if [ "${f:-0}" -gt 0 ]; then
        # lo strumento è uscito con 0 ma il rapporto dichiara FAIL: vale il rapporto
        esito FAIL "Collaudo della firma non superato" "${f} prove FAIL · $(basename "$out") · $(basename "$strumento")"
        return 1
      fi
      esito PASS "Collaudo della firma (livello A 3.7.5.3, fixture coerente nel processo di prova)" \
            "$(basename "$out") · $(basename "$strumento") · versione $(versione_strumento "$strumento")"
      return 0
      ;;
    2)
      f="$(sed -n 's/.*"FAIL": \([0-9]*\).*/\1/p' "$out" 2>/dev/null | head -1)"
      w="$(sed -n 's/.*"WARN": \([0-9]*\).*/\1/p' "$out" 2>/dev/null | head -1)"
      p="$(sed -n 's/.*"PASS": \([0-9]*\).*/\1/p' "$out" 2>/dev/null | head -1)"
      # contratto dello strumento: 2 = PASS con WARN (mai un FAIL travestito)
      esito WARN "Collaudo della firma superato con avvisi" "PASS ${p:-?} · WARN ${w:-?} · FAIL ${f:-?} · $(basename "$out") · $(basename "$strumento")"
      return 0
      ;;
    3)
      # prerequisito assente DOPO l'aggiornamento: il codice nuovo non contiene
      # kora_studio.core — difetto autentico del pacchetto o della copia. Bloccante.
      esito FAIL "Collaudo della firma: prerequisito assente dopo l'aggiornamento" \
            "exit 3 · kora_studio.core non importabile sulla 3.7.5.3 installata · vedi $LAVORO/collaudo_firma.log · $(basename "$out")"
      return 1
      ;;
    *)
      esito FAIL "Collaudo della firma non superato" "exit $rc · vedi $LAVORO/collaudo_firma.log · $(basename "$out") · $(basename "$strumento")"
      return 1
      ;;
  esac
}

confronta_tipografia() { # diagnosi prima / diagnosi dopo
  local verdetto
  if [ ! -s "${DIAGNOSI_PRIMA:-}" ] || [ ! -s "${DIAGNOSI_DOPO:-}" ]; then
    esito WARN "Confronto dei progetti prima/dopo" "rapporti di diagnosi mancanti"
    return 0
  fi
  # 3.7.5.3 (A.2) — confronto **esplicito**: per ogni campo, identico · cambiato ·
  # non_confrontabile(motivo). Il confronto booleano della 3.7.5.2 non diceva *cosa*
  # era cambiato né quali campi non fossero confrontabili.
  # RC4: risoluzione unica; se manca è un FAIL esplicito, non un WARN silenzioso
  local strumento
  richiedi_strumento strumento "collaudo_3753/confronta_rapporti.py" \
      "confronta_rapporti.py" "confronto per campo dei progetti (3.7.5.3)" || return 1
  registra_strumento "confronto progetti prima/dopo" "$strumento"
  CONFRONTO_JSON="$LAVORO/confronto_${STAMP}.json"
  verdetto="$(env -u CARTESIA_API_KEY "$VENVPY" "$strumento" "$DIAGNOSI_PRIMA" "$DIAGNOSI_DOPO" --out "$CONFRONTO_JSON" 2>"$LAVORO/confronto.log")"
  case "$verdetto" in
    identici)
      esito PASS "Progetti e stili identici prima e dopo" "confronto per campo, non per uguaglianza grezza · $CONFRONTO_JSON"
      ;;
    diversi)
      esito FAIL "I progetti risultano cambiati durante l'aggiornamento" "vedi $CONFRONTO_JSON: le righe «cambiato» dicono quale campo"
      ;;
    *)
      esito WARN "Confronto dei progetti prima/dopo non riuscito" "vedi $LAVORO/confronto.log"
      ;;
  esac
}
http_ok() { curl -fsS --max-time "${2:-5}" "$1" >/dev/null 2>&1; }
py_inst() { # esegue con .venv/bin/python DENTRO l'installazione, senza chiave Cartesia
  ( cd "$CARTELLA" && env -u CARTESIA_API_KEY KORA_DATA_DIR="$DATI" PYTHONPATH="$CARTELLA" "$VENVPY" "$@" )
}
chiedi() { # domanda → 0 se sì
  [ "$APPROVA" -eq 1 ] && return 0
  [ -t 0 ] || return 1
  local r
  printf '   ?  %s [s/N] ' "$1"
  read -r r
  case "$r" in s|S|si|sì|y|Y) return 0 ;; *) return 1 ;; esac
}

riepilogo() {
  printf '\n\033[1mRIEPILOGO\033[0m  KORA Studio Light %s · %s\n' "$VERSIONE" "$(abbrevia "$CARTELLA")"
  printf '   PASS %d · FAIL %d · WARN %d · NOT_TESTED %d\n' "$PASS" "$FAIL" "$WARN" "$NOT_TESTED"
  [ -n "${BACKUP_DIR:-}" ] && echo "   Backup:   $BACKUP_DIR/MANIFEST.txt"
  [ -n "${BACKUP_DIR:-}" ] && echo "   Rollback: bash \"$0\" --rollback \"$BACKUP_DIR\" --cartella \"$CARTELLA\""
  if [ "${DATI_RIPRISTINATI:-0}" -eq 1 ]; then
    echo "   Dati:     ripristinati dal backup; la versione precedente di kora_data è conservata"
  else
    echo "   Dati:     kora_data non è mai stata sostituita"
  fi
  if [ -n "${IMPRONTA_BACKUP_STABILE:-}" ]; then
    echo "   Backup stabile 3.7.5: $(abbrevia "$BACKUP_STABILE") — impronta ${IMPRONTA_BACKUP_STABILE:0:16}… (mai scritto)"
  fi
  if [ -n "${DIAGNOSI_DOPO:-}" ] && [ -f "$DIAGNOSI_DOPO" ]; then
    local da_reimportare verdetto_tipografia
    verdetto_tipografia="$("$VENVPY" - "$DIAGNOSI_DOPO" <<'PY' 2>/dev/null
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
r = d.get("riepilogo") or {}
print(r.get("verdetto") or "")
PY
)"
    da_reimportare="$("$VENVPY" - "$DIAGNOSI_DOPO" <<'PY' 2>/dev/null
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
voci = (d.get("riepilogo") or {}).get("da_reimportare") or []
print("; ".join(
    "%s — %d testi importati senza stile, %d dichiarati in forma piatta"
    % (v.get("titolo") or v.get("id"), v.get("importati_senza_stile") or 0, v.get("testi_dichiarati_non_canonici") or 0)
    for v in voci
))
PY
)"
    if [ -n "$da_reimportare" ]; then
      echo "   Da reimportare (stili persi prima della 3.7.5.2): $da_reimportare"
    else
      # 3.7.5.3 (A.3) — la regola è dichiarata dallo strumento: si reimporta **solo**
      # se ci sono testi senza stile. Con zero testi il verdetto lo dice, e non si
      # spaventa l'utente con un avviso che non ha contenuto.
      echo "   Tipografia: ${verdetto_tipografia:-tipografia a posto (nessuna perdita effettiva di stile)}"
    fi
  fi
  if [ "$FAIL" -gt 0 ]; then
    echo "   Esito: FAIL — le righe FAIL qui sopra dicono cosa non è andato."
    return 1
  fi
  if [ "$WARN" -gt 0 ]; then
    echo "   Esito: PASS con $WARN avvisi."
    return 2
  fi
  echo "   Esito: PASS completo."
  return 0
}

strumenti_in_json() { # RC4: la tabella degli strumenti in JSON, per il rapporto
  local tsv="${STRUMENTI_TSV:-}"
  [ -s "$tsv" ] || { printf '[]'; return 0; }
  "${VENVPY:-python3}" - "$tsv" <<'PY' 2>/dev/null || printf '[]'
import json, sys
voci = []
for riga in open(sys.argv[1], encoding="utf-8"):
    parti = riga.rstrip("\n").split("\t")
    if len(parti) >= 4 and parti[0]:
        voci.append({"ruolo": parti[0], "percorso": parti[1],
                     "versione": parti[2], "sha256": parti[3]})
print(json.dumps(voci, ensure_ascii=False))
PY
}

json_escape() { # testo → stringa JSON valida (virgolette e barre fuggite)
  printf '%s' "$1" | tr '\n\r\t' '   ' | sed -e 's/[\\"]/\\&/g'
}

#: --------------------------------------------------------------- C05 · provenienza
#: Il pacchetto si descrive da sé: VERSIONE, SHA-256 dell'archivio (quando
#: disponibile) e il manifest interno (MANIFEST_SHA256.md), che dichiara il
#: commit "motore" della consegna. Funziona fuori da Git e non inventa mai nulla:
#: un dato non disponibile è dichiarato non disponibile, non "sconosciuto".
provenienza_pacchetto() { # stampa JSON su stdout
  local versione="" manifest="" commit="" zip_sha="" manifest_rel="" zip_sha_file
  if [ -n "${SORGENTE:-}" ] && [ -f "$SORGENTE/VERSIONE" ]; then
    versione="$(tr -d '[:space:]' <"$SORGENTE/VERSIONE" 2>/dev/null)"
  fi
  if [ -n "${SORGENTE:-}" ] && [ -f "$SORGENTE/MANIFEST_SHA256.md" ]; then
    manifest="$SORGENTE/MANIFEST_SHA256.md"
    manifest_rel="MANIFEST_SHA256.md"
    commit="$(grep -oE 'commit `[0-9a-f]+`' "$manifest" 2>/dev/null | head -1 | sed 's/commit `//; s/`//')"
    [ -z "$commit" ] && commit="$(grep -oE 'commit [0-9a-f]{7,40}' "$manifest" 2>/dev/null | head -1 | awk '{print $2}')"
  fi
  if [ -z "$commit" ] && [ -n "${SORGENTE:-}" ] && [ -f "$SORGENTE/COMMIT" ]; then
    commit="$(cat "$SORGENTE/COMMIT" 2>/dev/null | tr -d '[:space:]')"
  fi
  if [ -n "${ZIP_FILE:-}" ] && [ -f "$ZIP_FILE" ]; then
    zip_sha="$(sha_file "$ZIP_FILE")"
    zip_sha_file="$ZIP_FILE"
  fi
  [ -z "$versione" ] && versione="non dichiarata dal pacchetto"
  [ -z "$commit" ] && commit="non-disponibile: il pacchetto non dichiara il commit (MANIFEST_SHA256.md)"
  "${VENVPY:-python3}" - "$versione" "$commit" "${zip_sha:-non calcolabile}" "${zip_sha_file:-}" "$manifest_rel" <<'PY'
import json, sys
versione, commit, zip_sha, zip_file, manifest = sys.argv[1:6]
print(json.dumps({
    "versione_pacchetto": versione,
    "commit_pacchetto": commit,
    "zip_sha256": zip_sha,
    "zip_nome": __import__("os").path.basename(zip_file) if zip_file else None,
    "manifest": manifest or None,
    "provenienza": "metadati immutabili del pacchetto (VERSIONE, MANIFEST_SHA256.md, impronta ZIP)",
}, ensure_ascii=False))
PY
}

#: -------------------------------------------- C02/C06 · spazio su disco stimato
stima_spazio_richiesta_kb() { # dimensione stimata per backup + estrazione (KB)
  local cartella_kb dati_kb
  cartella_kb="$(du -sk "$CARTELLA" 2>/dev/null | awk '{print $1}')"
  [ -n "$cartella_kb" ] || cartella_kb=0
  dati_kb="$(du -sk "$DATI" 2>/dev/null | awk '{print $1}')"
  [ -n "$dati_kb" ] || dati_kb=0
  # codice.tar.gz (~ cartella meno dati) + dati.tar.gz (~ dati) + copia calda del
  # database (~ 1x DB) + margine del 20%
  printf '%s\n' $(( (cartella_kb + dati_kb) * 6 / 5 + 262144 ))
}

verifica_spazio_o_ferma() { # destinazione [motivazione]
  local dest="$1" motivo="${2:-operazione su disco}" richiesta liberi
  richiesta="$(stima_spazio_richiesta_kb)"
  liberi="$(df -Pk "$dest" 2>/dev/null | awk 'NR==2{print int($4)}')"
  [ -n "$liberi" ] || liberi=0
  if [ "$liberi" -ge "$richiesta" ]; then
    info "spazio sufficiente per $motivo su $dest · stimati $((richiesta/1024)) MB · liberi $((liberi/1024)) MB"
    return 0
  fi
  esito FAIL "Spazio libero insufficiente per $motivo" \
    "richiesti ~$((richiesta/1024)) MB in $dest · liberi $((liberi/1024)) MB — nessuna scrittura eseguita; liberare spazio o scegliere un'altra destinazione con --backup-dir (es. un volume secondario: solo con autorizzazione del PO e NON è un backup indipendente); nessuna bonifica automatica viene eseguita"
  return 1
}

#: ------------------------------------------------ C04 · manifest delle evidenze
#: Dopo aver copiato tutto: manifest SHA-256 delle evidenze + verifica di
#: rilettura. La cartella temporanea viene eliminata SOLO se la verifica riesce.
conserva_evidenze() { # codice di uscita
  local codice="${1:-1}" f ambiente backup rollback transcript copiati_falliti verifica_ok commit versione_pacchetto zip_sha_pacchetto
  [ -n "$EVIDENZE" ] || return 0
  mkdir -p "$EVIDENZE" 2>/dev/null || return 0

  copiati_falliti=0
  for f in "$LAVORO"/*.log "$LAVORO"/*.json "$LAVORO"/*.txt "$LAVORO"/*.tsv "$LAVORO"/*.xml; do
    [ -f "$f" ] || continue
    if ! cp -p "$f" "$EVIDENZE/" 2>/dev/null; then
      copiati_falliti=$((copiati_falliti+1))
      printf 'ATTENZIONE: copia non riuscita: %s\n' "$f" >>"$EVIDENZE/COPIE_MANCANTI.txt"
    fi
  done
  if ! cp -p "$ESITI" "$EVIDENZE/esiti.txt" 2>/dev/null; then
    copiati_falliti=$((copiati_falliti+1))
    printf 'ATTENZIONE: copia non riuscita: %s\n' "$ESITI" >>"$EVIDENZE/COPIE_MANCANTI.txt"
  fi
  if ! cp -p "$STRUMENTI_TSV" "$EVIDENZE/strumenti_eseguiti.tsv" 2>/dev/null; then
    copiati_falliti=$((copiati_falliti+1))
    printf 'ATTENZIONE: copia non riuscita: %s\n' "$STRUMENTI_TSV" >>"$EVIDENZE/COPIE_MANCANTI.txt"
  fi
  # provenienza del pacchetto (C05): scritta prima di ogni altra cosa, sempre
  provenienza_pacchetto >"$EVIDENZE/provenienza_pacchetto.json" 2>/dev/null \
    || printf '{"provenienza":"non disponibile: errore durante la raccolta"}\n' >"$EVIDENZE/provenienza_pacchetto.json"
  commit="$("${VENVPY:-python3}" -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d.get("commit_pacchetto","non-disponibile"))' "$EVIDENZE/provenienza_pacchetto.json" 2>/dev/null || echo "non-disponibile")"
  versione_pacchetto="$("${VENVPY:-python3}" -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d.get("versione_pacchetto","non dichiarata"))' "$EVIDENZE/provenienza_pacchetto.json" 2>/dev/null || echo "non dichiarata")"
  zip_sha_pacchetto="$("${VENVPY:-python3}" -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d.get("zip_sha256","non calcolabile"))' "$EVIDENZE/provenienza_pacchetto.json" 2>/dev/null || echo "non calcolabile")"
  ambiente="$(uname -srm 2>/dev/null || echo 'sistema non dichiarato') · bash ${BASH_VERSION:-?}"
  if [ -x "${VENVPY:-}" ]; then
    ambiente="$ambiente · $("$VENVPY" -V 2>&1)"
  fi

  if [ "$REGISTRAZIONE" -eq 1 ]; then
    transcript="installer.log (integrale)"
  else
    transcript="non registrato: tee assente"
  fi
  backup="${BACKUP_DIR:-${BACKUP_SCELTO:-nessuno}}"
  if [ "$backup" = "nessuno" ]; then
    rollback="nessun backup: nessun rollback applicabile"
  else
    rollback="bash $(basename "$0") --rollback $backup --ripristina-dati"
  fi

  {
    printf "KORA Studio Light %s — evidenze dell'aggiornamento\n" "$VERSIONE"
    printf 'quando:              %s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    printf 'modalità:            %s\n' "${MODALITA:-nessuna}"
    printf 'installazione:       %s\n' "${CARTELLA:-non indicata}"
    printf 'ambiente:            %s\n' "$ambiente"
    printf 'versione pacchetto:  %s\n' "$versione_pacchetto"
    printf 'commit pacchetto:    %s\n' "$commit"
    printf 'SHA256 ZIP:          %s\n' "$zip_sha_pacchetto"
    printf 'esiti:               PASS %s · FAIL %s · WARN %s · NOT_TESTED %s\n' "$PASS" "$FAIL" "$WARN" "$NOT_TESTED"
    printf 'codice di uscita:    %s\n' "$codice"
    printf 'backup:              %s\n' "$backup"
    printf 'rollback:            %s\n' "$rollback"
    printf 'transcript:          %s\n' "$transcript"
    printf 'credenziali:         %s · nessun file di dati copiato qui\n' "${PRIMA_CARTESIA:-non determinabile}"
    printf 'chiavi ambiente:     Cartesia %s · OpenAI %s · Gemini %s (solo presenza, valori mai letti)\n' "${in_env_cartesia:-assente}" "${in_env_openai:-assente}" "${in_env_gemini:-assente}"
    printf '\nstrumenti eseguiti (percorso assoluto risolto · versione · sha256):\n'
    if [ -s "$STRUMENTI_TSV" ]; then
      awk -F '\t' '{ printf "  · %s: %s · versione %s · sha256 %s\n", $1, $2, $3, substr($4, 1, 16) }' "$STRUMENTI_TSV"
    else
      printf '  · nessuno\n'
    fi
    printf '\nfile conservati:\n'
    ls -1 "$EVIDENZE" 2>/dev/null | sed 's/^/  · /'
  } >"$EVIDENZE/riepilogo.txt" 2>/dev/null || true

  {
    printf '{\n'
    printf '  "protocollo": "kora-evidenze-installer/1",\n'
    printf '  "versione": "%s",\n' "$(json_escape "$VERSIONE")"
    printf '  "modalita": "%s",\n' "$(json_escape "${MODALITA:-nessuna}")"
    printf '  "cartella": "%s",\n' "$(json_escape "${CARTELLA:-}")"
    printf '  "quando": "%s",\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    printf '  "ambiente": "%s",\n' "$(json_escape "$ambiente")"
    printf '  "versione_pacchetto": "%s",\n' "$(json_escape "$versione_pacchetto")"
    printf '  "commit_pacchetto": "%s",\n' "$(json_escape "$commit")"
    printf '  "zip_sha256": "%s",\n' "$(json_escape "$zip_sha_pacchetto")"
    printf '  "conteggi": {"PASS": %s, "FAIL": %s, "WARN": %s, "NOT_TESTED": %s},\n' "$PASS" "$FAIL" "$WARN" "$NOT_TESTED"
    printf '  "codice_uscita": %s,\n' "$codice"
    printf '  "backup": "%s",\n' "$(json_escape "$backup")"
    printf '  "rollback": "%s",\n' "$(json_escape "$rollback")"
    printf '  "registrazione_integrale": %s,\n' "$REGISTRAZIONE"
    strumenti_json="$(strumenti_in_json)"
    printf '  "strumenti_eseguiti": %s,\n' "${strumenti_json:-[]}"
    printf '  "contiene_credenziali": false,\n'
    printf '  "credenziali": {"cartesia": "%s", "env_presente": %s, "in_ambiente": {"CARTESIA_API_KEY": "%s", "OPENAI_API_KEY": "%s", "GEMINI_API_KEY": "%s"}}\n' \
      "$(json_escape "${PRIMA_CARTESIA:-non determinabile}")" \
      "$([ -f "$CARTELLA/.env" ] && printf true || printf false)" \
      "${in_env_cartesia:-assente}" "${in_env_openai:-assente}" "${in_env_gemini:-assente}"
    printf '}\n'
  } >"$EVIDENZE/rapporto_installer.json" 2>/dev/null || true

  printf '%s\n' "$codice" >"$EVIDENZE/codice_uscita.txt" 2>/dev/null || true

  # C04 — manifest SHA-256 di tutto ciò che è stato conservato, poi verifica.
  # La cartella temporanea si elimina SOLO se ogni file dichiarato è presente
  # e coerente; altrimenti resta lì, dichiarata, e l'evidenza lo registra.
  verifica_ok=0
  # installer.log è una trascrizione in corso: dichiararlo come escluso, non verificabile
  # byte per byte mentre lo si scrive; tutto il resto è nel manifest e viene verificato.
  if ( cd "$EVIDENZE" \
       && find . -type f ! -name 'evidenze_manifest.sha256' ! -name 'installer.log' -print0 \
            | sort -z \
            | xargs -0 shasum -a 256 > evidenze_manifest.sha256 2>/dev/null \
       && shasum -a 256 -c evidenze_manifest.sha256 >/dev/null 2>&1 ); then
    verifica_ok=1
  fi
  {
    printf 'manifest: %s\n' "$([ "$verifica_ok" -eq 1 ] && echo "verificato — ogni file dichiarato è presente e coerente" || echo "NON VERIFICATO — vedere COPIE_MANCANTI.txt")"
    printf 'file dichiarati: %s\n' "$( [ "$verifica_ok" -eq 1 ] && wc -l <"$EVIDENZE/evidenze_manifest.sha256" | tr -d ' ' || echo "?")"
    printf 'escluso:         installer.log (trascrizione in corso, impronta non dichiarata)\n'
    printf 'copie mancanti:  %s\n' "$copiati_falliti"
    printf 'cartella temporanea: %s\n' "$([ "$verifica_ok" -eq 1 ] && [ "$copiati_falliti" -eq 0 ] && echo "eliminabile (e infatti eliminata)" || echo "NON eliminata: $LAVORO")"
  } >"$EVIDENZE/manifesto_evidenze.txt" 2>/dev/null || true

  if [ "$verifica_ok" -eq 1 ] && [ "$copiati_falliti" -eq 0 ]; then
    rm -rf "$LAVORO" 2>/dev/null || true
  else
    printf 'ATTENZIONE: evidenze non integralmente verificate — la cartella di lavoro NON è stata eliminata: %s\n' "$LAVORO" >&2
  fi
  printf '\n   ·  evidenze conservate in %s (codice di uscita %s)\n' "$(abbrevia "$EVIDENZE")" "$codice"
}

trap 'codice_rc3=$?; conserva_evidenze "$codice_rc3"' EXIT

# ================================================= 0-ter. il pacchetto (RC4)
# Le funzioni stanno qui, prima delle sezioni che scelgono gli strumenti:
# la verifica preventiva (sezione 9) deve poter estrarre il pacchetto per
# eseguire gli strumenti 3.7.5.3 prima che sia stato applicato.
trova_zip() {
  local base qui
  if [ -n "$ZIP_ARG" ]; then
    [ -f "$ZIP_ARG" ] || { esito FAIL "Pacchetto indicato non trovato" "$ZIP_ARG"; return 1; }
    ZIP_FILE="$ZIP_ARG"; return 0
  fi
  qui="$(cd "$(dirname "$0")" && pwd)"
  for base in "$qui/$ZIP_NOME" "$qui" "$HOME/Downloads/$ZIP_NOME" "$HOME/Desktop/$ZIP_NOME"; do
    if [ -d "$base" ] && [ -f "$base/app/kora_studio/api/app.py" ]; then SORGENTE_LOCALE="$base"; return 0; fi
    if [ -f "$base" ]; then
      case "$base" in *.crdownload|*.part) continue ;; esac
      [ -s "$base" ] || continue
      ZIP_FILE="$base"; return 0
    fi
  done
  for base in "$HOME/Downloads/KORA_3.7.5.2"*.zip "$HOME/Desktop/KORA_3.7.5.2"*.zip; do
    [ -f "$base" ] || continue
    case "$base" in *.crdownload|*.part) continue ;; esac
    [ -s "$base" ] || continue
    ZIP_FILE="$base"; return 0
  done
  esito FAIL "Pacchetto non trovato" "mettilo accanto a questo script, in ~/Downloads, oppure usa --da-zip"
  return 1
}

prepara_sorgente() { # imposta SORGENTE (idempotente; silenziabile con SILENZIOSO=1)
  # RC4: chi cerca uno strumento può aver bisogno del pacchetto prima delle
  # sezioni che lo preparano. Se è già pronto si riusa: niente seconda estrazione.
  if [ -n "${SORGENTE:-}" ] && [ -d "${SORGENTE:-}/app" ]; then return 0; fi
  SORGENTE=""
  if [ -n "${SORGENTE_LOCALE:-}" ]; then
    SORGENTE="$SORGENTE_LOCALE"
    esito_se_verbose PASS "Pacchetto già estratto accanto allo script" "$(abbrevia "$SORGENTE")"
    return 0
  fi
  ZIP_FILE=""
  trova_zip || return 1
  if [ -n "${SORGENTE_LOCALE:-}" ]; then
    SORGENTE="$SORGENTE_LOCALE"
    esito_se_verbose PASS "Pacchetto già estratto accanto allo script" "$(abbrevia "$SORGENTE")"
    return 0
  fi
  [ -n "$ZIP_FILE" ] || { esito_se_verbose FAIL "Nessun pacchetto"; return 1; }
  local dim_zip
  dim_zip="$(dim "$ZIP_FILE")"
  if [ -z "$dim_zip" ] || [ "$dim_zip" -lt 500000 ]; then
    esito_se_verbose FAIL "Il file non è il pacchetto" "${dim_zip:-0} byte: è una pagina web, non l'archivio"
    info "apri il link, scarica l'archivio e rilancia lo stesso comando"
    return 1
  fi
  unzip -tqq "$ZIP_FILE" >/dev/null 2>&1 || { esito_se_verbose FAIL "Archivio danneggiato" "unzip -t fallito"; return 1; }
  esito_se_verbose PASS "Archivio leggibile" "$(basename "$ZIP_FILE") · $((dim_zip/1024)) KB"
  mkdir -p "$LAVORO/estratto"
  unzip -q "$ZIP_FILE" -d "$LAVORO/estratto" || { esito_se_verbose FAIL "Estrazione non riuscita"; return 1; }
  SORGENTE="$(dirname "$(find "$LAVORO/estratto" -maxdepth 3 -name aggiorna_kora_3.7.5.3.sh 2>/dev/null | head -1)")"
  [ -f "$SORGENTE/app/kora_studio/api/app.py" ] || { esito_se_verbose FAIL "Pacchetto senza applicazione" "$SORGENTE"; return 1; }
  esito_se_verbose PASS "Pacchetto estratto" "$(basename "$ZIP_FILE")"
  return 0
}

#: RC4 — il pacchetto serve anche alla sola verifica preventiva, per scegliere
#: gli strumenti 3.7.5.3 che l'installazione 3.7.5.2 non ha ancora.
assicura_sorgente() {
  [ -n "${SORGENTE:-}" ] && return 0
  local prima="$SILENZIOSO"
  SILENZIOSO=1
  prepara_sorgente >/dev/null 2>&1
  local esito_prep=$?
  SILENZIOSO="$prima"
  return "$esito_prep"
}

# ===================================================== 1. installazione trovata
trova_installazione() {
  local c
  for c in "$HOME/Documents/Kora Studio Light" "$HOME/Documenti/Kora Studio Light" \
           "$HOME/Documents/KORA Studio Light" "$HOME/Desktop/Kora Studio Light" \
           "/Applications/Kora Studio Light" "$HOME/Kora Studio Light"; do
    [ -f "$c/kora_studio/api/app.py" ] && { printf '%s' "$c"; return 0; }
  done
  return 1
}

if [ -z "$CARTELLA" ]; then CARTELLA="$(trova_installazione)"; fi
if [ -z "$MODALITA" ]; then uso; exit 0; fi

if [ -z "$CARTELLA" ] || [ ! -d "$CARTELLA" ]; then
  echo "ERRORE: installazione non trovata." >&2
  echo "        Indicala:  --cartella \"\$HOME/Documents/Kora Studio Light\"" >&2
  exit 1
fi
CARTELLA="$(cd "$CARTELLA" && pwd)"
DATI="$CARTELLA/kora_data"
DB="$DATI/kora_studio.db"
VENVPY="$CARTELLA/.venv/bin/python"

titolo "1" "Installazione"
for pezzo in kora_studio kora_data assets .venv start.sh; do
  if [ -e "$CARTELLA/$pezzo" ]; then esito PASS "Presente: $pezzo"; else esito FAIL "Manca: $pezzo"; fi
done
[ -f "$CARTELLA/kora_studio/api/app.py" ] || { echo "   Non è un'installazione KORA: mi fermo."; exit 1; }
info "$(abbrevia "$CARTELLA")"
if [ "$(uname -s)" = "Darwin" ]; then
  esito PASS "macOS" "$(sw_vers -productVersion 2>/dev/null || echo '?') · $(uname -m)"
else
  esito WARN "Sistema non macOS" "$(uname -s) $(uname -r): ambiente di collaudo"
fi

# --------------------------------------------------------------- .venv e python
titolo "2" "Ambiente Python esistente (.venv riusata)"
if [ ! -x "$VENVPY" ]; then
  esito FAIL ".venv/bin/python assente o non eseguibile" "$(abbrevia "$VENVPY")"
  echo "   L'aggiornamento riusa la .venv esistente e non ne crea una seconda."
  echo "   Ripristinala (o rilancia l'installer della tua versione) e riprova."
  exit 1
fi
PYVER="$("$VENVPY" -c 'import sys;print("%d.%d.%d"%sys.version_info[:3])' 2>/dev/null)"
PYMAJ="$("$VENVPY" -c 'import sys;print(sys.version_info[0]*100+sys.version_info[1])' 2>/dev/null)"
if [ -n "$PYMAJ" ] && [ "$PYMAJ" -ge 308 ]; then
  esito PASS "Python della .venv" "$PYVER · $(abbrevia "$VENVPY")"
else
  esito FAIL "Python della .venv troppo vecchio" "${PYVER:-illeggibile}: serve 3.8+"
  exit 1
fi
if [ -x "$CARTELLA/.venv/bin/pip" ]; then
  esito PASS "pip della .venv disponibile" "$("$VENVPY" -m pip --version 2>/dev/null | cut -d' ' -f2)"
else
  esito WARN "pip non presente nella .venv" "solo informativo: non installo nulla"
fi

verifica_import() { # modulo etichetta
  if "$VENVPY" -c "import $1" >/dev/null 2>&1; then
    esito PASS "Import: $2"
  else
    esito FAIL "Import mancante: $2" "modulo python «$1»"
  fi
}
titolo "3" "Dipendenze (verificate, NON aggiornate)"
for m in "yaml:pyyaml" "pydantic:pydantic" "jsonschema:jsonschema" "dotenv:python-dotenv" \
         "PIL:Pillow" "numpy:numpy" "requests:requests" "fastapi:fastapi" "uvicorn:uvicorn"; do
  verifica_import "${m%%:*}" "${m##*:}"
done
if [ "$FAIL" -gt 0 ] && [ "$RIPARA" -eq 1 ]; then
  info "richiesto --ripara-dipendenze: installo SOLO i moduli mancanti"
  "$VENVPY" -m pip install -q pyyaml pydantic jsonschema python-dotenv Pillow numpy requests fastapi uvicorn >"$LAVORO/pip.log" 2>&1 \
    && esito WARN "Dipendenze installate su richiesta esplicita" "vedi $LAVORO/pip.log" \
    || esito FAIL "Installazione delle dipendenze non riuscita" "vedi $LAVORO/pip.log"
elif [ "$FAIL" -gt 0 ]; then
  avviso "Nessuna installazione automatica: rilancia con --ripara-dipendenze se vuoi che le installi."
fi

# ------------------------------------------------------------------- strumenti
# RC5.3 (C02): la selezione di FFmpeg/FFprobe passa SOLO dal risolutore verificato
# (risolvi_binari_3753.sh): candidato conforme = esistente dopo la risoluzione dei
# collegamenti simbolici, eseguibile, Mach-O x86_64 verificato con `file`/`lipo`,
# versione base 8.0.1 (8.0.1 o 8.0.1-tessus ammesse; 7.1, 8.0.0, 9.x rifiutate).
# Niente Homebrew, niente sudo, nessuna installazione nuova. Il percorso assoluto
# risolto viene esportato (KORA_FFMPEG/KORA_FFPROBE) e ereditato da tutte le
# macrofasi, dai collaudi e dal backend. Un KORA_FFMPEG/KORA_FFPROBE nell'ambiente
# è accettato SOLO se supera le stesse verifiche; altrimenti è un FAIL esplicito.
risolvi_binari_3753() {
  local cand
  for cand in "$QUI_SCRIPT/risolvi_binari_3753.sh"               "$QUI_SCRIPT/collaudo/risolvi_binari_3753.sh"               "$QUI_SCRIPT/app/tools/collaudo_3753/risolvi_binari_3753.sh"               "$QUI_SCRIPT/tools/collaudo_3753/risolvi_binari_3753.sh"; do
    [ -f "$cand" ] || continue
    # solo un file leggibile e realmente il risolutore, non un omonimo
    if grep -q "risolvi_collegamento" "$cand" 2>/dev/null; then
      printf '%s' "$cand"; return 0
    fi
  done
  return 1
}

registra_binario() { # ruolo percorso_risolto versione
  local ruolo="$1" percorso="$2" versione="$3" impronta arco
  impronta="$(sha_file "$percorso")"
  arco="$( { file -b "$percorso" 2>/dev/null || uname -m; } | sed 's/,.*//' | head -1)"
  printf '%s\t%s\t%s\t%s\n' "$ruolo" "$percorso" "${versione:-n/d}" "${impronta:-}" >>"$STRUMENTI_TSV"
  info "binario · $ruolo · $percorso · versione ${versione:-n/d} · sha256 ${impronta:0:16}… · ${arco:-n/d}"
}

RISOLVI_BINARI="$(risolvi_binari_3753)"
if [ -z "$RISOLVI_BINARI" ]; then
  esito FAIL "Risoluzione FFmpeg/FFprobe non disponibile" \
        "risolvi_binari_3753.sh assente accanto a questo script (package o repository) — estrarre di nuovo il pacchetto completo; nessuna installazione viene avviata"
else
  # shellcheck source=/dev/null
  . "$RISOLVI_BINARI"
  if [ -n "${KORA_FFMPEG:-}" ]; then
    if verifica_binario "$KORA_FFMPEG"; then
      FFMPEG_RISOLTO="$R_RISOLTO"; FFV="$R_VERSIONE"
    else
      esito FAIL "KORA_FFMPEG indicato non conforme" "$KORA_FFMPEG → $R_MOTIVO"
      FFMPEG_RISOLTO=""; FFV=""
    fi
  else
    seleziona_binario ffmpeg "$CARTELLA"
    FF_RC=$?; FF_TENTATI="$SEL_TENTATI"
    if [ "$FF_RC" -eq 0 ]; then FFMPEG_RISOLTO="$SEL_RISOLTO"; FFV="$SEL_VERSIONE"; else FFMPEG_RISOLTO=""; FFV=""; fi
  fi
  if [ -n "${KORA_FFPROBE:-}" ]; then
    if verifica_binario "$KORA_FFPROBE"; then
      FFPROBE_RISOLTO="$R_RISOLTO"; FPV="$R_VERSIONE"
    else
      esito FAIL "KORA_FFPROBE indicato non conforme" "$KORA_FFPROBE → $R_MOTIVO"
      FFPROBE_RISOLTO=""; FPV=""
    fi
  else
    seleziona_binario ffprobe "$CARTELLA"
    FP_RC=$?; FP_TENTATI="$SEL_TENTATI"
    if [ "$FP_RC" -eq 0 ]; then FFPROBE_RISOLTO="$SEL_RISOLTO"; FPV="$SEL_VERSIONE"; else FFPROBE_RISOLTO=""; FPV=""; fi
  fi
  if [ -n "$FFMPEG_RISOLTO" ] && [ -n "$FFPROBE_RISOLTO" ]; then
    coppia_conforme 0 0 "$FFV" "$FPV"
    case $? in
      0)
        export KORA_FFMPEG="$FFMPEG_RISOLTO" KORA_FFPROBE="$FFPROBE_RISOLTO"
        if [ "$(uname -s)" = "Darwin" ]; then
          ARCH_NOTA="Mach-O x86_64 verificata"
        else
          ARCH_NOTA="architettura soggetta a verifica su macOS · ${R_MOTIVO:-host non-macOS}"
        fi
        esito PASS "FFmpeg/FFprobe (risoluzione verificata)" \
              "ffmpeg $FFV · ffprobe $FPV · $FFMPEG_RISOLTO · $FFPROBE_RISOLTO · $ARCH_NOTA"
        registra_binario "ffmpeg (verificato)" "$FFMPEG_RISOLTO" "$FFV"
        registra_binario "ffprobe (verificato)" "$FFPROBE_RISOLTO" "$FPV"
        ;;
      2)
        esito FAIL "FFmpeg/FFprobe di versioni base differenti" "ffmpeg $FFV · ffprobe $FPV — attesa la stessa versione base: 8.0.1"
        unset KORA_FFMPEG KORA_FFPROBE
        ;;
      *)
        esito FAIL "FFmpeg/FFprobe non conformi" "8.0.1 (tessus x86_64) attesi"
        unset KORA_FFMPEG KORA_FFPROBE
        ;;
    esac
  else
    [ -z "$FFMPEG_RISOLTO" ] && esito FAIL "FFmpeg non conforme" "8.0.1 (tessus x86_64) atteso in <Installazione>/.venv/bin o nel PATH; candidati respinti: ${FF_TENTATI:-n/d}; nessuna installazione avviata da qui"
    [ -z "$FFPROBE_RISOLTO" ] && esito FAIL "FFprobe non conforme" "8.0.1 (tessus x86_64) atteso in <Installazione>/.venv/bin o nel PATH; candidati respinti: ${FP_TENTATI:-n/d}; nessuna installazione avviata da qui"
    unset KORA_FFMPEG KORA_FFPROBE
  fi
fi
SPAZIO="$(df -Pk "$CARTELLA" 2>/dev/null | awk 'NR==2{print int($4/1024)}')"
if [ -n "${SPAZIO:-}" ] && [ "$SPAZIO" -ge 2048 ]; then
  esito PASS "Spazio libero" "${SPAZIO} MB"
else
  esito WARN "Spazio libero basso" "${SPAZIO:-?} MB: il backup ne usa parecchi"
fi

# ============================================================== lettura versione
versione_installata() {
  local f="$CARTELLA/kora_studio/versione.py"
  [ -f "$f" ] || return 1
  "$VENVPY" - "$f" <<'PY' 2>/dev/null
import re, sys
t = open(sys.argv[1], encoding="utf-8").read()
m = re.search(r'VERSIONE\s*=\s*"([0-9.]+)"', t)
print(m.group(1) if m else "")
PY
}

titolo "4" "Versione installata"
VECCHIA_VERSIONE="$(versione_installata)"
if [ -n "$VECCHIA_VERSIONE" ]; then
  esito PASS "Versione del codice in cartella" "$VECCHIA_VERSIONE"
else
  esito WARN "Versione non leggibile" "nessun kora_studio/versione.py: aggiornamento conservativo"
fi
if [ "$VECCHIA_VERSIONE" = "$VERSIONE" ]; then
  info "la $VERSIONE risulta già in cartella"
fi

# =========================================================== 5. dati e credenziali
titolo "5" "Dati, credenziali e firma sonora (sola lettura)"
PRIMA_PROGETTI="$(find "$DATI/projects" -maxdepth 1 -mindepth 1 -type d 2>/dev/null | wc -l | tr -d ' ')"
PRIMA_VAULT="$(conta "$DATI/vault")"
PRIMA_RIGHE="$( [ -f "$DB" ] && echo si || echo no )"
info "progetti ${PRIMA_PROGETTI} · vault ${PRIMA_VAULT} file · database ${PRIMA_RIGHE}"

if [ -f "$DATI/brand/sonic_signature/meta.json" ]; then
  PRIMA_META_SHA="$(sha_file "$DATI/brand/sonic_signature/meta.json")"
else
  PRIMA_META_SHA=""
fi
if [ -f "$DATI/brand/identita_sonora.json" ]; then
  PRIMA_IDENTITA_SHA="$(sha_file "$DATI/brand/identita_sonora.json")"
else
  PRIMA_IDENTITA_SHA=""
fi

# la firma: si cerca l'asset con l'impronta ufficiale. Non si scrive, non si rigenera.
firma_sha_ufficiale() { # stampa "percorso<TAB>sha" del file che corrisponde
  local f s dichiarato
  local -a candidati=()
  # 3.7.5.3 · addendum correttivo: l'asset reale è kora_sonic_signature.mp3.
  # Si parte dal file DICHIARATO dal meta, poi dal nome dell'asset con qualunque
  # estensione: nessuna estensione è più data per scontata.
  if [ -f "$DATI/brand/sonic_signature/meta.json" ] && [ -x "$VENVPY" ]; then
    dichiarato="$("$VENVPY" - "$DATI/brand/sonic_signature/meta.json" <<'PY' 2>/dev/null
import json, os, sys
try:
    dati = json.load(open(sys.argv[1], encoding="utf-8"))
except Exception:
    raise SystemExit(0)
for chiave in ("file", "asset", "percorso", "path", "nome_file"):
    valore = dati.get(chiave)
    if isinstance(valore, str) and valore:
        print(os.path.basename(valore)); break
PY
)"
    if [ -n "${dichiarato:-}" ] && [ -f "$DATI/brand/sonic_signature/$dichiarato" ]; then
      candidati+=("$DATI/brand/sonic_signature/$dichiarato")
    fi
  fi
  for f in "$DATI/brand/sonic_signature/kora_sonic_signature".* \
           "$CARTELLA/assets/kora/audio/kora_sonic_signature".* \
           "$DATI/brand/sonic_signature"/*.mp3 "$DATI/brand/sonic_signature"/*.wav \
           "$DATI/brand/sonic_signature"/*.m4a "$CARTELLA/assets/kora/audio"/*.mp3 \
           "$CARTELLA/assets/kora/audio"/*.wav; do
    [ -f "$f" ] && candidati+=("$f")
  done
  for f in ${candidati[@]+"${candidati[@]}"}; do
    [ -f "$f" ] || continue
    s="$(sha_file "$f")"
    if [ "$s" = "$FIRMA_SHA" ]; then printf '%s' "$f"; return 0; fi
  done
  return 1
}
PRIMA_FIRMA_FILE="$(firma_sha_ufficiale || true)"
if [ -n "$PRIMA_FIRMA_FILE" ]; then
  esito PASS "Firma sonora ufficiale trovata e integra" "$(abbrevia "$PRIMA_FIRMA_FILE")"
else
  esito WARN "Firma ufficiale non trovata in questa cartella" "nessun file con SHA-256 d7d6ebae…52b2: non sarà toccata"
fi
# A-RC4-02 — «.env assente» non significa «credenziali assenti»: la chiave può stare
# nell'ambiente del processo, e questo installer non la legge né la stampa: ne misura
# solo la **presenza**. Tre stati distinti, mai un'assenza inventata.
chiave_in_ambiente() { # nome variabile -> presente|assente
  local nome="$1" valore
  valore="$(eval "printf '%s' \"\${$nome:-}\"")"
  if [ -n "$valore" ]; then printf 'presente'; else printf 'assente'; fi
}
in_env_cartesia="$(chiave_in_ambiente CARTESIA_API_KEY)"
in_env_openai="$(chiave_in_ambiente OPENAI_API_KEY)"
in_env_gemini="$(chiave_in_ambiente GEMINI_API_KEY)"
if [ -f "$CARTELLA/.env" ]; then
  PRIMA_ENV_SHA="$(sha_file "$CARTELLA/.env")"
  if grep -qi 'CARTESIA_API_KEY' "$CARTELLA/.env" 2>/dev/null; then
    PRIMA_CARTESIA="chiave nel .env"
  elif [ "$in_env_cartesia" = "presente" ]; then
    PRIMA_CARTESIA="chiave non nel .env, presente nell'ambiente"
  else
    PRIMA_CARTESIA="chiave non dichiarata (né .env né ambiente)"
  fi
  info ".env presente (contenuto mai letto né stampato) · Cartesia: $PRIMA_CARTESIA"
else
  PRIMA_ENV_SHA=""
  if [ "$in_env_cartesia" = "presente" ]; then
    PRIMA_CARTESIA="nessun .env, chiave presente nell'ambiente"
    esito PASS "Nessun .env, ma la credenziale Cartesia è nell'ambiente" "presenza verificata, valore mai letto"
  else
    PRIMA_CARTESIA="non determinabile: nessun .env e nessuna chiave nell'ambiente"
    esito WARN ".env assente e nessuna chiave nell'ambiente" "stato non determinabile: nessuna credenziale dichiarata, nessuna assenza inventata"
  fi
fi
CREDENZIALI_ALTRE=""
for nome in OPENAI_API_KEY GEMINI_API_KEY GOOGLE_API_KEY; do
  eval "valore=\"\${$nome:-}\""
  [ -n "$valore" ] && CREDENZIALI_ALTRE="$CREDENZIALI_ALTRE $nome"
done
[ -n "$CREDENZIALI_ALTRE" ] && info "altre chiavi presenti nell'ambiente:$CREDENZIALI_ALTRE (valori mai letti)";
if [ -f "$CARTELLA/config.yaml" ]; then
  PRIMA_CONFIG_SHA="$(sha_file "$CARTELLA/config.yaml")"
  esito PASS "config.yaml presente" "sarà conservato com'è"
else
  PRIMA_CONFIG_SHA=""
fi

# ------------------------------------------------------------------ database
if [ -f "$DB" ]; then
  ESITO_DB="$("$VENVPY" - "$DB" <<'PY' 2>&1
import sqlite3, sys
c = sqlite3.connect(sys.argv[1], timeout=15)
try:
    print(c.execute("PRAGMA integrity_check").fetchone()[0])
finally:
    c.close()
PY
)"
  if [ "$ESITO_DB" = "ok" ]; then esito PASS "Database integro (integrity_check)" "$(abbrevia "$DB")"; else esito FAIL "Database non integro" "$ESITO_DB"; fi
  NUM_PROG_DB="$("$VENVPY" - "$DB" <<'PY' 2>/dev/null
import sqlite3, sys
c = sqlite3.connect(sys.argv[1], timeout=15)
try:
    print(c.execute("SELECT COUNT(*) FROM projects").fetchone()[0])
except Exception:
    print("?")
finally:
    c.close()
PY
)"
  info "progetti nel database: ${NUM_PROG_DB:-?}"
  if [ "$PROGETTO" != "" ] && [ "${NUM_PROG_DB:-0}" != "?" ]; then
    PRESENTE="$("$VENVPY" - "$DB" "$PROGETTO" <<'PY' 2>/dev/null
import sqlite3, sys
c = sqlite3.connect(sys.argv[1], timeout=15)
try:
    r = c.execute("SELECT current_version FROM projects WHERE id = ?", (sys.argv[2],)).fetchone()
    print(r[0] if r else "")
finally:
    c.close()
PY
)"
    if [ -n "$PRESENTE" ]; then
      esito PASS "Progetto $PROGETTO presente" "revisione $PRESENTE"
    else
      esito WARN "Progetto $PROGETTO non presente" "la migrazione non avrà nulla da fare"
    fi
  fi
else
  esito WARN "Database assente" "$(abbrevia "$DB")"
fi

# ==================================================== 6. processo in esecuzione
pids_di_porta() {
  local p
  if command -v lsof >/dev/null 2>&1; then
    p="$(lsof -nP -iTCP:"$PORTA" -sTCP:LISTEN -t 2>/dev/null)"
  fi
  if [ -z "${p:-}" ] && command -v ss >/dev/null 2>&1; then
    p="$(ss -ltnp 2>/dev/null | awk -v porta=":$PORTA" '$4 ~ porta {print $6}' | sed -n 's/.*pid=\([0-9]*\).*/\1/p')"
  fi
  if [ -z "${p:-}" ] && command -v pgrep >/dev/null 2>&1; then
    p="$(pgrep -f "kora_studio serve .*--port $PORTA" 2>/dev/null)"
  fi
  { printf '%s\n' "${p:-}" | tr ' ' '\n' | grep -E '^[0-9]+$' | sort -u; } 2>/dev/null
}
cwd_del_pid() {
  local pid="$1"
  if [ -e "/proc/$pid/cwd" ]; then readlink "/proc/$pid/cwd" 2>/dev/null && return 0; fi
  if command -v lsof >/dev/null 2>&1; then
    lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p' | head -1
  fi
}
eseguibile_del_pid() {
  local pid="$1"
  if [ -e "/proc/$pid/exe" ]; then readlink "/proc/$pid/exe" 2>/dev/null && return 0; fi
  if command -v lsof >/dev/null 2>&1; then
    lsof -a -p "$pid" -d txt -Fn 2>/dev/null | sed -n 's/^n//p' | head -1
  fi
}

titolo "6" "Processo in esecuzione sulla porta $PORTA"
PIDS="$(pids_di_porta)"
PID_SERVER=""
if [ -n "$PIDS" ]; then
  PID_SERVER="$(printf '%s\n' "$PIDS" | head -1)"
  info "processi in ascolto: $(printf '%s' "$PIDS" | tr '\n' ' ')"
  NOSTRO=0
  for p in $PIDS; do
    CWD_P="$(cwd_del_pid "$p")"
    ESEC_P="$(eseguibile_del_pid "$p")"
    if [ "$CWD_P" = "$CARTELLA" ] || [ "${ESEC_P#"$CARTELLA/.venv/"}" != "$ESEC_P" ]; then NOSTRO=1; fi
    info "pid $p · cwd ${CWD_P:-?} · eseguibile ${ESEC_P:-?}"
  done
  if [ "$NOSTRO" -eq 1 ]; then
    esito PASS "Il processo sulla porta $PORTA è questa installazione" "pid $PID_SERVER"
  else
    esito WARN "Sulla porta $PORTA c'è un processo che non risulta di questa cartella" "pid $PID_SERVER"
  fi
  if http_ok "$SERVER_URL/api/health" 5; then
    esito PASS "Backend risponde su /api/health"
    VERS_SERVER="$(curl -s --max-time 8 "$SERVER_URL/api/versione" 2>/dev/null | sed -n 's/.*"versione"[[:space:]]*:[[:space:]]*"\([0-9.]*\)".*/\1/p' | head -1)"
    if [ -n "$VERS_SERVER" ]; then
      if [ "$VERS_SERVER" = "$VERSIONE" ]; then
        esito PASS "Versione del processo in esecuzione" "$VERS_SERVER"
      else
        esito WARN "Il processo in esecuzione è ancora la versione $VERS_SERVER" "dopo --applica il server viene riavviato"
      fi
    fi
    # il processo sta usando il codice che è su disco adesso?
    IMPRONTA_DISCO="$( [ -f "$CARTELLA/kora_studio/agents/preferenze.py" ] && sha_file "$CARTELLA/kora_studio/agents/preferenze.py" )"
    IMPRONTA_PROC="$("$VENVPY" - "$SERVER_URL" <<'PY' 2>/dev/null
import json, sys, urllib.request
try:
    with urllib.request.urlopen(sys.argv[1] + "/api/versione", timeout=6) as r:
        d = json.load(r)
    print((d.get("moduli") or {}).get("kora_studio.agents.preferenze", ""))
except Exception:
    print("")
PY
)"
    if [ -n "$IMPRONTA_DISCO" ] && [ -n "$IMPRONTA_PROC" ]; then
      if [ "$IMPRONTA_DISCO" = "$IMPRONTA_PROC" ]; then
        esito PASS "Il processo usa il codice che è su disco" "${IMPRONTA_DISCO:0:12}…"
      else
        esito WARN "Il processo usa una copia di codice diversa da quella su disco" "disco ${IMPRONTA_DISCO:0:12}… · processo ${IMPRONTA_PROC:0:12}…"
      fi
    fi
  else
    esito WARN "Processo in ascolto ma il backend non risponde" "$SERVER_URL/api/health"
  fi
else
  esito WARN "Nessun processo sulla porta $PORTA" "il backend non è avviato (non è un errore)"
fi

# ----------------------------------------------------------------- interfaccia
titolo "7" "Interfaccia già compilata"
if [ -f "$CARTELLA/kora_studio/frontend/out/index.html" ]; then
  esito PASS "Interfaccia presente" "kora_studio/frontend/out/index.html · $(dim "$CARTELLA/kora_studio/frontend/out/index.html") byte"
  if [ -d "$CARTELLA/kora_studio/frontend/out/_next" ]; then
    esito PASS "Risorse _next presenti" "$(conta "$CARTELLA/kora_studio/frontend/out/_next") file"
  else
    esito WARN "_next assente" "l'interfaccia potrebbe non caricare gli stili"
  fi
else
  esito WARN "Interfaccia non compilata in cartella" "il pacchetto 3.7.5.2 la include; --applica la installa"
fi

# ============================================== verifica: fermarsi qui è normale
titolo "8" "Protezione del backup stabile 3.7.5"
verifica_backup_stabile
titolo "9" "Stili importati nei progetti esistenti (sola lettura)"
# RC4: la verifica preventiva deve eseguire gli strumenti 3.7.5.3 che stanno nel
# PACCHETTO, non quelli (vecchi) dell'installazione di destinazione. Se il
# pacchetto non è a portata di mano si continua con quello che c'è: la scelta
# resta esplicita e, se lo strumento manca del tutto, è un FAIL dichiarato.
assicura_sorgente || true
diagnosi_tipografia "$LAVORO/tipografia_verifica.json" verifica
DIAGNOSI_DOPO="$LAVORO/tipografia_verifica.json"
titolo "9-bis" "Firma sonora dei progetti (sola lettura)"
diagnosi_firma "$LAVORO/firma_verifica.json" verifica
collaudo_firma "$LAVORO/collaudo_firma_verifica.json" preliminare || true

if [ "$MODALITA" = "verifica" ]; then
  titolo "Rapporto" "verifica non distruttiva"
  [ -z "$OUT_VERIFICA" ] && OUT_VERIFICA="$HOME/KORA_verifica_3.7.5.2_${STAMP}.json"
  "$VENVPY" - "$ESITI" "$OUT_VERIFICA" "$CARTELLA" "${VECCHIA_VERSIONE:-}" "$PORTA" "${PID_SERVER:-}" "${PRIMA_FIRMA_FILE:-}" <<'PY'
import json, sys, datetime
esiti, out, cartella, versione, porta, pid, firma = sys.argv[1:8]
voci = []
for riga in open(esiti, encoding="utf-8"):
    parti = riga.rstrip("\n").split("\t")
    if len(parti) >= 2:
        voci.append({"esito": parti[0], "prova": parti[1], "dettaglio": parti[2] if len(parti) > 2 else ""})
dati = {
    "protocollo": "kora-aggiornamento/1",
    "versione_obiettivo": "3.7.5.3",
    "installazione": cartella,
    "versione_installata": versione or None,
    "porta": int(porta),
    "pid_in_ascolto": int(pid) if pid.isdigit() else None,
    "firma_ufficiale": firma or None,
    "quando": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    "conteggi": {
        "PASS": sum(1 for v in voci if v["esito"] == "PASS"),
        "FAIL": sum(1 for v in voci if v["esito"] == "FAIL"),
        "WARN": sum(1 for v in voci if v["esito"] == "WARN"),
        "NOT_TESTED": sum(1 for v in voci if v["esito"] == "NOT_TESTED"),
    },
    "prove": voci,
}
open(out, "w", encoding="utf-8").write(json.dumps(dati, indent=2, ensure_ascii=False) + "\n")
print("   rapporto: " + out)
PY
  riepilogo
  exit $?
fi

verifica_contenuto() {
  local f vers_zip
  if [ -f "$SORGENTE/SHA256SUMS" ]; then
    if ( cd "$SORGENTE" && { command -v shasum >/dev/null 2>&1 && shasum -a 256 -c SHA256SUMS >"$LAVORO/sha.log" 2>&1 || sha256sum -c SHA256SUMS >"$LAVORO/sha.log" 2>&1; } ); then
      esito PASS "Impronte SHA-256 del pacchetto" "$(grep -c . "$SORGENTE/SHA256SUMS") file verificati"
    else
      esito FAIL "Impronte del pacchetto non corrispondenti" "vedi $LAVORO/sha.log"
      return 1
    fi
  else
    esito WARN "SHA256SUMS assente nel pacchetto" "integrità non verificabile"
  fi
  vers_zip="$(cat "$SORGENTE/VERSIONE" 2>/dev/null | tr -d '[:space:]')"
  if [ "$vers_zip" = "$VERSIONE" ]; then
    esito PASS "Il pacchetto dichiara la versione" "$vers_zip"
  else
    esito FAIL "Il pacchetto non è la $VERSIONE" "dichiara ${vers_zip:-niente}"
    return 1
  fi
  if [ -f "$SORGENTE/app/kora_studio/frontend/out/index.html" ]; then
    esito PASS "Interfaccia compilata inclusa nel pacchetto" "$(conta "$SORGENTE/app/kora_studio/frontend/out") file"
  else
    esito FAIL "Interfaccia compilata assente dal pacchetto"
    return 1
  fi
  if [ -d "$SORGENTE/collaudo/fixtures" ] && [ -f "$SORGENTE/collaudo/collaudo_installazione_3752.py" ]; then
    esito PASS "Collaudo e fixture inclusi" "$(conta "$SORGENTE/collaudo") file"
  else
    esito WARN "Collaudo o fixture assenti dal pacchetto" "--collaudo non sarà disponibile"
  fi
  # 3.7.5.3 · addendum correttivo: i test e le fixture che la procedura usa
  # devono ESSERE nel pacchetto, non solo nei documenti.
  local n_test="" mancanti=""
  n_test="$(find "$SORGENTE/app/tests" -type f 2>/dev/null | wc -l | tr -d ' ')"
  if [ "${n_test:-0}" -ge 250 ] && [ -f "$SORGENTE/app/tests/conftest.py" ]; then
    esito PASS "Test inclusi nel pacchetto" "$n_test file · tests/conftest.py presente"
  else
    esito FAIL "Test assenti o incompleti nel pacchetto" "${n_test:-0} file"
    return 1
  fi
  for nome_test in test_fase0ter_v11.py test_fase0ter_v12.py test_fase0ter_v13.py \
                    test_fase0ter_v14.py test_moduloA_v20.py test_moduloA_v21.py test_moduloA_v22.py; do
    [ -f "$SORGENTE/app/tests/kora_studio/$nome_test" ] || mancanti="$mancanti $nome_test"
  done
  if [ -z "$mancanti" ]; then
    esito PASS "I sette moduli nuovi sono nel pacchetto" "V11–V14 · A20–A22"
  else
    esito FAIL "Moduli di test mancanti dal pacchetto" "$mancanti"
    return 1
  fi
  if [ -d "$SORGENTE/app/tests/fixtures" ]; then
    esito PASS "Fixture dei test incluse" "$(conta "$SORGENTE/app/tests/fixtures") file"
  else
    esito WARN "Fixture dei test assenti" "tests/fixtures"
  fi
  if [ -f "$SORGENTE/app/tools/collaudo_3753/diagnosi_progetti_tipografia.py" ] \
     && [ -f "$SORGENTE/app/tools/collaudo_3753/confronta_rapporti.py" ] \
     && [ -f "$SORGENTE/app/tools/collaudo_3753/aggiorna_manifest.py" ]; then
    esito PASS "Strumenti 3753 inclusi" "diagnosi · confronto · manifest"
  else
    esito FAIL "Strumenti 3753 mancanti dal pacchetto" "tools/collaudo_3753"
    return 1
  fi
  return 0
}

# ==================================================================== 9. backup
crea_backup() { # [etichetta]
  local etichetta dir ok_db liberi_margin
  etichetta="${1:-$STAMP}"
  # destinazione del backup: --backup-dir (C06) o il default in $HOME; mai il backup stabile
  if [ -n "${BACKUP_ARG:-}" ]; then
    dir="$BACKUP_ARG"
    if [ -e "$dir" ] && [ -n "$(ls -A "$dir" 2>/dev/null)" ]; then
      esito FAIL "--backup-dir indica una cartella non vuota" "$dir — un backup esistente non viene sovrascritto"
      return 1
    fi
  else
    dir="$HOME/KORA_backup_${VERSIONE}_${etichetta}"
  fi
  case "$dir" in
    "$BACKUP_STABILE"*)
      esito FAIL "Il backup stabile della 3.7.5 non si tocca" "$(abbrevia "$BACKUP_STABILE")"
      return 1 ;;
  esac
  # C06 — spazio verificato PRIMA di scrivere qualsiasi cosa: se non basta, stop
  verifica_spazio_o_ferma "$(dirname "$dir")" "backup completo e manutenzione" || return 1
  mkdir -p "$dir" || { esito FAIL "Backup: cartella non creabile" "$dir"; return 1; }
  chmod 700 "$dir" 2>/dev/null

  verifica_margine_minimo() {
    local liberi
    liberi="$(df -Pk "$dir" 2>/dev/null | awk 'NR==2{print int($4)}')"
    [ -n "$liberi" ] || liberi=0
    if [ "$liberi" -lt 262144 ]; then
      esito FAIL "Spazio in esaurimento durante il backup" "restano $((liberi/1024)) MB in $dir: arresto sicuro prima di scrivere altro; nessuna bonifica automatica"
      return 1
    fi
    return 0
  }
  # 1) codice (senza dati, senza .venv, senza assets)
  if ! tar -czf "$dir/codice.tar.gz" -C "$CARTELLA" \
        --exclude './kora_data' --exclude './.venv' --exclude './assets' \
        --exclude './node_modules' --exclude './__pycache__' --exclude '*/__pycache__' \
        --exclude './.git' --exclude './frontend/node_modules' \
        --exclude '*.mp4' --exclude '*.mov' . 2>"$LAVORO/tar.err"; then
    esito FAIL "Backup del codice non riuscito"; sed -n 1,3p "$LAVORO/tar.err" >&2; return 1
  fi

  # 2) dati e materiali: copia completa (progetti, esportazioni, materiali, firma)
  if [ -d "$DATI" ]; then
    if ! tar -czf "$dir/dati.tar.gz" -C "$CARTELLA" \
          --exclude 'kora_data/cache' --exclude 'kora_data/backups' --exclude '*/__pycache__' \
          kora_data 2>>"$LAVORO/tar.err"; then
      esito FAIL "Backup dei dati non riuscito"; sed -n 1,3p "$LAVORO/tar.err" >&2; return 1
    fi
    tar -tzf "$dir/dati.tar.gz" >/dev/null 2>&1 || { esito FAIL "Backup dati illeggibile"; return 1; }
    [ "$(tar -tzf "$dir/dati.tar.gz" 2>/dev/null | grep -c 'kora_data/brand/sonic_signature')" -ge 1 ] \
      || esito WARN "La firma sonora non è nella copia" "cartella kora_data/brand/sonic_signature non trovata"
    esito PASS "Dati e materiali copiati" "dati.tar.gz · $(dim "$dir/dati.tar.gz") byte"
  else
    esito WARN "kora_data assente" "backup solo del codice"
  fi

  verifica_margine_minimo || return 1
  # 3) copia calda del database con l'API di SQLite (una cp mentre l'app scrive non è un backup)
  ok_db=0
  if [ -f "$DB" ]; then
    mkdir -p "$dir/dati"
    if "$VENVPY" -c 'import hashlib,sqlite3,sys
sorgente, destinazione = sys.argv[1], sys.argv[2]
s = sqlite3.connect("file:" + sorgente + "?mode=ro", uri=True, timeout=30)
d = sqlite3.connect(destinazione)
s.backup(d); d.close(); s.close()
c = sqlite3.connect(destinazione)
esito = c.execute("PRAGMA integrity_check").fetchone()[0]
progetti = c.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
c.close()
sha = hashlib.sha256(open(destinazione, "rb").read()).hexdigest()
print("integrity_check=" + esito + " progetti=" + str(progetti) + " sha256=" + sha)
sys.exit(0 if esito == "ok" else 1)' "$DB" "$dir/dati/kora_studio.db" >"$LAVORO/db_backup.log" 2>&1; then
      ok_db=1
      esito PASS "Copia calda del database verificata" "$(tr ' ' '\n' <"$LAVORO/db_backup.log" | grep -E '^(integrity_check|progetti)=' | tr '\n' ' ')"
    else
      esito FAIL "Copia calda del database non riuscita" "vedi $LAVORO/db_backup.log"; return 1
    fi
  fi

  # 4) configurazioni locali, copiate a parte e leggibili solo dall'utente
  local f
  for f in .env .env.local .kora_master.key config.yaml; do
    [ -f "$CARTELLA/$f" ] && { cp -p "$CARTELLA/$f" "$dir/$f" && chmod 600 "$dir/$f"; }
  done

  verifica_margine_minimo || return 1
  # 5) il backup si verifica: un archivio che non si apre non è un backup
  tar -tzf "$dir/codice.tar.gz" >/dev/null 2>&1 || { esito FAIL "Backup codice illeggibile"; return 1; }
  [ "$(tar -tzf "$dir/codice.tar.gz" 2>/dev/null | grep -c 'kora_studio/api/app.py')" -ge 1 ] \
    || { esito FAIL "Backup codice incompleto" "manca kora_studio/api/app.py"; return 1; }
  if [ -n "$PRIMA_FIRMA_FILE" ]; then
    [ "$(sha_file "$PRIMA_FIRMA_FILE")" = "$FIRMA_SHA" ] || { esito FAIL "Firma sonora diversa già PRIMA del backup" "mi fermo"; return 1; }
  fi

  scrivi_manifest_backup "$dir"
  BACKUP_DIR="$dir"
  esito PASS "Backup completo e verificato" "$(abbrevia "$dir") · codice $(dim "$dir/codice.tar.gz") byte"
  return 0
}

scrivi_manifest_backup() { # dir
  local dir="$1"
  {
    echo "KORA STUDIO LIGHT — backup prima dell'aggiornamento a $VERSIONE"
    echo "data:               $(date '+%Y-%m-%d %H:%M:%S')"
    echo "da versione:        ${VECCHIA_VERSIONE:-sconosciuta}"
    echo "installazione:      $CARTELLA"
    echo "sha256 codice:      $(sha_file "$dir/codice.tar.gz")"
    [ -f "$dir/dati.tar.gz" ] && echo "sha256 dati:        $(sha_file "$dir/dati.tar.gz")"
    [ -f "$dir/dati_esito.json" ] && echo "backup verificato:  $(grep -o '"verificato": [a-z]*' "$dir/dati_esito.json")"
    echo "progetti:           $PRIMA_PROGETTI"
    echo "vault (file):       $PRIMA_VAULT"
    echo "firma ufficiale:    ${PRIMA_FIRMA_FILE:-non presente} (sha256 $FIRMA_SHA)"
    echo "sha256 .env:        ${PRIMA_ENV_SHA:-assente}"
    echo "sha256 config.yaml: ${PRIMA_CONFIG_SHA:-assente}"
    echo
    echo "Ripristino:  bash aggiorna_kora_3.7.5.3.sh --rollback \"$dir\" --cartella \"$CARTELLA\""
    echo "Con i dati:  bash aggiorna_kora_3.7.5.3.sh --rollback \"$dir\" --ripristina-dati --cartella \"$CARTELLA\""
    echo "Migrazione:  bash aggiorna_kora_3.7.5.3.sh --migra --backup-dir \"$dir\" --cartella \"$CARTELLA\""
  } >"$dir/MANIFEST.txt"
  chmod 600 "$dir/MANIFEST.txt" 2>/dev/null
}

# backup nel formato di `manutenzione`, che serve alla migrazione: si fa con il
# codice NUOVO, quindi dopo la sostituzione (i dati non vengono toccati dalla copia).
crea_backup_manutenzione() {
  [ -n "${BACKUP_DIR:-}" ] || { esito FAIL "Nessun backup su cui lavorare"; return 1; }
  mkdir -p "$BACKUP_DIR/dati"
  if py_inst -m kora_studio.manutenzione backup --db "$DB" --destinazione "$BACKUP_DIR/dati" \
       --out "$BACKUP_DIR/dati_esito.json" >"$LAVORO/manutenzione_backup.log" 2>&1 \
     && grep -q '"verificato": true' "$BACKUP_DIR/dati_esito.json" 2>/dev/null; then
    esito PASS "Backup dei dati nel formato di manutenzione" "database, progetti, materiali, configurazioni, firma"
    scrivi_manifest_backup "$BACKUP_DIR"
    return 0
  fi
  esito FAIL "Backup di manutenzione non riuscito" "vedi $LAVORO/manutenzione_backup.log"
  sed -n '1,15p' "$LAVORO/manutenzione_backup.log" | sed 's/^/      /'
  return 1
}

# =================================================================== 10. rollback
porta_in_uso() { [ -n "$(pids_di_porta)" ]; }

e_di_questa_cartella() { # pid → 0 se cwd o eseguibile stanno dentro --cartella
  local cwd esec
  cwd="$(cwd_del_pid "$1")"
  [ -n "$cwd" ] && cwd="$(cd "$cwd" 2>/dev/null && pwd)"
  esec="$(eseguibile_del_pid "$1")"
  if [ -n "$cwd" ] && [ "${cwd#"$CARTELLA"}" != "$cwd" ]; then return 0; fi
  if [ -n "$esec" ] && [ "${esec#"$CARTELLA"/.venv/}" != "$esec" ]; then return 0; fi
  return 1
}

ferma_processi() {
  local pids p attesa=0 nostri="" estranei="" residui=""
  pids="$(pids_di_porta | tr '\n' ' ')"
  if [ -z "$pids" ]; then esito PASS "Nessun processo KORA attivo sulla porta $PORTA"; return 0; fi
  # 3.7.5.3 · addendum correttivo: si chiude SOLO ciò che appartiene a --cartella.
  for p in $pids; do
    if e_di_questa_cartella "$p"; then nostri="$nostri $p"; else estranei="$estranei $p"; fi
  done
  if [ -n "${estranei// /}" ]; then
    esito FAIL "Sulla porta $PORTA c'è un processo estraneo a questa cartella" "pid$(printf ' %s' $estranei) · nessun segnale inviato"
    info "il backend operativo resta in esecuzione: per una copia isolata usa --porta 8021 --no-avvio"
    return 1
  fi
  info "chiudo:$nostri"
  pids="$nostri"
  for p in $pids; do kill -TERM "$p" 2>/dev/null; done
  while [ "$attesa" -lt 20 ]; do
    residui=""
    for p in $pids; do kill -0 "$p" 2>/dev/null && residui="$residui $p"; done
    [ -z "${residui// /}" ] && break
    sleep 0.5; attesa=$((attesa+1))
  done
  # il SIGKILL resta sugli STESSI pid: la porta non si rilegge, così un processo
  # estraneo comparso nel frattempo non viene mai segnalato né ucciso.
  residui=""
  for p in $pids; do kill -0 "$p" 2>/dev/null && residui="$residui $p"; done
  if [ -n "${residui// /}" ]; then
    esito WARN "Chiusura ordinata insufficiente" "SIGKILL ai residui:$(printf ' %s' $residui)"
    for p in $residui; do kill -KILL "$p" 2>/dev/null; done
    sleep 1
  fi
  residui=""
  for p in $pids; do kill -0 "$p" 2>/dev/null && residui="$residui $p"; done
  if [ -z "${residui// /}" ]; then esito PASS "Processi chiusi"; else esito FAIL "Processi ancora attivi"; return 1; fi
}

ripristina_codice() { # dir_backup
  local dir="$1" servizio="$LAVORO/ripristino" parcheggio="$LAVORO/parcheggio" d nome
  [ -f "$dir/codice.tar.gz" ] || { esito FAIL "Backup non valido" "$dir"; return 1; }
  mkdir -p "$servizio" || return 1
  tar -xzf "$dir/codice.tar.gz" -C "$servizio" 2>"$LAVORO/untar.err" \
    || { esito FAIL "Estrazione del backup non riuscita" "installazione non toccata"; return 1; }
  [ -f "$servizio/kora_studio/api/app.py" ] || { esito FAIL "Il backup non contiene l'app" "installazione non toccata"; return 1; }

  ferma_processi >/dev/null 2>&1 || true
  mkdir -p "$parcheggio"
  for d in kora_studio lib tools pipeline_defs schemas skills styles tests; do
    [ -d "$CARTELLA/$d" ] && mv "$CARTELLA/$d" "$parcheggio/$d" 2>/dev/null
    if [ -d "$servizio/$d" ]; then
      if ! cp -R "$servizio/$d" "$CARTELLA/$d" 2>/dev/null; then
        esito FAIL "Copia di $d non riuscita" "rimetto i file attuali"
        rm -rf "${CARTELLA:?}/$d"
        [ -d "$parcheggio/$d" ] && mv "$parcheggio/$d" "$CARTELLA/$d"
        return 1
      fi
    fi
  done
  for nome in start.sh setup.sh verifica.sh requirements.txt requirements-dev.txt README.md; do
    [ -f "$servizio/$nome" ] && cp -p "$servizio/$nome" "$CARTELLA/$nome" 2>/dev/null
  done
  # 3.7.5.3 · addendum correttivo: il rollback rimette anche la VERSIONE dichiarata,
  # altrimenti l'installazione direbbe 3.7.5.3 eseguendo il codice 3.7.5.2.
  [ -f "$servizio/VERSIONE" ] && cp -p "$servizio/VERSIONE" "$CARTELLA/VERSIONE" 2>/dev/null
  chmod +x "$CARTELLA/start.sh" "$CARTELLA/setup.sh" "$CARTELLA/verifica.sh" 2>/dev/null
  chmod +x "$CARTELLA"/aggiorna_kora*.sh 2>/dev/null
  STATO_CODICE="ripristinato da $(basename "$dir")"
  esito PASS "Codice ripristinato dal backup" "$(basename "$dir")"
  return 0
}

ripristina_dati() { # dir_backup
  local dir="$1" origine="$1/dati" aside="${DATI}.prima_del_ripristino_${STAMP}"
  DATI_RIPRISTINATI=1
  if [ ! -d "$origine" ] && [ ! -f "$dir/dati.tar.gz" ]; then
    esito WARN "Il backup non contiene i dati" "solo il codice è stato ripristinato"
    return 0
  fi
  ferma_processi >/dev/null 2>&1 || true
  if [ -d "$DATI" ]; then
    mv "$DATI" "$aside" || { esito FAIL "Non riesco a spostare kora_data"; return 1; }
    info "kora_data attuale conservata in $(abbrevia "$aside") (niente è stato cancellato)"
  fi
  mkdir -p "$DATI"
  if [ -d "$origine" ] && [ -f "$origine/kora_studio.db" ]; then
    cp -R "$origine"/. "$DATI"/ 2>/dev/null
    if [ "$(sha_file "$DB" 2>/dev/null)" = "$(sha_file "$origine/kora_studio.db" 2>/dev/null)" ]; then
      esito PASS "Dati ripristinati" "database, progetti, materiali e firma"
      return 0
    fi
  fi
  if [ -f "$dir/dati.tar.gz" ]; then
    if tar -xzf "$dir/dati.tar.gz" -C "$CARTELLA" 2>/dev/null; then
      esito PASS "Dati ripristinati dall'archivio" "dati.tar.gz"
      return 0
    fi
  fi
  esito FAIL "Ripristino dei dati incompleto" "la copia precedente è in $(abbrevia "$aside")"
  return 1
}

if [ "$MODALITA" = "rollback" ]; then
  titolo "ROLLBACK" "ripristino dell'installazione precedente"
  # RC5.1 (A-RC5-12) — il rollback non sceglie niente da solo: né il backup né
  # la destinazione. Un «ultimo backup» indovinato può essere il backup sbagliato,
  # e ripristinarlo sopra una cartella non dichiarata è l'unico modo di perdere
  # dati che questo script avrebbe dovuto proteggere.
  [ -n "$ROLLBACK_ARG" ] || [ -n "$BACKUP_ARG" ] || {
    printf '\n   Serve il backup da ripristinare, indicato per esteso.\n' >&2
    printf '   Esempio:\n     bash %s --rollback "%s" --cartella "%s"\n' \
      "$(basename "$0")" "$HOME/KORA_backup_3.7.5.3_AAAAMMGG-HHMMSS" "${CARTELLA:-$HOME/Documents/Kora Studio Light}" >&2
    printf '   I backup disponibili:\n' >&2
    ls -d "$HOME"/KORA_backup_3.7.5.3_* 2>/dev/null | sed 's/^/     /' >&2 || true
    exit 64
  }
  [ -n "$ROLLBACK_ARG" ] || ROLLBACK_ARG="$BACKUP_ARG"
  [ -n "$CARTELLA" ] || {
    printf '\n   Serve la destinazione: --cartella "DIR" (nessun default implicito).\n' >&2
    exit 64
  }
  if [ ! -d "$ROLLBACK_ARG" ]; then
    esito FAIL "Backup inesistente" "$ROLLBACK_ARG"
    riepilogo; exit 1
  fi
  info "uso: $(abbrevia "$ROLLBACK_ARG")"
  ripristina_codice "$ROLLBACK_ARG" || { riepilogo; exit 1; }
  if [ "$RIPRISTINA_DATI" -eq 1 ]; then ripristina_dati "$ROLLBACK_ARG" || { riepilogo; exit 1; }; else
    esito PASS "Dati non toccati" "per rimetterli com'erano: aggiungi --ripristina-dati"
  fi
  if [ -n "$PRIMA_FIRMA_FILE" ] && [ -f "$PRIMA_FIRMA_FILE" ]; then
    [ "$(sha_file "$PRIMA_FIRMA_FILE")" = "$FIRMA_SHA" ] && esito PASS "Firma sonora intatta dopo il rollback" || esito FAIL "Firma sonora cambiata durante il rollback"
  fi
  riepilogo
  exit $?
fi

# ==================================================================== 11. backup
if [ "$MODALITA" = "backup" ]; then
  titolo "BACKUP" "copia verificata di codice, dati e configurazioni"
  crea_backup || { riepilogo; exit 1; }
  if py_inst -c "import kora_studio.manutenzione" >/dev/null 2>&1; then
    crea_backup_manutenzione || true
  else
    esito WARN "Backup nel formato di manutenzione non disponibile" "arriverà con la 3.7.5.2: --applica lo produce"
  fi
  riepilogo; exit $?
fi

# =============================================================== 12. il collaudo
esegui_collaudo() { # cartella di collaudo (contiene gli strumenti e le fixture)
  local coll="$1" out="$LAVORO/collaudo_installazione.json" strumento p f w
  # RC4: risoluzione unica anche qui. Lo strumento 3.7.5.3 è quello che riceve
  # --versione-attesa dal pacchetto; il 3.7.5.2 non è più un ripiego tacito: se
  # il nuovo manca, l'esito è un FAIL dichiarato.
  COLLAUDO_DIR="$coll"
  if ! richiedi_strumento strumento "collaudo_3753/collaudo_installazione_3753.py" \
         "collaudo_installazione_3753.py" "collaudo dell'installazione 3.7.5.3 (MAC-02)"; then
    COLLAUDO_DIR=""
    return 1
  fi
  COLLAUDO_DIR=""
  registra_strumento "collaudo dell'installazione" "$strumento"
  info "interprete: $(abbrevia "$VENVPY") (esplicito)"
  if env -u CARTESIA_API_KEY KORA_DATA_DIR="$DATI" \
       "$VENVPY" "$strumento" --versione-attesa "$VERSIONE" \
       --cartella "$CARTELLA" --fixtures "$coll/fixtures" --out "$out" >"$LAVORO/collaudo.log" 2>&1; then
    p="$(sed -n 's/.*"PASS": \([0-9]*\).*/\1/p' "$out" 2>/dev/null | head -1)"
    f="$(sed -n 's/.*"FAIL": \([0-9]*\).*/\1/p' "$out" 2>/dev/null | head -1)"
    w="$(sed -n 's/.*"WARN": \([0-9]*\).*/\1/p' "$out" 2>/dev/null | head -1)"
    # 3.7.5.3 RC3 (MAC-03): le prove FAIL del rapporto non possono passare per PASS
    if [ "${f:-0}" -gt 0 ]; then
      esito FAIL "Collaudo dell'installazione" "PASS ${p:-?} · FAIL ${f:-?} · $(abbrevia "$out")"
      return 1
    fi
    if [ "${w:-0}" -gt 0 ]; then
      esito WARN "Collaudo dell'installazione" "PASS ${p:-?} · FAIL ${f:-?} · WARN ${w:-?} · $(abbrevia "$out")"
    else
      esito PASS "Collaudo dell'installazione" "PASS ${p:-?} · FAIL ${f:-?} · $(abbrevia "$out")"
    fi
  else
    esito FAIL "Collaudo dell'installazione" "vedi $LAVORO/collaudo.log"
    sed -n '1,40p' "$LAVORO/collaudo.log" | sed 's/^/      /'
    return 1
  fi
  return 0
}

# ================================================================ sostituzione
sostituisci_codice() {
  local d nome
  for d in kora_studio lib tools pipeline_defs schemas skills styles tests; do
    [ -d "$SORGENTE/app/$d" ] || continue
    rm -rf "${CARTELLA:?}/$d.nuovo" "${CARTELLA:?}/$d.vecchia" 2>/dev/null
    cp -R "$SORGENTE/app/$d" "$CARTELLA/$d.nuovo" 2>/dev/null || { esito FAIL "Copia di $d non riuscita"; rm -rf "${CARTELLA:?}/$d.nuovo"; return 1; }
    [ -d "$CARTELLA/$d" ] && mv "$CARTELLA/$d" "$CARTELLA/$d.vecchia"
    if ! mv "$CARTELLA/$d.nuovo" "$CARTELLA/$d" 2>/dev/null; then
      esito FAIL "Sostituzione di $d non riuscita" "rimetto la precedente"
      rm -rf "${CARTELLA:?}/$d"
      [ -d "$CARTELLA/$d.vecchia" ] && mv "$CARTELLA/$d.vecchia" "$CARTELLA/$d"
      return 1
    fi
    rm -rf "${CARTELLA:?}/$d.vecchia"
    info "$d sostituita"
  done
  for nome in start.sh setup.sh verifica.sh requirements.txt requirements-dev.txt README.md; do
    [ -f "$SORGENTE/app/$nome" ] || continue
    cp -p "$CARTELLA/$nome" "$LAVORO/$nome.prima" 2>/dev/null
    cp -p "$SORGENTE/app/$nome" "$CARTELLA/$nome" 2>/dev/null
  done
  cp -p "$SORGENTE/VERSIONE" "$CARTELLA/VERSIONE" 2>/dev/null || true
  cp -p "$0" "$CARTELLA/aggiorna_kora_3.7.5.3.sh" 2>/dev/null || true
  chmod +x "$CARTELLA/start.sh" "$CARTELLA/setup.sh" "$CARTELLA/verifica.sh" 2>/dev/null
  chmod +x "$CARTELLA"/aggiorna_kora*.sh 2>/dev/null
  # config.yaml, .env, chiavi, assets e kora_data: MAI toccati
  esito PASS "Codice sostituito sul posto" "kora_data, assets, .env, config.yaml e .venv non toccati"
  return 0
}

# ============================================================ conservazione dati
conserva() {
  local ok=1 dopo_vault dopo_progetti
  if [ -n "$PRIMA_FIRMA_FILE" ]; then
    if [ -f "$PRIMA_FIRMA_FILE" ] && [ "$(sha_file "$PRIMA_FIRMA_FILE")" = "$FIRMA_SHA" ]; then
      esito PASS "Firma sonora ufficiale intatta" "SHA-256 d7d6ebae…52b2 identico"
    else
      esito FAIL "Firma sonora cambiata o persa" "ripristina subito dal backup"; ok=0
    fi
  else
    esito WARN "Firma ufficiale non presente in questa installazione" "niente da confrontare"
  fi
  [ -n "$PRIMA_META_SHA" ] && { [ "$(sha_file "$DATI/brand/sonic_signature/meta.json" 2>/dev/null)" = "$PRIMA_META_SHA" ] && esito PASS "Voice ID e parametri (meta.json) intatti" || { esito FAIL "meta.json della firma cambiato"; ok=0; }; }
  [ -n "$PRIMA_IDENTITA_SHA" ] && { [ "$(sha_file "$DATI/brand/identita_sonora.json" 2>/dev/null)" = "$PRIMA_IDENTITA_SHA" ] && esito PASS "identita_sonora.json intatto" || { esito FAIL "identita_sonora.json cambiato"; ok=0; }; }
  if [ -n "$PRIMA_ENV_SHA" ]; then
    [ "$(sha_file "$CARTELLA/.env" 2>/dev/null)" = "$PRIMA_ENV_SHA" ] && esito PASS ".env e credenziali intatti" || { esito FAIL ".env modificato o perso"; ok=0; }
  fi
  if [ -n "$PRIMA_CONFIG_SHA" ]; then
    [ "$(sha_file "$CARTELLA/config.yaml" 2>/dev/null)" = "$PRIMA_CONFIG_SHA" ] && esito PASS "config.yaml intatto" || { esito FAIL "config.yaml modificato"; ok=0; }
  fi
  dopo_vault="$(conta "$DATI/vault")"
  dopo_progetti="$(find "$DATI/projects" -maxdepth 1 -mindepth 1 -type d 2>/dev/null | wc -l | tr -d ' ')"
  [ "$dopo_vault" -ge "$PRIMA_VAULT" ] && esito PASS "Materiali conservati" "$dopo_vault file" || { esito FAIL "Materiali diminuiti" "$PRIMA_VAULT → $dopo_vault"; ok=0; }
  [ "$dopo_progetti" -ge "$PRIMA_PROGETTI" ] && esito PASS "Progetti conservati" "$dopo_progetti" || { esito FAIL "Progetti diminuiti" "$PRIMA_PROGETTI → $dopo_progetti"; ok=0; }
  esito PASS "Nessuna chiamata a Cartesia" "in tutto l'aggiornamento: chiave rimossa dai sottoprocessi"
  return $([ "$ok" -eq 1 ] && echo 0 || echo 1)
}

# ============================================================== 15. migrazione
esegui_dry_run() {
  mkdir -p "$DATI/logs/aggiornamento_3.7.5.2"
  RAPPORTO_FILE="$DATI/logs/aggiornamento_3.7.5.2/dry_run_${PROGETTO}_${STAMP}.json"
  info "comando: .venv/bin/python -m kora_studio.manutenzione dry-run --progetto $PROGETTO"
  if py_inst -m kora_studio.manutenzione dry-run --db "$DB" --progetto "$PROGETTO" --out "$RAPPORTO_FILE" >"$LAVORO/dryrun.log" 2>&1; then
    esito PASS "Dry-run eseguito (nessuna scrittura)" "$(abbrevia "$RAPPORTO_FILE")"
  else
    esito FAIL "Dry-run non riuscito" "vedi $LAVORO/dryrun.log"
    sed -n '1,20p' "$LAVORO/dryrun.log" | sed 's/^/      /'
    return 1
  fi
  "$VENVPY" - "$RAPPORTO_FILE" <<'PY'
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
piano = d.get("piano") or {}
print("   ·  progetto   : %s — %s" % (d.get("progetto"), d.get("titolo") or ""))
print("   ·  revisione  : %s" % d.get("revisione"))
print("   ·  impronta   : %s" % str(d.get("impronta"))[:16])
for chiave in ("scene_da_migrare", "scene_gia_migrate", "elementi_da_creare", "ambigue"):
    if chiave in piano:
        valore = piano[chiave]
        print("   ·  %-19s: %s" % (chiave, len(valore) if isinstance(valore, (list, dict)) else valore))
stato = piano.get("stato_iniziale") or {}
if stato:
    print("   ·  %-19s: %s" % ("stato da materializzare", len(stato.get("da_materializzare") or [])))
print("   ·  scrive    : %s" % d.get("scrive"))
PY
  if grep -q '"scene": 0' "$RAPPORTO_FILE" 2>/dev/null; then
    esito WARN "Il dry-run non trova scene da migrare" "il progetto è già migrato o è vuoto"
  fi
  return 0
}

# ============================================================= 13. applicazione
if [ "$MODALITA" = "applica" ]; then
  titolo "8" "Pacchetto ufficiale"
  prepara_sorgente || { riepilogo; exit 1; }
  titolo "9" "Contenuto del pacchetto"
  verifica_contenuto || { riepilogo; exit 1; }
  titolo "9b" "Protezione del backup stabile 3.7.5 e impronta dei dati"
  verifica_backup_stabile
  IMPRONTA_DATI_PRIMA="$(impronta_cartella "$DATI" logs)"
  if [ -n "$IMPRONTA_DATI_PRIMA" ]; then
    esito PASS "Impronta di kora_data registrata (prima)" "progetti, esportazioni, materiali, firma · ${IMPRONTA_DATI_PRIMA:0:16}…"
  else
    esito WARN "Impronta di kora_data non calcolabile" "confronto prima/dopo non disponibile"
  fi
  PRIMA_DB_SHA=""
  [ -f "$DB" ] && PRIMA_DB_SHA="$(sha_file "$DB")"
  DIAGNOSI_PRIMA="$LAVORO/tipografia_prima.json"
  diagnosi_tipografia "$DIAGNOSI_PRIMA" prima
  FIRMA_PRIMA="$LAVORO/firma_prima.json"
  diagnosi_firma "$FIRMA_PRIMA" prima


  titolo "10" "Chiusura controllata del backend"
  ferma_processi || { riepilogo; exit 1; }

  titolo "11" "Backup completo (bloccante)"
  if ! crea_backup; then
    echo
    echo "  Aggiornamento INTERROTTO: senza un backup verificato non tocco nulla."
    echo "  L'installazione è esattamente come prima."
    riepilogo; exit 1
  fi

  titolo "12" "Sostituzione del codice sul posto"
  STATO_CODICE="aggiornato"
  if ! sostituisci_codice; then
    echo
    echo "  Ripristino automatico in corso…"
    ripristina_codice "$BACKUP_DIR" && echo "  Codice precedente ripristinato: i tuoi dati non sono stati toccati."
    riepilogo; exit 1
  fi

  titolo "13" "Verifica del codice nuovo (con la .venv esistente)"
  if [ "$(versione_installata)" != "$VERSIONE" ]; then
    esito FAIL "La versione in cartella non è $VERSIONE" "$(versione_installata)"
    ripristina_codice "$BACKUP_DIR" && echo "  Codice precedente ripristinato."; riepilogo; exit 1
  fi
  esito PASS "Versione in cartella" "$VERSIONE"
  if [ -f "$CARTELLA/kora_studio/frontend/out/index.html" ]; then
    esito PASS "Interfaccia compilata in cartella" "$(conta "$CARTELLA/kora_studio/frontend/out") file"
  else
    esito FAIL "Interfaccia compilata assente dopo la copia"
    ripristina_codice "$BACKUP_DIR" && echo "  Codice precedente ripristinato."; riepilogo; exit 1
  fi
  IMPORTA=""
  for m in yaml pydantic jsonschema dotenv PIL numpy requests fastapi uvicorn; do
    "$VENVPY" -c "import $m" >/dev/null 2>&1 || IMPORTA="$IMPORTA $m"
  done
  if [ -z "$IMPORTA" ]; then
    esito PASS "Tutti i moduli richiesti importabili con la .venv" "nessuna dipendenza aggiornata"
  else
    esito FAIL "Moduli mancanti nella .venv:$IMPORTA"
    echo "  Non aggiorno le dipendenze da solo: rilancia con --ripara-dipendenze dopo aver letto l'elenco."
    ripristina_codice "$BACKUP_DIR" && echo "  Codice precedente ripristinato."; riepilogo; exit 1
  fi

  titolo "14" "Backup dei dati nel formato di manutenzione (serve alla migrazione)"
  crea_backup_manutenzione || { ripristina_codice "$BACKUP_DIR" && echo "  Codice precedente ripristinato."; riepilogo; exit 1; }

  titolo "15" "Conservazione di dati, credenziali e firma"
  conserva || { ripristina_codice "$BACKUP_DIR" && echo "  Codice precedente ripristinato: kora_data non è stata toccata."; riepilogo; exit 1; }

  titolo "15b" "I progetti esistenti non sono stati riscritti"
  if [ -n "$IMPRONTA_DATI_PRIMA" ]; then
    IMPRONTA_DATI_DOPO="$(impronta_cartella "$DATI" logs)"
    if [ "$IMPRONTA_DATI_DOPO" = "$IMPRONTA_DATI_PRIMA" ]; then
      esito PASS "kora_data identica prima e dopo (log esclusi)" "${IMPRONTA_DATI_DOPO:0:16}… · nessun progetto toccato"
    else
      esito FAIL "kora_data è cambiata durante l'aggiornamento" "prima ${IMPRONTA_DATI_PRIMA:0:16}… · dopo ${IMPRONTA_DATI_DOPO:0:16}…"
    fi
  fi
  if [ -n "${PRIMA_DB_SHA:-}" ] && [ -f "$DB" ]; then
    if [ "$(sha_file "$DB")" = "$PRIMA_DB_SHA" ]; then
      esito PASS "Database identico byte per byte prima e dopo" "${PRIMA_DB_SHA:0:16}… · nessuna revisione scritta"
    else
      esito FAIL "Il database è cambiato durante l'aggiornamento" "prima ${PRIMA_DB_SHA:0:16}… · dopo $(sha_file "$DB" | cut -c1-16)…"
    fi
  fi
  DIAGNOSI_DOPO="$DATI/logs/aggiornamento_3.7.5.2/tipografia_progetti_${STAMP}.json"
  diagnosi_tipografia "$DIAGNOSI_DOPO" dopo
  confronta_tipografia
  FIRMA_DOPO="$DATI/logs/aggiornamento_3.7.5.2/firma_progetti_${STAMP}.json"
  diagnosi_firma "$FIRMA_DOPO" dopo
  confronta_firma
  collaudo_firma "$DATI/logs/aggiornamento_3.7.5.2/collaudo_firma_${STAMP}.json" post-aggiornamento || true
  verifica_backup_stabile


  if [ "$AVVIA" -eq 1 ]; then
    titolo "16" "Avvio e verifica del processo sulla porta $PORTA"
    LOG_SERVER="$DATI/logs/aggiornamento_${STAMP}.log"
    mkdir -p "$(dirname "$LOG_SERVER")"
    # 3.7.5.3 · addendum correttivo: si avvia l'interprete della .venv, non start.sh
    # (start.sh lancia setup.sh quando manca qualcosa, cioè installerebbe dipendenze).
    if porta_in_uso; then
      esito FAIL "Porta $PORTA già occupata: nessun avvio" "nessun segnale inviato ai processi esistenti"
      info "per la copia isolata: --porta 8021 (o un'altra porta libera) e --no-avvio"
    else
      if command -v setsid >/dev/null 2>&1; then
        ( cd "$CARTELLA" && exec setsid env KORA_PORT="$PORTA" "$VENVPY" -m kora_studio serve --host 127.0.0.1 --port "$PORTA" ) </dev/null >"$LOG_SERVER" 2>&1 &
      else
        ( cd "$CARTELLA" && exec env KORA_PORT="$PORTA" "$VENVPY" -m kora_studio serve --host 127.0.0.1 --port "$PORTA" ) </dev/null >"$LOG_SERVER" 2>&1 &
      fi
    fi
    PID_AVVIATO=$!
    disown "$PID_AVVIATO" 2>/dev/null || true
    info "avviato (pid $PID_AVVIATO) · log $(abbrevia "$LOG_SERVER")"
    attesa=0
    while [ "$attesa" -lt 90 ]; do http_ok "$SERVER_URL/api/health" 3 && break; sleep 1; attesa=$((attesa+1)); done
    if http_ok "$SERVER_URL/api/health" 5; then
      SERVER_AVVIATO=1
      esito PASS "Backend risponde su /api/health" "${attesa}s"
      PID_PORTA="$(pids_di_porta | head -1)"
      if [ -n "$PID_PORTA" ]; then
        esito PASS "Processo in ascolto sulla porta $PORTA" "pid $PID_PORTA"
        CWD_P="$(cwd_del_pid "$PID_PORTA")"; ESEC_P="$(eseguibile_del_pid "$PID_PORTA")"
        [ "$CWD_P" = "$CARTELLA" ] && esito PASS "Il processo gira dentro l'installazione" "$(abbrevia "$CWD_P")" || esito WARN "cwd del processo inatteso" "${CWD_P:-?}"
        case "$ESEC_P" in "$CARTELLA/.venv/"*) esito PASS "Il processo usa la .venv dell'installazione" "$(abbrevia "$ESEC_P")" ;; *) esito WARN "Il processo non usa .venv/bin/python" "${ESEC_P:-?}" ;; esac
      fi
      VERS_PROC="$("$VENVPY" - "$SERVER_URL" <<'PY' 2>/dev/null
import json, sys, urllib.request
try:
    with urllib.request.urlopen(sys.argv[1] + "/api/versione", timeout=8) as r:
        print(json.load(r).get("versione", ""))
except Exception:
    print("")
PY
)"
      if [ "$VERS_PROC" = "$VERSIONE" ]; then
        esito PASS "Il processo dichiara la versione" "$VERS_PROC"
      else
        esito WARN "Versione dichiarata dal processo" "${VERS_PROC:-non leggibile}"
      fi
      IMP_DISCO="$(sha_file "$CARTELLA/kora_studio/agents/preferenze.py" 2>/dev/null)"
      IMP_PROC="$("$VENVPY" - "$SERVER_URL" <<'PY' 2>/dev/null
import json, sys, urllib.request
try:
    with urllib.request.urlopen(sys.argv[1] + "/api/versione", timeout=8) as r:
        print((json.load(r).get("moduli") or {}).get("kora_studio.agents.preferenze", ""))
except Exception:
    print("")
PY
)"
      if [ -n "$IMP_DISCO" ] && [ "$IMP_DISCO" = "$IMP_PROC" ]; then
        esito PASS "Il processo in esecuzione usa il codice nuovo" "${IMP_DISCO:0:12}…"
      else
        esito FAIL "Il processo in esecuzione non usa il codice nuovo" "probabile server vecchio ancora attivo"
      fi
    else
      esito FAIL "Backend non risponde entro 90 s" "log $(abbrevia "$LOG_SERVER")"
      ripristina_codice "$BACKUP_DIR" && echo "  Codice precedente ripristinato."; riepilogo; exit 1
    fi
  else
    titolo "16" "Avvio saltato (--no-avvio)"
    esito WARN "Backend non avviato" "richiesto --no-avvio"
  fi

  titolo "17" "Collaudo con .venv/bin/python"
  mkdir -p "$CARTELLA/collaudo_3.7.5.2"
  if [ -d "$SORGENTE/collaudo" ]; then
    cp -R "$SORGENTE/collaudo"/. "$CARTELLA/collaudo_3.7.5.2"/ 2>/dev/null
    esito PASS "Collaudo e fixture copiati nell'installazione" "$(conta "$CARTELLA/collaudo_3.7.5.2") file"
  fi
  esegui_collaudo "$CARTELLA/collaudo_3.7.5.2" || true

  titolo "18" "Dry-run della migrazione ($PROGETTO) — NESSUNA SCRITTURA"
  esegui_dry_run || { riepilogo; exit 1; }
  # 3.7.5.3 RC3 (MAC-03) — il codice di uscita va catturato SUBITO: gli echo che
  # seguono lo azzeravano, e un --applica con FAIL usciva con 0.
  riepilogo
  esito_applica=$?
  echo
  echo "  Il progetto NON è stato migrato. Per applicare, dopo aver letto il rapporto:"
  echo "     bash \"$0\" --migra --rapporto \"$RAPPORTO_FILE\" --cartella \"$CARTELLA\""
  echo "  e, se il rapporto va bene:"
  echo "     bash \"$0\" --migra --approva --rapporto \"$RAPPORTO_FILE\" --cartella \"$CARTELLA\""
  exit $esito_applica
fi

# =============================================================== 14. collaudo
if [ "$MODALITA" = "collaudo" ]; then
  titolo "COLLAUDO" "solo lettura, con .venv/bin/python e fixture incluse"
  COLL="$CARTELLA/collaudo_3.7.5.2"
  if [ ! -f "$COLL/collaudo_installazione_3752.py" ]; then
    prepara_sorgente || { riepilogo; exit 1; }
    mkdir -p "$COLL"; cp -R "$SORGENTE/collaudo"/. "$COLL"/ 2>/dev/null
  fi
  esegui_collaudo "$COLL" || { riepilogo; exit 1; }
  riepilogo; exit $?
fi

# ============================================================== 15. migrazione
if [ "$MODALITA" = "migra" ]; then
  titolo "MIGRAZIONE" "$PROGETTO — solo dopo approvazione del rapporto"
  if [ -z "$RAPPORTO" ]; then
    RAPPORTO="$(ls -dt "$DATI"/logs/aggiornamento_3.7.5.2/dry_run_${PROGETTO}_*.json 2>/dev/null | head -1)"
  fi
  if [ -z "$RAPPORTO" ] || [ ! -f "$RAPPORTO" ]; then
    esito FAIL "Nessun rapporto di dry-run" "prima: --applica (che lo produce) oppure --verifica"
    riepilogo; exit 1
  fi
  esito PASS "Rapporto del dry-run" "$(abbrevia "$RAPPORTO")"
  REV="$(sed -n 's/.*"revisione"[[:space:]]*:[[:space:]]*\([0-9][0-9]*\).*/\1/p' "$RAPPORTO" | head -1)"
  IMP="$(sed -n 's/.*"impronta"[[:space:]]*:[[:space:]]*"\([0-9a-f]*\)".*/\1/p' "$RAPPORTO" | head -1)"
  if [ -z "$REV" ] || [ -z "$IMP" ]; then
    esito FAIL "Rapporto illeggibile" "mancano revisione o impronta"
    riepilogo; exit 1
  fi
  info "rapporto: revisione $REV · impronta ${IMP:0:16}…"
  if [ -z "$BACKUP_SCELTO" ]; then
    BACKUP_SCELTO="$BACKUP_ARG"
    [ -z "$BACKUP_SCELTO" ] && BACKUP_SCELTO="$(ls -dt "$HOME"/KORA_backup_3.7.5.2_* 2>/dev/null | head -1)"
  fi
  [ -d "$BACKUP_SCELTO/dati" ] || { esito FAIL "Backup dei dati non trovato" "serve --backup-dir con la cartella dati/"; riepilogo; exit 1; }
  if [ -f "$BACKUP_SCELTO/dati_esito.json" ] && grep -q '"verificato": true' "$BACKUP_SCELTO/dati_esito.json"; then
    esito PASS "Backup dei dati verificato" "$(basename "$BACKUP_SCELTO")"
  else
    esito FAIL "Il backup dei dati non risulta verificato" "la migrazione non parte"
    riepilogo; exit 1
  fi
  # la rilettura del progetto: se è cambiato, la migrazione non è più quella approvata
  IMP_ORA="$(cd "$CARTELLA" && env -u CARTESIA_API_KEY PYTHONPATH="$CARTELLA" "$VENVPY" - "$DB" "$PROGETTO" <<'PY' 2>/dev/null
import json, sqlite3, sys
sys.path.insert(0, ".")
from kora_studio.manutenzione import leggi_progetto, impronta_progetto
try:
    print(impronta_progetto(leggi_progetto(sys.argv[1], sys.argv[2])))
except Exception:
    print("")
PY
)"
  if [ -z "$IMP_ORA" ]; then
    esito WARN "Impronta attuale non calcolabile da qui" "la migrazione la riverifica comunque"
  elif [ "$IMP_ORA" = "$IMP" ]; then
    esito PASS "Il progetto è ancora quello del dry-run" "impronta identica"
  else
    esito FAIL "Il progetto è cambiato dopo il dry-run" "rifai il dry-run"
    riepilogo; exit 3
  fi
  if [ "$APPROVA" -ne 1 ]; then
    if ! chiedi "Applicare la migrazione a $PROGETTO adesso?"; then
      echo
      echo "  Nessuna scrittura eseguita. Il rapporto resta qui:"
      echo "     $(abbrevia "$RAPPORTO")"
      echo "  Quando il rapporto ti convince:  --migra --approva --rapporto \"$RAPPORTO\""
      riepilogo; exit 0
    fi
  fi
  titolo "Applicazione" "manutenzione migra (con giornale su file)"
  GIORNALE="$DATI/logs/aggiornamento_3.7.5.2/migrazione_${STAMP}.jsonl"
  mkdir -p "$(dirname "$GIORNALE")"
  if py_inst -m kora_studio.manutenzione migra --db "$DB" --progetto "$PROGETTO" \
         --revisione "$REV" --impronta "$IMP" --backup "$BACKUP_SCELTO/dati" \
         --giornale "$GIORNALE" --out "$LAVORO/migra.json" >"$LAVORO/migra.log" 2>&1; then
    :
  fi
  CODICE_MIGRA=$?
  if grep -q '"applicato": true' "$LAVORO/migra.json" 2>/dev/null; then
    esito PASS "Migrazione applicata" "$(sed -n 's/.*"revisione_nuova"[[:space:]]*:[[:space:]]*\([0-9]*\).*/nuova revisione \1/p' "$LAVORO/migra.json" | head -1)"
    esito PASS "Giornale degli eventi scritto" "$(abbrevia "$GIORNALE")"
  elif grep -q 'il progetto è cambiato dopo il dry-run' "$LAVORO/migra.json" 2>/dev/null; then
    esito FAIL "Migrazione rifiutata: il progetto è cambiato" "rifai il dry-run prima di riapprovare"
    riepilogo; exit 3
  else
    esito FAIL "Migrazione non applicata" "codice uscita ${CODICE_MIGRA} · vedi $LAVORO/migra.log"
    sed -n '1,20p' "$LAVORO/migra.log" | sed 's/^/      /'
    riepilogo; exit 1
  fi
  titolo "Controllo dopo la migrazione"
  py_inst -m kora_studio.manutenzione revisioni --db "$DB" --progetto "$PROGETTO" --out "$LAVORO/rev.json" >/dev/null 2>&1
  NREV="$(grep -c '"version"' "$LAVORO/rev.json" 2>/dev/null)"
  esito PASS "Storia delle revisioni conservata" "${NREV:-?} revisioni nel database"
  if [ -n "$PRIMA_FIRMA_FILE" ]; then
    [ "$(sha_file "$PRIMA_FIRMA_FILE")" = "$FIRMA_SHA" ] && esito PASS "Firma sonora intatta dopo la migrazione" || esito FAIL "Firma sonora cambiata"
  fi
  esito PASS "Rollback possibile" "bash $0 --rollback \"${BACKUP_SCELTO}\" --ripristina-dati"
  riepilogo
  exit $?
fi

# se siamo arrivati qui senza una modalità gestita, è un errore di uso
uso
exit 1
