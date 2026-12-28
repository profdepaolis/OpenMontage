#!/bin/bash
# =============================================================================
#  KORA STUDIO 3.7.5.3 — collaudo Mac Intel, UNICO COMANDO (RC5.2)
# =============================================================================
#  Destinatario: Mac Intel (x86_64), macOS con Terminal standard (Bash 3.2).
#  Ambiente atteso: Python 3.12.10 · FFmpeg/FFprobe 8.0.1-tessus (Mach-O x86_64,
#  risolti e verificati automaticamente) · >= 10 Gi liberi.
#  Installazione operativa: ~/Documents/Kora Studio Light (3.7.5.2, porta 8020)
#  — NON viene toccata: il collaudo lavora solo su una copia isolata in una
#  sessione nuova (porta 8021). Nessuna credenziale viene letta, nessun
#  provider AI viene contattato, nessun file dell'installazione operativa
#  viene riscritto.
#
#  Uso (copia e incolla in Terminal, una sola riga):
#
#     bash "KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2_HOTFIX1/collaudo/collaudo_mac_intel_rc52.sh"  \
#          --zip "$HOME/Downloads/KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2_HOTFIX1.zip"
#
#  Se il pacchetto è già estratto nella sessione di lavoro:
#
#     bash collaudo_mac_intel_rc52.sh [--cartella "$HOME/Documents/Kora Studio Light"]
#          [--zip FILE] [--porta 8021] [--progetto prj_0614530f2c] [--logo PNG]
#          [--base DIR] [--solo-prerequisiti]
#
#  Tutto ciò che il collaudo produce (log, raporti JSON, impronte, evidenze)
#  sta nella sessione stampata a fine esecuzione. Il Reel duplicato viene
#  APERTO al termine: spetta al Product Owner l'approvazione audiovisiva.
#  Consegna del pacchetto = autorizzazione al collaudo, NON promozione in
#  produzione: l'aggiornamento operativo richiede collaudo superato e ordine
#  scritto del Product Owner.
# =============================================================================
set -uo pipefail
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"

QUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd)"

ZIP=""
CARTELLA="$HOME/Documents/Kora Studio Light"
PORTA=""
PORTA_ESPLICITA=0
PROGETTO="prj_0614530f2c"
LOGO=""
BASE="${KORA_COLLAUDO_BASE:-$HOME/KORA_COLLAUDO}"
SOLO_PREREQUISITI=0
F12310=0
F810=0

while [ $# -gt 0 ]; do
  case "$1" in
    --zip) ZIP="${2:-}"; shift 2 ;;
    --cartella) CARTELLA="${2:-}"; shift 2 ;;
    --porta) PORTA="${2:-}"; PORTA_ESPLICITA=1; shift 2 ;;
    --progetto) PROGETTO="${2:-}"; shift 2 ;;
    --logo) LOGO="${2:-}"; shift 2 ;;
    --base) BASE="${2:-}"; shift 2 ;;
    --solo-prerequisiti) SOLO_PREREQUISITI=1; shift ;;
    --consenti-python) F12310=1; shift ;;
    --consenti-ffmpeg) F810=1; shift ;;
    -h|--help) awk 'NR > 1 { if ($0 !~ /^#/) exit; if (NR > 2 && $0 ~ /^# ===/) exit; if (NR == 2) next; sub(/^#  ?/, ""); print }' "$0"; exit 0 ;;
    *) echo "opzione sconosciuta: $1 (vedi --help)" >&2; exit 64 ;;
  esac
done

# dove stanno gli strumenti: nel pacchetto stanno in collaudo/ (accanto a VERSIONE),
# nel repository in tools/collaudo_3753/ (due livelli sotto la radice).
RADICE="$QUI"
if [ -f "$RADICE/../VERSIONE" ] && [ -d "$RADICE/../app" ]; then
  PKG_ROOT="$(cd "$RADICE/.." && pwd)"
else
  RADICE="$(cd "$QUI/../.." 2>/dev/null && pwd)"
  PKG_ROOT=""
fi

esito() { # stato · prova · dettaglio
  local stato="$1" prova="$2" dettaglio="${3:-}"
  case "$stato" in
    PASS) PASS=$((PASS+1)) ;;
    FAIL) FAIL=$((FAIL+1)) ;;
    WARN) WARN=$((WARN+1)) ;;
    NOT_TESTED) NT=$((NT+1)) ;;
  esac
  RIGHE+=("$(printf '%s\\t%s\\t%s' "$stato" "$prova" "$dettaglio")")
  case "$stato" in
    PASS) printf '  \033[32mPASS\033[0m       %s%s\n' "$prova" "${dettaglio:+ — $dettaglio}" ;;
    FAIL) printf '  \033[31mFAIL\033[0m       %s%s\n' "$prova" "${dettaglio:+ — $dettaglio}" ;;
    WARN) printf '  \033[33mWARN\033[0m       %s%s\n' "$prova" "${dettaglio:+ — $dettaglio}" ;;
    NOT_TESTED) printf '  \033[2mNOT_TESTED\033[0m %s%s\n' "$prova" "${dettaglio:+ — $dettaglio}" ;;
  esac
}

