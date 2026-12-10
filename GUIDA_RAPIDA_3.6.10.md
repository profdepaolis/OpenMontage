# Guida rapida — passare alla 3.6.10 (voce Kokoro)

Sei qui perché devi aggiornare KORA installata sul tuo Mac con la versione **3.6.10**,
la prima che può generare la voce **sul Mac** (Kokoro) invece che via ElevenLabs.
Nessun dato viene perso: progetti, Brand Brain, cache, backup restano dove sono.

Fai i passi nell'ordine. Ogni passo dice **cosa devi vedere**; se vedi altro, salta
alla sezione «Se qualcosa non torna» in fondo.

---

## Passo 1 — Scarica il pacchetto

Nel riquadro dei file di questa conversazione c'è un unico file:

```
pacchetti/KORA_Studio_Light_3.6.10_installer.zip    40 633 486 byte
```

(la cartella `dist/` non viene conservata tra una sessione e l'altra: se lì era vuoto,
il file ora sta in `pacchetti/`)

Scaricalo: finisce in `~/Downloads` (la cartella «Scaricati»).
Controllo veloce, dal Terminale:

```bash
ls -l ~/Downloads/KORA_Studio_Light_3.6.10_installer.zip
```

Deve dire `40633486` byte. Se dice un altro numero, il download è incompleto: riscarica.

---

## Passo 1b — Se hai già estratto lo zip (cartella in Documenti)

Va bene, ma **non entrare in quella cartella e non lanciare `setup.sh`**: creerebbe
un'installazione nuova e vuota, senza i tuoi progetti. La cartella estratta serve solo
come *strumento* per aggiornare quella vera.

Prima trova le due cartelle, dal Terminale:

```bash
find "$HOME" -maxdepth 5 -path "*/kora_studio/api/app.py" -not -path "*/.venv/*" 2>/dev/null | while read -r f; do
  d="${f%/kora_studio/api/app.py}"
  v=$(sed -n 's/.*version="\([0-9.]*\)".*/\1/p' "$f" | head -1)
  [ -d "$d/kora_data" ] && dat="CON dati" || dat="senza dati"
  echo "$v · $dat · $d"
done
```

(Su macOS la cartella si chiama `Documents`: il Finder la mostra come «Documenti», ma
nel Terminale `~/Documenti` **non esiste**. Se un comando dice «no matches found», è
questo.)

Leggi così:

- riga **`3.6.9 · CON dati`** → è la tua **installazione** (quella da aggiornare);
- riga **`3.6.10 · senza dati`** → è il **pacchetto estratto** (lo strumento, poi si butta).

Poi lancia l'aggiornamento **dalla cartella estratta**, indicando dove sta quella vera
(sostituisci i due percorsi con quelli stampati sopra):

```bash
cd "$HOME/Documents/Kora Studio Light"      # la cartella ESTRATTA (3.6.10)
bash aggiorna_kora.sh \
  --cartella "$HOME/Documents/Kora Studio Light (vecchia)" \
  --da-zip "$HOME/Downloads/KORA_Studio_Light_3.6.10_installer.zip"
```

Serve `bash` davanti al nome: dopo l'estrazione il file potrebbe non essere eseguibile.

Alla fine, se la versione è 3.6.10, la cartella estratta la puoi mettere nel cestino.

## Passo 2 — Apri il Terminale

Menu `Cmd + barra spaziatrice`, scrivi **Terminale**, premi Invio.
Si apre una finestra con una riga di testo che finisce con `%`. È lì che scrivi i comandi.

---

## Passo 3 — Trova la cartella di KORA

Quasi sempre è `~/Documenti/Kora Studio Light`. Verifica che sia quella giusta:

```bash
ls ~/Documenti/Kora\ Studio\ Light
```

**Devi vedere** dentro: `setup.sh`, `start.sh`, `verifica.sh`, `kora_studio`, `kora_data`.
Se non li vedi, cerca la cartella:

```bash
find ~ -maxdepth 4 -name "aggiorna_kora.sh" 2>/dev/null
```

Il percorso che stampa, senza il `/aggiorna_kora.sh finale`, è la tua cartella.

---

## Passo 4 — Lancia l'aggiornamento

Copia queste due righe (sostituisci il percorso solo se al Passo 3 ne è uscito uno diverso):

```bash
cd "$HOME/Documents/Kora Studio Light"
./aggiorna_kora.sh --da-zip "$HOME/Downloads/KORA_Studio_Light_3.6.10_installer.zip"
```

