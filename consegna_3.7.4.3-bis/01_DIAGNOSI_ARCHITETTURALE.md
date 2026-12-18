# 01 · Diagnosi architetturale — stato del progetto e motori di composizione

**Versione analizzata**: 3.7.4.3 (commit `06f86e2`, tag `v3.7.4.3`)
**Progetto di riferimento**: `prj_5a32d5e07a`, revisione 61 (estratto fedele in `tests/kora_studio/fixtures/prj_5a32d5e07a_estratto.json`), difetto osservato dall'utente alla revisione 65
**Natura di questo documento**: sola diagnosi. Nessuna patch al motore, nessun installer, nessuna installazione sul Mac. In attesa della validazione di ChatGPT.

---

## 1. Il difetto, riprodotto (non dedotto)

Il mandato riferisce «la 3.7.4.3 applica la tipografia ma sovrappone i nuovi testi a quelli precedenti: doppie scritte nelle scene 3, 5, 6».

È stato riprodotto **dentro la sandbox**, senza toccare il progetto reale, rieseguendo il collaudo della 3.7.4.3 (`tools/audit_3743/collaudo_3743.py`) che ricostruisce il progetto dall'estratto fedele della revisione 61. Risultato: **il collaudo passa 13/13** e, negli stessi fotogrammi che dichiara corretti, le scene 3, 5 e 6 contengono **due scritte**.

