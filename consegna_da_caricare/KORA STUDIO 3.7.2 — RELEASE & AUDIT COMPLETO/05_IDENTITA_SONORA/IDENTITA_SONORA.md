# IDENTITÀ SONORA — stato reale

> **Non c'è un asset di identità sonora approvato in questa consegna. Questo capitolo è un FAIL dichiarato.**

## Cosa esiste nel codice

`kora_studio/agents/sonic_signature.py` (3.7.1) implementa il ciclo completo:

- `carica_esterno(path)`: firma da un file esterno, con impronta del contenuto;
- `genera(voice_id, testo, lingua)`: sintesi via motore vocale con cache su parametri;
- `approva()`: l'unico stato che rende la firma utilizzabile in produzione;
- `stato()`: `assente` / `candidata` / `approvata`;
- montaggio: firma come elemento **distinto** dalla colonna sonora, posizionata in coda;
- invarianti: nessuna voce inventata, disattivazione esplicita, rigenerazione solo al cambio parametri,
  firma non cache-abile tra progetti diversi.

## Cosa esiste in questa consegna

**Nessun file audio di firma.** Nessun WAV, MP3 o OGG approvato; nessun `voice_id` registrato; nessuna
autorizzazione alla spesa; nessuna credenziale di sintesi in questa sandbox.

| Definizione | Atteso | Reale | Esito |
|---|---|---|---|
| 3 note ascendenti con timbro riconoscibile | asset finale | **assente** | **FAIL** |
| Durata 0,8–1,4 s | asset con metadati | **assente** | **FAIL** |
| Coda del teaser con la firma | render con firma | solo musica | **FAIL** |
| Approvazione dell'utente registrata | stato `approvata` | `assente` | **FAIL** |

## Conseguenza

Il Teaser 01 **non è definitivo** (`04_TEASER_01_VALIDAZIONE/NOTA_PROVVISORIETA.md`) e il capitolo 12
della matrice è **FAIL**. Nessun file di riempimento è stato prodotto: un audio inventato
sarebbe peggio di un'assenza dichiarata.

## Per chiudere il capitolo

1. L'utente approva un file già in suo possesso → `carica_esterno` + `approva`;
   **oppure** autorizza una sintesi (credenziali + budget).
2. Render completo del teaser.
3. QA sul nuovo file: durata, loudness, presenza della firma in coda, contrasto testi.
4. Aggiornare matrice (12 → PASS) e nota di provvisorietà.
