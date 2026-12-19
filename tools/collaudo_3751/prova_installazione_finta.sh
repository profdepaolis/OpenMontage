#!/usr/bin/env bash
# Prova completa dell'aggiornamento 3.7.5.1 su un'installazione FINTA.
#
#   bash tools/collaudo_3751/prova_installazione_finta.sh [cartella_prova]
#
# Costruisce in /tmp (mai nella tua cartella vera) una copia della struttura
# dell'installazione Mac Intel:
#
#   <prova>/home/Documents/Kora Studio Light/{kora_studio,…,kora_data,assets,.venv,.env,config.yaml}
#   <prova>/home/KORA_backup_3.7.5_20261218-222156/     (il backup stabile, da NON toccare)
#
# con il codice della baseline v3.7.5-mac-intel-baseline, un database con due
# progetti (il Teaser 01 ricostruito dalla fixture e un «Teaser 02» importato
# PRIMA della correzione, con gli elementi canonici senza stile) e una .venv
# funzionante. Poi esegue, con HOME puntata sulla cartella finta:
#
#   --verifica   (non modifica nulla)
#   --applica --no-avvio   (backup, sostituzione, collaudo, dry-run)
#   --rollback   (rimette il codice precedente)
#
# e stampa il confronto delle impronte: backup stabile, kora_data, database,
# versione del codice.
set -uo pipefail

RADICE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PROVA="${1:-/tmp/prova3751_installazione}"
VENV_ORIGINE="${KORA_VENV_ORIGINE:-/tmp/kvenv}"
HOME_FINTO="$PROVA/home"
INST="$HOME_FINTO/Documents/Kora Studio Light"
STABILE="$HOME_FINTO/KORA_backup_3.7.5_20261218-222156"
TAG="v3.7.5-mac-intel-baseline"

sha256() { if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | awk '{print $1}'; else sha256sum "$1" | awk '{print $1}'; fi; }
titoletto() { printf '\n\033[1m== %s\033[0m\n' "$1"; }

titoletto "1. installazione finta in $PROVA"
rm -rf "$PROVA"
mkdir -p "$INST" "$STABILE"
( cd "$RADICE" && git archive "$TAG" kora_studio lib tools pipeline_defs schemas skills styles \
    start.sh setup.sh verifica.sh requirements.txt requirements-dev.txt README.md 2>/dev/null ) \
  | tar -xf - -C "$INST" || { echo "git archive del tag $TAG non riuscito"; exit 1; }
mkdir -p "$INST/assets/kora/audio" "$INST/kora_data/brand/sonic_signature"
echo "3.7.5" >"$INST/VERSIONE"
printf 'KORA_PORT=8020\n' >"$INST/.env"
printf 'CARTESIA_API_KEY=chiave-finta-mai-usata\n' >>"$INST/.env"
printf 'progetto_predefinito: null\n' >"$INST/config.yaml"
head -c 64 /dev/urandom >"$INST/.kora_master.key"
echo "codice 3.7.5 di prova" >"$STABILE/MANIFEST.txt"
head -c 4096 /dev/urandom >"$STABILE/codice.tar.gz"
echo "   installazione: $(find "$INST" -type f | wc -l) file"

titoletto "2. .venv (copiata da $VENV_ORIGINE)"
[ -x "$VENV_ORIGINE/bin/python" ] || { echo "manca $VENV_ORIGINE/bin/python: crea prima la venv di collaudo"; exit 1; }
cp -R "$VENV_ORIGINE" "$INST/.venv"
"$INST/.venv/bin/python" -c "import yaml, pydantic, jsonschema, dotenv, PIL, numpy, requests, fastapi, uvicorn; print('   moduli ok')" \
  || { echo "la .venv copiata non importa i moduli: prova a ricrearla"; exit 1; }

titoletto "3. database con due progetti (Teaser 01 e «Teaser 02» importato prima)"
# la fixture del Teaser 01 (rev. 61) serve a ricostruire il progetto reale
cp "$RADICE/tests/kora_studio/fixtures/prj_5a32d5e07a_estratto.json" /tmp/_fixture_teaser01.json \
  || { echo "fixture del Teaser 01 non trovata"; exit 1; }
KORA_DATA_DIR="$INST/kora_data" PYTHONPATH="$INST" "$INST/.venv/bin/python" - "$INST" <<'PY'
import json, sqlite3, sys
from pathlib import Path
radice = Path(sys.argv[1])
from kora_studio.db.database import Database

