# RC5.2 · Registro delle anomalie residue e delle condizioni operative

**Data:** 2026-12-26 · **Ambito:** pacchetto `KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2.zip` · **Motore:** `2fe1f6c`
**Scopo:** elencare, **una per una**, le 7 failure preesistenti con la loro classificazione,
il comportamento richiesto sul Mac Intel, e le anomalie residue note con il loro impatto.
Nessuna di queste voci autorizza la promozione in produzione. Nessuna asserzione è stata
alterata; nessun QC è stato attenuato; nessuna anomalia è stata dichiarata «irrilevante».

## 1. I 7 fallimenti preesistenti (baseline `fdcb0d3` 7F/1108P → RC5.2 `2fe1f6c` 7F/1116P · +8 · 0 regressioni)

| # | test (percorso) | classe | analisi | azione sulla copia Mac Intel |
|---|---|---|---|---|
| 1 | `tests/kora_studio/test_rc3_mac.py::test_mac01_livello_b_harness_con_fixture` | A · ambiente (tooling Mac) | Lo harness del collaudo firma (livello B: MP3 approvato sulla copia byte-identica) richiede l'ambiente reale; su questo sandbox il test **passa** (verificato 2026-12-26, 2,91 s): il FAIL storico era dovuto a `/tmp` saturo e fixture assenti. Non è un difetto del prodotto. | Eseguire `collaudo_asset_autentico_3753.py` sulla copia del Mac Intel; se l'asset esiste deve essere PASS, altrimenti NOT_TESTED (non è un PASS). Se fallisce sul Mac: FAIL nominato, il collaudo si ferma. |
| 2 | `tests/kora_studio/test_rc4_installer_strumenti.py::test_verifica_preventiva_esegue_il_collaudo_3753_del_pacchetto` (×4 con #3–#5) | A · ambiente (build del pacchetto reale) | Il test ricostruisce l'intera RC4 con `zip`/`unzip` e la usa per pilotare l'installer su una destinazione ricostruita. In questo ambiente mancavano zip/unzip/`/tmp` in misura sufficiente. Il pacchetto RC5.2 viene costruito con lo stesso script (provato qui: la costruzione riesce), il che cambia la premessa del test. | Il collaudo Mac riesegue la suite **sulla copia installata** con il pacchetto vero (FFmpeg 8.0.1, zip/unzip di sistema). I quattro test devono risultare verdi; in caso contrario il macrofase 3 fallisce e il collaudo si ferma. NON sono da saltare su Mac. |
| 3 | `test_verifica_preventiva_applica_la_classificazione_mac06` | A · idem | idem | idem |
| 4 | `test_il_vecchio_strumento_vedrebbe_da_reimportare_e_il_nuovo_no` | A · idem | idem | idem |
| 5 | `test_applicazione_usa_gli_strumenti_dell_installazione` | A · idem | idem | idem |
| 6 | `tests/kora_studio/test_v3742_tipografia_manuale.py::test_anteprima_manuale_su_fondo_chiaro_senza_velo` | A · ambiente (misura su pixel reali) | La decisione «fondo non misurabile» arriva dalla misura dell'anteprima (`_fotogramma_atomico` + `misura_lettere`): il ramo «manuale» della decisione non viene raggiunto perché `manuale` risulta `None` dopo la normalizzazione della richiesta sullo stile risolto. Comportamento identico su baseline e su RC5.2 (2 run su 2): **non è una regressione**. L'asserzione non è stata toccata. | Rileggere l'output del test sul Mac (FFmpeg 8.0.1 misura il fotogramma reale del fondo chiaro). Se persiste identico: FAIL dichiarato, il collaudo si ferma, nessuna correzione manuale durante il collaudo. |
| 7 | `tests/kora_studio/test_v3742_tipografia_manuale.py::test_l_anteprima_e_il_render_decidono_la_stessa_cosa` | A · ambiente (misura su pixel reali + decodifica video) | Come #6; in più richiede il rendering reale via ffmpeg per il confronto anteprima ↔ MP4. Qui: SKIP senza ffmpeg, FAIL deterministico una volta installato `imageio-ffmpeg`. Stesso esito su baseline. | Sul Mac (FFmpeg/FFprobe 8.0.1) il test gira davvero: esito riportato nel JUnit del collaudo. FAIL ⇒ il collaudo si ferma. |

**Regola:** queste 7 voci non sono scontate né «probabilmente irrilevanti su macOS».
Il criterio di chiusura resta: **suite verde sulla copia Mac Intel con la toolchain pinnata**,
oppure FAIL ferma tutto. Nessun `xfail` aggiunto, nessun `skip` introdotto, nessun threshold
alzato, nessun `KORA_ACCETTA_CLIP_INCOMPLETE`.

## 2. Anomalia di dipendenza dal tempo (timing)

| test | fenomeno | comportamento osservato | azione |
|---|---|---|---|
| `tests/kora_studio/test_cestino.py::test_un_progetto_in_produzione_non_si_puo_cestinare` | Il DELETE può restituire 200 se il job automatico alla creazione è già terminato (errore di rete/ffmpeg assente) | verde in isolamento e nella run finale RC5.2; rosso in una run sotto saturazione disco | Documentato, non forzato: l'asserzione resta. La suite finale sul Mac è il giudice. |

## 3. Lock di produzione (P4): verifiche richieste e procedura per lock orfani

**Verifiche eseguite nel codice** (`media_tools.produzione_lock`, test P8 3 prove verdi):

- acquisizione con `O_CREAT|O_EXCL` e scrittura atomica (write su `.tmp` + rename, fsync);
- rilascio in `finally` su ogni esito, inclusi timeout e `AnomaliaClipFrame`;
- lock stale **solo** se il PID non esiste (`os.kill(pid, 0)` → `ESRCH`) **oppure** il PID
  appartiene a un altro host (hostname nel file) **e** l'età > 2×timeout di montaggio;
- **mai** rimozione automatica di un lock stale; secondo richiedente rifiutato con errore
  nominato (pid, job, fase, durata, percorso del lock);
- il lock copre anteprime, export e l'intero ciclo mutante del progetto; la duplicazione
  lo rispetta se il sorgente è in produzione.

**Deadlock / ricorsione / blocco permanente:** il lock **non** è rientrante per costruzione
(l'acquisizione rifiuta il secondo acquirente sullo stesso progetto, anche dallo stesso PID
— i passi interni allo stesso job non lo riacquisiscono). Non ci sono attese bloccanti:
`acquisisci` solleva subito. Nessun percorso di codice attende il rilascio del lock.

**Lock orfano (procedura manuale obbligatoria — nessuna rimozione automatica):**

1. Leggere il lock: `cat "<cartella progetto>/.kora_produzione.lock"` — contiene
   `pid`, `hostname`, `job_id`, `fase`, `avviato_utc`.
2. Verificare il processo sul Mac: `ps -p <pid> -o pid,comm,etime`.
3. Se il processo **non esiste** (`ps` → nessun output) **e** l'hostname nel lock è
   questo Mac **e** l'età supera 2× il timeout di montaggio (default 1200 s), il lock è
   orfano: l'operatore può rimuoverlo con
   `rm "<cartella progetto>/.kora_produzione.lock"`.
4. Se il processo esiste o l'hostname è un altro host: **non** toccare; il lock è dello
   stato in corso o di un'altra macchina. Riportare al PO con il contenuto del lock.
5. Registrare la rimozione (data, operatore, percorso, contenuto del lock) in un file di
   evidenza della sessione di collaudo (`evidenze/lock_rimosso_<timestamp>.txt`).
6. In dubbio: non rimuovere. L'aggiornamento operativo non si esegue con lock orfani in
   progetti in produzione.

**Bundle `.tmp` orfani:** un crash tra misura e pubblicazione può lasciare
`<project_dir>/.tmp/<nome>.mp4.<pid>-<ms>.tmp`. Sono identificabili per nome+PID,
mai letti come input validi, e si rimuovono **manualmente** dopo la verifica del percorso.

## 4. Residui dichiarati della RC5.2 (non bloccanti per il collaudo, bloccanti per la promozione)

| # | anomalia | provenienza | impatto | chiusura richiesta |
|---|---|---|---|---|
| R1 | Causa radice del troncamento non dimostrata (H-A/H-B/H-D) | RC5.2 | Basso: la difesa è strutturale | Evidenza del render reale sul Mac Intel o accettazione PO del rischio residuo |
| R2 | Anteprime/export/duplicazione sotto lock P4 estesi | P4 esteso | Null se il collaudo funzionale passa | Il collaudo Mac esegue i percorsi estesi; FAIL ⇒ rollback |
| R3 | PNG dei testi dipendenti dalla directory dei sottotitoli nel duplicato | P6 | Se il controllo gemellaggio fallisce, il duplicato non si completa (fail esplicito) | Verificato dal collaudo (Fase 5) |
| R4 | Fixture autentiche Teaser 01/02 mai fabbricate | registro 06 | Confronto visivo delegato al PO | Approvazione audiovisiva del PO |
| R5 | 7 failure preesistenti ambientali (§1) | baseline | Nessun impatto sul prodotto; rischio di suite rossa sul Mac se la toolchain differisce | Suite verde sul Mac o FAIL ferma il collaudo |
| R6 | `test_un_progetto_in_produzione…` timing-dipendente (§2) | baseline | Flaky sotto pressione | Giudice: run finale del collaudo |
| R7 | Asset istituzionale non firmato dal punto di vista della distribuzione | prodotto | Nessuno: il collaudo verifica SHA `d7d6ebae…52b2` | Verifica costante a ogni release |
| R8 | `manifest_executables.json` con path assoluti della copia | collaudo | Se la copia viene spostata, l'analisi dichiara i path storici | Dichiarato nel rapporto; nessuna riscrittura di artefatti |
| R9 | Deleting `.git` time (175 MB) nella workspace CI | sviluppo | Nessun impatto sul pacchetto (ZIP costruito senza `.git`) | — |

## 5. Impatti operativi residui

- **Promozione in produzione:** VIETATA fino a (1) collaudo Mac Intel superato, (2)
  approvazione audiovisiva del PO sul Reel del duplicato, (3) comando unico di
  aggiornamento operativo eseguito con backup verificato e rollback pronto.
- **Baseline 3.7.5.2:** intatta; nessuna promozione, nessuna migrazione distruttiva,
  nessun downgrade silenzioso.
- **Firma istituzionale:** SHA-256 `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`;
  il collaudo ne confronta l'impronta **prima** e **dopo** e non la riscrive mai.
- **Provider AI:** nessuna chiamata in collaudo; `CARTESIA_API_KEY` assente dai
  sottoprocessi (rimossa in ambiente); `KORA_ACCETTA_CLIP_INCOMPLETE` non introdotto.
