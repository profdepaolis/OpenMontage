# RC5.2 · Diagnosi del grafo reale RC5.1 — causa radice, riproduzione e proposta circoscritta

**Mandato:** «KORA STUDIO — RC5.2 · Integrazione vincolante al mandato correttivo: diagnosi del grafo reale».
**Identità:** sorgente `prj_0614530f2c` · duplicato `prj_62154ab84c` · job `job_6f0ec873a9` · protocollo `kora-render-graph/1`.
**Base di questa diagnosi:** codice `fb7b710510852c6fb143af0403d8e4df96e362ab` (branch `arena/36db4987-openmontage`), `render_graph.json` depositato in evidenza RC5.1 (letto in `/tmp/arena-coding-uploads/render_graph.json`), riproduzione sintetica locale (`evidenze/10_RIPRODUZIONE_SINTETICA_RC52_GRAFO.txt`).
**Ambiente di questa verifica:** Linux x86_64 (non macOS). Nessun binario RC5.1 è eseguibile qui; la misura decisiva è il **comando unico Mac Intel** al §11, eseguibile solo sul Mac dell'utente.
**Dichiarazione di scope:** nessuna anomalia è dichiarata risolta. Nessun pacchetto applicativo nuovo è prodotto. La base 3.7.5.2 non è toccata. Nessun PASS reale (fotogrammi, audio, rete, rollback) è maturato senza misura sul Mac.

---

## 1. Sintesi esecutiva

- Il grafo **come committato** e **come registrato in `render_graph.json`** produce **625 fotogrammi / 25,00 s** sui ffmpeg locali disponibili (7.0.2-static, n9.0.2-17): concat→fps→vignette→5 overlay consecutivi (`eof_action=pass:repeatlast=0`)→fade finale→format, **stadio per stadio**, e nel mux completo (`loudnorm`, AAC, H.264, `-t 25.0000 -frames:v 625 -r 25`). La perdita RC5.1 **non si riproduce** su questi due build.
- Sulle frequenze temporali: il grafo è **well-formed** (TB 1/25 ovunque; `setpts=PTS+S/TB` sposta ogni PNG-ramo alla sua finestra; `fps=25` subito dopo `concat`; PTS finale 0…24,96 s).
- L'eseguibile dichiarato dal grafo (`~/Library/Python/3.9/lib/python/site-packages/static_ffmpeg/bin/darwin/ffmpeg`, 8.0.1-tessus, SHA-256 `430d60fb…`, origine «venv») **non è prodotto da nessuna logica di selezione presente in questo repository** (dettaglio §5) ed è **l'unica variabile non verificabile da questo ambiente**.
- `comando.durata_sec = 24.7` **non è la durata del media**: è, per costruzione del codice, il **tempo di render misurato** (wall-clock). Non è «il riuso della variabile temporale dell'ultimo overlay»: l'uguaglianza 20,40 + 4,30 = 24,70 è una coincidenza di arrotondamento (o la durata reale del render troncato, coerente con 298 fotogrammi a veryfast su Mac Intel). È un **problema di metadati**, non di funzione (§4).
- `-t 25.0000 -frames:v 625 -r 25` erano **già presenti** nel comando RC5.1 e non potevano cambiare l'esito: sono limiti, non misure (§6).
- La causa radice **at binary level** non è ancora dimostrata: ciò che manca è la misura sul Mac del binario dichiarato sui **file reali RC5.1** (clip, PNG, audio_mix.wav, MP4 finito). Il §11 contiene un unico comando diagnostico, in sola lettura sui file originali, che la produce.
- La proposta correttiva (§9) è **circoscritta e NON applicata**: attende validazione tecnica e un nuovo pacchetto. Nessun QC è indebolito; `KORA_ACCETTA_CLIP_INCOMPLETE=1` non è usato né proposto.

## 2. Verifica per stadi (riproduzione sintetica)

Fixtures deterministiche in `/tmp/repro_rc52`: 7 clip `testsrc2` 270×480 CFR 25 fps, durate 3/3/4/3/4/3/5 s → **attesi 625** (75+75+100+75+100+75+125); 5 PNG RGBA full-frame a 270×480 con riquadro semitrasparente e dissolvenza alpha in ingresso; `audio_mix.wav` 330 Hz 25,000 s (ed `audio_corto.wav` 11,920 s per la prova negativa). Tutte le misure sono per **decode-to-null** (`ffmpeg -i file -map 0:v -f null -`), non sull'header. Log completo: `evidenze/10_RIPRODUZIONE_SINTETICA_RC52_GRAFO.txt`.

Eseguibili locali: `n9.0.2-17-g2a571b6068 (imageio-ffmpeg 0.8.2)` e `7.0.2-static (imageio-ffmpeg 0.7.0)`.

| Stadio (stessa catena di `render_graph.json`) | n9.0.2 | 7.0.2-static |
|---|---|---|
| 1 · `concat=n=7:v=1:a=0,fps=25` | 625 · 25,00 s | 625 · 25,00 s |
| 2 · `vignette=angle=PI/6` | 625 · 25,00 s | 625 · 25,00 s |
| 3.1 · overlay testo 1 (start 3,2000, –t 2,7) | 625 · 25,00 s | 625 · 25,00 s |
| 3.2 · + overlay testo 2 (start 10,1000, –t 2,8) | 625 · 25,00 s | 625 · 25,00 s |
| 3.3 · + overlay testo 3 (start 13,2000, –t 3,6) | 625 · 25,00 s | 625 · 25,00 s |
| 3.4 · + overlay testo 4 (start 17,1000, –t 2,8) | 625 · 25,00 s | 625 · 25,00 s |
| 3.5 · + overlay testo 5 (start 20,4000, –t 4,3) | 625 · 25,00 s | 625 · 25,00 s |
| 4 · `fade=t=out:st=24.500:d=0.500` | 625 · 25,00 s | 625 · 25,00 s |
| 5 · `format=yuv420p` | 625 · 25,00 s | 625 · 25,00 s |
| 6–7 · mux completo (`-map [vfinal]`, `loudnorm`, AAC 192k, `-t 25.0000 -frames:v 625 -r 25`, H.264 veryfast crf19) | 625 · 25,00 s | 625 · 25,00 s |
| PTS primo/ultimo fotogramma del mux completo | 0 / 24,96 | 0 / 24,96 |
| Fotogrammi prodotti da un ramo PNG (`-loop 1 -framerate 25 -t D`) | 2,7→68 · 2,8→70 · 3,6→90 · 2,8→70 · 4,3→108 | idem |
| Prova negativa: `audio_mix` di 11,920 s (nessun `-shortest` nel comando reale) | video **625** · 25,00 s | — |

**Lettura:** su questi due build il grafo è corretto; l'audio troncato non propaga sulla traccia video (nel comando reale non c'è `-shortest`); i rami PNG producono esattamente le durate attese. **La RC5.1 (298/11,92) non si riproduce.** I fixtures a 270×480 sono legittimi per una prova di *frame logic* (non dipende dalla scala), ma non surrogano la prova sul Mac: il §11 usa i **file reali RC5.1**.

