#!/usr/bin/env bash
# Costruisce il pacchetto di AGGIORNAMENTO 3.7.5.1 per macOS Intel.
#
#   bash tools/collaudo_3751/costruisci_pacchetto_3751.sh [/destinazione]
#
# Produce, nella destinazione (default: <repo>/consegna_3.7.5.1):
#   aggiorna_kora_3.7.5.1.sh                        lo script, da solo (per il Drive)
#   KORA_3.7.5.1_aggiornamento_macOS_Intel.zip      il pacchetto completo
#   KORA_3.7.5.1_aggiornamento_macOS_Intel.zip.sha256
#
# Dentro lo zip, prefisso KORA_3.7.5.1_aggiornamento_macOS_Intel/:
#   app/          il codice da mettere al posto del vecchio: interfaccia compilata,
#                 test (tests/kora_studio), strumenti di collaudo (tools/collaudo_3751)
#   collaudo/     collaudo dell'installazione + diagnosi tipografica + fixture,
#                 da eseguire con .venv/bin/python
#   documenti/    la documentazione della consegna e la specifica JSON autonoma
#   VERSIONE      3.7.5.1
#   SHA256SUMS    impronte di ogni file del pacchetto
set -uo pipefail

RADICE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DEST="${1:-$RADICE/consegna_3.7.5.1}"
NOME="KORA_3.7.5.1_aggiornamento_macOS_Intel"
LAVORO="$(mktemp -d "${TMPDIR:-/tmp}/pkg3751.XXXXXX")"
PKG="$LAVORO/$NOME"

sha256() { if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | awk '{print $1}'; else sha256sum "$1" | awk '{print $1}'; fi; }

echo "pacchetto: $NOME"
mkdir -p "$PKG/app" "$PKG/collaudo/fixtures" "$PKG/documenti"

# --- 1. codice da installare -------------------------------------------------
# niente dati, niente .venv, niente node_modules; il frontend compilato (out/) viaggia
( cd "$RADICE" && tar -cf - \
    --exclude='__pycache__' --exclude='*.pyc' --exclude='.pytest_cache' \
    --exclude='kora_studio/frontend/node_modules' --exclude='kora_studio/frontend/.next' \
    --exclude='kora_studio/frontend/src' --exclude='*.map' \
    kora_studio lib tools pipeline_defs schemas skills styles tests \
    start.sh setup.sh verifica.sh requirements.txt requirements-dev.txt README.md \
  2>/dev/null ) | tar -xf - -C "$PKG/app"

find "$PKG/app" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
find "$PKG/app" -name '*.pyc' -delete 2>/dev/null || true
# i test che richiedono servizi esterni non servono al collaudo dell'installazione,
# ma restano: sono la suite che l'utente può rilanciare
echo "file di codice: $(find "$PKG/app" -type f | wc -l | tr -d ' ')"

# --- 2. collaudo e fixture ----------------------------------------------------
cp "$RADICE/tools/collaudo_3751/collaudo_installazione_3751.py" "$PKG/collaudo/"
cp "$RADICE/tools/collaudo_3751/diagnosi_progetti_tipografia.py" "$PKG/collaudo/"
cp "$RADICE/tools/collaudo_3751/collaudo_3751.py" "$PKG/collaudo/"
cp "$RADICE/tests/kora_studio/fixtures/prj_5a32d5e07a_estratto.json" "$PKG/collaudo/fixtures/"
cp "$RADICE/assets/kora/logo/LOGO KORA.PNG" "$PKG/collaudo/fixtures/" 2>/dev/null || true
cp "$RADICE/consegna_3.7.5/evidenze/riproduzione/teaser02_contratto.json" "$PKG/collaudo/fixtures/" 2>/dev/null || true
cat >"$PKG/collaudo/LEGGIMI.txt" <<'TXT'
Collaudo dell'installazione KORA 3.7.5.1 — sola lettura.