PASS=0; FAIL=0; WARN=0; NT=0
RIGHE=()
titolo() { printf '\n\033[1m%s\033[0m\n' "$1"; }

cerca_python312() {
  local candidato
  for candidato in /usr/local/bin/python3.12 /opt/homebrew/bin/python3.12 "$(command -v python3.12 2>/dev/null)" "$(command -v python3 2>/dev/null)"; do
    [ -n "$candidato" ] && [ -x "$candidato" ] || continue
    if "$candidato" -c 'import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 12) else 1)' 2>/dev/null; then
      printf '%s' "$candidato"
      return 0
    fi
  done
  return 1
}

nano_zip_comprovato() { # ZIP PERCORSO-OUT
  "$PY12" - "$1" "$2" <<'ADATTA'
import hashlib, sys, zipfile
percorso, out = sys.argv[1:3]
somma = hashlib.sha256()
with open(percorso, "rb") as f:
    for blocco in iter(lambda: f.read(1 << 20), b""):
        somma.update(blocco)
stampa = f"{somma.hexdigest()}  {percorso}\n"
with open(out, "w", encoding="utf-8") as f:
    f.write(stampa)
print(stampa.strip())
ADATTA
}

manifesto_albero() { # SORGENTE DESTINAZIONE
  "$PY12" - "$1" "$2" <<'ADATTA'
import hashlib, os, sys
from pathlib import Path
radice = Path(sys.argv[1])
salta = {".venv", "node_modules", "__pycache__", ".git"}
salta_rel = {os.path.join("kora_data", "logs"), os.path.join("kora_data", "cache"),
             os.path.join("kora_data", "backups")}
out = []
for cartella, sottocartelle, file in os.walk(radice):
    rel = os.path.relpath(cartella, radice)
    sottocartelle[:] = [d for d in sottocartelle if d not in salta]
    if any(rel == s or rel.startswith(s + os.sep) for s in salta_rel):
        sottocartelle[:] = []
        continue
    for nome in file:
        if nome.endswith((".pyc", ".pyo")):
            continue
        pieno = Path(cartella) / nome
        try:
            somma = hashlib.sha256(pieno.read_bytes()).hexdigest()
        except OSError:
            somma = "LETTURA-FALLITA"
        out.append(f"{somma}  {os.path.relpath(pieno, radice)}")
out.sort()
Path(sys.argv[2]).write_text("\n".join(out) + "\n", encoding="utf-8")
print(len(out))
ADATTA
}

FASI_FATTE=""
segna_fase() { FASI_FATTE="$FASI_FATTE $1"; }
segna_non_raggiunte() {
  # ogni sessione dichiara TUTTE le macrofasi: quelle mai raggiunte sono
  # NOT_TESTED con il motivo, non spariscono (A-RC51-24)
  local fase
  for fase in 1 2 3 4 5 6 7; do
    case " $FASI_FATTE " in *" $fase "*) continue ;; esac
    if [ -n "${SESSA:-}" ] && [ -d "${SESSA:-}/evidenze" ] && [ ! -f "${SESSA}/evidenze/macrofase_${fase}.json" ]; then
      "$PY12" - "$SESSA/evidenze/macrofase_${fase}.json" "$fase" <<'ADATTA' 2>/dev/null || true
import json, sys
destinazione, fase = sys.argv[1:3]
dati = {
    "protocollo": "kora-collaudo-isolamento/1",
    "macrofase": int(fase),
    "codice_uscita": 2,
    "conteggi": {"PASS": 0, "FAIL": 0, "WARN": 0, "NOT_TESTED": 1},
    "prove": [{"stato": "NOT_TESTED", "prova": "Fase non raggiunta",
               "dettaglio": "il comando si è fermato prima: vedere i log delle fasi eseguite e questo rapporto"}],
}
open(destinazione, "w", encoding="utf-8").write(json.dumps(dati, ensure_ascii=False, indent=2) + "\n")
ADATTA
    fi
  done
}
chiudi() { # codice
  local codice="${1:-0}"
  if [ "$FAIL" -gt 0 ]; then codice=1; fi
  segna_non_raggiunte
  if [ -n "${SESSA:-}" ] && [ -d "${SESSA:-}" ]; then
    mkdir -p "$SESSA/evidenze" 2>/dev/null
    { printf '{\n  "protocollo": "kora-processo-collaudo/1",\n  "pid": %s,\n  "exit_code": %s,\n  "fasi_eseguite": "%s"\n}\n' "$$" "$codice" "${FASI_FATTE# }"
    } >"$SESSA/evidenze/processo.json" 2>/dev/null || true
  fi
  printf '\n  esiti: PASS %s · FAIL %s · WARN %s · NOT_TESTED %s\n' "$PASS" "$FAIL" "$WARN" "$NT"
  if [ "$codice" != "0" ]; then
    printf '\n  COLLAUDO NON SUPERATO. L'\''installazione operativa non è stata toccata.\n  Le evidenze sono conservate nella sessione stampata qui sopra.\n'
  fi
  exit "$codice"
}

