# RC5.2 · Rapporto comparativo delle due esecuzioni (RC5.1 vs RC5.2)

**Mandato:** «KORA STUDIO 3.7.5.3 — RC5.2 · MANDATO CORRETTIVO POST-COLLAUDO MAC INTEL»
**Identità:** sorgente `prj_0614530f2c` · duplicato `prj_62154ab84c` · job `job_6f0ec873a9` · protocollo `kora-render-graph/1` · collaudo `macro1_20261223-160755` · diagnostica `grafo_definitivo_20261225-140518` (2026-12-25 14:05:18 UTC, su Mac Intel dell'utente).
**Evidenze primarie depositate:** `evidenze/12_RAPPORTO_GRAFO_MAC_20261225.log`, `evidenze/13_risultati_diagnostica_MAC.json`, `evidenze/14_derivati_invalidati_26.json`, `evidenze/15_09_mux_originale_comando.json`, più il `render_graph.json` RC5.1 (analisi in questo rapporto). Video diagnostico approvato dal PO: `09_mux_originale.mp4` nel Drive RC5.2.
**Base:** `fb7b710` + diagnosi `10_DIAGNOSI_GRAFO_RC5.2.md` (commit `5c59bb6`). Baseline 3.7.5.2 non toccata. Sorgenti dell'installazione **verificati** sul Mac: cinematic_editor `a978689c…`, composizione `4ad61a37…`, text_overlay `284af719…` — tutti `match fb7b710: True`. Nessuna modifica applicativa in questo documento.

---

## 1. Sintesi esecutiva

**L'esecuzione diagnostica RC5.2 e l'esecuzione applicativa RC5.1 condividono il medesimo eseguibile, i medesimi input, il medesimo grafo e i medesimi parametri `-t 25.0000 -frames:v 625 -r 25`. I risultati sono opposti: 625/25,00 s (PO approvato) contro 298/11,92 s (job in errore).**

È quindi **escluso** che la causa sia nel grafo, nel filtro overlay, nella versione di FFmpeg, negli input o nel comando in quanto tale. La causa sta nel **contesto di esecuzione** dell'applicazione. La causa radice **non è ancora univocamente dimostrata**: sono escluse le classi «binario», «grafo», «input», «timeout»; restano due meccanismi plausibili e discriminabili sul Mac (§7), entrambi coerenti con un MP4 valido e troncato con lo stesso sintomo su video e audio.

Conseguenza obbligata dal mandato (§2, «revisionare le ipotesi»): **la proposta §9 del documento 10 (`enable='between(t,S,E)'`) è ritirata** — la variante `10_mux_enable` produce 625/25,00 s identica alla `09_mux_originale`: l'incompatibilità FFmpeg↔overlay non è dimostrata e nessun filtro va modificato.

Il difetto RC5.1 **non è risolto** da questa diagnosi: ciò che è maturato è l'esclusione rigorosa delle cause e una **correzione circoscritta proposta e non applicata** (`12_PROPOSTA_PACCHETTO_CORRETTIVO_RC5.2.md`), da collaudare secondo `13_PROCEDURA_COLLAUDO_MAC_INTEL_RC5.2.md` solo dopo autorizzazione esplicita del PO.

---

## 1bis. Distinzione probatoria (integrativa, richiesta dalla validazione condizionata)

Questo documento **non dichiara dimostrata la causa radice**. Si distinguono rigorosamente tre livelli:

| classe | cosa contiene | stato |
|---|---|---|
| **Evidenze sperimentali** (misurate, riproducibili) | le 11 elaborazioni 625f della diagnostica; misura PyAV di clip/mix/preview; identità del binario (sha `430d60fb…`, «SHA storico corrispondente»); SHA sorgenti = fb7b710; timeout escluso (1000 ≫ 24,7); 9 impronte SHA protette OK prima/dopo; preview RC5.1 = MP4 **valido** 298f/11,92 s con A/V troncati allo stesso punto | fatti misurati, non opinioni |
| **Inferenze logiche** (derivate, non misurate direttamente) | la causa non risiede nel grafo/binario/input/timeout; il taglio è unico e coordinato A+V; `render_seconds=24,7` è il momento in cui il processo è terminato; con exit 0 l'errore è invisibile senza il conteggio finale (A-RC4-07 ha funzionato) | ragionamento su evidenze, da confermare |
| **Ipotesi residue** (non dimostrate, nessuna preferibile a priori) | **H-A** terminazione gentile anticipata del sottoprocesso (segnale/`q` via stdin); **H-B** lettura di input in transizione non atomica; **H-D** corsa concorrente sullo stesso output/percorso con `-y` | nessuna dichiarata dimostrata; discriminabili solo con le evidenze forensi (`15_FORENSE…`) o col collaudo del pacchetto |

**Conseguenza operativa:** nessun documento RC5.2 dichiara «causa dimostrata»; la correzione proposta è **defensiva per costruzione** (copre H-A/H-B/H-D senza toccare filtri o encoding); la discriminazione H-A/H-B/H-D è demandata all'acquisizione forense retrospettiva (`15_FORENSE_RETROSPETTIVA_MAC_INTEL.md`) e al collaudo del pacchetto, **non a nuove assunzioni**.

---

## 2. Le due esecuzioni a confronto (dati integrali)

| aspetto | **A · applicativa RC5.1** (2026-12-23T18:41:30+00:00, job_6f0ec873a9) | **B · diagnostica RC5.2** (2026-12-25, `grafo_definitivo_20261225-140518`) |
|---|---|---|
| Sorgente misurata | `…/copia/installazione/…/prj_62154ab84c/prj_62154ab84c_preview.mp4` | `KORA_AUDIT_RC52/grafo_definitivo_20261225-140518/tmp/09_mux_originale.mp4` |
| FFmpeg | `~/Library/Python/3.9/…/static_ffmpeg/bin/darwin/ffmpeg`, **8.0.1-tessus**, SHA-256 `430d60fb…290f` | stesso percorso, stessa versione, stesso SHA-256; log stampa esplicitamente «SHA storico corrispondente: True» e «ffmpeg version 8.0.1-tessus» |
| SHA sorgenti vs fb7b710 | (non verificato in RC5.1) | cinematic_editor `match True` · composizione `match True` · text_overlay `match True` |
| Argomenti (diff reale) | `-y -loglevel error … -profile:v high … -crf 19 … -colorspace bt709 -color_primaries bt709 -color_trc bt709 …` | `-nostdin -n -hide_banner -loglevel warning … (nessun profile) … -crf 23 … (nessun color tag) …` |
| Argomenti comuni | `-i`×13 (7 clip, audio_mix.wav, 5 PNG con `-framerate 25 -loop 1 -t`; 13 input, ordine identico) · `-filter_complex` **identico carattere per carattere** (concat→fps→vignette→5× overlay eof_action=pass:repeatlast=0→fade finale→format=yuv420p) · `-map [vfinal] -map 7:a -af loudnorm=I=-14:TP=-1.5:LRA=11 -c:a aac -b:a 192k -ar 48000 -ac 2 -t 25.0000 -frames:v 625 -r 25 -c:v libx264 -preset veryfast -crf 19/23 -pix_fmt yuv420p -movflags +faststart` |
| Output | scritto nella cartella del progetto duplicato | scritto in `$SESSA/diagnostica_rc52_grafo_…/tmp/` (isolato, non distruttivo) |
| Invocazione | via `run_ffmpeg()` (`media_tools.py:274-290`), `subprocess.run([ffmpeg, *args], capture_output=True, text=True, timeout=timeout, env=env)` — **nessun `stdin=`** (il figlio eredita la stdin del processo KORA); returncode ≠ 0 → `RuntimeError`; returncode = 0 → **stdout/stderr sepolti** | via `diagnostica.py` (script di audit dedicato), log completo su file (`RAPPORTO_GRAFO.log`), una elaborazione per stadio |
| timeout | `comando.timeout_sec = 1000` (coerente con `render_timeout_seconds(625)=max(600, round(625×1.6))=1000`) | nessun timeout di applicazione |
| Durata del muro dell'esecuzione | `comando.durata_sec = 24.7` s (work-clock reale: `cinematic_editor.py` L889, `render_seconds`) | non dichiarata, ma ogni stadio è `exit_code=0` e i 625 fotogrammi sono misurati |
| Esito misurato (PyAV) | finale: **298** frame (11,92 s, pts 0…11,88, audio 11,908 s), `frame_dichiarati=298` | **11/11** elaborazioni a **625** frame (pts 0…24,96, 25,00 s, audio 25,00 s, 1080×1920, 25 fps) |
| Controllo applicativo post-render | `A-RC4-07` (`cinematic_editor.py` L894-902 → `diagnosi_frame`) → `stadio=montaggio`, `coerente=false`, job in errore — **progettato per fermarsi, e si è fermato** | non applicabile (diagnostica standalone) |
| Protezioni | non registrate | **9 impronte SHA256 verificate prima e dopo** (DB, firma, MP4 duplicato, render_reale.json, render_graph.json, database_diagnostico.db, binario FFmpeg) — tutte `OK` |
| Disco | n/d | 94% usato, 18 Gi disponibili — **non** da escludere a priori, ma 25 s di output ~10 MB: non è una causa credibile per l'RC5.1 |
| Firma istituzionale | non udibile (troncata a 11,92 s; firma a 20,15…22,74 s) | **udibile** (PO approva) — `d7d6ebae…` intatta, mai rigenerata |

### 2.1 Diff integrale del comando (verbatim, calcolato sui due file)

```
A (render_graph.json · comando.argomenti)    B (09_mux_originale_comando.json)
-y                                            ffmpeg  (percorso implicito in A, esplicito in B)
                                             + -nostdin
                                             + -n
                                             + -hide_banner
-loglevel error                               -loglevel warning
  (identici tutti gli -i: 7 clip, audio_mix.wav, 5 PNG con -framerate 25 -loop 1 -t)
  (-filter_complex IDENTICO, carattere per carattere — concat,fps,vignette,5×overlay,fade,format)
  (-map [vfinal] -map 7:a -af loudnorm… -t 25.0000 -frames:v 625 -r 25 -movflags +faststart — identici)
-profile:v high                               (assente)
-crf 19                                       -crf 23
-colorspace bt709                              (assente)
-color_primaries bt709                         (assente)
-color_trc bt709                               (assente)
…/prj_62154ab84c_preview.mp4                   …/KORA_AUDIT_RC52/grafo_definitivo_20261225-140518/tmp/09_mux_originale.mp4
```

Nessuna delle differenze B↔A incide sul **numero di fotogrammi**: `-crf`, `-profile:v`, i tag colore e `-hide_banner` sono qualità/metadati; `-n` vs `-y` riguarda il sovrascrittura dell'output; `-nostdin`/`stdin=DEVNULL` riguarda la lettura interattiva di stdin; `-loglevel` riguarda la verbosità. **Eppure B produce 625 e A produce 298 con lo stesso grafo.** Il delta funzionale reale è quindi nel punto in cui A differisce da B **senza comparire nel comando**: l'invocazione e l'ambiente del processo.

---

## 3. Cosa è stato escluso, con prova

| ipotesi | esito | prova |
|---|---|---|
| **FFmpeg 8.0.1-tessus incompatibile con il grafo** | **ESCLUSA** | B misura 625/25,00 s con lo stesso binario (sha identico), su input reali, incluse varianti `10_mux_enable` e `11_mux_repeat` |
| **Filtro overlay / framesync / eof_action / repeatlast** | **ESCLUSA** | tutti e cinque gli stadi overlay producono 625; le varianti enable/repeat producono 625 identiche |
| **Grafo mal formato (PTS/TB/concat)** | **ESCLUSA** | 01_concat 625 (pts 0…24,96); verifica PyAV su ogni stadio |
| **Input difettosi (clip, PNG, audio)** | **ESCLUSA** RISOLUTIVA | le 7 clip decodificano ai fotogrammi attesi (75/75/100/75/100/75/125); audio_mix.wav 25,000 s; PNG letti con `-loop 1 -t`, stime byte coerenti; la preview difettosa misurata a 298/11,92 è un output, non un input |
| **Audio corto che propaga sul video** | **ESCLUSA** | nessun `-shortest` nel comando; il mix è 25,0 s e la firma è udibile in B |
| **Timeout applicativo (1000 s vs 24,7 s wall)** | **ESCLUSA** | `render_timeout_seconds(625) = 1000` = `comando.timeout_sec`; `render_seconds = 24,7` ≪ 1000; nessuna `TimeoutExpired` può essere scattata (il codice solleva `ValueError` solo in quel ramo) |
| **Baseline / sorgenti divergenti** | **ESCLUSA** | sha256 dei tre sorgenti `match fb7b710: True` sul Mac reale |
| **Baseline 3.7.5.2 alterata** | **ESCLUSA** | 9 impronte SHA verificate prima e dopo la diagnostica: tutte `OK` |

## 4. Cosa differisce davvero (e non è nel comando)

1. **`stdin` del processo ffmpeg.** `run_ffmpeg()` non passa `stdin=DEVNULL`: il figlio eredita la stdin del processo KORA. Se KORA è avviato da terminale, la stdin è un file/pipe; se avviato da GUI, può essere `/dev/null` o chiusa. Il comando **non contiene `-nostdin`**. B lo contiene. Un byte `q` (o EOF interpretati come comando) sulla stdin farebbe terminare ffmpeg **in modo pulito** (moov scritto, file valido), esattamente il profilo della preview difettosa.
   - Verifica locale preliminare (Linux, n9.0.2): con `</dev/null` (EOF immediato) l'encode giunge a termine normalmente; l'EOF da solo **non** tronca. Il meccanismo richiede un flusso con contenuti (es. 'q') o un comportamento specifico della build 8.0.1-tessus su stdin — **non dimostrabile da Linux**: serve l'evidenza del Mac (§7).
2. **stderr/stdout sepolti.** Con `-loglevel error` e `returncode=0`, `run_ffmpeg` non logga nulla: qualunque avviso di corto circuito negli input è andato perso. L'unico guardrail scattato è stato l'**A-RC4-07** (conteggio frame sul finale): ha fermato il job, come progettato — ma non può dire *perché*.
3. **Output dentro la cartella di lavoro del progetto.** A scrive `…/prj_62154ab84c/prj_62154ab84c_preview.mp4` con `-y`: se nello stesso istante un **altro processo** KORA scriveva lo stesso percorso (doppio montaggio, anteprima concorrente, rigenerazione + retry automatico), l'interazione «ultimo scrittore chiude» può produrre un MP4 **valido ma troncato** con lo stesso identico sintomo. KORA non ha un lock sul render (assente in `render_reel`).
4. **Cartella progetto in mutazione.** La RC5.1 rigenerava **tutte** le clip in questo collaudo (`cache_hit=false` su tutte le voci del grafo). Se il mux leggeva gli input mentre un'altra fase (o un'altra istanza) stava sostituendo qualcuna delle clip/PNG, concat vede un flusso primario più corto e il montaggio esce corto — in modo pulito. Il 2026-12-25 gli stessi file misurano ai valori attesi: lo stato è transitorio per definizione.
5. **Indice `-loglevel error` vs `warning`.** Non cambia la funzione; cambia la **osservabilità**: con `warning` si vede "Input #N shorter than expected" etc. A è cieca su questo fronte.
6. **`-prf`/`-crf`/tag colore**: qualità e metadati; nessun effetto sui fotogrammi.
7. **`-n` vs `-y`**: la diagnostica rifiutava di sovrascrivere; A sovrascrive sempre.

