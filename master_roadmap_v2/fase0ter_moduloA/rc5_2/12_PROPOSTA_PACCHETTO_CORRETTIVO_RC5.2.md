# RC5.2 · Proposta di unico pacchetto correttivo (NON applicato)

**Stato:** PROPOSTA · **non applicata** · distribuzione **subordinata alla validazione tecnica e all'autorizzazione esplicita del Product Owner**.
**Base:** `fb7b710` (+ docs RC5.2 `5c59bb6`). **Baseline 3.7.5.2: non toccata.** Nessuna modifica ai filtri di composizione. Nessuna rigenerazione della firma. Nessuna chiamata a provider. Nessun avanzamento ai moduli B, C, D.
**Legame:** tutte le voci sono motivate dal `11_RAPPORTO_COMPARATIVO_RC5.2.md`; l'ordine di collaudo è il `13_PROCEDURA_COLLAUDO_MAC_INTEL_RC5.2.md`; in caso di esito negativo si applica il `14_ROLLBACK_VERIFICABILE_RC5.2.md`.
**Nome proposto:** `3.7.5.3+rc52-fix-processo` (pacchetto correttivo unico; nessun altro pacchetto speculativo).

---

## 1. Cosa la RC5.2 ha escluso e cosa resta aperto (sintesi)

Escluso per misura sul Mac Intel: FFmpeg 8.0.1-tessus (sha `430d60fb…`, «SHA storico corrispondente»), grafo completo (11/11 stadi 625f), input (PyAV, 25,00 s), timeout (1000 ≫ 24,7 wall), sorgenti (sha = fb7b710). Aperto (residuo): meccanismo della terminazione anticipata **oppure** lettura di input in transizione **oppure** corsa concorrente sullo stesso percorso di output. Nessuna delle tre richiede di toccare FFmpeg, i filtri o il piano.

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

### P2 — Pre-misura obbligatoria degli input immediatamente prima del mux
**Dove:** `cinematic_editor.render_reel`, subito prima di costruire `cmd` (dopo i rami clip e prima del `try` su `run_ffmpeg`).
**Cosa fa:** riesegue `scene_cache.misura_clip()` sui 7 input clip + controllo dei 5 PNG (dimensioni/`istat` non vuoto) + durata `audio_mix.wav` (tolleranza ±0,05 s su 25,0). Se uno qualsiasi non coincide col piano → **abort con diagnostica esplicita** (`AnomaliaClipFrame` con lo stadio), nessuna chiamata a ffmpeg.
**Perché:** la RC5.1 ha prodotto un file troncato con exit 0 perché nessun controllo precede il mux; le voci `render_stats` sono misurate **dopo** la decodifica di ogni clip ma nulla impediva che, alla lettura del mux, un input fosse in transizione. La pre-misura chiude la finestra H-B (transizione non atomica) trasformandola in uno stop esplicito con nome del colpevole.
**Costo:** decine di ms (PyAV). **Non** sostituisce l'A-RC4-07 post-render (che resta la seconda barriera).

### P3 — Log forense del montaggio sempre conservato
**Dove:** `cinematic_editor.render_reel` dopo `run_ffmpeg`.
**Cosa fa:** scrive `montaggio_ffmpeg.log` nella cartella progetto (stdout/stderr catturati anche con exit 0) e riporta in `render_graph.json` le ultime ~4 KB di stderr del comando di montaggio (mai i segreti: ffmpeg non stampa segreti).
**Perché:** oggi con `-loglevel error` e exit 0 **ogni** avviso è sepolto; la RC5.1 era cieca sulla causa. Con `warning` (P1) + file + grafo, la prossima anomalia sarà leggibile.

### P4 — Lock consultivo di montaggio per progetto
**Dove:** `render_reel` (apertura/chiusura) + costante in `media_tools.py`.
**Cosa fa:** `O_CREAT|O_EXCL` su `<project_dir>/.kora_render.lock` contenente pid+timestamp ISO; se il lock esiste ed è più giovane di 2×`timeout`, il montaggio rifiuta di partire con errore esplicito «montaggio già in corso per questo progetto»; il lock si rimuove in `finally`. Lock stale > 2×timeout ⇒ rifiutato con istruzione per la rimozione manuale (mai rimosso automaticamente).
**Perché:** chiude la classe H-D (due montaggi/anteprime concorrenti sullo stesso `prj_…_preview.mp4` con `-y`). Nessun progetto può essere più scritto da due ffmpeg contemporaneamente.

