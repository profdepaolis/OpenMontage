# Prove isolate dei due scarti del confronto per identità

Dalla suite completa (PRE `a68ac49`: 2962 test · HEAD 3.7.5.3 definitivo: 3022 test) il
confronto per identità riporta **33 migliorati** e **1 peggiorato**. Nessuno dei due è
una regressione di codice: qui le prove, eseguite con lo stesso comando e lo stesso
interprete sui due alberi (`git archive`).

## 1. I 33 migliorati sono effetto dell'ordine, non del codice

Tutti e 33 stanno in `tests/tools/`. Eseguito **da solo**, il pezzo dà lo stesso
risultato nei due alberi:

| Albero | comando | esito |
|---|---|---|
| PRE `a68ac49` | `pytest tests/tools -q --continue-on-collection-errors` | **52 failed, 987 passed, 143 skipped, 1 error** |
| HEAD 3.7.5.3 | idem | **52 failed, 987 passed, 143 skipped, 1 error** |

Stesso errore di raccolta in entrambi: `tests/tools/test_explicit_route_open_model.py`
(preesistente, non introdotto da questa release). Stesso test di confine fallito in
entrambi: `test_video_selector_routing.py::test_no_image_keeps_text_to_video`.

Conclusione: nella suite completa 33 test di `tests/tools` passano su HEAD e fallivano
su PRE **per lo stato condiviso lasciato dai moduli che li precedono** (le due suite
hanno un numero diverso di test, quindi il contesto in cui arrivano è diverso). Isolati,
gli esiti coincidono.

## 2. L'unico peggiorato cambia esito in entrambe le direzioni

`tests/kora_studio/test_v374_revisioni_cestino.py::test_un_progetto_in_produzione_non_si_puo_cestinare`

| Esecuzione | Esito |
|---|---|
| isolato su PRE `a68ac49` | `10 passed` |
| isolato su HEAD, prima volta | `10 passed` |
| isolato su HEAD, seconda volta | `10 passed` |
| suite completa PRE (prima dell'addendum) | **FAIL** |
| suite completa HEAD (prima dell'addendum) | PASS → annotato come *migliorato* |
| suite completa PRE (dopo l'addendum) | PASS |
| suite completa HEAD (dopo l'addendum) | **FAIL** → annotato come *peggiorato* |

Lo stesso test si è mosso in direzione opposta fra due esecuzioni consecutive della stessa
suite: dipende dallo stato di `kora_data` (progetti e revisioni lasciati dalle suite
precedenti), non dal codice della 3.7.5.3. Isolato, passa sempre, su entrambi gli alberi.

**Conseguenza dichiarata (R9)**: il test va reso indipendente dallo stato condiviso in una
prossima release. Fino ad allora, il confronto per identità lo segnala e questa nota ne
dà la spiegazione verificata: non è una regressione.
