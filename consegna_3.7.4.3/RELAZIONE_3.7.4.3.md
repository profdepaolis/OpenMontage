# Relazione — KORA Studio 3.7.4.3

**Base di partenza**: 3.7.4.2, commit `861a494`, tag `v3.7.4.2` (nessun'altra
versione è stata usata come sorgente).
**Oggetto**: la pipeline di produzione del Reel deve fare ciò che il pannello
dichiara. Sul progetto reale `prj_5a32d5e07a` (revisione 61, «Teaser 01 · Il
vento») non lo faceva.
**Stato**: codice corretto e verificato in sandbox. Il collaudo sul Mac
dell'utente **non è stato eseguito** e quindi non è dichiarato concluso.

---

## 1. Che cosa era rotto (misurato sull'archivio reale, non supposto)

L'archivio `KORA_AUDIT_3742_20261217-234921.zip` contiene il progetto, le scene,
il piano audio, l'anteprima, il Reel esportato e le schede di revisione. Da lì:

| # | Difetto | Prova nell'archivio |
|---|---|---|
| 1 | **La tipografia del pannello non arrivava al video** | `preferences.tipografia.scene` dichiarava 70/68/80/50 px su quattro scene; l'`edit_plan` con cui è stato montato il Reel usava `screen_texts.dimensione: 60.0` |
| 2 | **La cache non si invalidava quando doveva** | 7 scene su 7 con `cache_hit: true` e impronte ripetute dopo modifiche di testo e colore |
| 3 | **La firma sonora spariva con la narrazione spenta** | `audio_plan.firma: null` mentre `reel_spec.firma_vocale.abilitata: true`, `usa_asset_approvato: true`, `mixer.tracce.firma {volume 0.9, muto false}`; `voiceover_abilitato: false` |
| 4 | **Tracciabilità rotta** | ogni `*.revisione.json` aveva `revisione: null`, `impronta_progetto: null`, `versione_motore: "3.7.3"`; `preview.mp4` = `reel_final.mp4` = `storico/…revnd_20261217-233748.mp4` (sha `e5ff00bb…`), contro `…revnd_20261217-203117.mp4` (sha `35799027…`) |
| 5 | **Cues vuote senza spiegazione** | `*_cues.json = []`, `transcript` vuoto, `alignment: "none"`, e nessun documento che dicesse perché |

Le cause nel codice (a `861a494`) sono documentate in
[`DIAGNOSI_PROGETTO_REALE.md`](DIAGNOSI_PROGETTO_REALE.md).

---

## 2. Che cosa cambia

### 2.1 Un solo punto per le preferenze — `kora_studio/agents/preferenze.py` (nuovo)

`voce`, `firma`, `testi`, `risolvi`, `argc_render`, `impronta_testi`,
`scala_impianto`, `sorgenti_testo`. Ogni percorso di montaggio (pipeline,
anteprima, varianti «senza sottotitoli»/«senza musica») prende gli argomenti da
qui: prima il percorso JSON li passava e quello dell'interfaccia no, e lo stesso
progetto dava due video diversi. `risolvi()` restituisce anche i **conflitti**
risolti (es. firma chiesta con narrazione spenta) che finiscono nel log di
produzione e in `/render-state`.

### 2.2 Tipografia → FFmpeg

`director.run_production_pipeline`, `export_manager` e `render_preview` chiamano
il montaggio con `**argomenti_testi` (impianto, contrasto, rapporto minimo,
opzioni outro, sorgenti per la misura del contrasto). L'anteprima disegna i
testi editoriali **con lo stesso impianto**, riscalato a 540×960
(`preferenze.scala_impianto`): 70 px nel pannello → 35 px nell'anteprima, che è
la stessa proporzione del video finale.

Corretto anche un difetto trovato durante la verifica: la scena 7 del progetto
reale dichiarava `colore: "B59A62"` (oro KORA, senza `#`). Il motore non lo
riconosceva e ripiegava sull'avorio, in silenzio. Ora `typography.normalizza_colore_libero`
aggiunge il `#` quando la forma è inequivocabile e **scarta** una stringa che non
è un colore (non inventa tinte).

