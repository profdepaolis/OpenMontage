# 04 — CONFRONTO PER IDENTITÀ (PRE `a68ac49` → HEAD 3.7.5.3)

Confronto **per identità dei test**, non per conteggio: ogni nodo presente in entrambe le suite è confrontato con il proprio esito. SKIP ed ERROR non sono contati come PASS.

## Totali

| Suite | test | PASS | FAIL | ERROR | SKIP |
|---|---|---|---|---|---|
| PRE (`a68ac49`) | 2962 | 2493 | 227 | 52 | 190 |
| HEAD (3.7.5.3) | 3022 | 2554 | 226 | 52 | 190 |

## Per identità

| Voce | Valore |
|---|---|
| test comuni | 2962 |
| test nuovi in HEAD | 60 |
| test spariti | 0 |
| **peggiorati** (PASS → FAIL/ERROR) | **0** |
| migliorati (FAIL/ERROR → PASS) | 1 |

### Migliorati

* `tests.kora_studio.test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare`

## Test nuovi (tutti in HEAD)

| Famiglia | test nuovi | esito |
|---|---|---|
| `test_fase0ter_v11` | 14 | tutti PASS |
| `test_fase0ter_v12` | 7 | tutti PASS |
| `test_fase0ter_v13` | 4 | tutti PASS |
| `test_fase0ter_v14` | 11 | tutti PASS |
| `test_moduloA_v20` | 6 | tutti PASS |
| `test_moduloA_v21` | 9 | tutti PASS |
| `test_moduloA_v22` | 9 | tutti PASS |

## FAIL/ERROR residui in HEAD, per classe di ambiente

* test preesistenti: 278

I FAIL residui sono gli stessi test in PRE e in HEAD (colonna «peggiorati» a 0): dipendono da `ffmpeg` assente nella sandbox, da fixture non disponibili o da errori di raccolta preesistenti in `tests/contracts`, `tests/qa`, `tests/tools`. Nessuno è stato mascherato con SKIP.
## Note di lettura

* I due JUnit XML da cui nasce questo confronto sono depositati in `evidenze/`
  (`pre_a68ac49.xml`, `head_3.7.5.3.xml`) e sono stati prodotti con lo **stesso**
  comando (`.venv/bin/python -m pytest tests/ -q --continue-on-collection-errors
  -p no:cacheprovider --junitxml=…`), sugli alberi `git archive a68ac49` e sulla copia
  di lavoro 3.7.5.3.
* Il test «migliorato» (`test_v374_revisioni_cestino::…`) **non è rivendicato come
  merito**: dipende dallo stato di `kora_data` lasciato dalle suite precedenti, non da
  una correzione di questa release. È annotato solo perché il confronto per identità
  lo vede.
* Dopo l'esecuzione della suite HEAD è stata applicata **una correzione di una riga** in
  `agents/production_json.py` (i frame totali del manifest si ricavano dalla durata e
  dall'fps del progetto invece di leggere una chiave che la timeline storica non ha).
  Nessun test della suite confrontata tocca quella riga; la suite di accettazione
  (225 test) è stata **rieseguita integralmente dopo** la correzione, con esito
  invariato.