## 3. A-RC52-08 · Framesync, PTS, timebase, EOF, durata effettiva

Catena reale (da `render_graph.json`): `concat…fps=25[vcat]` → `vignette[vhf]` → (per ciascun testo) `[n:v]format=rgba,fade=t=in:st=0:d=0.450:alpha=1,setpts=PTS+S/TB[vtextsrcK]` → `[prev][vtextsrcK]overlay=x=0:y=0:eof_action=pass:repeatlast=0[vtxtK]` → `fade=t=out:st=24.500:d=0.500[vfade]` → `format=yuv420p[vfinal]`.

- **Timebase:** tutti i rami video risultano in TB 1/25 dopo `fps=25`; `setpts=PTS+S/TB` aggiunge S secondi nel TB corrente. Tempo del ramo PNG: `-loop 1 -framerate 25`, TB 1/25. Nessuna discrepanza TB rilevata localmente (misurabile anche sul Mac, §11).
- **framesync / ts_sync_mode:** `overlay` usa `framesync` con modalità predefinita **default** («frame dal secondario con il timestamp più vicino *inferiore o uguale* a quello del frame primario»). Finché il frame primario ha `t < S` **non esiste** un secondo frame `≤ t`: in entrambi i build locali il main **prosegue comunque** (il secondario non è ancora attivo); dopo l'EOF del secondario, `eof_action=pass` fa passare il main. Misurato: 625 fotogrammi con gli overlay nella loro finestra.
- **EOF e durata effettiva dopo ogni filtro:** la tabella §2 mostra che nessun filtro tronca su questi build; la `durata effettiva` resta 25,00 s ovunque.
- **Tema noto al mondo esterno (contesto, non prova):** esiste una classe di difetti framesync/overlay version-dependent — l'output di `overlay` termina al *timestamp* dell'ultimo frame secondario e un `fps` a valle può scartare l'ultimo frame ([DubFlow #943 · Issue](https://github.com/thanhtuyen662002/DubFlow/issues/943)); il commit FFmpeg [avfilter/framesync: fix forward EOF pts](https://www.mail-archive.com/ffmpeg-cvslog@ffmpeg.org/msg64441.html) corregge il pts di EOF *forward*. In quella vicenda **solo FFmpeg 6.1 (Linux)** perdeva il frame; il build pinnato dell'applicazione no. La RC5.1 usa **8.0.1-tessus**: un comportamento intermedio non si può escludere a priori, ma **non è nemmeno dimostrabile da qui**: serve la misura sul Mac (§11, in particolare il contatore per stadio e le varianti A/B/C).
- **Confronto versioni:** 7.0.2-static e n9.0.2-17 sono puliti (§2). 8.0.1 è intermedio e **non è scaricabile/ottenibile in questo ambiente** (il binario darwin di `zackees/static_ffmpeg` è Git LFS; la richiesta di download è stata rifiutata con HTTP 403, e comunque non è eseguibile qui). **Non attribuire la causa a una versione specifica finché la misura sul Mac non lo dice.**

## 4. A-RC52-09 · `comando.durata_sec = 24.7`: metadati, non funzione

Nel codice (`kora_studio/agents/cinematic_editor.py`):

- L704-705 — `total_frames = sum(...)`; `expected_duration = total_frames / fps` (25,0000). È il **piano** e alimenta `piano.durata_sec` e `-t`.
- L878 — `render_started = time.perf_counter()`
- L889 — `render_seconds = round(time.perf_counter() - render_started, 2)`
- L829-846 — l'array del mux include **`-t 25.0000`, `-frames:v 625`, `-r 25`** (corretti).
- L951 — nel blocco `comando` del grafo: `"durata_sec": render_seconds` — **il tempo di render**, non la durata del media, non la fine dell'ultimo overlay.

Quindi nell'RC5.1 (se il codice era quello di `fb7b710`):

- `piano.durata_sec = 25.0` → piano coerente;
- `comando.durata_sec = 24.7` → **wall-clock**; la coincidenza con la fine dell'ultimo overlay (20,40 + 4,30 = 24,70) è **una coincidenza di arrotondamento a due decimali** (oppure la durata reale di un render troncato a 298 fotogrammi a veryfast, perfettamente coerente). **Non è riuso improprio di variabili temporali** del grafo;
- la durata corretta del media è quella del piano e di `-t 25.0000` (25 s), non quella di `comando.durata_sec`.

**Verdetto:** errore di **nomenclatura/metadati** (un campo chiamato `durata_sec` accanto a `timeout_sec` in un blocco chiamato `comando`, che invita alla lettura «durata prodotta»), **non** un errore funzionale del render. **Residuo aperto:** se l'installazione RC5.1 eseguiva un **altro** `cinematic_editor.py` (build differente dal commit pubblicato), `comando.durata_sec` potrebbe avere un altro significato: lo discrimina il §11 (hash dei sorgenti installati vs `fb7b710`, sotto).

## 5. A-RC52-10 · FFmpeg `8.0.1-tessus`: percorso, symlink, selezione, FFprobe

Fatti verificati **in questo repository** (HEAD `fb7b710`):

1. `kora_studio/media_tools.py::find_ffmpeg()` — candidati: `shutil.which("ffmpeg")`; `<sys.executable dir>/ffmpeg`; `<repo>/.venv/bin/ffmpeg`; `<repo>/.venv/Scripts/ffmpeg.exe`; infine `imageio_ffmpeg.get_ffmpeg_exe()`. **Nessun riferimento a `static_ffmpeg`.**
2. `setup.sh` (L137–148, L173–178): usa `static_ffmpeg` **solo come ripiego per FFprobe** (`import static_ffmpeg; static_ffmpeg.add_paths(); … link(..., "ffprobe")`), mai per `ffmpeg`.
3. `kora_studio/core/eseguibili.py::_percorso_dichiarato` — usa la stessa `find_ffmpeg()`. Per tracciare il binario registra anche `origine`: `"venv"` è restituito solo se il percorso risolto coincide con `Path(sys.executable).parent/"ffmpeg"`; con `which("ffmpeg")` su PATH, `origine` sarebbe `"PATH"`; con imageio, `"imageio-ffmpeg"`. Il grafo RC5.1 registra invece `percorso=…/static_ffmpeg/bin/darwin/ffmpeg` e `origine="venv"`: **combinazione non prodotta da questa logica** (a meno che `sys.executable` non sia dentro quella stessa directory — in sé impossibile — o che il processo KORA avesse PATH contenente quella directory **e** venisse da una build diversa).
4. `.venv` dell'installazione RC5.1 resta da verificare sul Mac: symlink (`ls -la`, `readlink`), SHA-256, `which -a ffmpeg`, PATH del processo, `sys.executable`, e hash di `kora_studio/agents/cinematic_editor.py` vs `fb7b710` (`a978689c8d82e5df8711d22e8dfbd526144297e8c943442189460f49434b301d`), `composizione.py` (`4ad61a37…bac7`), `text_overlay.py` (`284af719…9828`).
5. **Coerenza FFmpeg↔FFprobe:** il grafo RC5.1 registra solo FFmpeg (la voce FFprobe non è nel blocco `eseguibili`); la misura del finale è avvenuta via PyAV (`scene_cache.misura_clip`, contatore di decode). Sul Mac va verificato anche `ffprobe` (versione/path/sha), perché eventuali mismatch spiegano letture sbagliate — ma **non** possono cambiare il numero di fotogrammi del file.
6. `static_ffmpeg` (zackees/static_ffmpeg 3.0) **non installa** uno script `ffmpeg` su PATH: espone solo `static_ffmpeg*` console scripts. Quindi il percorso registrato è stato trovato via `which("ffmpeg")` ⇒ il processo KORA aveva quella directory **nel PATH** (o `sys.executable.parent/ffmpeg` puntava lì), e `origine="venv"` implica comunque una build/selezione diversa da HEAD o un errore di classificazione. Da verificare, non da presumere.

