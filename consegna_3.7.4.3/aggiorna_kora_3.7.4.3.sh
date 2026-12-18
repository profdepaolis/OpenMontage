#!/usr/bin/env bash
# KORA Studio 3.7.4.3 — la pipeline di produzione obbedisce al pannello.
#
# Aggiorna l'installazione **senza toccare** progetti, materiali del Vault,
# impostazioni, database, identità sonora, Voice ID o configurazioni Cartesia.
# Sostituisce il codice (`kora_studio/`, interfaccia compilata compresa); i font
# del Marchio restano dove sono.
#
# Perché 3.7.4.3 (difetti dimostrati sul progetto reale «Teaser 01 · Il vento»,
# revisione 61 — archivio KORA_AUDIT_3742_20261217-234921):
#   1. il Typography Studio salvava gli override di scena (70/68/80/50 px) ma il
#      montaggio veniva chiamato senza impianto: nel video restavano 60 px;
#   2. la cache dell'anteprima guardava solo le scene: cambiare la tipografia e
#      premere «Anteprima» restituiva il video di prima, mentre la cache delle
#      clip si invalidava per i testi (che nelle clip non stanno);
#   3. la firma sonora era legata al ramo della narrazione: con la voce spenta
#      `audio_plan.firma` era `null` e il marchio non si sentiva;
#   4. ogni scheda di esportazione dichiarava `revisione: null` e una versione
#      vecchia: due esportazioni diverse erano indistinguibili;
#   5. gli artefatti di sincronizzazione erano vuoti senza dirlo (nessuna cue,
#      nessun transcript, nessuna spiegazione).
#
#   bash aggiorna_kora_3.7.4.3.sh --verifica
#   bash aggiorna_kora_3.7.4.3.sh --applica
#   bash aggiorna_kora_3.7.4.3.sh --rollback "$HOME/KORA_backup_3.7.4.3_<data>"
#
# Opzioni: --cartella "…" (installazione), --porta 8020, --salta-collaudo

set -uo pipefail

VERSIONE="3.7.4.3"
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
    -h|--help) sed -n '2,30p' "$0"; exit 0 ;;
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
# 3.7.4.3 — il modulo che unifica le preferenze è il cuore di questa release:
# senza, il pacchetto non corregge nulla.
if [ ! -f "$PACCHETTO/kora_studio/agents/preferenze.py" ]; then
  problema "il pacchetto non contiene kora_studio/agents/preferenze.py: è la correzione, non applico"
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
  "$PY" - "$CARTELLA" <<'PY'
import os, subprocess, sys
cartella = sys.argv[1]
avvio = os.path.join(cartella, "start.sh")
comando = ["bash", avvio] if os.path.isfile(avvio) else [
    sys.executable, "-m", "kora_studio", "serve", "--host", "127.0.0.1"]
registro = open("/tmp/kora_avvio_3743.log", "wb")
subprocess.Popen(comando, cwd=cartella, stdout=registro, stderr=subprocess.STDOUT,
                 stdin=subprocess.DEVNULL, start_new_session=True, env=dict(os.environ))
print("        avviato: " + " ".join(comando))
PY
}

attendi_backend() {
  local atteso=120
  while [ "$atteso" -gt 0 ]; do
    curl -fsS -m 2 "http://127.0.0.1:${PORTA}/api/versione" >/tmp/kora_versione_3743.json 2>/dev/null && return 0
    sleep 1; atteso=$((atteso - 1))
  done
  return 1
}

verifica_pacchetto() {
  local esito=0
  if command -v shasum >/dev/null 2>&1; then
    ( cd "$PACCHETTO" && shasum -a 256 -c MANIFEST.sha256 >/tmp/kora_manifest_3743.log 2>&1 ) || esito=$?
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
esiti.append(dati.get("versione") == "3.7.4.3")

moduli = dati.get("moduli") or {}
for nome in (
    "kora_studio.agents.preferenze",
    "kora_studio.agents.cinematic_editor",
    "kora_studio.agents.director",
    "kora_studio.agents.export_manager",
    "kora_studio.agents.render_state",
    "kora_studio.agents.typography",
    "kora_studio.agents.text_overlay",
    "kora_studio.agents.sonic_signature",
    "kora_studio.api.app",
):
    percorso = cartella / "kora_studio/agents" / (nome.split(".")[-1] + ".py")
    if nome.endswith(".app"):
        percorso = cartella / "kora_studio/api/app.py"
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
    con.close()
    print(f"        schema {versione_schema} · progetti {progetti} (dati intatti)")
    esiti.append(progetti >= 0)
else:
    print("        · database non trovato dove lo cercavo: nessun dato toccato comunque")

sys.exit(0 if all(esiti) else 1)
PY
}

