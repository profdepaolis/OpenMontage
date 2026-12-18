# 05 — Le stesse misure, rifatte sul motore 3.7.5

Strumenti: `evidenze/strumenti/misura_fotogrammi_375.py` e
`evidenze/strumenti/misura_dissolvenza_375.py`. Tinta legacy misurata:
`(226, 208, 168)` ± 12 per canale, come nella 3.7.4.3-bis.

## 1. La banda dell'anteprima: era il ramo parallelo

| secondo | 3.7.4.3-bis (motore vecchio) | 3.7.5 anteprima 540×960 | 3.7.5 anteprima 1080×1920 |
| --- | --- | --- | --- |
| 6 s | **364 px**, righe y 0,611–0,631 | **0 px** | **0 px** |
| 12 s | **286 px** | **0 px** | **0 px** |
| 17 s | **169 px** | **0 px** | **0 px** |
| ultimo fotogramma | 0 px | 0 px (`scritte_residue: false`) | 0 px |

Il testo però **c'è**: nell'anteprima 540×960 a 6 s si contano **3 789** pixel
chiari (soglia 180 su tutti i canali), a 12 s **2 076**, a 17 s **2 172**; nel
fotogramma 1080×1920 i pixel avorio `#F7F3EA` sono **3 024 / 4 367 / 4 653**.
La banda grigia non è stata "spenta": è stato rimosso il ramo che la disegnava
(`_render_subtitle_overlay_png` non è più chiamato dall'anteprima, prova P2).

I PNG del piano lo confermano: `preview/subtitles/piano/s03/elementi/text_s3_0.png`
(540×960, 4 099 px non trasparenti, colore `#F7F3EA`), `s05` 2 329, `s06` 2 443,
`s07` 553 con colore `#B59A62` (l'oro scelto nello Studio, scena 7).

Fotogrammi allegati:

- `evidenze/fotogrammi/anteprima_540_t06.png` — «Qualcosa sta cambiando.» in
  alto, carattere del brand, nessuna banda a 60%;
- `evidenze/fotogrammi/produzione_t12.png` — il video finale allo stesso istante;
- `evidenze/fotogrammi/produzione_ultimo.png` — ultimo fotogramma: logo integro,
  payoff in oro alleggerito dalla dissolvenza, nessuna scritta residua.

## 2. La dissolvenza finale: misurata sul grafo FFmpeg

Due render dello stesso progetto, catturando il comando (`run_ffmpeg` intercettato):

| dissolvenza richiesta | `fade=t=out` nel grafo | posizione rispetto agli overlay |
| --- | --- | --- |
| **0 s** | **nessuno** (`fade: []`) | — |
| **0,5 s** | `fade=t=out:st=24.500:d=0.500` | indice 9, dopo il primo overlay (indice 2) e dopo **4** overlay |

Quindi: `zero_resta_zero: true`, `mezzo_applicato: true`,
`fade_dopo_i_testi: true`. Nella 3.7.4.3 la stessa richiesta produceva `0,5`
(prova R1: `{'dissolvenza_finale_sec': 0.5}` con `0` dichiarato).

## 3. Che cosa non è stato misurato

- **Il video sul Mac.** Nessuna installazione: le misure sono su un progetto di
  collaudo in sandbox, con clip e logo del Vault di prova.
- **La firma ufficiale.** Il collaudo monta un tono locale e lo dichiara non
  integro (`integrita: false`): la firma vera non è stata rigenerata né toccata.
- **La banda sul video finale** (1080×1920) è 0 px anche nella 3.7.4.3-bis: il
  difetto era solo nell'anteprima, ed è lì che andava dimostrata la correzione.
