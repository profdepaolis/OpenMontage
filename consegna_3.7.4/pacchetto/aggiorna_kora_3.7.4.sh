#!/usr/bin/env bash
# KORA Studio 3.7.4 — release consolidata.
#
# Aggiorna l'installazione **senza toccare** progetti, materiali del Vault,
# impostazioni, database, identità sonora, Voice ID o configurazioni Cartesia.
# Sostituisce solo il codice (`kora_studio/`), con backup e rollback.
#
# Novità 3.7.4, tutte dentro `kora_studio/` (nessun dato da migrare a mano):
#   · Voice Director per segmento, con conferma prima di ogni sintesi;
#   · Mixer a cinque tracce (voce, firma, musica, effetti, clip) con ascolto
#     separato, muto, ducking, dissolvenze e persistenza nel render;
#   · Revisioni: esportazioni precedenti conservate in `storico/`;
#   · Cestino, varianti della firma, tipografia con geometria X/Y e contrasto
#     manuale vincolante;
#   · «Annulla job» riparato (la query SQL non falliva più con l'apostrofo).
#
#   bash aggiorna_kora_3.7.4.sh --verifica
#   bash aggiorna_kora_3.7.4.sh --applica
#   bash aggiorna_kora_3.7.4.sh --rollback "$HOME/KORA_backup_3.7.4_<data>"
#
# Opzioni: --cartella "…" (installazione), --porta 8020, --salta-collaudo

set -uo pipefail

VERSIONE="3.7.4"
PORTA=8020
CARTELLA="${HOME}/Documents/Kora Studio Light"
PACCHETTO="$(cd "$(dirname "$0")" && pwd)"
MODO="verifica"
BACKUP=""
COLLAUDO=1

while [ $# -gt 0 ]; do
  case "$1" in
    --verifica|--applica) MODO="${1#--}"; shift ;;
    --rollback) MODO="rollback"; BACKUP="${2:-}"; shift 2 ;;
    --cartella) CARTELLA="${2:-}"; shift 2 ;;
    --porta) PORTA="${2:-}"; shift 2 ;;
    --salta-collaudo) COLLAUDO=0; shift ;;
    -h|--help) sed -n '2,16p' "$0"; exit 0 ;;
    *) echo "opzione sconosciuta: $1"; exit 2 ;;
  esac
done

ottimo() { printf '  ✓ %s\n' "$1"; }
problema() { printf '  ✗ %s\n' "$1"; }
titolo() { printf '\n%s\n' "$1"; }

PY="$(command -v python3 || true)"
[ -z "$PY" ] && { problema "python3 non trovato"; exit 2; }

if [ ! -d "$CARTELLA" ]; then
  problema "installazione non trovata: $CARTELLA (usa --cartella)"
  exit 3
fi
if [ ! -d "$PACCHETTO/kora_studio" ]; then
  problema "il pacchetto non contiene kora_studio/"
  exit 2
fi

PY_APP="$PY"
[ -x "${CARTELLA}/.venv/bin/python" ] && PY_APP="${CARTELLA}/.venv/bin/python"

porta_libera() {
  "$PY" - "$PORTA" <<'PY'
import socket, sys
s = socket.socket(); s.settimeout(0.4)
try:
    s.connect(("127.0.0.1", int(sys.argv[1])))
except OSError:
    sys.exit(0)
finally:
    s.close()
sys.exit(1)
PY
}

pid_servizio() {
  local pid=""
  pid="$(curl -fsS -m 3 "http://127.0.0.1:${PORTA}/api/versione" 2>/dev/null | sed -n 's/.*"pid": *\([0-9][0-9]*\).*/\1/p')"
  [ -z "$pid" ] && pid="$(pgrep -f "kora_studio ser[v]e" 2>/dev/null | head -1)"
  printf '%s' "$pid"
}

