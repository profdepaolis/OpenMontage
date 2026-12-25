# RC5.2 · Proposta di unico pacchetto correttivo (NON applicato)

**Stato:** PROPOSTA · **non applicata** · distribuzione **subordinata alla validazione tecnica e all'autorizzazione esplicita del Product Owner**.
**Base:** `fb7b710` (+ docs RC5.2 `5c59bb6`). **Baseline 3.7.5.2: non toccata.** Nessuna modifica ai filtri di composizione. Nessuna rigenerazione della firma. Nessuna chiamata a provider. Nessun avanzamento ai moduli B, C, D.
**Legame:** tutte le voci sono motivate dal `11_RAPPORTO_COMPARATIVO_RC5.2.md`; l'ordine di collaudo è il `13_PROCEDURA_COLLAUDO_MAC_INTEL_RC5.2.md`; in caso di esito negativo si applica il `14_ROLLBACK_VERIFICABILE_RC5.2.md`.
**Nome proposto:** `3.7.5.3+rc52-fix-processo` (pacchetto correttivo unico; nessun altro pacchetto speculativo).

---

## 1. Cosa la RC5.2 ha escluso e cosa resta aperto (sintesi)

**Escluso per misura sul Mac Intel** (evidenze sperimentali, `evidenze/13_risultati_diagnostica_MAC.json` e `12_RAPPORTO_GRAFO_MAC_20261225.log`): FFmpeg 8.0.1-tessus (sha `430d60fb…`, «SHA storico corrispondente»), grafo completo (11/11 stadi 625f), input (PyAV, 25,00 s), timeout applicativo (1000 ≫ 24,7 wall), sorgenti (sha = fb7b710) — dettaglio e catena probatoria in `11_RAPPORTO_COMPARATIVO_RC5.2.md` §1bis.

**Aperto (ipotesi residue, nessuna dimostrata):** H-A terminazione gentile anticipata del sottoprocesso; H-B lettura di input in transizione non atomica; H-D corsa concorrente sullo stesso percorso di output. La **causa radice non è dichiarata dimostrata** in nessun documento di questa consegna. Il pacchetto è **defensivo per costruzione**: disinnesca tutte e tre le classi senza toccare FFmpeg, i filtri o il piano, e la sua accettazione non presuppone la diagnosi definitiva.

**Integrazioni della validazione condizionata applicate:** P2 esteso alle garanzie di stabilità e alla scrittura atomica (§P2); P4 esteso all'intero ciclo produttivo (§P4); P3 con impronte e identità del processo (§P3); P6 con divieto di sostituzioni indiscriminate e validazione dei percorsi (§P6); rollback autonomo senza Git (`14_…`); script forense unico (`15_…`).

## 2. Le correzioni proposte (P1–P8)

### P1 — `run_ffmpeg`: `stdin=subprocess.DEVNULL` + `-nostdin` esplicito nei comandi
**Dove:** `kora_studio/media_tools.py:274-290` (`run_ffmpeg`), e il comando di montaggio in `kora_studio/agents/cinematic_editor.py:828-870` (array `cmd` inizia con `-y -loglevel error`).
**Perché (motivazione misurata):** l'invocazione applicativa non contiene `-nostdin` e non isola la stdin: il figlio eredita la stdin di KORA; la diagnostica RC5.2 che ha prodotto 625/25,00 s usa `-nostdin`. FFmpeg termina **in modo pulito** (file valido) anche su un comando `q` ricevuto da stdin — che è precisamente il profilo della preview difettosa (MP4 valido, video/audio troncati allo stesso punto). `stdin=DEVNULL` elimina la classe; `-nostdin` la documentazione esplicita nel comando registrato nel grafo (auditabilità).
**Cosa NON fa:** non cambia nessun filtro, nessun encoding, nessuna qualità.
```python
proc = subprocess.run(
    [ffmpeg, *args],
    capture_output=True,
    text=True,
    timeout=timeout,
    env=env,
    stdin=subprocess.DEVNULL,   # ← proposta P1 (in sostituzione dell'eredità)
)
```
```diff
-            "-y",
-            "-loglevel",
-            "error",
+            "-y",
+            "-nostdin",
+            "-hide_banner",
+            "-loglevel",
+            "warning",
```

