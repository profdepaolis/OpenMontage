#!/usr/bin/env python3
"""Genera `aggiorna_kora_3.7.5.1.sh` dal suo predecessore 3.7.5, con le aggiunte
richieste per questa consegna.

Non si riscrive da zero un installer che ha già fatto una prova completa
(dry-run → migrazione → rollback) su un'installazione finta: si parte da quello
e si aggiungono, in punti dichiarati, quattro cose:

1. **protezione del backup stabile** `~/KORA_backup_3.7.5_20261218-222156`:
   impronta registrata all'inizio e confrontata alla fine, rifiuto di scriverci
   dentro, e nessun glob che possa pescarlo (i backup della 3.7.5.1 hanno
   prefisso `KORA_backup_3.7.5.1_`);
2. **impronta dei dati** prima e dopo: `kora_data` deve restare identica (i log
   dell'aggiornamento esclusi), cioè nessun progetto riscritto — Teaser 02
   compreso;
3. **diagnosi della tipografia dei progetti** (sola lettura) prima e dopo, con
   confronto: dice quali progetti hanno testi importati senza stile e vanno
   reimportati dal JSON;
4. **numeri e nomi della 3.7.5.1**: versione, archivio, cartelle di lavoro,
   collaudo dell'installazione.

Uso:  python3 tools/collaudo_3751/genera_installer_3751.py
"""

from __future__ import annotations

from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
SORGENTE = RADICE / "aggiorna_kora_3.7.5.sh"
DESTINAZIONE = RADICE / "aggiorna_kora_3.7.5.1.sh"


def sostituisci(testo: str, vecchio: str, nuovo: str, attese: int) -> str:
    quante = testo.count(vecchio)
    assert quante == attese, f"attese {attese} occorrenze di {vecchio!r}, trovate {quante}"
    return testo.replace(vecchio, nuovo)


def inserisci_dopo(testo: str, ancora: str, blocco: str, attese: int = 1) -> str:
    quante = testo.count(ancora)
    assert quante == attese, f"attese {attese} occorrenze di {ancora!r}, trovate {quante}"
    return testo.replace(ancora, ancora + blocco)


