# IL PANNELLO KORA TYPOGRAPHY STUDIO — descrizione d'uso

> **Non ci sono screenshot.** Questa sandbox non ha browser né display: non è stato possibile catturare
> il pannello. L'unica immagine è `anteprima_pannello_372.jpg`, prodotta **dal motore** e non dalla UI.

## Dove si trova

`kora_studio/frontend/src/components/TypographyStudio.tsx`, montato in `src/app/page.tsx`.

## Come è fatto (sei aree)

1. **Intestazione** — progetto, scena selezionata, stato dell'impianto (globale/scena) e tre pulsanti
   sempre visibili: **Applica a tutte**, **Ripristina**, **Annulla**.
2. **Anteprima** — l'immagine prodotta da `GET /api/tipografia/{id}/anteprima`, la stessa impaginazione
   del render; dichiara contrasto misurato, soglia e safe area.
3. **Ruoli tipografici** — sette schede (apertura, sviluppo, svolta, eco, citazione, chiusura, nota),
   ciascuna con sliders letti dall'API: corpo 18–170 px, peso 100–900, spaziatura 0,05–1,0,
   interlinea 0,9–2,4, tracking −4…+24, colore, ombra 0–1, contorno 0–8 px.
4. **Testi** — elenco editabile con i ruoli originali del Reel; aggiunta, modifica, eliminazione.
5. **Preset** — elenco, salvataggio, export/import JSON, applicazione.
6. **Stato e provenienza** — per ogni valore, se viene dal progetto, dalla scena o dal preset.

## Il flusso tipico

1. Scegliere la scena; l'anteprima mostra il testo reale sul materiale reale.
2. Regolare corpo/peso/colore: il contrasto si aggiorna e dichiara il rapporto misurato.
3. Se un valore serve diverso solo in quella scena, si salva a livello **scena**; il resto resta ereditato.
4. **Applica a tutte** impone il valore a tutte le scene; **Ripristina** toglie l'override della scena;
   **Annulla** riporta l'impianto precedente.
5. Salvare il preset se l'impianto va riusato; esportarlo come JSON per conservarlo.

## Differenza con la 3.7.1

Nella 3.7.1 il pannello aveva costanti proprie e poteva mostrare un contrasto diverso da quello del
render. Nella 3.7.2 il pannello **legge tutto dall'API** (`GET /api/tipografia/{id}`) e l'anteprima usa
la stessa funzione di impaginazione del render: un solo motore, nessuna seconda verità.

## Cosa non è stato verificato

Il pannello non è mai stato cliccato in un browser durante l'audit: **PARTIAL** al capitolo 6.
