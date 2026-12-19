#!/usr/bin/env bash
# Verifica l'archivio ESATTO che viene distribuito.
#
#   bash tools/collaudo_3751/verifica_archivio.sh [file.zip]
#
# Controlla, sul file così com'è (default: consegna_3.7.5.1/KORA_3.7.5.1_aggiornamento_macOS_Intel.zip):
#
#   1. impronta SHA-256 e numero di byte, e corrispondenza con il file .sha256;
#   2. leggibilità dell'archivio (unzip -t);
#   3. estrazione in una cartella temporanea e verifica di OGNI riga di SHA256SUMS;
#   4. VERSIONE = 3.7.5.1 e presenza di tutti i pezzi dichiarati
#      (codice, frontend compilato, test, collaudo, fixture, documenti, specifica);
#   5. lo script dell'aggiornamento dentro il pacchetto è identico a quello del
#      repository (stessa impronta);
#   6. niente roba che non deve viaggiare: __pycache__, .venv, kora_data,
#      node_modules, .next, sorgenti del frontend.
#
# Codice di uscita: 0 = archivio verificato, 1 = un controllo non è passato.
set -uo pipefail

RADICE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
NOME="KORA_3.7.5.1_aggiornamento_macOS_Intel"
ZIP="${1:-$RADICE/consegna_3.7.5.1/$NOME.zip}"
LAVORO="$(mktemp -d "${TMPDIR:-/tmp}/verifica_archivio.XXXXXX")"
PASS=0; FAIL=0; WARN=0

sha256() { if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | awk '{print $1}'; else sha256sum "$1" | awk '{print $1}'; fi; }
ok()   { PASS=$((PASS+1)); printf '   \033[32mPASS\033[0m %s\n' "$*"; }
ko()   { FAIL=$((FAIL+1)); printf '   \033[31mFAIL\033[0m %s\n' "$*"; }
ua()   { WARN=$((WARN+1)); printf '   \033[33mWARN\033[0m %s\n' "$*"; }

printf '\n\033[1mARCHIVIO\033[0m %s\n' "$ZIP"
[ -f "$ZIP" ] || { ko "archivio assente"; exit 1; }
DIM="$(wc -c <"$ZIP" | tr -d ' ')"
IMPRONTA="$(sha256 "$ZIP")"
echo "   byte:   $DIM"
echo "   sha256: $IMPRONTA"

# 1. impronta dichiarata accanto all'archivio
DICHIARATO="$ZIP.sha256"
if [ -f "$DICHIARATO" ]; then
  ATTESO="$(awk '{print $1}' "$DICHIARATO" | head -1)"
  if [ "$ATTESO" = "$IMPRONTA" ]; then ok "il file .sha256 dichiara questa impronta"
  else ko "impronta diversa da quella dichiarata in $(basename "$DICHIARATO")"; fi
else
  ua "nessun file .sha256 accanto all'archivio"
fi

# 2. leggibilità
if unzip -tqq "$ZIP" >/dev/null 2>&1; then ok "archivio leggibile (unzip -t)"; else ko "archivio danneggiato"; exit 1; fi

# 3. estrazione e impronte interne
mkdir -p "$LAVORO/estratto"
unzip -q "$ZIP" -d "$LAVORO/estratto" || { ko "estrazione non riuscita"; exit 1; }
PKG="$LAVORO/estratto/$NOME"
[ -d "$PKG" ] || { ko "cartella interna $NOME assente"; exit 1; }
FILE_INTERNI="$(find "$PKG" -type f | wc -l | tr -d ' ')"
echo "   file:   $FILE_INTERNI"
if [ -f "$PKG/SHA256SUMS" ]; then
  RIGHE="$(grep -c . "$PKG/SHA256SUMS")"
  if ( cd "$PKG" && { command -v shasum >/dev/null 2>&1 && shasum -a 256 -c SHA256SUMS >"$LAVORO/sha.log" 2>&1 || sha256sum -c SHA256SUMS >"$LAVORO/sha.log" 2>&1; } ); then
    ok "SHA256SUMS: $RIGHE file, tutti corrispondenti"
  else
    ko "SHA256SUMS: almeno un file non corrisponde (vedi sotto)"
    grep -v ': OK$' "$LAVORO/sha.log" | head -5 | sed 's/^/        /'
  fi
