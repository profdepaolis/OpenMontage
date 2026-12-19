# 09 — Pacchetto di aggiornamento per macOS Intel

Questo documento descrive l'archivio **esatto** che viene distribuito e come si
verifica. Non sta dentro lo ZIP: dichiara l'impronta dello ZIP, e un file che
contiene la propria impronta non può esistere (cambiarla cambierebbe il file).

## L'archivio

```
nome:   KORA_3.7.5.1_aggiornamento_macOS_Intel.zip
byte:   3556103
sha256: 35ddfe393e633a5d027dacefb14bb8f718672277d07a42752dd43c2e8f83de18
```

Accanto all'archivio, sul Drive e nel repository, c'è `…zip.sha256` con la stessa
impronta nel formato di `sha256sum` (quindi verificabile con `-c`).

### Comandi di verifica (macOS)

```bash
cd ~/Downloads

# 1. impronta e dimensione: devono coincidere con i valori qui sopra
shasum -a 256 KORA_3.7.5.1_aggiornamento_macOS_Intel.zip
wc -c < KORA_3.7.5.1_aggiornamento_macOS_Intel.zip

# 2. archivio integro
unzip -tq KORA_3.7.5.1_aggiornamento_macOS_Intel.zip | tail -1

# 3. impronte dei 966 file interni
unzip -q KORA_3.7.5.1_aggiornamento_macOS_Intel.zip
cd KORA_3.7.5.1_aggiornamento_macOS_Intel
shasum -a 256 -c SHA256SUMS | grep -v ': OK$'    # nessuna riga = tutto ok
cat VERSIONE                                     # 3.7.5.1
```

Gli stessi tre controlli sono automatizzati:

```bash
bash tools/collaudo_3751/verifica_archivio.sh   # dal repository
```

## Che cosa c'è dentro

Prefisso unico `KORA_3.7.5.1_aggiornamento_macOS_Intel/`:

| percorso | contenuto |
| --- | --- |
| `app/kora_studio/` | il motore, **compresa l'interfaccia compilata** `frontend/out` (nessun `npm` sul tuo Mac) |
| `app/lib`, `app/pipeline_defs`, `app/schemas`, `app/skills`, `app/styles` | il resto del codice che viene sostituito sul posto |
| `app/tools/collaudo_3751/` | collaudo a 32 prove, diagnosi dei progetti, generatore dell'installer, verifica dell'archivio |
| `app/tests/kora_studio/` | la suite completa, con le fixture: le prove viaggiano con il codice |
| `collaudo/collaudo_installazione_3751.py` | collaudo dell'installazione, da eseguire con la **tua** `.venv` |
| `collaudo/diagnosi_progetti_tipografia.py` | quali progetti hanno testi importati senza stile (sola lettura) |
| `collaudo/fixtures/` | estratto di `prj_5a32d5e07a`, logo KORA, Teaser 02 ricostruito (`teaser02_contratto.json`) |
| `documenti/` | i documenti 00–08, 10, 11 e la **specifica JSON autonoma** `SPEC_JSON_3.7.5.1.md` |
| `aggiorna_kora_3.7.5.1.sh` | l'installer (identico a quello del repository: l'impronta è confrontata) |
| `VERSIONE` | `3.7.5.1` |
| `SHA256SUMS` | impronta SHA-256 di ognuno dei 966 file |

Non c'è dentro: `kora_data`, `assets`, `.venv`, `node_modules`, cache, né alcun
file audio/video. La verifica dell'archivio lo controlla esplicitamente.

## L'installer: otto richieste, otto risposte

```bash
bash aggiorna_kora_3.7.5.1.sh --verifica     # 1. controlla, non modifica
bash aggiorna_kora_3.7.5.1.sh --applica      # 2. backup + codice nuovo + collaudo + dry-run
bash aggiorna_kora_3.7.5.1.sh --migra        #    rapporto, nessuna scrittura
bash aggiorna_kora_3.7.5.1.sh --migra --approva
bash aggiorna_kora_3.7.5.1.sh --rollback [--ripristina-dati]
```

