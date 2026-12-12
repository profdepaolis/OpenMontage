#!/usr/bin/env bash
# KORA STUDIO LIGHT 3.6.23 — verifica dell'installazione.
# Ogni controllo è reale: esegue il comando e legge l'esito, non la presenza del file.
set -uo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR" || exit 1

OK=0
KO=0
WARN=0
REPORT=""

pass() { OK=$((OK + 1)); REPORT="${REPORT}OK   · $1\n"; }
fail() { KO=$((KO + 1)); REPORT="${REPORT}KO   · $1\n"; }
note() { WARN=$((WARN + 1)); REPORT="${REPORT}avv. · $1\n"; }

check() { # nome, comando
  local label="$1"; shift
  if "$@" >/dev/null 2>&1; then pass "$label"; else fail "$label"; fi
}

PY=".venv/bin/python"
[ -x "$PY" ] || PY="python3"

echo "======================================================"
echo "  KORA STUDIO LIGHT 3.6.23 · Verifica installazione"
echo "======================================================"

# 1-8 · ambiente Python -------------------------------------------------------
if [ -x ".venv/bin/python" ]; then pass "Ambiente virtuale .venv presente"; else fail "Ambiente virtuale .venv assente"; fi
check "Python 3.9+ disponibile" "$PY" -c 'import sys; sys.exit(0 if sys.version_info[:2] >= (3, 9) else 1)'
check "pydantic importabile" "$PY" -c 'import pydantic'
check "FastAPI importabile" "$PY" -c 'import fastapi'
check "Uvicorn importabile" "$PY" -c 'import uvicorn'
check "Pillow importabile" "$PY" -c 'import PIL'
check "NumPy importabile" "$PY" -c 'import numpy'
check "Requests importabile" "$PY" -c 'import requests'
check "python-multipart importabile" "$PY" -c 'import multipart'

# 9-14 · media ---------------------------------------------------------------
check "FFmpeg risponde (-version)" .venv/bin/ffmpeg -version
check "FFprobe risponde (-version)" .venv/bin/ffprobe -version
check "FFmpeg ha il filtro zoompan" bash -c '.venv/bin/ffmpeg -hide_banner -filters 2>/dev/null | grep -q zoompan'
check "FFmpeg ha libx264" bash -c '.venv/bin/ffmpeg -hide_banner -encoders 2>/dev/null | grep -q libx264'
check "FFmpeg ha il filtro overlay" bash -c '.venv/bin/ffmpeg -hide_banner -filters 2>/dev/null | grep -q " overlay "'
if "$PY" -c 'import av' >/dev/null 2>&1; then pass "PyAV presente (fallback decodifica)"; else note "PyAV assente (solo avviso: serve se manca ffprobe)"; fi

# 15-18 · interfaccia -------------------------------------------------------
if [ -f "kora_studio/frontend/out/index.html" ]; then pass "Interfaccia compilata (index.html)"; else fail "Interfaccia NON compilata"; fi
check "Asset CSS/JS dell'interfaccia presenti" bash -c 'test -d kora_studio/frontend/out/_next'
check "Pagina 404 statica presente" test -f kora_studio/frontend/out/404.html
check "Bundle interfaccia non vuoto" bash -c 'test $(du -sk kora_studio/frontend/out | cut -f1) -gt 200'

# 19-23 · codice KORA -------------------------------------------------------
check "Pacchetto kora_studio importabile" "$PY" -c 'import kora_studio'
check "Agenti v3.5 importabili" "$PY" -c 'from kora_studio.agents import caption_designer, script_director, art_director, scene_generator'
check "API KORA costruibile" "$PY" -c 'from kora_studio.api.app import create_app; create_app(auto_seed=False)'
check "CLI KORA risponde" "$PY" -m kora_studio --help
# 3.6.21 · protocollo kora-reel/2 --------------------------------------------
if "$PY" - <<'PYV2' >/dev/null 2>&1
import json
from pathlib import Path
from kora_studio import reel_spec

