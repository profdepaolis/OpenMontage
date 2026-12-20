# 07 — ADDENDUM CORRETTIVO RC · 3.7.5.3 (Fase 0-ter + Modulo A)

**Che cos'è**: un addendum **circoscritto** alla consegna 3.7.5.3, scritto dopo la validazione
indipendente di ChatGPT, per correggere la **procedura Mac Intel** e portare le evidenze
definitive sul codice finale. Non è una nuova release: la versione resta **3.7.5.3**.

**Che cosa non cambia**: la consegna originale resta integralmente valida e **non viene
riscritta**. I quattordici file depositati il 20 dicembre 2026 nella cartella
`1eFLI_WOkdm7lKhW2llsBxxPKZ_G_i6E2` conservano nomi, ID e impronte; i documenti `00`–`06` non
sono stati modificati di una riga (quindi il loro `MANIFEST_SHA256.md`, con le 9 impronte
verificate, resta valido). Questo documento si **aggiunge**: dove dice qualcosa di diverso da
`06 §2`, vale questo documento, e la deroga è dichiarata punto per punto.

**Che cosa non è stato fatto**: nessun modulo B, C o D; nessuna installazione sul Mac
operativo; nessuna chiamata TTS o Cartesia; nessuna nuova funzionalità di prodotto; nessuna
modifica architetturale. Le uniche modifiche al codice sono nello **script di aggiornamento**
(`aggiorna_kora_3.7.5.3.sh`, che non è codice di prodotto) e negli **strumenti di collaudo**.

---

## 1. Le dieci correzioni alla procedura Mac Intel