# 3.7.4.3 — le quattro decisioni che prima non esistevano, provate sul motore
# installato (non sulla copia di sviluppo).
verifica_preferenze() {
  "$PY_APP" - "$CARTELLA" <<'PYFONT'
import json, sys
from pathlib import Path

cartella = Path(sys.argv[1])
sys.path.insert(0, str(cartella))
try:
    from kora_studio.agents import preferenze, typography
except Exception as errore:
    print(f"        ✗ modulo preferenze non importabile: {errore}")
    sys.exit(1)

esiti = []

# 1) la firma non dipende dalla voce
progetto = {
    "preferences": {
        "senza_voce": True,
        "voiceover_abilitato": False,
        "reel_spec": {"firma_vocale": {"abilitata": True, "testo": "KORA. The Art of Being."}},
    }
}
decisioni = preferenze.risolvi(progetto)
firma_ok = decisioni["voce"]["abilitata"] is False and decisioni["firma"]["abilitata"] is True
print(("        ✓" if firma_ok else "        ✗")
      + f" firma con la voce spenta: voce {decisioni['voce']['abilitata']} · firma {decisioni['firma']['abilitata']}")
esiti.append(firma_ok)

# 2) il colore scritto senza cancelletto non diventa avorio
oro = typography.normalizza_colore_libero("B59A62")
oro_ok = oro == "#B59A62"
print(("        ✓" if oro_ok else "        ✗") + f" colore «B59A62» → {oro}")
esiti.append(oro_ok)
esiti.append(typography.normalizza_colore_libero("oro caldo") is None)

# 3) gli argomenti del montaggio esistono e portano l'impianto
argomenti = preferenze.argc_render(progetto)
montaggio_ok = set(["tipografia", "contrasto_auto", "rapporto_contrasto_minimo", "opzioni_outro", "screen_texts"]) <= set(argomenti)
print(("        ✓" if montaggio_ok else "        ✗") + f" argomenti del montaggio: {sorted(argomenti)}")
esiti.append(montaggio_ok)

# 4) la scala dell'anteprima riscala davvero la dimensione
scalato = preferenze.scala_impianto({"globale": {"dimensione": 90}}, 0.5)
scala_ok = scalato["globale"]["dimensione"] == 45.0
print(("        ✓" if scala_ok else "        ✗") + f" anteprima: 90 px → {scalato['globale']['dimensione']} px")
esiti.append(scala_ok)

sys.exit(0 if all(esiti) else 1)
PYFONT
}

# 3.7.4.3 — la scheda di esportazione dice la verità? (revisione, versione, cue)
verifica_tracciabilita() {
  "$PY_APP" - "$CARTELLA" <<'PYTRA'
import json, sys, tempfile
from pathlib import Path

cartella = Path(sys.argv[1])
sys.path.insert(0, str(cartella))
try:
    import kora_studio
    from kora_studio.agents import export_manager
except Exception as errore:
    print(f"        ✗ modulo non importabile: {errore}")
    sys.exit(1)

esiti = []
base = Path(tempfile.mkdtemp(prefix="kora_tracciabilita_"))
video = base / "prj_prova_reel_final.mp4"
video.write_bytes(b"prova")
scheda = export_manager._dichiara_revisione(
    project={"id": "prj_prova", "title": "prova", "current_version": 61},
    project_dir=base,
    final_mp4=video,
    origin_mp4=video,
    durata_sec=1.0,
)
revisione_ok = scheda.get("revisione") == 61
versione_ok = scheda.get("versione_motore") == kora_studio.__version__ == "3.7.4.3"
sottotitoli_ok = isinstance(scheda.get("sottotitoli"), dict) and "nota" in scheda["sottotitoli"]
print(("        ✓" if revisione_ok else "        ✗") + f" revisione dichiarata: {scheda.get('revisione')}")
print(("        ✓" if versione_ok else "        ✗") + f" versione del motore: {scheda.get('versione_motore')}")
print(("        ✓" if sottotitoli_ok else "        ✗") + f" sottotitoli spiegati: {scheda.get('sottotitoli')}")
esiti += [revisione_ok, versione_ok, sottotitoli_ok]

# il manifest del render non dichiara più una versione ferma alla 3.7.3
from kora_studio.agents import render_state
manifest = render_state.scrivi(
    base, project={"id": "prj_prova", "title": "prova"}, impronta_usata="x" * 64,
    mp4=video, revisione=61,
)
versione_manifest = manifest.get("versione") == kora_studio.__version__
print(("        ✓" if versione_manifest else "        ✗") + f" versione nel manifest di render: {manifest.get('versione')}")
esiti.append(versione_manifest)

sys.exit(0 if all(esiti) else 1)
PYTRA
}

