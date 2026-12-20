# 01 — AUDIT DEL TAG/COMMIT E INVENTARIO DELLE FUNZIONI

**Fase**: analisi e progettazione preventiva · **Data**: 20 dicembre 2026
**Baseline analizzata**: tag `v3.7.5.2-mac-intel-baseline` → commit `c84ee02`
(fascicolo successivo `cb0d8a7`, letto in sola lettura; tag non spostato)
**Metodo**: lettura diretta del codice del tag. Ogni voce riporta file, funzione e
riga. Stato dichiarato con quattro etichette:

| Etichetta | Significato |
|---|---|
| **OPERATIVO** | funzione presente e usata dalla pipeline reale |
| **PARZIALE** | funzione presente ma con un pezzo mancante o non collegato |
| **NOMINALE** | il nome/l'etichetta esiste, l'effetto dichiarato non avviene |
| **ASSENTE** | non c'è |

---

## 1. Mappa dell'architettura reale

```
JSON reel_spec ──import──► preferences / storyboard (SQLite)
                                   │
                     ┌─────────────┼──────────────────────────┐
                     ▼             ▼                          ▼
            director.py      piano_composizione.py      render_state.py
            (orchestrazione)  (Piano Effettivo,          (impronte per nodo,
                               precedenze)                 "da rifare")
                     │
      ┌──────────────┼───────────────────────────────┬──────────────────┐
      ▼              ▼                               ▼                  ▼
 hyperframes_captions  text_overlay.py          cinematic_editor.py   mixer.py
 (PIL → PNG RGBA)      (filtri FFmpeg overlay)  (assemblaggio MP4)    (stem audio)
      │                      │                        │                  │
      └──────────► composizione.py ◄──────────────────┘                  │
                   (due percorsi di testo nello stesso modulo)            │
                                                                         ▼
                                              firma.py → signature_library.py
                                              (decisione)  (libreria, sintesi spenta)
```

**Fatto verificato**: esistono **due percorsi di disegno del testo** richiamati
dallo stesso modulo — `composizione.py:70` usa `hyperframes_captions`
(`build_caption_segments_for_scene`) e `composizione.py:115` / `:193` usano
`text_overlay` (`segmenti_testo`, `filtri_overlay`). È esattamente il rischio che
la roadmap chiama «doppio rendering di una scritta».

## 2. Inventario per area

### 2.1 Testi, tipografia e «HyperFrames»

| Elemento | File · funzione · riga | Stato | Nota |
|---|---|---|---|
| Motore caption con preset | `agents/hyperframes_captions.py` · `CAPTION_STYLES` r.23, `render_styled_caption_png` r.295 | **OPERATIVO** | render **PIL** (`ImageDraw`), `engine: "kora_native"` per ogni stile |
| Catalogo opzioni «Hyperframes» (Caption, Title Card, Grana, Vignetta, Cornice, Ritmo) | stesso file · `HYPERFRAMES_OPTIONS_CATALOG` r.445 | **OPERATIVO ma NOMINALE nel nome** | sono **preset nativi KORA**; nessun runtime HyperFrames esterno in esecuzione |
| Export workspace HTML/CSS/GSAP | stesso file · `export_hyperframes_workspace` r.75, invocato da `cinematic_editor.py:639` | **PARZIALE** | produce `project_dir/hyperframes_captions/` per una CLI esterna: **nessuna CLI verificata presente**, nessun test che il workspace sia renderizzabile |
| Filtri FFmpeg per overlay | stesso file · `build_hyperframes_vf_filters` r.655 | **OPERATIVO** | è questo che finisce davvero nel video |
| Secondo percorso overlay | `agents/text_overlay.py` · `segmenti_testo`, `filtri_overlay` (852 righe) | **OPERATIVO** | duplica la responsabilità del testo con il precedente |
| Preset editoriali + override | `agents/caption_designer.py` · `PRESETS`, `engine_style_for` r.90; applicato da `art_director.py:141` | **OPERATIVO** | terza sorgente di stile |
| Piano di composizione | `agents/piano_composizione.py` · r.73 `engine_style_for`, r.92 `"motore": "hyperframes_captions"` | **OPERATIVO** | dichiara un motore che nella pratica è PIL+FFmpeg |
| Stato tipografia / API | `agents/typography_studio.py` (`stato` r.132, 764 righe) · `POST /api/tipografia/{project_id}/testi` (`api/app.py:3177`) | **OPERATIVO** | aggiunge/salva testi e stili |
| Editor del contenuto nella GUI | `frontend/src/components/TypographyStudio.tsx` | **PARZIALE** | presenti controlli numerici, colore, preset, `override_testo`; **nessun campo di testo libero** collegato all'elemento → è il difetto B0 riferito dal Product Owner |
| Motion typography (reveal, per parola, keyframe) | — | **ASSENTE** | esistono segmenti e ritardi, non un vocabolario di animazioni |
| Libreria template | — | **ASSENTE** | i moduli citati sono stili, non template parametrizzati |
| Remotion | `cinematic_editor.py:736` scrive `remotion_composition.json`; `check_remotion_runtime` in health | **PARZIALE** | spec esportata; il render resta FFmpeg |