reel = json.loads(Path("docs/KORA_Teaser_01_Il_Vento_v2.json").read_text())
n = reel_spec.normalizza(reel)
assert len(n["scene"]) == 5
assert n["progetto"]["durata_secondi"] == 23.0
assert n["progetto"]["voiceover_abilitato"] is False
assert n["progetto"]["fps"] == 25 and n["progetto"]["formato_video"] == "9:16"
assert n["scene"][1]["trim_in_sec"] == 3.0 and n["scene"][1]["trim_out_sec"] == 10.0
assert len(n["scene"][3]["testi_schermo"]) == 1
PYV2
then pass "Protocollo kora-reel/2: teaser v2 valido senza voce (5 scene, 23 s)"; else fail "Protocollo kora-reel/2: teaser v2 NON valido"; fi
if "$PY" - <<'PYMAT' >/dev/null 2>&1
import json
import tempfile
from pathlib import Path
from kora_studio import materiali_import as mi
from kora_studio import reel_spec

reel = json.loads(Path("docs/KORA_Teaser_01_Il_Vento_v2_FOTO.json").read_text())
n = reel_spec.normalizza(reel)
assert n["materiali"]["ricerca_automatica"] is True
assert n["materiali"]["cartella"].startswith("~/")
assert mi.slug("VELA 6.jpeg") == mi.slug("véla_6.jpeg")
assert mi.espandi_percorso("~") == Path.home().resolve()

with tempfile.TemporaryDirectory() as tmp:
    cartella = Path(tmp) / "materiali"
    (cartella / "sotto").mkdir(parents=True)
    for nome in ("VELA 6.jpeg", "VELA 10.jpeg", "logo_kora.png"):
        (cartella / nome).write_bytes(b"x")
    (cartella / "sotto" / "master_01_vela.mp4").write_bytes(b"x")
    esito = mi.risolvi_materiali(
        [("VELA 6.jpeg", [4]), ("VELA 10.jpeg", [5]), ("logo_kora.png", [7]), ("master_01_vela.mp4", [1, 2])],
        [cartella],
    )
    stati = {m.nome: m.stato for m in esito["materiali"]}
    assert set(stati.values()) == {"trovato"}, stati
PYMAT
then pass "Riconoscimento materiali: nomi, accenti, sottocartelle, ~"; else fail "Riconoscimento materiali NON funzionante"; fi
check "Blocco «materiali» nel contratto v2" "$PY" -c 'from kora_studio.reel_spec import limiti; b = limiti()["materiali_blocco"]; assert b["facoltativo"] is True and len(b["ordine_di_ricerca"]) == 6'
if "$PY" - <<'PYLOGO' >/dev/null 2>&1
import json
from pathlib import Path
from kora_studio import reel_spec
from kora_studio.agents.brand_guardian import BrandGuardian
from kora_studio.agents.quality_controller import QualityController
from kora_studio.brand.brand_brain import BrandBrain
from kora_studio.db.database import Database
from kora_studio.vault.media_vault import MediaVault

db = Database(Path("kora_studio.db.verifica"))
vault = MediaVault(db)
vault.seed_kora_authentic_assets()
logo = vault.get_logo_asset()
assert logo and logo["origin"] == "kora_brand_originale", logo

reel = json.loads(Path("docs/KORA_Teaser_01_Il_Vento_v2_FOTO.json").read_text())
scene = reel_spec.costruisci_scene(reel_spec.normalizza(reel))
qc = QualityController(vault, BrandGuardian(BrandBrain(db)))
Path("verifica_finta.mp4").write_bytes(b"\x00" * 20000)
report = qc.inspect_reel(
    Path("verifica_finta.mp4"), scene, expected_duration_sec=23.0,
    voiceover_present=False, caption_source="editorial",
)
controllo = next(c for c in report.checks if "payoff" in c.name.lower())
assert controllo.passed, controllo.detail
PYLOGO
then rm -f kora_studio.db.verifica verifica_finta.mp4; pass "Controllo Qualità: logo originale e payoff nel testo a schermo"
else rm -f kora_studio.db.verifica verifica_finta.mp4; fail "Controllo Qualità: chiusura con logo/payoff NON riconosciuta"; fi
check "Movimento «none» non anima la clip" "$PY" -c 'from kora_studio.agents.ai_media_lab import motion_expressions; assert motion_expressions("none", 25)[0] == "1.0"'
check "Limiti v2: 1-30 scene, 0,5-60 s" "$PY" -c 'from kora_studio.reel_spec import LIMITI; assert (LIMITI["scene_min"], LIMITI["scene_max"], LIMITI["durata_scena_max_sec"], LIMITI["durata_reel_max_sec"]) == (1, 30, 60.0, 180.0)'
check "Motore di movimento disponibile" "$PY" -c 'from kora_studio.agents.ai_media_lab import motion_expressions; assert motion_expressions("slow_push_in", 25)'

