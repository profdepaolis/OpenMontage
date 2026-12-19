# KORA STUDIO — Come si progetta un Reel — Protocollo v2

Versione documento: **3.7.1** (12 dicembre 2026).

Documento di riferimento per ChatGPT e per gli altri agenti che progettano i Reel KORA. Descrive il formato `kora-reel/2` accettato dall'app: campi, valori ammessi, limiti tecnici, modalità creative, gestione delle clip, testi temporizzati, audio, retrocompatibilità e checklist di validazione.

Regola di fondo: **l'app non impone scelte creative**. Blocca solo ciò che è tecnicamente impossibile (un file illeggibile, una durata fuori dai limiti fisici del montaggio, un testo che sborda dalla sua scena). Tutto il resto — quante scene, quanta voce, quali parole — è dell'Art Director, e al massimo produce un avviso.

---

## 1. Modalità creative

| Modalità | Cosa significa | Voiceover |
|---|---|---|
| `NARRATIVE` | Reel con voce fuori campo, sottotitoli editoriali, musica, eventuali effetti | acceso di default |
| `CINEMATIC` | Immagini e clip, musica, ambienti, testi a schermo | spento di default |
| `TEASER` | Breve, evocativo, poche parole, forte impatto visivo; può essere una sola clip | spento di default |
| `VISUAL_ONLY` | Solo immagini o video, eventuale musica | spento di default |
| `CUSTOM` | Ogni componente deciso dall'utente | acceso di default, modificabile |

La modalità è un'impostazione di progetto: `progetto.modalita_creativa`. Cambia solo i *default*; ogni singola scena può sovrascrivere `voiceover_abilitato`.

---

## 2. Struttura del file

```json
{
  "formato": "kora-reel/2",
  "progetto": { … },
  "audio": { "musica": { … }, "ambienti": { … } },
  "materiali": { "cartella": "~/Desktop/…/materiali", "ricerca_automatica": true },
  "scene": [ { … } ]
}
```

`progetto`, `audio` e `scene` sono i blocchi storici; `materiali` è facoltativo e dice dove cercare i file (§7). Senza `materiali` il file resta valido: i nomi si cercano nella cartella che scegli nell'interfaccia.

### 2.1 Blocco `progetto`

| Campo | Obbligatorio | Tipo / valori | Default |
|---|---|---|---|
| `titolo` | **sì** | testo | — |
| `tema` | no | testo | = titolo |
| `modalita_creativa` | no | `NARRATIVE` `CINEMATIC` `TEASER` `VISUAL_ONLY` `CUSTOM` | `NARRATIVE` |
| `preset` | no | `KORA Cinematic Identity` `KORA Experience` `KORA Seasonal` `KORA Editorial` `KORA Custom` | `KORA Cinematic Identity` |
| `voce` | no | `brando` (maschile) `tiziana` (femminile) `felice` | `brando` |
| `voiceover_abilitato` | no | `true` / `false` | dalla modalità |
| `fps` | no | `24` `25` `30` `60` | `25` |
| `formato_video` | no | `9:16` `4:5` `1:1` `16:9` | `9:16` |
| `produzione` | no | `AUTO` / `GUIDATA` | `GUIDATA` |
| `intro` | no | `{ "tipo": "nessuna"\|"logo"\|"immagine"\|"video", "durata_secondi": n, "materiale": "file" }` | nessuna |
| `outro` | no | `{ "tipo": "nessuna"\|"logo"\|"slogan"\|"logo_cta"\|"personalizzata", "durata_secondi": n, "materiale": "file", "testo": "…" }` | nessuna |
| `senza_audio` | no | `true` per un Reel completamente muto | `false` |
| `obiettivo` | consigliato | testo | — |
| `pubblico` | consigliato | testo | — |
| `call_to_action` | consigliato | testo | — |

### 2.2 Blocco `audio`

```json
"audio": {
  "musica": {
    "brano": "Minimal Cinematic Ambient",
    "volume": 0.22,
    "entrata": "dopo 1 s",
    "uscita": "dissolvenza finale 2 s",
    "ducking": false,
    "note": "strumentale, nessuna voce cantata"
  },
  "ambienti": { "vento": 0.5, "mare": 0.35 }
}
```

`volume` è 0–1. `ducking` abbassa la musica quando parla la voce. I nomi dei brani sono indicazioni: l'app li registra nel progetto e, se la traccia esiste nella libreria suoni, la abbina.

### 2.3 Blocco `scene[]`