db = radice / "kora_data" / "kora_studio.db"
Database(db)
fixture = json.loads(Path("/tmp/_fixture_teaser01.json").read_text(encoding="utf-8"))

teaser02 = {
    "id": "prj_teaser02pre",
    "title": "KORA — Teaser 02 — Il mare si impara",
    "storyboard": [
        {
            "scene_number": 1, "scene_uid": "aa11bb22cc33dd44ee55ff6677889900",
            "duration_sec": 3.0, "start_sec": 0.0, "end_sec": 3.0,
            "transition": "none", "screen_texts": [
                {"id": "el:aa11bb22:0", "testo": "Il mare si impara.", "ruolo": "titolo",
                 "inizio": 0, "fine": 3, "stile": {}, "stile_origine": "import",
                 "origine": {"fonte": "import", "campo_originale": "testi_schermo"}}
            ],
        },
        {
            "scene_number": 2, "scene_uid": "ff00ee11dd22cc33bb44aa5566778899",
            "duration_sec": 3.0, "start_sec": 3.0, "end_sec": 6.0,
            "transition": "cross_dissolve", "screen_texts": [
                {"id": "el:ff00ee11:0", "testo": "Non si spiega.", "ruolo": "sottotitolo",
                 "inizio": 0, "fine": 3, "stile": {}, "stile_origine": "import",
                 "origine": {"fonte": "import", "campo_originale": "testi_schermo"}}
            ],
        },
    ],
}

conn = sqlite3.connect(str(db))
try:
    if fixture:
        progetto = fixture.get("project") or fixture
        conn.execute(
            "INSERT OR REPLACE INTO projects (id, title, theme, mode, preset, production_mode, status,"
            " storyboard_json, preferences_json, current_version, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'), datetime('now'))",
            (progetto["id"], progetto.get("title") or "Teaser 01", "cucina", "theme",
             "cinematic_identity", "auto", "bozza",
             json.dumps(progetto.get("storyboard") or [], ensure_ascii=False),
             json.dumps(progetto.get("preferences") or {}, ensure_ascii=False), 61),
        )
        print("   progetto reale (fixture):", progetto["id"])
    conn.execute(
        "INSERT OR REPLACE INTO projects (id, title, theme, mode, preset, production_mode, status,"
        " storyboard_json, preferences_json, current_version, created_at, updated_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'), datetime('now'))",
        (teaser02["id"], teaser02["title"], "mare", "theme", "cinematic_identity", "motore",
         "bozza", json.dumps(teaser02["storyboard"], ensure_ascii=False), "{}", 3),
    )
    print("   progetto importato prima della correzione:", teaser02["id"])
    conn.commit()
    print("   progetti nel database:", conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0])
finally:
    conn.close()
PY

impronta_dati() { # dir -> sha256 di (percorso, dimensione, mtime): log e file SQLite temporanei esclusi
  "$INST/.venv/bin/python" - "$1" <<'PY'
import hashlib, os, sys
radice = sys.argv[1]
voci = []
for base, cartelle, file in os.walk(radice):
    cartelle.sort()
    rel_base = os.path.relpath(base, radice)
    if rel_base == "logs" or rel_base.startswith("logs/"):
        cartelle[:] = []
        continue
    for nome in sorted(file):
        if nome.endswith(("-wal", "-shm", "-journal")):
            continue
        percorso = os.path.join(base, nome)
        st = os.stat(percorso)
        voci.append("%s\t%d\t%d" % (os.path.relpath(percorso, radice), st.st_size, int(st.st_mtime)))
voci.sort()
print(hashlib.sha256("\n".join(voci).encode()).hexdigest())
PY
}

titoletto "4. impronte di partenza"
PRIMA_STABILE="$(cd "$STABILE" && find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | awk '{print $1}')"
PRIMA_DATI="$(impronta_dati "$INST/kora_data")"
PRIMA_DATI_SENZA_LOG="$PRIMA_DATI"
VERSIONE_PRIMA="$(grep -o 'VERSIONE = "[0-9.]*"' "$INST/kora_studio/versione.py" | cut -d'"' -f2)"
echo "   backup stabile: ${PRIMA_STABILE:0:16}… · kora_data: ${PRIMA_DATI:0:16}… · codice: $VERSIONE_PRIMA"

titoletto "5. --verifica (non modifica niente)"
HOME="$HOME_FINTO" bash "$RADICE/aggiorna_kora_3.7.5.1.sh" --verifica \
  --cartella "$INST" --out "$PROVA/verifica.json" 2>&1 | tee "$PROVA/verifica.log" | tail -30