**Verdetto:** la coerenza dichiarata (percorso/versione/sha/origine) è **non verificata e internamente sospetta**. La misura sul Mac (§11 §A–F) decide fra: (a) eseguibile diverso da quello registrato, (b) PATH del processo contenente la directory di `static_ffmpeg`, (c) build corrispondente ma comportamento diverso, (d) `origine` calcolata male dalla versione installata.

## 6. A-RC52-11 · `-t 25.0000 -frames:v 625 -r 25` erano già presenti: non sono la soluzione

L'invocazione RC5.1 **contiene già** questi parametri. L'encoder scrive `min(input_ricevuti, 625)` fotogrammi: se il ramo `[vfinal]` ha emesso **298** fotogrammi, il file non può contenere 625. `-frames:v` e `-t` sono **tappi**, non misure; `-r 25` forza il sample rate, non il conteggio. Ripeterli, aggiungerli o alzarli è inutile in presenza di un troncamento a monte — coerentemente documentato anche nel commento di `cinematic_editor.py` (L601+): il vincolo è dichiarato e **poi verificato misurando i frame decodificati**, che è ciò che ha fatto scattare `diagnosi_frame(stadio="montaggio")`.

**Conseguenza per il collaudo:** il `AnomaliaClipFrame` su `frame_finale` coerente avrebbe dovuto bloccare il rilascio (il grafo è scritto comunque, poi si solleva). La RC5.1 non poteva e non doveva produrre un «PASS reale»; il file 298/11,92 s era un artefatto da non consegnare, e l'utente lo ha correttamente segnalato (musica udibile, firma a 20,15 s oltre EOF, testi sottratti dal troncamento).

## 7. Invalidazione dei derivati — da cosa provengono probabilmente i 13+1+1 riferimenti

Su Linux non esiste il DB della copia: la verifica va fatta sul Mac (§11 §F, read-only). Criteri di classificazione proposti:

- **Provenienza legittima** — percorso dentro la radice della **copia isolata** (`$SESSA/copia/installazione/...`) o dell'asset Vault con sha coerente; riferimenti al progetto corrente (`prj_62154ab84c`); contrassegni scene_cache locali.
- **Riferimenti operativi obsoleti** — percorso dell'installazione originale canonica (`$HOME/Documents/Kora Studio Light/...` o senza prefisso di copia) **dentro un progetto duplicato**; sessioni di collaudo storiche (`KORA_prova_3.7.5.3_RC51` di altre macrofasi, `macro1_/macro2_…/KORA_COLLAUDO_*` di precedenti esecuzioni); previe MP4 di altre versioni (`*_preview.mp4` con mtime precedente); PNGs di testi di durate superate dal piano attuale.
- `rilocalizza_3753.py` riscrive solo colonne TEXT di ogni tabella con `REPLACE(colonna, <da>, <a>)` **a prefisso esatto**: sopravvivono i riferimenti che non iniziano con il prefisso di sessione scelto al momento della copia (es. tilde, spazi, percorsi assoluti con altro radice, percorsi copiati prima della rilocalizzazione, percorsi *assoluti* dentro `edit_plan_json` generati prima della copia). È la spiegazione più plausibile dei residui 13/1/1, **da confermare con la query** del §11 §F (che stampa ogni riferimento assoluto trovato nei tre blob JSON + export bundle + `output_video_path` + elenco dei file nella cartella progetto).
- **Non riscrivere nulla senza revisione individuale** (una REPLACE cieca su `edit_plan_json` spezzerebbe i contrassegni e le cache). Il duplicato deve *ri-derivare* i riferimenti dal Vault, non ereditare quelli della copia originaria.

## 8. Causa radice — stato delle conoscenze

**Dimostrato (fixture, deterministico):**
1. Il grafo come committato/registrato produce **625/25,00** sui ffmpeg 7.0.2 e n9.0.2 (§2).
2. `comando.durata_sec` è tempo wall-clock, non media (§4). `-t/-frames/-r` erano già presenti e non risolvono (§6).
3. L'eseguibile registrato non è selezionabile dalla logica del repo e non è verificabile qui (§5).
4. L'audio corto non propaga sul video; la firma (20,15…22,74 s) è comunque oltre EOF se il file dura 11,92 s (§2, prova negativa; durata `audio_mix.wav` da misurare sul Mac, §11 §C).

**Ipotesi aperte (una può essere vera; più possono coesistere):**
- **H1 — comportamento version-dependent del filtro overlay/framesync** nel binario 8.0.1-tessus (variante del difetto noto "overlay eof_action=pass termina lo stream al pts dell'ultimo frame secondario" + drop a valle). *Da confermare o scartare sul Mac con il conteggio per stadio e con la variante `enable='between(t,S,E)'` (§11 §D, varianti): se A=298 ma B=625, il ramo overlay è il colpevole e il fix è provvisoriamente indicato.*
- **H2 — build non corrispondente a quella dichiarata** / PATH del processo KORA contenente `static_ffmpeg/bin/darwin` (selezione silente), o versione installata diversa da `fb7b710` (controfigura di H2/H3). *Discriminatore: hash sorgenti installati vs attesi (§11 §E) + `which -a`, `PATH`, `sys.executable`, sha del binario (§11 §A).*
- **H3 — input reali con TB/PTS anomali** (clip o PNG con timebase/start_time diversi da CFR 0-based, PNG 16-bit), che mandano in confusione `ts_sync_mode=default` su build meno tolleranti. *Discriminatore: conteggio fotogrammi clip e loop PNG reali + PTS primo/ultimo su ogni stadio (§11 §C–D).*
- **H4 — `audio_mix.wav` troncato a ~11,92 s** (o non contenente la firma): spiega «musica sì, firma no»; è **indipendente** dal conteggio frame video. *Discriminatore: durata del WAV e RMS in [19,0…22,7] s (§11 §C); anche `piano audio` nel DB (`audio_plan_json`) registra `firma.start_sec=20.15` (§11 §F).*

**Dichiarazione esplicita:** la causa radice del troncamento **non è ancora dimostrata**; il difetto non è risolto; nessun PASS reale (625/25,00/cinque testi corretti/firma udibile) è maturato. Questa diagnosi **non** autorizza un nuovo pacchetto applicativo.

## 9. Proposta correttiva circoscritta (NON applicata)