# C02 — sha256 di un binario risolto (per la tracciabilità nelle evidenze)
sha_locale() { # file
  if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | awk '{print $1}'; elif command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | awk '{print $1}'; else printf "n/d"; fi
}

titolo "Fase 0 — Prerequisiti del Mac Intel"
if [ "$(uname -s)" != "Darwin" ]; then
  esito FAIL "Sistema" "questo collaudo è per macOS (Darwin): $(uname -s)"
  chiudi 1
fi
esito PASS "Sistema" "macOS $(sw_vers 2>/dev/null | awk -F': ' '/ProductVersion/{print $2}') · $(uname -m)"
if [ "$(uname -m)" = "x86_64" ]; then
  esito PASS "Architettura" "Intel x86_64"
else
  esito FAIL "Architettura" "$(uname -m) — il pacchetto è costruito per Intel x86_64"
  chiudi 1
fi

PY12="$(cerca_python312 || true)"
if [ -z "$PY12" ]; then
  esito FAIL "Python 3.12" "non trovato (serve python.org 3.12 o Homebrew python@3.12)"
  chiudi 1
fi
PY_VER="$("$PY12" -c 'import sys; print(".".join(map(str, sys.version_info[:3])))')"
if [ "$PY_VER" = "3.12.10" ]; then
  esito PASS "Python" "$PY_VER · $PY12"
elif [ "$F12310" = "1" ]; then
  esito WARN "Python" "$PY_VER (atteso 3.12.10) — accettato per scelta esplicita · $PY12"
else
  esito FAIL "Python" "$PY_VER — atteso 3.12.10 (python.org) · $PY12"
  chiudi 1
fi
# HOTFIX1 (RC5.2): gli script di collaudo chiamati da qui ereditano l'interprete
# risolto e verificato, invece di affidarsi a un `python3` nudo del PATH.
export KORA_COLLAUDO_PYTHON="$PY12"

# FFmpeg/FFprobe — HOTFIX1: selezione automatica dei binari CONFORMI.
# Il confronto non è più su una stringa secca né si fida del PATH: un candidato
# supera la selezione solo se è Mach-O x86_64 (verificato), di versione base
# (8.0.1 / 8.0.1-tessus), risolto attraverso i collegamenti simbolici.
if [ ! -f "$QUI/risolvi_binari_3753.sh" ]; then
  esito FAIL "Strumenti di collaudo" "risolvi_binari_3753.sh assente accanto al comando — estrarre di nuovo lo ZIP completo del pacchetto"
  chiudi 1
fi
. "$QUI/risolvi_binari_3753.sh"

seleziona_binario ffmpeg "$CARTELLA"; FF_SELEZIONATO=$?
FFMPEG_BIN="$SEL_RISOLTO"; FFV="$SEL_VERSIONE"; FF_ORIGINE="$SEL_ORIGINE"; FF_MOTIVO="$R_MOTIVO"; FF_TENTATI="$SEL_TENTATI"
seleziona_binario ffprobe "$CARTELLA"; FP_SELEZIONATO=$?
FFPROBE_BIN="$SEL_RISOLTO"; FPV="$SEL_VERSIONE"; FP_ORIGINE="$SEL_ORIGINE"; FP_MOTIVO="$R_MOTIVO"; FP_TENTATI="$SEL_TENTATI"

coppia_conforme "$FF_SELEZIONATO" "$FP_SELEZIONATO" "$FFV" "$FPV"
COP_RC=$?
if [ "$COP_RC" -eq 0 ]; then
  # C02 — il backend e le macrofasi ereditano gli stessi binari VERIFICATI,
  # non un ffmpeg qualsiasi del PATH: nessun «brew install ffmpeg», mai.
  export KORA_FFMPEG="$FFMPEG_BIN" KORA_FFPROBE="$FFPROBE_BIN"
  if [ -n "${EVID:-}" ]; then
    printf '%s\n' "$FFMPEG_BIN" >"$EVID/FFMPEG_PATH.txt" 2>/dev/null || true
    printf '%s\n' "$FFPROBE_BIN" >"$EVID/FFPROBE_PATH.txt" 2>/dev/null || true
    { printf 'ffmpeg %s · sha256 %s\n' "$FFMPEG_BIN" "$(sha_locale "$FFMPEG_BIN")"
      printf 'ffprobe %s · sha256 %s\n' "$FFPROBE_BIN" "$(sha_locale "$FFPROBE_BIN")"; } >"$EVID/FFMPEG_SHA256.txt" 2>/dev/null || true
  fi
  esito PASS "FFmpeg/FFprobe" "ffmpeg $FFV · ffprobe $FPV · $FF_ORIGINE → $FFMPEG_BIN · $FFPROBE_BIN · arch x86_64 verificata · KORA_FFMPEG/KORA_FFPROBE esportati"
