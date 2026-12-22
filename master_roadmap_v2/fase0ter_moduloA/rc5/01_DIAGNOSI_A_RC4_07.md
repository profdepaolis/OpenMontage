# A-RC4-07 — il fotogramma che si perde: 624 invece di 625

## Il difetto, come meccanismo

Il montaggio riusava una clip dalla cache se **il file esisteva** e superava i
1000 byte:

```python
if cached_mp4.is_file() and cached_mp4.stat().st_size > 1000:
    return cached_mp4, {"cache_hit": True, ...}
```

Una clip troncata (render interrotto, disco pieno, processo terminato a metà) ha
esattamente quelle proprietà: esiste, pesa più di 1000 byte, e **non contiene i
fotogrammi che il piano dichiara**. Il montaggio la incollava alle altre: il reel
usciva di 624 fotogrammi su 625, senza un errore e senza una riga di rapporto.

Il secondo pezzo del meccanismo: il `concat` non dichiarava quanti fotogrammi
doveva produrre. Il numero finale era un effetto collaterale di `-t` e delle
durate delle clip, non una promessa verificata.

## Che cosa fa ora la 3.7.5.3

1. **`-frames:v` esplicito** su ogni clip (`scene.duration_frames`) e sul
   montaggio (`total_frames`): il numero si dichiara.
2. **La clip si misura prima di riusarla** (`agents/scene_cache.py`): numero di
   fotogrammi **decodificati** con PyAV, fps, dimensioni, codec, leggibilità.
   Se una sola di queste cose non torna, la clip **non** si riusa: si rigenera, e
   il motivo resta scritto nel rapporto (`rigenerata: {motivi, spiegazione}`).
3. **Un contrassegno accanto alla clip** (`<clip>.meta.json`) con l'impronta
   della sorgente, dell'eseguibile (percorso, versione, SHA-256), i fotogrammi
   attesi e quelli misurati. Senza contrassegno la clip è `non_tracciata` e si
   rigenera una volta: non si presume che appartenga a questo progetto.
4. **Il file finale si rimisura** dopo la codifica. `render_graph.json` porta
   piano, clip, finale, la diagnosi e il comando che ha montato, con gli
   eseguibili. La diagnosi dice lo stadio:

   | stadio | significato |
   |---|---|
   | `clip` | le clip sommano meno fotogrammi del piano |
   | `montaggio` | le clip sono giuste, il file finale no |
   | `nessuno` | piano, clip e finale coincidono |
   | `non_misurabile` | manca un numero: non si dichiara nulla |

5. **Una clip incompleta ferma il montaggio** con i numeri in chiaro
   (`AnomaliaClipFrame`: «attesi 25, decodificati 10»). La via di sola diagnosi
   è `KORA_ACCETTA_CLIP_INCOMPLETE=1`, che prosegue **dichiarando** l'anomalia.

## Le prove eseguite in questo workspace

| prova | esito |
|---|---|
| `test_rc5_frame_e_cache.py::test_la_misura_conta_i_fotogrammi_decodificati` | PASS — 25 fotogrammi contati decodificando, non leggendo l'intestazione |
| `…::test_una_clip_troncata_non_e_valida_e_dice_perche` | PASS — motivi `frame_diversi`, `non_tracciata` |
| `…::test_un_file_illeggibile_e_un_anomalia_non_una_clip_valida` | PASS |
| `…::test_la_clip_valida_porta_il_contrassegno_e_si_riusa` | PASS — riuso con `frame_decodificati` dichiarati |
| `…::test_una_clip_troncata_non_si_riusa_e_il_montaggio_torna_coerente` | PASS — rigenerata, contrassegnata, 25 fotogrammi |
| `…::test_una_clip_incompleta_ferma_il_montaggio` | PASS — eccezione con i numeri in chiaro |
| `…::test_la_diagnosi_dice_in_quale_stadio_si_perde_il_fotogramma` | PASS — clip / montaggio / non_misurabile |
| `…::test_il_montaggio_deposita_il_grafo_con_eseguibili_e_misure` | PASS — `render_graph.json` completo |
| `test_rc5_collaudo_fasi.py::test_un_fotogramma_mancante_e_un_fail_non_un_avviso` | PASS — 49 su 50 fotogrammi diventa `FAIL`, non un avviso |

## Che cosa **non** è stato provato qui

Il difetto è chiuso **come meccanismo**, e ogni passo è misurato su clip vere
prodotte con FFmpeg 9.0.2 in questo ambiente. Non è stato riprodotto **sul
progetto reale del PO**: in Arena non ci sono i media privati né il database
dell'installazione, e la riproduzione 624 → 625 fatta nella RC5 perduta non è
recuperabile (i file sono andati con il workspace).

La prova che chiude A-RC4-07 sul progetto vero è la **fase 4** del collaudo:

```
bash collaudo_cumulativo_3753.sh --fase 4 --db "<copia db>" \
     --progetto prj_… --logo "<LOGO KORA.PNG>"
```

che stampa `R6 · piano 625 · finale 625` e, in caso di differenza, la riga
`diagnosi` con lo stadio. Fino a quella esecuzione, la voce resta
**NOT_TESTED sul progetto reale** — non è un PASS anticipato.
