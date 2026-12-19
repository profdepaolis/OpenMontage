#!/usr/bin/env python3
"""Genera `aggiorna_kora_3.7.5.2.sh` dall'installer 3.7.5.1, con le aggiunte
della firma sonora.

Non si riscrive un installer che ha già fatto la prova completa (dry-run →
backup → migrazione → rollback) su un'installazione finta: si parte da quello e
si aggiungono, in punti dichiarati, tre cose:

1. **nomi e versione** della 3.7.5.2 (archivio, cartelle di lavoro, collaudo);
2. **diagnosi della firma** prima e dopo (sola lettura, `diagnosi_firma_3752.py`)
   e confronto: nessun progetto deve cambiare stato per effetto dell'installer;
3. **collaudo della firma** (`collaudo_firma_3752.py`), che gira in un ambiente
   isolato e non tocca né i progetti né l'asset approvato.

Restano intatte le protezioni già presenti: impronta dell'asset ufficiale prima e
dopo, impronta di `kora_data`, backup bloccante, divieto di scrivere nel backup
stabile della 3.7.5.

Uso:  python3 tools/collaudo_3752/genera_installer_3752.py
"""

from __future__ import annotations

from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
SORGENTE = RADICE / "aggiorna_kora_3.7.5.1.sh"
DESTINAZIONE = RADICE / "aggiorna_kora_3.7.5.2.sh"


def sostituisci(testo: str, vecchio: str, nuovo: str, attese: int | None = None) -> str:
    quante = testo.count(vecchio)
    if attese is not None:
        assert quante == attese, f"attese {attese} occorrenze di {vecchio!r}, trovate {quante}"
    assert quante > 0, f"nessuna occorrenza di {vecchio!r}"
    return testo.replace(vecchio, nuovo)


def inserisci_prima(testo: str, ancora: str, blocco: str, attese: int = 1) -> str:
    quante = testo.count(ancora)
    assert quante == attese, f"attese {attese} occorrenze di {ancora!r}, trovate {quante}"
    return testo.replace(ancora, blocco + ancora)


FUNZIONE_DIAGNOSI = '''diagnosi_firma() { # file_rapporto etichetta
  # 3.7.5.2 — sola lettura: dice, progetto per progetto, se la firma si monta,
  # perché, con quale origine e con quale SHA-256 dell'asset approvato.
  local out="$1" etichetta="$2" strumento="" testo
  mkdir -p "$(dirname "$out")"
  for strumento in "$CARTELLA/tools/collaudo_3752/diagnosi_firma_3752.py" \\
                   "$CARTELLA/collaudo_3.7.5.2/diagnosi_firma_3752.py" \\
                   "${SORGENTE:-}/collaudo/diagnosi_firma_3752.py" \\
                   "$(cd "$(dirname "$0")" 2>/dev/null && pwd)/collaudo/diagnosi_firma_3752.py"; do
    [ -f "$strumento" ] && break
    strumento=""
  done
  if [ -z "$strumento" ]; then
    esito WARN "Firma sonora nei progetti ($etichetta)" "strumento di diagnosi non trovato"
    return 0
  fi
  if testo="$(env -u CARTESIA_API_KEY "$VENVPY" "$strumento" --db "$DB" --cartella "$CARTELLA" --out "$out" 2>"$LAVORO/diagnosi_firma_$etichetta.log")"; then
    printf '%s\\n' "$testo" | grep -v '^ *$' | sed 's/^/   ·  /'
    esito PASS "Firma sonora nei progetti ($etichetta, sola lettura)" "$(basename "$out")"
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
  printf '%s' "$verdetto" | grep -q '"cambiati": \\[\\]' \\
    && esito PASS "Firma: nessun progetto cambiato dall'aggiornamento" "$verdetto" \\
    || esito WARN "Firma: qualche progetto ha cambiato stato" "$verdetto (atteso: nessuno: l'installer non decide la firma)"
  return 0
}
collaudo_firma() { # collaudo isolato della firma (ambiente temporaneo)
  local instrumento="$1" out="$2"
  [ -f "$instrumento" ] || { esito WARN "Collaudo della firma" "strumento assente"; return 0; }
  if env -u CARTESIA_API_KEY "$VENVPY" "$instrumento" --cartella "$CARTELLA" --out "$out" >>"$LAVORO/collaudo_firma.log" 2>&1; then
    esito PASS "Collaudo della firma (13 prove + protezione asset)" "$(basename "$out")"
  else
    esito FAIL "Collaudo della firma non superato" "vedi $LAVORO/collaudo_firma.log"
    return 1
  fi
  return 0
}
'''