| # | Richiesta | Che cosa c'era | Che cosa c'è ora | Dove si verifica |
|---|---|---|---|---|
| 1 | `.venv` allineata al percorso richiesto dall'installer | `06 §2.1` creava `$PROVA/venv`, mentre l'installer e `start.sh` usano **`<installazione>/.venv/bin/python`** | la procedura crea `$PROVA/installazione/.venv` (**dentro** la copia); l'installer blocca all'**inizio** (passo 1–2) se `.venv/bin/python` non esiste o è < 3.8, e dichiara che non ne crea una seconda | `aggiorna_kora_3.7.5.3.sh` passi 1–2 · `06 §3` riscritto in `§2.1` di questo documento |
| 2 | Ambiente isolato, **senza aggiornamenti automatici** delle dipendenze | l'avvio passava da `start.sh`, che esegue `setup.sh` (`pip install`) quando qualcosa manca: su una copia poteva installare **nel** sistema o aggiornare pacchetti | l'installer avvia direttamente **`<installazione>/.venv/bin/python -m kora_studio serve`**; `start.sh`/`setup.sh` non vengono più eseguiti; nessun `pip install` né `npm` durante verifica/applicazione. Resta `--ripara-dipendenze`, unica via ed esplicita | log dell'applicazione: nessuna riga `pip install` · prova della copia isolata, controllo «Nessuna dipendenza installata o aggiornata» |
| 3 | Porta dedicata (es. **8021**), previa verifica di disponibilità | la porta era solo `KORA_PORT` (default 8020), senza controllo | nuovo **`--porta N`**; la procedura verifica la disponibilità **prima** e usa 8021; se la porta è occupata l'installer **non avvia** e lo dice | `--porta` nell'uso dell'installer · prova isolata: controllo «Porta 8021 libera» |
| 4 | **Impedire** arresto o interferenza con il backend operativo su 8020 | `ferma_processi` chiudeva **qualunque** processo in ascolto sulla porta | chiude **solo** i pid il cui `cwd` o eseguibile sta dentro `--cartella`; un processo estraneo è un **FAIL** e lo script si ferma **senza inviare alcun segnale**; anche il `SIGKILL` resta sugli stessi pid già verificati (la porta non viene riletta) | prova isolata: finto backend su 8020 → «Il backend operativo non è stato fermato» + «Codice della copia intatto dopo lo STOP» |
| 5 | `--no-avvio` durante l'applicazione sulla copia | `06 §2.2` applicava **senza** `--no-avvio` | la procedura usa `--no-avvio` sempre; il log del pacchetto dichiara «Avvio saltato (--no-avvio)» | `06 §2` di questo documento · prova isolata: «--no-avvio rispettato» |
| 6 | Assenza di riferimenti assoluti dalla copia ai dati dell'installazione originale | non era verificata da nessuno | controllo esplicito: `grep -F<installazione in uso>` su `config.yaml`, `.env`, `kora_data` della copia, più il controllo dei percorsi assoluti (`/Users`, `/home`, `/Volumes`) in `config.yaml` | prova isolata: «Nessun riferimento assoluto all'installazione in uso», «config.yaml della copia senza percorsi assoluti» |
| 7 | Controllo SHA-256 della firma: il file reale è **`kora_sonic_signature.mp3`**, non WAV | `06 §2.4` verificava `…/sonic_signature/*.wav`; l'installer cercava per estensione | l'installer parte dal file **dichiarato in `meta.json`**, poi dall'asset per nome (`kora_sonic_signature.*`) e solo dopo dai glob: nessuna estensione è più data per scontata. La procedura verifica `kora_sonic_signature.mp3` | `firma_sha_ufficiale()` nell'installer · `§2.4` di questo documento |
| 8 | Rollback **effettivamente verificabile** sulla copia isolata | il rollback rimetteva il codice ma **non** `VERSIONE`: dopo il rollback l'installazione dichiarava 3.7.5.3 eseguendo il codice 3.7.5.2 (difetto trovato dalla prova, non dai documenti) | `ripristina_codice` rimette anche `VERSIONE`; la prova confronta **l'albero del codice byte per byte** prima/dopo e la versione dichiarata | prova isolata: «Rollback riporta la versione di partenza» + «Albero del codice identico a prima, byte per byte» |
| 9 | Test e fixture **realmente presenti** nel pacchetto | il controllo era un avviso | `verifica_contenuto` è **bloccante**: ≥ 250 file in `app/tests`, `tests/conftest.py`, i sette moduli nuovi (V11–V14, A20–A22) e i tre strumenti 3753; fixture `tests/fixtures` e `collaudo/fixtures` | passi «Contenuto del pacchetto» dell'applicazione · prova isolata: «Test e fixture arrivati sulla copia · 293 file» |
| 10 | Nessuna funzionalità nuova senza autorizzazione | — | nessuna: solo installer e strumenti di collaudo. Il codice di prodotto è **identico** a quello validato | `verifica_pacchetto.py`: `app/` identico al commit, file per file |

---

## 2. Procedura Mac Intel corretta (sostituisce `06 §2`)

Nessun passo tocca l'installazione in uso. La cartella di lavoro è una **copia**.

```
INST="/Users/<utente>/Documents/Kora Studio Light"     # installazione in uso, NON si tocca
PROVA="/Users/<utente>/KORA_prova_3.7.5.3"
PORTA=8021
```

### 2.1 Copia dell'installazione e `.venv` isolata

```
mkdir -p "$PROVA"
rsync -a --exclude '.venv' --exclude 'node_modules' --exclude 'kora_data/cache' \
      "$INST/" "$PROVA/installazione/"

# la .venv della copia sta DENTRO la copia: l'installer usa questa, non quella in uso
python3 -m venv "$PROVA/installazione/.venv"
PIP_REQUIRE_VIRTUALENV=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
  "$PROVA/installazione/.venv/bin/python" -m pip install --no-input --no-upgrade \
  -r "$PROVA/installazione/requirements.txt"
# solo per i collaudi (pytest): le dipendenze di sviluppo, sempre nella copia
PIP_REQUIRE_VIRTUALENV=1 "$PROVA/installazione/.venv/bin/python" -m pip install --no-input \
  -r "$PROVA/installazione/requirements-dev.txt"
```

Regole dell'ambiente isolato:

* **nessun** `pip install --upgrade`, nessun indice alternativo, nessuna variabile
  `PYTHONPATH` che punti all'installazione in uso;
* **mai** eseguire `setup.sh` sulla copia: installerebbe dipendenze da solo (l'installer non lo
  chiama più, ma un `bash start.sh` manuale lo farebbe);
* `PIP_REQUIRE_VIRTUALENV=1` impedisce per costruzione di installare nel Python di sistema.

### 2.2 Verifica della disponibilità della porta

```
lsof -nP -iTCP:$PORTA -sTCP:LISTEN        # deve essere vuoto
lsof -nP -iTCP:8020 -sTCP:LISTEN          # il backend operativo: NON si tocca, si annota il pid
```

Se 8020 è in uso è normale: è il backend di lavoro. Se **8021** è in uso, scegliere un'altra
porta libera (8022, 8023…): l'installer non avvia nulla su una porta occupata.

### 2.3 Applicazione sulla copia

```
cd "$PROVA"
unzip -q KORA_3.7.5.3_aggiornamento_macOS_Intel_rc2.zip
shasum -a 256 -c KORA_3.7.5.3_aggiornamento_macOS_Intel_rc2.zip.sha256    # deve dire OK

# verifica (sola lettura) sulla copia
bash KORA_3.7.5.3_aggiornamento_macOS_Intel_rc2/aggiorna_kora_3.7.5.3.sh \
     --cartella "$PROVA/installazione" --porta "$PORTA" --no-avvio --verifica

# applicazione SULLA COPIA, con la porta dedicata e senza avviare nulla
bash KORA_3.7.5.3_aggiornamento_macOS_Intel_rc2/aggiorna_kora_3.7.5.3.sh \
     --cartella "$PROVA/installazione" --porta "$PORTA" --no-avvio --sì --applica
```

Se sulla porta indicata ci fosse un processo che non appartiene a `$PROVA/installazione`,
l'applicazione **si ferma** con «Sulla porta N c'è un processo estraneo a questa cartella» e non
invia alcun segnale: è la protezione del backend operativo.

### 2.4 Controllo della firma (il file reale è `.mp3`)

```
ls -l  "$INST/kora_data/brand/sonic_signature/"
shasum -a 256 "$INST/kora_data/brand/sonic_signature/kora_sonic_signature.mp3"
# atteso: d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2

# se il meta dichiara un altro nome/percorso, si segue il meta:
python3 - <<'PY'
import json; print(json.load(open("$INST/kora_data/brand/sonic_signature/meta.json")))
PY
```

Da ripetere **prima e dopo** il collaudo sulla copia: l'impronta non deve cambiare. La 3.7.5.2
documentava `*.wav`: quel file sull'installazione reale non esiste, l'asset è **MP3**.

### 2.5 Riferimenti assoluti

```
grep -RIl --exclude-dir=.venv --exclude-dir=node_modules -F "$INST" \
     "$PROVA/installazione/config.yaml" "$PROVA/installazione/.env" \
     "$PROVA/installazione/kora_data" | head
grep -nE '^[[:space:]]*[a-z_]+:[[:space:]]*/(Users|Volumes)/' "$PROVA/installazione/config.yaml"
```

Entrambi devono essere **vuoti**. Il controllo automatico è in
`collaudo/prova_copia_isolata_3753.sh` (§2.7).

### 2.6 Collaudi sulla copia

```
"$PROVA/installazione/.venv/bin/python" -m pytest "$PROVA/installazione/tests/kora_studio" -q \
    --junitxml "$PROVA/evidenze/isolata.xml"

"$PROVA/installazione/.venv/bin/python" "$PROVA/installazione/collaudo_3.7.5.2/collaudo_installazione_3752.py" \
    --cartella "$PROVA/installazione" --fixtures "$PROVA/installazione/collaudo_3.7.5.2/fixtures" \
    --out "$PROVA/evidenze/collaudo.json"
```

I test e le fixture sono **nel pacchetto** (293 file in `tests/`, `tests/conftest.py`,
`tests/fixtures/`, `collaudo/fixtures/`): il controllo è bloccante all'applicazione.