Da applicare **solo dopo** la misura sul Mac e la validazione tecnica, con un nuovo pacchetto e i test di regressione del §10:

1. **`composizione.aggiungi_overlay`** (e qualunque ramo PNG-overlay passi per `text_overlay.filtri_overlay`): applicare al filtro `overlay` la timeline esplicita `enable='between(t,<start>,<end>)'` calcolata dal segmento (`start_sec`, `start_sec+durata_sec`). Il ramo disegna solo dentro la finestra: framesync **non** può comprimere né spostare il main fuori finestra e il comportamento non dipende più da `eof_action`/`repeatlast` né dalla versione del filtro. Alternativa complementare: `tpad=stop_mode=clone:stop_duration=<25-S-D>` sul ramo secondario (più statico, più costoso).
2. **Verifica eseguibile all'avvio del render** (`cinematic_editor`): accanto a `eseguibile_ffmpeg()` già esistente, se il percorso/SHA selezionato **non** è quello atteso per la piattaforma del piano (o la versione non è nella finestra di sanity), **bloccare con diagnostica esplicita** invece di renderizzare comunque; stampare sempre il binario nel grafo (c'è già) e nel report.
3. **Derivati/duplicato**: nella procedura di duplicazione di un progetto, ri-derivare i riferimenti di `edit_plan_json`/`audio_plan_json`/`preferences_json` verso il Vault del duplicato; rifiutare il completamento della duplicazione se restano percorsi assoluti fuori dalla radice della copia; spostare le previe storiche fuori dalla cartella del progetto attivo (o marcarle «archivio»), senza cancellarle.
4. **Cosa NON si farà** (vincoli vincolanti): base 3.7.5.2 intatta; nessuna rigenerazione della firma; nessuna chiamata a provider; nessun padding di frame; nessun indebolimento QC; mai `KORA_ACCETTA_CLIP_INCOMPLETE=1` come soluzione; nessun rollback delle evidenze; nessun avanzamento ai moduli B, C, D.

## 10. Test di regressione necessari (da aggiungere in `tests/kora_studio/`)

1. `test_rc52_grafo_overlay_enable.py` — costruisce il grafo dal composito reale (fixture: piano con 7 scene/5 elementi tipografici alle finestre RC5.1) e verifica che `aggiungi_overlay` emetta `enable='between(t,…)'` per ogni overlay e che i punti di `setpts` corrispondano a `start_sec`.
2. `test_rc52_grafo_frame_count_e2e.py` — su ffmpeg disponibile (`@requires_ffmpeg_fixture` con skip esplicito se assente): render completo di fixture 625-frame e assert su `misura_clip(finale) == 625` e su PTS 0/24,96.
3. `test_rc52_eseguibile_non_dichiarato.py` — simula percorsi non dichiarati (via monkeypatch `media_tools.find_ffmpeg`) e verifica che il render si **fermi** con diagnostica (dopo proposta §9.2) oppure che registri `origine` solo fra `{venv, PATH, imageio-ffmpeg, runtime, esplicito}`.
4. `test_rc52_comando_durata_sec_nome.py` — assert che il grafo non esponga più un campo `durata_sec` ambiguo nel blocco `comando` (rinominato `render_wallclock_sec` o rimuovibile).
5. `test_rc52_duplicato_riferimenti.py` — dopo copia/rilocalizza, nessun riferimento assoluto fuori dalla radice del duplicato nei tre JSON (criterio §7); previe storiche fuori dalla cartella attiva.
6. Nessuna produzione di FFmpeg, PNG o WAV di test dentro le cartelle reali di progetto; tutto in `tmp_path`.

## 11. Comando diagnostico Mac Intel (unico, sola lettura sui file originali)

**Da incollare in un terminale sul Mac Intel.** Usa esclusivamente ciò che è già sul disco (RC5.1): niente download, niente rete, niente render depositato nel progetto, nessuna modifica a DB originali (aperti con `mode=ro`), nessuna eliminazione. Scrive **solo** dentro `$SESSA/diagnostica_rc52_grafo_<timestamp>/`. Il comando esegue 11 encode ultrafast a 1080×1920: sul Mac Intel sono attesi ~2–5 minuti.