### P2 — Pre-misura e **stabilità garantita** degli input immediatamente prima del mux
**Dove:** `cinematic_editor.render_reel`, subito prima di costruire `cmd` (dopo i rami clip e prima del `try` su `run_ffmpeg`); e, a monte, il contratto di scrittura delle clip (vedi P2-bis) per chiudere la classe alla radice.
**Cosa fa (pre-mux, obbligatoria):**
1. riesegue `scene_cache.misura_clip()` sulle 7 clip **e** riconfronta `byte`, `mtime`, `sha256` con quelli registrati al contrassegno subito dopo la loro generazione; se uno scosta → **abort** con diagnostica nominata dell'input;
2. verifica i 5 PNG di testo: esistenza, dimensione > 0 e hash invariato rispetto al contrassegno;
3. verifica `audio_mix.wav`: durata ±0,05 s su 25,0 e stream decodificabile;
4. **stabilità osservata**: rileva gli input in due istantanee (t₀ prima della verifica, t₁ subito prima del lancio di ffmpeg); se `mtime/byte` di un input cambiano tra le due, il mux **non parte** (finestra di rischio H-B chiusa).
5. ogni esito è scritto nel `render_graph.json` (`input_precheck`: esiti per input + impronte).
**P2-bis — scrittura atomica, verifica e pubblicazione (contratto richiesto alla toolchain):** ogni clip generata va scritta su `scene_cache/.tmp/<nome>.mp4.<pid>-<ts>.tmp`, fsync del file, **verifica decodifica** (fotogrammi attesi), poi **rename atomico** sul percorso finale e solo allora contrassegno; le copie dei PNG idem; l'audio mix idem. Nessun consumatore legge percorsi `.tmp`. Un fallimento lascia `.tmp` identificabili (pid) come orfani, mai come input validi. (Nella RC5.2 le clip sono scritte in loco da ffmpeg senza rename: è la debolezza strutturale da rimuovere in un passaggio dedicato, post-collaudo del pacchetto o nello stesso pacchetto se autorizzato.)
**Perché:** la RC5.1 ha prodotto un file troncato con exit 0 perché nessun controllo precede il mux **e** perché il consumo degli input non è coordinato con la loro produzione (H-B). La pre-misura trasforma la finestra di corsa in uno stop esplicito; il contratto atomico la elimina.
**Costo:** decine di ms per la pre-misura; il contratto atomico è una modifica comportamentale dichiarata e collaudabile. **Non** sostituisce l'A-RC4-07 post-render (seconda barriera, invariata).

### P3 — Log forense del montaggio sempre conservato, con identità del processo
**Dove:** `cinematic_editor.render_reel` attorno alla chiamata `run_ffmpeg`.
**Cosa registra** (in `montaggio_ffmpeg.log` **e**, in sintesi, nel `render_graph.json`):
- `identita_processo`: `pid` del figlio, `job_id` KORA, `hostname`, `avviato_utc` / `terminato_utc`, durata;
- il **comando effettivo** completo (`argv` come registrato), `cwd`, e un `env` **allowlist**: solo `PATH`, `TMPDIR`, `LANG`/`LC_ALL` e le variabili `KORA_*` non sensibili; **esclude** qualunque nome contenente `KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL` (non si registrano credenziali — vincolo esplicito);
- `returncode` e, se negativo, la **mappatura del segnale** (es. `-15 → SIGTERM`, `-2 → SIGINT`) per identificare terminazioni gentili;
- `stdout`/`stderr` **completi** su file; le ultime ~4 KB di stderr nel grafo;
- **impronte SHA256** degli input effettivamente utilizzati (le 7 clip, 5 PNG, mix) e dell'output prodotto;
- versione KORA/pacchetto e l'impronta del sorgente (git sha o file hash).
**Perché:** a exit 0 oggi non si sa **nulla** del perché (la RC5.1 era cieca); con questa registrazione, ogni anomalia futura del montaggio ha processo, comando, segnale, input e output nominati.
**Non incluse:** credenziali, contenuto dei prompt AI, dati personali oltre al necessario tecnico; il file resta nella cartella del progetto (mai condiviso esternamente).