elif [ "$F810" = "1" ]; then
  esito WARN "FFmpeg/FFprobe" "ffmpeg ${FFV:-assente} · ffprobe ${FPV:-assente} — accettato per scelta esplicita (--consenti-ffmpeg)"
else
  if [ "$FF_SELEZIONATO" -ne 0 ]; then
    esito FAIL "FFmpeg" "nessun binario conforme (8.0.1 · Mach-O x86_64) — ultimo motivo: ${FF_MOTIVO:-n/d} — candidati esaminati:${FF_TENTATI}"
  fi
  if [ "$FP_SELEZIONATO" -ne 0 ]; then
    esito FAIL "FFprobe" "nessun binario conforme (8.0.1 · Mach-O x86_64) — ultimo motivo: ${FP_MOTIVO:-n/d} — candidati esaminati:${FP_TENTATI}"
  fi
  if [ "$FF_SELEZIONATO" -eq 0 ] && [ "$FP_SELEZIONATO" -eq 0 ] && [ "$COP_RC" -eq 2 ]; then
    esito FAIL "FFmpeg/FFprobe" "versioni differenti (ffmpeg $FFV · ffprobe $FPV) — attesa la stessa versione base: 8.0.1"
  fi
  chiudi 1
fi

if [ ! -d "$BASE" ]; then mkdir -p "$BASE" 2>/dev/null || true; fi
if [ -d "$BASE" ]; then SPAZIO_DEST="$BASE"; else SPAZIO_DEST="$(dirname "$BASE")"; fi
[ -d "$SPAZIO_DEST" ] || SPAZIO_DEST="$HOME"
SPAZIO_KB="$(df -k "$SPAZIO_DEST" | awk 'NR==2 {print $4}')"
if [ "${SPAZIO_KB:-0}" -ge 10485760 ]; then
  esito PASS "Spazio disco (destinazione collaudo)" "$((SPAZIO_KB / 1024 / 1024)) Gi liberi su $SPAZIO_DEST"
else
  esito FAIL "Spazio disco" "$((SPAZIO_KB / 1024 / 1024)) Gi liberi — servono almeno 10 Gi (liberare prima del collaudo)"
  chiudi 1
fi

[ -n "$ZIP" ] || {
  for candidato in "$HOME/Downloads/KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2_HOTFIX1.zip" "$HOME/Desktop/KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2_HOTFIX1.zip"; do
    [ -f "$candidato" ] && ZIP="$candidato" && break
  done
}
[ -n "$ZIP" ] || ZIP="$HOME/Downloads/KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2_HOTFIX1.zip"
if [ -f "$ZIP" ]; then
  esito PASS "Pacchetto" "$ZIP · $(wc -c <"$ZIP" | tr -d ' ') byte"
else
  esito FAIL "Pacchetto" "non trovato: $ZIP (scaricare dal Drive e riprovare)"
  chiudi 1
fi
command -v unzip >/dev/null 2>&1 || { esito FAIL "unzip" "non disponibile"; chiudi 1; }
command -v shasum >/dev/null 2>&1 || { esito FAIL "shasum" "non disponibile"; chiudi 1; }

if [ "$SOLO_PREREQUISITI" = "1" ]; then
  titolo "Solo prerequisiti — interrompo qui"
  chiudi 0
fi

titolo "Fase 1 — Sessione di collaudo (isolata)"
SESSA="$("$PY12" "$QUI/sessione_collaudo_3753.py" --crea --base "$BASE" --json  \
    | "$PY12" -c 'import json,sys; print(json.load(sys.stdin)["sessione"])')"
if [ -d "$SESSA" ]; then
  esito PASS "Sessione" "$SESSA"
else
  esito FAIL "Sessione" "non creata"
  chiudi 1
fi
LOGROOT="$SESSA/log"; EVID="$SESSA/evidenze"
# C02 — registra i binari FFmpeg/FFprobe VERIFICATI nella sessione di evidenze
# (i PASS della FASE0 esportano KORA_FFMPEG/KORA_FFPROBE a tutte le macrofasi)
{
  printf 'ffmpeg %s\n' "${KORA_FFMPEG:-n/d}"
  printf 'ffprobe %s\n' "${KORA_FFPROBE:-n/d}"
  printf 'ffmpeg_sha256 %s\n' "$(sha_locale "${KORA_FFMPEG:-/nonexistent}")"
  printf 'ffprobe_sha256 %s\n' "$(sha_locale "${KORA_FFPROBE:-/nonexistent}")"
  printf 'versione_ffmpeg %s\n' "${FFV:-n/d}"
  printf 'versione_ffprobe %s\n' "${FPV:-n/d}"
} >"$EVID/FFMPEG_VERIFICATO.txt" 2>/dev/null || true
mkdir -p "$LOGROOT" "$EVID"
# porta locale libera: senza --porta esplicito il collaudo non ne fissa nessuna
# e sceglie una porta libera, dichiarata nelle evidenze
if [ "$PORTA_ESPLICITA" = "0" ]; then
  PORTA="$("$PY12" - <<'ADATTA'
