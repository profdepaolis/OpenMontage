# RC5 — registro persistente di avanzamento

Questo file è il **punto di ripresa** di RC5. Va aggiornato e pushato a ogni
blocco, prima di qualsiasi altra cosa: se il workspace viene riazzerato, il
lavoro già pushato è l'unica cosa che resta.

---

## 0. Stato al momento di questo aggiornamento

| voce | valore |
|---|---|
| ramo di lavoro | `arena/36db4987-openmontage` (ramo di sessione, non rinominabile) |
| base RC4 preservata | `c7746615284114e0349930758cbc909944a2835a` (anche su `origin`) |
| tag di conservazione RC4 | `rc4-c774661` (pushato) |
| ultimo commit verificato su origin | `d09e16d` (blocco F) |
| versione dichiarata | `VERSIONE` = `3.7.5.3` (già in RC4) |
| stato | ricostruzione **completata**: blocchi 0–F chiusi e pushati |

### Perché il ramo è questo e non un ramo nuovo

Il mandato chiede un ramo dedicato alla ricostruzione. La piattaforma di questa
sessione lega il lavoro a **un solo ramo** (`arena/36db4987-openmontage`) e non
consente di crearne o usarne altri: cambiare ramo significherebbe perdere
l'associazione con la sessione e, di fatto, un secondo riazzeramento.

RC4 resta quindi **preservato e immutabile** in due modi che non richiedono un
ramo nuovo:

* il commit `c774661` è su `origin` e non viene riscritto (nessun rebase, nessun
  force-push, nessun amend di storia RC4);
* il tag `rc4-c774661` punta a quel commit ed è pubblicato su `origin`.

Ogni blocco RC5 aggiunge commit **sopra** `c774661`: la baseline stabile è
ricavabile in qualsiasi momento con `git checkout rc4-c774661`.

---

## 1. Protocollo di persistenza (obbligatorio)

1. Un blocco = codice + test pertinenti + questo registro aggiornato + **push**.
2. Dopo il push si verifica che il commit sia davvero su origin
   (`git ls-remote origin refs/heads/arena/36db4987-openmontage` == `git rev-parse HEAD`).
3. Se la verifica non passa, il blocco **non è chiuso**, anche se i test passano.
4. Nessun risultato di test viene scritto qui se non è stato rieseguito su questo
   commit: niente numeri ereditati, niente impronte copiate.

## 2. Ripresa dopo un riazzeramento

```bash
cd /home/user/OpenMontage
git fetch origin
git log --oneline -1 origin/arena/36db4987-openmontage   # deve combaciare con §6
git checkout arena/36db4987-openmontage 2>/dev/null || true
git reset --hard origin/arena/36db4987-openmontage
python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt -r requirements-dev.txt imageio-ffmpeg av
.venv/bin/python -c "import pytest, imageio_ffmpeg, av; print(pytest.__version__, imageio_ffmpeg.get_ffmpeg_exe(), av.__version__)"
```

`requirements.txt` + `requirements-dev.txt` + `imageio-ffmpeg` + `av` sono le
dipendenze usate da RC5 (le ultime due sono già importate dal motore in
`kora_studio/media_tools.py`: FFmpeg di riserva e lettura dei frame con PyAV).
In questo ambiente **`ffprobe` non esiste**: il motore usa PyAV, e ogni prova che
dipende dal binario `ffprobe` va dichiarata `NOT_TESTED`, non `PASS`.

## 3. Blocchi

| blocco | contenuto | stato |
|---|---|---|
| 0 | ambiente, ramo, registro, piano | **fatto** |
| A | tracciabilità FFmpeg e diagnostica del rendering | **fatto** (`abd2896` + grafo del render nel blocco B) |
| B | difetto 624/625 fotogrammi e validazione della cache | **fatto** |
| C | duplicazione progetti, manifest, revisioni, invalidazione artefatti | **fatto** |
| D | installer, diagnostica tipografica, indicatori dei motori AI | **fatto** |
| E | strumenti di collaudo cumulativo Mac Intel | **fatto** (fasi 0–5, un comando per fase) |
| F | test di regressione, documentazione, pacchetto definitivo | **fatto** |

## 4. Test eseguiti e risultati effettivi

Solo esecuzioni reali, con data e comando. Vuoto finché un blocco non è chiuso.