def main() -> None:
    testo = SORGENTE.read_text(encoding="utf-8")

    # ---------------------------------------------------------------- 1. nomi
    testo = sostituisci(
        testo,
        "for d in kora_studio lib tools pipeline_defs schemas skills styles; do",
        "for d in kora_studio lib tools pipeline_defs schemas skills styles tests; do",
        testo.count("for d in kora_studio lib tools pipeline_defs schemas skills styles; do"),
    )
    testo = sostituisci(testo, "3.7.5", "3.7.5.1", testo.count("3.7.5"))
    testo = sostituisci(testo, "collaudo_installazione_375.py", "collaudo_installazione_3751.py",
                        testo.count("collaudo_installazione_375.py"))

    # --------------------------------------------------- 2. costanti protette
    testo = inserisci_dopo(
        testo,
        'ZIP_NOME="KORA_3.7.5.1_aggiornamento_macOS_Intel.zip"\n',
        '#: il backup stabile della 3.7.5 già sul Mac: NON si scrive, NON si sposta,\n'
        '#: NON si cancella. Solo impronta prima e dopo, per dimostrarlo.\n'
        'BACKUP_STABILE="$HOME/KORA_backup_3.7.5_20261218-222156"\n'
        'IMPRONTA_BACKUP_STABILE=""\n'
        '#: impronta di kora_data (log esclusi) prima dell\'aggiornamento\n'
        'IMPRONTA_DATI_PRIMA=""\n'
        'DIAGNOSI_PRIMA=""\n'
        'DIAGNOSI_DOPO=""\n',
    )

    # --------------------------------------------------- 3. nuove funzioni
    testo = inserisci_dopo(
        testo,
        'conta() { find "$1" -type f 2>/dev/null | wc -l | tr -d \' \'; }\n',
        '''impronta_cartella() { # dir [escludi…] → sha256 di (percorso, dimensione, mtime)
  local dir="$1"; shift
  [ -d "$dir" ] || { printf ''; return 0; }
  "$VENVPY" - "$dir" "$@" <<'PY' 2>/dev/null
import hashlib, os, sys
radice, escludi = sys.argv[1], [e.strip("/") for e in sys.argv[2:]]
digest, voci = hashlib.sha256(), []
for base, cartelle, file in os.walk(radice):
    cartelle.sort(); file.sort()
    rel_base = os.path.relpath(base, radice)
    if rel_base != "." and any(rel_base == e or rel_base.startswith(e + "/") for e in escludi):
        cartelle[:] = []
        continue
    for nome in file:
        percorso = os.path.join(base, nome)
        rel = os.path.relpath(percorso, radice)
        if any(rel == e or rel.startswith(e + "/") for e in escludi):
            continue
        # i file temporanei di SQLite (-wal, -shm, -journal) non sono dati:
        # una lettura in sola lettura può crearli, e non sono un progetto
        if rel.endswith(("-wal", "-shm", "-journal")):
            continue
        try:
            st = os.stat(percorso)
            voci.append("%s\\t%d\\t%d" % (rel, st.st_size, int(st.st_mtime)))
        except OSError:
            voci.append(rel + "\\t?")
voci.sort()
digest.update("\\n".join(voci).encode("utf-8"))
print(digest.hexdigest())
PY
}
verifica_backup_stabile() { # registra la prima volta, confronta poi
  local ora
  if [ ! -d "$BACKUP_STABILE" ]; then
    esito WARN "Backup stabile 3.7.5 non trovato" "$(abbrevia "$BACKUP_STABILE"): niente da proteggere"
    return 0
  fi
  ora="$(impronta_cartella "$BACKUP_STABILE")"
  if [ -z "$IMPRONTA_BACKUP_STABILE" ]; then
    IMPRONTA_BACKUP_STABILE="$ora"
    esito PASS "Backup stabile 3.7.5 registrato (sola lettura)" "$(basename "$BACKUP_STABILE") · impronta ${ora:0:16}…"
  elif [ "$ora" = "$IMPRONTA_BACKUP_STABILE" ]; then
    esito PASS "Backup stabile 3.7.5 intatto" "impronta identica ${ora:0:16}… · nessun file toccato"
  else
    esito FAIL "Backup stabile 3.7.5 modificato" "prima ${IMPRONTA_BACKUP_STABILE:0:16}… · ora ${ora:0:16}…"
    return 1
  fi
}
diagnosi_tipografia() { # file_rapporto etichetta
  local out="$1" etichetta="$2" strumento="" testo
  mkdir -p "$(dirname "$out")"
  for strumento in "$CARTELLA/tools/collaudo_3751/diagnosi_progetti_tipografia.py" \\
                   "$CARTELLA/collaudo_3.7.5.1/diagnosi_progetti_tipografia.py" \\
                   "${SORGENTE:-}/collaudo/diagnosi_progetti_tipografia.py" \\
                   "$(cd "$(dirname "$0")" 2>/dev/null && pwd)/collaudo/diagnosi_progetti_tipografia.py"; do
    [ -f "$strumento" ] && break
    strumento=""
  done
  if [ -z "$strumento" ]; then
    esito WARN "Stili importati nei progetti ($etichetta)" "strumento di diagnosi non trovato"
    return 0
  fi
  if testo="$(env -u CARTESIA_API_KEY "$VENVPY" "$strumento" --db "$DB" --out "$out" --cartella "$CARTELLA" 2>"$LAVORO/diagnosi_$etichetta.log")"; then
    printf '%s\\n' "$testo" | grep -v '^ *$' | sed 's/^/   ·  /'
    esito PASS "Stili importati nei progetti ($etichetta, sola lettura)" "$(basename "$out")"
    return 0
  fi
  esito WARN "Diagnosi della tipografia ($etichetta) non riuscita" "vedi $LAVORO/diagnosi_$etichetta.log"
  return 0
}
confronta_tipografia() { # diagnosi prima / diagnosi dopo
  local verdetto
  if [ ! -s "${DIAGNOSI_PRIMA:-}" ] || [ ! -s "${DIAGNOSI_DOPO:-}" ]; then
    esito WARN "Confronto dei progetti prima/dopo" "rapporti di diagnosi mancanti"
    return 0
  fi
  verdetto="$("$VENVPY" - "$DIAGNOSI_PRIMA" "$DIAGNOSI_DOPO" <<'PY' 2>/dev/null
import json, sys
prima = json.load(open(sys.argv[1], encoding="utf-8")).get("progetti") or []
dopo = json.load(open(sys.argv[2], encoding="utf-8")).get("progetti") or []
print("identici" if prima == dopo else "diversi")
PY
)"
  if [ "$verdetto" = "identici" ]; then
    esito PASS "Progetti e stili identici prima e dopo" "nessun elemento riscritto dall'aggiornamento"
  else
    esito FAIL "I progetti risultano cambiati durante l'aggiornamento" "confronta i due rapporti di diagnosi"
  fi
}
''',
    )

    # ----------------------------- 4. guardia: il backup stabile non si tocca
    testo = inserisci_dopo(
        testo,
        '''  dir="$HOME/KORA_backup_${VERSIONE}_${etichetta}"\n''',
        '''  case "$dir" in
    "$BACKUP_STABILE"*)
      esito FAIL "Il backup stabile della 3.7.5 non si tocca" "$(abbrevia "$BACKUP_STABILE")"
      return 1 ;;
  esac
''',
    )

    # ------------------------- 5. verifica: protezione + diagnosi progetti
    testo = inserisci_dopo(
        testo,
        '''# ============================================== verifica: fermarsi qui è normale\n''',
        '''titolo "8" "Protezione del backup stabile 3.7.5"
verifica_backup_stabile
titolo "9" "Stili importati nei progetti esistenti (sola lettura)"
diagnosi_tipografia "$LAVORO/tipografia_verifica.json" verifica
DIAGNOSI_DOPO="$LAVORO/tipografia_verifica.json"

''',
    )

    # ---------------------- 6. applica: impronta dati + diagnosi PRIMA
    testo = inserisci_dopo(
        testo,
        '''  verifica_contenuto || { riepilogo; exit 1; }\n''',
        '''  titolo "9b" "Protezione del backup stabile 3.7.5 e impronta dei dati"
  verifica_backup_stabile
  IMPRONTA_DATI_PRIMA="$(impronta_cartella "$DATI" logs)"
  if [ -n "$IMPRONTA_DATI_PRIMA" ]; then
    esito PASS "Impronta di kora_data registrata (prima)" "progetti, esportazioni, materiali, firma · ${IMPRONTA_DATI_PRIMA:0:16}…"
  else
    esito WARN "Impronta di kora_data non calcolabile" "confronto prima/dopo non disponibile"
  fi
  PRIMA_DB_SHA=""
  [ -f "$DB" ] && PRIMA_DB_SHA="$(sha_file "$DB")"
  DIAGNOSI_PRIMA="$LAVORO/tipografia_prima.json"
  diagnosi_tipografia "$DIAGNOSI_PRIMA" prima

''',
    )

    # --------------------- 7. applica: confronto DATI e tipografia DOPO
    testo = inserisci_dopo(
        testo,
        '''  conserva || { ripristina_codice "$BACKUP_DIR" && echo "  Codice precedente ripristinato: kora_data non è stata toccata."; riepilogo; exit 1; }\n''',
        '''
  titolo "15b" "I progetti esistenti non sono stati riscritti"
  if [ -n "$IMPRONTA_DATI_PRIMA" ]; then
    IMPRONTA_DATI_DOPO="$(impronta_cartella "$DATI" logs)"
    if [ "$IMPRONTA_DATI_DOPO" = "$IMPRONTA_DATI_PRIMA" ]; then
      esito PASS "kora_data identica prima e dopo (log esclusi)" "${IMPRONTA_DATI_DOPO:0:16}… · nessun progetto toccato"
    else
      esito FAIL "kora_data è cambiata durante l'aggiornamento" "prima ${IMPRONTA_DATI_PRIMA:0:16}… · dopo ${IMPRONTA_DATI_DOPO:0:16}…"
    fi
  fi
  if [ -n "${PRIMA_DB_SHA:-}" ] && [ -f "$DB" ]; then
    if [ "$(sha_file "$DB")" = "$PRIMA_DB_SHA" ]; then
      esito PASS "Database identico byte per byte prima e dopo" "${PRIMA_DB_SHA:0:16}… · nessuna revisione scritta"
    else
      esito FAIL "Il database è cambiato durante l'aggiornamento" "prima ${PRIMA_DB_SHA:0:16}… · dopo $(sha_file "$DB" | cut -c1-16)…"
    fi
  fi
  DIAGNOSI_DOPO="$DATI/logs/aggiornamento_3.7.5.1/tipografia_progetti_${STAMP}.json"
  diagnosi_tipografia "$DIAGNOSI_DOPO" dopo
  confronta_tipografia
  verifica_backup_stabile

''',
    )

    # ------------------------------ 8. riepilogo: backup stabile e reimport
    testo = sostituisci(
        testo,
        '''  if [ "$FAIL" -gt 0 ]; then\n''',
        '''  if [ -n "${IMPRONTA_BACKUP_STABILE:-}" ]; then
    echo "   Backup stabile 3.7.5: $(abbrevia "$BACKUP_STABILE") — impronta ${IMPRONTA_BACKUP_STABILE:0:16}… (mai scritto)"
  fi
  if [ -n "${DIAGNOSI_DOPO:-}" ] && [ -f "$DIAGNOSI_DOPO" ]; then
    local da_reimportare
    da_reimportare="$("$VENVPY" - "$DIAGNOSI_DOPO" <<'PY' 2>/dev/null
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
voci = (d.get("riepilogo") or {}).get("da_reimportare") or []
print("; ".join(
    "%s — %d testi importati senza stile, %d dichiarati in forma piatta"
    % (v.get("titolo") or v.get("id"), v.get("importati_senza_stile") or 0, v.get("testi_dichiarati_non_canonici") or 0)
    for v in voci
))
PY
)"
    if [ -n "$da_reimportare" ]; then
      echo "   Da reimportare (stili persi prima della 3.7.5.1): $da_reimportare"
    else
      echo "   Progetti con stili importati: nessuno da reimportare."
    fi
  fi
  if [ "$FAIL" -gt 0 ]; then
''',
        1,
    )

    # --------------------------------------------- 9. uso() robusto
    testo = sostituisci(
        testo,
        '''uso() { sed -n '2,44p' "$0" | sed 's/^#  \\{0,1\\}//'; }\n''',
        '''uso() { awk 'NR>1 && /^set -uo pipefail/{exit} NR>1{sub(/^#  ?/,""); print}' "$0"; }\n''',
        1,
    )

    DESTINAZIONE.write_text(testo, encoding="utf-8")
    DESTINAZIONE.chmod(0o755)
    print(f"scritto: {DESTINAZIONE} · {len(testo.splitlines())} righe")


if __name__ == "__main__":
    main()
