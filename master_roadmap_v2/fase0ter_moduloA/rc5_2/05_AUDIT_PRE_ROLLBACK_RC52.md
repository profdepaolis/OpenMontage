# RC5.2 · Audit diagnostico pre-rollback

**Ambito:** analisi delle evidenze RC5.1 già presenti sul Mac Intel.
**Non è una release applicativa** e non contiene installer, codice applicativo o istruzioni di aggiornamento.

Il pacchetto contiene solo `audit_pre_rollback_3753.sh`, `audit_pre_rollback_3753.py`, `analisi_stadi_3753.py`, `firma_diagnostica_3753.py` e `verifica_bash32_3753.py`, oltre a documenti ed evidenze. Non include il renderer, la riallocazione, il verificatore di sonde di rete o il rollback: non sono necessari per questo comando e alcuni modificherebbero i dati.

## Identità dell'analisi

Il wrapper fissa sempre questi valori, senza opzioni che possano cambiarli:

| ruolo | identificativo |
|---|---|
| progetto duplicato RC5.1 | `prj_62154ab84c` |
| job RC5.1 | `job_6f0ec873a9` |
| progetto canonico di riferimento | `prj_0614530f2c` |

L'audit controlla che il JSON del render dichiari **tutti e tre** gli identificativi. Se uno manca, l'esito è `NOT_TESTED`; se uno è diverso, è `FAIL`. Un ID trovato soltanto in un messaggio grezzo non viene accettato come identità strutturata.

## Che cosa fa

1. legge il `render_reale.json` già presente;
2. apre le sorgenti SQLite in modalità `mode=ro` e crea copie coerenti con `sqlite3.backup`, senza scrivere nei database originali;
3. confronta le impronte SHA-256 di main/WAL/SHM prima e dopo;
4. analizza storyboard, cache, MP4, QC, manifest ed export con `analisi_stadi_3753.py`;
5. se asset e mix sono disponibili, esegue la diagnostica della firma con `firma_diagnostica_3753.py`;
6. verifica la compatibilità Bash 3.2 degli script inclusi nel pacchetto;
7. scrive un rapporto JSON con esiti, fonti e percorsi delle copie.

Il comando **non reinstalla KORA Studio, non rende, non esegue rollback, non modifica i database originali e non chiama provider esterni**. I processi figlio ricevono credenziali escluse e proxy locali chiusi come difesa aggiuntiva; i proxy non sono una prova di blocco della rete.

## Un comando cumulativo per Mac Intel

Dopo aver scompattato il pacchetto, imposta `PACCHETTO` sulla cartella estratta e `SESSA` sul percorso della sessione RC5.1 già esistente (quella che contiene `evidenze/render_reale.json` e `copia/installazione`). Non serve creare una nuova sessione.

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

Il wrapper sceglie automaticamente un interprete già presente nella copia, altrimenti `python3`. Se serve esplicitamente l'interprete dell'installazione RC5.1, aggiungere `--python "$HOME/Documents/Kora Studio Light/.venv/bin/python"` al comando. Non installare o aggiornare PyAV/NumPy: senza dipendenze già presenti le misure non vengono inventate.

Se l'evidenza non contiene il percorso dell'MP4, il wrapper cerca un unico MP4 nella cartella del progetto; se non lo trova, dichiara `NOT_TESTED`. Se ci sono più asset candidati per la firma, non ne sceglie uno arbitrariamente. Per indirizzare esplicitamente i file si possono aggiungere `--mp4 FILE` e `--asset-firma FILE`.

## File prodotti

Nella directory `--workdir`:

- `audit_pre_rollback.json` (o il file indicato da `--out`): rapporto aggregato;
- `db/sessione.db` e `db/originale.db`: copie SQLite per l'analisi;
- `analisi_stadi.json`: catena per stadi con atteso e misurato;
- `firma_diagnostica.json`: solo se asset e MP4 sono presenti;
- `bash32.json`: risultato del controllo Bash 3.2;
- `log/`: output dei soli strumenti diagnostici.

Le copie e i rapporti non sostituiscono le evidenze originali. Non cancellare né sovrascrivere le cartelle RC5.1.

## Esiti e limiti delle prove

- `PASS`: prova eseguita su questo ambiente e superata;
- `FAIL`: prova eseguita e non superata;
- `WARN`: esito con limitazione dichiarata;
- `NOT_TESTED`: prerequisito o evidenza assente; **non è un PASS**.

I codici di uscita dell'audit sono `0` senza FAIL/NOT_TESTED, `1` con almeno un FAIL e `2` con almeno un NOT_TESTED. Un FAIL di QC o di un altro stadio non viene nascosto.

Le 75 prove della selezione RC5.1/RC5.2 e i fixture SQLite/MP4/audio sono test sintetici o di laboratorio. **Non sono evidenze reali sul Mac** per fotogrammi, audio, rete o rollback. Nessun nuovo PASS reale per queste voci è dichiarato in questa consegna. Il comando serve a leggere le evidenze reali già esistenti, non a creare una nuova prova di render o di rollback.