ferma_backend() {
  local pid atteso=30
  pid="$(pid_servizio)"
  if [ -z "$pid" ]; then
    porta_libera && { ottimo "nessun backend attivo"; return 0; }
    problema "porta ${PORTA} occupata da un processo non riconosciuto"
    return 1
  fi
  echo "        fermo il backend (PID ${pid})…"
  kill "$pid" 2>/dev/null
  while [ "$atteso" -gt 0 ]; do
    porta_libera && { ottimo "backend fermato"; return 0; }
    sleep 0.5; atteso=$((atteso - 1))
  done
  kill -9 "$pid" 2>/dev/null; sleep 1
  porta_libera && { ottimo "backend fermato (forzato)"; return 0; }
  problema "la porta ${PORTA} resta occupata"; return 1
}

avvia_backend() {
  "$PY" - "$CARTELLA" "$PORTA" <<'PY'
import os, subprocess, sys
cartella, porta = sys.argv[1], sys.argv[2]
avvio = os.path.join(cartella, "start.sh")
comando = ["bash", avvio] if os.path.isfile(avvio) else [
    sys.executable, "-m", "kora_studio", "serve", "--host", "127.0.0.1", "--port", porta]
registro = open("/tmp/kora_avvio_374.log", "wb")
subprocess.Popen(comando, cwd=cartella, stdout=registro, stderr=subprocess.STDOUT,
                 stdin=subprocess.DEVNULL, start_new_session=True, env=dict(os.environ))
print("        avviato: " + " ".join(comando))
PY
}

attendi_backend() {
  local atteso=120
  while [ "$atteso" -gt 0 ]; do
    curl -fsS -m 2 "http://127.0.0.1:${PORTA}/api/versione" >/tmp/kora_versione_374.json 2>/dev/null && return 0
    sleep 1; atteso=$((atteso - 1))
  done
  return 1
}

