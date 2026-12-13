# KORA Studio 3.7.2 — «Un solo motore tipografico, contrasto misurato sul video»

**Versione:** 3.7.2 · 19 novembre 2026
**Base:** 3.7.1 hotfix.1 (`ff71430`)
**Mandato:** un solo motore tipografico fra pannello e render, testo leggibile
garantito e **misurato sul video esportato**, non sui fotogrammi puliti.

---

## Il problema, in una riga

Nella 3.7.1 il contrasto dei testi a schermo era calcolato da una funzione
(`stile_automatico`) che il pannello e il render chiamavano con parametri
diversi, **su una media** dell'area del riquadro, **prima** di disegnare testo,
velo e gradiente, e **mai** sul file esportato. Il risultato era un numero
rassicurante che non descriveva quello che l'utente vedeva sul telefono.

## Cosa è cambiato per chi usa KORA

### 1. Un motore solo: `kora_studio/agents/typography.py`

Ruoli (`editoriale`, `sottotitolo`, `titolo`, `cta`, `voiceover`), limiti
espliciti per ogni campo, ereditarietà a cinque livelli
(`ruolo → file Reel → progetto → scena → elemento`), safe area 9:16, preset di
marca e personali. Pannello, anteprima e montaggio passano tutti da
`typography.risolvi()`: **non esiste un secondo insieme di costanti**.

```
dimensione 18–170 · peso 100–900 · opacità 0,05–1 · interlinea 0,9–2,4
spaziatura −4…24 · y ±900 · larghezza massima 0,30–1,00 · rotazione ±8°
safe area 1080×1920: 96 · 96 · 220 · 320
```

Ogni valore mostrato dal pannello dichiara **da dove viene** (`provenienza`):
se una scena eredita il colore dal progetto, lo si legge.

### 2. Il contrasto si misura sotto le lettere, nel punto peggiore

`text_contrast.misura_lettere` campiona il fondo **sotto la sagoma dei glifi**
(maschera vera del testo, non il rettangolo), su 5 fotogrammi distribuiti nella
durata del testo, e restituisce la distribuzione completa (percentili 1…100).
Il caso peggiore dipende dal colore:

* testo chiaro → il fondo **più chiaro** (p98);
* testo scuro → il fondo **più scuro** (p5);
* la lettura onesta è il **peggiore dei due estremi**: un blu KORA che
  attraversa un tronco scuro era «ottimo» solo perché si guardava il cielo.

### 3. La garanzia ha un margine, e non si può scavalcare

`rapporto_effettivo(4,5) = 6,08` (margine 1,35, **calibrato su una misura**).
Il motore deve **raggiungere** quel numero, non quello scritto nel file. Prima
il valore della richiesta scavalcava il margine: si dichiarava «garantito» un
testo fermo a 4,5.

Il margine non è una precauzione a occhio: confrontando il rapporto garantito sui
fotogrammi di sorgente con quello misurato sugli stessi testi nel MP4 esportato
(grading, H.264, antialiasing del bordo delle lettere) il video conserva il
**73–78%** del valore calcolato. Con 1,35 il testo che deve valere 4,5 nel video
viene deciso a 6,08.

### 4. Otto strategie, in ordine di invasività

| # | Strategia | Cosa cambia davvero |
|---|---|---|
| 0 | avorio su scuro / blu KORA su chiaro | solo il colore |
| 1 | ombra, contorno | **nulla** al rapporto: mitigano la lettura, e sono dichiarati come tali |
| 2 | gradiente localizzato | il fondo composto, sotto le lettere |
| 2 | riposizionamento | la posizione, solo su aree **misurate** |
| 3 | scrim localizzato | il fondo, in una fascia |
| 4 | sfondo semitrasparente | il fondo, ultima risorsa |

`garantito` è vero solo se il rapporto **effettivo** supera il minimo; altrimenti
il manifest dice cosa manca. Nessun PASS regalato.

### 5. Il QA misura il **file esportato**

`kora_studio/agents/qa_finale.py` lavora sul MP4: estrae fotogrammi veri ai
tempi dei testi, ricostruisce l'anello attorno ai glifi e misura il contrasto con
la stessa funzione del motore. Verifica anche durata, risoluzione, fps, logo
(per forma **e** impronta), livelli (LUFS e true peak), safe area, duplicati e
payoff. Cinque stati, mai un PASS senza misura: `PASS · FAIL · WARNING ·
NOT_TESTED · MANUALE`.

### 6. KORA Typography Studio nel pannello

Nuova sezione «Tipografia»: scene, testi, tutti i campi dello stile, anteprima
sul **materiale reale** alla geometria del reel, contrasto e strategia mostrati,
salvataggio per progetto / scena / testo, «Applica a tutte», «Ripristina
eredità», **«Annulla»**, preset personali, export/import dell'impianto.

### 7. Il file Reel può dichiarare il ruolo del testo

`testi_schermo[].ruolo` (`titolo`, `sottotitolo`, `cta`, `editoriale`): lo stesso
vocabolario del pannello, così un testo non cambia aspetto passando dal JSON
allo Studio.

---

