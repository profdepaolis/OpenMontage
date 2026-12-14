# ROLLBACK — dalla 3.7.2 alla 3.7.1

## Perché è semplice

La 3.7.2 **non migra il database**: le preferenze restano nello stesso `~/.kora/preferences.json` e il
nuovo impianto tipografico sta nei campi `tipografia`. La 3.7.1 li ignora. Non c'è schema nuovo, non ci
sono colonne aggiunte, non c'è conversione irreversibile.

## Procedura

1. **Fermare** il processo (Ctrl+C nella finestra di `start.sh`).
2. **Ripristinare le preferenze** dal backup creato dall'installazione:
   ```bash
   ls ~/.kora/ | grep backup            # trova backup_AAAAMMGG-HHMM
   cp ~/.kora/backup_<data>/preferences.json ~/.kora/preferences.json
   ```
3. **Rimettere il codice 3.7.1** nella cartella di lavoro (la cartella precedente o il pacchetto della
   3.7.1) e ripetere `source .venv/bin/activate && pip install -r kora_studio/requirements.txt`.
4. **Ricompilare il pannello**: `cd kora_studio/frontend && npm ci && npm run build`.
5. **Riavviare** con `./start.sh`.

## Cosa si perde e cosa no

| Perde | Non perde |
|---|---|
| i preset tipografici salvati (restano nel JSON ma la 3.7.1 non li legge) | i progetti Reel |
| la vista dello Studio tipografico | i video esportati |
| il contrasto misurato sul video (funzione nuova) | la firma sonora, se approvata |

Per ripristinare i preset dopo un ritorno alla 3.7.1 basta esportarli prima (`export` dal pannello).

## Cosa non è stato verificato

Il rollback **non è stato eseguito** durante l'audit: nessun Mac disponibile e nessuna installazione
precedente della 3.7.1 su questa macchina. La procedura è scritta leggendo il codice (nessuna migrazione
presente) e dichiarata **PARTIAL** al capitolo 14.

## Ripristino di emergenza del solo file delle preferenze

```bash
python3 - <<'PY'
import json, pathlib
p = pathlib.Path.home()/".kora"/"preferences.json"
d = json.loads(p.read_text())
# rimuove solo i campi nuovi, lascia tutto il resto
d.pop("tipografia", None)
p.write_text(json.dumps(d, ensure_ascii=False, indent=2))
print("campi 'tipografia' rimossi da", p)
PY
```
