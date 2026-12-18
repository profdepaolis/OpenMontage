# 03 · Elenco delle cause, con riferimenti al codice

Ogni voce: **che cosa succede**, **dove** (`file:riga`, versione 3.7.4.3 / commit `06f86e2`), **come si osserva**, **severità**.
Severità: **A** causa diretta del difetto · **B** divergenza tra percorsi (anteprima ≠ MP4) · **C** precedenza, cache, tracciabilità · **D** strumenti di collaudo.

Le cause contrassegnate **[misurato]** hanno una prova numerica in `evidenze/` prodotta in questa sessione.

---

## A — Cause del difetto «doppie scritte»

### C1 · L'importazione scrive lo stesso testo in due campi — **A**
`kora_studio/reel_spec.py:828-853`

```python
testi = scena.get("testi_schermo") or []
subtitle_text=scena["subtitle_text"],              # 841
title_text=testi[0]["testo"] if testi else None,   # 848   copia del primo testo editoriale
screen_texts=testi,                                # 853   originale
```

Il titolo legacy non è un dato del JSON: è **derivato** dal primo testo a schermo. Nessun JSON della revisione 61 contiene `title_text`; lo produce KORA.
**Osservazione**: `A_doppioni` → scene 3, 5, 6, 7 con `title_text == screen_texts[0].testo`; **3** scene visibili (la 7 è outro). **[misurato]**

### C2 · L'anteprima ha un ramo che disegna il titolo con un motore parallelo — **A**
`cinematic_editor.py:1109-1139` (selezione) e `cinematic_editor.py:250-321` (disegno)

```python
if scene.is_outro: continue                                   # 1110
if not scene.subtitle_text.strip() and not (scene.title_text or "").strip(): continue   # 1112
preset_style = engine_style_for(scene.caption_style) or "serif_ivory"                   # 1116
if preset_style == "none": continue                            # 1118
self.editor._render_subtitle_overlay_png(scene.subtitle_text, png,
    style=..., width=540, height=960, title=scene.title_text or "")                      # 1120-1128
... overlay=0:0 ...                                            # 1134-1137
```

Il disegno è in `_render_subtitle_overlay_png`: font al 5,2% della larghezza (268), maiuscolo spaziato (269), `y = 60%` (273), tinta fissa `(226,208,168)` (275), **nessun fade**, **nessuna safe area** (nel fotogramma della scena 3 il titolo esce dal bordo sinistro: `tx` negativo).
Poco dopo, righe 1141-1180, lo stesso contenuto viene disegnato come testo editoriale.
**Osservazione**: `evidenze/fotogrammi/anteprima_scena3_6s.png`; 364/286/169 px di tinta legacy nelle scene 3/5/6 dell'anteprima. **[misurato]**

### C3 · La produzione non conosce i titoli legacy — **A/B**
`cinematic_editor.py:620-664` + `hyperframes_captions.py:214-230`

I sottotitoli nascono **solo** da `subtitle_text`; se è vuoto non si disegna nulla. Il titolo legacy non viene letto da nessuna parte in `render_reel`.
**Effetto**: l'anteprima mostra due scritte, l'MP4 una sola (o nessuna, se il testo esisteva solo come `title_text`). È anche il caso opposto del mandato: un titolo **voluto** e presente solo in `title_text` non arriva mai al video.
**Osservazione**: pixel di tinta legacy = 0 nei fotogrammi del finale. **[misurato]**

### C4 · Nessuno scrittore tiene coerenti i tre campi — **A**
* `typography_studio.aggiorna_testi` (`typography_studio.py:330-378`): aggiunge, modifica, **elimina** solo in `screen_texts`. Dopo «elimina» il `title_text` resta: il testo eliminato continua a comparire nell'anteprima.
* `caption_designer.set_title_text` (`caption_designer.py:270-290`): scrive `title_text`, non tocca `screen_texts`, non avvisa del doppione.
* `scene_editor.apply_patch` (`scene_editor.py:180-315`): **non ha** un ramo per `title_text`; quindi il pannello Scena non può correggerlo.
* `scene_editor.py:224-232`: modificare `spoken_text` **scrive** `subtitle_text` («sottotitoli derivati dal testo ufficiale»), anche se l'utente aveva svuotato i sottotitoli di proposito.
* `director.py:989-1000`: la sincronizzazione da trascrizione è un terzo scrittore di `subtitle_text`.
* `scene_editor.add_scene` (`scene_editor.py:337`): una scena nuova nasce con `subtitle_text = spoken_text`.

