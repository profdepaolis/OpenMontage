# Evidenze test — KORA Studio Light 3.7.1

Ambiente: Linux, Python 3.11.2, pytest 8 + pytest-xdist, FFmpeg/FFprobe (build locale).
Macchina di collaudo **diversa** dal Mac dell'utente: le prove sono offline.

## 1. Suite completa (parallela, 4 worker)

```
python3 -m pytest tests/kora_studio -q -n 4 -p no:cacheprovider
1 failed, 547 passed, 3 skipped, 8 warnings in 478.61s (0:07:58)
```

L'unico «failed» è un **worker terminato dal sistema** (`[gw0] node down: Not properly
terminated`) mentre eseguiva `test_v36_consolidation.py::test_qc_measures_real_loudness`.
Non è un'asserzione fallita: nessun test ha prodotto un `AssertionError`.

## 2. Verifica seriale del test coinvolto

```
python3 -m pytest tests/kora_studio/test_v36_consolidation.py -q
12 passed in 17.76s
```

## 3. Test 3.7.1 + protocollo/import/preflight (seriale)

```
python3 -m pytest tests/kora_studio/test_v371_contrast_signature.py \
  tests/kora_studio/test_reel_protocol_v2.py \
  tests/kora_studio/test_reel_import.py \
  tests/kora_studio/test_v370_preflight_qc.py -q
84 passed, 2 warnings in 21.53s
```

## 4. Conteggio raccolto

551 test raccolti = 547 PASS + 3 SKIP + 1 worker caduto (test che passa in seriale).
Nessun FAIL reale.

## 5. Limiti dichiarati

- Collaudo **non eseguito su macOS reale**.
- Cartesia **non provata in live** (nessuna chiave configurata in questo ambiente).
- Firma sonora **non generata**: nessun Voice ID approvato, quindi il Teaser è marcato
  PROVVISORIO.
