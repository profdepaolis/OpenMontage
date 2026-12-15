# KORA Studio 3.7.2-hotfix.3 — stabilità delle anteprime

**Stato: correzione scritta, applicata all'albero del progetto, collaudata sotto
concorrenza e confezionata. Non installata da me: l'aggiornamento lo lanci tu.**

---

## 1. Causa, vista sul codice vero

`kora_studio/agents/typography_studio.py`, riga ~383:

```python
fotogramma = cache / f"frame_{project_id}_{numero}.png"
estratto = _fotogramma_scena(asset, trim + secondo, fotogramma) if asset else None
...
    base = Image.open(estratto).convert("RGBA")
```

Un solo file per progetto e scena, scritto da FFmpeg e riletto subito. Sotto
concorrenza produce due difetti distinti:

1. **lettura mentre si scrive** → `SyntaxError: broken PNG file`,
   `OSError: image file is truncated`, `OSError: broken data stream when reading image file`;
2. **lettura del file sbagliato**: la richiesta A scrive il condiviso, la richiesta B
   lo sostituisce con un altro istante, A legge quello di B. Silenzioso e visibile
   solo sui video, dove ogni istante è un fotogramma diverso.

Il secondo difetto è il motivo per cui l'errore sembrava intermittente: quattro POST
di fila tornano 200, la quinta no.

## 2. Riproduzione sul backend vero

Progetto di prova con una foto e un video (1080×1920), 8 scene; collaudo sull'endpoint
reale `POST /api/tipografia/{id}/anteprima`.

**Stessa scena video, 120 richieste, 10 contemporanee — codice 3.7.2 così com'era:**

```
concorrenza 10 · 120 richieste · errori 27 · immagini diverse a parità di richiesta 66
    · HTTP 500: OSError: broken data stream when reading image file
    · HTTP 500: OSError: unrecognized data stream contents when reading image file
```

**Stessa prova con la correzione:**

```
concorrenza 10 · 120 richieste · errori 0 · immagini corrotte 0 · divergenze 0
file temporanei rimasti nella cache: 0
```

Collaudo completo richiesto — 100 richieste con 1, 2, 5 e 10 concorrenti, scene con
foto, video e scena senza materiale, istanti e stili diversi:

```
concorrenza  1 ·  25 richieste · errori 0 · mediana 0.60s · p95 0.74s
concorrenza  2 ·  25 richieste · errori 0 · mediana 0.63s · p95 0.90s
concorrenza  5 ·  25 richieste · errori 0 · mediana 1.35s · p95 2.04s
concorrenza 10 ·  25 richieste · errori 0 · mediana 2.72s · p95 2.94s

varianti distinte verificate: 25
immagini diverse a parità di richiesta: 0
TOTALE: 100 richieste · 100 valide · 0 in errore · 0 PNG corrotti
ESITO: SUPERATO
```

Il confronto «stessa richiesta → stessa immagine» è la verifica di non regressione
geometrica e cromatica: ogni variante è ripetuta in tutti e quattro i gruppi e i pixel
devono coincidere. Divergenze: zero.

## 3. Correzione

Motore — quattro punti, tutti sul fotogramma di fondo:

1. `_fotogramma_atomico()`: estrazione su un file **proprio**
   (`.tmp_<uuid>_frame_…png`) e lettura di **quel** file;
2. `_attendi_file_stabile()` + `Image.verify()` + dimensione minima: il PNG viene
   validato prima dell'uso, e si aspetta che FFmpeg abbia finito anche se fosse stato
   lanciato senza attenderlo;
3. la cache condivisa si aggiorna solo per copia + `os.replace`: chi la legge vede il
   file vecchio o quello nuovo, mai uno a metà;
4. `_base_sicura()`: se il fotogramma non è leggibile, un secondo tentativo, poi fondo
   neutro `(12,12,12)` e l'anteprima risponde lo stesso. Nessun
   `LOAD_TRUNCATED_IMAGES` — verificato che non compaia nell'albero.

File di lavoro rimossi in `finally` e dopo la lettura: il collaudo lascia **0** file
temporanei nella cache.

Interfaccia (`TypographyStudio.tsx`) — numero progressivo per richiesta, risposte
obsolete scartate, ultima anteprima valida conservata su errore transitorio. Il modulo
di riferimento `tools/frontend_anteprime_stabili.ts` è stato provato su Node: 5
controlli su 5 (debounce: 10 modifiche → 1 richiesta; nessuna sovrascrittura da
risposta obsoleta; errore transitorio conserva l'immagine; avviso senza svuotare;
`annulla()` ferma l'attesa). `tsc --noEmit` e `next build` puliti.

## 4. Prova senza toccare KORA

`tools/prova_anteprime_riproduzione.py` ricostruisce un modulo con la stessa forma,
simula FFmpeg con uno scrittore lento e martella con 10 thread. Tre esecuzioni:
prima 355 letture / 5 errori (`broken PNG file`, `image file is truncated`), dopo
360 letture / 0 errori. I messaggi sono quelli della tua segnalazione.

## 5. Test esistenti

* `tests/kora_studio/test_v372_typography_studio.py`: **14 passed**.
* Suite `tests/kora_studio`: **96 passed, 3 skipped**, più due casi già rotti prima
  della correzione:
  * `test_l_anteprima_usa_il_colore_manuale_scelto` — fallisce **anche sul file
    originale** (è il difetto del colore manuale che l'hotfix.2 correggeva);
  * `test_api_endpoints_and_full_e2e_reel_production` — ambiente senza `ffprobe`.
* Firma sonora, motori vocali, Voice ID, Cartesia: non toccati, zero chiamate.

## 6. Consegna

`consegna_hotfix_3/KORA_Studio_3.7.2-hotfix.3.zip` (16.828 byte)
SHA-256 `d48f9889162b2f82abe33ea85c62773334892e0f061da65ad56b9008122513f1`
File su Drive: `1b7a9HdhEjU3ajn2mStbYG95uiuRY8MAZ` (pubblico in lettura)

Contiene: `aggiorna_kora_hotfix3.sh`, `patch_anteprime_stabili.py`,
`collaudo_anteprime_concorrenza.py`, `ISTRUZIONI.md`, `MANIFEST.sha256` (4 file, tutti
verificati dopo l'estrazione).

Ciclo provato su una copia reale dell'installazione: `--verifica` (non scrive),
`--applica` (stop, backup, correzione, riavvio staccato, verifica, collaudo 100/100),
`--rollback` (ripristino dei due file e della build, riavvio, backend attivo). Dopo il
rollback i file sono identici byte per byte agli originali.

Lo script non installa nulla da sé: si ferma prima se un file non è quello atteso e
stampa la cartella di backup per tornare indietro.

## 7. Due cose da sapere

* `/api/versione` elenca i moduli caricati solo dall'hotfix.2 in poi. Se la tua
  installazione è ferma all'hotfix.1, lo script non può confrontare l'impronta del
  modulo: te lo dice esplicitamente invece di dichiarare «a posto» senza prove.
* Se `npm` o `node_modules` non ci sono, il backend viene corretto e riavviato lo
  stesso; il pannello resta quello di prima finché non ricompili. Il difetto delle
  anteprime è nel backend, quindi si risolve anche senza build.
