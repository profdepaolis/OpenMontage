# RC5.1 — rapporto tecnico dell'addendum correttivo

Questo addendum tocca **solo gli strumenti di collaudo, l'installer e la
documentazione**. Il motore creativo e il renderer non sono stati modificati: non
c'era un difetto dimostrato dai test che li riguardasse.

## 1. Che cosa ha trovato la verifica indipendente

| anomalia | dove stava | effetto |
|---|---|---|
| **A-RC5-07** | fase 0 leggeva `VERSIONE` da un solo percorso (`RADICE/VERSIONE`) | nel pacchetto estratto la radice del collaudo è `app/`: il file c'era, ma un livello sopra ⇒ 1 FAIL falso |
| **A-RC5-08** | `prova_copia_isolata_3753.sh` cercava «il backup più recente» nella HOME vera e poi faceva `rm -rf` su ciò che trovava | un backup preesistente poteva essere scelto e cancellato |
| **A-RC5-09** | la copia riceveva un collegamento `copia/.venv -> RADICE/.venv` | nel pacchetto estratto quel `.venv` non esiste: collegamento appeso |
| **A-RC5-10** | la fase 2 chiamava la prova con `--cartella`, che la prova non conosceva | la fase 2 finiva su «opzione non riconosciuta» invece di provare qualcosa |
| **A-RC5-11** | la fase 4 misurava un video esistente | misura, non dimostrazione: la correzione del 624/625 non era provata da un render fatto durante il collaudo |
| **A-RC5-12** | il rollback documentato non diceva backup e destinazione; l'installer sceglieva da sé «l'ultimo backup» | comando non riproducibile, e pericoloso |
| **A-RC5-13** | mancava un collaudo di isolamento completo per Mac Intel | ogni passo richiedeva microinterventi manuali del PO |

## 2. Che cosa è stato fatto

**A-RC5-07 — `collaudo/percorsi_3753.py` (nuovo).** Distingue *repository*,
*pacchetto estratto* e *installazione*, trova `VERSIONE` dove sta davvero e dice
l'origine (`… · da /…/VERSIONE`). La fase 0 ora dichiara anche il contesto:
`Contesto del collaudo — pacchetto · codice in …/app`.

**A-RC5-08 — `collaudo/sessione_collaudo_3753.py` (nuovo).** Ogni collaudo ha una
sessione con HOME dedicata, registro `backups.tsv` e regola unica: si usa e si
cancella **solo** ciò che è registrato con l'id di quella sessione. I backup
preesistenti si contano all'inizio, si ricontano alla fine e restano dove sono.
Nella prova: `Backup preesistenti dichiarati e lasciati stare · 1 nella HOME vera`.

**A-RC5-09 — `collaudo/ambiente_python_3753.py` (nuovo).** L'interprete si risolve
tra `KORA_COLLAUDO_PYTHON`, `.venv` della radice, `.venv` della cartella,
sessione, PATH. Se un modulo manca, l'ambiente si crea con
`venv --without-pip --system-site-packages`: **senza pip** non esiste il comando
che potrebbe installare qualcosa. Le dipendenze già presenti si rendono visibili
con un file `.pth`.

**A-RC5-10 — contratto CLI.** `prova_copia_isolata_3753.sh` accetta `--cartella`,
`--zip`, `--script`, `--sessione`, `--out`, `--porta`, `--python`,
`--simula-fallimento`, `--conserva`. La fase 2 le passa esattamente quelle.

**A-RC5-11 — `collaudo/collaudo_render_reale_3753.py` (nuovo).** Duplica il
progetto in una copia, esegue `run_production_pipeline` del renderer di
produzione e poi **misura** il file: 625 fotogrammi, 25 fps, 25 s di video e di
audio, 1080×1920, testi attivi, logo finale, firma istituzionale, manifest
FFmpeg, grafo, QC, revisioni, nessuna credenziale in ambiente. L'originale è
sigillato con SHA-256 e ricontrollato. La fase 4 senza `--reale` ora dichiara
`NOT_TESTED «Render eseguito da questo collaudo»`: un video esistente non è più
presentabile come prova.

**A-RC5-12 — rollback esplicito.** L'installer non sceglie più niente da solo:
`--rollback` senza percorso esce con **64** stampando l'esempio esatto e i backup
disponibili; senza `--cartella` non parte. Vedi `02_ROLLBACK_ESPLICITO.md`.

**A-RC5-13 — `collaudo/collaudo_isolamento_3753.sh` (nuovo).** Sei macrofasi, un
comando ciascuna: `1 prepara · 2 installa · 3 test · 4 render · 5 rollback ·
6 evidenze`. Copia autonoma, HOME dedicata, `KORA_DATA_DIR`/`KORA_DB_PATH`
riallocati, proxy verso `127.0.0.1:9`, chiavi rimosse dall'ambiente, porta
dedicata, backup registrati, database originale sigillato e ricontrollato.

## 3. Esiti eseguiti in questa sandbox (non sul Mac)

| prova | comando | esito |
|---|---|---|
| percorsi e versione | `pytest tests/kora_studio/test_rc51_percorsi.py` | **4 passed** (pacchetto, repository, installazione, fase 0 nel pacchetto) |
| sessione e ambiente | `pytest tests/kora_studio/test_rc51_sessione.py` | **7 passed** |
| prova copia isolata | `prova_copia_isolata_3753.sh --simula-fallimento` sul pacchetto reale | **30 controlli · 30 PASS · 0 FAIL**, anche con un backup preesistente nella HOME |
| contratto fase 2 | `pytest tests/kora_studio/test_rc51_prova_isolata.py` | **4 passed** |
| render reale | `pytest tests/kora_studio/test_rc51_render_reale.py` | **5 passed** (misure su file costruito, attese, prerequisiti ⇒ NOT_TESTED) |
| isolamento | `pytest tests/kora_studio/test_rc51_isolamento.py` | **3 passed** |
| macrofasi in sandbox | `collaudo_isolamento_3753.sh --macro 1…6` | 1: PASS 9 · 2: PASS 2 · 3: PASS 2 · 5: NOT_TESTED senza `--backup`, rifiuta l'estraneo, PASS col proprio · 6: PASS 4 |
| fase 4 senza render | `collaudo_cumulativo_3753.sh --fase 4` | `NOT_TESTED Render eseguito da questo collaudo` |
| rollback senza backup | `aggiorna_kora_3.7.5.3.sh --rollback --cartella …` | exit **64** con esempio esplicito |

La macrofase 4 su un progetto finto **senza logo** si ferma e lo scrive:
`Richiede intervento · Logo originale KORA non trovato`. Non è un PASS mascherato.

## 4. Che cosa resta al PO

Le fasi Mac restano `NOT_TESTED` finché non vengono eseguite là:

1. macrofase 1 sull'installazione vera (copia, non sostituzione);
2. macrofase 2, poi 3;
3. macrofase 4 con il progetto `prj_0614530f2c` e il logo vero;
4. ascolto e visione del reel prodotto;
5. macrofase 5 su un backup **della sessione**, e solo dopo aver visto il risultato;
6. macrofase 6 per sigillare evidenze e indice.

Nessuna di queste è dichiarata superata in questo documento.