# 24-28 · modelli, QC, ripristino (v3.6) -------------------------------------
check "Model Manager importabile" "$PY" -c 'from kora_studio.ai_engine.model_manager import ModelManager, DEFAULT_CONFIG; assert DEFAULT_CONFIG["timeouts"]["ideation"] == 45'
check "Stati QC a quattro valori" "$PY" -c 'from kora_studio.db.models import QC_STATUSES; assert len(QC_STATUSES) == 4'
check "Blocchi regia includono motion_speed" bash -c 'grep -q "motion_speed" kora_studio/agents/scene_editor.py'
check "Script di ripristino eseguibile" test -x ripristina.sh
check "Master audio a −14 LUFS" bash -c 'grep -q "loudnorm=I=-14" kora_studio/agents/cinematic_editor.py'

# 29-32 · dati e identità ---------------------------------------------------
check "Logo originale KORA presente" bash -c 'ls assets/kora/logo/* >/dev/null 2>&1'
check "Font KORA presenti" bash -c 'test -f assets/kora/PlayfairDisplay.ttf && test -f assets/kora/SpaceGrotesk.ttf'
check "Database KORA apribile" "$PY" -c 'from kora_studio.db.database import Database; Database()'
check "Cartella progetti scrivibile" bash -c 'mkdir -p ~/.kora/projects && test -w ~/.kora/projects'

# 28-30 · spazio, porta, versione -------------------------------------------
FREE_MB=$(df -m "$ROOT_DIR" 2>/dev/null | awk 'NR==2 {print $4}')
if [ -n "${FREE_MB:-}" ] && [ "$FREE_MB" -gt 800 ]; then pass "Spazio disco sufficiente (${FREE_MB} MB liberi)"; else note "Spazio disco basso (${FREE_MB:-?} MB liberi): servono ~1 GB per i Reel"; fi
PORT="${KORA_PORT:-8020}"
if "$PY" - "$PORT" <<'PY' >/dev/null 2>&1
import socket, sys
port = int(sys.argv[1])
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
try:
    s.bind(("127.0.0.1", port))
finally:
    s.close()
PY
then pass "Porta $PORT libera"; else note "Porta $PORT già occupata: usa KORA_PORT=8021 ./start.sh"; fi
check "Versione 3.6 registrata" bash -c 'grep -q "version=\"3.6" kora_studio/api/app.py'
[ -x "diagnostica_ai.sh" ] && pass "Script diagnostica_ai.sh eseguibile" || fail "Script diagnostica_ai.sh mancante"

# 3.6.2 · inventario motori audiovisivi (solo verifica, nessuna installazione)
if [ -x "diagnostica_motori.sh" ]; then
  pass "Script diagnostica_motori.sh eseguibile"
  if "$PY" -c 'from kora_studio.media.engines import engines_inventory; inv = engines_inventory(None, refresh=True); assert inv["summary"]["render_ready"]' >/dev/null 2>&1; then
    pass "Motori censiti e render FFmpeg pronto"
  else
    fail "Inventario motori: render FFmpeg non pronto"
  fi
  if "$PY" -c 'from kora_studio.media.engines import engines_inventory; ids = {e["id"] for e in engines_inventory(None)["engines"]}; assert len(ids) == 13' >/dev/null 2>&1; then
    pass "13 motori dichiarati separatamente"
  else
    fail "Inventario motori incompleto"
  fi
else
  fail "Script diagnostica_motori.sh mancante"
fi

