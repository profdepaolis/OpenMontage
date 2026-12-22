# RC5.1 — matrice anomalie / correzione / prova

Ogni riga dice dove sta la correzione e **quale test la prova**. I test indicati
come eseguiti in sandbox sono verdi qui; quelli indicati come Mac sono
`NOT_TESTED` finché non vengono eseguiti sul Mac Intel.

| anomalia | correzione | prova eseguita qui | prova Mac (NOT_TESTED) |
|---|---|---|---|
| **A-RC5-07** versione non risolta nel pacchetto | `collaudo/percorsi_3753.py`; fase 0 che dichiara contesto e origine | `test_rc51_percorsi.py::test_percorsi_trova_la_versione_nel_pacchetto_estratto`, `::test_fase0_nel_pacchetto_estratto_non_dichiara_fail_di_versione` — **4 passed** | `collaudo_cumulativo_3753.sh --fase 0` dentro il pacchetto: 0 FAIL |
| **A-RC5-08** selezione implicita del backup e `rm -rf` | `sessione_collaudo_3753.py`; prova riscritta su HOME di sessione e registro | `test_rc51_sessione.py` (7 passed: rifiuto dell'estraneo, pulizia solo dei propri, estranei elencati e intatti); `test_rc51_prova_isolata.py::test_la_prova_non_cerca_piu_il_backup_piu_recente` | prova reale con backup preesistente: `Backup preesistenti … lasciati stare` |
| **A-RC5-09** `.venv` inesistente nel pacchetto | `ambiente_python_3753.py`; venv `--without-pip` + `.pth` verso le dipendenze già presenti | `test_rc51_sessione.py::test_ambiente_python_*`, `::test_la_prova_isolata_non_collega_venv_inesistenti` | macrofase 2-3 sul Mac |
| **A-RC5-10** `--cartella` non supportato dalla prova | contratto CLI della prova; fase 2 allineata | `test_rc51_prova_isolata.py::test_la_prova_dichiara_il_contratto_che_la_fase_2_usa`, `::test_fase_2_parla_con_la_prova_usando_i_suoi_parametri` | fase 2 con il pacchetto reale |
| **A-RC5-11** fase 4 misura un video esistente | `collaudo_render_reale_3753.py`; fase 4 `--reale`; senza `--reale` dichiara `NOT_TESTED` | `test_rc51_render_reale.py` — **5 passed** (misure su file costruito, attese della specifica, prerequisiti ⇒ NOT_TESTED, fase 4 onesta) | render da 625 fotogrammi, 25 s video e audio, 5 testi, logo, firma, QC |
| **A-RC5-12** rollback senza percorsi espliciti | installer: `--rollback` senza percorso ⇒ exit 64; `--cartella` obbligatoria; doc `02_ROLLBACK_ESPLICITO.md` | eseguito a mano: `--rollback --cartella …` ⇒ **exit 64** con esempio e elenco backup; `--rollback /inesistente --cartella …` ⇒ FAIL 1 | rollback su un backup reale della sessione |
| **A-RC5-13** collaudo di isolamento assente | `collaudo_isolamento_3753.sh` (sei macrofasi) | `test_rc51_isolamento.py` — **3 passed**; macrofasi 1/2/3/5/6 eseguite in sandbox su installazione finta | macrofasi 1→6 sull'installazione vera |

## Esiti delle macrofasi in sandbox (installazione finta, non è evidenza Mac)

| macrofase | esito | nota |
|---|---|---|
| 1 prepara | PASS 9 · FAIL 0 | copia 11 MB, ambiente scritto, porta libera, originale sigillato |
| 2 installa | PASS 2 · FAIL 0 | installer `exit 2` = PASS con 12 avvisi; backup registrato nella sessione |
| 3 test | PASS 2 · FAIL 0 | suite di fumo sulla copia; senza pytest ⇒ `NOT_TESTED`, non installazione |
| 4 render | FAIL 1 · motivo scritto | progetto finto senza logo: `Richiede intervento · Logo originale KORA non trovato` — il comportamento è quello voluto |
| 5 rollback | `NOT_TESTED` senza `--backup` · rifiuta l'estraneo · PASS col proprio backup | nessun backup implicito |
| 6 evidenze | PASS 4 · FAIL 0 | manifest di 800 file, indice, originale intatto |

## Le sette cose che il PO deve poter leggere senza chiedere

1. **Che cosa è stato eseguito**: i comandi sono in `01_ISTRUZIONI_MAC_INTEL.md`,
   uno per macrofase.
2. **Con quali esiti**: ogni macrofase scrive un JSON con PASS/FAIL/WARN/NOT_TESTED.
3. **Su quale build**: `VERSIONE`, `MANIFEST_SHA256.md` e il commit sono nel
   pacchetto; `verifica_pacchetto.py` confronta il contenuto con il commit.
4. **Che cosa non è stato provato**: le voci `NOT_TESTED` restano scritte, non
   spariscono.
5. **Come si torna indietro**: `02_ROLLBACK_ESPLICITO.md`, con backup e cartella
   dichiarati in ogni comando.
6. **Che l'originale non è stato toccato**: impronta SHA-256 sigillata in macro 1 e
   ricontrollata in macro 6.
7. **Che nessun provider esterno è stato chiamato**: ambiente senza `*_API_KEY`,
   proxy verso `127.0.0.1:9`, `KORA_COLLAUDO_OFFLINE=1`.