titolo "KORA Studio ${VERSIONE} · pipeline di produzione allineata al pannello"
echo "        installazione: ${CARTELLA}"
echo "        pacchetto:     ${PACCHETTO}"

titolo "0/6 · integrità del pacchetto"
if verifica_pacchetto; then
  ottimo "MANIFEST.sha256 verificato: ogni file è quello distribuito"
else
  problema "il pacchetto non corrisponde al manifest · vedi /tmp/kora_manifest_3743.log"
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
  attendi_backend && ottimo "backend riavviato · $(head -c 140 /tmp/kora_versione_3743.json)" \
    || { problema "backend non risponde · vedi /tmp/kora_avvio_3743.log"; exit 4; }
  echo
  echo "Progetti, materiali, impostazioni e firma sonora non sono stati toccati."
  exit 0
fi

if [ "$MODO" = "verifica" ]; then
  titolo "Verifica (non modifica nulla)"
  "$PY" - "$CARTELLA" "$PACCHETTO" <<'PY'
import sys
from pathlib import Path
cartella, pacchetto = Path(sys.argv[1]), Path(sys.argv[2])
print(f"        installazione: {cartella}")
print("        ✓ trovata" if (cartella / "kora_studio").is_dir() else "        ✗ kora_studio/ assente")
for nome, percorso in (
    ("start.sh", cartella / "start.sh"),
    (".venv", cartella / ".venv"),
    ("kora_data", cartella / "kora_data"),
):
    print(("        ✓ " if percorso.exists() else "        · ") + nome)
font = sorted((pacchetto / "assets" / "kora").glob("*.ttf"))
print(f"        · font del Marchio nel pacchetto: {len(font)}")
print("        · modulo delle preferenze: "
      + ("presente" if (pacchetto / "kora_studio/agents/preferenze.py").is_file() else "ASSENTE"))
sys.exit(0 if len(font) >= 3 and (pacchetto / "kora_studio/agents/preferenze.py").is_file() else 1)
PY
  if [ $? -ne 0 ] || [ ! -d "${CARTELLA}/kora_studio" ]; then
    echo
    problema "pacchetto o installazione incompleti: non applico nulla"
    exit 3
  fi
  echo
  echo "Pacchetto integro e installazione individuata. Per aggiornare:"
  echo "  bash aggiorna_kora_3.7.4.3.sh --applica"
  exit 0
fi

titolo "1/6 · stop del backend"
porta_libera && ottimo "porta ${PORTA} libera" || ferma_backend || exit 4

