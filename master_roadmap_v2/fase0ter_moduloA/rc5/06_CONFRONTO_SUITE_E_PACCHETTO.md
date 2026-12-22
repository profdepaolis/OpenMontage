# RC5 — suite, confronto con RC4 e pacchetto

## 1. Il confronto, nello stesso ambiente

Comando identico sulle due fotografie del codice, stesso interprete (Python
3.11.2), stessa `.venv` (pytest 9.2.0), stesso FFmpeg (`imageio-ffmpeg`, binario
`n9.0.2-17-g2a571b6068-20260930`, SHA-256 `0d709a0b…`), stesso filesystem, una
suite alla volta:

```
.venv/bin/python -m pytest tests -q --continue-on-collection-errors --junitxml=<esito>.xml
```

| fotografia | commit | PASS | FAIL | SKIP | ERROR | totale | durata |
|---|---|---|---|---|---|---|---|
| RC4 (baseline) | `c774661` | 3758 | 24 | 195 | 4 | 3981 | 1169,83 s |
| RC5 | *(commit di questo documento)* | 3798 | 20 | 195 | 4 | 4017 | 1098,07 s |

Il confronto è per **identità** (`classe::nome`) con
`tools/collaudo_3753/confronta_junit.py`, non per tot allineati: due suite con lo
stesso numero di PASS possono fallire su prove diverse.

## 2. Esiti

```
verdetto: identita_conservata
comuni 3981 · cambiati 4 · peggiorati 0 · migliorati 4 · solo_prima 0 · solo_dopo 36
```

* **0 regressioni**: nessuna prova comune è peggiorata, nessuna è sparita.
* **4 riparate** (fallito → passato), tutte in `test_rc4_installer_strumenti`:
  `test_applicazione_usa_gli_strumenti_dell_installazione`,
  `test_strumento_mancante_e_un_errore_esplicito`,
  `test_verifica_preventiva_applica_la_classificazione_mac06`,
  `test_verifica_preventiva_esegue_il_collaudo_3753_del_pacchetto`.
  In baseline fallivano perché nella suite intera la cartella di lavoro non
  arrivava all'installer; in RC5 passano anche dentro la suite completa.
* **36 prove nuove**, tutte PASS: 4 `test_rc5_collaudo_fasi`, 2
  `test_rc5_duplicazione`, 9 `test_rc5_frame_e_cache`, 3
  `test_rc5_installer_verita`, 7 `test_rc5_manifest_eseguibili`, 4
  `test_rc5_preservati`, 7 `test_rc5_revisioni_home`.
* **esclusi: nessuno**. Non è stata tolta dal giudizio alcuna prova: le uniche
  esclusioni ammesse dallo strumento (`--escludi`) non sono state usate.

### 2.1 Le regressioni già indicate come diagnostica, e come sono state evitate

| indicazione ricevuta | verifica in questa ricostruzione | stato |
|---|---|---|
| 15 regressioni da `_stato_motore` collocata **dentro** la classe `ModelManager` (i metodi `timeout_for`…`diagnostics` sparivano) | la funzione è a **livello di modulo, in coda al file**; `search`, `diagnostics`, `timeout_for`, `benchmark` restano metodi della classe | **evitata** — `test_v36_model_manager`, `test_ai_engine_manager`, `test_v281_creative_fast_mode`, `test_v361_ai_pipeline`, `test_v36_consolidation`: **82 passed, 1 skipped** |
| 3 regressioni da B0-ter e `TMPDIR` (isolamento non misurabile in-process, ambiente non ripristinato) | l'harness B non è stato modificato in questa ricostruzione: nessuna nuova pre-condizione inserita prima delle prove funzionali | **non applicabile qui**; `test_rc3_mac` passa (16 passed) e la fase 3 del collaudo dichiara `NOT_TESTED` ciò che non può provare |
| 1 regressione non attribuita (`test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare`, 200 invece di 409) | presente nella suite: **passato** in entrambe le fotografie di questa esecuzione (baseline e RC5) | **non si è ripresentata** — resta dichiarata come instabilità nota in `05_ANOMALIE_RESIDUE.md` |

### 2.2 I 20 FAIL che restano

Sono **gli stessi** della baseline meno i 4 riparati: provider AI reali, Google
/Veo/Kling, registry discovery, `tests/qa` che cerca file non presenti in questa
sandbox. Non sono PASS mascherati: la release non dichiara superata nessuna prova
che qui non è stata eseguita. La loro condizione è identica in `c774661`, ed è
per questo che il verdetto si dà sul confronto per identità.

## 3. I test nuovi di RC5

| file | prove | che cosa dimostra |
|---|---|---|
| `test_rc5_frame_e_cache.py` | 9 | misura dei fotogrammi decodificati, clip troncata non riusata, file illeggibile, incompletezza che ferma il montaggio, diagnosi dello stadio, grafo del render |
| `test_rc5_duplicazione.py` | 2 | la copia non eredita derivati, il sorgente resta intatto, registro `derivati_invalidati.json` |
| `test_rc5_manifest_eseguibili.py` | 7 | eseguibili nel manifest, assenza dichiarata, verifica senza riscrittura, manifest storico valido con avviso |
| `test_rc5_revisioni_home.py` | 7 | tre revisioni spiegate, `stato_export`, quattro stati del motore, nessuna riconnessione automatica |
| `test_rc5_installer_verita.py` | 3 | `.env` assente ≠ credenziali assenti, nessun valore di chiave stampato |
| `test_rc5_preservati.py` | 4 | doppio fps dichiarato (A-RC4-10), contratto F0, versione, firma immutabile |
| `test_rc5_collaudo_fasi.py` | 4 | lo strumento di collaudo: fase 0, fase 4 su MP4 vero, fotogramma mancante = FAIL, prerequisiti assenti = NOT_TESTED |

## 4. Il pacchetto

Costruito con `tools/collaudo_3753/costruisci_pacchetto_3753.sh` **dopo** l'ultimo
commit che tocca il codice, e verificato con
`tools/collaudo_3753/verifica_pacchetto.py` contro quel commit.

| voce | valore |
|---|---|
| file | `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc5.zip` |
| byte | *(vedi `evidenze/06_verifica_pacchetto.json` e la consegna)* |
| SHA-256 | *(idem)* |
| commit della build | *(idem)* |
| verifica | `verifica_pacchetto.py`: file identici al commit, 0 diversi, 0 fuori dal commit |
| strumenti nel pacchetto | `collaudo_cumulativo_3753.sh`, `collaudo_render_3753.py`, `confronta_junit.py`, `verifica_pacchetto.py`, `prova_copia_isolata_3753.sh` |
| documenti nel pacchetto | `documenti/rc5_*.md` (questa matrice, la diagnosi, il collaudo, il rollback, le anomalie, il confronto) + `RC5_PROGRESS.md` |

Il pacchetto è **uno solo** e la sua identità è il commit che ha verificato: se
anche un solo file del codice cambia dopo la verifica, il pacchetto va ricostruito
e riverificato.