| richiesta | come è soddisfatta | dove si vede |
| --- | --- | --- |
| 1. aggiornamento dell'installazione esistente in `~/Documents/Kora Studio Light` | sostituzione **sul posto**: nessuna seconda installazione, nessun `<destinazione>/app` | sezione 12 «Sostituzione del codice sul posto» |
| 2. verifica preliminare | sezioni 1–7: cartelle, `.venv`, moduli, database (`integrity_check`), credenziali, firma, processo sulla 8020, interfaccia | `--verifica`, rapporto JSON |
| 2. backup completo **verificato** | `codice.tar.gz` + `dati.tar.gz` + copia calda del database con l'API di SQLite + `.env`/`config.yaml`/chiavi; poi il backup viene **riletto** e si ferma tutto se non si apre | sezione 11, `MANIFEST.txt` |
| 2. aggiornamento conservativo | cartelle preparate a fianco (`*.nuovo`), scambiate, vecchie rimosse solo a copia riuscita; al primo FAIL il codice precedente torna da solo | sezioni 12–13 |
| 2. `.venv` riusata | ogni comando usa `"$CARTELLA/.venv/bin/python"`; nessun `venv` creato | sezione 2 |
| 2. nessun aggiornamento non necessario delle dipendenze | si **importano** i moduli e basta; `pip install` solo con `--ripara-dipendenze` esplicito | sezione 3 e 13 |
| 2. rollback di codice **e dati** | `--rollback` (codice) e `--rollback --ripristina-dati` (anche `kora_data`, che viene **spostata**, mai cancellata) | sezione 19 |
| 3. tutti i collaudi, le fixture, il frontend compilato | `app/tests/` completo, `collaudo/` con fixture, `app/kora_studio/frontend/out` (47 file) | `verifica_archivio.sh`, 21 controlli |
| 3. verifica dell'archivio esatto distribuito | `verifica_archivio.sh`: impronta, `.sha256`, `unzip -t`, `SHA256SUMS`, presenza dei pezzi, script identico al repository, niente file vietati | `evidenze/pacchetto/verifica_archivio.txt` |
| 4. protezione del backup stabile | `~/KORA_backup_3.7.5_20261218-222156`: impronta registrata all'inizio e riconfrontata **tre volte**, rifiuto di scriverci dentro, e i backup della 3.7.5.1 hanno prefisso diverso (`KORA_backup_3.7.5.1_*`) quindi nessun glob può pescarlo | sezioni 8, 9b, 15b |
| 5. Teaser 02 non alterato | impronta SHA-256 di tutta `kora_data` e del database, prima e dopo, più la diagnosi dei progetti prima e dopo | sezione 15b, documento `11_…` |
| 6. specifica JSON autonoma | `documenti/SPEC_JSON_3.7.5.1.md`, più copia nella consegna e sul Drive | documento 09 (questo), cartella Drive |
| 8. nessuna installazione automatica, nessuna chiamata a Cartesia, firma intatta | nessun comando si esegue senza che tu lo scriva; ogni sottoprocesso gira con `env -u CARTESIA_API_KEY`; la firma è solo letta e confrontata con `d7d6ebae…52b2` | sezioni 11–16 |

Codici di uscita: `0` tutto PASS · `1` errore bloccante (installazione riportata
com'era) · `2` PASS con avvisi · `3` migrazione rifiutata perché il progetto è
cambiato dopo il dry-run.

## La prova eseguita qui (installazione finta, stessa struttura)

| passo | esito |
| --- | --- |
| `verifica_archivio.sh` sul file distribuito | **PASS 21 · FAIL 0**, `SHA256SUMS` 966/966 |
| `--verifica` | exit `2` (PASS con avvisi: non macOS, niente ffmpeg, backend spento) |
| `--applica --no-avvio` con **questo** ZIP | exit `0` · **PASS 55 · FAIL 0 · WARN 8** · collaudo interno 23/23 · dry-run `scrive: false` |
| `kora_data` dopo `--applica` | **identica** (SHA-256, log esclusi) |
| `kora_studio.db` dopo `--applica` | **identico byte per byte** |
| backup stabile 3.7.5 | **impronta identica**, mai toccato |
| suite inclusa dentro l'installazione aggiornata | `18 passed` (le prove della 3.7.5.1) |
| `--rollback` | codice di nuovo `3.7.5`, dati intatti |

Trascrizioni complete: `evidenze/pacchetto/`.

## Cose da sapere

- **Niente si installa da solo**: scaricare lo ZIP non cambia niente sul tuo Mac.
  L'aggiornamento avviene solo quando scrivi `--applica`.
- **Il backup stabile è intoccabile**: se anche volessi usarlo come destinazione,
  l'installer rifiuta (`FAIL`), e il suo nome non è compatibile con i glob che
  scelgono il backup da usare.
- **La migrazione dei testi è un passo separato e facoltativo**: `--applica` fa
  solo il dry-run. Il progetto resta alla revisione che ha.
- **Il primo `--verifica` scrive un solo file**: il rapporto
  `~/KORA_verifica_3.7.5.1_<data>.json`.
- **Se qualcosa va storto**: lo script rimette da solo il codice precedente; se
  vuoi tornare indietro a collaudo finito, `--rollback` (e `--ripristina-dati`
  se vuoi anche i dati di prima).