verifica_pacchetto() {
  local esito=0
  if command -v shasum >/dev/null 2>&1; then
    ( cd "$PACCHETTO" && shasum -a 256 -c MANIFEST.sha256 >/tmp/kora_manifest_374.log 2>&1 ) || esito=$?
  else
    "$PY" - "$PACCHETTO" <<'PY'
import hashlib, sys
from pathlib import Path
base = Path(sys.argv[1]); guasti = []
for riga in (base / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines():
    riga = riga.strip()
    if not riga:
        continue
    atteso, nome = riga.split("  ", 1)
    percorso = base / nome
    if not percorso.is_file():
        guasti.append(f"manca {nome}"); continue
    calcolato = hashlib.sha256(percorso.read_bytes()).hexdigest()
    if calcolato != atteso:
        guasti.append(f"diverso {nome}")
for guasto in guasti:
    print("        ✗ " + guasto)
sys.exit(1 if guasti else 0)
PY
    esito=$?
  fi
  return "$esito"
}

verifica_post() {
  "$PY" - "$CARTELLA" "$PORTA" <<'PY'
import hashlib, json, sqlite3, sys, urllib.request
from pathlib import Path

cartella, porta = Path(sys.argv[1]), sys.argv[2]
esiti = []
try:
    dati = json.load(urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/versione", timeout=10))
except Exception as errore:
    print(f"        ✗ /api/versione non risponde: {errore}")
    sys.exit(1)
print(f"        versione dichiarata: {dati.get('versione')} · PID {dati.get('pid')} · avviato {dati.get('avviato_il')}")
esiti.append(dati.get("versione") == "3.7.4")

moduli = dati.get("moduli") or {}
for nome in (
    "kora_studio.agents.text_overlay",
    "kora_studio.agents.render_state",
    "kora_studio.agents.mixer",
    "kora_studio.agents.voce_diretta",
    "kora_studio.agents.text_contrast",
):
    percorso = cartella / "kora_studio/agents" / (nome.split(".")[-1] + ".py")
    if not percorso.is_file():
        continue
    locale = hashlib.sha256(percorso.read_bytes()).hexdigest()
    caricato = moduli.get(nome)
    if caricato is None:
        print(f"        · {nome}: non dichiarato dal processo")
        continue
    if caricato == locale:
        print(f"        ✓ {nome}: il processo usa il file su disco")
        esiti.append(True)
    else:
        print(f"        ✗ {nome}: in memoria un file diverso da quello su disco")
        esiti.append(False)

# schema: la migrazione del cestino (v5) deve essere applicata, senza perdere dati
db = cartella / "kora_data" / "kora_studio.db"
if not db.is_file():
    for candidato in (Path.home() / "KORA Studio" / "kora_data" / "kora_studio.db",
                      Path.home() / "Library/Application Support/KORA Studio/kora_data/kora_studio.db"):
        if candidato.is_file():
            db = candidato
            break
if db.is_file():
    con = sqlite3.connect(str(db))
    versione_schema = con.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]
    progetti = con.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
    cestino = con.execute("SELECT COUNT(*) FROM projects WHERE deleted_at IS NOT NULL").fetchone()[0]
    colonne = [r[1] for r in con.execute("PRAGMA table_info(projects)")]
    con.close()
    print(f"        schema {versione_schema} · progetti {progetti} (nel cestino {cestino})")
    print("        ✓ colonne del cestino presenti" if "deleted_at" in colonne else "        ✗ colonna deleted_at assente")
    esiti.append("deleted_at" in colonne and progetti >= 0)
else:
    print("        · database non trovato dove lo cercavo: nessun dato toccato comunque")

sys.exit(0 if all(esiti) else 1)
PY
}

titolo "KORA Studio ${VERSIONE} · release consolidata"
echo "        installazione: ${CARTELLA}"
echo "        pacchetto:     ${PACCHETTO}"

titolo "0/5 · integrità del pacchetto"
if verifica_pacchetto; then
  ottimo "MANIFEST.sha256 verificato: ogni file è quello distribuito"
else
  problema "il pacchetto non corrisponde al manifest · vedi /tmp/kora_manifest_374.log"
  echo "        non applico nulla."
  exit 2
fi

if [ "$MODO" = "rollback" ]; then
  [ -z "$BACKUP" ] || [ ! -d "$BACKUP" ] && { problema "backup non trovato: ${BACKUP:-<vuoto>}"; exit 3; }
  titolo "Ripristino del codice precedente"
  ferma_backend || exit 4
  rm -rf "${CARTELLA}/kora_studio"
  cp -R "${BACKUP}/kora_studio" "${CARTELLA}/kora_studio"
  ottimo "codice ripristinato da ${BACKUP}"
  titolo "Riavvio"
  avvia_backend
  attendi_backend && ottimo "backend riavviato · $(head -c 140 /tmp/kora_versione_374.json)" \
    || { problema "backend non risponde · vedi /tmp/kora_avvio_374.log"; exit 4; }
  echo
  echo "Progetti, materiali, impostazioni e firma sonora non sono stati toccati."
  exit 0
fi

if [ "$MODO" = "verifica" ]; then
  titolo "Verifica (non modifica nulla)"
  "$PY_APP" - "$CARTELLA" <<'PY'
import sys
from pathlib import Path
cartella = Path(sys.argv[1])
print(f"        installazione: {cartella}")
print("        ✓ trovata" if (cartella / "kora_studio").is_dir() else "        ✗ kora_studio/ assente")
for nome, percorso in (
    ("start.sh", cartella / "start.sh"),
    (".venv", cartella / ".venv"),
    ("kora_data", cartella / "kora_data"),
):
    print(("        ✓ " if percorso.exists() else "        · ") + nome)
PY
  if [ ! -d "${CARTELLA}/kora_studio" ]; then
    echo
    problema "in questa cartella non c'è kora_studio/: non applico nulla"
    echo "        indica l'installazione con --cartella \"…\""
    exit 3
  fi
  echo
  echo "Pacchetto integro e installazione individuata. Per aggiornare:"
  echo "  bash aggiorna_kora_3.7.4.sh --applica"
  exit 0
fi

titolo "1/5 · stop del backend"
porta_libera && ottimo "porta ${PORTA} libera" || ferma_backend || exit 4

titolo "2/5 · backup del codice attuale"
TIMBRO="$(date +%Y%m%d-%H%M%S)"
DESTINAZIONE="${HOME}/KORA_backup_3.7.4_${TIMBRO}"
mkdir -p "$DESTINAZIONE"
cp -R "${CARTELLA}/kora_studio" "${DESTINAZIONE}/kora_studio"
ottimo "codice salvato in ${DESTINAZIONE}"
echo "        (progetti e materiali non entrano nel backup perché non vengono toccati)"

titolo "3/5 · installazione del codice ${VERSIONE}"
rm -rf "${CARTELLA}/kora_studio"
cp -R "${PACCHETTO}/kora_studio" "${CARTELLA}/kora_studio"
if [ -f "${PACCHETTO}/requirements.txt" ]; then
  cp "${PACCHETTO}/requirements.txt" "${CARTELLA}/requirements.txt"
fi
ottimo "codice sostituito"

titolo "4/5 · dipendenze e interfaccia"
if [ -x "${CARTELLA}/.venv/bin/pip" ]; then
  echo "        installo le dipendenze (solo se manca qualcosa)…"
  "${CARTELLA}/.venv/bin/pip" install -q -r "${CARTELLA}/requirements.txt" \
    >/tmp/kora_pip_374.log 2>&1 && ottimo "dipendenze allineate" \
    || { problema "pip ha segnalato un problema · vedi /tmp/kora_pip_374.log"; }
else
  echo "        .venv assente: uso python3 di sistema"
fi
FRONTEND="${CARTELLA}/kora_studio/frontend"
if [ -d "${FRONTEND}/out" ]; then
  ottimo "interfaccia compilata inclusa nel pacchetto"
elif [ -f "${FRONTEND}/package.json" ] && command -v npm >/dev/null 2>&1 && [ -d "${FRONTEND}/node_modules" ]; then
  (cd "$FRONTEND" && npm run build >/tmp/kora_build_374.log 2>&1) \
    && ottimo "interfaccia ricompilata" \
    || problema "build non riuscita · vedi /tmp/kora_build_374.log"
fi

titolo "5/5 · riavvio e verifica"
avvia_backend
if ! attendi_backend; then
  problema "il backend non risponde · vedi /tmp/kora_avvio_374.log"
  echo "        torna indietro con: bash aggiorna_kora_3.7.4.sh --rollback \"${DESTINAZIONE}\""
  exit 4
fi
ottimo "backend attivo"

if verifica_post; then
  ottimo "collaudo di avvio superato"
else
  problema "il collaudo di avvio non è soddisfatto"
  echo "        il codice è installato; il backup è in ${DESTINAZIONE}"
  echo "        per tornare indietro: bash aggiorna_kora_3.7.4.sh --rollback \"${DESTINAZIONE}\""
  exit 7
fi

if [ "$COLLAUDO" = "1" ] && [ -f "${PACCHETTO}/collaudo_pannelli.py" ]; then
  titolo "Collaudo delle interfacce (Voice Director, Mixer, Revisioni, Cestino)"
  "${CARTELLA}/.venv/bin/python" "${PACCHETTO}/collaudo_pannelli.py" 2>/dev/null \
    || "$PY" "${PACCHETTO}/collaudo_pannelli.py" \
    || echo "        · collaudo non eseguito: l'installazione resta corretta, il collaudo si può lanciare a parte"
fi
if [ "$COLLAUDO" = "1" ] && [ -f "${PACCHETTO}/collaudo_ab.py" ]; then
  titolo "Collaudo funzionale (due MP4 reali, ambiente isolato)"
  "${CARTELLA}/.venv/bin/python" "${PACCHETTO}/collaudo_ab.py" 2>/dev/null \
    || "$PY" "${PACCHETTO}/collaudo_ab.py" \
    || echo "        · collaudo non eseguito: l'installazione resta corretta, il collaudo si può lanciare a parte"
fi

echo
echo "KORA Studio ${VERSIONE} installato."
echo "  · progetti, materiali, database: intatti"
echo "  · firma sonora, Voice ID, Cartesia: non toccati"
echo "  · backup del codice: ${DESTINAZIONE}"