## 5. Il file difettoso a 298/11,92 s dice tre cose precise

1. **È un MP4 valido e finalato** (si decodifica, audio 11,908 s AAC, moov presente): ffmpeg **non** è stato terminato con SIGKILL né è morto per disco pieno — sarebbe illeggibile. Un'interruzione **gentile** (segnale SIGINT/SIGTERM gestito da ffmpeg, oppure comando `q` da stdin) **o** un EOF del flusso concat sono entrambi compatibili.
2. **Video e audio si interrompono allo stesso punto** (298 frame ↔ 11,92 s ↔ audio 11,908 s): un unico punto di taglio, non due difetti indipendenti.
3. **298 non è un numero di piano** (piano 625; proiezione: non coincide con nessuna somma parziale ovvia delle scene 75+75+100+75=325, +48 ignoti). Non è l'esito di un parametro: è un **punto qualsiasi** in cui l'encode si è fermato — la firma caratteristica di una terminazione anticipata esterna **oppure** della lettura di un input troncato in quell'istante.

E una quarta, operativa: **`frame_dichiarati=298`** e `diagnosi_frame.stadio=montaggio` con clip=625 — il sistema ha misurato correttamente che le clip erano a posto e il montaggio no. La strumentazione A-RC4-07 non è la cura; è la **rivelazione**. Ha fatto esattamente il suo mestiere.