import socket
s = socket.socket()
s.bind(("127.0.0.1", 0))
print(s.getsockname()[1])
s.close()
ADATTA
)"
  esito PASS "Porta locale libera" "$PORTA (scelta automaticamente: nessuna porta imposta)"
fi
printf '%s\n' "$PORTA" >"$EVID/PORTA.txt"

titolo "Fase 1b — Integrità del pacchetto (prima di tutto)"
nano_zip_comprovato "$ZIP" "$EVID/ZIP_SHA256.txt"
if [ -f "$ZIP.sha256" ]; then
  ( cd "$(dirname "$ZIP")" && shasum -a 256 -c "$(basename "$ZIP.sha256")" >"$EVID/ZIP_VERIFICA_ESTERNA.txt" 2>&1 )  \
    && esito PASS "SHA-256 esterno" "$ZIP.sha256 verificato"  \
    || { esito FAIL "SHA-256 esterno" "il .sha256 non corrisponde"; chiudi 1; }
else
  esito WARN "SHA-256 esterno" ".sha256 companion non trovato (procedo con la verifica interna)"
fi
if "$PY12" "$QUI/verifica_pacchetto.py" --zip "$ZIP" --out "$EVID/verifica_pacchetto.json" >"$LOGROOT/verifica_pacchetto.log" 2>&1; then
  esito PASS "Pacchetto interno" "manifest + SHA256SUMS coerenti (verifica_pacchetto.py)"
else
  esito FAIL "Pacchetto interno" "verifica fallita: $LOGROOT/verifica_pacchetto.log"
  chiudi 1
fi

titolo "Fase 1c — Installazione operativa: identificazione e sigillo"
if [ -d "$CARTELLA" ] && [ -d "$CARTELLA/kora_studio" ]; then
  esito PASS "Installazione operativa" "$CARTELLA"
else
  esito FAIL "Installazione operativa" "$CARTELLA non contiene kora_studio — indicato dalla variabile --cartella"
  chiudi 1
fi
VER_BASE="$(cat "$CARTELLA/VERSIONE" 2>/dev/null | tr -d '[:space:]')"
if [ "$VER_BASE" = "3.7.5.2" ]; then
  esito PASS "Baseline" "VERSIONE 3.7.5.2"
else
  esito FAIL "Baseline" "VERSIONE «${VER_BASE:-assente}» — attesa 3.7.5.2 (il collaudo non installa sulla baseline)"
  chiudi 1
fi
N_FILE="$(manifesto_albero "$CARTELLA" "$EVID/ORIGINE_SHA256_TREE.txt")"
esito PASS "Sigillo dell'installazione operativa" "$N_FILE file improntati · $EVID/ORIGINE_SHA256_TREE.txt"
FIRMA_ATTESA="d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2"
FIRMA_MP3="$(find "$CARTELLA/kora_data/brand/sonic_signature" -type f -name '*.mp3' 2>/dev/null | head -1)"
if [ -n "$FIRMA_MP3" ]; then
  FIRMA_SHA="$(shasum -a 256 "$FIRMA_MP3" | awk '{print $1}')"
  if [ "$FIRMA_SHA" = "$FIRMA_ATTESA" ]; then
    esito PASS "Firma sonora istituzionale" "SHA-256 d7d6ebae…52b2 identico"
  else
    esito FAIL "Firma sonora istituzionale" "SHA-256 DIVERSO: $FIRMA_SHA — non procedere"
    chiudi 1
  fi
else
  esito WARN "Firma sonora istituzionale" "asset non trovato in $CARTELLA/kora_data/brand/sonic_signature — la copia lo erediterà e verrà verificata lì"
fi
DB_ORIG="$CARTELLA/kora_data/kora_studio.db"
[ -f "$DB_ORIG" ] && esito PASS "Database originale" "$DB_ORIG · $(shasum -a 256 "$DB_ORIG" | cut -c1-16)…" || esito WARN "Database originale" "assente"

if [ -z "$LOGO" ]; then
  for candidato in "$QUI/fixtures/LOGO KORA.PNG" "$RADICE/../assets/kora/logo/LOGO KORA.PNG" "$(git -C "$RADICE" rev-parse --show-toplevel 2>/dev/null)/assets/kora/logo/LOGO KORA.PNG"; do
    [ -n "$candidato" ] && [ -f "$candidato" ] && LOGO="$candidato" && break
  done
fi
[ -n "$LOGO" ] && esito PASS "Logo di riferimento" "$LOGO" || esito WARN "Logo di riferimento" "non trovato: la macrofase 4 lo dichiarerà"

titolo "Fase 2 — Copia isolata, percorsi riallocati, rete e credenziali escluse"
bash "$QUI/collaudo_isolamento_3753.sh" --macro 1 --sessione "$SESSA"  \
    --installazione "$CARTELLA" --zip "$ZIP" --porta "$PORTA" --progetto "$PROGETTO"  \
    ${LOGO:+--logo "$LOGO"} >"$LOGROOT/macro1.log" 2>&1
