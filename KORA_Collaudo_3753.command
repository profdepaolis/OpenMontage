#!/bin/bash
# =============================================================================
#  KORA STUDIO 3.7.5.3 — COLLAUDO Mac Intel, UN CLICK (C08/C10)
# =============================================================================
#  Doppio click da Finder su macOS, oppure da Terminal:
#
#     bash "KORA_Collaudo_3753.command"
#
#  Cerca lo ZIP del pacchetto Consolidato in ~/Downloads e ~/Desktop, verifica
#  BACKUP-INTERNO, spazio e prerequisiti, prepara l'ambiente isolato sul
#  volume BACKUP-INTERNO, installa SOLO sulla copia, esegue la suite, duplica
#  nativamente prj_0614530f2c, renderizza davvero il Reel ed esegue la
#  validazione completa, mantiene tutto su BACKUP-INTERNO e infine apre il
#  nuovo Reel per l'accettazione audiovisiva del Product Owner.
#
#  Nessun PASS audiovisivo viene dichiarato: lo dichiara solo il PO ascoltando
#  e guardando il Reel. La baseline 3.7.5.2 resta intoccata.
# =============================================================================
set -uo pipefail

QUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd)"

# nel pacchetto: collaudo/ accanto a questo file · nel repository: tools/collaudo_3753/
if [ -d "$QUI/collaudo" ]; then
  STRUM="$QUI/collaudo"
else
  STRUM="$QUI/tools/collaudo_3753"
fi

if [ ! -f "$STRUM/collaudo_definitivo_3753.sh" ]; then
  echo "ERRORE: collaudo_definitivo_3753.sh non trovato in $STRUM" >&2
  echo "Estrarre di nuovo lo ZIP completo del pacchetto e riprovare." >&2
  exit 3
fi
chmod +x "$STRUM/collaudo_definitivo_3753.sh" 2>/dev/null || true

exec bash "$STRUM/collaudo_definitivo_3753.sh" "$@"