```bash
# RC5.2 · Diagnosi grafo reale RC5.1 — sola lettura su originali; output isolato.
# NON tocca il DB (mode=ro), NON scrive nella cartella progetto, NON usa la rete,
# NON cancella nulla, NON rigenera la firma, NON è un rollback, NON rilascia nulla.
set -u
SESSA="${SESSA:-/Users/rapace/KORA_prova_3.7.5.3_RC51}"
INST="$SESSA/copia/installazione"
PRJ="$INST/kora_data/projects/prj_62154ab84c"
DB="$INST/kora_data/kora_studio.db"
PREV="$PRJ/prj_62154ab84c_preview.mp4"
MIX="$PRJ/audio_mix.wav"
S01="$PRJ/scene_cache/scene_01_3062838d18838789.mp4"; S02="$PRJ/scene_cache/scene_02_6fed59faef8afa26.mp4"
S03="$PRJ/scene_cache/scene_03_d6fa45124fedf062.mp4"; S04="$PRJ/scene_cache/scene_04_67e4aa554a0b1103.mp4"
S05="$PRJ/scene_cache/scene_05_dd55c88063eb5889.mp4"; S06="$PRJ/scene_cache/scene_06_8f5ff964d7239892.mp4"
S07="$PRJ/scene_cache/scene_07_cafd186b02a0a4c2.mp4"
PNG0="$PRJ/subtitles/piano/s02/elementi/text_s2_0.png"; PNG1="$PRJ/subtitles/piano/s04/elementi/text_s4_0.png"
PNG2="$PRJ/subtitles/piano/s05/elementi/text_s5_0.png"; PNG3="$PRJ/subtitles/piano/s06/elementi/text_s6_0.png"
PNG4="$PRJ/subtitles/piano/s07/elementi/text_s7_0.png"
FF="${KORA_FFMPEG:-/Users/rapace/Library/Python/3.9/lib/python/site-packages/static_ffmpeg/bin/darwin/ffmpeg}"
DIAG="$SESSA/diagnostica_rc52_grafo_$(date -u +%Y%m%dT%H%M%SZ)"
TMP="$DIAG/tmp"
mkdir -p "$TMP" || { echo "Impossibile creare $DIAG"; exit 2; }
LOG="$DIAG/diagnostica_rc52_grafo.log"
exec > >(tee "$LOG") 2>&1
echo "=== RC5.2 · diagnosi grafo reale RC5.1 · $(date -u +%Y-%m-%dT%H:%M:%SZ) ==="
echo "SESSA=$SESSA"; echo "DIAG=$DIAG"
echo
echo "### A) Eseguibile dichiarato dal grafo (A-RC52-10)"
echo "KORA_FFMPEG=$FF"
if [ -e "$FF" ]; then
  ls -la "$FF"
  readlink "$FF" 2>/dev/null || echo "(non è un symlink)"
  shasum -a 256 "$FF"
  "$FF" -version | head -2
else
  echo "FFMPEG ASSENTE: $FF"
fi
echo "PATH=$PATH"
echo "which -a ffmpeg=$(which -a ffmpeg 2>/dev/null | tr '\n' ' ')"
echo "which -a ffprobe=$(which -a ffprobe 2>/dev/null | tr '\n' ' ')"
echo "command -v ffprobe=$(command -v ffprobe)"
command -v ffprobe >/dev/null && "$(command -v ffprobe)" -version | head -1
echo
echo "### B) Identità della copia installata vs fb7b710 (A-RC52-10)"
python3 - "$INST" <<'PY'
import hashlib, pathlib, sys
INST = pathlib.Path(sys.argv[1])
attesi = {
    "kora_studio/agents/cinematic_editor.py": "a978689c8d82e5df8711d22e8dfbd526144297e8c943442189460f49434b301d",
    "kora_studio/agents/composizione.py": "4ad61a37afe3ba4f0ce411ac075e8f4a120db7b1b6d8b6c1b259807cf7febac7",
    "kora_studio/agents/text_overlay.py": "284af7190ed650cf58be0c6be80462e25af186e4ec3e7dac9cf73d2b32939828",
}
for rel, atteso in attesi.items():
    p = INST / rel
    if p.is_file():
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        print(rel)
        print("  atteso(fb7b710)=" + atteso)
        print("  installato     =" + h)
        print("  match=" + str(h == atteso))
    else:
        print(rel + "\n  ASSENTE nella copia")
venv = INST / ".venv" / "bin" / "python"
if venv.exists():
    import subprocess
    out = subprocess.run([str(venv), "-c", "import sys;print(sys.executable);print(sys.version.split()[0])"],
                         capture_output=True, text=True, timeout=30)
    print("venv python:", " | ".join(out.stdout.split()))
else:
    print("venv python: assente in", venv)
PY
echo "VERSIONE: $(cat "$INST/VERSIONE" 2>/dev/null || echo '?')"
echo
echo "### C) Misure sui file RC5.1 esistenti (read-only)"
echo "--- clip scene_cache (attesi 75 75 100 75 100 75 125 = 625)"
for c in "$S01" "$S02" "$S03" "$S04" "$S05" "$S06" "$S07"; do
  printf "%s -> " "$(basename "$c")"
  "$FF" -hide_banner -i "$c" -map 0:v -f null - 2>&1 | grep -oE 'frame= *[0-9]+' | tail -1
done
echo "--- rami PNG testo (-loop 1 -framerate 25 -t atteso 2.7 2.8 3.6 2.8 4.3)"
for pair in "$PNG0 2.7000" "$PNG1 2.8000" "$PNG2 3.6000" "$PNG3 2.8000" "$PNG4 4.3000"; do
  set -- $pair
  printf "%s t=%s -> " "$(basename "$1")" "$2"
  "$FF" -hide_banner -loop 1 -framerate 25 -t "$2" -i "$1" -f null - 2>&1 | grep -oE 'frame= *[0-9]+' | tail -1
done
echo "--- audio_mix.wav: byte, durata, RMS in [19..24.5]s (firma attesa a 20,15s + 2,586s)"
ls -la "$MIX"
"$FF" -hide_banner -i "$MIX" 2>&1 | grep -iE "Duration|Stream" | head -3
"$FF" -hide_banner -ss 19 -t 5.5 -i "$MIX" -af astats=measure_overall=all -f null - 2>&1 | grep -iE "peak level|rms level" | tail -4
echo "--- preview MP4: byte, durata container, fotogrammi decodificati, PTS primo/ultimo"
ls -la "$PREV"
"$FF" -hide_banner -i "$PREV" 2>&1 | grep -iE "Duration|Stream" | head -4
python3 - "$PREV" <<'PY'
import sys
try:
    import av
except Exception as e:
    print("PyAV non disponibile per questo interprete:", e); sys.exit(0)
with av.open(sys.argv[1]) as c:
    v = next((s for s in c.streams if s.type == "video"), None)
    print("durata_container =", float(c.duration) / 1e6 if c.duration else None)
    if v:
        print("frame_decodificati =", sum(1 for _ in c.decode(v)))
PY
printf "preview frame (ffmpeg) -> "
"$FF" -hide_banner -i "$PREV" -map 0:v -f null - 2>&1 | grep -oE 'frame= *[0-9]+' | tail -1
"$FF" -hide_banner -i "$PREV" -vf showinfo -f null - 2>&1 | grep -oE 'pts_time:[0-9.]+' | sed -n '1p;$p'
echo
echo "### D) Catena RC5.1 stadio per stadio (output isolato in $TMP)"
A_IN=""; for f in "$S01" "$S02" "$S03" "$S04" "$S05" "$S06" "$S07"; do A_IN="$A_IN -i $f"; done
F1="[0:v][1:v][2:v][3:v][4:v][5:v][6:v]concat=n=7:v=1:a=0,fps=25[vcat]"
F2="$F1;[vcat]vignette=angle=PI/6[vhf]"
F3="$F2;[7:v]format=rgba,fade=t=in:st=0:d=0.450:alpha=1,setpts=PTS+3.2000/TB[vtextsrc0];[vhf][vtextsrc0]overlay=x=0:y=0:eof_action=pass:repeatlast=0[vtxt0]"
F4="$F3;[8:v]format=rgba,fade=t=in:st=0:d=0.450:alpha=1,setpts=PTS+10.1000/TB[vtextsrc1];[vtxt0][vtextsrc1]overlay=x=0:y=0:eof_action=pass:repeatlast=0[vtxt1]"
F5="$F4;[9:v]format=rgba,fade=t=in:st=0:d=0.450:alpha=1,setpts=PTS+13.2000/TB[vtextsrc2];[vtxt1][vtextsrc2]overlay=x=0:y=0:eof_action=pass:repeatlast=0[vtxt2]"
F6="$F5;[10:v]format=rgba,fade=t=in:st=0:d=0.450:alpha=1,setpts=PTS+17.1000/TB[vtextsrc3];[vtxt2][vtextsrc3]overlay=x=0:y=0:eof_action=pass:repeatlast=0[vtxt3]"
F7="$F6;[11:v]format=rgba,fade=t=in:st=0:d=0.450:alpha=1,setpts=PTS+20.4000/TB[vtextsrc4];[vtxt3][vtextsrc4]overlay=x=0:y=0:eof_action=pass:repeatlast=0[vtxt4]"
F8="$F7;[vtxt4]fade=t=out:st=24.500:d=0.500[vfade];[vfade]format=yuv420p[vfinal]"
conta() { printf "%s -> " "$(basename "$2")"; "$FF" -hide_banner -i "$2" -map 0:v -f null - 2>&1 | grep -oE 'frame= *[0-9]+' | tail -1; }
declare -a PA=("$PNG0" "$PNG1" "$PNG2" "$PNG3" "$PNG4")
starts=(3.2000 10.1000 13.2000 17.1000 20.4000); durs=(2.7000 2.8000 3.6000 2.8000 4.3000)
run_stage () {
  local name="$1" n="$2" filter="$3" map="$4" k pngs=""
  for ((k=0; k<n; k++)); do pngs="$pngs -framerate 25 -loop 1 -t ${durs[$k]} -i ${PA[$k]}"; done
  "$FF" -y -loglevel error $A_IN $pngs -filter_complex "$filter" -map "[$map]" -c:v libx264 -preset ultrafast -crf 23 -pix_fmt yuv420p "$TMP/rc52_${name}.mp4" && conta "$FF" "$TMP/rc52_${name}.mp4"
}
run_stage concat 0 "$F1" vcat
run_stage vignette 0 "$F2" vhf
run_stage overlay1 1 "$F3" vtxt0
run_stage overlay2 2 "$F4" vtxt1
run_stage overlay3 3 "$F5" vtxt2
run_stage overlay4 4 "$F6" vtxt3
run_stage overlay5 5 "$F7" vtxt4
run_stage finale 5 "$F8" vfinal
echo "--- D2) mux completo come RC5.1 (audio al posto 7, PNG ai posti 8-12)"
FM3="$F2;[8:v]format=rgba,fade=t=in:st=0:d=0.450:alpha=1,setpts=PTS+3.2000/TB[vtextsrc0];[vhf][vtextsrc0]overlay=x=0:y=0:eof_action=pass:repeatlast=0[vtxt0]"
FM4="$FM3;[9:v]format=rgba,fade=t=in:st=0:d=0.450:alpha=1,setpts=PTS+10.1000/TB[vtextsrc1];[vtxt0][vtextsrc1]overlay=x=0:y=0:eof_action=pass:repeatlast=0[vtxt1]"
FM5="$FM4;[10:v]format=rgba,fade=t=in:st=0:d=0.450:alpha=1,setpts=PTS+13.2000/TB[vtextsrc2];[vtxt1][vtextsrc2]overlay=x=0:y=0:eof_action=pass:repeatlast=0[vtxt2]"
FM6="$FM5;[11:v]format=rgba,fade=t=in:st=0:d=0.450:alpha=1,setpts=PTS+17.1000/TB[vtextsrc3];[vtxt2][vtextsrc3]overlay=x=0:y=0:eof_action=pass:repeatlast=0[vtxt3]"
FM7="$FM6;[12:v]format=rgba,fade=t=in:st=0:d=0.450:alpha=1,setpts=PTS+20.4000/TB[vtextsrc4];[vtxt3][vtextsrc4]overlay=x=0:y=0:eof_action=pass:repeatlast=0[vtxt4]"
FM8="$FM7;[vtxt4]fade=t=out:st=24.500:d=0.500[vfade];[vfade]format=yuv420p[vfinal]"
"$FF" -y -loglevel error $A_IN -i "$MIX" -framerate 25 -loop 1 -t 2.7000 -i "$PNG0" -framerate 25 -loop 1 -t 2.8000 -i "$PNG1" -framerate 25 -loop 1 -t 3.6000 -i "$PNG2" -framerate 25 -loop 1 -t 2.8000 -i "$PNG3" -framerate 25 -loop 1 -t 4.3000 -i "$PNG4" -filter_complex "$FM8" -map "[vfinal]" -map 7:a -af "loudnorm=I=-14:TP=-1.5:LRA=11" -c:a aac -b:a 192k -ar 48000 -ac 2 -t 25.0000 -frames:v 625 -r 25 -c:v libx264 -preset ultrafast -crf 23 -pix_fmt yuv420p -movflags +faststart "$TMP/rc52_mux_completo.mp4" && conta "$FF" "$TMP/rc52_mux_completo.mp4"
"$FF" -hide_banner -i "$TMP/rc52_mux_completo.mp4" -vf showinfo -f null - 2>&1 | grep -oE 'pts_time:[0-9.]+' | sed -n '1p;$p'
echo "--- D3) variante con enable='between(t,S,E)' per overlay (diagnosi del fix; NON produzione)"
FM3E="$F2;[8:v]format=rgba,fade=t=in:st=0:d=0.450:alpha=1,setpts=PTS+3.2000/TB[vtextsrc0];[vhf][vtextsrc0]overlay=x=0:y=0:eof_action=pass:repeatlast=0:enable='between(t,3.2000,5.9000)'[vtxt0]"
FM4E="$FM3E;[9:v]format=rgba,fade=t=in:st=0:d=0.450:alpha=1,setpts=PTS+10.1000/TB[vtextsrc1];[vtxt0][vtextsrc1]overlay=x=0:y=0:eof_action=pass:repeatlast=0:enable='between(t,10.1000,12.9000)'[vtxt1]"
FM5E="$FM4E;[10:v]format=rgba,fade=t=in:st=0:d=0.450:alpha=1,setpts=PTS+13.2000/TB[vtextsrc2];[vtxt1][vtextsrc2]overlay=x=0:y=0:eof_action=pass:repeatlast=0:enable='between(t,13.2000,16.8000)'[vtxt2]"
FM6E="$FM5E;[11:v]format=rgba,fade=t=in:st=0:d=0.450:alpha=1,setpts=PTS+17.1000/TB[vtextsrc3];[vtxt2][vtextsrc3]overlay=x=0:y=0:eof_action=pass:repeatlast=0:enable='between(t,17.1000,19.9000)'[vtxt3]"
FM7E="$FM6E;[12:v]format=rgba,fade=t=in:st=0:d=0.450:alpha=1,setpts=PTS+20.4000/TB[vtextsrc4];[vtxt3][vtextsrc4]overlay=x=0:y=0:eof_action=pass:repeatlast=0:enable='between(t,20.4000,24.7000)'[vtxt4]"
FM8E="$FM7E;[vtxt4]fade=t=out:st=24.500:d=0.500[vfade];[vfade]format=yuv420p[vfinal]"
"$FF" -y -loglevel error $A_IN -i "$MIX" -framerate 25 -loop 1 -t 2.7000 -i "$PNG0" -framerate 25 -loop 1 -t 2.8000 -i "$PNG1" -framerate 25 -loop 1 -t 3.6000 -i "$PNG2" -framerate 25 -loop 1 -t 2.8000 -i "$PNG3" -framerate 25 -loop 1 -t 4.3000 -i "$PNG4" -filter_complex "$FM8E" -map "[vfinal]" -map 7:a -af "loudnorm=I=-14:TP=-1.5:LRA=11" -c:a aac -b:a 192k -ar 48000 -ac 2 -t 25.0000 -frames:v 625 -r 25 -c:v libx264 -preset ultrafast -crf 23 -pix_fmt yuv420p -movflags +faststart "$TMP/rc52_mux_enable.mp4" && conta "$FF" "$TMP/rc52_mux_enable.mp4"
"$FF" -hide_banner -i "$TMP/rc52_mux_enable.mp4" -vf showinfo -f null - 2>&1 | grep -oE 'pts_time:[0-9.]+' | sed -n '1p;$p'
echo "--- D4) variante diagnostica con eof_action=repeat (solo diagnostica)"
FM8R="${FM8//eof_action=pass:repeatlast=0/eof_action=repeat}"
"$FF" -y -loglevel error $A_IN -i "$MIX" -framerate 25 -loop 1 -t 2.7000 -i "$PNG0" -framerate 25 -loop 1 -t 2.8000 -i "$PNG1" -framerate 25 -loop 1 -t 3.6000 -i "$PNG2" -framerate 25 -loop 1 -t 2.8000 -i "$PNG3" -framerate 25 -loop 1 -t 4.3000 -i "$PNG4" -filter_complex "$FM8R" -map "[vfinal]" -map 7:a -af "loudnorm=I=-14:TP=-1.5:LRA=11" -c:a aac -b:a 192k -ar 48000 -ac 2 -t 25.0000 -frames:v 625 -r 25 -c:v libx264 -preset ultrafast -crf 23 -pix_fmt yuv420p -movflags +faststart "$TMP/rc52_mux_repeat.mp4" && conta "$FF" "$TMP/rc52_mux_repeat.mp4"
echo
echo "### F) Riferimenti assoluti nei JSON di progetto (read-only) — classificazione"
python3 - "$DB" "$INST" "$DIAG" <<'PY'
import json, re, sqlite3, sys, pathlib
db, inst, diag = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3])
conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=20)
conn.row_factory = sqlite3.Row
r = conn.execute("select id,title,status,current_version,output_video_path,export_bundle_json,edit_plan_json,audio_plan_json,preferences_json from projects where id='prj_62154ab84c'").fetchone()
if not r:
    print("progetto non trovato nel DB della copia"); sys.exit(0)
row = dict(r)
campi = ["export_bundle_json","edit_plan_json","audio_plan_json","preferences_json"]
def classifica(p):
    if p.startswith(inst): return "in_copia"
    if "KORA_prova" in p or "KORA_COLLAUDO" in p or "macro1_" in p or "macro2_" in p: return "collaudo_storico"
    if "Kora Studio Light" in p: return "installazione_canonica"
    return "esterno"
riferimenti = []
for campo in campi:
    pattern = r"(?:/Users|/Volumes|" + re.escape(inst) + r")[^\"']*"
    for m in re.finditer(pattern, row.get(campo) or ""):
        p = m.group(0).rstrip(" .,;:")
        riferimenti.append({"campo": campo, "percorso": p, "classe": classifica(p)})
tot = {}
for ri in riferimenti:
    tot[ri["classe"]] = tot.get(ri["classe"], 0) + 1
print("conteggi per classe:", json.dumps(tot, ensure_ascii=False))
for ri in riferimenti:
    print("[" + ri["campo"] + "] (" + ri["classe"] + ") " + ri["percorso"])
rep = diag / "derivati.json"
rep.write_text(json.dumps({"progetto_id": row["id"], "riferimenti": riferimenti}, ensure_ascii=False, indent=2), encoding="utf-8")
print("scritto:", rep)
print("output_video_path =", row.get("output_video_path"))
PY
echo "--- elenco file MP4 nella cartella progetto (non modificare)"
find "$PRJ" -maxdepth 2 -type f -name '*.mp4' -exec ls -la {} \; | sed 's/  */ /g'
echo
echo "=== Fine. Nessun file originale modificato; DB in sola lettura; nessun render depositato nel progetto."
echo "Log: $LOG"
echo "=== Fine ==="
```

