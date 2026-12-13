# Evidenze dei test — KORA Studio 3.7.2

Comandi eseguiti in questa macchina (Linux, Python 3.11, Pillow, FFmpeg 6) e
risultato **osservato**, non previsto.

## I tre file di regressione della tipografia e del contrasto

```
$ python3 -m pytest tests/kora_studio/test_v370_screen_texts.py \
                   tests/kora_studio/test_v371_contrast_signature.py \
                   tests/kora_studio/test_v372_typography_studio.py -q

58 passed, 5 warnings in 56.39s
```

| File | Test | Cosa dimostra |
|---|---|---|
| `test_v370_screen_texts.py` | 13 | i testi a schermo vengono **disegnati** e finiscono nel video, non solo validati |
| `test_v371_contrast_signature.py` | 31 | il colore deciso arriva al pixel, il margine di compressione non è aggirabile, il fondo scuro conta per un testo scuro, la misura funziona anche sulle **foto** |
| `test_v372_typography_studio.py` | 14 | un solo motore: pannello e render disegnano lo **stesso** PNG, ereditarietà a più livelli, limiti, anteprima = render, annulla, endpoint API |

### I quattro test nati dai difetti trovati misurando

```
test_il_colore_deciso_finisce_davvero_nel_png            PASS
test_il_margine_di_compressione_non_viene_scavalcato     PASS
test_il_fondo_scuro_conta_per_un_testo_scuro             PASS
test_misura_del_contrasto_su_una_foto                    PASS
```

Ognuno falliva sul codice 3.7.1 e passa su quello 3.7.2.

## Suite completa `tests/kora_studio`

```
$ python3 -m pytest tests/kora_studio -q

596 passed, 3 skipped in 1136.23s (0:18:56)
```

I 3 test saltati richiedono risorse non presenti in sandbox (modelli locali /
chiavi API) e sono dichiarati come tali, non trasformati in PASS.

## Collaudo end-to-end

```
$ python3 tools/collaudo_372.py

COLLAUDO 3.7.2 · 30 PASS · 0 FAIL · 0 WARNING · 0 non collaudati
```

Il dettaglio delle 30 verifiche è in `collaudo_372_report.json`; il QA sul MP4
esportato, controllo per controllo con il numero misurato, in
`qa_finale_file.json` (12 PASS, 0 FAIL, 0 WARNING, 0 non collaudati).

## Interfaccia

```
$ cd kora_studio/frontend && npx tsc --noEmit     # nessun errore
$ npx next build                                  # compilato, 3 pagine generate
```

Il pannello compila e costruisce; **non** è stato cliccato in un browser in
questo ambiente, e questo è dichiarato nel riepilogo della consegna.

## Cosa è cambiato durante il collaudo (e perché è scritto qui)

Il primo collaudo con render reale ha dato **23 PASS · 3 FAIL · 2 WARNING**.
I FAIL non erano del collaudo ma del prodotto: testi fuori safe area, durata
28 s su 25 dichiarati, contrasto sul video sotto soglia. Ogni correzione è
seguita da una nuova esecuzione, fino a `30 PASS · 0 FAIL`. La storia dei
difetti sta in `docs/KORA_3.7.2_CAUSE_ACCERTATE.md`.
