# RC5.2 → Release Candidate · Rapporto delle verifiche (2026-12-26)

**Mandato:** MANDATO ESECUTIVO STRAORDINARIO — CONSEGNA DEFINITIVA DEL PRODOTTO.
**Ambito di questo documento:** causa effettiva e correzione del blocco alla Fase 1b
(`Verifica interna del pacchetto: FAIL`) del collaudo HOTFIX1 sul Mac Intel; stato
delle verifiche; consegna del pacchetto unico.

## 1. Ultimo collaudo reale (HOTFIX1, Mac Intel, 2026-12-26T17:34Z)

Prova: estratto dal rapporto del Product Owner (`RAPPORTO` di sessione
`KORA_COLLAUDO_20261226T173443Z_443140`; estrazione in `~/Downloads/KORA_HOTFIX1.jNJQHe`).

Superati: Sistema · Architettura x86_64 · Python 3.12.10 · FFmpeg/FFprobe 8.0.1-tessus ·
23 GiB liberi · SHA-256 esterno dello ZIP · sessione isolata.
Non superato (Fase 1b): **verifica interna del pacchetto**.
WARN legittimo: companion `.sha256` non richiesto (lo ZIP era già stato verificato con
`shasum -a 256 -c` costruito inline).

## 2. Causa effettiva (dimostrata, non attribuita all'esterna)

`collaudo/verifica_pacchetto.py` (come impacchettato in HOTFIX1) eseguiva:

```python
subprocess.run(["git", "archive", "HEAD"], check=True, cwd=str(Path.cwd()))
```

sul Mac: `cwd` = `~/Downloads` → `git archive` → `fatal: not a git repository`
→ `CalledProcessError` → traceback → uscita 1 → `FAIL` al passo «Verifica interna
del pacchetto». Riprodotto in laboratorio (Linux) fuori da un repository:
stesso identico crash. **Non dipendeva dal companion `.sha256` mancante.**

Il controllo «corrispondenza col commit» è valido **solo dentro un repository**
(strumento di rilascio). Sul Mac del PO non ha senso e non deve produrre un
fallimento: i controlli autosufficienti (manifest interno + SHA256SUMS) sono
quelli che garantiscono l'integrità del pacchetto.

## 3. Correzione (strumenti di collaudo e distribuzione; motore invariato)

- `tools/collaudo_3753/verifica_pacchetto.py` riscritto:
  - controlli **manifest** e **SHA256SUMS** invariati e **vincolanti**;
  - confronto col commit solo se un repository è raggiungibile
    (`--repo` → `KORA_REPO` → risalita da `cwd`); altrimenti dichiarato
    **NON_APPLICABILE** con motivo esplicito (mai un crash, mai un falso FAIL);
  - ogni eccezione inattesa → rapporto JSON con `ok:false` e exit 1, **mai un traceback**;
  - struttura archive con una sola radice: errore in JSON pulito.
- `collaudo_tests/test_verifica_pacchetto.py`: **8/8 scenari superati** su fixture
  (integro fuori repo → exit 0; somme corrotte; manifest corrotto; file mancante;
  due radici; repo raggiungibile con `app/` fuori commit → FAIL; repo mancante →
  NON_APPLICABILE exit 0; ZIP danneggiato → exit 1 senza traceback).
- Il `.command` di `collaudo/` nel pacchetto è la copia corretta (verificata
  estraendo lo ZIP e rilanciando **il verificatore contenuto nell'archivio**
  fuori dal repository — vedi §5).

## 4. Identità del codice applicativo (RC vs RC5.2 HOTFIX1 vs HEAD)

`git diff 00117a2..HEAD` sui percorsi `app/`: cambiati **solo** i 5 strumenti in
`tools/collaudo_3753/` (`risolvi_binari_3753.sh` aggiunto;
`collaudo_mac_intel_rc52.sh`, `collaudo_isolamento_3753.sh`,
`costruisci_pacchetto_3753.sh`, `verifica_bash32_3753.py`, e ora
`verifica_pacchetto.py`). `kora_studio/`, `lib/`, `pipeline_defs/`, `schemas/`,
`skills/`, `styles/`, `tests/` e i file radice: **byte-identici**. Il motore P1–P8
non è stato riavviato né modificato. `app/` risulta 1045/1045 identico a HEAD
(`verifica_pacchetto.py`, repository mode).

## 5. Verifiche eseguite in questa consegna (Linux, non Mac Intel)

| verifica | esito |
|---|---|
| fixture validator FFmpeg/FFprobe (rc52) | 17/17 PASS (fixture) |
| fixture verificatore pacchetto | 8/8 PASS (fixture) |
| scenario PO (verificatore estratto dallo ZIP, cwd fuori dal repository) | exit 0 — manifest+somme OK; commit NON_APPLICABILE dichiarato |
| modalità repository (HEAD) | exit 0 — commit PASS, 1045/1045 identici |
| `bash -n` su tutti gli script toccati | pulito |
| Bash 3.2 | 58 script nel repo, nessuno violazione (23 nel pacchetto) |
| estrazione fresca dello ZIP + `sha256sum -c SHA256SUMS` | 0 errori |
| `unzip -tq` | nessun errore |
| verifica segreti (pattern chiave/token) | pulita |
| manifest/commit del pacchetto | cita il HEAD di build |