**Come leggere l'esito:**

- §A: il binario eseguito è quello dichiarato? SHA-256 = `430d60fb…`? Se il file non esiste o gli hash/PATH non corrispondono, il problema è la **selezione dell'eseguibile** (H2), non il grafo.
- §B: se `match=False` per uno dei tre sorgenti installati → la copia RC5.1 **non è il codice pubblicato** in `fb7b710`: l'evidenza va ricostruita da lì in poi (nuova baseline di collaudo).
- §C: clip ≠ attesi → problema di input (H3); `audio_mix.wav` < ~22,74 s o RMS piatto in [20,15–22,74] → la firma non è nel mix (H4), indipendentemente dal video; preview 298/11,92 → contesto noto.
- §D, conteggi per stadio: se la perdita appare a uno stadio preciso, quel filtro/secondario è il colpevole (H1/H3). Se **tutti** gli stadi danno 625 ma il mux completo A no → interazione nel mux. **Se la variante `enable='between(t,S,E)'` restituisce 625 mentre la variante `pass` restituisce 298 sullo stesso binario** → causa H1 materialmente dimostrata e fix indicata (§9.1). La variante `repeat` è solo informativa.
- §F: riferimenti `installazione_canonica` o `collaudo_storico` = operativi obsoleti (§7); `in_copia` = legittimi.