### 2.7 Prova automatica della copia isolata (nessuna installazione reale coinvolta)

```
bash "$PROVA/KORA_3.7.5.3_aggiornamento_macOS_Intel_rc2/collaudo/prova_copia_isolata_3753.sh" \
     --zip "$PROVA/KORA_3.7.5.3_aggiornamento_macOS_Intel_rc2.zip"
```

La prova costruisce un'installazione finta in una cartella temporanea, mette un finto backend
sulla 8020, tenta un'applicazione **senza** `--porta` (deve fermarsi senza ucciderlo), applica
con `--porta 8021 --no-avvio`, verifica i dati, esegue il **rollback** e confronta l'albero del
codice byte per byte. Non tocca né `$INST` né `$PROVA/installazione`.

### 2.8 Rollback

```
bash "$PROVA/installazione/aggiorna_kora_3.7.5.3.sh" --rollback "$HOME/KORA_backup_3.7.5.3_<data>" \
     --cartella "$PROVA/installazione"
```

Criterio di accettazione (verificato nella prova, §3.4): dopo il rollback `VERSIONE` torna a
**3.7.5.2** e l'albero del codice torna **identico byte per byte** a quello di partenza.
`kora_data` viene spostata, mai cancellata; `--ripristina-dati` resta un'opzione separata.

---

## 3. Evidenze definitive

### 3.1 Suite comparativa **sul codice definitivo**

Albero PRE = `git archive a68ac49` · albero HEAD = `git archive <commit definitivo>` (contiene
già la correzione di una riga in `agents/production_json.py`: i frame totali del manifest
canonico si ricavano da durata × fps). Stesso comando sui due alberi:

```
.venv/bin/python -m pytest tests/ -q --continue-on-collection-errors \
    -p no:cacheprovider --junitxml=…
```

| Suite | test | PASS | FAIL | ERROR | SKIP |
|---|---|---|---|---|---|
| PRE `a68ac49` | 2962 | 2494 | 226 | 52 | 190 |
| HEAD 3.7.5.3 (definitivo) | 3022 | 2587 | 194 | 52 | 189 |

Per identità (**non** per conteggio): 2962 test comuni, **60 nuovi tutti PASS**, **0 spariti**,
**33 migliorati**, **1 peggiorato**.

I due scarti non sono regressioni e sono stati isolati, non spiegati a parole:

* **1 peggiorato** — `test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare`.
  Eseguito **da solo** dà `10 passed` su PRE e `10 passed` due volte su HEAD: dipende dallo stato
  condiviso lasciato dalle altre suite (progetti e revisioni in `kora_data`), non dal codice.
  Nella prima comparazione (prima dell'addendum) lo stesso test si era mosso nella direzione
  opposta: FAIL → PASS. Un test che cambia esito in entrambe le direzioni al variare del
  contesto è **inaffidabile**, e va isolato: è un residuo dichiarato (§5).
* **33 migliorati** — tutti in `tests/tools/*`. Eseguito **da solo**, `tests/tools` dà
  esattamente lo stesso risultato nei due alberi: `52 failed, 987 passed, 143 skipped, 1 error`.
  I 33 PASS in più nella suite completa sono effetto dell'ordine e dello stato condiviso fra
  moduli, non del codice.

I 194 FAIL e i 52 ERROR residui sono gli stessi nodi nei due alberi: `ffmpeg` assente nella
sandbox, fixture non disponibili, errori di raccolta preesistenti in `tests/tools`,
`tests/contracts`, `tests/qa`. Nessuno mascherato con SKIP.

### 3.2 Perché «225» e «239» (e perché nessuno dei due è la suite)

| Numero | Che cosa contiene | Quando si usa |
|---|---|---|
| **225** | le famiglie di accettazione dei checkpoint: `test_fase0_*.py` (Fase 0) + `test_fase0bis_v*.py` (71 test 0-bis) + `test_fase0ter_v11…v14` (36) + `test_moduloA_v20…v22` (24) | è il **criterio di accettazione** di questa release |
| **239** | i 225 **più** `test_v375_consolidamento.py` (14 test, già esistente prima della 3.7.5.3) | è il comando esteso che comprende il controllo di versione unica |
| 3022 | tutta la suite `tests/` sulla 3.7.5.3 | è il **contesto**, non un criterio: contiene 246 fallimenti d'ambiente |

La differenza 239 − 225 = **14** sono i test di `test_v375_consolidamento.py`, che non sono nuovi
di questa release (per questo la tabella dei «test nuovi» qui sopra ne conta 60, non 74). I due
numeri non sono in contraddizione: misurano due insiemi diversi.

### 3.3 Integrità del pacchetto e corrispondenza al commit

Strumento: `tools/collaudo_3753/verifica_pacchetto.py` (nuovo, in questo addendum). Fa tre
controlli con lo stesso criterio dei documenti: manifest interno con la regex
`^[0-9a-f]{64}  \./`, `SHA256SUMS` riga per riga, e confronto **file per file** di `app/` con
l'albero del commit dichiarato.

Pacchetto originale (rimasto intatto, ricontrollato oggi):

| Controllo | Esito |
|---|---|
| SHA-256 dell'archivio | `e2b1d9e539b1688555670b6909967ccdb402bb92c052525fbcdf54c147ed98c9` (3 788 531 byte) |
| voci dell'archivio | 1118 |
| `MANIFEST_SHA256.md` interno | **1015 / 1015** righe verificate, 0 errori |
| `SHA256SUMS` | **1014 / 1014** verificate |
| `app/` contro il commit `bf808cd` | **995 / 995 identici**, 0 diversi, 0 estranei · 2501 file esclusi per progetto (dati, materiali, consegne) |

Pacchetto correttivo `…_rc2` (contiene lo script corretto e questo documento): stessa verifica
contro il commit definitivo, con l'impronta dell'archivio in
`LINK_DRIVE_ADDENDUM_RC.md` e nel file `.sha256` depositato accanto.

### 3.4 Prova della copia isolata

`tools/collaudo_3753/prova_copia_isolata_3753.sh`, eseguito in questa sandbox:

| # | Controllo | Esito |
|---|---|---|
| 1 | Porta 8021 libera prima della prova | PASS |
| 2 | Installazione finta costruita dal codice 3.7.5.2 | PASS |
| 3 | Finto backend operativo in ascolto su 8020 | PASS |
| 4 | **Il backend operativo non è stato fermato** durante il tentativo di applicazione | PASS |
| 5 | Lo script si è fermato dichiarando il processo estraneo (exit 1) | PASS |
| 6 | Codice della copia intatto dopo lo STOP | PASS |
| 7 | Applicazione con `--porta 8021 --no-avvio`: VERSIONE 3.7.5.3 | PASS |
| 8 | `--no-avvio` rispettato (nessun backend avviato) | PASS |
| 9 | Nessuna dipendenza installata o aggiornata | PASS |
| 10 | Test e fixture arrivati sulla copia (293 file) | PASS |
| 11 | Asset della firma della copia intatto | PASS |
| 12 | Database della copia identico byte per byte | PASS |
| 13 | Strumenti 3753 presenti sulla copia | PASS |
| 14 | Backup dell'applicazione disponibile | PASS |
| 15 | Rollback riporta la versione di partenza (3.7.5.2) | PASS |
| 16 | **Albero del codice identico a prima, byte per byte** | PASS |
| 17 | Firma della copia intatta anche dopo il rollback | PASS |
| 18 | Nessun riferimento assoluto all'installazione in uso | PASS |
| 19 | `config.yaml` della copia senza percorsi assoluti | PASS |

**19 controlli · 19 PASS · 0 FAIL.** Il resoconto JSON e i log integrali sono in `evidenze/`.

Limite dichiarato della prova: nella sandbox la `.venv` della copia finta è un **collegamento**
all'ambiente di collaudo (creare una venv vera non aggiungerebbe nulla al controllo: l'installer
verifica solo che `.venv/bin/python` esista, sia ≥ 3.8 e stia dentro la cartella). Sul Mac la
procedura crea una venv vera **dentro** la copia.

