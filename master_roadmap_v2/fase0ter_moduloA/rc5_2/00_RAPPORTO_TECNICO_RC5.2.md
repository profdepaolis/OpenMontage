# RC5.2 · Rapporto tecnico — cause radice e correzioni

**Versione in prova**: 3.7.5.3 · **ramo** `arena/36db4987-openmontage` · **base RC4** `c774661` (tag `rc4-c774661`, intoccata)
**Mandato**: `KORA_MANDATO_CORRETTIVO_UNIFICATO_RC52.md` (Drive `1PbSQ1acoB7dkVkEymHMoMA4bMV3_vi6x`)
**Stato**: correzioni pronte e provate in laboratorio; **il render reale su Mac Intel non è stato eseguito in questa sede** — nessun PASS di render è dichiarato qui.

---

## 1 · Cosa ha respinto la RC5.1

Il collaudo reale su Mac Intel (`prj_0614530f2c` → duplicato `prj_62154ab84c`, job `job_6f0ec873a9`, render 117 s) ha dato **16 PASS · 6 FAIL · 4 WARN · 1 NOT_TESTED**, con un MP4 di **298 fotogrammi** invece di 625, **11,92 s** invece di 25, testi alterati e contati male, firma non udibile, QC vuoto, manifest di eseguibili, grafo di render ed export non rilevati.

Il rapporto del collaudo conteneva però una contraddizione che vale più degli altri numeri: dichiarava **zero scene con testo**, mentre l'osservazione del video ne vedeva almeno due. Un conteggio che sbaglia in difetto non è una misura del prodotto: è un difetto dello strumento. Da lì la RC5.2 parte con un principio diverso dalla RC5.1: **prima si stabilisce chi sta sbagliando — il prodotto, il collaudo o l'ambiente — e solo dopo si corregge.**

## 2 · Le tre attribuzioni

| attribuzione | anomalie | come si riconosce |
|---|---|---|
| **ambiente** (Bash 3.2, credenziali ereditate, HOME) | 01, 11 | il difetto sparisce cambiando interprete o HOME |
| **collaudo** (misura, diagnostica, fixture, riallocazione) | 02, 03, 04, 05, 06, 09, 10, 12, 13, 14, 18 | il difetto resta anche con un prodotto sano; la fonte della misura non regge il confronto con un'altra fonte |
| **prodotto** (catena di render, mix, timeline) | 07, 08, 15, 16, 17 | il difetto si riproduce su una catena ricostruita da zero, e cala in un punto preciso della catena |

Le anomalie 07, 08, 16, 17 restano **aperte per il prodotto** finché il render reale non le misura con gli strumenti nuovi: la RC5.2 non le dichiara risolte, le rende **misurabili**.

## 3 · Cause radice, una per una

### A-RC51-01 · Bash 3.2 con espansione seguita da Unicode — **causa accertata, corretta**

Sul Mac Intel `bash` è la 3.2.57. In `$NOME` non protetto da graffe, seguito subito da un carattere accentato o da una virgoletta tipografica (» …), i byte del carattere possono essere assorbiti nel nome della variabile: la stringa si tronca, il messaggio si rompe, e in un `case`/`if` il ramo preso non è quello previsto.

Trovati **9 punti** in tre script distribuiti (installer `aggiorna_kora_3.7.5.3.sh` r.301, `installa_asr.sh` r.81/103/127, `collaudo_isolamento_3753.sh` r.177/183/356/358). Correzione meccanica, nessun cambio di comportamento: `$rel»` → `${rel}»`.

Lo strumento `verifica_bash32_3753.py` cerca sia questo difetto (P1) sia i costrutti che in Bash 3.2 non esistono — `mapfile`, `readarray`, `declare -A`, `local -n`, `${v,,}`, `${v^^}`, `&>`, `wait -n`, `[[ -v ]]`, globstar (P2). Oggi: **24 script, 0 violazioni**. Il pacchetto RC5.2 non si costruisce se il controllo non passa.

### A-RC51-02/03 · Riallocazione incompleta e percorso assoluto nel `meta.json` della firma — **causa accertata, corretta**

La copia isolata veniva creata e l'ambiente riceveva `KORA_DATA_DIR`/`KORA_DB_PATH` nuovi, ma **i metadati no**: il `meta.json` della firma continuava a puntare a `/Users/<po>/KORA_prova_3.7.5.3_RC51/…`, e il database della copia conservava le preferenze con il percorso vecchio. Una copia che si crede ancora l'originale non è una copia isolata.

`rilocalizza_3753.py` cerca i riferimenti al percorso di origine in **file di testo** e **nel database** (tabella per tabella, solo colonne di testo), li riscrive con `--applica` lasciando una copia di ogni file toccato e del database in `.rilocalizza_backup/` e `*.prima_rilocalizzazione`, poi **ricerca**: se resta qualcosa è FAIL. La verifica dopo la riscrittura è la parte che alla RC5.1 mancava.

### A-RC51-04/05 · Collaudo della firma PRE incompatibile e diagnostica incompleta — **causa accertata, corretta**

