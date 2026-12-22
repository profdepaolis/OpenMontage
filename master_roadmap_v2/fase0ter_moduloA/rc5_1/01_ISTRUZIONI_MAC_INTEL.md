# RC5.1 — istruzioni per Mac Intel (un comando per macrofase)

Il pacchetto si scompatta in una cartella qualsiasi (per esempio `~/Downloads`).
Tutti i comandi qui sotto si eseguono **dentro quella cartella scompattata**, in
Terminale, uno alla volta. Nessuno installa pacchetti, nessuno scarica nulla,
nessuno tocca l'installazione in uso: si lavora su una copia.

```
KORA_3.7.5.3_aggiornamento_macOS_Intel_rc5.1/
├── app/                     codice del prodotto
├── collaudo/                strumenti di collaudo (questi comandi)
├── documenti/               rapporti, matrice, istruzioni, rollback
├── aggiorna_kora_3.7.5.3.sh script di aggiornamento
├── VERSIONE
├── SHA256SUMS
└── MANIFEST_SHA256.md
```

Indicazioni che valgono per tutte le macrofasi:

* `INSTALLAZIONE="$HOME/Documents/Kora Studio Light"` è la **tua** installazione:
  scrivila per intero, senza scorciatoie.
* la sessione creata dalla macrofase 1 contiene tutto (copia, HOME dedicata,
  backup, evidenze). Segnati il percorso che stampa: serve alle macrofasi 2–6.
* ogni macrofase produce un rapporto JSON in `<sessione>/evidenze/macrofase_N.json`.

## 0. Prepara le variabili (una volta sola, nella stessa finestra di Terminale)

```bash
cd ~/Downloads/KORA_3.7.5.3_aggiornamento_macOS_Intel_rc5.1
INSTALLAZIONE="$HOME/Documents/Kora Studio Light"
PACCHETTO="$(pwd)/KORA_3.7.5.3_aggiornamento_macOS_Intel_rc5.1.zip"
```

Se il `.zip` non è dentro la cartella scompattata, mettilo accanto e aggiorna
`PACCHETTO`.

## 1. Macrofase 1 — copia autonoma e ambiente isolato

```bash
bash collaudo/collaudo_isolamento_3753.sh --macro 1 \
  --installazione "$INSTALLAZIONE" \
  --zip "$PACCHETTO" \
  --porta 8031 \
  --progetto prj_0614530f2c
```

Stampa `Sessione di collaudo` e il percorso. **Copia quella riga**:

```bash
SESSA="<il percorso stampato>"
```

Cosa fa: copia l'installazione (esclusi cache e backup), crea la HOME della
sessione, rialloca `KORA_DATA_DIR` e `KORA_DB_PATH`, chiude i proxy su
`127.0.0.1:9`, toglie dall'ambiente le chiavi `*_API_KEY`, verifica che la porta
sia libera e sigilla con SHA-256 il database **originale** (che non viene
modificato).

## 2. Macrofase 2 — aggiornamento sulla copia

```bash
bash collaudo/collaudo_isolamento_3753.sh --macro 2 --sessione "$SESSA"
```

L'installer gira con `HOME` dentro la sessione: i backup nascono lì e vengono
registrati (`<sessione>/home/KORA_backup_…`). Esito accettato: `0` o `2` (PASS con
avvisi). `1` è FAIL e il motivo è nel log `<sessione>/log/macro2_applica.log`.

## 3. Macrofase 3 — suite del prodotto sulla copia

```bash
bash collaudo/collaudo_isolamento_3753.sh --macro 3 --sessione "$SESSA" \
  --suite tests/kora_studio
```

Se nella copia manca `pytest`, la macrofase dichiara `NOT_TESTED` e si ferma: non
installa niente. Il rapporto JUnit è in `<sessione>/evidenze/junit_macrofase3.xml`.

## 4. Macrofase 4 — render VERO del progetto

```bash
bash collaudo/collaudo_isolamento_3753.sh --macro 4 --sessione "$SESSA" \
  --progetto prj_0614530f2c \
  --logo "$HOME/Downloads/LOGO KORA.PNG"
```

Esegue il renderer di produzione su una **copia** del progetto e misura il file:
625 fotogrammi, 25 fps, 25 secondi di video e di audio, 1080×1920, cinque testi
attivi, logo finale, firma istituzionale, manifest FFmpeg, grafo del render, QC,
revisioni, nessuna credenziale in ambiente. Rapporto:
`<sessione>/evidenze/render_reale.json`.

Se il logo non è nel Media Vault la pipeline si ferma e lo scrive
(`Richiede intervento · Logo originale KORA non trovato`): carica il logo e
rilancia, non aggirare il controllo.

## 5. Macrofase 5 — rollback (solo se serve, e solo su un backup della sessione)

```bash
bash collaudo/collaudo_isolamento_3753.sh --macro 5 --sessione "$SESSA" \
  --backup "<sessione>/home/KORA_backup_3.7.5.3_AAAAMMGG-HHMMSS"
```

Senza `--backup` la macrofase **non parte** (`NOT_TESTED`) e ti elenca i backup
disponibili. Un backup che non appartiene alla sessione viene rifiutato: è la
regola che impedisce di cancellare il backup di qualcun altro.

## 6. Macrofase 6 — evidenze

```bash
bash collaudo/collaudo_isolamento_3753.sh --macro 6 --sessione "$SESSA"
```

Scrive `evidenze/MANIFEST_SHA256.txt` (impronta di ogni file), `evidenze/INDICE.md`
e ricontrolla che il database **originale** abbia ancora l'impronta sigillata
nella macrofase 1.

## Comandi singoli, quando serve un solo controllo

```bash
# ambiente: che cosa c'è davvero su questa macchina
bash collaudo/collaudo_cumulativo_3753.sh --fase 0

# integrità del pacchetto (byte, SHA-256, contenuto)
bash collaudo/collaudo_cumulativo_3753.sh --fase 1 --pacchetto "$PACCHETTO"

# prova della copia isolata, con simulazione di aggiornamento fallito
bash collaudo/prova_copia_isolata_3753.sh --cartella "$HOME/Desktop/collaudo_copia" \
  --zip "$PACCHETTO" --simula-fallimento

# render vero senza passare dalle macrofasi
bash collaudo/collaudo_cumulativo_3753.sh --fase 4 --reale \
  --installazione "<copia>" --db "<copia>/kora_data/kora_studio.db" \
  --db-originale "$INSTALLAZIONE/kora_data/kora_studio.db" \
  --progetto prj_0614530f2c --logo "$HOME/Downloads/LOGO KORA.PNG"
```

## Come si leggono gli esiti

* **PASS** — eseguito qui, superato, con la prova stampata.
* **FAIL** — eseguito qui, non superato: il codice di uscita è 1.
* **WARN** — eseguito con una limitazione dichiarata; non blocca.
* **NOT_TESTED** — non eseguibile in questo ambiente: **non è un PASS**.

Codici di uscita delle macrofasi: `0` fatto · `1` FAIL · `2` prerequisiti
assenti (`NOT_TESTED`) · `64` uso errato.