| Campo | Obbligatorio | Tipo / valori | Note |
|---|---|---|---|
| `numero` | **sì** | intero 1…n, senza buchi | |
| `durata_secondi` | **sì** | 0,5 – 60 | controlla il taglio della scena |
| `materiale` | consigliato | nome file con estensione | deve esistere nella cartella materiali |
| `trim_in` / `trim_out` | no | secondi | intervallo usato del file, **senza copiarlo** |
| `audio_originale` | no | `true` / `false` | |
| `volume_originale` | no | 0–1 | default `0.65` se `audio_originale` |
| `voiceover_abilitato` | no | `true` / `false` | sovrascrive il valore di progetto |
| `voce` | se il voiceover è attivo | testo | può essere `""` o `null` se il voiceover è spento |
| `sottotitolo` | no | testo ≤ ~84 caratteri | sintesi, non trascrizione |
| `testi_schermo` | no | lista, max 6 | vedi §5 |
| `inquadratura` | no | `campo_ampio` `piano_medio` `dettaglio_ravvicinato` `primissimo_piano` `outro_logo` | |
| `movimento` | no | `none` `slow_push_in` `slow_pull_out` `pan_left` `pan_right` `tilt_up` `tilt_down` `micro_parallax` `static_breathe` | `none` = clip già animata, non toccarla |
| `transizione` | no | `none` `cross_dissolve` `warm_fade` `cut_on_motion` `fade_black` | `none` = stacco netto |
| `sfx` | no | es. `vento`, `mare`, `corda` | |
| `obiettivo` | consigliato | testo | il compito narrativo della scena |
| `perche` | consigliato | testo | perché quel materiale funziona lì |
| `outro` | no | `true` nell'ultima scena se è la firma | |

Si accettano sinonimi italiani per inquadratura, movimento e transizione (`"campo ampio"`, `"zoom in"`, `"carrello indietro"`, `"dissolvenza"`, `"stacco"`, `"nessuno"`, `"fermo"`…).

---

## 3. Limiti tecnici effettivi (bloccano)

| Parametro | Valore |
|---|---|
| Scene per Reel | **1 – 30** |
| Durata di una scena | **0,5 – 60 s** |
| Durata totale | **3 – 180 s** |
| Frame rate | **24 / 25 / 30 / 60** (default 25) |
| Formati | **9:16** (default), 4:5, 1:1, 16:9 |
| Testi a schermo per scena | max **6** |
| Materiali | `.jpg .jpeg .png .heic .mp4 .mov .m4v` |

Sono errori bloccanti solo: campi obbligatori mancanti, valori fuori vocabolario, durate fuori dagli intervalli qui sopra, numeri di scena ripetuti, testi che escono dalla loro scena, `trim_out` prima di `trim_in`, scene mute in un Reel con voiceover attivo (lì serve un testo a schermo o il voiceover spento).

## 4. Consigli editoriali (non bloccano)

| Consiglio | Valore |
|---|---|
| Scene per un Reel social | 4–9 |
| Durata del Reel | 15–45 s |
| Velocità di lettura | ≤ 2,6 parole al secondo |
| Lunghezza del sottotitolo | ≤ 84 caratteri |
| Materiali non trovati | la scena resta da abbinare a mano |

Sono avvisi: il file entra lo stesso e il progetto si crea.

---

## 5. Testi a schermo temporizzati

I tempi sono **relativi all'inizio della scena**, non al Reel.

```json
"testi_schermo": [
  {
    "testo": "Qualcosa sta cambiando.",
    "inizio": 1.0,
    "fine": 7.0,
    "posizione": "center",
    "font": "brand_default",
    "dimensione": 64,
    "colore": "#FAF7F2",
    "allineamento": "center",
    "spaziatura": 0,
    "opacita": 1.0,
    "animazione_ingresso": "fade_in",
    "animazione_uscita": "fade_out"
  }
]
```

Posizioni: `center top bottom top_left top_right bottom_left bottom_right`.
Animazioni: `nessuna fade_in fade_out fade_in_out slide_up slide_down scale_in`.
`fine` non può superare la durata della scena.

Il vecchio campo `titolo_schermo` (protocollo v1) resta valido: diventa il primo testo della scena, da 0 alla fine.

**Cosa succede davvero (3.7.0).** Dal 3.7.0 i testi sono **disegnati nel video**:

| Campo | Supportato dall'importatore | Operativo nel render |
|---|---|---|
| `testo` | sì | sì (a capo automatico, massimo 4 righe) |
| `inizio` / `fine` | sì (relativi alla scena) | sì (dissolvenza ai bordi) |
| `posizione` | sì (7 valori) | sì |
| `font` | sì (`brand_default`, `kora_serif`, `kora_sans`) | sì: Playfair Display / Space Grotesk degli asset KORA |
| `dimensione` | sì | sì (18–220 px) |
| `colore` | sì (`#RRGGBB` o nome della palette) | sì |
| `allineamento` | sì | sì |
| `spaziatura` | sì | sì (letter-spacing in px) |
| `opacita` | sì | sì |
| `animazione_ingresso` | sì | `fade_in`, `slide_up`, `slide_down` |
| `animazione_uscita` | sì | `fade_out` |
| `scale_in` | accettato | reso come dissolvenza con micro-slide (dichiarato, non identico) |