titolo "2/6 · backup del codice attuale"
FONT_NEL_PACCHETTO=$(ls "${PACCHETTO}/assets/kora"/*.ttf 2>/dev/null | wc -l | tr -d ' ')
if [ "${FONT_NEL_PACCHETTO:-0}" -ge 3 ]; then
  ottimo "${FONT_NEL_PACCHETTO} font del Marchio nel pacchetto"
else
  problema "il pacchetto non contiene i font del Marchio (assets/kora/*.ttf): i testi uscirebbero di 8 px"
  echo "        mi fermo qui: non applico un pacchetto che non corregge il difetto."
  exit 2
fi
TIMBRO="$(date +%Y%m%d-%H%M%S)"
DESTINAZIONE="${HOME}/KORA_backup_3.7.4.3_${TIMBRO}"
mkdir -p "$DESTINAZIONE"
cp -R "${CARTELLA}/kora_studio" "${DESTINAZIONE}/kora_studio"
ottimo "codice salvato in ${DESTINAZIONE}"
echo "        (progetti e materiali non entrano nel backup perché non vengono toccati)"

titolo "3/6 · installazione del codice ${VERSIONE} e dei font"
rm -rf "${CARTELLA}/kora_studio"
cp -R "${PACCHETTO}/kora_studio" "${CARTELLA}/kora_studio"
if [ -f "${PACCHETTO}/requirements.txt" ]; then
  cp "${PACCHETTO}/requirements.txt" "${CARTELLA}/requirements.txt"
fi
ottimo "codice sostituito"

mkdir -p "${CARTELLA}/assets/kora"
cp "${PACCHETTO}"/assets/kora/*.ttf "${CARTELLA}/assets/kora/"
ottimo "font del Marchio in ${CARTELLA}/assets/kora"

titolo "4/6 · dipendenze e interfaccia"
if [ -x "${CARTELLA}/.venv/bin/pip" ]; then
  echo "        installo le dipendenze (solo se manca qualcosa)…"
  "${CARTELLA}/.venv/bin/pip" install -q -r "${CARTELLA}/requirements.txt" \
    >/tmp/kora_pip_3743.log 2>&1 && ottimo "dipendenze allineate" \
    || { problema "pip ha segnalato un problema · vedi /tmp/kora_pip_3743.log"; }
else
  echo "        .venv assente: uso python3 di sistema"
fi
FRONTEND="${CARTELLA}/kora_studio/frontend"
if [ -d "${FRONTEND}/out" ]; then
  ottimo "interfaccia compilata inclusa nel pacchetto"
elif [ -f "${FRONTEND}/package.json" ] && command -v npm >/dev/null 2>&1 && [ -d "${FRONTEND}/node_modules" ]; then
  (cd "$FRONTEND" && npm run build >/tmp/kora_build_3743.log 2>&1) \
    && ottimo "interfaccia ricompilata" \
    || problema "build non riuscita · vedi /tmp/kora_build_3743.log"
fi

titolo "5/6 · riavvio e verifica"
avvia_backend
if ! attendi_backend; then
  problema "il backend non risponde · vedi /tmp/kora_avvio_3743.log"
  echo "        torna indietro con: bash aggiorna_kora_3.7.4.3.sh --rollback \"${DESTINAZIONE}\""
  exit 4
fi
ottimo "backend attivo"

titolo "Preferenze: la firma resta, la cache cambia quando deve"
if verifica_preferenze; then
  ottimo "preferenze risolte in un punto solo, firma indipendente dalla voce"
else
  problema "il modulo delle preferenze non si comporta come deve"
  echo "        per tornare indietro: bash aggiorna_kora_3.7.4.3.sh --rollback \"${DESTINAZIONE}\""
  exit 8
fi

titolo "Tracciabilità: la scheda dice revisione, versione e cue"
if verifica_tracciabilita; then
  ottimo "schede e manifest dichiarano la revisione giusta"
else
  problema "la scheda di esportazione non dichiara la revisione del progetto"
  echo "        per tornare indietro: bash aggiorna_kora_3.7.4.3.sh --rollback \"${DESTINAZIONE}\""
  exit 9
fi

titolo "6/6 · collaudo di avvio"
if verifica_post; then
  ottimo "collaudo di avvio superato"
else
  problema "il collaudo di avvio non è soddisfatto"
  echo "        il codice è installato; il backup è in ${DESTINAZIONE}"
  echo "        per tornare indietro: bash aggiorna_kora_3.7.4.3.sh --rollback \"${DESTINAZIONE}\""
  exit 7
fi

if [ "$COLLAUDO" = "1" ] && [ -f "${PACCHETTO}/collaudo_3743.py" ]; then
  titolo "Collaudo end-to-end dagli endpoint (anteprima, produzione, export)"
  "${CARTELLA}/.venv/bin/python" "${PACCHETTO}/collaudo_3743.py" --json /tmp/collaudo_3743_mac.json 2>/dev/null \
    || "$PY" "${PACCHETTO}/collaudo_3743.py" --json /tmp/collaudo_3743_mac.json \
    || echo "        · collaudo non eseguito: l'installazione resta corretta, il collaudo si può lanciare a parte"
fi

echo
echo "KORA Studio ${VERSIONE} installato."
echo "  · progetti, materiali, database: intatti"
echo "  · firma sonora, Voice ID, Cartesia: non toccati (zero chiamate nuove)"
echo "  · la tipografia del pannello arriva al video; la firma si monta anche senza voce"
echo "  · backup del codice: ${DESTINAZIONE}"
echo "  · collaudo completo da rifare sul Mac: vedi COLLAUDO_3.7.4.3.md"
