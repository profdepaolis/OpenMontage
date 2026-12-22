# RC5 (3.7.5.3) — checklist finale in dieci punti

Ogni punto dichiara **che cosa è stato provato**, **dove**, e **che cosa manca**.
Un punto non superato qui non diventa PASS: resta NOT_TESTED con il comando che
lo chiuderà.

| # | punto | stato | prova / come si chiude |
|---|---|---|---|
| 1 | Anomalia A-RC4-07 corretta: la clip in cache si misura, il fotogramma non si perde più | **PASS (meccanismo)** · progetto reale **NOT_TESTED** | `scene_cache.misura_clip` + `diagnosi_frame`; 9 test in `test_rc5_frame_e_cache.py`; sul progetto vero: `--fase 4` |
| 2 | Cache validata su hash, fotogrammi, durata, fps, dimensioni, codec, leggibilità, contrassegno ed eseguibile | **PASS** | `agents/scene_cache.py`, motivi espliciti in `valida()`; test su clip vere (anche file illeggibile) |
| 3 | Duplicazione: creativo copiato, derivati invalidati e dichiarati, nessun export ereditato | **PASS** | `director.duplica_progetto` + `derivati_invalidati.json`; 2 test in `test_rc5_duplicazione.py` |
| 4 | Manifest: eseguibili con percorso, versione, SHA-256 e origine; assenza dichiarata; verifica senza riscrittura | **PASS** | `core/eseguibili.py` + blocco `eseguibili`; 7 test in `test_rc5_manifest_eseguibili.py` |
| 5 | Revisioni spiegate e stato dell'export esplicito (`valido`/`storico`/`non_verificabile`/`assente`) | **PASS** | `/api/projects/{id}/revisioni` → `spiegazione` + `stato_export`; 2 test |
| 6 | Motore AI: configurato ≠ disponibile ≠ attivo; ultima inferenza = storia; nessuna riconnessione automatica | **PASS (logica)** · provider reali **NOT_TESTED** | `model_manager._stato_motore`; 5 test; i provider veri si provano dal pannello |
| 7 | Installer: `.env` assente ≠ credenziali assenti, nessun valore di chiave conservato | **PASS** | 3 test che eseguono l'installer vero in `--verifica` e cercano il segreto in tutte le evidenze |
| 8 | Collaudo cumulativo, **una fase = un comando**, esiti onesti | **PASS (strumento)** · fasi 1–5 sul Mac **NOT_TESTED** | fase 0 eseguita: `PASS 7 · WARN 2 · FAIL 0`; `test_rc5_collaudo_fasi.py` (4 prove, incluso «prerequisiti assenti ⇒ exit 2») |
| 9 | Nessuna regressione rispetto a RC4 | **PASS** | suite intera RC5 vs `c774661`, confronto per identità: **0 peggiorati, 0 spariti, 4 riparati, 36 nuovi** (`06_CONFRONTO_SUITE_E_PACCHETTO.md`) |
| 10 | Un solo pacchetto Mac Intel, con SHA-256, manifest, evidenze riproducibili, rollback e build identificata | **PASS (verifica)** · esecuzione sul Mac **NOT_TESTED** | `evidenze/06_pacchetto.txt` e `evidenze/06_verifica_pacchetto.json`; fase 1 e fase 2 del collaudo lo riverificano sul Mac |

## Che cosa resta al PO, senza giri di parole

1. eseguire le fasi **0 → 5** sul Mac Intel (una per comando);
2. **ascoltare e guardare** il reel prodotto: nessuno strumento può dire se il
   montaggio è bello, leggibile, o se la firma «suona» come approvata;
3. decidere il rollback **solo** dopo aver visto le fasi 2 e 3 sulla copia;
4. ricordare che la prima esecuzione rigenera le clip senza contrassegno: è il
   prezzo dichiarato della regola «non si presume» (una volta sola).
