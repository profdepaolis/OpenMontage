# Collaudo 3.7.4.3 — dagli endpoint che usa l'interfaccia

Ambiente: sandbox Linux, Python 3.11, FFmpeg fornito da `imageio-ffmpeg`.
Rapporto completo e leggibile da macchina: `evidenze/collaudo_3743.json`.
Script: `collaudo_3743.py` (viaggia nel pacchetto, si può rilanciare sul Mac).

Il collaudo **non chiama il regista**: apre l'applicazione FastAPI in processo e
usa le stesse rotte del pannello. La ricostruzione parte dall'estratto fedele del
progetto reale `prj_5a32d5e07a`: 7 scene, i 4 testi veri, gli override
70/68/80/50 px, la firma richiesta con la narrazione spenta.

## Esito: 13 controlli su 13 · 100 secondi

| # | Controllo | Esito | Cosa è stato misurato |
|---|---|---|---|
| 1 | import del Reel | ✓ | 7 scene, 7 materiali associati |
| 2 | override tipografici dal pannello | ✓ | `PUT /api/tipografia/{id}` → 200; riletti 70/68/80/50 px |
| 3 | anteprima disegna gli override | ✓ | 4 testi: 35 / 34 / 40 / 25 px (esatto 0,5× del pieno), scena 7 `#B59A62` |
| 4 | anteprima: cache senza modifiche | ✓ | `cache_hit: true` alla seconda pressione |
| 5 | anteprima: cache con tipografia cambiata | ✓ | `cache_hit: false`; scena 3 da 35 a 48 px (96 px pieni) |
| 6 | produzione completa | ✓ | 9/9 passi, job `Completato`, progetto `Completato`, revisione 7 |
| 7 | `/render-state` | ✓ | `stato: aggiornato`, `revisione_video: 7`, `impronta_video: 63e2822a…`, voce `false`, firma `true` |
| 8 | `/revisioni` | ✓ | versioni 7…3, `video.revisione 7`, `impronta` e `impronta_attesa` coincidenti |
| 9 | scheda di esportazione | ✓ | `revisione: 6` (quella che contiene il video), `versione_motore: 3.7.4.3`, `impronta_progetto: 63e2822a…`, `sha256: 93c05c10…`, `esportato_il` + `esportato_il_utc` |
| 10 | firma nel piano audio | ✓ | `file_path` valorizzato, `start_sec: 20.2`, `volume: 0.9`, `durata_sec: 2.586`, con la voce spenta |
| 11 | manifest di render | ✓ | `revisione: 7`, `impronta: 63e2822a…`, `versione: 3.7.4.3`, 4 scene con override, blocco `firma` completo |
| 12 | integrità della firma | ✓ | SHA calcolato `0160420d…` ≠ atteso `d7d6ebae…` → `integrita: false`, con messaggio: il motore **non** spaccia un file qualsiasi per la firma ufficiale |
| 13 | i pixel del video finale | ✓ | fotogramma a 20,6 s del `reel_final.mp4` (1080×1920): **325 pixel** nel colore `#B59A62` (±12, maglia 1 px su 2) |

Dettaglio del punto 3 — le misure dell'anteprima (540×960):

```
scena 3  dimensione 35.0  colore #F7F3EA  chiave uid:b031df31…
scena 5  dimensione 34.0  colore #F7F3EA  chiave uid:ed530655…
scena 6  dimensione 40.0  colore #F7F3EA  chiave uid:47446d08…
scena 7  dimensione 25.0  colore #B59A62  chiave uid:46af7cf1…
```

Dettaglio del punto 11 — il blocco firma finito nel manifest:

```json
{"richiesta": true, "indipendente_dalla_voce": true,
 "motivo": "asset approvato riusato: la firma si monta anche senza narrazione",
 "chiamate_api": 0, "montabile": true, "durata_sec": 2.586, "start_sec": 20.2,
 "volume": 0.9, "posizione": "outro", "riuso": true, "profilo": "brando",
 "testo": "Kora. The Art of Being.",
 "sha256": "0160420d…", "sha256_atteso": "d7d6ebae…", "integrita": false}
```

## Perché la scheda dice 6 e il manifest 7

L'esportazione crea essa stessa una revisione (metadati, copertina, varianti). La
scheda dichiara **la revisione che contiene il video** (6); il manifest del render
dichiara la revisione dello snapshot scritto alla fine della pipeline (7). La
scheda lo spiega nel campo `revisione_nota`, così i due numeri non sembrano
contraddirsi.

## Che cosa questo collaudo **non** dimostra

* Non è il progetto reale sul Mac: materiali sintetici, cartella temporanea.
* La firma montata è un tono di 2,586 s generato da FFmpeg, **non** l'asset
  approvato: il punto 12 verifica proprio che il motore lo dichiari.
* Non c'è stata alcuna chiamata a Cartesia (né per la voce né per la firma):
  `chiamate_api: 0` in ogni passo.
* La resa estetica (grading, movimento, logo) non è oggetto di questa verifica.