### 2.2 Montaggio video

| Elemento | File · funzione · riga | Stato | Nota |
|---|---|---|---|
| Assemblaggio 1080×1920 25fps H.264/AAC | `agents/cinematic_editor.py:522` | **OPERATIVO** | produce il master accettato |
| Anteprima + impronta | `cinematic_editor.py` · `_preview_scene_hash` r.840, `impronta_anteprima` r.861, `CinematicPreviewRenderer` r.893 | **OPERATIVO** | base per l'invalidazione |
| Transizioni | `cinematic_editor.py:1079`, `piano_composizione.py:392-394` | **NOMINALE** | «la transizione è registrata, non applicata» (commento nel codice) |
| xfade / crossfade | — | **ASSENTE** | nessun uso di `xfade` nel codice |
| Trim / velocità / freeze | — | **PARZIALE** | la durata è dichiarata nello storyboard; non esistono controlli IN/OUT né velocità |
| Fill/Fit/Blur 9:16 | — | **DA VERIFICARE** | nessun modulo dedicato trovato nell'audit rapido |
| Provenienza media (autenticità) | — | **ASSENTE** | nessun metadato di provenienza nel Vault |
| Qualità media dichiarata (risoluzione, upscale) | — | **PARZIALE** | `ffprobe` usato per misure; nessuna scheda pre-render |

### 2.3 Firma sonora (Modulo D)

| Elemento | File · funzione | Stato |
|---|---|---|
| Decisione unica a tre stati, origine, motivo | `agents/firma.py` · `decisione` r.231 | **OPERATIVO** |
| Risoluzione dell'asset per `firma_id` | `firma.py:272` trasporta l'id; l'asset resta `sonic_signature.asset_attuale()` | **NOMINALE** — si monta sempre l'istituzionale |
| Libreria firme, versioni, import | `agents/signature_library.py` | **PARZIALE** — struttura pronta, `SINTESI_ABILITATA=False` (r.39) |
| Sintesi | `signature_library.sintetizza` r.338 | **ASSENTE di proposito** — rifiuta sempre |
| Varianti + approvazione | `sonic_signature.approva_variante` r.204 | **OPERATIVO ma rischioso**: promuove la variante ad asset **ufficiale** |
| Mixer, posizione, volume, ducking | `firma.posizione_secondi` r.348, `mixer.imposta_firma` | **OPERATIVO** |
| Protezione istituzionale | SHA-256 verificato in `firma.py`, installer, strumenti | **OPERATIVO** |

### 2.4 Manutenzione e diagnostica (Modulo A)