### P5 — Osservabilità minima dell'uscita del mux
**Dove:** `cinematic_editor` in sede di costruzione grafo.
**Cosa fa:** `comando` nel grafo guadagna `wallclock_sec` (già esistente come `durata_sec`), `eseguibili.ffprobe` (path/versione/sha, se disponibile), `cwd` del processo, `stdin="devnull"`, `input_precheck`: {clip_frames: [...], audio: durata, png: [...]} con esito. Nessun campo rinominato distruttivamente: `durata_sec` resta per compatibilità ma è marcato `deprecato: true` e affiancato da `render_wallclock_sec` (chiarisce l'equivoco A-RC52-09 che ha ingannato l'analisi).

### P6 — Duplicazione: ri-derivazione dei riferimenti assoluti (con backup e riverifica)
**Dove:** `kora_studio/agents/director.py:1419-1512` (`duplica_progetto` → registro `derivati_invalidati.json`) + riuso dell'engine di `tools/collaudo_3753/rilocalizza_3753.py` (prefix-match con backup).
**Cosa fa:** DOPO il `copytree`, la duplicazione esegue una **sola passata** di riscrittura **prefix-exact** `<radice_sorgente>` → `<radice_destinazione>` sui valori JSON/YAML/TEXT delle righe DB e dei file del nuovo progetto: `screen_texts[*].png|maschera`, `remotion_spec_path`, `output_mp4`, `screen_texts`, `audio_plan_json.mix_verifica.percorso`, `testi_contrasto.stili[*].analisi.sorgente`, `audio_plan_json.{music,sfx_cues[],firma}.file_path`. Ogni riscrittura: backup `*.bak-rc52-<ts>`, riverifica a zero residui per prefix, rollback del singolo file se la verifica fallisce. I riferimenti **esterni/storici** (`Desktop/KORA_CAMPAGNA_VELA_2026/…`) e la **provenienza** dei 5 asset Vault + sound_library + firma **non si riscrivono**: vengono solo *elencati* in `derivati_invalidati.json` con la classificazione (`provenienza_legittima` / `esterno_storico` / `re_derivato`) — conforme al mandato §4 «distinguere, non sostituire».
**Cosa NON fa:** nessun REPLACE globale; nessuna riscrittura della firma; nessuna riscrittura fuori dalla radice del nuovo progetto; nessuna cancellazione.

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
    # P4: lock O_EXCL, secondo render rifiutato con messaggio esplicito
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
| P1–P5 (media_tools.py, cinematic_editor.py) | ~120 righe, 2 file | **basso** (nessuna logica di render) | collaudo su copia isolata prima dell'installazione |
| P6 (director.py + riuso rilocalizza) | ~150 righe, 1 file | **medio** (tocca JSON blob) | backup + riverifica + rollback file-level (doc. 14); fuori dal percorso critico del render |
| P7–P8 | testo + test | **basso** | prove deterministiche in `tmp_path` |
| **Totale** | **3 file prodotto, 1 file di test** | — | — |

## 6. Ordine di applicazione (solo dopo autorizzazione PO)

1. Autorizzazione esplicita del Product Owner (questo documento + `11_…`).
2. Copia isolata della 3.7.5.3 reale (procedura RC5.2 `macro1`, non toccare `~/Documents/Kora Studio Light`).
3. Applicazione su copia → `pytest tests/kora_studio` (atteso: 48+4 verdi; JUnit identità).
4. Collaudo Mac Intel completo (`13_PROCEDURA_COLLAUDO_MAC_INTEL_RC5.2.md`).
5. Solo in caso di PASS reale: ordine del PO per l'installazione operativa.
6. In caso di qualunque esito negativo: `14_ROLLBACK_VERIFICABILE_RC5.2.md`, una volta, senza ripetizioni manuali.
