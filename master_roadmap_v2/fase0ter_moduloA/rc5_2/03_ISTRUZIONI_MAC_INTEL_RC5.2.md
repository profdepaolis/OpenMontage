# RC5.2 · Istruzioni di collaudo su Mac Intel

Un comando per macrofase, nessuna sequenza incollata, nessun intervento manuale correttivo, **compatibile con Bash 3.2** (il `bash` di macOS, 3.2.57). Nessun comando installa o aggiorna dipendenze e nessuno scarica nulla.

Il pacchetto si scompatta in una cartella a piacere. Chiamiamo `PACCHETTO` quella cartella:

```bash
PACCHETTO="$HOME/Desktop/KORA_3.7.5.3_rc5.2"     # la cartella del pacchetto scompattato
```

I comandi usano il `python3` di sistema solo per gli strumenti di collaudo; il prodotto gira con l'interprete della copia. Se il tuo Mac non ha `python3`, usa quello dell'installazione: `"$HOME/Documents/Kora Studio Light/.venv/bin/python"` al posto di `python3` in ogni comando.

---

## Macrofase 1 · copia autonoma, HOME dedicata, rialocazione verificata, rete chiusa

```bash
bash "$PACCHETTO/collaudo/collaudo_isolamento_3753.sh" --macro 1 \
  --installazione "$HOME/Documents/Kora Studio Light" \
  --zip "$PACCHETTO/KORA_3.7.5.3_aggiornamento_macOS_Intel_rc5.2.zip" \
  --progetto prj_0614530f2c
```

Nuovo in RC5.2: dopo la copia, i riferimenti al percorso di origine vengono cercati in **file, metadati e database**, riscritti e **ricercati di nuovo**; le credenziali vengono azzerate nella copia (con backup in `.rilocalizza_backup/`) e nel rapporto si legge **solo il nome**. Due esiti nuovi:

- `PASS Riallocazione verificata su file, metadati e database`
- `PASS Ambiente a credenziali escluse · azzerate nella copia: <nomi> (valori mai letti)`

Se compare `FAIL Riallocazione incompleta`, il dettaglio è in `evidenze/rilocalizzazione.json`: non proseguire, la copia non è isolata.

Annota il percorso della sessione stampato alla fine (o in `--sessione`). Da qui in poi:

```bash
SESSA="$HOME/KORA_COLLAUDO_<data>"      # percorso stampato dalla macrofase 1
```

## Macrofase 2 · aggiornamento sulla copia

```bash
bash "$PACCHETTO/collaudo/collaudo_isolamento_3753.sh" --macro 2 --sessione "$SESSA"
```

Backup dentro la sessione, `--no-avvio`. Esito atteso con `exit 0` o `exit 2` (avvisi): il secondo non è un PASS — leggi gli avvisi.

## Macrofase 3 · suite del prodotto sulla copia

```bash
bash "$PACCHETTO/collaudo/collaudo_isolamento_3753.sh" --macro 3 --sessione "$SESSA"
```

Il giudizio si dà **per identità di test**: `evidenze/junit_macrofase3.xml` si confronta con la baseline (`confronta_junit.py`). `test_v3742_tipografia_manuale` fallisce anche su `c774661`: non è una regressione.

## Macrofase 4 · render vero su copia del progetto

```bash
bash "$PACCHETTO/collaudo/collaudo_isolamento_3753.sh" --macro 4 --sessione "$SESSA" \
  --progetto prj_0614530f2c
```

La macrofase duplica il progetto cinematografico nella copia e rende. Se il logo non viene trovato, il job resta `Richiede intervento · Logo originale KORA non trovato`: è un esito motivato, riportalo com'è — non aggiungere il logo a mano.

## Macrofase 5 · rollback esplicito

```bash
bash "$PACCHETTO/collaudo/collaudo_isolamento_3753.sh" --macro 5 --sessione "$SESSA" --backup "$SESSA/backups/<backup scelto>"
```

Senza `--backup` la macrofase **elenca** i backup della sessione e si ferma: non esiste una selezione implicita, e nessun backup viene cancellato.

## Macrofase 6 · evidenze e prove di non regressione dell'originale

```bash
bash "$PACCHETTO/collaudo/collaudo_isolamento_3753.sh" --macro 6 --sessione "$SESSA"
```

Indice, impronte SHA-256, verifica che l'installazione originale non sia cambiata.

## Macrofase 7 · analisi indipendente (nuova)

```bash
bash "$PACCHETTO/collaudo/collaudo_isolamento_3753.sh" --macro 7 --sessione "$SESSA" \
  --progetto prj_0614530f2c
```

È la macrofase che risponde alle domande rimaste aperte dalla RC5.1. Produce:

- `evidenze/analisi_stadi.json` — catena per stadi con **atteso e misurato**: storyboard (scene, fotogrammi, fps) → cache (per clip: `frame_attesi`, `frame_decodificati`) → MP4 (fotogrammi, fps, durata video e audio, formato) → QC → manifest (eseguibili, render, export) → revisioni → riferimenti assoluti residui;
- `evidenze/firma_diagnostica.json` — se asset e mix sono presenti: SHA-256 e durata dell'asset, finestra dichiarata dal manifest, **ρ** (la firma si riconosce) e **SNR** (emerge dalla musica). Se asset o mix non si trovano, l'esito è `NOT_TESTED`, mai un PASS.

Se il video è altrove, indicarlo: `--mp4 "/percorso/video.mp4"`.

### Come leggere il numero che conta

Nella riga `Fotogrammi (A-RC51-07)` trovi per esempio `298 decodificati su 625 dichiarati (47,7 %)`. Accanto, la riga `Cache delle scene` dice quante clip hanno `frame_decodificati` minore di `frame_attesi`. Tre casi:

| quadro | lettura |
|---|---|
| cache completa, MP4 corto | il difetto è nel montaggio/concat o nella frequenza: guarda `Frequenza` e `Durata video` |
| cache incompleta | le clip nascono incomplete: guarda `KORA_ACCETTA_CLIP_INCOMPLETE` nell'ambiente e il log del job |
| storyboard in archivio con meno fotogrammi del previsto | il difetto è a monte del render: il progetto duplicato non ha la timeline originale |

La risposta va riportata **con i numeri**, non con un'opinione.

---

## Cosa rimandare

Non serve nessun altro dato oltre a: i sette rapporti di macrofase (`evidenze/`), il `render_reale.json`, l'`analisi_stadi.json`, la `firma_diagnostica.json`, il JUnit della macrofase 3 e il video finale. Nessun database completo, nessuna credenziale, nessun asset riservato.

## Se qualcosa va storto

- **qualsiasi macrofase**: il rapporto è già scritto in `evidenze/`, anche in caso di FAIL. Conservalo;
- **installer con `exit 2`**: PASS con avvisi — non è un FAIL, ma non è nemmeno un PASS pulito;
- **`bash: command not found: python3`**: usa l'interprete dell'installazione (vedi inizio);
- **`Riallocazione incompleta`**: non proseguire alla macrofase 2; riporta `evidenze/rilocalizzazione.json`.

Rollback completo: `04_ROLLBACK_ESPLICITO_RC5.2.md`.