| Elemento | File · funzione | Stato |
|---|---|---|
| `/api/health` | `api/app.py:698` | **OPERATIVO ma incompleto**: espone ffmpeg, ffprobe, remotion, schema, preset, caption_styles; **non** `sys.executable`, `sys.prefix`, `sys.base_prefix`, cwd (A.5) |
| Diagnosi firma/tipografia nell'installer | `aggiorna_kora_3.7.5.2.sh` sez. 9b, 15b | **PARZIALE** (A.1/A.2) |
| Generatore manifest | `tools/collaudo_3752/aggiorna_manifest.py` | **PARZIALE** (A.8): la versione **nel pacchetto** stampa `grep -v '^#' …`, non la regex `^[0-9a-f]{64}  `; non verifica che il manifest estratto contenga righe |
| Revisioni e impronte | `agents/render_state.py`, `revision_engine.py` | **OPERATIVO** |
| Associazione export ↔ revisione | `agents/export_manager.py` | **PARZIALE** (A.4): la revisione mostrata non coincide con quella congelata nell'export |

**Dimensioni**: 32 578 righe negli agenti Python, 57 file di test in `tests/kora_studio`.

## 3. Registro anomalie preesistenti (con gravità)

Codici originali conservati; gravità **B**=bloccante, **S**=serve un giro a mano, **C**=informativo. Nessuna è di classe B.

| # | Anomalia | Gravità | Piano di mitigazione (proposta) |
|---|---|---|---|
| A.1 | Diagnosi «prima» eseguita dal codice vecchio | S | eseguire la diagnosi con il codice del pacchetto in cartella temporanea, in sola lettura (v. `04`) |
| A.2 | Confronto prima/dopo incompleto | C | schema diagnostico con «campo non confrontabile» e causa dichiarata |
| A.3 | Falso positivo «da reimportare» con 0 testi senza stile | S | condizione `testi_senza_stile > 0`; altrimenti «tipografia a posto» |
| A.4 | Revisione video ≠ revisione dell'export | S | tre campi distinti: revisione corrente, di generazione, dell'export |
| A.5 | Interprete del backend da verificare | C | health espone `sys.executable/prefix/base_prefix`, cwd, versione |
| A.6 | Velocità brand 0,95 vs asset 0,88 | C | mostrare «dichiarato / effettivo»; mai ricampionare |
| A.7 | Pulsante «accendi» disabilitato con firma attiva per eredità | S | abilitare se `origine ≠ progetto` |
| A.8 | Comando di verifica errato nel manifest | C | generatore con regex corretta + rifiuto di manifest vuoto |
| B.1 | Progetti preesistenti ereditano la predefinita | non è difetto | mostrare i Reel ereditari; default validi solo per i nuovi (D6) |

## 4. Conflitti strutturali da risolvere prima di ogni sviluppo

1. **Triplice fonte del testo** (`hyperframes_captions`, `text_overlay`, `caption_designer`): serve un unico modello dell'elemento e un solo disegnatore per layer.
2. **`motore` dichiarato ≠ motore reale** (`"motore": "hyperframes_captions"` mentre il disegno è PIL): va reso un campo verificabile, non un'etichetta.
3. **`firma_id` trasportato ma non risolto**: la scelta dell'utente non ha effetto; prerequisito del Modulo D.
4. **`approva_variante` che promuove a ufficiale**: incompatibile con la protezione assoluta richiesta in D1.
5. **Transizioni registrate e non applicate**: etichetta senza effetto; da dichiarare in GUI finché non implementate.

## 5. Cosa questo audit **non** ha verificato

* il comportamento sul Mac reale (nessuna esecuzione: la fase è di sola analisi);
* la presenza effettiva di una CLI HyperFrames o di un runtime Remotion sulla macchina (in sandbox mancano ffprobe e Node);
* le misure delle sei clip (dichiarate nel documento, non rimisurate qui: richiedono ffprobe sulle fixture autorizzate);
* i valori di loudness/peak degli export diversi dal master accettato.
