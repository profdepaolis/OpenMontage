#!/usr/bin/env bash
# Costruisce il pacchetto di AGGIORNAMENTO 3.7.5 per macOS Intel.
#
#   bash tools/audit_375/costruisci_pacchetto_aggiornamento_375.sh [/destinazione]
#
# Produce, nella destinazione (default: <repo>/consegna_3.7.5):
#   aggiorna_kora_3.7.5.sh                     lo script, da solo (per il Drive)
#   KORA_3.7.5_aggiornamento_macOS_Intel.zip   il pacchetto completo
#
# Dentro lo zip:
#   app/          il codice da mettere al posto del vecchio (interfaccia compilata inclusa)
#   collaudo/     collaudo dell'installazione + fixture, da eseguire con .venv/bin/python
#   documenti/    la documentazione della consegna
#   VERSIONE      3.7.5
#   SHA256SUMS    impronte di ogni file del pacchetto
set -uo pipefail

RADICE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DEST="${1:-$RADICE/consegna_3.7.5}"
NOME="KORA_3.7.5_aggiornamento_macOS_Intel"
LAVORO="$(mktemp -d "${TMPDIR:-/tmp}/pkg375.XXXXXX")"
PKG="$LAVORO/$NOME"

echo "pacchetto: $NOME"
mkdir -p "$PKG/app" "$PKG/collaudo/fixtures" "$PKG/documenti"

# --- 1. codice da installare (niente dati, niente dipendenze, niente test) ----
( cd "$RADICE" && tar -cf - \
    --exclude='__pycache__' --exclude='*.pyc' --exclude='.pytest_cache' \
    --exclude='kora_studio/frontend/node_modules' --exclude='kora_studio/frontend/.next' \
    --exclude='kora_studio/frontend/src' --exclude='*.map' \
    kora_studio lib tools pipeline_defs schemas skills styles \
    start.sh setup.sh verifica.sh requirements.txt requirements-dev.txt README.md \
  2>/dev/null ) | tar -xf - -C "$PKG/app"

# i test non servono all'utente ma gli strumenti di collaudo sì: restano in tools/
find "$PKG/app" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
find "$PKG/app" -name '*.pyc' -delete 2>/dev/null || true

# --- 2. collaudo e fixture ----------------------------------------------------
cp "$RADICE/tools/audit_375/collaudo_installazione_375.py" "$PKG/collaudo/"
cp "$RADICE/tests/kora_studio/fixtures/prj_5a32d5e07a_estratto.json" "$PKG/collaudo/fixtures/"
cp "$RADICE/assets/kora/logo/LOGO KORA.PNG" "$PKG/collaudo/fixtures/" 2>/dev/null || true
cat >"$PKG/collaudo/LEGGIMI.txt" <<'TXT'
Collaudo dell'installazione KORA 3.7.5 — sola lettura.

Va eseguito con l'interprete dell'installazione, esplicitamente:

    "~/Documents/Kora Studio Light/.venv/bin/python" \
        collaudo_installazione_375.py \
        --cartella "$HOME/Documents/Kora Studio Light" \
        --fixtures ./fixtures --out collaudo.json

oppure, dalla cartella dell'installazione:

    bash aggiorna_kora_3.7.5.sh --collaudo

Le fixture (estratto del progetto prj_5a32d5e07a e logo) servono al ciclo
completo dry-run → migrazione → rollback eseguito su una COPIA del database.
Nessuna prova scrive nei dati veri: alla fine il collaudo confronta l'impronta
del database per dimostrarlo.
TXT

# --- 3. documenti, versione, script -------------------------------------------
for f in "$RADICE"/consegna_3.7.5/0*.md; do [ -f "$f" ] && cp "$f" "$PKG/documenti/"; done
printf '3.7.5\n' >"$PKG/VERSIONE"
cp "$RADICE/aggiorna_kora_3.7.5.sh" "$PKG/aggiorna_kora_3.7.5.sh"
chmod +x "$PKG/aggiorna_kora_3.7.5.sh"

# --- 4. impronte --------------------------------------------------------------
( cd "$PKG" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum >SHA256SUMS )
echo "file nel pacchetto: $(wc -l <"$PKG/SHA256SUMS")"

# --- 5. archivio --------------------------------------------------------------
mkdir -p "$DEST"
rm -f "$DEST/$NOME.zip"
( cd "$LAVORO" && zip -qry "$DEST/$NOME.zip" "$NOME" -x '*/__pycache__/*' )
cp "$RADICE/aggiorna_kora_3.7.5.sh" "$DEST/aggiorna_kora_3.7.5.sh"
chmod +x "$DEST/aggiorna_kora_3.7.5.sh"

echo
echo "zip:    $DEST/$NOME.zip"
echo "sha256: $(shasum -a 256 "$DEST/$NOME.zip" 2>/dev/null | awk '{print $1}' || sha256sum "$DEST/$NOME.zip" | awk '{print $1}')"
echo "byte:   $(wc -c <"$DEST/$NOME.zip")"
echo "script: $DEST/aggiorna_kora_3.7.5.sh"
echo "lavoro: $LAVORO (si può cancellare)"