CODICE_VERIFICA=${PIPESTATUS[0]}
echo "   codice di uscita: $CODICE_VERIFICA"

titoletto "6. --applica --no-avvio"
HOME="$HOME_FINTO" bash "$RADICE/aggiorna_kora_3.7.5.1.sh" --applica --no-avvio \
  --cartella "$INST" --da-zip "$RADICE/consegna_3.7.5.1/KORA_3.7.5.1_aggiornamento_macOS_Intel.zip" \
  2>&1 | tee "$PROVA/applica.log" | tail -45
CODICE_APPLICA=${PIPESTATUS[0]}
echo "   codice di uscita: $CODICE_APPLICA"

titoletto "7. stato dopo l'aggiornamento"
VERSIONE_DOPO="$(grep -o 'VERSIONE = "[0-9.]*"' "$INST/kora_studio/versione.py" | cut -d'"' -f2)"
DOPO_STABILE="$(cd "$STABILE" && find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | awk '{print $1}')"
DOPO_DATI="$(impronta_dati "$INST/kora_data")"
echo "   codice: $VERSIONE_DOPO"
echo "   backup stabile: ${DOPO_STABILE:0:16}… · kora_data: ${DOPO_DATI:0:16}…"
ESITI=0
[ "$DOPO_STABILE" = "$PRIMA_STABILE" ] && echo "   OK  backup stabile identico" || { echo "   KO  backup stabile cambiato"; ESITI=1; }
[ "$DOPO_DATI" = "$PRIMA_DATI" ] && echo "   OK  kora_data identica (log esclusi)" || { echo "   KO  kora_data cambiata"; ESITI=1; }
[ "$VERSIONE_DOPO" = "3.7.5.1" ] && echo "   OK  codice aggiornato a 3.7.5.1" || { echo "   KO  versione del codice: $VERSIONE_DOPO"; ESITI=1; }

titoletto "7b. la suite inclusa gira dentro l'installazione aggiornata"
if [ -f "$INST/tests/kora_studio/test_v3751_import_tipografia.py" ]; then
  ( cd "$INST" && env -u CARTESIA_API_KEY KORA_DATA_DIR="$PROVA/kdata_suite" PYTHONPATH="$INST" \
      "$INST/.venv/bin/python" -m pytest tests/kora_studio/test_v3751_import_tipografia.py -q \
      >"$PROVA/suite_installata.log" 2>&1 )
  CODICE_SUITE=$?
  tail -3 "$PROVA/suite_installata.log" | sed 's/^/   /'
  [ "$CODICE_SUITE" -eq 0 ] && echo "   OK  suite inclusa: tutte le prove passano" \
                            || { echo "   KO  suite inclusa: codice $CODICE_SUITE"; ESITI=1; }
else
  echo "   KO  tests/ non è stato installato"
  ESITI=1
fi

titoletto "8. --rollback (ultimo backup, dati non ripristinati)"
HOME="$HOME_FINTO" bash "$RADICE/aggiorna_kora_3.7.5.1.sh" --rollback \
  --cartella "$INST" 2>&1 | tee "$PROVA/rollback.log" | tail -20
CODICE_ROLLBACK=${PIPESTATUS[0]}
VERSIONE_RB="$(grep -o 'VERSIONE = "[0-9.]*"' "$INST/kora_studio/versione.py" | cut -d'"' -f2)"
RB_DATI="$(impronta_dati "$INST/kora_data")"
echo "   codice dopo il rollback: $VERSIONE_RB · kora_data: ${RB_DATI:0:16}…"
[ "$VERSIONE_RB" = "3.7.5" ] && echo "   OK  codice tornato alla 3.7.5" || { echo "   KO  versione dopo il rollback: $VERSIONE_RB"; ESITI=1; }
[ "$RB_DATI" = "$PRIMA_DATI" ] && echo "   OK  dati intatti anche dopo il rollback" || { echo "   KO  dati cambiati"; ESITI=1; }

titoletto "riepilogo della prova"
printf '   verifica: %s · applica: %s · rollback: %s · esiti: %s\n' \
  "$CODICE_VERIFICA" "$CODICE_APPLICA" "$CODICE_ROLLBACK" "$([ "$ESITI" -eq 0 ] && echo 'tutti OK' || echo 'vedi KO sopra')"
echo "   log: $PROVA/verifica.log · $PROVA/applica.log · $PROVA/rollback.log"
exit "$ESITI"