**Effetto congiunto**: qualunque correzione dell'utente lascia una copia in un campo che l'altro motore continua a disegnare.

### C5 · Il “contrasto del progetto” non è quello che vince — **A (punto 3 del mandato)**
`preferenze.py:149-190` + `typography.py:343-380`

```python
contrasto = typography.normalizza_contrasto(contrasto_spec, contrasto_globale)   # preferenze.py:167
da = "tipografia.globale.contrasto"                                              # 168
```
`normalizza_contrasto(richiesta, base)` applica prima la base (Studio) e poi la richiesta (`reel_spec`), quindi `ombra`, `gradiente`, `sfondo`, `rapporto_minimo` **del JSON** sovrascrivono lo Studio. La guardia delle righe 369-377 protegge solo `automatico` e `colore`.
**Misura**: lo Studio spegne l'ombra e porta la soglia a 7,0; il risultato effettivo è ombra accesa e soglia 4,5, dichiarando `da = tipografia.globale.contrasto` (`B_scelta_studio_contro_reel_spec`). **[misurato]**

---

## B — Divergenze tra percorsi

### C6 · Due percorsi di produzione, due insiemi di argomenti — **B**
`production_json.py:725-746` contro `director.py:2053-2072` (+ `export_manager.py:288-296`)

| | percorso JSON | percorso interfaccia |
|---|---|---|
| `contrasto_auto` | `reel_spec.testi_contrasto.automatico` → **True** | `preferenze.argc_render` → **False** |
| `rapporto_contrasto_minimo` | `reel_spec` → 4,5 | `preferenze` → 4,5 |
| `opzioni_outro` | `_opzioni_outro(reel_spec, proj)` | `preferenze.testi()["outro"]` |
| `sorgenti_testo` | `_sorgenti_testo(scenes, vault)` | `preferenze.sorgenti_testo` |

**Misura**: `C_argomenti_montaggio.i_due_percorsi_coincidono: false`. **[misurato]**

### C7 · L'anteprima dopo una revisione conversazionale perde gli argomenti dei testi — **B**
`director.py:2618-2630`: `self.preview_renderer.render(...)` chiamato senza `**argomenti_testi`. Risultato: tipografia vuota e `contrasto_auto=True` dopo una revisione, quindi aspetto diverso dal pannello.

### C8 · `include_subtitles` cambia con la porta d'ingresso — **B**
`api/app.py:1190` (`produci_reel_da_json`) default `False`; `director.run_production_pipeline` default `True`. Lo stesso progetto produce video diversi secondo il bottone premuto.

### C9 · Il motore legacy è l'unico senza animazioni — **B**
`text_overlay.filtri_overlay` (`803-835`) applica fade/slide; il ramo legacy (`cinematic_editor.py:1134-1137`) fa `overlay=0:0` senza `fade`. Un titolo legacy non può avere fade in/out, e non compare nel punto previsto.

---

## C — Precedenze, cache, tracciabilità

### C10 · `0` esplicito → default (dissolvenza finale) — **C**
`render_state.py:87-90`
```python
float(dichiarati.get("dissolvenza_finale_sec") or (reel_spec.get("dissolvenza_finale_sec") or 0.5))
```
**Misura**: chiesto `0`, ottenuto `0.5` (`D_dissolvenza_finale`). **[misurato]**

### C11 · `fine: 0` esplicito → fine della scena — **C**
`text_overlay.py:661-666`: `float(testo.get("fine") or scena.duration_sec)`.

### C12 · Il pannello Mixer legge `reel_spec.firma`, il render legge `firma_vocale` — **C**
`mixer.py:256` contro `preferenze.py:122-123`.
**Misura**: nel progetto reale la firma è richiesta (`abilitata: true`) e il pannello la dichiara assente (`E_firma.divergenza: true`). **[misurato]**

### C13 · Il pannello Mixer ignora `senza_audio` — **C**
`mixer.py:277`: `include_music=True` incondizionato.

### C14 · La voce del progetto non può cambiare dopo l'import — **C**
`production_json.py:57-62`: `reel_spec.voce or proj.voice_id`. Il JSON vince su una scelta successiva.