### P4 — Lock di produzione per l'intero ciclo produttivo del progetto
**Dove:** nuovo helper in `media_tools.py` (`produzione_lock(progetto_dir, job_id, fase)`) usato da **tutti** i passi mutanti: rigenerazione clip → montaggio → anteprima/preview → export (e la codifica finale). I passi in sola lettura (QC, diagnosi, analisi) non prendono il lock ma possono leggerlo per segnalare «progetto in produzione».
**Garanzie richieste (e testate in P8):**
- acquisizione con `O_CREAT|O_EXCL` su `<project_dir>/.kora_produzione.lock`, contenuto JSON: `{pid, hostname, job_id, fase, avviato_utc}`;
- **rilascio garantito** in `finally` su ogni esito (successo, eccezione, `AnomaliaClipFrame`, `TimeoutExpired`): nessun lock orfano in condizioni normali;
- **verifica di esistenza del proprietario** oltre all'età: il lock è considerato stale solo se il `pid` **non esiste** (`os.kill(pid, 0)` → `ESRCH`) **oppure** (`pid esiste ma appartiene a un altro host` — il file dichiara `hostname`) **e** l'età > 2×`timeout` del montaggio; in ogni altro caso il secondo richiedente è rifiutato con errore esplicito che nomina pid/job/fase/durata del detentore;
- **mai** rimozione automatica di un lock stale: messaggio con il percorso e la procedura manuale (l'operatore decide dopo aver verificato il processo); rimozione automatica solo se il pid è dimostratamente assente **e** il lock è di questa stessa sessione (pid+hostname+job) — caso raro, ancora loggato;
- scrittura atomica del lock stesso (write su `.tmp` + rename) e fsync della directory;
- il lock copre anche le **anteprime** e l'**export** sullo stesso progetto (stessa classe H-D); non copre la duplicazione su un nuovo project_id (nessun conflitto di percorso), ma la duplicazione lo rispetta se il sorgente è in produzione.
**Perché:** chiude H-D in modo sistematico (non solo «due mux» ma l'intero ciclo che muta il progetto), e impedisce che una fase successiva legga artefatti di una fase interrotta.

### P5 — Osservabilità minima dell'uscita del mux
**Dove:** `cinematic_editor` in sede di costruzione grafo.
**Cosa fa:** `comando` nel grafo guadagna `wallclock_sec` (già esistente come `durata_sec`), `eseguibili.ffprobe` (path/versione/sha, se disponibile), `cwd` del processo, `stdin="devnull"`, `input_precheck`: {clip_frames: [...], audio: durata, png: [...]} con esito. Nessun campo rinominato distruttivamente: `durata_sec` resta per compatibilità ma è marcato `deprecato: true` e affiancato da `render_wallclock_sec` (chiarisce l'equivoco A-RC52-09 che ha ingannato l'analisi).

### P6 — Duplicazione: ri-derivazione **validata** dei riferimenti assoluti (divieto di sostituzioni indiscriminate)
**Dove:** `kora_studio/agents/director.py:1419-1512` (`duplica_progetto`) + riuso controllato dell'engine di `tools/collaudo_3753/rilocalizza_3753.py` (prefix-match **con backup** e riverifica).
**Regola vincolante:** nessun percorso viene riscritto senza (a) **classificazione esplicita** del riferimento, (b) **validazione del target**, (c) backup del contenitore. Le classi e il trattamento:

| classe | esempi | trattamento |
|---|---|---|
| **Derivati operativi** (output del progetto) | `output_mp4`, `remotion_spec_path`, `mix_verifica.percorso` | ri-puntati alla radice del **nuovo** progetto; il target può non esistere ancora (forward reference) ma deve avere la **forma** `…/<nuovo_id>/…` dopo la riscrittura; verifica sintattica + elenco finale |
| **Riferimenti creativi ai contenuti** (screen_texts, maschere) | `screen_texts[*].png|maschera` | ri-puntati **solo se** il file gemello esiste nella copia (`…/<nuovo_id>/subtitles/…`) e la dimensione è > 0; altrimenti il duplicato **non si completa**: report `non_verificabile` con i percorsi nominati |
| **Asset condivisi in sola lettura** (Vault originals, sound_library, brand/firma) | `testi_contrasto…sorgente`, `music/sfx_cues/*.file_path`, `firma.file_path` | ritrascritti **solo se** l'asset esiste nella nuova installazione **alla stessa posizione logica** (stesso path relativo rispetto a `kora_data`) — altrimenti **non si tocca il campo**, si segnala `asset_condiviso_non_verificato`; la **firma** `kora_sonic_signature.mp3` non viene mai riscritta né toccata |
| **Provenienza / storico** | `Desktop/KORA_CAMPAGNA_VELA_2026/…`, `KORA_prova_3.7.5.3_RC51/…` | **mai** riscritti, mai cancellati; elencati come `esterno_storico` (informativo per l'operatore) |
| **Auto-riferimento del duplicato** | `preferences_json.duplicazione.registro` | legittimo; resta invariato |

Ogni step: backup `*.bak-rc52-<ts>` del contenitore, riscrittura a **prefisso esatto** `<radice_sorgente>` → `<radice_nuova>` limitata ai campi classificati, **riverifica a zero residui** per la classe riscritta, rollback del singolo file in caso di fallimento della verifica. L'**esistenza** dei file effettivamente utilizzati dal render viene verificata dalla P2-bis in lettura prima del montaggio: se manca l'asset creativo, il render non parte (mai consegna silenziosa).
**Cosa NON fa:** nessun REPLACE cieco; nessuna riscrittura di derivati operativi verso percorsi inesistenti senza segnalazione; nessuna modifica alla firma; nessuna cancellazione delle prove; nessun completamento del duplicato con riferimenti non verificabili (fallimento esplicito invece del silenzio).

### P7 — Allarme di deriva tra misura e piano nel montaggio
**Dove:** invariato nel meccanismo A-RC4-07 (`scene_cache.diagnosi_frame`), guadagna solo un messaggio distinto per `stadio=montaggio` con hinted cause checklist (input_short/signal/concurrency) — **solo testo diagnostico**; nessuna modifica al verdetto FAIL.

### P8 — Test di regressione (inclusi **nel** pacchetto, in `tests/kora_studio/test_rc52_processo_render.py`)
```python
"""RC5.2 · regressioni del processo di render (non dei filtri)."""
import subprocess, sys
from pathlib import Path

def test_run_ffmpeg_devnull_e_nostdin(monkeypatch, tmp_path):
    from kora_studio import media_tools
    chiamate = {}
    class FintoProc:
        returncode = 0
        stdout = "ok"; stderr = ""
    def finto_run(argv, **kw):
        chiamate["argv"] = argv; chiamate["kwargs"] = kw
        return FintoProc()
    monkeypatch.setattr(media_tools.subprocess, "run", finto_run)
    monkeypatch.setattr(media_tools, "find_ffmpeg", lambda: "/bin/true")
    media_tools.run_ffmpeg(["-nostdin", "-i", "x", "y"], timeout=5)
    assert chiamate["kwargs"].get("stdin") is subprocess.DEVNULL  # P1
    assert "-nostdin" in chiamate["argv"]                          # P1

def test_mux_rifiuta_input_corto(monkeypatch, tmp_path):
    # P2: la pre-misura deve fermare il mux se una clip non ha i frame attesi
    from kora_studio.agents import cinematic_editor
    # (fixture: monkeypatch scene_cache.misura_clip → finale/clip corti,
    #  assert che render_reel sollevi AnomaliaClipFrame PRIMA di invocare run_ffmpeg)
    ...

def test_mux_lock_blocca_concorrenza(tmp_path):
    # P4: lock O_EXCL su .kora_produzione.lock; secondo richiedente rifiutato con
    # messaggio nominato (pid/job/fase); rilascio garantito in finally anche su eccezione;
    # lock stale solo se pid inesistente E età > 2*timeout; mai auto-rimosso
    ...

def test_derivati_re_derivati_dopo_duplicazione(tmp_path):
    # P6: dopo copia sintetica, i riferimenti assoluti al sorgente non sopravvivono
    # (prefix-match + riverifica); gli esterni_storici restano elencati, non toccati
    ...
```
(Le fixture complete verranno scritte con l'implementazione; il pacchetto non dichiara done finché i 4 test non sono verdi **insieme** ai 48 preesistenti.)

## 3. Cosa il pacchetto NON contiene (vincoli vincolanti)

- nessuna modifica a `composizione.py`, `text_overlay.py`, filtri `enable=`, `repeatlast`, `tpad`;
- nessuna modifica al piano, alla timeline, alle durate, alle scene;
- nessuna rigenerazione della firma (`d7d6ebae…` intatta); nessuna chiamata a provider AI;
- nessuna attenuazione QC; nessun `KORA_ACCETTA_CLIP_INCOMPLETE=1`;
- nessun aggiornamento automatico delle dipendenze; nessuna installazione sull'installazione operativa;
- nessuna modifica alla baseline 3.7.5.2 o ai moduli B, C, D;
- nessuna cancellazione dei backup o delle evidenze.

## 4. Esiti attesi del pacchetto (accettazione = doc. 13)

1. Comando di montaggio registrato senza `q`-interference possibile (`stdin=devnull`, `-nostdin`).
2. Job RC5.1-equivalentemente troncato **non può più partire**: o la pre-misura ferma con nome dell'input, o il lock ferma la concorrenza, o A-RC4-07 (invariato) ferma con log forense leggibile.
3. `render_graph.json` dichiara `stdin`, `cwd`, `input_precheck`, `render_wallclock_sec`.
4. Duplicazioni future non trascinano più i 13+10 riferimenti operativi obsoleti (riverifica a zero).
5. Il collaudo Mac Intel (`13_…`) riproduce la B-run applicativa: 7 scene, 625/625/25,00 s A/V, cinque testi, logo/payoff, firma udibile, QC superato, manifest completi.

## 5. Stima e rischi

| voce | stima | rischio | mitigazione |
|---|---|---|---|
| P1–P5 (media_tools.py, cinematic_editor.py) | ~180 righe, 2 file | **basso-medio** (P3 aggiunge I/O su file forense; P4 ciclo completo) | collaudo su copia isolata prima dell'installazione |
| P6 (director.py + riuso rilocalizza) | ~150 righe, 1 file | **medio** (tocca JSON blob) | backup + riverifica + rollback file-level (doc. 14); fuori dal percorso critico del render |
| P7–P8 | testo + test | **basso** | prove deterministiche in `tmp_path` |
| P2-bis (contratto atomico, se autorizzato nello stesso pacchetto) | ~100 righe nel punto di scrittura clip/PNG | **medio** (comportamentale) | step separato con test dedicati, gate esplicito del PO |
| **Totale** | **3–4 file prodotto, 1 file di test** | — | — |

## 5bis. Discriminatore forense (acquisizione unica, ante-collaudo)

Prima del collaudo del pacchetto è disponibile **una sola acquisizione retrospettiva** (`forense/raccolta_forense_rc52.sh`, uso in `15_FORENSE_RETROSPETTIVA_MAC_INTEL.md`): non è un prerequisito del pacchetto né può bloccarlo — se tutte le fonti risultano NOT_TESTED, il PO decide sulle evidenze sperimentali (`11_RAPPORTO_COMPARATIVO_RC5.2.md`). Il suo unico ruolo è **ordinare H-A/H-B/H-D** quando i log esistono.

## 6. Ordine di applicazione (solo dopo autorizzazione PO)

1. Autorizzazione esplicita del Product Owner (questo documento + `11_…`).
2. Copia isolata della 3.7.5.3 reale (procedura RC5.2 `macro1`, non toccare `~/Documents/Kora Studio Light`).
3. Applicazione su copia → `pytest tests/kora_studio` (atteso: 48+4 verdi; JUnit identità).
4. Collaudo Mac Intel completo (`13_PROCEDURA_COLLAUDO_MAC_INTEL_RC5.2.md`).
5. Solo in caso di PASS reale: ordine del PO per l'installazione operativa.
6. In caso di qualunque esito negativo: `14_ROLLBACK_VERIFICABILE_RC5.2.md`, una volta, senza ripetizioni manuali.