## I difetti trovati **misurando**, non leggendo il codice

| # | Difetto | Come si è visto | Correzione |
|---|---|---|---|
| 1 | `decide` scriveva il colore scelto in `stile["colore"]`, ma `disegna_png` leggeva prima `colore_hex`: il colore deciso restava ignorato | l'anteprima mostrava testo avorio su fondo chiaro con `strategia: blu_su_chiaro` | precedenza esplicita e decisione scritta in **entrambe** le chiavi |
| 2 | il margine di compressione veniva scavalcato da `richiesta["rapporto_minimo"]` | `decide` garantiva 4,50 invece di 5,04 | `minimo = max(richiesta, argomento, rapporto_effettivo(...))` |
| 2b | la distribuzione di ripiego inventava una coda scura (metà della mediana) quando la sorgente dava pochi numeri | su un fondo chiarissimo il blu KORA perdeva contro l'avorio, con una «peggiore 5,76» inesistente | ripiego a −10% dalla mediana, poi verso p95/p98/massimo dichiarati |
| 2c | il velo del gradiente era una campana: ai bordi del riquadro valeva il 62% dell'opacità dichiarata | video a 3,8 dove il motore prometteva 6,1 | plateau con piuma **fuori** dal riquadro |
| 3 | la misura sulle **foto** sollevava `NameError` (`_grigio_immagine` non esisteva) | tutte le scene con foto risultavano «fondo non misurabile» | funzione implementata |
| 4 | la foto veniva ritagliata con le coordinate del reel **senza** la geometria «cover» 1080×1920 usata dal video | si misurava un'area diversa da quella dove il testo finiva: «leggibile» su un tavolo chiaro | cover-crop identico a FFmpeg prima del ritaglio |
| 5 | la griglia di misura valeva come **larghezza** (64 px): un testo largo finiva in 64×11 pixel | percentili casuali (p98 = 0,0 su un tavolo chiaro) | `_dimensioni_misura`: lato lungo 200 px, proporzioni conservate |
| 6 | la «posizione» poteva portare il testo fuori dalla safe area | QA sul video: «tagliato in basso (1611 > 1600)» | clamp ai margini di `typography` |
| 7 | il trim 4–8 s su una clip di 5,26 s campionava istanti inesistenti e ripiegava sul fotogramma 0 | contrasto dichiarato su un momento del video che nel reel non esiste | tempi limitati alla durata della clip + controllo di preflight «Trim dentro la clip» |
| 8 | la classe di testo «campo medio» non esisteva: la scena 7 e la 3 non avevano inquadratura valida | preflight con 3 problemi | JSON corretto (`piano_medio`) |

Ognuno ha un test di regressione in `tests/kora_studio/test_v371_contrast_signature.py`
e `test_v372_typography_studio.py`.

---

## Collaudo

`python tools/collaudo_372.py` ricrea da zero, in una cartella isolata:
importazione del Reel, esercizio completo delle API della tipografia,
produzione del video, QA sul MP4 esportato, fotogrammi di evidenza.

**Esito dell'ultima esecuzione: 30 PASS · 0 FAIL · 0 WARNING · 0 non collaudati.**

Il QA sul MP4 esportato (12 controlli) è tutto verde, compresa la leggibilità:
7 testi misurati sul video, peggiore **4,64:1** su 4,5 richiesti, con al massimo
l'1,3% delle lettere sotto soglia. Numeri e fotogrammi in `consegna_372/`
(`RIEPILOGO_3.7.2.md`, `collaudo_372_report.json`, `qa_finale_file.json`,
`fotogrammi_372.json`, `evidenze/`).

## Test di regressione

Suite completa: **596 passed, 3 skipped, 0 failed** (`tests/kora_studio`, 18m56s).
I 3 saltati richiedono modelli locali o chiavi API assenti in sandbox e sono
dichiarati come tali.

```
tests/kora_studio/test_v372_typography_studio.py   14 test — motore unico, livelli,
                                                   limiti, anteprima = render, annulla
tests/kora_studio/test_v371_contrast_signature.py  31 test — colore deciso nel PNG,
                                                   margine non aggirabile, fondo scuro,
                                                   misura sulle foto
tests/kora_studio/test_v370_screen_texts.py        13 test — i testi finiscono nel video
```

## Aggiornamento (macOS)

```bash
git pull origin main          # oppure: bash aggiorna_kora_3.7.1_hotfix1.sh (installazione pulita)
pip install -r requirements.txt
cd kora_studio/frontend && npm ci && npm run build && cd ../..
bash start.sh                 # la versione in alto deve dire «Arena 3.7.2»
```

Nessuna migrazione del database: `preferences_json` accoglie il blocco
`tipografia` senza cambiare schema, e un progetto senza blocco eredita i preset
di ruolo (comportamento identico al precedente).

## Cosa **non** è collaudato

Dichiarato, non nascosto: macOS reale (finestra, font di sistema), sintesi
Cartesia reale (nessuna chiave in sandbox), pannello cliccato in un browser
(verificato con `tsc --noEmit` e `next build`), varianti con sottotitoli e senza
musica.
