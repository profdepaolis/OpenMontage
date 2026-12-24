# RC5.2 · Registro delle modifiche rispetto a `450f482`

Branch: `arena/36db4987-openmontage`
Base confrontata: `450f482874f50b3c19d3237998d80f17b89f0154`
Ambito: strumenti diagnostici, test e documentazione; **nessuna nuova release applicativa**.

## Strumenti modificati

| file | modifica |
|---|---|
| `tools/collaudo_3753/analisi_stadi_3753.py` | riferimento canonico SQLite per frame/FPS/durata, lettura del percorso MP4 dall'evidenza, gestione dei prerequisiti senza importare o reinstallare KORA Studio |
| `tools/collaudo_3753/collaudo_render_reale_3753.py` | filtraggio più ampio delle credenziali, helper di confine per l'output e valutazione delle evidenze di rete invece del solo flag proxy |
| `tools/collaudo_3753/rilocalizza_3753.py` | riconoscimento di credenziali con spazi/commenti, conservazione di `export` e backup prima dell'azzeramento |

## Strumenti e test nuovi

| file | modifica |
|---|---|
| `tools/collaudo_3753/audit_pre_rollback_3753.py` | orquestratore diagnostico in sola lettura: identità progetto/job, copie SQLite, analisi stadi, firma se disponibile, controlli Bash e impronte degli originali |
| `tools/collaudo_3753/audit_pre_rollback_3753.sh` | wrapper Bash 3.2 con ID fissi `prj_62154ab84c`, `job_6f0ec873a9` e canonico `prj_0614530f2c` |
| `tools/collaudo_3753/rete_chiusa_3753.py` | verificatore diagnostico di rete; senza sonde reali macOS resta `NOT_TESTED` |
| `tests/kora_studio/test_rc52_audit_pre_rollback.py` | fixture SQLite sintetiche per anomalia, evidenze assenti, job errato e identità incomplete |
| `tests/kora_studio/test_rc52_rete_chiusa.py` | prove dei report di rete e dei prerequisiti, senza sonda Mac reale |

## Test modificati

- `tests/kora_studio/test_rc51_render_reale.py`
- `tests/kora_studio/test_rc52_analisi_stadi.py`
- `tests/kora_studio/test_rc52_rilocalizza.py`

Le prove aggiunte coprono credenziali, confine dell'output, evidenze di rete, riferimento canonico e azzeramento delle credenziali. Non sono prove reali di fotogrammi, audio, rete o rollback sul Mac.

## Documentazione ed evidenze di questa consegna

- `master_roadmap_v2/fase0ter_moduloA/rc5_2/05_AUDIT_PRE_ROLLBACK_RC52.md`
- `master_roadmap_v2/fase0ter_moduloA/rc5_2/06_ISTRUZIONI_MAC_INTEL_DIAGNOSTICO_RC52.md`
- `master_roadmap_v2/fase0ter_moduloA/rc5_2/07_REGISTRO_MODIFICHE_RC52.md`
- `master_roadmap_v2/fase0ter_moduloA/rc5_2/08_RAPPORTO_RACCOLTA_ERRORI_RC52.md`
- `master_roadmap_v2/fase0ter_moduloA/rc5_2/09_RAPPORTO_VERIFICHE_RC52.md`
- `master_roadmap_v2/fase0ter_moduloA/rc5_2/evidenze/06_TEST_RC51_RC52_75.txt`
- `master_roadmap_v2/fase0ter_moduloA/rc5_2/evidenze/07_VERIFICA_BASH32_55.txt`
- `master_roadmap_v2/fase0ter_moduloA/rc5_2/evidenze/08_RACCOLTA_ERRORI_RC52.json`

## Contenuto del pacchetto diagnostico

Il registro descrive il repository completo. Nel pacchetto autonomo sono inclusi solo i cinque strumenti indicati in `05_AUDIT_PRE_ROLLBACK_RC52.md` e nel manifest SHA-256; renderer, riallocazione, sonde di rete e rollback non viaggiano perché non sono necessari al comando in sola lettura.

## Commit definitivo e push

Il commit definitivo e la conferma del push remoto sono allegati al pacchetto in
`documenti/09_CONFERMA_CONSEGNA_RC52.md`. Sono generati dopo il commit per evitare
un autoriferimento Git nel contenuto del commit stesso. Il registro sopra indica
l'intera base di confronto; il pacchetto non contiene lo ZIP applicativo precedente.