---

## 4. Integrazione canonica: chi governa il render, chi lo descrive

### 4.1 I fatti, con i punti del codice

`agents/production_json.py` → `produci_reel()`, nell'ordine in cui il codice esegue:

| # | Passo | Riga | Governa o descrive? |
|---|---|---|---|
| 1 | validazione JSON → `projects`/`scenes` | ~600 | **governa** (senza scene non si produce) |
| 2 | `preflight()` (materiali, profilo voce, durata dichiarata) | 634 | **governa**: blocca prima del montaggio |
| 3 | `firma_resolver.risolvi_per_reel(decisioni)` | 670 | **governa**: se la firma non è montabile, non si monta |
| 4 | timeline **storica** (`_componi_timeline`) → frame e durate passate al renderer | ~700 | **governa**: è quella che produce i frame del MP4 |
| 5 | `editor.render_reel()` → MP4 | 794 | — |
| 6 | `qc_reel()` | 848 | **governa la pubblicazione** (`ok`), non il file |
| 7 | `_render_state.scrivi()` (impronta del render) | 935 | **governa** l'invalidazione (fresco/obsoleto) |
| 8 | `integrazione_core.stato()` + `manifest_di_export()` → `manifest_core.json` | 987 | **descrive**: è dopo il MP4 |

Verifica diretta dei consumatori: `core/timeline` e `core/elemento_testo` **non sono importati da
nessun modulo del render** (`grep`: solo `agents/integrazione_core.py` fra i consumatori); il testo
disegnato passa da `agents/typography` e `text_overlay`, con la propria normalizzazione. Anche
`core/impronte` entra nel render solo per le impronte dei **nodi** calcolate a posteriori, e in
`director.py` per l'impronta del **salvataggio** (che governa le revisioni, non i frame).

### 4.2 Conclusione, senza giri di parole

* **Governano il render** (decisioni prese *prima* che il MP4 esista, con potere di blocco):
  il preflight, `firma_resolver.risolvi_per_reel`, la timeline storica, il QC come gate di
  pubblicazione, l'impronta del render come gate di validità.
* **Sono calcolati a posteriori** (sola lettura, dopo il MP4, senza potere di blocco): la
  **timeline canonica** (`core/timeline`, con la quantizzazione al frame), gli **elementi
  testuali canonici** (`core/elemento_testo`), le **impronte per nodo** (`core/impronte`), il
  `manifest_core.json` (`kora-export-manifest/1`) e le **tre revisioni** dell'export.

Quindi: la Fase 0-ter ha portato i contratti del core **dentro** il percorso operativo, ma li ha
resi **descrittivi**, non normativi. Il render della 3.7.5.3 è governato dal resolver della firma
(nuovo) e dai percorsi storici (timeline, preflight, QC), non dalla timeline canonica.

### 4.3 R8 — il residuo, per esteso

**Che cosa**: il preflight **non consulta la timeline canonica**. Un Reel legacy le cui durate
dichiarate non coincidono con la timeline canonica (frame quantizzati a 25 fps) viene **montato
lo stesso**; la discordanza è **dichiarata dopo**, in `risultato["contratti_core"]["coerenza"]`
(`durata_dichiarata_sec`, `durata_timeline_sec`, `durata_coerente: false`) e in
`avvisi_core`. Non viene corretto nulla e non viene impedito nulla.

**Perché è accettabile adesso**: impedire il render di un Reel legacy senza una decisione umana
sarebbe una modifica di comportamento su progetti esistenti; e "aggiustare" automaticamente le
durate significherebbe riscrivere il progetto (esattamente ciò che il mandato vieta).

**Proposta P1 — verifica preventiva, sola lettura, spenta di default** (da autorizzare, **non
implementata**):