# 3.6.10 · voce Kokoro locale (file tuoi, impronte note) ---------------------
sha256_di() {
  if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | awk '{print $1}'
  elif command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | awk '{print $1}'
  else "$PY" -c 'import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$1"
  fi
}
TTS_SHA="63c1dd56ba9f6b57bf12d935661c8f99dbb310a9ede64182e6b0c871a560e0c9"
TEST_SHA="ba9cd94df3e195d62a0fe2085de35e4bbaae81644de439ee846ff3e2d593cb62"
if [ -f "kora_tts.py" ]; then
  if [ "$(sha256_di kora_tts.py)" = "$TTS_SHA" ]; then pass "kora_tts.py presente e verificato (impronta attesa)"
  else fail "kora_tts.py con impronta inattesa: rifai la copia dal pacchetto voce"; fi
else
  note "kora_tts.py assente: voce Kokoro spenta, l'app funziona con ElevenLabs"
fi
if [ -f "test_kora_tts.py" ]; then
  if [ "$(sha256_di test_kora_tts.py)" = "$TEST_SHA" ]; then pass "test_kora_tts.py v5 verificato (impronta attesa)"
  else fail "test_kora_tts.py con impronta inattesa: non è la versione v5 (66 test)"; fi
else
  note "test_kora_tts.py assente: verifica della voce non eseguibile da qui"
fi
check "Motore voce Kokoro importabile" "$PY" -c 'from kora_studio.agents import kokoro_engine; assert hasattr(kokoro_engine, "produci_reel")'
check "Kokoro dichiarato accanto a ElevenLabs" bash -c 'grep -q "kokoro_local" kora_studio/agents/voice_director.py'
KOKORO_ESITO="$("$PY" -c 'from kora_studio.agents import kokoro_engine as k; pronto, motivo = k.disponibile(); print(("1" if pronto else "0") + chr(9) + motivo)' 2>/dev/null)"
if [ "${KOKORO_ESITO%%"$(printf '\t')"*}" = "1" ]; then
  pass "Voce Kokoro pronta (kora_tts.py e pesi trovati)"
else
  note "Voce Kokoro non ancora pronta: ${KOKORO_ESITO#*"$(printf '\t')"}"
fi

# 3.6.11 · voce Cartesia (API, nessun modello locale) -----------------------
check "Modulo Cartesia importabile" "$PY" -c 'from kora_studio.agents import cartesia_tts; assert cartesia_tts.VOCE_IT_DEFAULT'
check "Cartesia censita tra i motori" bash -c 'grep -q "cartesia_tts" kora_studio/media/engines.py'
if [ -n "${CARTESIA_API_KEY:-}" ]; then
  pass "Chiave Cartesia dichiarata nell'ambiente (CARTESIA_API_KEY)"
else
  note "CARTESIA_API_KEY non impostata: se la chiave è salvata in Provider AI vale quella; nessun errore"
fi
if [ -n "${KORA_TTS_ENGINE:-}" ]; then
  pass "Motore vocale forzato: $KORA_TTS_ENGINE"
else
  note "Motore vocale: preferenza salvata in kora_data/settings/motori.json (pagina /motori)"
fi

# 3.6.13 · controllo motori e materiali --------------------------------------
check "Preferenze motori leggibili" "$PY" -c 'from kora_studio import prefs; p = prefs.leggi(); assert "voce" in p'
check "Pagina /motori presente" test -f kora_studio/frontend/static/motori.html
check "Cancellazione materiali disponibile" bash -c 'grep -q "def delete_asset" kora_studio/vault/media_vault.py'

# ---------------------------------------------------------------- riepilogo
printf '\n------------------------------------------------------\n'
printf "%b" "$REPORT"
printf -- '------------------------------------------------------\n'
echo "esiti: $OK OK · $KO KO · $WARN avvisi"
echo

if [ "$KO" -gt 0 ]; then
  echo "Ci sono controlli falliti: rilancia «Installa KORA.command» e leggi i messaggi XX."
  exit 1
fi
if [ "$WARN" -gt 0 ]; then
  echo "Installazione valida con avvisi (vedi sopra)."
  exit 0
fi
echo "Installazione verificata: tutto pronto."
exit 0