**Verifica preliminare del comando:** sintassi Bash e blocchi Python compilati (`bash -n`); eseguito end-to-end su un albero sintetico Linux che riproduce la struttura RC5.1 (clip, PNG, WAV, MP4, DB minimo con le tre classi di riferimenti) con esito `exit=0` e tutte le sezioni funzionanti — vedere `evidenze/11_DRY_RUN_COMANDO_LINUX.txt`. È un controllo di integrità del comando, non una prova del prodotto reale.

**Esiti attesi e nessuna eccezione ammessa:** la variante `enable` che restituisce 625 **non chiude** il caso: è solo l'indicazione di fix. La chiusura richiede un nuovo pacchetto + collaudo sul Mac Intel con 625/25,00 s, cinque testi corretti, firma istituzionale udibile e logo originale.

## 12. File/funzioni/righe coinvolte

| Ambito | File:riga (HEAD `fb7b710`) | Ruolo |
|---|---|---|
| Concat + fps | `kora_studio/agents/cinematic_editor.py:739` | `filter_parts` init, `concat=n=7:v=1:a=0,fps=25[vcat]` |
| Overlay application | `kora_studio/agents/composizione.py:166-201` (`aggiungi_overlay`), `:197-199` | filtri overlay e `eof_action=pass:repeatlast=0` per ciascun segmento |
| Ramo PNG (testo) | `kora_studio/agents/text_overlay.py:820-853` (`filtri_overlay`), `:832`, `:837` | `format=rgba`, `fade=t=in…:alpha=1`, `setpts=PTS+S/TB` (sorgente del ramo) |
| Input PNG | `kora_studio/agents/composizione.py:183-191` | `-framerate 25 -loop 1 -t <durata> -i PNG` |
| Fade finale | `kora_studio/agents/cinematic_editor.py:812-819` | `fade=t=out:st=24.500:d=0.500` applicata **dopo** i testi |
| Mix/mux cmd | `kora_studio/agents/cinematic_editor.py:829-846` | `-map [vfinal]`, `-af loudnorm=I=-14:TP=-1.5:LRA=11`, `-t 25.0000 -frames:v 625 -r 25`, libx264 veryfast |
| QC fotogrammi | `kora_studio/agents/scene_cache.py:72-…` (`misura_clip`), `:212-…` (`diagnosi_frame`); chiamata in `cinematic_editor.py:894-902` | misura finale + `stadio=montaggio`, `coerente=false` |
| Grafo persistito | `cinematic_editor.py:958-962` | `render_graph.json` (protocollo `kora-render-graph/1`) |
| `comando.durata_sec` | `cinematic_editor.py:889` (`render_seconds`), `:951` | tempo wall-clock del render (§4) |
| Selezione ffmpeg | `kora_studio/media_tools.py:17-33` (`find_ffmpeg`), `kora_studio/core/eseguibili.py:54-60` (`_percorso_dichiarato`) | nessuna logica verso `static_ffmpeg` per ffmpeg (§5) |
| Fallback static_ffmpeg | `setup.sh:171-180` | solo FFprobe |
| Duplicazione/riallocazione | `tools/collaudo_3753/rilocalizza_3753.py` | riscrive TEXT columns a prefisso esatto (§7) |