1. una funzione `verifica_canonica(progetto, scene, fps) -> {ok, bloccante, misure, avvisi}` in
   `agents/integrazione_core.py` che chiama `stato()` **prima** del render e restituisce solo dati
   (nessuna scrittura sul progetto);
2. in `produci_reel`, subito **dopo** il preflight e prima della timeline storica: se
   `KORA_PREFLIGHT_CANONICO=1` (default **assente** = comportamento attuale identico) e
   `bloccante` è vero, il render si ferma con `preflight_canonico` nel risultato e **non** crea
   il MP4; con `forza=True` si procede e la discordanza resta dichiarata;
3. il verdetto si aggiunge al rapporto della diagnosi già esistente
   (`diagnosi_progetti_tipografia.py`), in sola lettura, per sapere **prima** quali progetti
   sarebbero bloccati: si decide progetto per progetto, umanamente;
4. tre test di accettazione: (a) progetto coerente → `preflight_canonico.ok = true` e render
   eseguito; (b) progetto incoerente → bloccato, `misure` con le due durate e nessun MP4;
   (c) nessuna scrittura: impronta del progetto identica prima e dopo la verifica.

**Perché non l'ho implementata**: è un cambiamento del comportamento del render su progetti
esistenti; il mandato di questo addendum dice «non introdurre nuove funzionalità o modifiche
architetturali senza autorizzazione». Il residuo resta dichiarato e la proposta è pronta.

---

## 5. Che cosa resta aperto (aggiornato)

| Voce | Stato | Nota |
|---|---|---|
| R4 · `stile.posizione` non proiettata in `geometria.x/y` | aperto | rimandato al Modulo B, come nella consegna originale |
| R6 · collaudi che richiedono `ffmpeg` | aperto | eseguibili solo sul Mac |
| R7 · pacchetto non notarizzato Apple | aperto | l'utente apre con tasto destro → Apri |
| R8 · preflight e timeline canonica | **aperto, con proposta P1** (§4.3) | nessuna modifica automatica dei Reel legacy |
| R9 · test dipendenti dallo stato condiviso | **nuovo** | `test_v374_revisioni_cestino`: cambia esito nelle due direzioni; da isolare in una prossima release |
| R10 · `tests/tools` dipende dall'ordine | **nuovo, preesistente** | isolato dà lo stesso risultato nei due alberi; nella suite intera 33 test cambiano esito |
| Procedura Mac | **non eseguita** | è il passo successivo, solo dopo l'autorizzazione del PO |

---

## 6. File di questo addendum

| File | Che cos'è |
|---|---|
| `addendum_rc/07_ADDENDUM_CORRETTIVO_RC.md` | questo documento |
| `addendum_rc/MANIFEST_SHA256.md` | impronte dei file dell'addendum |
| `addendum_rc/evidenze/pre_a68ac49_finale.xml` | JUnit della suite PRE sul codice definitivo |
| `addendum_rc/evidenze/head_definitivo_finale.xml` | JUnit della suite HEAD sul codice definitivo |
| `addendum_rc/evidenze/confronto_finale.md` | confronto per identità generato dai due XML |
| `addendum_rc/evidenze/isolamento_test_stato.md` | prove isolate dei 33 migliorati e dell'1 peggiorato |
| `addendum_rc/evidenze/prova_copia_isolata/` | `prova.json`, `prova.log`, `applica.log`, `applica_senza_porta.log`, `rollback.log` |
| `addendum_rc/evidenze/verifica_pacchetto_originale.json` | integrità e corrispondenza del pacchetto originale |
| `addendum_rc/evidenze/verifica_pacchetto_rc2.json` | idem per il pacchetto correttivo |
| `aggiorna_kora_3.7.5.3.sh` (corretto) | installer con le dieci correzioni |
| `tools/collaudo_3753/prova_copia_isolata_3753.sh` | prova automatica della copia isolata |
| `tools/collaudo_3753/verifica_pacchetto.py` | verifica integrità e corrispondenza al commit |