def main() -> None:
    testo = SORGENTE.read_text(encoding="utf-8")

    # ------------------------------------------------------------ 1. nomi
    testo = sostituisci(testo, "collaudo_installazione_3751.py", "collaudo_installazione_3751.py", None)
    testo = sostituisci(testo, "collaudo_3751", "collaudo_3752")
    testo = sostituisci(testo, "collaudo_installazione_3751.py", "collaudo_installazione_3752.py")
    testo = sostituisci(testo, "3.7.5.1", "3.7.5.2")

    # ------------------------------------------------------------ 2. costanti
    testo = sostituisci(
        testo,
        'DIAGNOSI_PRIMA=""\nDIAGNOSI_DOPO=""\n',
        'DIAGNOSI_PRIMA=""\nDIAGNOSI_DOPO=""\n'
        '#: 3.7.5.2 — diagnosi della firma prima e dopo (sola lettura)\n'
        'FIRMA_PRIMA=""\nFIRMA_DOPO=""\n',
    )

    # ------------------------------------------------------------ 3. funzioni
    testo = inserisci_prima(testo, "confronta_tipografia() { # diagnosi prima / diagnosi dopo", FUNZIONE_DIAGNOSI)

    # ------------------------------------------------------------ 4. sezione verifica
    testo = sostituisci(
        testo,
        'titolo "9" "Stili importati nei progetti esistenti (sola lettura)"\n'
        'diagnosi_tipografia "$LAVORO/tipografia_verifica.json" verifica\n'
        'DIAGNOSI_DOPO="$LAVORO/tipografia_verifica.json"\n',
        'titolo "9" "Stili importati nei progetti esistenti (sola lettura)"\n'
        'diagnosi_tipografia "$LAVORO/tipografia_verifica.json" verifica\n'
        'DIAGNOSI_DOPO="$LAVORO/tipografia_verifica.json"\n'
        'titolo "9-bis" "Firma sonora dei progetti (sola lettura)"\n'
        'diagnosi_firma "$LAVORO/firma_verifica.json" verifica\n'
        'collaudo_firma "$CARTELLA/tools/collaudo_3752/collaudo_firma_3752.py" "$LAVORO/collaudo_firma_verifica.json" || true\n',
    )

    # ------------------------------------------------------------ 5. prima/dopo
    testo = sostituisci(
        testo,
        '  DIAGNOSI_PRIMA="$LAVORO/tipografia_prima.json"\n'
        '  diagnosi_tipografia "$DIAGNOSI_PRIMA" prima\n',
        '  DIAGNOSI_PRIMA="$LAVORO/tipografia_prima.json"\n'
        '  diagnosi_tipografia "$DIAGNOSI_PRIMA" prima\n'
        '  FIRMA_PRIMA="$LAVORO/firma_prima.json"\n'
        '  diagnosi_firma "$FIRMA_PRIMA" prima\n',
    )
    testo = sostituisci(
        testo,
        '  DIAGNOSI_DOPO="$DATI/logs/aggiornamento_3.7.5.2/tipografia_progetti_${STAMP}.json"\n'
        '  diagnosi_tipografia "$DIAGNOSI_DOPO" dopo\n'
        '  confronta_tipografia\n',
        '  DIAGNOSI_DOPO="$DATI/logs/aggiornamento_3.7.5.2/tipografia_progetti_${STAMP}.json"\n'
        '  diagnosi_tipografia "$DIAGNOSI_DOPO" dopo\n'
        '  confronta_tipografia\n'
        '  FIRMA_DOPO="$DATI/logs/aggiornamento_3.7.5.2/firma_progetti_${STAMP}.json"\n'
        '  diagnosi_firma "$FIRMA_DOPO" dopo\n'
        '  confronta_firma\n'
        '  collaudo_firma "$CARTELLA/tools/collaudo_3752/collaudo_firma_3752.py" "$DATI/logs/aggiornamento_3.7.5.2/collaudo_firma_${STAMP}.json" || true\n',
    )

    # ------------------------------------------------------------ 6. collaudo installazione
    testo = sostituisci(
        testo,
        '"$coll/collaudo_installazione_3752.py"',
        '"$coll/collaudo_installazione_3752.py"',
        None,
    )

    DESTINAZIONE.write_text(testo, encoding="utf-8")
    DESTINAZIONE.chmod(0o755)
    print(f"scritto: {DESTINAZIONE} ({len(testo.splitlines())} righe)")


if __name__ == "__main__":
    main()
