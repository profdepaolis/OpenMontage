# KORA Studio 3.7.2 — cause accertate

Documento delle **cause**, non dei sintomi. Ogni voce è stata ricavata
eseguendo il software e guardando il risultato: video esportato, anteprima,
test. Dove la causa non è stata dimostrata, la voce non c'è.

---

## A. Perché il contrasto dichiarato non era quello visto sul telefono

### A1. Due motori, non uno

`text_contrast.stile_automatico` (usata dal pannello) e il percorso del render
calcolavano il contrasto con parametri diversi: la prima su una luminanza media,
il secondo su percentile. Lo stesso testo poteva risultare «ottimo» nel pannello
e «sotto soglia» nel video.

**Causa:** due funzioni con lo stesso scopo e nessun punto unico di verità.
**Correzione:** `typography.py` decide lo stile, `text_contrast.decide` decide il
contrasto, `stile_automatico` è solo un wrapper di `decide`.
**Verifica:** `test_v372_typography_studio.py` confronta il disegno del pannello
con quello del render (`box` e `box_disegnato` devono coincidere pixel per pixel).

### A2. Si misurava l'area del riquadro, non le lettere

La misura guardava la luminanza media del rettangolo del testo. Un riflesso
dentro il riquadro ma **fra** due righe abbassava la media e nascondeva il
problema.

**Causa:** metro sbagliato (media su area, non distribuzione sotto la sagoma).
**Correzione:** maschera dei glifi + distribuzione completa (percentili 1…100),
caso peggiore su 5 fotogrammi della durata del testo.
**Verifica:** `test_la_maschera_conta_solo_le_lettere`, misura reale su
`mare policoro.mp4` (rapporto 5,67 con `gradiente_locale`).

### A3. Il caso peggiore dipende dal colore

Con testo chiaro il nemico è il fondo **chiaro**; con testo scuro è il fondo
**scuro**. Guardare solo il p98 faceva sembrare eccellente il blu KORA su una
scena chiara anche quando le lettere attraversavano un tronco scuro.

**Causa:** un solo estremo guardato per entrambi i colori.
**Correzione:** `_rapporto_fondo` valuta **p98 e p5** e tiene il peggiore.
**Verifica:** `test_il_fondo_scuro_conta_per_un_testo_scuro`.

### A4. Il margine di compressione era scavalcabile

`decide` calcolava `minimo = max(dichiarato*1.12, ...)` ma poi lo sovrascriveva
con `richiesta["rapporto_minimo"]`, che **c'è sempre** (4,5 dal file Reel).

**Causa:** precedenza sbagliata fra argomento e dato della richiesta.
**Correzione:** `rapporto_effettivo()` + `max(...)` dei tre valori; il margine
non è più aggirabile.
**Verifica:** `test_il_margine_di_compressione_non_viene_scavalcato` (4,5 → 6,08).

### A5. Il colore deciso non arrivava al disegno

`decide` scriveva `stile["colore"]`, `disegna_png` leggeva **prima**
`stile["colore_hex"]`. Sui testi che portavano `colore_hex` il colore scelto
veniva ignorato: testo avorio su fondo chiaro, dichiarato «blu su chiaro».

**Causa:** due nomi per lo stesso campo, con precedenza invertita.
**Correzione:** precedenza documentata (`colore` → `colore_hex` → testo) e la
decisione scrive **entrambe** le chiavi.
**Verifica:** `test_il_colore_deciso_finisce_davvero_nel_png` (pixel blu nel PNG).

### A6. Sulle foto la misura guardava un'altra parte del fotogramma

Tre difetti sovrapposti, tutti invisibili finché si provava con i video:

1. `_grigio_immagine` **non esisteva**: il ramo «immagine» sollevava
   `NameError`, intercettato e trasformato in «fondo non misurabile»;
2. la foto veniva ritagliata con le coordinate del reel (1080×1920) senza la
   geometria «cover» che FFmpeg applica al video: si misurava un'area diversa;
3. la griglia di misura valeva come **larghezza** (64 px): un testo largo finiva
   in una matrice 64×11 e i percentili descrivevano una macchia.