---

## 6. Riferimenti ereditati invalidati — analisi individuale (13+10+2+1)

Il file `derivati.json` prodotto dalla diagnostica enumera **26** riferimenti assoluti nei blob del progetto duplicato. Classificazione individuale (nessuna riscrittura effettuata né proposta qui):

### 6.a Rif. «riferimento_sorgente» — 13 voci (progetto sorgente `prj_0614530f2c` dentro il duplicato)
| campo | destinazione | giudizio |
|---|---|---|
| `edit_plan_json.output_mp4` | `…/prj_0614530f2c/prj_0614530f2c_preview.mp4` | **ereditato obsoleto** per il duplicato; deve puntare all'output del duplicato o sparire; **non usare in scrittura** |
| `edit_plan_json.remotion_spec_path` | `…/prj_0614530f2c/remotion_composition.json` | idem |
| `edit_plan_json.screen_texts[0..4].png` + `.maschera` (10 voci) | `…/prj_0614530f2c/subtitles/piano/s{02,04,05,06,07}/elementi/*` | **ereditato obsoleto**: il duplicato possiede le proprie copie (`prj_62154ab84c/…`, usate dal render RC5.1 e da B); queste righe sono solo provenienza e vanno ri-derivate |
| `audio_plan_json.mix_verifica.percorso` | `…/prj_0614530f2c/audio_mix.wav` | idem: il mix di lavoro del duplicato esiste (`prj_62154ab84c/audio_mix.wav`, 25,0 s verificato) |