**Non eseguite (per definizione):** macOS Intel completo; suite sul Mac; render reale;
QC; export Reel; rollback; apertura del Reel. **Nessun PASS audiovisivo dichiarato.**

## 6. Launcher (nuovo, per il Product Owner)

`launcher/KORA Studio.command` — doppio clic: Avvia / Arresta / Stato / Apri /
Log / Backup del database (mai sovrascrive). Non installa, non aggiorna, non
promuove; se l'ambiente non è pronto si ferma con istruzioni. Non chiama provider.

## 7. Deliverable

`KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate.zip` (vedi la nota di consegna
per link, dimensione, SHA-256 e commit). Contiene: `app/` completa, `collaudo/`
(comando unico + strumenti), `launcher/`, installer root
`aggiorna_kora_3.7.5.3.sh`, `documenti/` (00–24), `VERSIONE`, `SHA256SUMS`,
`MANIFEST_SHA256.md`. Il **companion SHA256 è esterno** (upload separato).

## 8. Stato delle accettazioni (criteri del mandato §13)

- Applicazione effettivamente **installabile**: predisposta (installer verificato
  per struttura, manifest e checksum; **non eseguito su Mac Intel in questa sede**).
- Collaudo reale Mac Intel **superato**: **NO** — l'unico eseguito (HOTFIX1) si è
  fermato alla Fase 1b per il bug corretto qui; va rieseguito con il comando unico.
- Launcher funzionante: presente nel pacchetto; non provato su macOS in questa sede.
- Applicazione avviabile: **non provata in questa sede**.
- Reel reale prodotto ed esportato: **non prodotto** in questa sede.
- Approvazione audiovisiva PO: **in attesa** (nessun Reel da visionare).
- Integrità baseline verificata: sigillo eseguito dal collaudo stesso sul Mac
  (le fasi precedenti al FAIL erano superate); **baseline mai toccata**.
- Rollback verificato: **non eseguito** in questa sede.

## 9. Installer (`aggiorna_kora_3.7.5.3.sh`) — audit rispetto al mandato (non rigenerato, verificato per struttura)

Il mandato elenca le capacità richieste all'installer autosufficiente. Stato
ispezionato sul sorgente (nessuna rigenerazione, nessun test su Mac Intel):

| capacità richiesta | presente | note |
|---|---|---|
| verifica archivio + checksum | ✅ | `--verifica`: pacchetto, SHA-256, MANIFEST, SHA256SUMS, firma sonora |
| individuazione eseguibili (python/ffmpeg) | ✅ | risolve `.venv/bin/python`, binari verificati (`risolvi_binari_3753.sh` nel collaudo; installer risolve strumenti di collaudo) |
| venv riutilizzata, nessuna reinstallazione | ✅ | `.venv` dell'installazione non viene ricreata né aggiornata |
| frontend/backend sostituiti atomicamente | ✅ | sostituzione per cartelle con backup verificato |
| porte (8020 protetta, 8021 per la copia) | ✅ | `PORTA_OPERATIVA=8020` mai occupata/uccisa; `--porta 8021` per collaudi isolati |
| processi | ✅ | rileva i PID sulla porta (lsof/ss), non invia segnali a processi estranei |
| database | ✅ | backup verificato, migrazione solo con `--migra` + `--approva` |
| asset / brand kit | ✅ | firma vocale letta e confrontata, mai riscritta; brand kit non toccato |
| configurazioni / `.env` / chiavi | ✅ | mai modificati |
| cache | ✅ | backup del runtime con esclusione `kora_data/cache`/backups (solo esclusi dal backup, non cancellati) — nessuna cancellazione automatica |
| backup e rollback | ✅ | backup verificato; `--rollback DIR --cartella DIR` (mai distruttivo, il rollback sposta) |
| log / evidenze | ✅ | `--evidenze DIR` (default `~/KORA_evidenze_3.7.5.3/<ts>`), conserva log e JSON anche in FAIL |
| idempotenza | ✅ | dry-run/backup/atomicità; riconferma utente per passi irreversibili |
| nuove dipendenze | ❌ nessuna introdotta | `requirements.txt` invariato; `--ripara-dipendenze` solo su richiesta esplicita e solo per i moduli mancanti, con versioni già fissate |
| collaudo post-installazione | ✅ | `--collaudo` sulla copia/installazione indicata |
| automazione senza approvazione PO | ❌ esclusa per scelta | promozione sulla baseline richiede collaudo superato + ordine scritto |

**Limite dichiarato:** l'installer **non è stato eseguito su Mac Intel in questa
sede**; le voci marcate ✅ descrivono il comportamento ispezionato nel sorgente e
nel pacchetto, non un'esecuzione. L'esecuzione reale spetta al comando unico sul
Mac Intel (vedi nota di consegna).

## 10. Promozione

Restano non autorizzate: installazione sulla baseline 3.7.5.2; dichiarazione di
PASS audiovisivo; qualunque modifica al motore non motivata da anomalia
**dimostrata**. Serve: collaudo Mac Intel superato **e** approvazione scritta del PO.