## 13. Evidenze prodotte e depositate

- `master_roadmap_v2/fase0ter_moduloA/rc5_2/evidenze/10_RIPRODUZIONE_SINTETICA_RC52_GRAFO.txt` — log della riproduzione sintetica (Linux; fixture deterministiche; eseguibili n9.0.2-17 / 7.0.2-static con SHA-256; tabella §2; PTS; prove negative). Fonte: `/tmp/repro_rc52` (fixtures regenerabili).
- `render_graph.json` RC5.1 — depositato come evidenza del mandato (identità §0).
- Questo rapporto — `10_DIAGNOSI_GRAFO_RC5.2.md`.

## 14. Dichiarazioni, limiti e prossima azione

**Cosa NON è stato fatto:** nessun nuovo pacchetto applicativo; nessuna modifica a `kora_studio/`; nessuna rigenerazione della firma; nessun cambio ai dati creativi originali; nessun QC indebolito; nessun `KORA_ACCETTA_CLIP_INCOMPLETE=1`; nessun rollback delle evidenze RC5.1/RC5.2; nessuna chiamata a provider esterni; nessuna modifica alla base 3.7.5.2; nessun avanzamento ai moduli B, C, D.

**Limiti della prova in questo ambiente:** Linux, ffmpeg n9.0.2/7.0.2 — non è macOS; i risultati §2 misurano il grafo, non l'eseguibile RC5.1; il §11 è l'unico passo mancante e va eseguito sul Mac Intel dell'utente, insolitando `$SESSA/diagnostica_rc52_grafo_<timestamp>/` e restituendo il contenuto della cartella (`diagnostica_rc52_grafo.log`, `derivati.json`).

**Prossima azione (dopo la misura):** con `derivati.json` + `diagnostica_rc52_grafo.log` si chiude la causa radice (H1–H4) e solo allora si prepara — su autorizzazione esplicita — il pacchetto 3.7.5.3 correttivo con §9 e i test §10, seguito da collaudo reale sul Mac: **625 fotogrammi, 25,00 s, cinque testi corretti, logo originale, firma istituzionale udibile**.

**Nessun PASS non dichiarato matura da questo documento.**

## 15. Checklist rispetto al mandato RC5.2 «diagnosi del grafo reale»

| Voce del mandato | Esito |
|---|---|
| Analizzare il sorgente responsabile del grafo | ✔ (questo documento, §3–§6, §12) |
| Riproduzione controllata con misura frame/timestamp per stadio | ✔ su ffmpeg locali (§2, evidenza) · ⏳ sul Mac Intel (§11) |
| Fixture sintetiche equivalenti come punto di partenza | ✔ |
| Unico comando diagnostico Mac Intel, evidenze RC5.1, solo file temporanei isolati | ✔ (§11) |
| A-RC52-08 framesync/PTS/timebase/EOF/durata effettiva | ✔ analizzato (§3) · ⏳ conferma binaria su Mac |
| A-RC52-09 metadato vs funzione per `comando.durata_sec` | ✔ **metadato** (§4) |
| A-RC52-10 percorso/symlink/selezione/coerenza FFprobe | ✔ vincoli repo; ⏳ verifica binaria su Mac (§5, §11 §A–B) |
| A-RC52-11 `-t/-frames/-r` non sono la soluzione | ✔ confermato (§6) |
| Invalidazione dei derivati (13+1+1, anteprime storiche) | ✔ criteri + comando read-only (§7, §11 §F) · ⏳ dati reali su Mac |
| Causa radice dimostrata o ipotesi aperte | ✔ **ipotesi aperte H1–H4** con discriminatori (§8) |
| File/funzione/righe coinvolte | ✔ (§12) |
| Proposta correttiva circoscritta | ✔ **NON applicata** (§9) |
| Test di regressione necessari | ✔ (§10) |
| Comando diagnostico Mac Intel unico | ✔ (§11) |
| Commit e push remoto | ✔ (riportato nel rapporto di consegna in chat) |
| Nessuna chiusura della anomalia in assenza delle misure sul Mac | ✔ esplicita (§8, §14) |

---

## 16. Addendum 2026-12-25 — evidenze Mac Intel definitive (successive a questo documento)

La diagnostica Mac Intel `grafo_definitivo_20261225-140518` ha prodotto **11 elaborazioni su 11 a 625 fotogrammi** (concat → … → mux originale/enable/repeat), durata 25,00 s, PTS 0–24,96, 1080×1920@25, audio 25,00 s, **firma istituzionale correttamente udibile** (approvazione audiovisiva del PO sul video `09_mux_originale.mp4` depositato nel Drive RC5.2), **9 impronte SHA256 protette verificate prima e dopo** (DB, firma, MP4 duplicato, `render_reale.json`, `render_graph.json`, database_diagnostico.db, binario FFmpeg — tutte `OK`), **FFmpeg 8.0.1-tessus identico allo storico** («SHA storico corrispondente: True») e **sorgenti coincidenti con fb7b710**.

Conseguenze:

1. **H1 (incompatibilità overlay/framesync della build tessus) è ESCLUSA per misura diretta** — la §9 di questo documento (`enable='between(t,S,E)'`) è **RITIRATA**; nessun filtro va modificato (mandato §2).
2. **H3 (input reali con TB/PTS anomali) è ESCLUSA** (PyAV: durata/fps/pts nominali su tutte le clip e sul mix). **H4 (audio_mix troncato) è ESCLUSA** (25,000 s, firma udibile).
3. La preview difettosa RC5.1 (298/11,92 s) è un MP4 **valido e finalato** con video e audio troncati nello stesso punto: pattern di una **terminazione gentile anticipata del processo** (H-A) o di **lettura di input in transizione non atomica** (H-B) o di **corsa concorrente sullo stesso output** (H-D) — tutte ambientate nel **ciclo di vita del processo applicativo**, non nel grafo.
4. Il riferimento operativo vigente per ogni valutazione successiva è **`11_RAPPORTO_COMPARATIVO_RC5.2.md`** (rapporto comparativo), `12_PROPOSTA_PACCHETTO_CORRETTIVO_RC5.2.md` (proposta, non applicata), `13_PROCEDURA_COLLAUDO_MAC_INTEL_RC5.2.md` e `14_ROLLBACK_VERIFICABILE_RC5.2.md`.
5. Nessun PASS reale è maturato: il collaudo applicativo RC5.2 resta subordinato alla validazione tecnica e all'autorizzazione esplicita del PO. Evidenze: `evidenze/12_RAPPORTO_GRAFO_MAC_20261225.log`, `13_risultati_diagnostica_MAC.json`, `14_derivati_invalidati_26.json`, `15_09_mux_originale_comando.json`.