| data | comando | esito |
|---|---|---|
| 2026-11-19 | `.venv/bin/python -m pytest tests/kora_studio/test_rc5_manifest_eseguibili.py tests/kora_studio/test_fase0_manifest.py tests/kora_studio/test_fase0bis_v10.py -q` | **29 passed** (7 nuovi RC5 + 22 preesistenti) |
| 2026-11-19 | `.venv/bin/python -c "kora_studio.core.eseguibili.blocco_eseguibili()"` | ffmpeg presente `n9.0.2-17-g2a571b6068-20260930`, sha `0d709a0b…`, origine `imageio-ffmpeg`; ffprobe **assente dichiarato** |
| 2026-11-19 | `.venv/bin/python -m pytest tests/kora_studio/test_rc5_frame_e_cache.py -q` | **9 passed** |
| 2026-11-19 | `.venv/bin/python -m pytest tests/kora_studio/test_rc5_duplicazione.py -q` | **2 passed** |
| 2026-11-19 | `.venv/bin/python -m pytest tests/kora_studio/test_rc5_revisioni_home.py -q` | **7 passed** (2 revisioni + 5 stati del motore) |
| 2026-11-19 | `.venv/bin/python -m pytest tests/kora_studio/test_v36_model_manager.py tests/kora_studio/test_ai_engine_manager.py tests/kora_studio/test_v281_creative_fast_mode.py tests/kora_studio/test_v361_ai_pipeline.py tests/kora_studio/test_v36_consolidation.py -q` | **82 passed, 1 skipped** — nessuna delle 15 regressioni ipotizzate si ripresenta |
| 2026-11-19 | `.venv/bin/python -m pytest tests/kora_studio/test_rc5_installer_verita.py -q` | **3 passed** (installer vero in `--verifica`, nessun valore di chiave stampato) |
| 2026-11-19 | `.venv/bin/python -m pytest tests/kora_studio/test_rc5_preservati.py -q` | **4 passed** |
| 2026-11-19 | `.venv/bin/python -m pytest tests/kora_studio/test_rc5_collaudo_fasi.py -q` | **4 passed** (fase 0, fase 4 su MP4 vero, fotogramma mancante = FAIL, prerequisiti assenti = NOT_TESTED/exit 2) |
| 2026-11-19 | `bash tools/collaudo_3753/collaudo_cumulativo_3753.sh --fase 0` | **PASS 7 · FAIL 0 · WARN 2 · NOT_TESTED 0**, exit 0 (WARN: ffprobe assente, ffmpeg non nel PATH) |
| 2026-11-19 | `bash tools/collaudo_3753/collaudo_cumulativo_3753.sh --fase 3` (senza installazione) | **NOT_TESTED 4**, exit 2 — nessun PASS per cortesia |
| 2026-11-19 | `.venv/bin/python -m pytest tests -q --continue-on-collection-errors` (RC5) | **3798 passed · 20 failed · 195 skipped · 4 errors**, 1098,07 s |
| 2026-11-19 | idem su `c774661` (worktree `/tmp/base_rc5`) | **3758 passed · 24 failed · 195 skipped · 4 errors**, 1169,83 s |
| 2026-11-19 | `.venv/bin/python tools/collaudo_3753/confronta_junit.py base.xml rc5.xml` | **identita_conservata** · 0 peggiorati · 0 spariti · 4 migliorati · 36 nuovi · esclusi 0 |
| 2026-11-19 | `.venv/bin/python -m pytest tests/kora_studio/test_rc5_revisioni_home.py -q` | **2 passed** (parte revisioni; gli stati del motore arrivano nel blocco D) |
| 2026-11-19 | `.venv/bin/python -m pytest tests/kora_studio/test_moduloA_v21.py tests/kora_studio/test_moduloA_v22.py tests/kora_studio/test_v3743_pipeline.py tests/kora_studio/test_v374_revisioni_cestino.py -q` | **39 passed** |
| 2026-11-19 | `.venv/bin/python -m pytest tests/kora_studio/test_v363_render_speed.py tests/kora_studio/test_v3743_pipeline.py tests/kora_studio/test_v3742_tipografia_manuale.py tests/kora_studio/test_v371_contrast_signature.py -q` | 53 passed, 5 skipped, **3 failed** — di cui **2 preesistenti** in `c774661` (`test_v3742_tipografia_manuale`, verificato in worktree di baseline) e 1 mia regressione (`test_v3743_pipeline`, misura del finale assente) **corretta**: ora 20 passed sulla coppia di file |

## 5. Anomalie aperte

Indicazioni diagnostiche ricevute (dalla RC5 perduta): **non** sono risultati di
test validati e vanno riverificate qui.