**Ipotesi di provenienza:** `rilocalizza_3753.py` riscrive per **prefix-match** su file e DB: i riferimenti a `prj_0614530f2c` sono la copia verbatim delle colonne del sorgente (mai sostituite perché la chiave di copia era l'intero percorso della **sessione di collaudo**, non il segmento `prj_0614530f2c`), oppure provenienti da campi JSON generati prima della copia e mai ri-derivati. **Non sono operativi per il render** (il comando RC5.1 usa solo percorsi del duplicato): sono igienici, non funzionali. Disposizione proposta (nel pacchetto, `12_PROPOSTA…`): ri-derivazione alla duplicazione con backup + riverifica; mai REPLACE cieco sui blob.

### 6.b Rif. «copia_installazione» — 10 voci (dentro la radice isolata della copia)
| campo | destinazione | giudizio |
|---|---|---|
| `edit_plan_json.testi_contrasto.stili[0..4].analisi.sorgente` (5) | `…/copia/installazione/kora_data/vault/originals/…MP4/PNG` | **legittimo come provenienza** (letture dall'archivio Vault della copia isolata): l'asset esiste, è leggibile, e referenzia materiale di analisi, non di render |
| `audio_plan_json.music.file_path` | `…/sound_library/next_to_you_joth_cc0.mp3` | idem (sola lettura, file interno alla copia) |
| `audio_plan_json.sfx_cues[0..2].file_path` (3) | `…/sound_library/sfx_vento_pergolato.wav` | idem |
| `audio_plan_json.firma.file_path` | `…/brand/sonic_signature/kora_sonic_signature.mp3` | **RISORSA CRITICA (firma)**: percorso dentro la copia di collaudo — ok per la copia, **mai** da riutilizzare fuori di essa senza nuovo contrassegno di identità; nessuna modifica |

**Non sono obsoleti per la copia; diventano fragili fuori di essa.** Disposizione: conservarli come provenienza; se si sposta l'installazione, vanno ri-derivati con la stessa procedura riverificata. **Non riscriverli a mano.**

### 6.c Rif. «esterno_o_storico» — 2 voci
| campo | destinazione | giudizio |
|---|---|---|
| `preferences_json.materiali_report.cartella_usata` | `/Users/rapace/Desktop/KORA_CAMPAGNA_VELA_2026/KORA_Teaser_02_materiali` | **storico/esterno**: provenienza di materiali, non referenziato da render, QC o export |
| `preferences_json.materiali_report.cartelle_consultate[0]` | idem | idem |

Disposizione: **registrare e escludere dalle operazioni**; non cancellare (provenienza del PO); non riscrivere.

### 6.d Rif. «progetto_duplicato» — 1 voce
`preferences_json.duplicazione.registro → …/prj_62154ab84c/derivati_invalidati.json` — la **contabilità della duplicazione stessa**: legittimo, interno al duplicato; è la prova che i 15 derivati invalidati sono stati tracciati.

### 6.e Conteggio di verifica
13 + 10 + 2 + 1 = 26 ✔ (`RAPPORTO_GRAFO.log` §10: `{riferimento_sorgente: 13, copia_installazione: 10, esterno_o_storico: 2, progetto_duplicato: 1}`).

**Nessuno dei 26 riferimenti è un input del comando di montaggio** (gli input del render sono `scene_cache/*`, `audio_mix.wav`, `subtitles/…/*.png` del duplicato, percorsi tutti interni). I derivati sono quindi **una anomalia di igiene da chiudere nel pacchetto** (§ P6 in `12_PROPOSTA…`), **non la causa del troncamento**.

---

## 7. Causa radice — stato delle conoscenze al 2026-12-25

**Dimostrato.** Tutto il §3. La diagnostica B riproduce il 100% degli stadi, inclusa la variante che il documento 10 proponeva: 10_mux_enable = 625; 11_mux_repeat = 625; 09_mux_originale = **625, udibile (PO)**.

**Non dimostrato — meccanismi residui (in ordine di probabilità):**

- **H-A — terminazione gentile anticipata del sottoprocesso ffmpeg applicativo.** Un segnale gestito da ffmpeg (SIGINT/SIGTERM o `q` via stdin ereditata) a ~24,7 s di muro arresta l'encode, ffmpeg finalizza il moov e scrive 298 frame: file **valido**, troncato a metà audio e video. `render_seconds=24.7` è, per costruzione del codice, il momento in cui il processo è terminato — e coincide con 298/0.483×. **Discrimina sul Mac:** `log show --predicate 'process == "ffmpeg"' --start "2026-12-23 18:30"`, crash reports, jetsam, KORA application log (`~/…/logs/`) per cancellazioni/timeout del job `job_6f0ec873a9`, timestamp di inizio/fine del processo.
- **H-B — lettura di input in transizione (non atomica) durante il mux.** La RC5.1 rigenerava tutte le clip nella stessa sessione; se il mux si avviava mentre gli input venivano sostituiti/rigenerati (stesso percorso, scrittura non tmp+rename), concat legge un flusso corto e il montaggio esce corto con exit 0. **Discrimina sul Mac:** `stat`/mtimes di `scene_cache/*.mp4` e `.meta.json` rispetto a `render_graph.quando` (18:41:30); ordine delle operazioni nel log macro1; eventuale scrittura su `.tmp`+rename nel codice KORA (da verificare); elenco dei processi `ffmpeg` figli vivi alle 18:41 nei log KORA.
- **H-D — corsa con processi concorrenti sullo stesso output** (doppia esecuzione del montaggio): due ffmpeg con `-y` sullo stesso `prj_62154ab84c_preview.mp4`; l'ultimo che chiude sovrascrive; il file finale può risultare valido ma troncato. **Discrimina sul Mac:** log KORA per esecuzioni multiple dello stesso job; `ps`/cronologia; conteggi di processi ffmpeg nel log.
- **H-E (residua, improbabile)** — fallback di decodifica su input MP4 con moov non ancora flushato a metà (clip scritte da un ffmpeg concorrente): stessa famiglia di H-B.

**Distinzione critica rispetto alla RC5.2 precedente:** H1 (incompatibilità FFmpeg) e la proposta §9 (`enable=between`) sono **escluse per misura diretta**; H3 (input con PTS anomali) è **esclusa** (misura PyAV su tutti gli input, pts 0-based, tb 1/25); H4 (audio corto) è **esclusa** (25,0 s).

**Dichiarazione di onestà (confermata):** nessuna delle ipotesi residue H-A/H-B/H-D è dimostrata; la causa radice **non** è dimostrata; questo rapporto enumera esclusioni misurate e ipotesi residue senza dichiarare vincitori. L'acquisizione forense (`15_FORENSE_RETROSPETTIVA_MAC_INTEL.md`) è l'unico passo che può ordinare le probabilità — e se i log storici non sono disponibili, la classe H resta NOT_TESTED e NON blocca la decisione del PO. Ciò che questo documento dimostra è che **il difetto non è nel prodotto e non è nel comando**: è nel **ciclo di vita del processo di render**. La correzione proposta (`12_PROPOSTA…`) è difensiva e copre tutte e tre le classi senza toccare i filtri.

---

## 8. A-RC52 — aggiornamento delle conclusioni dopo la diagnostica Mac

| voce | conclusione RC5.2 pre-Mac (doc. 10) | esito dopo diagnostica Mac 2026-12-25 |
|---|---|---|
| A-RC52-08 (framesync/overlay) | ipotesi H1 aperta | **chiusa: escluso** (misure dirette su 11/11 stadi) |
| A-RC52-09 (`comando.durata_sec`) | metadato, non funzione; coincidenza 20,4+4,3 | **confermato**: durata reale misurabile ora; resta metadato (da rinominare nel pacchetto) |
| A-RC52-10 (ffmpeg 8.0.1-tessus) | non verificabile da qui | **risolto**: percorso/versione/sha identici allo storico; nessun eseguibile diverso; `origine="venv"` resta un errore di classificazione della registrazione, non della selezione |
| A-RC52-11 (`-t/-frames/-r`) | presenti, non soluzioni | **confermato**: B usa esattamente gli stessi tappi e produce 625 |
| Causa troncamento | H1–H4 aperte | **H1/H3/H4 escluse; H-A/H-B/H-D residue da discriminare** (§7) |
| Proposta §9 (`enable=between`) | proposta circoscritta NON applicata | **RITIRATA** — nessuna modifica ai filtri (mandato §2) |
| Anomalia 07/08 (registro) | «misurabile, causa non attribuita» | «escluso: binario/grafo/input/timeout; meccanismo ambientato nel ciclo di vita del processo — discriminazione H-A/H-B/H-D richiesta sul Mac» |

## 9. Coerenza con il mandato (sezioni §4)

| punto §4 del mandato | esito |
|---|---|
| Confrontare integralmente comando storico vs diagnostico | ✔ §2 e diff §2.1 (tutte le differenze elencate; nulla omesso: −y, −loglevel, −profile:v, −crf, i tre tag colore, percorso di output, +nostdin, +n, +hide_banner) |
| Argomenti FFmpeg, ordine input, opzioni codifica | ✔ §2/§2.1 (ordine input identico; opzioni di codifica rinormalizzate) |
| Ambiente del processo e directory di lavoro | ✔ §2 (cwd/output path diversa); ambiente completo dell'app **non registrato** → da acquisire sul Mac (§7) |
| Gestione subprocess, stdout, stderr, return code | ✔ §4.1-2 (nessun DEVNULL; stderr sepolto a exit 0; run_ffmpeg media_tools.py:274-290) |
| Timeout, segnali, cancellazioni, terminazioni anticipate | ✔ §3 (timeout escluso con prova) e §7 H-A (segnali) |
| Concorrenza tra processi | ✔ §4.3-4 e §7 H-B/H-D (nessun lock KORA) |
| Disponibilità e stabilità dei file durante il render | ✔ §3 (input OK oggi) e §7 H-B (mutazioni non atomiche come meccanismo residuo) |
| Gestione dei file temporanei | ✔ la pipeline non usa tmp+rename per le clip (scrittura diretta su `scene_cache/`); `+faststart` scrive moov alla fine — coerente col sintomo |
| Cache e invalidazione derivati | ✔ §6 (13+10+2+1 analizzati individualmente; nessuna sostituzione indiscriminata) |
| Identità progetto/job | ✔ §1 (prj_62154ab84c / job_6f0ec873a9) |
| Persistenza stati e revisioni | ✔ il grafo e `diagnosi_frame` sono scritti anche in caso di FAIL (evidenza conservata) — meccanismo sano |
| Coerenza preview/montaggio/QC/export | ✔ A-RC4-07 ha collegato montaggio→QC fermando il job; la preview troncata **non è mai stata consegnata** — l'RC5.1 non poteva e non doveva produrre un PASS |

## 10. Limiti dichiarati

1. H-A/H-B/H-D non sono discriminati: servono le evidenze del Mac del 2026-12-23 (log, crash, mtimes). Anche se non reperibili, il pacchetto in `12_PROPOSTA…` li disinnesca tutti e tre.
2. Il pacchetto non è ancora validato né applicato: nessun PASS applicativo è maturato.
3. Le misure B sono di **una singola esecuzione** per stadio (deterministica ma singola).
4. Il video diagnostico approvato dal PO è `09_mux_originale.mp4` (Drive RC5.2); non è la produzione applicativa.
5. Nessun avanzamento ai moduli B, C, D; nessuna chiamata a provider; base 3.7.5.2 intatta; la firma non è stata e non sarà rigenerata.

## 11. Dichiarazione finale

Il difetto RC5.1 è **attribuito al ciclo di vita del processo di render applicativo**, non al grafo né al prodotto; la **causa tecnica specifica resta da confermare con le evidenze di processo del Mac** (§7). Il prossimo passo consentito è **solo** la proposta di pacchetto in `12_PROPOSTA_PACCHETTO_CORRETTIVO_RC5.2.md`, la sua collaudo secondo `13_PROCEDURA_COLLAUDO_MAC_INTEL_RC5.2.md` e, in caso di rollback, `14_ROLLBACK_VERIFICABILE_RC5.2.md` — **dopo autorizzazione esplicita del Product Owner**.
