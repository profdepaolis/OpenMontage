# RC5 — collaudo cumulativo: **una fase, un comando**

Nessuna sequenza da incollare, nessun `&&`, nessuna cartella da preparare a mano.
Ogni fase è autosufficiente, non installa nulla, non scarica nulla, non chiama
servizi a pagamento e non scrive nell'installazione protetta.

```bash
cd "$HOME/Documents/Kora Studio Light/tools/collaudo_3753"   # oppure dove sta lo strumento
```

## Fase 0 — ambiente

```bash
bash collaudo_cumulativo_3753.sh --fase 0
```

Che cosa guarda: interprete Python, pytest (WARN se assente), **FFmpeg trovato
dal motore** (non dal PATH: `find_ffmpeg()` è la fonte di verità), `ffprobe`
(WARN se assente: il motore usa PyAV), versione dichiarata, spazio libero,
impronte dei dati in sola lettura, strumenti presenti.

Esito atteso su questa macchina: `PASS 7 · FAIL 0 · WARN 2 · NOT_TESTED 0`
(avvisi: `ffprobe assente`, `ffmpeg non nel PATH`).

## Fase 1 — il pacchetto è quello che dice

```bash
bash collaudo_cumulativo_3753.sh --fase 1 --pacchetto "$HOME/Downloads/KORA_3.7.5.3_aggiornamento_macOS_Intel_rc5.zip"
```

Byte, SHA-256 confrontato con il file `.sha256` che accompagna il pacchetto,
archivio leggibile, presenza di `kora_studio/VERSIONE`, `aggiorna_kora_3.7.5.3.sh`
e `SHA256SUMS`.

## Fase 2 — rollback su copia isolata

```bash
bash collaudo_cumulativo_3753.sh --fase 2 --cartella "$HOME/Desktop/KORA_copia_per_collaudo"
```

Il rollback si prova **dove si può sbagliare**: su una copia dell'installazione,
mai sull'originale. Se la copia non c'è, la fase dichiara `NOT_TESTED` ed esce
con 2 (non «passa»).

## Fase 3 — installazione, database, tipografia, firma

```bash
bash collaudo_cumulativo_3753.sh --fase 3 --cartella "$HOME/Documents/Kora Studio Light"
```

Struttura dell'installazione, `.venv` riusabile, integrità del database aperto in
`mode=ro`, diagnostica tipografica dei progetti (sola lettura), collaudo di
installazione, contratto A della firma leggibile. Il database **non** viene
modificato.

## Fase 4 — il render integrale

```bash
bash collaudo_cumulativo_3753.sh --fase 4 \
  --db "$HOME/Desktop/kora_data_copia/kora_studio.db" \
  --progetto prj_XXXXXXXXXX \
  --logo "$HOME/Desktop/LOGO KORA.PNG"
```

Misure: piano (fotogrammi e durata), file (fotogrammi decodificati, formato
1080×1920, 25 fps, h264, codec audio), diagnosi piano/clip/finale, ingressi e
filtri del grafo, assenza di URL nel comando, clip e contrassegni, firma (R12),
QC, revisioni, e la prova che il database **non** è stato toccato.

**Il database va indicato come copia.** L'originale non si apre in scrittura:
la fase legge in sola lettura e non rigenera nulla.

## Fase 5 — Teaser01/02 sullo storyboard

```bash
bash collaudo_cumulativo_3753.sh --fase 5 \
  --db "$HOME/Desktop/kora_data_copia/kora_studio.db" \
  --progetto prj_XXXXXXXXXX
```

Scene, prime due scene (Teaser01/02), presenza del materiale per ogni scena,
durata dichiarata. Le **copie reali** dei due teaser vanno indicate dal PO: qui si
misura lo storyboard, e il documento lo dice (S5 `NOT_TESTED`).

## Codici di uscita

| codice | significato |
|---|---|
| 0 | nessun FAIL: le prove eseguite sono superate (possono esserci WARN) |
| 1 | almeno un FAIL: c'è qualcosa da guardare prima di procedere |
| 2 | la fase non era eseguibile qui (prerequisiti assenti): `NOT_TESTED`, **non** PASS |

## Dove finiscono le evidenze

Ogni fase scrive un rapporto JSON (`--out` per sceglierne il percorso). Il
rapporto contiene `conteggi` per stato e, per ogni prova, `codice`, `prova`,
`stato`, `dettaglio`: è la stessa struttura che il PO trova nei documenti di RC5,
così un `NOT_TESTED` non può diventare un PASS per distrazione.