| # | anomalia | stato |
|---|---|---|
| 1 | 15 regressioni ipotizzate da `_stato_motore` collocata in mezzo alla classe `ModelManager` | **evitata**: funzione a livello di modulo in coda al file; `test_v36_model_manager` ecc. 82 passed / 1 skipped |
| 2 | 3 regressioni ipotizzate da B0-ter e `TMPDIR` (isolamento non misurabile in-process; ambiente non ripristinato) | **da verificare in blocco E** (harness B) |
| 3 | 1 regressione non attribuita (`test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare`, 200 invece di 409) | **non si è ripresentata**: passata in entrambe le fotografie; resta dichiarata come instabilità nota (`rc5/05_ANOMALIE_RESIDUE.md`) |
| 4 | `test_v3742_tipografia_manuale` (2 prove) fallisce **anche in `c774661`**: è una condizione nota dell'ambiente, non una regressione RC5 | verificato in worktree `c774661` il 2026-11-19 |

## 6. Ultimo commit verificato su origin

Aggiornato al termine di ogni blocco con: hash, data, verifica `ls-remote`.

| blocco | commit | su origin |
|---|---|---|
| 0 | `b856546` | sì (verificato con `ls-remote`) |
| A | `abd2896` | sì |
| B | `c0349f9` | sì |
| C | `de18420` | sì |
| D | `c14cda4` | sì |
| E | `599121d` | sì |
| F | `d09e16d` | sì · pacchetto 3 976 387 B · sha256 `9bebaba2…6f5a31` · verifica 1017/1017 |

## 7. Vincoli che restano validi

* Un comando per fase di collaudo, mai sequenze di Terminale.
* Ciò che non si può provare qui è `NOT_TESTED`, mai `PASS`.
* Nessuna installazione di pacchetti durante il collaudo, nessun download,
  nessuna chiamata a servizi a pagamento.
* Mai toccare i progetti protetti né `kora_studio/core/firma_resolver.py`.
* Nessuna installazione di RC5 sul Mac di produzione; nessun modulo successivo
  della roadmap.
* Tutti i risultati della RC5 perduta sono **non verificabili**: non si
  riutilizzano conteggi, SHA-256, manifest o dichiarazioni di conformità.

## 8. Consegna (blocco F)

* pacchetto: `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc5.zip` · 3 976 387 B ·
  SHA-256 `9bebaba2e624032e18e3c27d5a95cfc112b9886d0e71dedf333feab42e6f5a31` ·
  build `d09e16d` · verifica `verifica_pacchetto.py` 1017/1017 identici, 0 diversi,
  0 fuori dal commit (rifatta contro HEAD, stesso esito)
* collaudo fase 1 sul pacchetto finale: `PASS 9 · FAIL 0 · WARN 0 · NOT_TESTED 0`, exit 0
* collaudo fase 0 in sandbox: `PASS 7 · WARN 2 · FAIL 0`, exit 0
* confronto suite: `identita_conservata` — 0 peggiorati, 0 spariti, 4 riparati, 36 nuovi
* deposito Drive (cartella `1UGouN_MqZrrIvlEj_SBnqnUu9PHjHe76`):
  - ZIP `1eucrs2ROjoAAAzXL9gkNcP0-ZcQsKL68`
  - `.sha256` `1jD7Wfc75-PT-t5hDUIyevjgLUn3kVeos`
  - `RC5_PROGRESS.md` `1aJjgG9FtVSilMr_ks4Lg2mgBH0fswWxp`
  - `07_CHECKLIST_CONSEGNA.md` `1gAL9t1Ie0Nr_LpP9un6ba7jhUresNb6j`
  - `06_CONFRONTO_SUITE_E_PACCHETTO.md` `1E7MHU73UzRZnDnZlG_srsJNkK-NsiSLc`
* **non** ancora fatto, e resta al PO: fasi 0–5 sul Mac Intel (una per comando),
  ascolto/visione del reel, rollback su installazione reale, provider AI reali

---

# RC5.1 — addendum correttivo degli strumenti di collaudo

Mandato: chiudere A-RC5-07 … A-RC5-13 senza toccare il motore creativo né il
renderer. Un comando per macrofase, evidenze, rollback esplicito.

| blocco | contenuto | commit | su origin |
|---|---|---|---|
| G | A-RC5-07 percorsi/versione + A-RC5-08/09/13 base (sessione, ambiente Python senza pip) | `4c6bcc4` | sì |
| H | A-RC5-08/10 prova della copia isolata riscritta, contratto CLI, simulazione fallimento | `58c761f` | sì |
| I | A-RC5-11 render VERO su copia isolata; fase 4 dichiara di non rendere | `d9f4207` | sì |
| J | A-RC5-13 collaudo di isolamento, sei macrofasi | `23766f2` | sì |
| K | A-RC5-12 rollback esplicito nell'installer, documenti rc5_1, pacchetto | *(questo commit)* | al push |