Il collaudo della firma PRE non era compatibile con il percorso riallocato, e «firma non udibile» veniva dichiarato **senza** dire dove la firma fosse stata inserita né quanto suonasse. Una diagnosi senza collocazione non è una diagnosi.

`firma_diagnostica_3753.py` separa le tre domande e le risponde con numeri:

1. **l'asset è l'istituzionale?** SHA-256 contro `d7d6ebae…`, durata 2,586 s ± 0,08;
2. **il mix la colloca?** finestra dichiarata in `audio_mix.json`/`render_manifest.json`; se nessun manifest la dichiara → FAIL *diagnostica incompleta*, non verdetto;
3. **si riconosce nel mix?** correlazione normalizzata **nella finestra allineata** (non sull'intero file, che falsa il risultato) e SNR della firma rispetto al resto della finestra: PASS se ρ ≥ 0,35 e SNR ≥ −10 dB; **firma presente ma sepolta** è un esito distinto da **firma assente**, perché le due cose si correggono in modo diverso.

Sulla prova sintetica: firma sotto musica più forte → ρ 0,51, SNR −4,5 dB (PASS, «si sente»); solo musica → ρ 0,02, SNR −33,8 dB (FAIL); firma tre volte più forte → ρ 0,87, SNR +5,1 dB. Se la finestra si sbaglia di 4 secondi il picco sparisce: è il motivo per cui l'offset si applica **una volta sola** sul tempo assoluto dei pacchetti.

### A-RC51-06 · Fixture autentiche mancanti — **aperta, per progetto**

Servono Teaser 01 e Teaser 02 autentici. **Non si fabbricano**: una fixture inventata per far passare una prova è un falso nel rapporto. Resta NOT_TESTED finché il PO non fornisce gli originali; il pacchetto li cerca e, se mancano, lo dice.

### A-RC51-07/08 · 298 fotogrammi invece di 625, durata 11,92 s invece di 25 — **causa non ancora attribuita: ora è misurabile**

Questi due sono il cuore della RC5.1 respinta. Ricostruendo il codice si trovano quattro punti in cui i fotogrammi possono sparire, e la RC5.1 non li ha distinti:

1. `cinematic_editor._misura_e_contrassegna` misura ogni clip con `scene_cache.misura_clip` e solleva `AnomaliaClipFrame` se `frame_decodificati != attesi` — **a meno che** `KORA_ACCETTA_CLIP_INCOMPLETE=1`. Con quella variabile nell'ambiente, clip incomplete passano e il montaggio finale è più corto del previsto;
2. la cache: una clip con meno fotogrammi riusata al posto di una completa;
3. la timeline: scene tagliate o non concatenate;
4. la frequenza: se il MP4 dichiara una frequenza diversa da quella del progetto (A-RC4-10, «doppio fps»), la stessa sequenza di fotogrammi dura la metà.

`analisi_stadi_3753.py` percorre la catena e, per ogni stadio, scrive **atteso e misurato**: storyboard in archivio (scene, `duration_frames`, fps) → cache (per ogni clip `frame_attesi`/`frame_decodificati` dal contrassegno) → MP4 (fotogrammi decodificati, fps, durata video e audio, formato) → QC → manifest → revisioni. Il numero che cala dice **dove** cala. Nella prova di laboratorio la condizione della RC5.1 è riprodotta esattamente: storyboard da 623 fotogrammi e MP4 da 298 → *«298 decodificati su 623 dichiarati (47,8 %)»*, FAIL allo stadio MP4, con la cache che mostra la clip incompleta (89 attesi, 42 decodificati) prima ancora di arrivare al video.

Nota che vale come indizio, non come prova: nella RC5.1 anche l'**audio** dura 11,908 s. Se musica e sound design seguono la timeline, una timeline da 12 s e non da 25 s sposterebbe l'ipotesi dall'MP4 alla **costruzione della timeline**. La macrofase 7 distingue i due casi; fino ad allora la causa resta non attribuita.

### A-RC51-09 · Testi alterati e conteggio errato — **difetto del collaudo accertato, alterazione da verificare**

Il rapporto dichiarava zero scene con testo mentre il video ne mostrava almeno due. `analisi_stadi_3753.py` conta i testi **sul campo che il renderer legge davvero** (`screen_text` e sinonimi), scena per scena, e riporta anche i campi usati; con `--testi-visti N` il confronto con l'osservazione diventa un esito: se lo strumento dice 0 e il PO ne vede 2, esce un FAIL che nomina il **conteggio** — non il video. L'alterazione tipografica vera e propria (stile e timing) resta da misurare sul render: la macrofase 7 riporta i testi presenti, la verifica visiva resta al collaudo.

### A-RC51-10 · QC vuoto — **causa non ancora attribuita**

`qc_report_json` vuoto significa o che il QC non è stato eseguito, o che è stato eseguito e non ha scritto nulla, o che il collaudo ha letto un progetto sbagliato. L'analisi dichiara **quante voci** ci sono e da quale progetto le ha lette, e collega la voce al `project_id`: un QC vuoto su un progetto che ha renderizzato è un FAIL del prodotto; un QC letto dal progetto sbagliato è un FAIL del collaudo. La distinzione è nel rapporto, non nella testa di chi legge.

### A-RC51-11 · `FREELLMAPI_API_KEY` ereditata — **causa accertata, corretta**

La HOME di collaudo ereditava la chiave dall'ambiente reale. L'ambiente della macrofase 1 azzera già le chiavi note; ora `rilocalizza_3753.py --escludi-credenziali` azzera **qualunque** variabile con nome da credenziale nei file di ambiente della copia, conserva il file originale in `.rilocalizza_backup/`, e stampa **solo i nomi**. Le prove verificano che il valore non compaia né a schermo né nel rapporto.

### A-RC51-12/13/14 · Manifest eseguibili, grafo di render, manifest export — **in parte difetto del collaudo**

Il rapporto RC5.1 diceva «non rilevati». Lo strumento cercava i file in un solo posto, nella cartella del progetto, mentre il pacchetto scrive i manifest in luoghi diversi (`render_manifest.json`, `manifest_core.json`, `exports/`, e il manifest degli eseguibili accanto agli strumenti). `analisi_stadi_3753.py` cerca in più posizioni e **dichiara dove ha trovato** (o non trovato) ciascun manifest. Se il file non c'è in nessuna delle posizioni previste, è un difetto del prodotto e resta FAIL.

### A-RC51-15/16/17 · Verifica della firma nel prodotto, firma non udibile, payoff — **strumenti nuovi, prodotto da verificare**

A-RC51-15 riguarda il prodotto: il render deve verificare da sé la firma inserita. La RC5.2 non riscrive il mixer — non è autorizzato un intervento non necessario — ma aggiunge il controllo indipendente che il collaudo non aveva. A-RC51-17 (payoff) resta **non dimostrato**: l'analisi verifica che il payoff sia previsto nelle preferenze e che la coda del mix non sia muta, ma la conservazione del fotogramma finale si giudica sul render.

### A-RC51-18 · Falsa segnalazione «da reimportare» — **difetto del collaudo, riconosciuto**

`test_v3742_tipografia_manuale` fallisce anche su `c774661`: il difetto è preesistente, non introdotto dalla RC5.1, e la segnalazione di reimportazione tipografica era falsa. In RC5.2 il giudizio si dà per **identità di test** confrontando i JUnit (`confronta_junit.py`): un test che fallisce uguale prima e dopo non è una regressione; un test che passa prima e fallisce dopo lo è, e si nomina.

## 4 · Cosa è cambiato nel collaudo (riepilogo operativo)

| prima (RC5.1) | ora (RC5.2) |
|---|---|
| 6 macrofasi | **7**: la settima analizza il risultato, non lo produce |
| riallocazione = variabili d'ambiente | riallocazione = file + metadati + database, **riverificata** dopo la riscrittura |
| credenziali: `unset` delle note | azzeramento per nome, backup conservato, **solo nomi** nel rapporto |
| «firma non udibile» senza collocazione | asset (SHA-256, durata) + finestra dichiarata + ρ e SNR misurati |
| «298/625» senza sapere dove | catena per stadi con atteso e misurato, cache compresa |
| conteggi in un punto solo | conteggi con la fonte dichiarata accanto |
| compatibilità Bash 3.2 per esperienza | controllo automatico su 24 script, 0 violazioni |

## 5 · Prove

- **24 prove RC5.1/RC5.2 verdi** (48 con le prove RC5 collegate): `test_rc52_analisi_stadi` 6, `test_rc52_firma_diagnostica` 6, `test_rc52_rilocalizza` 6, `test_rc52_bash32` 3, `test_rc52_macrofasi` 4, più le 23 della RC5.1.
- Le prove costruiscono **artefatti veri**: video H.264 con un numero esatto di fotogrammi (per riprodurre 298/623), audio AAC con e senza la firma, database SQLite con lo schema del prodotto, `.env` con una credenziale.
- Regressioni comparative: si giudicano **per identità di test** (`confronta_junit.py`), non per numero complessivo. Riferimento RC5: baseline `c774661` 3758 PASS / 195 SKIP / 24 FAIL / 4 ERROR; RC5 `599121d` 3798 / 195 / 20 / 4; comuni 3981, peggiorati 0.

## 6 · Cosa resta aperto, dichiarato

| voce | stato | cosa serve |
|---|---|---|
| render reale su Mac Intel con 625 fotogrammi | **NOT_TESTED** | macrofasi 1→7 sulla copia isolata, con l'evidenza di ogni macrofase |
| causa di 298/625 e 11,92 s | **non attribuita** | l'analisi per stadi dirà in quale stadio cala |
| QC, manifest, firma udibile sul prodotto | **NOT_TESTED** | le stesse macrofasi 4 e 7 |
| Teaser 01/02 autentici | **NOT_TESTED** | le fixture originali dal PO; non si fabbricano |
| rollback reale | **NOT_TESTED** | macrofase 5 con `--backup` esplicito su un backup della sessione |

Nessuna di queste voci è un PASS. La RC5.2 consegna gli strumenti e le correzioni perché il collaudo reale possa finalmente **dire dove** la catena perde ciò che perde.