COD1=$?
sed 's/\x1b\[[0-9;]*m//g' "$SESSA/evidenze/macrofase_1.json" 2>/dev/null >/dev/null || true
if [ "$COD1" -eq 0 ]; then
  segna_fase 1
  esito PASS "Macrofase 1 (copia isolata)" "porta $PORTA · vedi $LOGROOT/macro1.log"
else
  segna_fase 1
  esito FAIL "Macrofase 1 (copia isolata)" "exit $COD1 · $LOGROOT/macro1.log"
  chiudi 1
fi
CO_PIA="$("$PY12" -c 'import json,sys; print(json.load(open(sys.argv[1])).get("copia",""))' "$SESSA/sessione.json")"

titolo "Fase 2b — Rete di fatto chiusa (sonde sandbox-exec, solo macOS)"
RETE_OUT="$EVID/rete_chiusa.json"
"$PY12" "$QUI/rete_chiusa_3753.py" --installazione "$CO_PIA" --sonde  \
    --python "$CO_PIA/.venv/bin/python" --out "$RETE_OUT" >"$LOGROOT/rete_chiusa.log" 2>&1
COD_RETE=$?
case "$COD_RETE" in
  0) esito PASS "Rete di fatto chiusa" "la sonda sandbox non ha raggiunto il controllo locale · $RETE_OUT" ;;
  2) esito NOT_TESTED "Rete di fatto chiusa" "sonde non eseguibili (non macOS, solo interprete di sistema o controllo non riuscito) · $RETE_OUT — le altre fasi dichiareranno NOT_TESTED, mai PASS per rete" ;;
  *) esito FAIL "Rete di fatto chiusa" "exit $COD_RETE · $LOGROOT/rete_chiusa.log — fermarsi: la copia non si installa in un ambiente con rete raggiungibile"; chiudi 1 ;;
esac

titolo "Fase 3 — Installazione SOLO sulla copia (--no-avvio, porta $PORTA)"
bash "$QUI/collaudo_isolamento_3753.sh" --macro 2 --sessione "$SESSA"  \
    ${ZIP:+--zip "$ZIP"} --porta "$PORTA" >"$LOGROOT/macro2.log" 2>&1
COD2=$?
if [ "$COD2" -eq 0 ]; then
  segna_fase 2
  esito PASS "Macrofase 2 (installazione sulla copia)" "exit $COD2 · $LOGROOT/macro2.log"
else
  esito FAIL "Macrofase 2 (installazione sulla copia)" "exit $COD2 · $LOGROOT/macro2.log"
  segna_fase 2  # macrofase raggiunta, esito FAIL: le successive si registrano NOT_TESTED
  chiudi 1
fi

titolo "Fase 4 — Suite completa di release sulla copia"
bash "$QUI/collaudo_isolamento_3753.sh" --macro 3 --sessione "$SESSA"  \
    --suite tests/kora_studio >"$LOGROOT/macro3.log" 2>&1
COD3=$?
if [ "$COD3" -eq 0 ]; then
  segna_fase 3
  esito PASS "Macrofase 3 (suite tests/kora_studio)" "$(tail -1 "$LOGROOT/macro3.log" | tr -d '\033' | sed 's/\[[0-9;]*m//g' | cut -c1-140)"
else
  esito FAIL "Macrofase 3 (suite)" "exit $COD3 · $LOGROOT/macro3.log — nessuna correzione di asserzioni è ammessa in collaudo"
  segna_fase 3
  chiudi 1
fi

titolo "Fase 5 — Render VERO del duplicato del progetto di riferimento"
bash "$QUI/collaudo_isolamento_3753.sh" --macro 4 --sessione "$SESSA"  \
    --progetto "$PROGETTO" ${LOGO:+--logo "$LOGO"} >"$LOGROOT/macro4.log" 2>&1
COD4=$?
if [ "$COD4" -eq 0 ]; then
  segna_fase 4
  esito PASS "Macrofase 4 (render reale: duplicazione + pipeline + QC)" "$SESSA/evidenze/render_reale.json"
else
  esito FAIL "Macrofase 4 (render reale)" "exit $COD4 · $LOGROOT/macro4.log"
  segna_fase 4
  chiudi 1
fi

titolo "Fase 5b — Analisi indipendente e firma istituzionale nel mix"
bash "$QUI/collaudo_isolamento_3753.sh" --macro 7 --sessione "$SESSA"  \
    --progetto "$PROGETTO" >"$LOGROOT/macro7.log" 2>&1
COD7=$?
NT7="$("$PY12" -c 'import json,sys
try:
    d = json.load(open(sys.argv[1], encoding="utf-8"))
    print(d.get("conteggi", {}).get("NOT_TESTED", 0))
except Exception:
    print(-1)' "$SESSA/evidenze/analisi_stadi.json" 2>/dev/null || echo -1)"