### C15 · Cache: la clip si invalida per i testi, l'impronta dei testi li ignora — **C**
`cinematic_editor.py:121-170` (la chiave include `title_text` alla riga 136, `caption_style` alla 132, `caption_overrides` alla 133, **contro** il commento delle righe 142-148) e `preferenze.py:298-340` (l'impronta guarda solo `screen_texts`).
**Misura** (`F_cache`): cambiare `title_text` → impronta dei testi **invariata**, chiave della clip **cambiata**; cambiare `subtitle_text` → impronta **invariata**. **[misurato]**

### C16 · Nomi dei PNG dei testi senza impronta dello stile — **C**
`text_overlay.py:667-668`: `text_s{scena}_{indice}.png`. Due run con stili diversi si sovrascrivono il file; le verifiche sui livelli non sono ripetibili a posteriori.

### C17 · Lo stile importato dal JSON è sempre sovrascritto dal globale — **C**
`typography.py:688-697`: lo stile del testo è applicato *prima* del globale; nel progetto reale il globale è un dizionario completo (60 px, `#F7F3EA`, `bottom`, contrasto manuale), quindi lo stile del JSON sparisce senza traccia. Il mandato chiede che il JSON **inizializzi**: qui viene azzerato.

### C18 · Nell'outro la posizione del testo viene forzata — **C**
`text_overlay.py:651-659`: `center`/`top` → `bottom` se `is_outro`, dichiarato ma indiscriminato (anche quando l'utente ha scelto quella posizione).

### C19 · L'eliminazione non esiste come stato — **C**
`typography_studio.aggiorna_testi` (`azione: "elimina"`, righe 352-355) rimuove l'elemento dalla lista: gli indici slittano e gli stili salvati per indice puntano all'elemento sbagliato (`typography_studio.py:236-247`, `typography.py:717-722`).

---

## D — Strumenti di collaudo

### C20 · Il collaudo della 3.7.4.3 non poteva vedere il difetto — **D**
`tools/audit_3743/collaudo_3743.py:39-66` (`_reel`) ricostruisce un Reel **senza** `sottotitolo`, e le scene nascono da `costruisci_scene`, che ricopia `title_text`. Quindi il collaudo riproduce il doppione, misura le dimensioni del testo (35/34/40/25 px) e dichiara 13/13.
Nelle 13 verifiche non esiste **nessun** controllo «quante scritte ci sono in questo fotogramma». La prova: rieseguito in questa sessione, esito 13/13, e i fotogrammi delle scene 3/5/6 contengono due testi (364/286/169 px di titolo legacy).

### C21 · La fixture perde i campi legacy nel percorso di prova — **D**
`collaudo_3743.py:40-56` costruisce `testi_schermo` ma non passa `sottotitolo`; l'estratto conserva `title_text`/`subtitle_text` (righe del fixture), il collaudo no. Il mandato chiede una fixture che li conservi: oggi la fedeltà è nel file e si perde nello script.

### C22 · Il pacchetto di collaudo non è autonomo — **D**
* **interprete**: lo script usa `python3` di sistema; senza `.venv` mancano `PIL`, `fastapi`, `httpx` (errore osservato: `ModuleNotFoundError: PIL`);
* **percorsi**: `RADICE = Path(__file__).resolve().parents[2]` (`collaudo_3743.py:29`) presuppone di stare in `tools/audit_3743/` del repository: fuori dal repository punta al vuoto;
* **logo**: il Media Vault temporaneo non contiene `LOGO KORA.PNG`, quindi l'outro non ha il logo originale e il controllo «logo intatto» non misura nulla;
* **pip**: nessuna diagnosi degli errori di installazione; la 3.7.4.3 ha sostituito dipendenze funzionanti per far passare il collaudo.

---

## Riepilogo per priorità

| # | causa | severità | dove si misura |
|---|---|---|---|
| C1 | doppia scrittura all'import | A | `A_doppioni` |
| C2 | ramo legacy dell'anteprima | A | fotogrammi 3/5/6 |
| C3 | produzione ignora i titoli | A/B | fotogrammi finale |
| C4 | scrittori non sincronizzati | A | prova «elimina testo» |
| C5 | contrasto: vince il JSON | A | `B_scelta_studio_contro_reel_spec` |
| C6 | due percorsi, due argomenti | B | `C_argomenti_montaggio` |
| C7 | anteprima post-revisione senza argomenti | B | prova dedicata |
| C8 | `include_subtitles` per porta | B | due produzioni |
| C9 | legacy senza fade | B | curva di luminanza |
| C10-C19 | precedenze/cache/identità | C | prove singole |
| C20-C22 | strumenti | D | riesecuzione |

Le cause C1-C5 sono quelle che producono il difetto riferito. C6-C9 spiegano perché la 3.7.4.3 «ha applicato la tipografia» e il risultato è comunque sbagliato: la tipografia arriva, ma il vecchio disegno non se ne va, e i due percorsi non sono d'accordo su che cosa stia disegnando.
