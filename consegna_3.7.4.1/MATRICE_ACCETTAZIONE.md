# Matrice di accettazione — 3.7.4 → 3.7.4.1

Stati: **corretto** = difetto dimostrato e chiuso con prova · **verificato** = prova
eseguita e superata qui · **saltato** = prova non eseguibile in questo ambiente
(motivo dichiarato) · **non verificato** = va guardato sul Mac, con la procedura
indicata. Nessuna voce è «presunta».

## A. Il difetto tipografico

| # | Verifica richiesta dall'audit | Stato | Prova |
|---|---|---|---|
| A1 | font disponibili su macOS Intel | **corretto** | `fonts.py` conosce `/System/Library/Fonts/Supplemental/{Georgia,Times New Roman,Didot,Helvetica,Arial}.ttf`, `Helvetica.ttc`, `/Library/Fonts/Arial.ttf` |
| A2 | risoluzione font e percorsi delle risorse | **corretto** | `ASSETS_KORA_DIR` restava fuori dal pacchetto: ora `assets/kora/*.ttf` viaggia con la release |
| A3 | ripiego di Pillow | **corretto** | `load_default()` (bitmap, 84×8 a qualsiasi dimensione) sostituito da `load_default(size=)` e, se manca, `RuntimeError` con l'elenco dei percorsi |
| A4 | dimensione nominale vs effettiva | **verificato** | 70 px → **53 px** di glifo; 90 px → **82 px**; prima: **8 px** in entrambi i casi |
| A5 | rasterizzazione / ridimensionamento dei livelli | **verificato** | i render 3.7.4.1 misurano 51 px (B) e 187 px (A, due righe): nessun ridimensionamento li rimpicciolisce |
| A6 | precedenza colore manuale vs contrasto automatico | **verificato** | B esce **oro `#FFC400`** (4.863 px) con 0 px avorio: il colore manuale vince, come da pannello |
| A7 | identità del codice usato dal collaudo vs backend installato | **corretto** | `provenienza()` confronta SHA-256 dei moduli con l'installazione dichiarata (`--cartella`); `fonts` entra in `/api/versione` |
| A8 | posizione A in basso, B in alto | **verificato** | A: y medio 1.498/1.920 · B: y medio 351/1.920 |
| A9 | il testo è leggibile e grande su macOS | **non verificato** (qui) | procedura: `--verifica` e `--applica` sullo script 3.7.4.1, che stampa le altezze a 70 e 90 px |

## B. Le incongruenze del collaudo

| # | Verifica | Stato | Prova |
|---|---|---|---|
| B1 | posizione B «fallisce» con y=304 < 768 | **corretto** | la condizione che falliva era `chiari > 50` (testo di 8 px), non la posizione: ora ogni verifica elenca **tutte** le condizioni con sì/NO |
| B2 | colore: 1 pixel blu sul Mac contro 1.166 su Linux | **corretto** | la maschera `r>200, g>150, b<80` è gialla; lo script imposta **oro**. Ora maschere `avorio`/`oro`/`blu`/`ink` separate e dichiarate, con test dedicato |
| B3 | C9 superato con `video_conservato=False` | **corretto** | C9 asserisce 9 condizioni: percorso, byte e **SHA-256** prima, nel cestino e dopo il ripristino (2.342.598 B, `08de4085d392…`) |
| B4 | entrambi i render con `ok=False`, senza motivo | **corretto** | `ok` è ora asserito e i controlli non-PASS sono stampati divisi fra `qc` e `qa`, con `FAIL` = difetto e `NOT_TESTED` = misura mancante |
| B5 | esiti ambigui («6 falliti» d'ambiente) | **corretto** | tre esiti distinti: superata / fallita / **saltata**, con conteggi separati nel riepilogo |
| B6 | il QA sul file dice pronto/non pronto | **saltato qui** | senza `ffprobe` il QA non può misurare: `NOT_TESTED` (motivo dell'ambiente scritto nel dettaglio) |

## C. Confezionamento del collaudo

| # | Verifica | Stato | Prova |
|---|---|---|---|
| C1 | collaudo autosufficiente | **verificato** | `collaudo_ab.py` gira da una cartella temporanea senza percorsi di sviluppo |
| C2 | percorsi relativi | **verificato** | la fixture si cerca **accanto allo script** (`QUI`, `QUI/fixtures`, `–/fixtures`) |
| C3 | fixture verificabile | **verificato** | `--fixture` + SHA-256 dichiarato `ef645e63…65ef`, confrontato a ogni avvio; `docs/KORA_Teaser_01_Il_Vento_v2.json` è un altro file e viene rifiutato |
| C4 | equivalenza della fixture con quella del collaudo Linux | **verificato** | se il file sul Mac ha un SHA-256 diverso, il collaudo lo dice invece di misurare un'altra cosa |
| C5 | interprete coerente con quello dell'applicazione | **corretto** | ri-esecuzione via `os.execv` sul `.venv` dell'installazione se Pillow non è importabile; messaggio esplicito con il comando da usare |
| C6 | installer: build di `cryptography` fallita | **non un difetto dell'app** | la `.venv` esiste (Python 3.12.10, Pillow 13.0.0, `pip check` pulito): la strada corretta è usare quell'interprete, non instal­lare pacchetti a mano |
| C7 | pacchetto con i font | **verificato** | `pack_374.py` include 3 `.ttf` e rifiuta di produrre lo zip se mancano; l'installer rifiuta di applicarlo |
| C8 | istruzioni di verifica | **verificato** | `RELAZIONE_3.7.4.1.md` §«Come verificare» |

## D. Vincoli rispettati

| Vincolo | Stato |
|---|---|
| Firma sonora ufficiale `d7d6ebae…52b2` non modificata | **rispettato** — nessun file della firma toccato |
| Nessuna chiamata Cartesia a pagamento | **rispettato** — 0 chiamate nei collaudi |
| Nessun intervento su database o installazione reale | **rispettato** — solo simulazione su copia in `/tmp` |
| Nessuna funzionalità nuova | **rispettato** — 3 moduli di correzione, 2 di strumentazione, 1 modulo di test |
| Funzionalità 3.7.4 preservate | **verificato** — pannelli 33/33, suite 640 passed (5 fallimenti d'ambiente) |
| Distinguere applicazione e collaudo | **verificato** — §«Che cosa resta da verificare» della diagnosi |

## E. Ciò che resta aperto

| # | Punto | Come si chiude |
|---|---|---|
| E1 | altezza dei testi **sul Mac** | l'installer stampa le altezze a 70 e 90 px: attese ≈ 51 e ≈ 82, non 8 |
| E2 | causa esatta di `ok=False` nei due render | la nuova esecuzione del collaudo stampa ogni controllo non-PASS con l'esito |
| E3 | apparenza dei fotogrammi finali | fotogrammi A/B della scena 3 già prodotti qui; sul Mac vanno rifatti dopo l'aggiornamento e confrontati |