**Effetto misurato:** su un tavolo di legno chiaro il motore dichiarava rapporto
18,96 (fondo «nero») e il video misurava 3,3.
**Correzione:** funzione implementata con cover-crop identico al render;
`_dimensioni_misura` scala il **lato lungo** a 200 px conservando le proporzioni.
**Verifica:** `test_misura_del_contrasto_su_una_foto`.

### A7. Il velo disegnato era più debole del velo calcolato

Il gradiente era una campana: al centro l'opacità dichiarata, ai bordi del
riquadro circa il 62% di quella. Il calcolo assumeva una copertura uniforme al
90%: prometteva 6,1 e il video dava 3,8.

**Causa:** geometria del disegno diversa dal modello usato per garantire.
**Correzione:** plateau con piuma **fuori** dal riquadro: dentro l'area delle
lettere l'opacità è esattamente quella dichiarata (`_gradiente_locale`).
**Verifica:** velo a 0,5 su bianco → riga interna 128/255, riga della piuma 207,
fuori 255 (nessuna attenuazione).

### A8. La «posizione» poteva uscire dalla safe area

`posizione: bottom` ancorava al bordo del fotogramma, non ai margini 9:16.
Il QA sul video trovava «tagliato in basso (1611 > 1600)».

**Correzione:** `_impaginazione` limita `y` ai margini di `typography.safe_area`.
**Verifica:** `QA · Safe area testi` → PASS su 7 testi.

### A9. Il trim oltre la fine della clip falsava la misura

Una scena chiedeva 4–8 s di una clip di 5,26 s. Il montaggio ripete l'ultimo
fotogramma; la misura campionava istanti inesistenti, FFmpeg non restituiva
nulla e si ripiegava **sul fotogramma 0**, cioè su un altro momento del video.

**Correzione:** tempi di campionamento limitati alla durata reale della clip;
controllo di preflight «Trim dentro la clip» che lo dichiara prima del render.
**Verifica:** `QA · Trim dentro la clip` nel preflight (9 controlli, 0 bloccanti
dopo la correzione del file Reel).

---

## B. Perché il QA finale non era un QA

### B1. Guardava il piano, non il file

`reel_qc` controlla scene, durate e testi **previsti**. Un testo può essere
disegnato male e il QC resta verde: è esattamente quello che succedeva.

**Correzione:** `qa_finale.py` lavora sul MP4: fotogrammi veri, anello attorno
ai glifi, misura con la funzione del motore.

### B2. Il logo veniva cercato per pixel, non per forma

Un confronto IoU pixel per pixel bocciava il logo identico (l'encoder assottiglia
i tratti) e accettava una scritta oro qualsiasi.

**Correzione:** mappe di densità a bassa risoluzione, copertura reciproca,
controllo delle proporzioni, bande di righe raggruppate (palma / KORA / BEACH
CLUB a 2–44 px di distanza, la didascalia a 234 px).
**Verifica:** forma 0,93 sul fotogramma finale del reel; 0,22 su un reel senza
quello stesso logo.

### B3. «Pronto» senza misura

Se una verifica non si poteva fare, il vecchio esito era comunque verde.

**Correzione:** cinque stati; `pronto` richiede **zero** FAIL e **zero**
NOT_TESTED. Un QA che non ha misurato non dichiara pronto.

---

## C. Cosa resta aperto (dichiarato)

* Il contrasto misurato sul video resta **sotto** il numero calcolato sui
  fotogrammi di sorgente: la clip subisce grading e ricodifica, e l'anello
  attorno ai glifi include i pixel di antialiasing. Il QA lo dichiara WARNING
  con il numero vero (vedi `qa_finale_file.json`); non lo nasconde.
* Il colore finale è scelto dal motore fra due valori di marca: non è
  modificabile a mano con una palette libera (scelta di progetto, non limite
  tecnico).
* macOS reale, Cartesia reale, pannello in browser e varianti (con sottotitoli,
  senza musica) non sono collaudati in questo ambiente: sono elencati come
  `NOT_TESTED`/`MANUALE` e non come PASS.