else
  ko "SHA256SUMS assente dall'archivio"
fi

# 4. versione e pezzi dichiarati
VERS_PKG="$(tr -d '[:space:]' <"$PKG/VERSIONE" 2>/dev/null)"
[ "$VERS_PKG" = "3.7.5.1" ] && ok "VERSIONE del pacchetto: $VERS_PKG" || ko "VERSIONE del pacchetto: ${VERS_PKG:-assente}"

VERS_CODICE="$(grep -o 'VERSIONE = "[0-9.]*"' "$PKG/app/kora_studio/versione.py" 2>/dev/null | cut -d'"' -f2)"
[ "$VERS_CODICE" = "3.7.5.1" ] && ok "codice incluso: versione $VERS_CODICE" || ko "codice incluso: versione ${VERS_CODICE:-illeggibile}"

for pezzo in \
  "app/kora_studio/frontend/out/index.html:frontend compilato" \
  "app/kora_studio/frontend/out/_next:risorse _next" \
  "app/tests/kora_studio/test_v3751_import_tipografia.py:prove della 3.7.5.1" \
  "app/tests/kora_studio/fixtures/prj_5a32d5e07a_estratto.json:fixture della suite" \
  "app/tools/collaudo_3751/collaudo_3751.py:collaudo a 32 prove" \
  "app/kora_studio/agents/testi.py:motore tipografico" \
  "collaudo/collaudo_installazione_3751.py:collaudo dell'installazione" \
  "collaudo/diagnosi_progetti_tipografia.py:diagnosi dei progetti" \
  "collaudo/fixtures/teaser02_contratto.json:Teaser 02 ricostruito" \
  "documenti/SPEC_JSON_3.7.5.1.md:specifica JSON autonoma" \
  "documenti/10_PROTOCOLLO_COLLAUDO_REALE.md:protocollo del collaudo reale" \
  "documenti/11_TEASER02_E_PROGETTI_ESISTENTI.md:verifica sui progetti esistenti" \
  "aggiorna_kora_3.7.5.1.sh:script di aggiornamento" ; do
  percorso="${pezzo%%:*}"; etichetta="${pezzo#*:}"
  if [ -e "$PKG/$percorso" ]; then ok "presente: $etichetta ($percorso)"; else ko "assente: $etichetta ($percorso)"; fi
done

# 5. lo script dentro il pacchetto è quello del repository
if [ -f "$RADICE/aggiorna_kora_3.7.5.1.sh" ]; then
  if [ "$(sha256 "$PKG/aggiorna_kora_3.7.5.1.sh")" = "$(sha256 "$RADICE/aggiorna_kora_3.7.5.1.sh")" ]; then
    ok "lo script nel pacchetto è identico a quello del repository"
  else
    ko "lo script nel pacchetto NON corrisponde a quello del repository"
  fi
fi

# 6. niente roba che non deve viaggiare
VIETATI="$(find "$PKG" \( -name '__pycache__' -o -name '*.pyc' -o -name '.venv' -o -name 'kora_data' \
  -o -name 'node_modules' -o -name '.next' -o -name 'src' -path '*/frontend/*' \) -print | head -5)"
if [ -z "$VIETATI" ]; then ok "nessun file vietato (cache, .venv, kora_data, node_modules, .next, sorgenti frontend)"
else ko "file che non devono viaggiare: $(echo "$VIETATI" | tr '\n' ' ')"; fi
if find "$PKG" -type f \( -name '*.mp4' -o -name '*.mov' -o -name '*.wav' -o -name '*.mp3' \) | grep -q .; then
  ua "nel pacchetto ci sono file audio/video (verifica che siano fixture volute)"
else
  ok "nessun media pesante: il pacchetto è solo codice, test e documenti"
fi

printf '\n\033[1mESITO\033[0m  PASS %d · FAIL %d · WARN %d\n' "$PASS" "$FAIL" "$WARN"
echo "   byte:   $DIM"
echo "   sha256: $IMPRONTA"
echo "   lavoro: $LAVORO (si può cancellare)"
[ "$FAIL" -eq 0 ] && { echo "   ARCHIVIO VERIFICATO"; exit 0; } || { echo "   ARCHIVIO NON VERIFICATO"; exit 1; }
