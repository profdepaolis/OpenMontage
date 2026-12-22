# RC5 — sintesi della release 3.7.5.3

## Che cosa è questa release

La 3.7.5.3 chiude le anomalie aperte in RC4 (A-RC4-01 … A-RC4-11) su quattro
fronti, e li chiude con una prova misurabile per ognuno:

1. **il fotogramma che si perde** (A-RC4-07): la cache delle clip si riusa solo se
   la clip **si decodifica** e ha il numero di fotogrammi che il piano dichiara.
   Il montaggio conta i fotogrammi del file finale, e dice in quale stadio si
   perdono: piano, clip o montaggio (`render_graph.json`).
2. **i derivati che si ereditano** (A-RC4-08): duplicare un progetto copia il
   creativo e **non** i derivati; il registro `derivati_invalidati.json` dice che
   cosa è stato lasciato fuori e perché.
3. **ciò che non è stato dimostrato difettoso resta** (A-RC4-10): il doppio fps è
   documentato e protetto da un test, non rimosso «per pulizia».
4. **la verità degli stati** (A-RC4-02, Home): `.env` assente non è «credenziali
   assenti»; un motore configurato non è un motore attivo; l'ultima inferenza è
   storia, non prova; nessuna riconnessione automatica.

## Come è stata ricostruita

La RC5 precedente è andata perduta con il riazzeramento del workspace (i commit
non erano arrivati su `origin`). Questa ricostruzione parte da **RC4 `c774661`**,
che resta immutabile su `origin` e nel tag `rc4-c774661`, ed è fatta a blocchi
autonomi, ognuno con test, registro aggiornato e **push verificato**:

| blocco | commit | contenuto |
|---|---|---|
| 0 | `b856546` | ambiente, protocollo di persistenza, piano |
| A | `abd2896` | `core/eseguibili.py`, blocco `eseguibili` nel manifest (A-RC4-11) |
| B | `c0349f9` | `agents/scene_cache.py`, `-frames:v`, misura e grafo del render (A-RC4-07/09) |
| C | `de18420` | duplicazione senza derivati, revisioni e `stato_export` spiegati (A-RC4-08) |
| D | `c14cda4` | credenziali dichiarate, `stato_motore`, contratti preservati (A-RC4-02) |
| E | `599121d` | collaudo cumulativo, una fase un comando (fasi 0–5) |
| F | *(questo)* | suite contro baseline, documenti, pacchetto, deposito |

## Regola che vale per tutto il documento

**Ciò che non è stato eseguito qui non è PASS.** Ogni tabella distingue PASS,
WARN e NOT_TESTED, e le sezioni «cosa resta al PO» elencano esplicitamente le
prove che solo il Mac Intel può dare. I numeri riportati vengono dalle esecuzioni
di questo workspace, non da quelle della RC5 perduta (che sono non verificabili).

## Che cosa il PO deve fare, in ordine

1. `bash collaudo_cumulativo_3753.sh --fase 0` — ambiente (una fase, un comando).
2. `--fase 1 --pacchetto ~/KORA_3.7.5.3_…_rc5.zip` — il pacchetto è quello che dice.
3. `--fase 2 --cartella "<copia isolata>"` — rollback provato dove si può sbagliare.
4. `--fase 3 --cartella "<installazione>"` — struttura, database, tipografia, firma.
5. `--fase 4 --db "<copia db>" --progetto prj_… --logo "<LOGO KORA.PNG>"` — il
   render integrale: 625 fotogrammi, 1080×1920, 25 fps, QC, export, revisioni.
6. `--fase 5 --db "<copia db>" --progetto prj_…` — Teaser01/02 sullo storyboard.
7. ascolto e visione del reel: la sola prova che nessuno strumento può dare.
