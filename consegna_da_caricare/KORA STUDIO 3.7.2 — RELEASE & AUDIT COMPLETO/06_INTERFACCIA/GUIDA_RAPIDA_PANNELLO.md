# GUIDA RAPIDA DEL PANNELLO — KORA Studio 3.7.2

Questa guida descrive ciò che il pannello **fa** nel codice di questa release. Non è
stata scritta guardando uno schermo: nella sandbox di audit non c'è un display, quindi
la voce «pannello cliccato in un browser» resta `NOT TESTED` nella matrice. Se un
passaggio non corrisponde a quello che vedi, è un difetto da segnalare, non una tua
svista: scrivi il testo del pulsante che hai davanti.

## 1. Aprire il pannello

```bash
cd "/Users/rapace/Documents/Kora Studio Light"
./start.sh
```

Si apre il browser su **http://127.0.0.1:8020**. Se non si apre da solo, incolla
l'indirizzo. Il pannello è servito dal backend stesso: se il backend è spento, la
pagina non carica (non è un problema di rete).

## 2. Le tre schede che contano

| Scheda | Cosa contiene |
|---|---|
| **Progetti** | i reel presenti in `kora_data`; da qui si apre un progetto e si lancia la produzione |
| **Tipografia** | il Typography Studio: stile dei testi, colore, posizione, anteprima |
| **Motori** | stato dei motori (AI, voce, media) e delle chiavi; serve solo per diagnosi |

## 3. Typography Studio, in ordine

1. **Scegli il progetto** in alto. Senza progetto selezionato il pannello mostra i
   preset ma non salva nulla.
2. **Ereditarietà.** Ogni campo mostra da dove arriva il valore (globale → preset →
   progetto → scena → testo). Se cambi un campo a un livello, i livelli sotto lo
   ereditano: è normale vedere il valore cambiare in più righe.
3. **Testi.** Aggiungi, modifica o elimina i testi della scena. La lunghezza massima
   per campo è indicata nel pannello; se superi il limite il salvataggio viene
   rifiutato con un messaggio, non troncato in silenzio.
4. **Colore del testo** (il riquadro nuovo di questa release):
   - **Automatico**: il motore di contrasto sceglie il colore misurando il fondo sotto
     le lettere. È la modalità predefinita e resta quella consigliata.
   - **Manuale**: scegli un colore con il campionatore, scrivi un HEX nel campo
     (`#RRGGBB`, oppure la forma breve `#RGB`), oppure usa uno dei colori di marca.
     Il rapporto minimo (1–21) è modificabile; sotto 4,5 il pannello avvisa.
   - **Salva**: il colore viene scritto nel progetto e **usato nel render**, non solo
     nell'anteprima. Se torni sulla scena, il campo mostra il colore salvato.
   - **Ripristina**: rimette il valore ereditato dal livello superiore.
5. **Anteprima.** Mostra la stessa impaginazione del render (stesso motore, stessa
   risoluzione di riferimento). Un testo che nell'anteprima sta dentro il riquadro
   starà dentro anche nel video.
6. **Applica a tutte le scene** propaga lo stile corrente a tutte le scene del
   progetto; **Annulla** ricarica lo stato dal progetto senza salvare.

## 4. Cosa fare se il contrasto non basta

Se il pannello (o il QA finale) dice che un testo è sotto soglia, in ordine di
invasività:

1. lascia che sia l'**automatico** a decidere: prova prima senza colore manuale;
2. riduci la dimensione del riquadro o sposta il testo su una zona più uniforme;
3. aggiungi un velo dietro al testo (il pannello lo chiama *rinforzo*);
4. solo come ultima scelta, imponi un colore manuale — e sappi che se il fondo è
   troppo chiaro **nessun** colore raggiunge 4,5: il QA te lo dirà comunque, perché
   dopo questa release il contrasto viene **misurato sul video finale**, non stimato.

## 5. Salvare, esportare, importare

- **Salva** scrive nel progetto aperto.
- **Salva preset** crea uno stile riutilizzabile (non tocca i progetti).
- **Esporta** produce un file JSON con lo stile; **Importa** lo rilegge. Il file
  esportato è lo stesso formato che il render legge: niente formati paralleli.

## 6. Produzione e QA

Dalla scheda progetto, **Produci** avvia il render. A fine lavoro trovi:

- il video in `kora_data/renders/`;
- il QA in `qa_finale_file.json`, con i controlli e i contrasti misurati;
- se un controllo fallisce, il video **non** viene dichiarato pronto: il pannello
  mostra il motivo, e il file resta disponibile per l'ispezione.

## 7. Se qualcosa non torna

```bash
./verifica.sh                       # controlli di base dell'installazione
tail -50 kora_data/logs/*.log       # ultimo log del backend
```

Il comando di aggiornamento, se il pannello non parte più, è nella cartella
`08_INSTALLAZIONE_MACOS/`: `bash aggiorna_kora_3.7.2.sh --solo-verifica` non modifica
nulla e dice cosa manca.