## Test eseguiti in questa sandbox (RC5.1)

| file | prove | esito |
|---|---|---|
| `tests/kora_studio/test_rc51_percorsi.py` | 4 | passed |
| `tests/kora_studio/test_rc51_sessione.py` | 7 | passed |
| `tests/kora_studio/test_rc51_prova_isolata.py` | 4 | passed |
| `tests/kora_studio/test_rc51_render_reale.py` | 5 | passed |
| `tests/kora_studio/test_rc51_isolamento.py` | 3 | passed |

Totale 23 prove nuove, tutte verdi.

## Esecuzioni reali in sandbox (non sono evidenze Mac)

* `prova_copia_isolata_3753.sh --simula-fallimento` sul pacchetto: **30 controlli · 30 PASS**
  (anche con un backup preesistente nella HOME, rimasto intatto).
* `collaudo_isolamento_3753.sh --macro 1…6` su installazione finta: 1 PASS 9 ·
  2 PASS 2 · 3 PASS 2 · 4 FAIL motivato (progetto senza logo) · 5 NOT_TESTED
  senza `--backup`, rifiuta l'estraneo, PASS col proprio · 6 PASS 4.
* `aggiorna_kora_3.7.5.3.sh --rollback --cartella …` senza backup: **exit 64**
  con esempio esplicito (fallback implicito rimosso).

## Resta al PO (macrofasi Mac, NOT_TESTED)

1 → 6 nell'ordine, con `prj_0614530f2c` e il logo vero; ascolto e visione del
reel; rollback solo su un backup della sessione; nessuna dichiarazione di
superamento prima dell'esecuzione.

## Consegna RC5.1

* pacchetto: `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc5.1.zip` · 4 053 583 B ·
  SHA-256 `b04867e2e8d81e528522298b6fe21b87551029e21f74297326d76c365cdebde8` ·
  build `ad468b5` · verifica 1027/1027 identici, 0 diversi, 0 fuori dal commit
* 23 prove nuove RC5.1: **23 passed** in 10,82 s
* fase 0 dentro il pacchetto estratto: **PASS 7 · FAIL 0** (A-RC5-07 chiusa)
* fase 1: **PASS 9 · FAIL 0**
* prova della copia isolata (fallimento simulato + backup preesistente):
  **30 controlli · 30 PASS**
* deposito Drive (cartella `1UGouN_MqZrrIvlEj_SBnqnUu9PHjHe76`):
  - ZIP `1PVfaz4K-pwQB-xgyvgA1zLxj6sfJ9cmq`
  - `.sha256` `1CQDsdfnU31OjVQoKPByWvLXkDA8gtfLJ`
  - rapporto tecnico `19ke8jXY_ML2PJvGt-GwploeCQ1Obswa3`
  - istruzioni Mac `1kz41ZHRdpi_zh-sSUEfoU09kzVj-c1mS`
  - rollback esplicito `1V324hmHLQAFiWGxGSrQBGbA-_Px0Ad7U`
  - matrice anomalie/test `19T-0uOAF1APi6vSCi-8gtYbUypOCmIbY`
  - registro `1cu0CgiPSyFVZeEZGpG00qz0HRkyfnPi1`
* **non** dichiarato superato: il collaudo audiovisivo Mac (macrofasi 1-6 sul
  Mac Intel, render da 625 fotogrammi, ascolto e visione, rollback reale)

---

# RC5.2 · mandato correttivo unificato (avviata il 2026-12-23)

Mandato: `KORA_MANDATO_CORRETTIVO_UNIFICATO_RC52.md` (Drive `1PbSQ1acoB7dkVkEymHMoMA4bMV3_vi6x`). La RC5.1 è **respinta** dopo il collaudo reale su Mac Intel.

## Attribuzione delle 18 anomalie

| gruppo | anomalie | stato in RC5.2 |
|---|---|---|
| ambiente | 01, 11 | corrette e provate |
| collaudo | 02, 03, 04, 05, 09 (conteggio), 12, 13, 14, 18 | corrette e provate (12-14: strumento; prodotto da verificare) |
| prodotto | 07, 08, 10, 15, 16, 17 | **misurabili**, verdetto dal render reale |
| progetto | 06 (Teaser 01/02) | aperta: servono le fixture autentiche, non si fabbricano |

## Blocchi

