# KORA Studio — Diagnosi del ciclo produttivo · proposta 3.7.3

**Nessun installer è stato prodotto.** Come chiesto, prima si accerta e si documenta;
le correzioni vengono dopo, su codice reale consolidato.

Le prove sono di tre tipi:

* **misurato** — riprodotto sul codice reale, con numeri (`riproduzione.py`, `confronto_mp4.py`);
* **letto** — accertato leggendo il sorgente, con `file:riga`;
* **da verificare** — richiede l'installazione del Mac o il Teaser 01 (indicato dove).

---

## 0. Premessa necessaria: cosa contiene davvero il repository

Il repository contiene **3.7.2 + hotfix.1 + hotfix.3**. L'**hotfix.2 non c'è**: il
commit con il completamento del pannello tipografico (`y_scostamento`, contorno con
colore, `/api/versione` con `moduli` e `pid`) è andato perso con il reset della
sandbox e non era stato riversato nel repository.

Conseguenza: **lo stato del repository non è identico al tuo Mac**, che ha 3.7.2.1,
3.7.2.2 e 3.7.2.3 installati. Ho quindi fatto la diagnosi su ciò che è verificabile
qui, e ho verificato che le conclusioni non dipendano dai pezzi mancanti dell'hotfix.2
(toccano il pannello, non il ciclo del Reel). Per il punto 1 del tuo mandato servono
due cose che solo tu puoi dare: la **copia dell'installazione** o il pacchetto
`KORA_Studio_3.7.2-hotfix.2.zip` che ti ho consegnato prima. Con quella consolido e
creo il commit immutabile + tag + inventario SHA-256, senza perdere correzioni.

---

## 1. Le cause accertate, in ordine di gravità

### C1 — Il pannello salva la geometria, il disegno la ignora · **misurato**

`typography_studio.salva()` scrive **solo** in `preferences_json["tipografia"]`
(progetto → scena → elemento) e non tocca mai i testi dello storyboard
(`typography_studio.py:141-190`). Il disegno, invece, prende la geometria dal
**record del testo**:

```
text_overlay.py:323   layout = _impaginazione(testo, larghezza, altezza)   # dal testo, non dallo stile
text_overlay.py:131   posizione = str(testo.get("posizione") or "center").lower()
```

Lo stile risolto serve solo per colori ed effetti. Misura, con lo stesso testo e
stile diverso:

```
stile posizione=top     → box y=  944 h=44
stile posizione=center  → box y=  944 h=44
stile posizione=bottom  → box y=  944 h=44
```

Il testo finisce **sempre** nella stessa posizione e con la stessa dimensione,
qualunque cosa dica il pannello. L'API però dichiara `posizione: bottom`,
`provenienza: scena`: la risposta è coerente con il salvataggio, i pixel no.

È esattamente ciò che vedi: «scena 3 al centro, scena 5 al centro, scena 6 la data al
centro» pur avendo scelto altre posizioni. **Nessuna correzione al pannello può
funzionare finché questa riga resta così.**

Nota importante per la lettura del difetto: anteprima e MP4 **concordano fra loro**
(entrambi centrati: y≈965 nel fotogramma reale, y=944 il box dell'anteprima). La
divergenza non è fra anteprima e video, ma fra **ciò che il pannello dichiara di
aver applicato** e ciò che viene disegnato. Per questo il confronto fotogrammi da
solo non lo avrebbe mai trovato: serve confrontare la risposta dell'API (`box`,
`provenienza`) con i pixel.

### C2 — La posizione può essere cambiata dal motore durante il render · **letto**

Se il contrasto misurato non arriva al minimo, `segmenti_testo` sposta il testo in
un'altra area (`text_overlay.py:571-598`, `_aree_alternative()`). È una scelta
difendibile, ma avviene **dopo** che l'utente ha deciso, senza chiederglielo: nel
video il testo comparirà dove ha deciso il motore. Va reso esplicito e
disattivabile, oppure va proposta la scelta all'utente.

### C3 — Il render ricostruisce intro e outro dal JSON, ogni volta · **misurato**

`produci_da_json` chiama `_componi_timeline(scene, prefs["intro"], prefs["outro"])`
(`production_json.py:510`), che **ricrea** quelle scene dai valori del file
importato (`production_json.py:150-200`). Conseguenze misurate su un progetto con
outro modificata a mano a 5 s e JSON con outro 4 s:

```
outro nella timeline: 2 · durate [5.0, 4.0] · il progetto aveva 1 outro da 5,000 s
```

* la modifica salvata (5 s) **non viene usata**;
* viene aggiunta una **seconda chiusura** accanto a quella del progetto — il payoff
  «duplicato» che vedi nel Reel.

Inoltre `_componi_timeline` **rinumera in loco** gli oggetti scena che riceve
(`production_json.py:214-220`): con un'intro dichiarata, la scena 2 diventa la 3.

### C4 — Gli stili salvati sono legati al *numero* di scena · **misurato**

L'impianto tipografico è indicizzato per numero (`impianto["scene"]["2"]`). Se il
render rinumerà le scene (C3), gli stili finiscono sulle scene sbagliate:

```
scena con «Il testo della scena due»: numero 2 → 3;
posizione anteprima «bottom» · render «center»
```

Il campo stabile esiste già (`scene_uid`, `models.py:121` e seguenti) ma la
tipografia non lo usa. Stessa fragilità per qualunque riordino delle scene.

### C5 — La scena finale non può durare più di 4 s · **misurato**

`voice_director.sync_scenes_to_speech_pacing`, in modalità automatica, impone:

```python
if sc.is_outro:
    target_sec = max(2.2, min(4.0, (measured + 0.6) if measured else (sc.duration_sec or 3.0)))
```

Misura: outro dichiarata 5,000 s → dopo la sincronizzazione **4,000 s**; e se c'è un
`target_total_frames` la timeline viene anche **riscalata in blocco** (esempio
misurato: `[3.6, 3.6, 4.8]`). Le durate sincronizzate vengono poi **salvate**, quindi
il tuo 5 s viene sovrascritto anche su disco, senza una parola.

Questo è il «4 → 5 → 4» che hai visto. Il vincolo è reale (la chiusura deve stare
nella coda), ma va **mostrato** e **deciso**, non applicato in silenzio.

### C6 — Il payoff è ridisegnato sopra il logo già completo · **misurato**

`cinematic_editor.render_logo_outro_frame` disegna sempre, in codice, il payoff e una
riga di località:

```
cinematic_editor.py:207   draw.text((tx, ty), payoff, ...)          # "The Art of Being"
cinematic_editor.py:212   loc_text = "POLICORO · MEDITERRANEAN SEA"  # scritto in codice
cinematic_editor.py:344   self.render_logo_outro_frame(src_path, outro_png)  # nessun interruttore
```

Misura sul logo originale: **2190 pixel chiari** nella fascia del payoff, **738 px**
nel footer di località — e il footer resta anche passando `payoff=""`. Poiché il
logo KORA contiene già «The Art of Being», il risultato è il payoff due volte; in più
il testo dell'outro dichiarato nel JSON viene disegnato **ancora** sopra (`screen_texts`).

### C7 — Colore manuale: anteprima rossa, MP4 avorio · **misurato**

Stessa scena, stesso stile salvato (`#E01010` manuale):

```
anteprima · scena 2 · 164 px rossi
MP4 A     · scena 2 ·   0 px rossi (testo avorio)
```

Il render decide la modalità di contrasto da `reel_spec["testi_contrasto"]`
(`production_json.py:652-654`) e non dallo stile salvato nel pannello: se il JSON non
dice «manuale», il colore dell'utente viene ricalcolato. È la stessa famiglia del
difetto che l'hotfix.2 correggeva, e in questo albero è ancora aperta.

### C8 — Nessun contrassegno di obsolescenza per il video · **misurato**

Esiste un'impronta per l'**audio** (`director.audio_signature` — testo, voce, durata,
ordine) e un `audio_mix.json` con stato `aggiornato`/`obsoleto`. Per il **video** non
esiste nulla: nessun `video_render.json`, nessuna impronta che includa tipografia,
materiali, transizioni, color grading. Misura: cambiare la posizione del testo da
`top` a `bottom` lascia l'impronta **identica** (`aeccb1f4…` → `aeccb1f4…`).

Quindi un MP4 vecchio continua a essere presentato come «il video del progetto» anche
dopo modifiche che lo rendono falso. Le chiavi di cache delle singole scene
(`cinematic_editor._scene_cache_key`) non contengono i testi né la tipografia: la
cache per scena è sicura (il testo è applicato dopo), ma nulla dice all'utente che il
file finale è vecchio.

