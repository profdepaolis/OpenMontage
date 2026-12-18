# 07 — Aggiornamento della tua installazione Mac Intel (3.7.5 sul posto)

Questo documento riguarda **la tua installazione reale**:

```
~/Documents/Kora Studio Light
   kora_studio/   kora_data/   assets/   .venv/ (Python 3.12.10)   start.sh
   config.yaml    .env        .kora_master.key
```

L'installer `installa_3.7.5.command` era pensato per un'installazione *nuova*
(`<destinazione>/app` + `venv`), quindi **non è quello giusto** per te: creerebbe
una seconda installazione accanto alla tua. L'aggiornamento dedicato è
`aggiorna_kora_3.7.5.sh`: **sostituisce il codice dentro la cartella che hai già**,
riusa la tua `.venv` e non tocca dati, materiali, credenziali e firma.

## I tre comandi

```bash
cd ~/Downloads/KORA_3.7.5_aggiornamento_macOS_Intel
bash aggiorna_kora_3.7.5.sh --verifica      # 1. controlla, non modifica niente
bash aggiorna_kora_3.7.5.sh --applica       # 2. backup + codice nuovo + dry-run
bash aggiorna_kora_3.7.5.sh --migra --approva   # 3. solo dopo aver letto il rapporto
```

Se la cartella dell'installazione ha un nome diverso:
`--cartella "/percorso/Kora Studio Light"`.

## Che cosa fa ciascuna modalità

| modalità | che cosa succede | scrive? |
| --- | --- | --- |
| `--verifica` | controlla installazione, `.venv`, dipendenze, database, firma, progetto, interfaccia e **il processo in ascolto sulla porta 8020**; scrive un rapporto JSON in `~/KORA_verifica_3.7.5_<data>.json` | solo il rapporto |
| `--backup` | copia verificata di codice, dati, progetti, materiali, configurazioni e firma in `~/KORA_backup_3.7.5_<data>` | solo il backup |
| `--applica` | chiude il backend, **backup verificato**, sostituisce il codice sul posto, verifica i moduli, riavvia sulla 8020, esegue il collaudo e produce il **dry-run** della migrazione | codice + backup + log |
| `--migra` | mostra il rapporto del dry-run, ricontrolla che il progetto sia ancora quello, e **senza `--approva` non scrive nulla** | niente |
| `--migra --approva` | applica la migrazione con giornale su file, dopo aver verificato revisione e impronta | database del progetto |
| `--collaudo` | collaudo dell'installazione con `.venv/bin/python` e le fixture incluse | niente |
| `--rollback` | rimette il codice del backup | codice |
| `--rollback --ripristina-dati` | rimette anche `kora_data`: la cartella attuale viene **spostata**, mai cancellata | codice + dati |

Codici di uscita: `0` tutto PASS · `1` errore bloccante · `2` PASS con avvisi ·
`3` migrazione rifiutata perché il progetto è cambiato dopo il dry-run.

## I dieci punti richiesti, uno per uno

1. **`--verifica`** — controllo non distruttivo di installazione, `.venv`,
   dipendenze, database, firma, interfaccia e processo sulla porta 8020;
   rapporto JSON con tutte le prove.
2. **Backup completo verificato** — archivio del codice, archivio di `kora_data`
   (progetti, esportazioni, materiali, firma), **copia calda del database con
   l'API di SQLite** e `integrity_check`, copia di `.env`, `config.yaml`,
   `.kora_master.key`; il backup si rilegge per verificarlo e, se non si apre,
   l'aggiornamento si ferma **prima** di toccare qualsiasi cosa. Dopo la
   sostituzione del codice viene prodotto anche il backup nel formato di
   `manutenzione` (`dati/` + `manifest_backup.json`), quello che serve alla
   migrazione.
3. **`--applica`: sostituzione controllata, nessuna seconda installazione** — le
   cartelle del codice (`kora_studio`, `lib`, `tools`, `pipeline_defs`,
   `schemas`, `skills`, `styles`) vengono preparate a fianco (`*.nuovo`),
   scambiate e la vecchia viene rimossa solo a copia riuscita; `kora_data`,
   `assets`, `.venv`, `.env`, `config.yaml` e chiavi **non vengono toccati**.
4. **`.venv` riusata, nessun aggiornamento indiscriminato** — nessun `pip
   install` implicito: si verificano solo i moduli (`yaml`, `pydantic`,
   `jsonschema`, `dotenv`, `PIL`, `numpy`, `requests`, `fastapi`, `uvicorn`).
   Se manca qualcosa lo script si ferma e lo dice; installa **solo su richiesta
   esplicita** con `--ripara-dipendenze`.
5. **Frontend già compilato incluso** — il pacchetto contiene
   `kora_studio/frontend/out` (47 file, `_next` compresa); dopo la copia si
   verifica che `index.html` ci sia.