Cosa fa da solo: chiude KORA se è aperta, salva una copia del codice (per tornare
indietro), sostituisce solo i file dell'applicazione, **non tocca `kora_data/`**,
aggiorna l'ambiente Python, verifica, riaccende KORA.

**Devi vedere** le tappe numerate fino a `7/7`, con dentro:

```
[5b/7] Voce Kokoro locale (file fuori dal pacchetto)
  OK   kora_tts.py verificato (impronta 63c1dd56ba9f…)
  OK   test_kora_tts.py verificato (impronta ba9cd94df3e1…)
```

Se al posto degli `OK` leggi `..` (avvisi) con «non trovato», i due file della voce non
erano in `~/Downloads/kora_tts_voce`: fai il Passo 5.

---

## Passo 5 — I due file della voce (solo se il Passo 4 ha detto «non trovato»)

I file sono tuoi, non viaggiano nel pacchetto. Sei nella cartella giusta (Passo 4):

```bash
cp "$HOME/Downloads/kora_tts_voce/kora_tts.py" .
cp "$HOME/Downloads/kora_tts_voce/test_kora_tts.py" .
shasum -a 256 kora_tts.py test_kora_tts.py
```

**Devono uscire queste due impronte:**

```
63c1dd56ba9f6b57bf12d935661c8f99dbb310a9ede64182e6b0c871a560e0c9  kora_tts.py
ba9cd94df3e195d62a0fe2085de35e4bbaae81644de439ee846ff3e2d593cb62  test_kora_tts.py
```

Diverse? Il file è sbagliato o vecchio: non proseguire, dimmelo.
I pesi del modello (~337 MB) stanno in `~/Downloads/kora_tts_voce/modelli-tts`
e **non vanno toccati**: l'aggiornamento non li scarica né li cancella.

---

## Passo 6 — Le due prove vere

Sempre nella cartella di KORA:

```bash
python3 test_kora_tts.py
```

**Devi leggere:** `66 passed, 0 failed` (o equivalente) e uscita pulita.
Con o senza pesi il numero è **66**. Se leggi 63 o 64 il file di test non è la v5:
non è un guasto del codice, rifai il Passo 5.

```bash
./verifica.sh
```

Guarda solo la sezione **3.6.10**: `OK` per `kora_tts.py`, `test_kora_tts.py`,
«Motore voce Kokoro importabile», «Kokoro dichiarato accanto a ElevenLabs».
«Voce Kokoro pronta» diventa `OK` quando ci sono anche i pesi; se è un avviso, la voce
non è ancora attiva ma l'app funziona come prima.

---

## Passo 7 — Apri KORA e prova

```bash
./start.sh
```

Poi `http://127.0.0.1:8020`, apri un progetto e genera un reel: la voce viene da Kokoro.
Se è la prima volta, la sintesi è circa 0,6 volte la durata dell'audio e gira in
background con l'avanzamento visibile.

---

## Se qualcosa non torna

| Cosa vedi | Cosa significa | Cosa fare |
|---|---|---|
| `KO versione non aggiornata in api/app.py` | il pacchetto non è quello giusto | rilancia il Passo 4; l'aggiornamento ripristina da solo la versione precedente |
| `KO copia dei file non riuscita` | permessi o disco pieno | controlla spazio libero (`df -h ~`), rilancia il Passo 4 |
| avviso «kora_tts.py non trovato» | i file voce non erano in Downloads | Passo 5 |
| «impronta diversa» su un file voce | file vecchio o modificato | riscarica/copia il file giusto e rifai `shasum` |
| `verifica.sh` con molti `KO` su FFmpeg | manca FFmpeg in `.venv` | `./setup.sh` e poi `./verifica.sh` |
| `test_kora_tts.py`: 63 o 64 | file di test non v5 | Passo 5, non è un bug |
| KORA non riparte | aggiornamento interrotto | `./ripristina.sh` riporta al codice precedente, `kora_data/` è intatto |

Copia di sicurezza: l'aggiornamento ne crea una da solo prima di toccare i file.
I progetti non sono mai stati coinvolti.

---

## Cosa resta da provare (io non posso farlo da qui)

1. il motore Kokoro **reale** con i pesi (~337 MB) — qui non scaricabili;
2. i **66 test veri** di `test_kora_tts.py` sul tuo Mac;
3. l'**audizione della voce** (`im_nicola`, fp32, pause 0,45 s e 1,1 s finali);
4. un **render completo** di un reel con la voce Kokoro.

I passi 6 e 7 qui sopra sono esattamente queste prove: se passano, la 3.6.10 è chiusa.