Va eseguito con l'interprete dell'installazione, esplicitamente:

    "$HOME/Documents/Kora Studio Light/.venv/bin/python" \
        collaudo_installazione_3751.py \
        --cartella "$HOME/Documents/Kora Studio Light" \
        --fixtures ./fixtures --out collaudo.json

oppure, dalla cartella dell'installazione:

    bash aggiorna_kora_3.7.5.1.sh --collaudo

Che cosa controlla: l'interprete usato, la versione 3.7.5.1, i tre marcatori
delle correzioni (testi.py, typography.py, text_contrast.py), l'interfaccia
compilata, i moduli Python, il database, la firma sonora, le credenziali, lo
stato degli stili nei progetti esistenti, il progetto reale (dry-run e ciclo
migrazione su una COPIA), la fixture, e l'importazione di un testo con campi
piatti. Nessuna prova scrive nei dati: alla fine il database vero viene
riconfrontato per impronta.

diagnosi_progetti_tipografia.py è lo strumento che dice, progetto per progetto,
quali testi sono stati importati senza stile (e quindi vanno reimportati):

    .venv/bin/python diagnosi_progetti_tipografia.py \
        --db "kora_data/kora_studio.db" --out ~/KORA_tipografia_progetti.json

Le fixture includono l'estratto del progetto prj_5a32d5e07a, il logo KORA e il
Teaser 02 ricostruito con gli stili dichiarati (teaser02_contratto.json).
TXT

# --- 3. documenti, versione, script ------------------------------------------
# 09 è il documento che dichiara impronta e byte di QUESTO archivio: se stesse
# dentro, cambiare il documento cambierebbe l'archivio (e l'impronta non
# tornerebbe più). Resta fuori, come il file .sha256.
for f in "$RADICE"/consegna_3.7.5.1/0[0-8]_*.md "$RADICE"/consegna_3.7.5.1/1[01]_*.md \
         "$RADICE"/consegna_3.7.5.1/SPEC_JSON_3.7.5.1.md; do
  [ -f "$f" ] && cp "$f" "$PKG/documenti/"
done
printf '3.7.5.1\n' >"$PKG/VERSIONE"
cp "$RADICE/aggiorna_kora_3.7.5.1.sh" "$PKG/aggiorna_kora_3.7.5.1.sh"
chmod +x "$PKG/aggiorna_kora_3.7.5.1.sh"

# --- 4. impronte --------------------------------------------------------------
( cd "$PKG" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum >SHA256SUMS )
echo "file nel pacchetto: $(wc -l <"$PKG/SHA256SUMS" | tr -d ' ')"

# --- 5. archivio --------------------------------------------------------------
mkdir -p "$DEST"
rm -f "$DEST/$NOME.zip" "$DEST/$NOME.zip.sha256"
( cd "$LAVORO" && zip -qry "$DEST/$NOME.zip" "$NOME" -x '*/__pycache__/*' )
cp "$RADICE/aggiorna_kora_3.7.5.1.sh" "$DEST/aggiorna_kora_3.7.5.1.sh"
chmod +x "$DEST/aggiorna_kora_3.7.5.1.sh"
( cd "$DEST" && sha256 "$NOME.zip" >"$NOME.zip.sha256" )
# il file .sha256 contiene nome e impronta, come sha256sum: verificabile con -c
if ! grep -q " $NOME.zip$" "$DEST/$NOME.zip.sha256"; then
  printf '%s  %s\n' "$(sha256 "$DEST/$NOME.zip")" "$NOME.zip" >"$DEST/$NOME.zip.sha256"
fi

echo
echo "zip:    $DEST/$NOME.zip"
echo "sha256: $(sha256 "$DEST/$NOME.zip")"
echo "byte:   $(wc -c <"$DEST/$NOME.zip" | tr -d ' ')"
echo "script: $DEST/aggiorna_kora_3.7.5.1.sh"
echo "lavoro: $LAVORO (si può cancellare)"