if [ "$COD7" -eq 0 ]; then
  segna_fase 7
  if [ "$NT7" != "0" ] && [ "$NT7" != "-1" ]; then
    esito NOT_TESTED "Macrofase 7 non conclusiva ($NT7 voci NOT_TESTED)" "$SESSA/evidenze/analisi_stadi.json — le voci restanti non diventano PASS"
  else
    esito PASS "Macrofase 7 (analisi stadi + firma)" "$SESSA/evidenze/analisi_stadi.json"
  fi
else
  esito FAIL "Macrofase 7 (analisi/firma)" "exit $COD7 · $LOGROOT/macro7.log"
  segna_fase 7
  chiudi 1
fi

NUVO_ID="$("$PY12" -c 'import json,sys
try: print(json.load(open(sys.argv[1])).get("contesto", {}).get("copia", ""))
except Exception: print("")' "$SESSA/evidenze/render_reale.json" 2>/dev/null)"
MP4="$CO_PIA/kora_data/projects/$NUVO_ID/${NUVO_ID}_preview.mp4"

titolo "Fase 5c — Export del pacchetto Reel dalla copia"
if [ -n "$NUVO_ID" ] && [ -f "$MP4" ]; then
  mkdir -p "$EVID/export"
  KORA_DATA_DIR="$CO_PIA/kora_data" KORA_DB_PATH="$CO_PIA/kora_data/kora_studio.db" HOME="$SESSA/home"  \
  "$CO_PIA/.venv/bin/python" - "$CO_PIA" "$NUVO_ID" "$EVID/export" "$EVID/export_bundle.json" <<'ADATTA' >"$LOGROOT/export.log" 2>&1