I testi compaiono **anche senza voiceover**: sono un livello grafico indipendente.

### 5.1 Contrasto adattivo (3.7.1) — operativo

Il colore del testo non è più una scommessa. Il motore misura la luminanza **dell'area
occupata dalle lettere** (l'ingombro reale del PNG, non il fotogramma intero) su più
fotogrammi della durata del testo, e sceglie:

| Fondo tipico misurato | Colore | Note |
|---|---|---|
| scuro | avorio `#F7F3EA` | identità KORA |
| chiaro | blu KORA `#224C66` | solo dove serve davvero |
| con riflessi forti | il migliore dei due + gradiente locale | il gradiente è spento di default |

```json
"testi": {
  "contrasto": {
    "automatico": true,
    "rapporto_minimo": 4.5,
    "ombra": {"attiva": true, "opacita": 0.45, "raggio": 7, "offset": 3},
    "contorno": {"attivo": false, "spessore": 2, "opacita": 0.35},
    "gradiente": {"opacita": 0.28},
    "sfondo": {"attivo": false, "opacita": 0.32, "raggio": 26, "margine": 26}
  }
}
```

Lo stesso blocco può stare **dentro un singolo testo** (`testi_schermo[0].contrasto`),
dove vince sulle impostazioni generali.

| Campo | Valori | Effetto |
|---|---|---|
| `automatico` | true/false | `false` = usa il `colore` scritto, senza misure |
| `colore` | `auto`, nome palette o `#RRGGBB` | colore manuale |
| `rapporto_minimo` | 1–21 (default 4,5) | soglia WCAG di riferimento |
| `ombra` | `attiva`, `opacita`, `raggio`, `offset` | ombra gaussiana morbida |
| `contorno` | `attivo`, `spessore`, `opacita` | contorno sottile, spento di default |
| `gradiente` | `attivo`, `opacita`, `feather` | alone ellittico dietro al testo; `false` = vietato |
| `sfondo` | `attivo`, `opacita`, `raggio`, `margine` | ultima risorsa, mai un rettangolo nero pieno |
| `opacita` | 0,1–1 | opacità complessiva del testo |

Il rapporto misurato finisce nel report e nel controllo qualità («Contrasto testi»):
PASS sopra soglia, WARNING se un testo resta sotto, NOT TESTED se la sorgente non è
misurabile. `false` esplicito su un rinforzo = divieto, non «scegli tu».

### 5.2 Cosa l'importatore conserva (3.7.5.1) — verificato

Fino alla 3.7.5 l'importatore leggeva **solo** il blocco `stile` annidato e scartava i
campi piatti: un file con `posizione: "bottom"` e `dimensione: 73` arrivava al video con
`center` e 60 px. Dal 3.7.5.1 ogni campo dichiarato arriva all'elemento, e ciò che non
viene capito **si dice**: nessun parametro sparisce in silenzio.

**Campi letti (piatti).** `testo`, `text`, `inizio`, `fine`, `posizione`, `font`,
`famiglia`, `dimensione`, `colore`, `colore_hex`, `allineamento`, `spaziatura`,
`opacita`, `peso`, `interlinea`, `larghezza_massima`, `gestione_righe`,
`animazione_ingresso`, `animazione_uscita`, `durata_animazione`, `ruolo`,
`ombra`, `contorno`, `gradiente`, `sfondo`, `contrasto`, `stile`.

**Blocco annidato.** Gli stessi campi valgono anche dentro `stile` (o il suo sinonimo
`tipografia`). Forma consigliata: i campi piatti per ciò che l'occhio vede subito, il
blocco `stile` quando il file è generato da un sistema che ragiona per oggetti.

```json
{
  "testo": "Il vento cambia.",
  "inizio": 1.0,
  "fine": 6.5,
  "posizione": "bottom",
  "dimensione": 73,
  "colore": "#F7F3EA",
  "stile": {"peso": 500, "interlinea": 1.15, "animazione_ingresso": "slide_up"},
  "contrasto": {"automatico": true, "correzioni_automatiche": false}
}
```

**Sinonimi accettati** (ricondotti al campo canonico, senza perdere il valore):
`dimensione_px`, `size_px`, `font_size`, `dimension` → `dimensione`;
`position` → `posizione`; `align` → `allineamento`; `color` → `colore_hex`;
`style`, `tipografia` → `stile`.

**Famiglie.** I nomi del protocollo e quelli del motore tipografico sono tradotti
all'importazione: `kora_serif` → Playfair (`brand_default`), `kora_sans` → Space Grotesk
(`space_grotesk`), `kora_serif_italic` → Playfair corsivo. Senza questa traduzione il nome
restava «famiglia sconosciuta» e il testo usciva nel font di ruolo: il valore c'era, ma non
arrivava ai pixel. Lo stesso vale per il colore: `colore` e `colore_hex` sono **un solo
campo** e si allineano al livello più forte (file, preset o pannello).

**Conflitto piatto/annidato.** Vince il campo piatto (è la forma validata dal
protocollo) e il conflitto **non** è silenzioso: finisce in `origine.conflitti` con i
due valori (`piatto`, `annidato`). Solo i valori realmente diversi sono conflitti: un
default scritto dall'importatore non conta come dichiarazione.

**`false` e `0` sono valori.** `opacita: 0`, `spaziatura: 0`,
`correzioni_automatiche: false`, `sfondo.attivo: false` restano quelli che sono: non
vengono sostituiti dal default perché «falsi».

**Precedenza, campo per campo.** Dal più forte al più debole:

| Livello | Chi lo esprime |
|---|---|
| `manuale` | modifica nel pannello: progetto, scena, testo |
| `import` | valore esplicito del file (piatto o annidato) |
| `preset` | preset di progetto applicato dal pannello |
| `ruolo` | default del ruolo (`editoriale`, `cinematico`, …) |

La decisione è **per singolo campo**, non per blocco: una scena può avere `dimensione`
dal JSON e `posizione` manuale. Il pannello mostra per ogni campo il livello che ha
vinto e l'ambito in cui è stato deciso (progetto, scena, testo, elemento). Un valore
importato non viene scavalcato da un preset; lo scavalca solo una scelta manuale
successiva.

**Campi sconosciuti.** Un campo non riconosciuto non blocca l'importazione e non
sparisce: compare negli `avvisi` della risposta (`…: campo non riconosciuto,
ignorato`). Vale per i testi, per le scene (comprese `movimento` e `inquadratura`) e
per il progetto.

**Contrasto: misurare ≠ poter cambiare il visual.** `correzioni_automatiche` e
`consenti_riposizionamento` sono ora letti e conservati. Con
`correzioni_automatiche: false` il motore **misura** il contrasto del colore
dichiarato e lo riporta nel QC, ma non aggiunge velo, gradiente, ombra, contorno né
sposta il testo; il piano di composizione lo dichiara campo per campo
(`contrasto.autorizzazione`: `negata` | `esplicita` | `ereditata`) e
`correzioni_applicate` resta vuoto. `ereditata` = nessuno ha mai scelto (progetti
3.7.5): comportamento identico a prima, così nessun progetto esistente cambia aspetto
senza una decisione.

**Transizioni: registrate, non applicate.** `transizione` di scena accetta `none`,
`cross_dissolve`, `warm_fade`, `cut_on_motion`, `fade_black`. Il valore viene
registrato, mostrato nel pannello e **non** usato dal montaggio: in questa versione il
montaggio concatena le scene e applica solo la dissolvenza finale. Il piano di
composizione lo dichiara (`transizione.applicata_dal_montaggio: false`) e il manifest
del render porta `transition_applied: false`. Scrivere `cross_dissolve` è lecito, ma
non produce un cross-fade nel video.

---

## 6. Clip video: uso non distruttivo

Una clip da 10 s può essere usata intera, oppure per intervalli diversi in scene diverse, **senza duplicare il file**:

```json
{ "numero": 1, "durata_secondi": 3,  "materiale": "master_01_vela.mp4", "trim_in": 0, "trim_out": 3 }
{ "numero": 2, "durata_secondi": 7,  "materiale": "master_01_vela.mp4", "trim_in": 3, "trim_out": 10 }
```

Regole:
- senza `trim_in`/`trim_out` il materiale si usa dall'inizio per la durata richiesta;
- se l'intervallo è più **lungo** della scena, si usa la parte iniziale dell'intervallo;
- se è più **corto**, il materiale viene ripetuto per coprire i secondi (avviso, non errore);
- la velocità della clip **non** viene mai cambiata per adattarla alla durata;
- il file originale nel Vault non viene mai modificato.

---

## 7. Materiali: percorsi e riconoscimento automatico

Un Reel dichiara i materiali **per nome**, non per percorso. Da 3.6.22 il file può anche dire *dove* cercarli e *come* riconoscerli: è il blocco facoltativo `materiali`.

```json
"materiali": {
  "cartella": "~/Desktop/KORA_CAMPAGNA_VELA_2026/01_TEASER_IL_VENTO/materiali",
  "ricerca_automatica": true,
  "ricerca_ricorsiva": true,
  "associazione_automatica": true
}
```

| Chiave | Obbligatoria | Valori | Default | Cosa fa |
|---|---|---|---|---|
| `cartella` | no | percorso assoluto, relativo o con `~` | vuoto | il primo posto dove cercare |
| `ricerca_automatica` | no | `true` / `false` | `true` | oltre alla cartella dichiarata, guarda anche accanto al file JSON e nella cartella di lavoro |
| `ricerca_ricorsiva` | no | `true` / `false` | `true` | scende nelle sottocartelle (fino a 6 livelli) |
| `associazione_automatica` | no | `true` / `false` | `true` | assegna i materiali trovati alle scene; se `false` li importa soltanto |

### 7.1 Percorsi assoluti

`"cartella": "/Users/rapace/Desktop/KORA_CAMPAGNA_VELA_2026/01_TEASER_IL_VENTO/materiali"` — usato così com'è. Se la cartella non esiste, KORA lo dice e passa al passo successivo; non inventa un percorso simile.

### 7.2 Percorsi relativi e `~`

`~` vale la home reale dell'utente (`/Users/<nome>` su macOS), quindi `~/Desktop/…` funziona come nel Finder. Un percorso relativo (`"./materiali"`, `"materiali"`, `"../materiali"`) è risolto rispetto alla **cartella del file JSON**, che l'interfaccia comunica nel campo «Percorso del file JSON sul computer»; se quel percorso non è noto, rispetto alla cartella di lavoro dell'app. Le variabili d'ambiente (`$HOME`) vengono espanse.

### 7.3 Cartelle materiali: l'ordine di ricerca

Per ogni nome richiesto KORA prova, in quest'ordine, e si ferma al primo posto che risponde:

1. `materiali.cartella` dichiarata nel file;
2. sottocartella `materiali` accanto al file JSON;
3. cartella che contiene il file JSON;
4. cartella principale di lavoro salvata nelle impostazioni dell'app;
5. Media Vault, se esiste **un solo** asset con quel nome;
6. cartella scelta a mano nell'interfaccia (campo «Percorso materiali» o pulsante «Sfoglia cartella»).

Con `ricerca_automatica: false` restano solo il punto 1, il 5 e il 6. Le cartelle inesistenti non fermano nulla: vengono elencate fra gli avvisi.

### 7.4 Riconoscimento del nome

Tre livelli, dal più stretto al più largo:

1. **esatto** — `VELA 6.jpeg` trova `VELA 6.jpeg`;
2. **senza_maiuscole** — `vela 6.jpeg` trova `VELA 6.jpeg`;
3. **normalizzato** — accenti, spazi, underscore e trattini non contano: `Véla-6.jpeg`, `VELA_6.jpeg` e `VELA 6.jpeg` sono lo stesso nome.

Il nome esatto vince sempre. Se due file diversi sono ugualmente plausibili allo stesso livello, il nome resta **ambiguo**: nessuna associazione, l'ambiguità viene mostrata con i percorsi candidati. Non si rinomina e non si sposta nessun file: il Vault ne fa una copia di lavoro, l'originale resta dov'è.

### 7.5 Ricerca automatica e associazione automatica

La ricerca produce un **report** prima di importare: richiesti, individuati, mancanti, ambigui, duplicati (lo stesso nome in più cartelle), cartella effettivamente usata, scene associabili, durata prevista. Solo dopo si importa. L'associazione automatica assegna a ogni scena il materiale col suo nome; lo stesso file usato in più scene resta **un solo** asset, e ogni scena conserva il proprio `trim_in`/`trim_out`.

### 7.6 Autorizzazioni di macOS

KORA legge solo le cartelle che il sistema le concede. Se macOS nega l'accesso (Desktop, Documenti, iCloud Drive la prima volta), l'errore viene riportato così com'è e si risolve dalle **Impostazioni di Sistema → Privacy e sicurezza → Accesso completo al disco** oppure scegliendo una cartella già autorizzata. Nessun tentativo di aggirare i permessi, nessuna copia forzata.

### 7.7 Materiali mancanti

Un materiale non trovato non blocca l'importazione: il progetto nasce, la scena resta senza asset e il nome finisce nell'elenco. Dal pannello si può premere **Ricollega materiali mancanti** (`POST /api/projects/{id}/materiali/ricollega`) dopo aver messo i file nella cartella: KORA ricorda i nomi dichiarati e riabbina solo ciò che serve, senza ricreare il progetto.

### 7.8 Esempio JSON completo

```json
{
  "formato": "kora-reel/2",
  "progetto": {
    "titolo": "KORA — Teaser 01 — Il vento",
    "modalita_creativa": "CINEMATIC",
    "voiceover_abilitato": false,
    "fps": 25,
    "formato_video": "9:16"
  },
  "materiali": {
    "cartella": "~/Desktop/KORA_CAMPAGNA_VELA_2026/01_TEASER_IL_VENTO/materiali",
    "ricerca_automatica": true,
    "ricerca_ricorsiva": true,
    "associazione_automatica": true
  },
  "scene": [
    { "numero": 1, "durata_secondi": 3, "materiale": "master_01_vela.mp4", "trim_in": 0, "trim_out": 3, "movimento": "none" },
    { "numero": 2, "durata_secondi": 4, "materiale": "master_01_vela.mp4", "trim_in": 3, "trim_out": 7,
      "testi_schermo": [{ "testo": "Qualcosa sta cambiando.", "inizio": 0.5, "fine": 3.8 }] },
    { "numero": 3, "durata_secondi": 3, "materiale": "master_02_mare.mp4", "trim_in": 0, "trim_out": 3 },
    { "numero": 4, "durata_secondi": 4, "materiale": "VELA 6.jpeg" },
    { "numero": 5, "durata_secondi": 3, "materiale": "VELA 10.jpeg" },
    { "numero": 6, "durata_secondi": 3, "materiale": "master_02_mare.mp4", "trim_in": 3, "trim_out": 6 },
    { "numero": 7, "durata_secondi": 3, "materiale": "logo_kora.png", "outro": true }
  ]
}
```

Cinque materiali, sette scene, 23 secondi: è il file `docs/KORA_Teaser_01_Il_Vento_v2_FOTO.json`, quello usato per il collaudo.

### 7.9 Interfaccia

`/importa` offre: **Seleziona JSON**, campo **Percorso materiali**, **Sfoglia cartella** (elenco reale delle cartelle del computer), **Rileva automaticamente**, **Verifica materiali** (anteprima prima di importare), **Importa progetto**, **Ricollega materiali mancanti** e la **cartella principale di lavoro** nelle impostazioni. La verifica non crea progetti e non copia file: solo l'importazione tocca il Media Vault.

## 8. Intro e outro (operative dal 3.7.1)

Se abilitate, la loro durata **si aggiunge** alla durata delle scene e vengono montate
come scene vere (logo originale del Vault, eventuale testo); non vengono mai aggiunte scene non richieste. Per un teaser che finisce con il logo, la strada più sicura è una scena finale con `"outro": true` e `materiale: "logo_kora.png"`: entra nella timeline come tutte le altre.

La chiusura si può dichiarare in due modi, entrambi equivalenti:

- `"outro": true` nella scena finale;
- `"inquadratura": "outro_logo"` (senza il campo `outro`).

In chiusura il montaggio usa **sempre il logo originale KORA del Media Vault** (`LOGO KORA.PNG`), anche se la scena indica una copia: il logo è uno solo e non si rigenera. Il Controllo Qualità cerca il payoff `The Art of Being` in **uno qualsiasi** dei testi dell'ultima scena — sottotitolo, voce o `testi_schermo` — quindi un teaser muto con il payoff solo a schermo è corretto. Se manca, l'errore dice cosa aggiungere; se manca il logo nel Vault, dice quale file caricare.

---

## 9. Esempi

### 9.1 Reel narrativo (NARRATIVE)

```json
{
  "formato": "kora-reel/2",
  "progetto": {
    "titolo": "Scuola di vela — prima campagna",
    "modalita_creativa": "NARRATIVE",
    "voce": "tiziana",
    "voiceover_abilitato": true,
    "fps": 25,
    "formato_video": "9:16"
  },
  "scene": [
    { "numero": 1, "durata_secondi": 4, "materiale": "vela_01.mp4",
      "voce": "C'era un vento che nessuno aspettava.",
      "sottotitolo": "Un vento che nessuno aspettava",
      "inquadratura": "campo_ampio", "movimento": "none", "transizione": "warm_fade" },
    { "numero": 2, "durata_secondi": 5, "materiale": "vela_02.mp4",
      "voce": "Tre giorni, una barca, un equipaggio che impara insieme.",
      "sottotitolo": "Tre giorni, una barca, un equipaggio",
      "inquadratura": "piano_medio", "movimento": "slow_push_in" },
    { "numero": 3, "durata_secondi": 4, "materiale": "logo_kora.png",
      "voce": "The Art of Being.",
      "sottotitolo": "Scrivici per la lezione di prova",
      "inquadratura": "outro_logo", "movimento": "static_breathe",
      "transizione": "fade_black", "outro": true }
  ]
}
```

### 9.2 Reel cinematografico (CINEMATIC)

```json
{
  "formato": "kora-reel/2",
  "progetto": { "titolo": "Luce di novembre", "modalita_creativa": "CINEMATIC",
                "voiceover_abilitato": false, "formato_video": "4:5" },
  "audio": { "musica": { "brano": "Warm Ambient", "volume": 0.3 }, "ambienti": { "vento": 0.4 } },
  "scene": [
    { "numero": 1, "durata_secondi": 6, "materiale": "master_luce.mp4", "trim_in": 0, "trim_out": 6,
      "movimento": "none",
      "testi_schermo": [{ "testo": "Novembre, a Policoro.", "inizio": 0.5, "fine": 5.5 }] },
    { "numero": 2, "durata_secondi": 5, "materiale": "master_luce.mp4", "trim_in": 6, "trim_out": 10,
      "movimento": "none", "transizione": "none" }
  ]
}
```

### 9.3 Teaser (TEASER)

Il caso di collaudo reale: `docs/KORA_Teaser_01_Il_Vento_v2.json` — 5 scene, 23 s, due clip da 10 s usate a intervalli diversi + logo, nessun voiceover, tre testi a schermo.

| Intervallo | Visual | Testo |
|---|---|---|
| 0–3 s | `master_01_vela.mp4` (0–3) | — |
| 3–10 s | `master_01_vela.mp4` (3–10) | Qualcosa sta cambiando. |
| 10–16 s | `master_02_mare.mp4` (0–6) | Il vento ha una nuova direzione. |
| 16–20 s | `master_02_mare.mp4` (6–10) | 29 · 30 DICEMBRE 2026 |
| 20–23 s | `logo_kora.png` | The Art of Being. |

---

## 10. Retrocompatibilità

- I file `kora-reel/1` restano **validi**: vengono letti con le regole v2 (limiti nuovi, voce facoltativa, `titolo_schermo` convertito in testo temporizzato). L'esito lo dichiara.
- I progetti già importati non cambiano: le nuove informazioni (trim, testi, voiceover, formato) sono campi facoltativi con valori predefiniti innocui.
- Il vecchio `modalita: "AUTO"|"GUIDATA"` continua a essere la modalità di produzione; la modalità creativa si chiama `modalita_creativa`.
- **3.7.0** — i Reel importati possono essere prodotti in modalità «motore» (`POST /api/reel/{id}/produzione`): nessun agente creativo, nessuna rigenerazione di testi, materiali, durata o CTA.
- **3.7.5.1** — i file già importati con la 3.7.5 restano validi e **non cambiano aspetto**: il contrasto senza dichiarazione (`autorizzazione: ereditata`) si comporta come prima. Cambia solo ciò che il file dichiara esplicitamente (campi piatti conservati, `correzioni_automatiche: false` rispettato, `false`/`0` non sostituiti).

---

## 11. Checklist di validazione (da fare prima di consegnare un file)

1. `formato` = `kora-reel/2`.
2. `progetto.titolo` presente; `modalita_creativa` tra i cinque valori.
3. Scene da 1 a 30, numerate 1…n senza buchi.
4. Ogni `durata_secondi` tra 0,5 e 60; somma tra 3 e 180 s.
5. `fps` in {24, 25, 30, 60}; `formato_video` in {9:16, 4:5, 1:1, 16:9}.
6. Se `voiceover_abilitato` è `true`, ogni scena ha `voce` **oppure** almeno un testo a schermo.
7. Se `voiceover_abilitato` è `false`, `voce` può essere assente, `""` o `null`.
8. Ogni `testi_schermo[]` ha `testo`, `inizio` < `fine`, e `fine` ≤ durata della scena.
9. `trim_out` sempre maggiore di `trim_in`; i nomi dei materiali esistono nella cartella.
10. Nessuna scena con `movimento` o `transizione` inventati; per le clip già animate usa `none`.
11. Se il Reel finisce con la firma: ultima scena `outro: true`, `inquadratura: outro_logo`, `materiale` = logo originale.
12. In fondo alla risposta elenca i nomi esatti dei file da mettere nella cartella materiali.
13. L'ultima scena deve dichiarare la chiusura (`outro: true` o `inquadratura: outro_logo`) e contenere il payoff «The Art of Being.» almeno una volta, in un testo qualsiasi.
14. Se conosci il percorso sul computer, dichiaralo in `materiali.cartella` (assoluto o con `~`).
15. Se un nome esiste in due copie, scrivilo una volta sola: le copie le segnala KORA, non le sceglie.

---

## 12. Cosa l'app fa e cosa non fa ancora (dichiarato, non nascosto)

**Fa:** valida il file per intero; cerca e riconosce i materiali da solo (blocco `materiali`, cartelle vicine al JSON, cartella di lavoro, Media Vault, cartella scelta a mano) gestendo spazi, accenti, maiuscole, underscore e sottocartelle; importa nel Media Vault **senza rinominare**; crea il progetto con scene, tempi in frame, trim, testi e impostazioni audio; **disegna i testi a schermo** con tempi, posizione, font, colore, allineamento, spaziatura, opacità e dissolvenze; monta 1080×1920 a 25 fps con il logo originale; **verifica l'audio misurando l'energia** (LUFS/RMS, picco, silenzio, clip) e **si rifiuta di esportare un Reel muto** se il silenzio non è dichiarato; esegue un **preflight** prima del render; produce un **report QC con PASS / FAIL / WARNING / NOT TESTED**; in modalità «motore» non chiama nessun agente creativo.

**Non fa ancora** (e lo scrive nell'esito, senza fingere):

- il render lavora a **1080×1920 e 25 fps**: `4:5`, `1:1`, `16:9`, 24/30/60 fps sono validati ma **non resi**;
- l'**audio originale delle clip** non entra nel mix (si usa musica, ambienti, SFX e voiceover);
- **intro/outro dichiarate** nel blocco `progetto` non vengono montate automaticamente: per la chiusura si usa una **scena** con `outro: true` e il logo originale;
- **`scale_in`** è reso come dissolvenza con micro-slide;
- i testi vanno a capo automaticamente ma restano **massimo 4 righe** per segmento;
- il **voiceover** viene generato automaticamente se il JSON lo chiede e il profilo ha un Voice ID (3.7.1); se non c'è né file né Voice ID, il preflight blocca con il motivo;
- i **sottotitoli editoriali** sono disattivati per impostazione predefinita nella produzione da JSON (si attivano con `include_subtitles`);
- le **transizioni fra scene** (`cross_dissolve`, `warm_fade`, `cut_on_motion`, `fade_black`) sono registrate e dichiarate nel piano, ma il montaggio **non le applica**: l'unica dissolvenza è quella finale del Reel (3.7.5.1);
- `movimento` e `inquadratura` di scena sono conservati come indicazioni editoriali ma **non muovono il fotogramma**: il montaggio non rifà il movimento (Ken Burns) in questa versione;
- con `correzioni_automatiche: false` il contrasto è **misurato e dichiarato**, non corretto: un testo sotto soglia resta sotto soglia, e il QC lo dice (3.7.5.1).

---

## 13. Produzione da JSON (3.7.0)

Il flusso è esattamente questo, e nessun passaggio salta:

```
JSON → validazione → riconoscimento materiali → preflight → timeline
     → audio (piano + mix verificato) → render (video + testi) → QC → MP4 esportato
```

Comandi utili (host locale):

```
POST /api/reel/importa              file JSON + cartella materiali
POST /api/reel/{id}/preflight       cosa manca, prima di spendere tempo di render
POST /api/reel/{id}/produzione      monta, monta l'audio, renderizza, controlla, esporta
```

Il preflight blocca la produzione se: manca un materiale, un file è sparito dal disco, il voiceover è richiesto senza file **e** senza Voice ID, FFmpeg non è disponibile. Avvisa (senza bloccare) per: durata diversa dal dichiarato, testi oltre la scena, logo non montato in chiusura, firma sonora senza asset approvato, clip senza traccia audio.

### 13.1 Cosa fa la produzione da JSON dal 3.7.1

1. monta intro/outro **solo** se dichiarate, con ricalcolo dei tempi di tutte le scene;
2. genera il voiceover scena per scena (profilo → Voice ID → sintesi → misura durata → verifica spazio) e, se non ci sta, **propone l'estensione**;
3. misura il contrasto di ogni testo sui fotogrammi veri e disegna con lo stile scelto;
4. porta nel mix l'audio originale delle clip (`audio_originale`, `volume_originale`), segnalando le clip mute;
5. monta la **KORA Sonic Signature** se richiesta, riusando l'asset approvato (zero chiamate);
6. fa il QC completo (contrasto, firma, logo, audio, durata, testi) e scrive il manifest.

---

## 14. KORA Sonic Signature (3.7.1)

La firma vocale istituzionale non è un voiceover: è un asset del brand, approvato una
volta e riusato. Nel JSON:

```json
"audio": {
  "firma_vocale": {
    "abilitata": true,
    "profilo": "brando",
    "testo": "KORA. The Art of Being.",
    "usa_asset_approvato": true,
    "posizione": "outro",
    "volume": 0.9,
    "ducking_musica": true,
    "ingresso_secondi": 0.2,
    "dissolvenza_musica_sec": 0.8
  }
}
```

- spenta di default: un JSON che non la nomina **non** aggiunge firme vocali;
- `usa_asset_approvato: true` → riuso dalla libreria, nessuna chiamata a Cartesia;
- al suo ingresso la musica scende a 0,45 con rampe (`ducking_musica`);
- se la firma è più lunga dello spazio disponibile, il report propone l'estensione
  della scena finale: la voce **non** viene accelerata;
- nessuna trascrizione o sottotitolo automatico è generato per la sola firma.

Dettagli e procedura di approvazione: `docs/KORA_SONIC_SIGNATURE.md`.

---

## 15. Cartesia (voce)

Cartesia è l'unico motore vocale usato quando serve una voce KORA; dettagli tecnici in `docs/KORA_CARTESIA.md`. In sintesi: endpoint `/tts/bytes`, elenco `/voices`, modello configurabile (`sonic-3` predefinito, `sonic-3.6` selezionabile), velocità 0,6–1,5, cache SHA-256, retry controllati, errori tipizzati, scrittura atomica e verifica della durata. Se il voiceover è disattivato **non viene fatta alcuna chiamata** e il Reel esce con musica, ambienti e testi.