### C9 — L'eliminazione dei progetti è fisica · **misurato**

```
DELETE /api/projects/{id} → director.delete_project (director.py:554-582)
    shutil.rmtree projects/<id>, exports/<id>
    DELETE FROM project_versions, reel_history, jobs, projects
```

Nessun cestino, nessuna eliminazione logica, nessun ripristino dall'app. Esiste
`archive/unarchive`, ma è un'**esportazione su una cartella scelta** + sparizione
dai progetti attivi: non è un cestino e non protegge da un clic sbagliato.

### C10 — Versionamento: presente a metà

Esistono `project_versions` con `snapshot_json`, snapshot a ogni salvataggio
(`_persist_scenes`, `salva_preferenze`), `GET /versions` e `POST /versions/{n}/restore`.
**Mancano**: duplicazione progetto, confronto fra versioni, indicazione della
versione usata dall'ultimo video, esportazioni multiple senza sovrascrittura
(`export_manager.py:247` scrive sempre `{project_id}_reel_final.mp4`).

### C11 — Voice Director dopo la produzione: incompleto

Esistono: `/api/projects/{id}/voiceover/script`, `.../voiceover/upload`, `DELETE
.../voiceover` (rimozione), `/api/voices`, `/api/brand/firma*`. **Mancano**: pannello
vocale a progetto finito, ascolto separato delle cinque tracce (voiceover, firma,
audio clip, musica, ambienti), modifica della voce con rigenerazione **solo** dei
segmenti toccati, distinzione esplicita «rigenera video» / «rigenera voce».

### C12 — Firma sonora: il riuso funziona, il manifest è incompleto · **misurato**

`sonic_signature.risolvi_per_reel` con asset approvato: `riuso=True`,
`chiamate_api=0`, `montabile=True`, durata 2,586 s. Il Teaser senza voiceover non
genera narrazione (il ramo si salta quando `voiceover_abilitato` è falso) — quindi
**zero chiamate Cartesia** è raggiungibile e va verificato nel Teaser 01 reale.

Nel manifest finiscono file, durata, posizione, volume, ducking, chiamate; **non**
finisce lo SHA-256 dell'asset (solo quello del logo, `production_json.py:722`).

---

## 2. Classificazione richiesta (punto 12)

| # | Funzionalità | Stato |
|---|---|---|
| C1 | Tipografia: posizione/dimensione dal pannello al pixel | **esiste ma difettosa** (bloccante) |
| C2 | Riposizionamento automatico per contrasto | esiste ma non dichiarata all'utente |
| C3 | JSON inizializza il progetto | **esiste ma difettosa**: il render rilegge intro/outro e duplica |
| C4 | Stili per scena | **esiste ma difettosa**: legati al numero, non a `scene_uid` |
| C5 | Durata scena finale | **esiste ma difettosa**: tetto 4 s e riscalatura silenziosi |
| C6 | Payoff/logo | **esiste ma difettosa**: payoff e località ridisegnati in codice |
| C7 | Colore manuale nel render | **esiste ma difettosa** |
| C8 | Invalidazione del render | **non implementata** per il video (audio sì) |
| C9 | Cestino | **non implementata** |
| C10 | Versionamento | **esiste ma incompleta** (manca duplica/confronta/versione del video) |
| C11 | Voice Director dopo la produzione | **esiste ma incompleta** |
| C12 | Firma sonora | esiste e funziona; manifest incompleto |
| — | Anteprime stabili (hotfix.3) | fatta e verificata (100 e 120 richieste, 0 errori) |

---

## 3. Percorso proposto per la 3.7.3 (nessuna riga scritta finché non approvi)

In ordine di dipendenza, ognuno con il suo collaudo. Primo blocco: il difetto che
rende inutile tutto il resto.

1. **C1** `disegna_png` deve impaginare sullo **stile risolto** (`{**testo, **stile_geometria}`),
   non sul solo testo. Collaudo: per `top`/`center`/`bottom` e per 3 dimensioni, il box
   misurato in anteprima e nel fotogramma del MP4 deve coincidere entro 2 px.
2. **C4** chiavi per `scene_uid` con migrazione trasparente dai numeri; riordino delle
   scene innocuo. Collaudo: salvo su una scena, riordino, riverifico.