import json, sys
from pathlib import Path
radice, pid, dest, fuori = Path(sys.argv[1]), sys.argv[2], sys.argv[3], Path(sys.argv[4])
sys.path.insert(0, str(radice))
from kora_studio.agents.director import KoraDirector
from kora_studio.db.database import Database
import kora_studio.config as config
d = KoraDirector(db=Database(config.DB_PATH))
risultato = d.export_project_bundle(pid, str(dest), archive=False)
fuori.write_text(json.dumps(risultato, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
print("export:", risultato.get("target") or risultato.get("cartella") or "fatto")
ADATTA
  COD_EXP=$?
  MP4_EXPORT="$(find "$EVID/export" -type f -iname '*.mp4' 2>/dev/null | head -1)"
  if [ "$COD_EXP" -eq 0 ] && [ -n "$MP4_EXPORT" ]; then
    esito PASS "Export del pacchetto Reel" "$MP4_EXPORT"
  else
    esito FAIL "Export del pacchetto Reel" "vedi $LOGROOT/export.log"
    chiudi 1
  fi
  # manifest e revisioni del duplicato
  "$PY12" - "$CO_PIA/kora_data/kora_studio.db" "$NUVO_ID" "$EVID/revisions.json" <<'ADATTA'
import json, sqlite3, sys
db, pid, fuori = sys.argv[1:4]
con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
try:
    righe = con.execute(
        "SELECT id, project_id, version FROM project_versions WHERE project_id = ? ORDER BY version",
        (pid,),
    ).fetchall()
except sqlite3.OperationalError as e:
    righe = []
    err = str(e)
else:
    err = ""
dati = {"progetto": pid, "revisioni": [{"id": r[0], "progetto": r[1], "versione": r[2]} for r in righe],
        "errore": err}
open(fuori, "w", encoding="utf-8").write(json.dumps(dati, ensure_ascii=False, indent=2) + "\n")
print(f"revisioni registrate per il duplicato: {len(righe)}")
ADATTA
  man="$(ls "$CO_PIA/kora_data/projects/$NUVO_ID"/manifest_core.json "$CO_PIA/kora_data/exports/$NUVO_ID"/manifest_core.json 2>/dev/null | head -1)"
  [ -n "$man" ] && esito PASS "Manifest del duplicato" "$man" || esito WARN "Manifest del duplicato" "manifest_core.json non individuato sulla copia"
else
  esito FAIL "Export" "mp4 del duplicato non trovato ($NUVO_ID)"
  chiudi 1
fi

titolo "Fase 6 — Rollback nell'ambiente isolato (una volta sola)"
BACK_LIST="$("$PY12" "$QUI/sessione_collaudo_3753.py" --sessione "$SESSA" --elenca 2>/dev/null)"
BACK_CHOICE="$(printf '%s\n' "$BACK_LIST" | sed '/^$/d' | LC_ALL=C sort -r | head -1)"
if [ -n "$BACK_CHOICE" ] && [ -d "$BACK_CHOICE" ]; then
  esito PASS "Backup della sessione scelto" "$(basename "$BACK_CHOICE") (l'unico sotto il controllo della sessione)"
  bash "$QUI/collaudo_isolamento_3753.sh" --macro 5 --sessione "$SESSA"  \
      --backup "$BACK_CHOICE" --zip "$ZIP" >"$LOGROOT/macro5.log" 2>&1
  COD5=$?
  if [ "$COD5" -eq 0 ]; then
    segna_fase 5
  esito PASS "Macrofase 5 (rollback verificato)" "exit $COD5 · $LOGROOT/macro5.log"
  else
    esito FAIL "Macrofase 5 (rollback)" "exit $COD5 · $LOGROOT/macro5.log"
    segna_fase 5
    chiudi 1
  fi
else
  esito FAIL "Rollback" "nessun backup registrato nella sessione — l'installer avrebbe dovuto crearne uno"
  chiudi 1
fi

titolo "Fase 6b — Evidenze e integrità dell'installazione operativa"
bash "$QUI/collaudo_isolamento_3753.sh" --macro 6 --sessione "$SESSA"  \
    >"$LOGROOT/macro6.log" 2>&1
COD6=$?
if [ "$COD6" -eq 0 ]; then
  segna_fase 6
  esito PASS "Macrofase 6 (evidenze)" "$LOGROOT/macro6.log"
else
  esito FAIL "Macrofase 6 (evidenze)" "exit $COD6 · $LOGROOT/macro6.log"
  segna_fase 6
  chiudi 1
fi
N_FILE_FINE="$(manifesto_albero "$CARTELLA" "$EVID/ORIGINE_SHA256_TREE_FINALE.txt")"
if diff -q "$EVID/ORIGINE_SHA256_TREE.txt" "$EVID/ORIGINE_SHA256_TREE_FINALE.txt" >/dev/null 2>&1; then
  esito PASS "Installazione operativa intatta" "$N_FILE_FINE file confrontati, identici prima e dopo il collaudo"
else
  esito FAIL "Installazione operativa modificata" "il sigillo iniziale e quello finale differiscono — $EVID/ORIGINE_SHA256_TREE_FINALE.txt"
  chiudi 1
fi

NUOVO_FIRMA="$(shasum -a 256 "$FIRMA_MP3" 2>/dev/null | awk '{print $1}')"
[ -n "$FIRMA_MP3" ] && { [ "$NUOVO_FIRMA" = "$FIRMA_ATTESA" ] && esito PASS "Firma sonora ancora intatta" "SHA-256 identico" || { esito FAIL "Firma sonora cambiata" "$NUOVO_FIRMA"; chiudi 1; }; }

titolo "Fase 7 — INDICE delle evidenze"
{
  printf '# Collaudo KORA Studio 3.7.5.3 — evidenze\n\n'
  printf -- '- Sessione: `%s`\n- Pacchetto: `%s`\n- SHA-256 pacchetto: `%s`\n- Installazione operativa (non toccata): `%s`\n- Baseline: 3.7.5.2 · Porta copia: %s · Progetto duplicato: `%s`\n\n'  \
    "$SESSA" "$ZIP" "$(awk '{print $1}' "$EVID/ZIP_SHA256.txt")" "$CARTELLA" "$PORTA" "${NUVO_ID:-n/d}"
  printf '| fase | log |\n|---|---|\n'
  for f in verifica_pacchetto macro1 macro2 macro3 macro4 macro5 macro6 macro7 export; do
    [ -f "$LOGROOT/$f.log" ] && printf '| %s | log/%s.log |\n' "$f" "$f"
  done
  printf '\nRapporti JSON:\n'
  for f in ZIP_SHA256.txt verifica_pacchetto.json render_reale.json analisi_stadi.json \
           revisions.json export_bundle.json firma_diagnostica.json rete_chiusa.json FFMPEG_VERIFICATO.txt; do
    [ -f "$EVID/$f" ] && printf -- '- presente: %s\n' "$f"
  done
  mancanti=""
  for f in render_reale.json analisi_stadi.json revisions.json export_bundle.json; do
    [ -f "$EVID/$f" ] || mancanti="$mancanti $f"
  done
  [ -n "$mancanti" ] && printf -- '- **mancanti**:%s\n' "$mancanti"
} >"$EVID/INDICE.md"
if grep -q 'mancanti' "$EVID/INDICE.md"; then
  esito FAIL "Indice delle evidenze incompleto" "mancano artefatti attesi nella sessione: $EVID/INDICE.md — la corsa completa non è consegnabile"
  chiudi 1
fi
esito PASS "Indice delle evidenze" "$EVID/INDICE.md"

printf '\n\033[1mCollaudo Mac Intel completato: tutte le fasi sono PASS.\033[0m\n'
printf 'La copia isolata resta in: %s\n' "$SESSA/copia/installazione"
printf 'Le evidenze restano in:    %s\n' "$EVID"
printf '\nApro ora il Reel del duplicato per l'\''approvazione audiovisiva del Product Owner.\n'
printf 'Nessun PASS audiovisivo è dichiarato da questo comando: lo dichiara solo il PO.\n'
printf 'L'\''installazione operativa NON è stata toccata (sigillo verificato).\n\n'
if [ "$(uname -s)" = "Darwin" ] && [ -f "$MP4" ]; then
  open "$MP4" 2>/dev/null || printf 'apri manualmente: %s\n' "$MP4"
else
  [ -f "$MP4" ] && printf 'Reel duplicato: %s\n' "$MP4" || printf 'Reel duplicato non trovato: vedi render_reale.json\n'
fi
chiudi 0