### 2.3 Cache: ognuna guarda ciò che contiene

* la chiave della **clip** (`_scene_cache_key`) non include più `screen_texts`:
  il testo non sta nella clip, quindi cambiarlo non deve rifare il grading;
* l'**anteprima** ha una sua impronta (`impronta_anteprima`) che include testi,
  impianto tipografico, opzioni outro, audio e fps: cambiare la tipografia
  invalida l'anteprima, non le clip.

### 2.4 Firma sonora indipendente dalla narrazione

`director.firma_per_piano()` decide con `preferenze.firma()` e riusa l'asset
approvato (`sonic_signature.risolvi_per_reel`, `verifica_integrity`): si monta
anche con `voiceover_abilitato: false`, con `chiamate_api: 0`. La firma entra nel
piano audio (`plan_audio(firma=…)`), nel mix e nel manifest del render con
`sha256`, `sha256_atteso`, `integrita`, `start_sec`, `volume`, `posizione`.

La firma ufficiale **non è stata rigenerata**: atteso
`d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`
(`kora_data/brand/sonic_signature/kora_sonic_signature.mp3`).

### 2.5 Tracciabilità

* la scheda di esportazione prende la revisione da `current_version` (il campo
  `project["revisione"]` non è mai stato scritto da nessuno), `versione_motore`
  da `kora_studio.__version__`, l'impronta dal manifest di render o la calcola;
* dichiara `esportato_il` (con fuso) **e** `esportato_il_utc`, `sha256`,
  `sorgente`, `impronta_video`, `revisione_nota` (chiarisce perché la scheda può
  indicare una revisione più bassa di quella corrente: l'esportazione stessa ne
  crea una successiva) e un blocco `sottotitoli` (`cues`, `fonte`, `nota`);
* le esportazioni precedenti finiscono in `storico/` con nome che contiene la
  revisione e la scheda annotata (`archivio`, `archiviato_il`);
* `render_state.scrivi` non dichiara più la `"3.7.3"` fissa: scrive la versione
  reale del motore;
* `/api/projects/{id}/revisioni` espone `impronta`, `impronta_attesa`,
  `mp4_sha256`, `stato`, `messaggio`; `/api/projects/{id}/render-state` espone
  `preferenze` (voce, firma, provenienza dei testi, override, conflitti).

### 2.6 Un difetto in più, trovato mentre si collaudava

Il pannello poteva mandare la chiave stabile della scena (`uid:…`) e il
salvataggio rispondeva `400 invalid literal for int()`: l'override di scena non
si poteva salvare. `typography_studio.chiave_di_scena` ora accetta la chiave
stabile così com'è e non fa più `int()` su una stringa non numerica.

### 2.7 File toccati

```
kora_studio/agents/preferenze.py        NUOVO  (unico punto preferenze → decisioni)
kora_studio/agents/cinematic_editor.py         cache, impronta_anteprima, testi in anteprima
kora_studio/agents/director.py                 firma_per_piano, argomenti_testi, manifest
kora_studio/agents/export_manager.py           varianti tipografate, scheda, archivio, sottotitoli
kora_studio/agents/production_json.py          versione, _sorgenti_testo → preferenze
kora_studio/agents/render_state.py             versione del motore nel manifest
kora_studio/agents/text_overlay.py             chiave_scena nel segmento
kora_studio/agents/typography.py               normalizza_colore_libero
kora_studio/agents/typography_studio.py        chiave stabile nel salvataggio
kora_studio/api/app.py                         storico/revisioni/render-state più leggibili
kora_studio/__init__.py                        versione 3.7.4.3
```

Nessuna riscrittura dell'editor, nessuna funzione rimossa. Il pannello
(interfaccia compilata) è quello della 3.7.4.2: le correzioni sono nel motore e
nel contratto degli endpoint.

---

## 3. Come è stato verificato