| blocco | commit | contenuto |
|---|---|---|
| N | `064ea06` | `verifica_bash32_3753.py` (A-RC51-01: 9 punti corretti, 24 script puliti), `analisi_stadi_3753.py` (07…18), `firma_diagnostica_3753.py` (03/05/15/16/17), `rilocalizza_3753.py` (02/03/11); 20 prove |
| O | `391588e` | macrofase 1 verifica la rialocazione e azzera le credenziali; **macrofase 7** di analisi indipendente; 5 prove; tre difetti corretti nel collaudo (help vuoto, `temporanei/` assente, credenziali che si mangiavano la riga dopo) |
| P | `f3e6c35` | documenti RC5.2 in 5 file, pacchetto esteso agli strumenti nuovi e ai documenti, controllo Bash 3.2 **dentro** la costruzione del pacchetto |
| Q | `d4fc8e1` | il controllo Bash 3.2 scende nelle sottocartelle: esaminava 1 script invece di 24 |
| R | `75521eb` | il pacchetto si riconosce dalla radice (fase 0 non dà più due FAIL per un pacchetto sano) |
| S | `04600ff` | la fase 0 trova la radice anche dentro il pacchetto |

## Prove

* RC5.2: **25 prove** — bash32 3 · analisi stadi 6 · firma 6 · rilocalizzazione 6 · macrofasi 4
* RC5.1 + RC5.2: **48 passed** in 19,52 s
* le prove costruiscono artefatti veri: video H.264 con fotogrammi esatti (298 su 623), audio AAC con e senza la firma, database con lo schema del prodotto, `.env` con credenziale

## Misure di riferimento della RC5.1 respinta (non riutilizzabili come PASS)

298/625 fotogrammi · 25 fps · 1080×1920 · video 11,920 s · audio 11,908 s · 16 PASS / 6 FAIL / 4 WARN / 1 NOT_TESTED · QC vuoto · manifest non rilevati · firma non udibile · relazione: 0 testi dichiarati contro ≥2 osservati.

## Resta al PO

Le sette macrofasi sul Mac Intel, nell'ordine, con `prj_0614530f2c`; la macrofase 7 è quella che deve dire **dove** la catena perde i fotogrammi. Nessuna dichiarazione di superamento prima dell'esecuzione.

## Consegna RC5.2

* pacchetto: `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc5.2.zip` · 4 125 577 B · SHA-256 `09c81279316ff1176d23c2d50e694a0da7e8dc491f7e15d80840072f1312c4b4` · build `04600ff`
* verifica: `1037 identici · 0 diversi · 0 fuori` dal commit; manifest 1095 righe, SHA256SUMS 1094, entrambi coerenti
* fase 1 nel pacchetto: **PASS 9 · FAIL 0**; fase 0 nel pacchetto: **PASS 5 · FAIL 1 · WARN 3 · NOT_TESTED 1** (l'unico FAIL è l'ffmpeg di sistema assente in questo ambiente Linux: sul Mac lo fornisce `imageio-ffmpeg` dell'installazione)
* prove: **52 passed** (23 RC5.1 + 29 RC5.2)
* **non** dichiarato superato: il render da 625 fotogrammi, la firma udibile sul mix reale, il QC, il payoff e il rollback reale. Restano NOT_TESTED fino alle sette macrofasi sul Mac Intel.

### Deposito Drive RC5.2

cartella `KORA 3.7.5.3 — RC5.2 collaudo correttivo (2026-12-23)` = `1cgXkiWT0PSiLMsCnOmoNzZzHdbYpcRqF`
(dentro `KORA — AUDIT SORGENTE 3.6.23` = `1UGouN_MqZrrIvlEj_SBnqnUu9PHjHe76`)

| file | id Drive | byte |
|---|---|---|
| ZIP | `1nSGa3IHw7EyeAUotIPCD4yY46MeVpvnx` | 4 125 577 |
| `.sha256` | `1u3cL7jJA-QtdcpmJPWgPAyg471fLVfxo` | 115 |
| rapporto tecnico | `1w9soRf2heHyhWeWVVgyLyp5GZv90oTn4` | 13 375 |
| registro anomalie | `1zBKb0r4DnF6oHY4KRNvSEOAJ1EiqyJrO` | 5 713 |
| matrice requisito/test | `1dyxl1BuSXL25AtJNFVBnPFJOdgmI-78n` | 5 551 |
| istruzioni Mac | `1To4Je2KyvG6C7zxa3ykbpRIFyJv_cB49` | 5 948 |
| rollback esplicito | `1Hz83xSEcCFaCBPHs6P4rSIG49BfGaPkr` | 2 747 |
| registro | `1YNh9swCJGZZ4I9tt1QhBtN2fn8P_V8Vi` | 15 704 |
