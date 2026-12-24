# RC5.2 · Istruzioni Mac Intel per il solo audit diagnostico

Questo documento sostituisce, **per il pacchetto diagnostico**, le macrofasi di aggiornamento e render della RC5.2. Non eseguire l'installer e non eseguire un rollback per usare questi strumenti.

## 1. Scompatto e controllo dell'integrità

Scompatta lo ZIP in una cartella a piacere e imposta `PACCHETTO` sulla cartella contenente `collaudo/` e `documenti/`.

```bash
cd "$PACCHETTO"
shasum -a 256 -c SHA256SUMS
shasum -a 256 -c MANIFEST_STRUMENTI_SHA256.txt
```

Entrambi i controlli devono terminare senza errori. `MANIFEST_STRUMENTI_SHA256.txt` copre i cinque strumenti diagnostici; `SHA256SUMS` copre anche documenti ed evidenze.

## 2. Prerequisiti già presenti sul Mac

- Bash 3.2 per eseguire il wrapper;
- Python 3 con SQLite;
- per leggere l'MP4: PyAV già installato nell'interprete scelto;
- per la diagnostica della firma: PyAV e NumPy già installati;
- le evidenze RC5.1, il database della copia e il database canonico già presenti.

Il pacchetto non installa Python, PyAV, NumPy, FFmpeg o KORA Studio. Se una dipendenza manca, non vengono simulati risultati: l'audit segnala la prova non eseguita o non superata.

## 3. Comando cumulativo

Imposta `SESSA` sul percorso della sessione RC5.1 esistente. Non è necessario e non va eseguito alcun reset, una nuova copia o un nuovo render.

```bash
bash "$PACCHETTO/collaudo/audit_pre_rollback_3753.sh" \
  --installazione "$SESSA/copia/installazione" \
  --evidenze "$SESSA/evidenze" \
  --db "$SESSA/copia/installazione/kora_data/kora_studio.db" \
  --db-originale "$HOME/Documents/Kora Studio Light/kora_data/kora_studio.db" \
  --render-json "$SESSA/evidenze/render_reale.json" \
  --cartella-progetto "$SESSA/copia/installazione/kora_data/projects/prj_62154ab84c" \
  --workdir "$SESSA/audit_pre_rollback" \
  --out "$SESSA/audit_pre_rollback/audit_pre_rollback.json"
```

Il wrapper usa valori fissi `prj_62154ab84c`, `job_6f0ec873a9` e `prj_0614530f2c`. Se l'interprete dell'installazione è in un percorso diverso, aggiungi al comando l'opzione `--python "$HOME/Documents/Kora Studio Light/.venv/bin/python"`.

Non aggiungere `--reale`, `--rollback`, `--applica` o qualsiasi opzione di aggiornamento: il wrapper diagnostico non le accetta.

## 4. Lettura del risultato

Il rapporto principale è:

```text
$SESSA/audit_pre_rollback/audit_pre_rollback.json
```

Conserva anche `analisi_stadi.json`, `firma_diagnostica.json` (se presente), `bash32.json` e `log/`. Le copie SQLite sono dentro `audit_pre_rollback/db/`; i database originali restano in sola lettura e le loro impronte main/WAL/SHM sono confrontate prima e dopo.

- `0`: nessuna prova FAIL o NOT_TESTED;
- `1`: almeno un FAIL;
- `2`: almeno un NOT_TESTED.

Un esito `NOT_TESTED` per MP4, asset, job o database non è un PASS. Un FAIL di identità impedisce di usare il rapporto come analisi del job richiesto.

## 5. Cosa non fare

Non reinstalla KORA Studio, non avvia il renderer, non esegue rollback, non modifica i database originali, non chiama provider esterni e non cancella le evidenze depositate. I test sintetici inclusi nei rapporti non sono prove reali di fotogrammi, audio, rete o rollback sul Mac.