3. **C3** il render non ricostruisce più intro/outro se esistono in storyboard;
   il JSON vale come *inizializzazione*, non come vincolo. Collaudo: modifica
   dell'outro persistente dopo due rendering.
4. **C5** nessuna durata riscritta in silenzio: se il totale non torna, si mostra il
   conflitto e si chiede (allunga la scena, accorcia un'altra, accetta la durata).
5. **C6** payoff e località disattivabili, stato nel manifest, QA che distingue
   «testo sovrapposto» da «testo nel logo» e chiede verifica visiva.
6. **C7** il colore manuale dello stile vince sul default del JSON, e la risposta
   dichiara da dove viene.
7. **C8** `render_manifest.json` per il video con impronta di *tutto* ciò che entra
   nel fotogramma; badge «da rigenerare» nell'interfaccia; il video vecchio resta in
   archivio.
8. **C9/C10/C11** cestino con eliminazione logica e conferma; duplica/confronta/versione
   associata al video; pannello vocale dopo la produzione con ascolto separato delle
   cinque tracce e rigenerazione per segmento.

Collaudo finale (punto 11) sul **Teaser 01**: rendering A, modifica evidente
(testo, colore, posizione, durata), rendering B, confronto fotogrammi; poi
riapertura, persistenza dopo riavvio, revisione, eliminazione di un testo, recupero
di una revisione, eliminazione e ripristino di un progetto di prova, firma invariata
(SHA-256 `d7d6ebae…52b2`), zero chiamate Cartesia.

---

## 4. Cosa mi serve da te per procedere (punto 1)

1. Copia dell'installazione, oppure il pacchetto dell'hotfix.2 già consegnato.
   Serve per consolidare 3.7.2.1 + 3.7.2.2 + 3.7.2.3 in un commit immutabile + tag,
   con inventario SHA-256 e senza credenziali.
2. Conferma del progetto di accettazione: `prj_5a32d5e07a` con il suo JSON originale
   e `prj_5a32d5e07a_reel_final.mp4`, se puoi allegarli (bastano il JSON e il manifest).
   Servono per misurare sui **tuoi** fotogrammi, non solo sui miei.
3. Se il Teaser 01 è il progetto di accettazione, il file `kora-reel` che lo ha
   generato: così il collaudo A/B parte dallo stato reale.

Nessuna impostazione, progetto, materiale o identità sonora è stata toccata da questa
diagnosi: i due script lavorano in una cartella temporanea isolata
(`KORA_DATA_DIR`) e non chiamano Cartesia.

---

## 5. Come riprodurre la diagnosi

```
python3 tools/audit_3723/riproduzione.py        → 8 verifiche sui meccanismi interni
python3 tools/audit_3723/confronto_mp4.py       → MP4 reale + confronto con l'anteprima
```

Richiedono Pillow e FFmpeg (per il secondo). Nessuno dei due scrive nell'installazione.

---

## 6. Registro delle prove eseguite (19/11/2026)

`riproduzione.py` — 7 sezioni, ambiente isolato, nessuna chiamata di rete:

```
[1] sync_scenes_to_speech_pacing      outro 5,000 s → 4,000 s        DIFETTO CONFERMATO
[2] _componi_timeline                 2 outro in timeline, [5.0, 4.0] DIFETTO CONFERMATO
[3] rinumerazione con intro           scena 2 → 3, stile perso       DIFETTO CONFERMATO
[4] render_logo_outro_frame           payoff 2190 px, footer 738 px  DIFETTO CONFERMATO
[5] impronta del video                aeccb1f4… invariata            DIFETTO CONFERMATO
[6] cestino                           DELETE fisico, nessun ripristino DIFETTO CONFERMATO
[7] firma sonora con asset approvato  riuso, 0 chiamate API           FUNZIONA
```

`confronto_mp4.py` — due MP4 reali (H.264, 1080×1920, 25 fps), fotogramma campionato
con FFmpeg e misurato pixel per pixel:

```
anteprima · il pannello dichiara «bottom» · box y=944
MP4 A     · scena 2 · 0 px rossi · inchiostro a y≈965 (centro)
MP4 C     · con intro · la scena salvata è diventata la 3
```

Verdetti: geometria salvata mai disegnata (**confermato**), colore manuale assente nel
video (**confermato**), scena rinumerata dall'intro (**confermato**).