Prova visiva: `evidenze/fotogrammi/anteprima_scena3_6s.png` (fotogramma a 6,0 s dell'anteprima prodotta dal collaudo):

```
.--------------------------------------------------.
|                                                  |
|            Qualcosa sta                          |   <- testo editoriale
|            cambiando.                            |      (screen_texts[0], 35 px, "top", #F7F3EA)
|                                                  |
|                                                  |
|                                                  |
|  QUALCOSA STA CAMBIANDO.                         |   <- titolo legacy (title_text)
|                                                  |      28 px, maiuscolo spaziato, (226,208,168),
'--------------------------------------------------'      y = 60% dell'altezza, fuori safe area
```

Misure oggettive (`evidenze/misure_anteprima.json`, `evidenze/misure_finale.json`):

| istante | scena | anteprima: pixel «titolo legacy» | finale MP4: pixel «titolo legacy» | testo Studio |
|---|---|---|---|---|
| 6,0 s | 3 | **364 px** (banda y 0,611–0,631) | **0 px** | 2 bande a y 0,141–0,232 |
| 12,0 s | 5 | **286 px** (y 0,611–0,631) | **0 px** | 1 banda a y 0,761–0,779 |
| 17,0 s | 6 | **169 px** (y 0,611–0,631) | **0 px** | 1 banda a y 0,744–0,772 |
| 21,5 s | 7 (outro) | 0 px | 0 px | 1 banda a y 0,808–0,828 (oro `#B59A62`) |

Due conclusioni, entrambe misurate:

1. **L'anteprima disegna due volte lo stesso contenuto** nelle scene 3, 5, 6 — esattamente le tre scene che l'utente ha indicato.
2. **Il finale MP4 non disegna affatto il titolo legacy**: l'anteprima e l'MP4 non compongono lo stesso piano. È la violazione diretta del punto 4 del mandato («stessa composizione, differenze solo di risoluzione»).

Il difetto è deterministico e locale: non dipende dal Mac, dal font di sistema, dal codec o dai materiali.

---

## 2. Perché accade: tre rappresentazioni dello stesso testo

Una scena di `StoryboardScene` ha **tre campi di testo** che possono contenere la stessa frase, più lo stile:

| campo | nato per | chi lo disegna oggi |
|---|---|---|
| `title_text` | titolo grafico interno (pre-3.7.0) | **solo l'anteprima** (`cinematic_editor._render_subtitle_overlay_png`) |
| `subtitle_text` | sottotitoli/parlato | **solo la produzione** (`hyperframes_captions.build_caption_segments_for_scene`) |
| `screen_texts[]` | testi editoriali (3.7.0) con stile, tempi, ruolo | anteprima **e** produzione (`text_overlay.segmenti_testo`) |
| `caption_style`, `caption_overrides` | stile dei sottotitoli | produzione (e, per una parte, l'anteprima) |

L'importazione scrive **lo stesso testo in due campi**:

```python
# kora_studio/reel_spec.py:828-853  (costruisci_scene)
testi = scena.get("testi_schermo") or []
...
subtitle_text=scena["subtitle_text"],                      # riga 841
...
title_text=testi[0]["testo"] if testi else None,           # riga 848  <-- copia
...
screen_texts=testi,                                        # riga 853  <-- originale
```

Nella revisione 61 questo produce, per le scene 3, 5, 6 e 7, `title_text == screen_texts[0].testo` (verificato: `evidenze/misure_stato_3743bis.json`, sezione `A_doppioni`, `A_conteggio_scene_con_doppione: 3`). La scena 7 è l'outro: il ramo legacy la salta (`cinematic_editor.py:1110`), quindi i doppioni visibili sono **tre** — 3, 5, 6.

Poi ogni percorso disegna un sottoinsieme diverso:

```python
# ANTEPRIMA — kora_studio/agents/cinematic_editor.py:1098-1139
for scene in scenes:
    if scene.is_outro:
        continue                                    # 1110
    if not scene.subtitle_text.strip() and not (scene.title_text or "").strip():
        continue                                    # 1112-1113
    preset_style = engine_style_for(scene.caption_style) or "serif_ivory"
    if preset_style == "none":
        continue
    png = subs_dir / f"sub_{scene.scene_number:02d}_{_preview_scene_hash(scene)}.png"
    self.editor._render_subtitle_overlay_png(
        scene.subtitle_text, png,                   # spesso ""
        ..., title=scene.title_text or "",          # 1126  <-- qui il titolo legacy
    )
    ... overlay=0:0 ...                             # 1134-1137  nessun fade, nessun safe area

# ...e subito dopo, lo STESSO contenuto come testo editoriale
# kora_studio/agents/cinematic_editor.py:1141-1180
testi_segmenti = text_overlay.segmenti_testo(scenes, ..., tipografia=...)
```

```python
# PRODUZIONE — kora_studio/agents/cinematic_editor.py:620-664
if include_subtitles:
    segs = build_caption_segments_for_scene(scene=sc, ...)   # legge SOLO subtitle_text
# e poi
# kora_studio/agents/cinematic_editor.py:666-720
if screen_texts and any(getattr(sc, "screen_texts", None) for sc in scenes):
    testi_segmenti = text_overlay.segmenti_testo(scenes, ..., tipografia=tipografia)
```

`build_caption_segments_for_scene` (`hyperframes_captions.py:214-230`) esce subito se `subtitle_text` è vuoto o la scena è outro: nella revisione 61 i sottotitoli sono tutti `""`, quindi la produzione disegna **solo** `screen_texts`. L'anteprima, invece, sul vuoto dei sottotitoli ripiega sul titolo legacy. Da qui la doppia scritta nell'anteprima e la divergenza con l'MP4.

**Il vecchio renderer dei titoli è un motore di testo separato**, non una variante dello Studio:

```python
# kora_studio/agents/cinematic_editor.py:250-280
def _render_subtitle_overlay_png(self, text, out_png, style="serif_ivory",
                                 width=..., height=..., title=""):
    ...
    if title:
        tfont = _load_font(max(24, int(width * 0.052)))     # 268  dimensione fissa
        tspaced = " ".join(title.upper()[:40])              # 269  maiuscolo + spaziatura
        tx = (width - tw) // 2                              # 272  può andare < 0
        ty = int(height * 0.60)                             # 273  y fissa
        tdraw.text((tx, ty), tspaced, fill=(226, 208, 168, 255), font=tfont)  # 275
```

Nessun rapporto con `preferenze.tipografia`: dimensione, posizione, colore, animazione e safe area sono costanti in codice. È la ragione per cui il difetto non si è chiuso con la 3.7.4.3: quella release ha portato l'impianto tipografico nel render (e c'è), ma il vecchio ramo continua a disegnare sopra.

---

## 3. Mappa completa dei percorsi (chi chiama chi)

```
             import JSON (kora-reel/1|2)
                     |
        reel_spec.normalizza -> costruisci_scene  (screen_texts + title_text copiato + subtitle_text)
                     |
        DB projects.storyboard_json  <— unica persistenza delle scene
             |                    |
             |                    +--> project_versions (fotografia a ogni scrittura: _persist_scenes -> save_project_snapshot)
             |
   preferences_json (reel_spec originale, tipografia, mixer, voce_diretta, interruttori)

  ANTEPRIMA                                            PRODUZIONE
  director.render_preview (director.py:2489-2502)      A) interfaccia: /produce -> run_production_pipeline
   -> argomenti_testi = preferenze.argc_render              (director.py:2053-2072, argomenti_testi)
   -> CinematicPreviewRenderer.render                      B) da JSON: /api/reel/{id}/produzione
        - clip di scena                                     -> production_json.produci_da_json
        - ramo legacy (title_text)      <-- UNO                (production_json.py:533)
        - testi editoriali (screen_texts)                   C) esportazioni: export_manager (argc_render)
                                                             D) varianti pulite: export_manager (argc_render)
  Tutti e tre finiscono in cinematic_editor.render_reel (A/B/C/D), ma con argomenti diversi.
```

**I due percorsi di produzione non passano gli stessi parametri.** Misurato (`misure_stato_3743bis.json`, `C_argomenti_montaggio`):

| parametro | percorso interfaccia (`director.argomenti_testi` → `preferenze.argc_render`) | percorso JSON (`production_json.py:726-746`) |
|---|---|---|
| `contrasto_auto` | `False` (vince lo Studio, `tipografia.globale.contrasto.automatico: false`) | `True` (da `reel_spec.testi_contrasto.automatico: true`) |
| `rapporto_contrasto_minimo` | 4,5 (Studio) | 4,5 (reel_spec) |
| `tipografia` | `leggi_impianto(preferences)` + `sorgenti_testo` | `leggi_impianto(preferences)`, nessun `argc_render` |
| `opzioni_outro` | da `preferenze.testi()` | da `_opzioni_outro(reel_spec, proj)` |

`i_due_percorsi_coincidono: false`. Nel progetto reale, con narrazione spenta e contrasto manuale, il percorso JSON riaccende il contrasto automatico: è il punto 3 del mandato («le modifiche salvate devono prevalere anche per `false`»).

---

## 4. Audit dei quindici punti richiesti

Legenda severità: **A** = causa diretta del difetto; **B** = divergenza tra percorsi (anteprima ≠ MP4); **C** = precedenza/cache/tracciabilità; **D** = strumenti di collaudo.

### 4.1 Importazione
- `reel_spec.py:817-861` `costruisci_scene`: **doppia scrittura** (841/848/853). **A**
- `reel_spec.py:848` usa `testi[0]` come titolo *anche quando è già un testo editoriale con ruolo proprio*; nessuna nozione di «elemento intenzionale». **A**
- `reel_spec.py` non conserva l'identità dell'elemento (nessun `elem_uid`): gli elementi si riconoscono per indice posizionale. **C**
- `production_json.py:234-280` `_componi_timeline` (già corretto in 3.7.3): intro/outro entrano solo se non ci sono già nella timeline. Buono: modello da estendere ai testi.

### 4.2 Persistenza
- `director.py:2301-2311` `_persist_scenes`: scrive `storyboard_json` **e** crea una fotografia (`save_project_snapshot`). Nessun campo di versione per il formato dei testi dentro la scena. **C**
- `db/models.py` `StoryboardScene`: `title_text`, `subtitle_text`, `screen_texts`, `caption_style`, `caption_overrides`, `locks` convivono come campi indipendenti, senza regola di mutua esclusione. **A**
- `preferences.reel_spec` resta **la sorgente originale** dentro `preferences_json` e viene riletta a ogni render (12 letture dirette, §4.12). **A/C**

### 4.3 Storyboard
- `director._project_scenes` ricostruisce le scene da `storyboard` (o dal DB) e `ensure_scene_uids` assegna gli uid: l'identità stabile **esiste già** per la scena, non per il testo. **C**
- `scene_editor.apply_patch` (`scene_editor.py:180-315`) non ha nessun ramo per `title_text`: il titolo legacy è modificabile solo dal pannello Caption (`caption_designer.set_title_text`). **A**
- `scene_editor.py:224-232`: modificando `spoken_text` si **scrive anche `subtitle_text`** («single source of truth: sottotitoli derivati dal testo ufficiale»). Effetto: una modifica alla narrazione crea sottotitoli che poi si sommano ai testi editoriali; uno svuotamento intenzionale dei sottotitoli viene riscritto. **A**

### 4.4 Typography Studio
- `typography_studio.aggiorna_testi` (`typography_studio.py:330-378`): aggiunge/modifica/**elimina** solo dentro `screen_texts`; non tocca `title_text`, che resta e viene ridisegnato dall'anteprima. **A**
- `typography_studio.salva` (`194-256`): fonde i livelli con `normalizza_stile(payload, corrente)`; il pannello manda **solo le chiavi modificate** (`frontend/src/components/TypographyStudio.tsx:317-330`), quindi cambiare posizione o dimensione **non** riscrive il contrasto. Buono — ma vale solo finché il livello di contrasto resta nel giro (vedi §4.5).
- `typography.risolvi` (`typography.py:665-737`) ordine attuale: ruolo → JSON del testo → **globale** → scena → elemento. Nel progetto reale `globale` è un dizionario completo (famiglia, 60 px, `#F7F3EA`, `bottom`, contrasto manuale), quindi **lo stile importato dal JSON viene sempre sovrascritto dal globale**: il JSON non «inizializza», viene azzerato. **C**

### 4.5 Contrasto e precedenze
- `preferenze.testi` (`preferenze.py:149-190`) dichiara `da = "tipografia.globale.contrasto"`, ma chiama `normalizza_contrasto(richiesta=reel_spec.testi_contrasto, base=globale.contrasto)`: la richiesta è applicata **dopo** la base (`typography.py:357-378`). Quindi `reel_spec` vince su `ombra`, `gradiente`, `sfondo`, `rapporto_minimo`. Solo `automatico`/`colore` sono protetti da una guardia (`typography.py:369-377`). **A — misurato**: lo Studio spegne l'ombra e porta la soglia a 7, il risultato effettivo è ombra accesa e soglia 4,5 con `da` che dichiara «tipografia» (`misure_stato_3743bis.json`, `B_scelta_studio_contro_reel_spec`).
- `text_overlay._richiesta_contrasto` (`text_overlay.py:396-415`) fonde stile e testo con `setdefault`: se lo stile risolto non porta `contrasto` (progetto che non ha mai salvato il contrasto), l'`automatico` passato dal chiamante decide — e i due percorsi passano valori diversi (§3). **B**
- `text_overlay.py:651-659`: nell'outro una posizione `center`/`top` viene **forzata** a `bottom`; dichiarata, ma sovrascrive una scelta esplicita. **C**

### 4.6 Titoli legacy
- `caption_designer.set_title_text` (`caption_designer.py:270-290`): scrive `title_text`, rifiuta l'outro, non tocca `screen_texts`. Nessuna migrazione, nessun avviso di doppione. **A**
- `cinematic_editor._render_subtitle_overlay_png` (`250-321`): motore di testo parallelo (dimensione 5,2% della larghezza, `y=60%`, tinta fissa, maiuscolo spaziato, nessun fade, nessuna safe area — nel fotogramma della scena 3 il titolo **esce dal bordo sinistro**). **A**
- `_scene_cache_key` include `title_text` (`121-170`, riga 136) *contro* il commento delle righe 142-148 che dice che i testi non entrano nella chiave: modificare il titolo rifà il grading di tutte le clip. **C**

### 4.7 Sottotitoli
- `hyperframes_captions.build_caption_segments_for_scene` (`214-230`): solo `subtitle_text`, salta outro e vuoti; `caption_style` di scena via `engine_style_for`. Coerente con sé stesso, ma è **l'altro** motore di testo. **B**
- `hyperframes_captions.py:132-134` (workspace HTML) usa anch'esso `subtitle_text`: il materiale Hyperframes esportato non contiene i testi editoriali.
- `audio_timeline.py:1195-1215`: i cue dei sottotitoli (karaoke) nascono da `subtitle_text`; coerente.
- `director.py:989-1000`: la sincronizzazione da trascrizione riscrive `subtitle_text` solo se «fedele» (buona guardia), ma è **un terzo scrittore** dello stesso campo.

### 4.8 Animazioni
- `text_overlay.filtri_overlay` (`803-835`): fade in/out con `alpha=1`, `DISSOLVENZA`; `slide_up/down` con 60 px.
- Il ramo legacy non ha animazione: il titolo compare e sparisce in blocco (`overlay` senza `fade`), quindi **un titolo non può avere fade** in anteprima. **B**

### 4.9 Durate e transizioni
- Durate: `duration_frames` per scena; `reel_spec.durata_secondi` usato solo come avviso di preflight (`production_json.py:342-350`). Corretto («il JSON inizializza, non impone»).
- Testi: `inizio`/`fine` da `screen_texts` (`text_overlay.py:661-666`), ma `fine` cade sul default della scena se vale `0` (`float(testo.get("fine") or scena.duration_sec)`). **C**
- Transizioni: campo di scena, nessuna interferenza del `reel_spec`. Nessun difetto rilevato.

### 4.10 Intro/outro
- `render_state.opzioni_outro` (`71-92`): `float(dichiarati.get("dissolvenza_finale_sec") or reel_spec.get(...) or 0.5)` → **uno `0` esplicito diventa 0,5**. Misurato: `D_dissolvenza_finale` (chiesto 0, ottenuto 0,5). **C (punto 3 del mandato)**
- `render_logo_outro_frame` (`172-245`): payoff e footer spenti per default (3.7.3 C6). Corretto.
- `cinematic_editor.py:366-372`: il payoff è **inciso nella clip** dell'outro; la clip dipende da `opzioni_outro` tramite la chiave di cache (righe 149-161). Coerente ma fragile: lo stesso testo può vivere nella clip **e** nei testi editoriali.

### 4.11 Voice Director e Mixer
- `production_json._voce_del_progetto` (`57-62`): `reel_spec.voce` **prevale** su `project.voice_id`; una scelta successiva nel progetto non ha effetto. **C**
- `mixer._piano_progetto` (`247-290`) legge `reel_spec.get("firma")` (riga 256) mentre il render legge `reel_spec.firma_vocale` (`preferenze.py:122`): nel progetto reale il pannello dice «firma non richiesta» e il render la monta. **C — misurato** (`E_firma.divergenza: true`).
- `mixer._piano_progetto` (riga 277) forza `include_music=True`: un progetto con `senza_audio` viene mostrato con la musica nel pannello. **C**
- `mixer.applica_al_piano` (`177-243`) è applicato **dopo** il piano costruito dai `reel_spec` in `production_json.py:704-712`: il mixer salvato vince. Corretto.
- Firma sonora: `preferenze.firma` + `director.firma_per_piano` la rendono indipendente dalla voce e riusano l'asset approvato (0 chiamate). Verificato in 3.7.4.3 e confermato qui.

### 4.12 Cache
- `impronta_testi` (`preferenze.py:298-340`) considera **solo** `screen_texts`: cambiare `title_text` o `subtitle_text` **non** invalida l'impronta dei testi, mentre cambiare `title_text` invalida la chiave della **clip** (che non contiene testo). Le due regole sono invertite. **C — misurato** (`F_cache`).
- `_preview_scene_hash` (`868-890`) include `subtitle` e `title_text`: cache dell'anteprima corretta ma sovra-invalidata.
- I PNG dei testi hanno nome fisso `text_s{scena}_{indice}.png` (`text_overlay.py:667-668`): due run con stili diversi si sovrascrivono lo stesso file (nessun effetto finché il video si rigenera, ma rende non ripetibili le verifiche sui livelli).

### 4.13 Anteprima
- `render()` (`965-981`) riceve `tipografia`, `contrasto_auto`, `opzioni_outro`, `sorgenti_testo`; chiamata principale corretta (`director.py:2489-2502`).
- **Seconda chiamata scorretta**: `director.py:2618-2630` (`revise_scene_preview`) richiama `render()` **senza** `argomenti_testi`: dopo una revisione conversazionale l'anteprima usa i default (`tipografia={}`, `contrasto_auto=True`), quindi cambia tipografia e contrasto rispetto al pannello. **B**
- Il ramo legacy (§4.6) è attivo con qualunque `caption_style` diverso da `none`, compreso `serif_ivory` del progetto reale. **A**

### 4.14 Produzione
- `render_reel` è l'unico motore di montaggio (chiamato da `director.py:2072`, `production_json.py:725`, `export_manager.py:296/320`). Buono.
- Ma i parametri dei testi arrivano da tre punti diversi (§3) e il percorso JSON non usa `preferenze`. **B**
- `include_subtitles` ha default `False` nella rotta da JSON (`api/app.py:1190`) e `True` nella pipeline dell'interfaccia: lo stesso progetto produce video diversi secondo la porta d'ingresso. **B**

### 4.15 Esportazione
- `export_manager.py:288-296` usa `preferenze.argc_render`: le varianti «pulite» hanno la stessa tipografia del master. Corretto.
- `_dichiara_revisione` (`export_manager.py:523+`) scrive revisione, SHA del video e del manifest. Corretto.
- Il manifest di render (`render_state.scrivi`) dichiara tipografia e testi **decisi**, non quelli effettivamente disegnati: nella riproduzione il manifest elenca 4 testi con colore `#B59A62` per la scena 7 e i pixel sono coerenti, ma nulla nel manifest dice *quanti* motori hanno disegnato — il doppione è invisibile al manifest. **D**

---

## 5. Quante fonti di verità esistono oggi

Nove, per le sole grandezze che finiscono nei pixel:

1. `storyboard_json` (scena: `title_text`)
2. `storyboard_json` (scena: `subtitle_text`)
3. `storyboard_json` (scena: `screen_texts[]`)
4. `storyboard_json` (scena: `caption_style`, `caption_overrides`)
5. `preferences.tipografia` (globale/scena/elemento)
6. `preferences.reel_spec.testi_contrasto` (contrasto richiesto all'import)
7. `preferences.reel_spec.testi_outro` / `dissolvenza_finale_sec`
8. `preferences.hyperframes` (`caption_style`, `title_card_intro`, filtri)
9. il preset di montaggio (`PRESET_DEFINITIONS[...]["subtitle_style"]`, `cinematic_editor.py:56-92`)

Chi le legge dipende dal percorso: `render` ne legge 1,2,3,5,7; `render_reel` ne legge 2,3,4,5,6,7,8; `production_json` ne aggiunge 6 in proprio; `export_manager` usa `argc_render`. Nessuna funzione risponde alla domanda «**che cosa** disegna questo progetto, **ora**?».

---

## 6. Diagnosi in una riga

Il difetto non è di layout: è **la mancanza di un piano effettivo di composizione**.
Il JSON scrive lo stesso testo in due campi (`title_text` e `screen_texts`), ogni percorso ne disegna un sottoinsieme diverso, nessun scrittore mantiene i campi coerenti, e le precedenze sono stabilite da `update()` in ordine di chiamata — così il vecchio non viene mai sostituito dal nuovo, ma semplicemente affiancato.

Le cinque cause che producono il difetto osservato sono in `03_ELENCO_CAUSE.md` (C1, C2, C3, C4, C5). La struttura di correzione proposta — unica fonte risolta, precedenza per presenza, identità stabile dell'elemento — è in `02_SCHEMA_FONTI_E_PRECEDENZE.md`; la migrazione non distruttiva in `04`; le misure di accettazione in `05`.