6. **Processo effettivamente in esecuzione sulla 8020** — si cerca il PID in
   ascolto (`lsof`, `ss` o `pgrep`), si controlla che la sua directory di lavoro
   sia l'installazione, che risponda `/api/health`, che dichiari la versione
   3.7.5 e — la prova che conta — che l'impronta del modulo
   `kora_studio.agents.preferenze` **caricato nel processo** coincida con quella
   del file su disco (`/api/versione`).
7. **Dry-run di `prj_5a32d5e07a`** — `manutenzione dry-run` sul progetto, con
   rapporto JSON in `kora_data/logs/aggiornamento_3.7.5/`; **non** applica.
8. **Migrazione solo dopo approvazione** — `--migra` mostra il rapporto e si
   ferma; `--migra --approva` ricontrolla revisione e impronta e applica. Se nel
   frattempo il progetto è cambiato, rifiuta con codice `3`.
9. **Rollback completo** — codice (`codice.tar.gz`) e, con
   `--ripristina-dati`, anche i dati: `kora_data` attuale viene **spostata** in
   `kora_data.prima_del_ripristino_<data>`, niente viene cancellato.
10. **Collaudi con `.venv/bin/python` esplicito** — ogni chiamata dello script
    usa `"$CARTELLA/.venv/bin/python"`; il collaudo
    (`collaudo/collaudo_installazione_375.py`) come **prima prova** verifica di
    essere eseguito proprio da quell'interprete, e usa le fixture incluse
    (estratto di `prj_5a32d5e07a` e logo) per il ciclo completo
    dry-run → migrazione → rollback **su una copia** del database.

## Firma sonora, Cartesia, progetti, credenziali

- **Firma sonora**: lo script cerca l'asset con SHA-256
  `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`, ne
  confronta l'impronta prima e dopo ogni passo e **non scrive mai** in
  `kora_data/brand/sonic_signature`. Se la firma non è presente in una copia di
  prova, il passo è dichiarato «niente da confrontare» invece di essere finto.
- **Zero chiamate Cartesia**: backup, dry-run, migrazione e collaudo girano con
  `CARTESIA_API_KEY` **rimossa dall'ambiente** del sottoprocesso
  (`env -u CARTESIA_API_KEY`): se un percorso tentasse una chiamata,
  fallirebbe invece di spendere. Il collaudo verifica che la variabile non ci sia.
- **Nessun progetto cancellato**: la migrazione scrive una nuova revisione; il
  rollback sposta le cartelle, non le elimina; nessun comando esegue `rm` su
  `kora_data/projects`.
- **Nessuna modifica alle credenziali**: `.env` viene solo copiato nel backup e
  confrontato per impronta (SHA-256 prima/dopo), mai letto nel contenuto né
  riscritto; `config.yaml` idem.

## Impronta dell'archivio

L'SHA-256 dell'archivio **non** può essere scritto dentro l'archivio stesso
(cambierebbe il file): sta nel file
`KORA_3.7.5_aggiornamento_macOS_Intel.zip.sha256` accanto all'archivio, e viene
ripetuto nel messaggio di consegna. Dentro l'archivio, `SHA256SUMS` copre ogni
file del pacchetto e si verifica con `shasum -a 256 -c SHA256SUMS`.

## Come è stato provato (senza toccare il tuo Mac)

Su un'installazione **finta** con la stessa struttura (`kora_studio`,
`kora_data`, `assets`, `.venv`, `start.sh`, `.env`, `config.yaml`, database con
`prj_5a32d5e07a` alla revisione 61), partendo dal codice 3.7.4.3:

| passo | esito |
| --- | --- |
| `--verifica` | PASS 25 · FAIL 0 · WARN 6 (exit 2) |
| `--applica` | PASS 55 · FAIL 0 · WARN 8 · collaudo interno 15/15 · server riavviato sulla 8020 con il codice nuovo |
| `--migra` (senza approvazione) | nessuna scrittura, exit 0 |
| `--migra --approva` | migrazione applicata: revisione **61 → 62** |
| `--migra --approva` con lo stesso rapporto | **rifiutata**, exit **3** |
| `--rollback --ripristina-dati` | codice 3.7.4.3 e progetti di nuovo a revisione **61**, `kora_data` precedente conservata |

Trascrizione integrale: `evidenze/json/rehearsal_aggiornamento_375.txt`.

## Cose da sapere

- Il primo `--verifica` sull'installazione vera dichiarerà «Firma ufficiale non
  trovata» **solo** se l'asset non è nella cartella; se c'è, l'impronta viene
  confrontata con quella ufficiale.
- Se hai un processo KORA vecchio su un'altra porta, `--applica` chiude solo
  quello sulla 8020: chiudi l'altro prima di aggiornare.
- Il backend riparte **staccato** dal Terminale (`nohup`, `setsid` se c'è): la
  finestra torna libera e il server resta vivo.
- Tutto quello che lo script scrive è in `~/KORA_backup_3.7.5_*`,
  `~/KORA_verifica_3.7.5_*.json` e `kora_data/logs/aggiornamento_3.7.5/`.