| Prova | Comando | Esito |
|---|---|---|
| Suite completa | `pytest tests/kora_studio` | **665 passati**, 5 falliti, 5 saltati (18 min 31 s) |
| I 5 fallimenti sono d'ambiente | — | 4 chiedono `ffprobe` (assente nella sandbox), 1 un provider locale (Ollama non in esecuzione): sono gli stessi 5 documentati nella 3.7.4.2 |
| Prova mirata (7 file) | `test_v3743_pipeline` + tipografia/audio/cache/testi/contrasto/reel | **105 passati** |
| Collaudo end-to-end dagli endpoint | `tools/audit_3743/collaudo_3743.py` | **13 controlli su 13**, 100 s |

Il collaudo end-to-end non chiama il regista direttamente: apre l'applicazione
FastAPI in processo e usa `POST /api/reel/importa`, `PUT /api/tipografia/{id}`,
`POST /api/projects/{id}/preview`, `POST /api/projects/{id}/produce`,
`GET /render-state`, `GET /revisioni`, `GET /api/projects/{id}` — le stesse rotte
del pannello. Dettagli e numeri in [`COLLAUDO_3.7.4.3.md`](COLLAUDO_3.7.4.3.md).

---

## 4. Che cosa vede l'utente

1. Nel Typography Studio cambia la dimensione della scena 3 a 70 px, preme
   **Anteprima**: il testo è più grande, subito.
2. Cambia ancora la tipografia e ripreme **Anteprima**: il video cambia. Se non
   cambia nulla, l'anteprima si riusa in pochi secondi.
3. Con la narrazione spenta e la firma richiesta, il Reel finisce con la firma
   KORA: `audio_plan.firma` non è più `null`, e la scheda dichiara il suo SHA-256.
4. Apre **Revisioni**: trova la revisione del video, l'impronta, e se il video è
   aggiornato o obsoleto rispetto alle impostazioni salvate.
5. Apre la cartella di esportazione: `<progetto>_reel_final.revisione.json` dice
   revisione, versione del motore, data locale e UTC, SHA-256 del video, e perché
   le cue (se vuote) sono vuote.

---

## 5. Installazione sul Mac (conservativa)

```bash
bash aggiorna_kora_3.7.4.3.sh --verifica          # non modifica nulla
bash aggiorna_kora_3.7.4.3.sh --applica           # backup automatico del codice
bash aggiorna_kora_3.7.4.3.sh --rollback "$HOME/KORA_backup_3.7.4.3_<data>"
```

Lo script verifica il `MANIFEST.sha256` del pacchetto, ferma il backend, salva il
codice precedente in `~/KORA_backup_3.7.4.3_<data>`, sostituisce `kora_studio/`
e i font del Marchio, riavvia, e poi esegue tre verifiche: preferenze, scheda di
esportazione, collaudo di avvio. **Non tocca** `kora_data/` (progetti, Vault,
database, firma sonora, impostazioni), `.env`, chiavi, Voice ID, Cartesia.

---

## 6. Limiti dichiarati

* **Il collaudo reale non è concluso.** Va rifatto sul Mac dell'utente, sul
  progetto `prj_5a32d5e07a`, con la sua firma ufficiale (SHA-256 `d7d6ebae…`).
  Nella sandbox la firma montata è un tono di prova generato con FFmpeg: il
  collaudo verifica che il motore lo **dichiari non integro**, non che sia la
  firma giusta.
* **Nessuna chiamata Cartesia** è stata fatta: zero sintesi, zero spesa.
* L'archivio reale non è stato modificato: il collaudo lavora su una
  ricostruzione fedele (scene, testi, override, firma, voce spenta) in una
  cartella temporanea.
* I video prodotti in sandbox sono a 1080×1920 ma con materiali sintetici
  (immagini piatte): servono a misurare la pipeline, non l'estetica.
* Restano i 5 fallimenti d'ambiente noti della suite (`ffprobe`, Ollama): sul Mac
  `ffprobe` c'è, quindi lì la qualificazione va rifatta.
* `project_timeline.json` non è prodotto dal motore in questa versione: quando
  manca, la scheda lo dice (`sottotitoli.cues: null` + nota) invece di lasciare
  un file vuoto senza spiegazione.
