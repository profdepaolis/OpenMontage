# AUDIT — la firma sonora nei progetti importati (3.7.5.1)

**Incarico**: capire perché, nel progetto «KORA — Teaser 02 — Il mare si impara»
(`prj_5a32d5e07a`), il pannello Voce vede la firma sonora presente e approvata, il
Mixer la vede assente, «Ascolta da sola» risponde *«la traccia «Firma sonora
istituzionale» non ha sorgenti in questo progetto»* e l'MP4 1080×1920 esce senza firma —
mentre il Teaser 01 la monta.

**Limiti rispettati in questa fase** (nessuna deroga):

| vincolo | stato |
|---|---|
| nessuna patch al codice dell'applicazione | rispettato: `kora_studio/**` non è stato toccato (`git status` pulito su quel percorso) |
| nessuna migrazione, nessun aggiornamento, nessuna installazione | rispettato |
| nessuna modifica ai progetti reali | rispettato: i dati reali non sono stati aperti; la fixture è una copia di laboratorio |
| firma approvata intoccata (testo, 2,586 s, Brando, SHA `d7d6ebae…52b2`) | rispettato: nessuna generazione, nessuna approvazione, nessun file toccato |
| zero chiamate a Cartesia | rispettato: nessuna funzione di sintesi è stata invocata; l'asset del brand, nel laboratorio, è un **file finto** dichiarato tale |
| nessuna alterazione del Teaser 01 e del backup `KORA_backup_3.7.5_20261218-222156` | rispettato: non sono stati aperti |
| nessuna cancellazione del progetto esistente | rispettato |

I quattro strumenti scritti per l'audit sono **di sola lettura**:

| strumento | che cosa fa |
|---|---|
| `tools/audit_3751/diagnosi_firma_catena.py` | percorre un JSON (o un progetto nel DB, in `mode=ro`) da `reel_spec.normalizza` al piano audio, al Mixer, alle impronte |
| `tools/audit_3751/confronta_firma_due_progetti.py` | mette quattro percorsi reali uno accanto all'altro (progetto dichiarato, progetto materializzato, import con e senza blocco) |
| `tools/audit_3751/impronte_firma.py` | misura se le impronte (render e mix) si accorgono della firma |
| `tools/audit_3751/raccolta_firma_mac.py` | **da eseguire sul Mac**: raccoglie i dati reali con `sqlite3 mode=ro`, senza importare l'applicazione e senza scrivere nulla |

---

## 1. Verdetto

Il difetto **non è uno solo**: sono quattro punti che si sommano, e il più
importante è una **regressione introdotta dalla 3.7.5** (la 3.7.5.1 non c'entra: in
quella zona il codice è identico).

1. **La regressione (causa principale).** Fino alla 3.7.4.3 `preferenze.firma()` leggeva
   `preferences.reel_spec.firma_vocale`. Dal commit `593d1ad` («3.7.5: Piano Effettivo
   di Composizione») legge **solo** `preferences.firma_vocale`, con la premessa che
   l'importazione (o la migrazione) abbia *materializzato* il valore. Per un progetto
   che dichiara la firma nel `reel_spec` ma non ha mai ricevuto quella materializzazione,
   la firma **sparisce in silenzio**: la decisione diventa «assente», il piano audio
   porta la traccia a volume 0, il Mixer non trova sorgenti, il render non monta nulla.
   Il Teaser 02 è esattamente questo caso: `reel_spec.firma_vocale.abilitata = true`,
   `preferences.firma_vocale` **mancante**.
2. **Il caso dei progetti nuovi.** Un JSON che non nomina `audio.firma_vocale` viene
   normalizzato in un blocco **esplicito** con `abilitata: false` (`reel_spec.py:474`),
   che l'importazione scrive nello stato: per quel progetto la firma non è «da decidere»,
   è «deciso: no». È il comportamento documentato dal 3.7.1 («spenta di default»), ed è
   il motivo per cui lo stesso UUID di JSON produce due Reel diversi a seconda di chi lo
   importa: chi lo dichiara, e chi no.
3. **L'interfaccia non offre il comando che servirebbe.** Non esiste, in tutta l'app,
   un interruttore *per progetto*: il pannello Voce mostra lo stato dell'**asset del
   brand** (`/api/brand/firma`), non la decisione del Reel. Da qui la contraddizione
   riferita — «presente e approvata» a sinistra, «assente» a destra — che è reale e
   corretta in entrambi i pannelli: parlano di due cose diverse.
4. **La diagnosi si contraddice e le impronte sono cieche.** Il preflight legge il
   `reel_spec`, la pipeline legge le preferenze (`production_json.py:501` contro
   `:643`); l'impronta del render non contiene **nessun** nodo audio e l'impronta del mix
   guarda solo testo, voce, durata e outro delle scene: cambiare la firma non rende
   obsoleto né il mix né l'MP4, e l'anteprima può riusare il mix vecchio dichiarandosi
   aggiornata.

**In una riga**: il Teaser 02 *chiede* la firma nel proprio `reel_spec`, ma da 3.7.5
quella dichiarazione non viene più letta e nessuno l'ha trasferita nello stato del
progetto; i progetti importati nella 3.7.5.1 da un JSON senza il blocco non la chiedono
affatto, perché il protocollo la spegne quando tace.

**Che cosa serve, in ordine di costo**: (a) riallineare lo stato del progetto esistente
dal suo stesso `reel_spec` — nessuna rigenerazione, nessuna chiamata, nessun Reel
rifatto da zero; (b) nei JSON nuovi, dichiarare il blocco (§9); (c) a software, un
ripiego esplicito su `reel_spec` e un interruttore per progetto (§10).

---

## 2. Il difetto riprodotto in laboratorio

Eseguito sulla copia reale dello stato del progetto (fixture `prj_5a32d5e07a_estratto.json`,
revisione 61) e sul JSON ricostruito del Teaser 02, con l'asset del brand **finto**
(dichiarato) presente su disco, così che la sola variabile sia la decisione.

```
.venv/bin/python tools/audit_3751/confronta_firma_due_progetti.py --out confronto_percorsi.json
```

| stadio | Teaser 02 reale | Teaser 02 materializzato | import 3.7.5.1 senza blocco | import 3.7.5.1 con blocco |
|---|---|---|---|---|
| `reel_spec.firma_vocale.abilitata` | **True** | True | False | True |
| `preferences.firma_vocale` presente | **False** | True | True | True |
| `preferences.firma_vocale.abilitata` | — | True | False | True |
| decisione `preferenze.firma` | **False** | True | False | True |
| · `da` | `assente` | `preferences.firma_vocale` | `preferences.firma_vocale` | `preferences.firma_vocale` |
| · `motivo` | «il progetto non chiede la firma sonora» | «asset approvato riusato: la firma si monta anche senza narrazione» | «firma disattivata nello stato del progetto» | «asset approvato riusato…» |
| piano audio · `richiesta` | **False** | True | False | True |
| piano audio · `volume` | **0.0** | 0.9 | 0.0 | 0.9 |
| asset del brand in cartella | presente | presente | presente | presente |
| Mixer · sorgenti | **0** | 1 | 0 | 1 |
| Mixer · messaggio | «la traccia «Firma sonora istituzionale» non ha sorgenti in questo progetto» | — | lo stesso messaggio | — |

Le tre colonne che contano:

* **colonna 1 = il difetto riferito**, riprodotto con i dati del progetto: la
  dichiarazione c'è, la decisione no.
* **colonna 2 = la prova che i dati bastano già**: passando lo *stesso* progetto per la
  materializzazione che la 3.7.5 usa all'importazione, la firma ricompare — un solo
  elemento (l'asset approvato, zero chiamate), nessuna modifica al JSON, nessuna nuova
  voce.
* **colonna 3 = il comportamento dei progetti nuovi**: non è una perdita durante
  l'importazione, è una scelta del protocollo scritta nello stato in modo esplicito, e
  quindi non recuperabile da sola.

Prova lunga (catena completa, stadio per stadio, con i motivi testuali):
`evidenze/firma/catena_teaser02.log` e `.json`.

---

## 3. La catena, stadio per stadio

| # | stadio | dove | che cosa fa | con il Teaser 02 |
|---|---|---|---|---|
| 1 | JSON in ingresso | `kora_studio/reel_spec.py` | legge `audio.firma_vocale` (o `firma_vocale` in testa) | il file ricostruito non ha né l'uno né l'altro |
| 2 | normalizzazione | `reel_spec.py:474` `_firma_vocale` | se il blocco manca, restituisce `normalizza_config({})` con `abilitata` **forzato a False** | `abilitata: false`, ma con testo, profilo, volume e posizione **già compilati** (effetto: sembra configurata) |
| 3 | preferenze dell'importazione | `api/app.py:1099-1144` | `prefs_extra` **non** contiene `firma_vocale`; la firma arriva solo da `materializza_stato_iniziale(prefs_extra, normalizzato)` | stato scritto con `firma_vocale.abilitata = false` |
| 4 | materializzazione | `piano_composizione.py:568` `valori_iniziali`, `:665` `materializza_stato_iniziale` | copia nel progetto i valori del JSON **solo se** presenti e solo dove la preferenza è assente | scrive `firma_vocale` (o lo salta, se il blocco è vuoto) |
| 5 | decisione | `preferenze.py:117` `firma()` | legge **soltanto** `preferences.firma_vocale`; se manca → `abilitata: False, da: "assente"` | (progetto reale) `da: "assente"` |
| 6 | piano audio | `piano_composizione.py:228` `audio_del_progetto` | `richiesta = f["abilitata"]`; se falsa → traccia `muto`, `volume 0`; dichiara `indipendente_dalla_voce: True` | `richiesta: false`, `muto: true` |
| 7 | Mixer | `mixer.py:246` `_piano_progetto`, `:333` `_sorgenti`, `:381` `ascolto` | risolve la firma con `sonic_signature.risolvi_per_reel(config)` **senza client**; senza `file_path` la traccia non ha sorgenti | «non ha sorgenti in questo progetto» |
| 8 | motore di produzione | `production_json.py:643-660`, `:733-741` | stessa decisione del Mixer; poi `render_mix` **sempre** ricostruito | mix senza firma |
| 9 | render del video | `director.py:2487` `render_preview`, `cinematic_editor.py:861` | il video riceve `audio_mix.wav`; la cache confronta scene, testi, tipografia, outro e `size:mtime` del mix | nessuna traccia della firma nella chiave |
| 10 | manifest e obsolescenza | `render_state.py:105` `impronta_progetto` | impronta di **ciò che finisce nel fotogramma**: timeline, testi risolti, impianto, outro, preset, fps | la firma non entra |
| 11 | pannello Voce | `VoiceDirectorPanel.tsx:462-540` | mostra `/api/brand/firma`: asset, approvazione, durata, impronta, testo | «presente / approvato / 2,586 s» — vero, ma del **brand** |

Il punto 5 è il nodo: fra lo stadio 4 (che sa leggere il `reel_spec`) e lo stadio 5
(che non lo legge più) c'è un solo passaggio, e per il Teaser 02 non è mai avvenuto.

---

## 4. Che cosa è cambiato fra la 3.7.4.3 e la 3.7.5 (e perché la 3.7.5.1 non c'entra)

```
git show b6a78b1:kora_studio/agents/preferenze.py        # 3.7.4.3
    reel_spec = prefs.get("reel_spec") or {}
    grezzo = reel_spec.get("firma_vocale")
    ...
    "da": "reel_spec.firma_vocale",

sed -n 117,151p kora_studio/agents/preferenze.py         # 3.7.5.1
    da = "preferences.firma_vocale"
    grezzo = prefs.get("firma_vocale")
    if not isinstance(grezzo, dict):  → abilitata False, da "assente"
```

* Il cambio è del commit **`593d1ad`** («3.7.5: Piano Effettivo di Composizione»), che
  rende lo stato persistente l'unica fonte delle decisioni — scelta giusta, ma senza
  riallineamento retroattivo dei progetti che dichiaravano la firma solo nel `reel_spec`.
* Il riallineamento esiste (`a474249`, `materializza_stato_iniziale`) e gira in **due
  soli** punti: l'importazione (`api/app.py:1144`) e la **migrazione dei testi**, che è
  un comando manuale con dry-run (`migrazione_testi.py:275 migra`, `:359`). Un progetto
  che non passa di lì conserva la dichiarazione e non la decisione.
* Fra 3.7.5 e 3.7.5.1 **la catena della firma non è cambiata affatto**:

```
git diff 96ab6d5..HEAD --stat -- kora_studio/agents/preferenze.py \
    kora_studio/agents/sonic_signature.py kora_studio/agents/piano_composizione.py \
    kora_studio/agents/mixer.py kora_studio/agents/production_json.py \
    kora_studio/reel_spec.py kora_studio/agents/director.py kora_studio/api/app.py
 → reel_spec.py +203 (stili dei testi, contrasto) · piano_composizione.py +31 · api/app.py +32
 → nessuna riga con «firma»
```

Dunque il difetto del Teaser 02 **non è causato dall'aggiornamento 3.7.5.1**: era già
così nella 3.7.5. È invece corretto dire che la 3.7.5.1 **non lo corregge**, e che un
progetto importato *oggi* da un JSON silenzioso nasce spento per progetto (§10, P2).

---

## 5. Teaser 01 e Teaser 02: che cosa li distingue davvero

Non è l'età del progetto, è **lo stato materializzato**:

| | Teaser 01 (funziona) | Teaser 02 (non funziona) |
|---|---|---|
| `preferences.firma_vocale` | presente con `abilitata: true` (oppure lo diventa al primo salvataggio) | **assente** |
| `preferences.reel_spec.firma_vocale` | presente | presente, `abilitata: true` |
| chi decide, dal 3.7.5 | `preferences.firma_vocale` → sì | `preferences.firma_vocale` → «assente» → no |
| esito | firma montata, Mixer con sorgente | traccia muta, nessuna sorgente |

Sul Mac questa differenza si legge in due secondi, con il raccoglitore (§12):
`preferences.firma_vocale`, `stato_iniziale.chiavi` (se contiene `firma_vocale`, la
materializzazione è avvenuta) e `created_at`/`updated_at` rispetto alla data
dell'aggiornamento.

---

## 6. Le cause, in ordine di responsabilità

| # | causa | gravità | dove |
|---|---|---|---|
| **C1** | `preferenze.firma()` non legge più il `reel_spec` e nulla garantisce che lo stato sia stato materializzato: la dichiarazione del progetto viene ignorata **in silenzio** | **alta** (regressione 3.7.5) | `preferenze.py:117-151` (commit `593d1ad`) |
| **C2** | un JSON silenzioso diventa `abilitata: false` **esplicito**, e la materializzazione lo scrive: la scelta diventa irreversibile senza intervento | media (di progetto) | `reel_spec.py:474-480`; `piano_composizione.py:568-628` |
| **C3** | nessun comando *per progetto* per accendere/spegnere la firma; il pannello Voce mostra l'asset del brand e sembra dire il contrario del Mixer | **alta** (usabilità e diagnosi) | `VoiceDirectorPanel.tsx:462-540`; API solo `/api/brand/firma*` |
| **C4** | preflight e pipeline leggono fonti diverse (`reel_spec` contro `preferences`): possono dire cose opposte | media | `production_json.py:501` contro `:643` |
| **C5** | nella produzione da JSON la firma riceve il **client Cartesia** (`risolvi_per_reel(firma_cfg, client=client)`), e il preflight promette «verrà generata»: se l'asset approvato manca, si spende e si genera una firma nuova | **alta** (spesa e identità del brand) | `production_json.py:588-590`, `:647`, `:513-524` |
| **C6** | impronte cieche all'audio: `render_state.impronta_progetto` senza nodi audio, `KoraDirector.audio_signature` senza firma, anteprima con `size:mtime` del mix | media | `render_state.py:105-157`; `director.py:2314`; `cinematic_editor.py:986-990` |
| **C7** | il messaggio del Mixer dice l'effetto («non ha sorgenti») e non la causa («il progetto non chiede la firma» / «l'asset manca») | bassa | `mixer.py:381-388` |
| **C8** | `forza_firma` è un parametro mai usato in `produci_da_json` | cosmetico | `production_json.py:550` |

### 6.1 L'indipendenza dalla voce: verificata, e funziona

Una delle ipotesi da escludere era che la firma sparisse perché il voiceover è spento.
Non è così, e la catena lo dichiara in tre punti:

* `preferenze.firma()` non consulta la voce (`indipendente_dalla_voce: True`);
* `audio_del_progetto` mette in muto **solo** la traccia `voce` quando la narrazione è
  spenta, e la firma segue la propria decisione;
* `director.firma_per_piano` è chiamato **fuori** dal ramo del voiceover
  (`director.py:1966`), ed è proprio la correzione introdotta nella 3.7.4.3.

Prova: nel percorso «import 3.7.5.1 con blocco» il piano contiene
`voce: muto (narrazione spenta)` **e** `firma: richiesta, volume 0.9`, senza conflitti
(`evidenze/firma/correzione_json_proposta.log`). L'unico caso in cui la firma viene
zittita di proposito è `preferences.senza_audio` (silenziamento totale), e il conflitto è
dichiarato invece che nascosto (`piano_composizione.py:243-251`).

### 6.2 Le impronte e la cache dell'anteprima

Misura (`evidenze/firma/impronte_firma.log`), stessi dati, solo la firma cambia:

```
JSON senza audio.firma_vocale     piano: richiesta False · impronta render 80646e86… · impronta mix 4ad6da86b807b750
JSON con audio.firma_vocale       piano: richiesta True  · impronta render 80646e86… · impronta mix 4ad6da86b807b750
il piano cambia : True
impronta render cambia : False
impronta mix cambia    : False
```

Conseguenze concrete:

* **MP4 dichiarato aggiornato** anche se la firma è stata accesa dopo: `render_manifest.json`
  non contiene audio, quindi il badge «aggiornato» resta, e il file vecchio continua a
  passare per il video del progetto.
* **Mix riusato**: `audio_state()` considera valido il mix confrontando
  `audio_signature` (testo, voce, durata, outro delle scene) e non il piano audio; se la
  firma viene accesa senza rigenerare l'audio, l'anteprima usa il mix **vecchio** con
  `audio_sig = size:mtime` invariato, e la cache dell'anteprima risponde comunque
  «anteprima aggiornata».
* **Mix ricostruito, anteprima no**: se il mix viene rigenerato, `mtime` cambia e la
  cache si invalida — ma solo per caso, non perché la firma sia nella chiave.

Per il Teaser 02 questo non è la causa del difetto (la firma non è mai entrata nel
piano), ma lo diventa appena si accende: senza C6 la correzione sembrerebbe «non
funzionare» per qualche minuto, con il vecchio MP4 ancora in vetrina.

---

## 7. Perché il pannello Voce e il Mixer dicono cose opposte

Sono due letture diverse, entrambe vere:

* il **pannello Voce** legge `/api/brand/firma` → `sonic_signature.stato()`: parla
  dell'**asset del brand** (esiste, è approvato, dura 2,586 s, impronta `e55e5589…`).
  Non dice nulla su questo Reel;
* il **Mixer** legge `preferenze.firma(preferences)` → parla della **decisione del
  progetto**, ed è quella che finisce nel mix.

La contraddizione è quindi un difetto di interfaccia (C3): manca la riga che dovrebbe
dire «in questo Reel: sì / no» e il comando per cambiarla.

Nota di cautela: nel pannello esiste un pulsante **«genera una variante»**
(`VoiceDirectorPanel.tsx:489`), che **spende** una sintesi Cartesia. In questa fase non
va premuto: è l'unico elemento dell'interfaccia che può chiamare Cartesia per la firma.

---

## 8. La correzione del JSON (proposta, non applicata)

Se il JSON deve chiedere la firma, il blocco è questo — valori **approvati**, nessun
parametro nuovo:

```json
{
  "audio": {
    "firma_vocale": {
      "abilitata": true,
      "profilo": "brando",
      "testo": "Kora. The Art of Being.",
      "usa_asset_approvato": true,
      "posizione": "outro",
      "volume": 0.9,
      "ducking_musica": true,
      "ingresso_secondi": 0.2,
      "dissolvenza_musica_sec": 0.8,
      "velocita": 0.88
    }
  }
}
```

Verificato sulla catena reale (`evidenze/firma/correzione_json_proposta.log`):

```
problemi del protocollo: []
avvisi del protocollo: []
normalizzato.firma_vocale.abilitata: True
preferences.firma_vocale.abilitata: True
stato_iniziale.chiavi: ['firma_vocale', 'musica', 'outro_testi', 'tipografia.globale.contrasto']
decisione: True | asset approvato riusato: la firma si monta anche senza narrazione
piano firma: richiesta True, volume 0.9, muto False
voce: muto (narrazione spenta)     ← indipendenza confermata
conflitti: []
```

Il file completo corretto è `evidenze/firma/teaser02_contratto_corretto.json`
(SHA-256 `ca37bd1b…8a839a`, 2 751 byte): è il JSON del Teaser 02 **più il solo blocco**,
niente altro cambiato.

Due precisazioni che evitano errori costosi:

* **`velocita: 0.88`** è il valore approvato. Il Teaser 01 dichiarava `0.98`: non è un
  errore bloccante — con `usa_asset_approvato: true` e lo stesso testo l'asset viene
  riusato e la differenza è **dichiarata** nel manifest (`parametri_diversi`) — ma è una
  discrepanza inutile da portarsi dietro;
* **nessuna rigenerazione**: con l'asset approvato presente e lo stesso testo,
  `sonic_signature.risolvi_per_reel` restituisce `riuso: True, chiamate_api: 0`. La
  firma ufficiale non viene riscritta.

Per il **progetto già esistente** (Teaser 02) il JSON non serve: la dichiarazione è già
nel suo `reel_spec`. Serve riallineare lo stato — un'operazione che oggi non esiste come
comando e che la proposta P1/P2 (§10) introduce. In alternativa, e solo dopo
autorizzazione, si può importare il JSON corretto come progetto **nuovo** e lasciare
intatto quello vecchio (nessuna cancellazione).

---

## 9. Proposta d'intervento software (da approvare; nulla è stato applicato)

Ordine di priorità: prima la sicurezza, poi la correttezza, poi l'usabilità.

### P1 — Ripiego esplicito, mai silenzioso (`preferenze.firma`)

```python
# proposta, non applicata
da = "preferences.firma_vocale"
grezzo = prefs.get("firma_vocale")
if not isinstance(grezzo, dict):
    archiviato = (prefs.get("reel_spec") or {}).get("firma_vocale")
    if isinstance(archiviato, dict) and archiviato:
        grezzo = archiviato
        da = "reel_spec.firma_vocale (non materializzato)"
```

* il progetto **dichiarato** torna a contare, e la provenienza è scritta (`da`);
* nessuna scrittura implicita: lo stato si riallinea con un comando esplicito (P2);
* retrocompatibile: dove `preferences.firma_vocale` c'è, non cambia nulla;
* test: il caso del Teaser 02 (fixture reale) deve passare da `abilitata: false` a `true`
  **senza** toccare il database.

### P2 — Riallineamento dello stato, esplicito e verificabile

* comando di manutenzione `kora manutenzione --riallinea-stato [--progetto …]`, con
  **dry-run** predefinito, backup verificato prima di scrivere, e una revisione per
  progetto (come `migrazione_testi`);
* riusa `materializza_stato_iniziale(prefs, prefs["reel_spec"])`: nessuna nuova logica;
* **non** tocca asset, voce, materiali, testi, durate; **zero** chiamate di rete;
* il giornale dichiara per ogni progetto le chiavi materializzate (`firma_vocale`, …).

### P3 — Un interruttore per progetto, che non genera nulla

* nel Mixer (traccia «Firma sonora istituzionale») e nel pannello Voce, una riga:
  **«In questo Reel: sì / no»** con due pulsanti;
* l'azione scrive solo `preferences.firma_vocale.abilitata` (+ i parametri di
  provenienza) e crea una revisione `Mixer 3.7.6 — firma nel progetto`;
* endpoint nuovo, per progetto: `PATCH /api/projects/{id}/firma` con
  `{"abilitata": bool, "usa_asset_approvato": true}`;
* sotto il pulsante, una riga fissa: **«usa l'asset approvato · 0 chiamate · nessuna
  nuova voce»**, e il pulsante che genera varianti resta separato e dichiarato;
* requisito dell'utente soddisfatto: si accende/spegne **senza** produrre una voce.

### P4 — Preflight e pipeline dalla stessa fonte; niente spesa implicita

* `production_json.preflight` legge `preferenze.firma(proj["preferences"])`, come la
  pipeline e come il Mixer;
* la firma nel render usa **`client=None`** (riuso o niente), come già fa
  `director.firma_per_piano`: la garanzia «zero chiamate» diventa strutturale e non un
  effetto collaterale della presenza dell'asset;
* il testo del preflight non promette più «verrà generata»: se l'asset manca, lo dice e
  indica dove approvarlo (o dove generarlo **a mano**, con un pulsante che lo dichiara);
* `forza_firma` rimosso o usato.

### P5 — Le impronte vedono l'audio

* `KoraDirector.audio_signature`: aggiungere il piano audio (traccia firma: `richiesta`,
  `file`, `volume`, `start_sec`; musica; ambienti; clip) — così cambiare la firma
  invalida il mix e la cache dell'anteprima;
* `render_state.impronta_progetto`: aggiungere un nodo `audio` con l'impronta del piano
  audio effettivo — così un MP4 senza firma non passa per aggiornato;
* nessun effetto sulla timeline: cambia solo ciò che rende obsoleto.

### P6 — Il pannello Voce dice anche la verità del progetto

* due blocchi distinti: **«Asset del brand»** (quello di oggi) e **«In questo Reel»**
  (decisione, provenienza `da`, motivo, e il comando di P3);
* se i due divergono, la divergenza si mostra invece di confondere: «richiesta dal
  proyecto ma asset non approvato», «asset approvato ma non richiesto in questo Reel».

### P7 — Messaggi che spiegano

* `mixer.ascolto`: quando la traccia non ha sorgenti, aggiungere `motivo` della
  decisione (`preferenze.firma(...)["motivo"]`) e il percorso di riallineamento;
* `evidenze`: la risposta API espone già `da`/`motivo` — il frontend li mostra.

### P8 — Protocollo dei nuovi JSON (comportamento richiesto dall'utente)

Requisito: «la firma deve essere richiamabile automaticamente nei nuovi Reel anche con
voiceover disabilitato, rispettando le impostazioni esplicite».

Tre opzioni, in ordine di invasività crescente — la scelta è del committente:

| opzione | comportamento | rischio |
|---|---|---|
| **A. solo documento** | il protocollo resta «spenta se tace»; ChatGPT la dichiara sempre nel JSON | nessun rischio, ma dipende dal modello |
| **B. preferenza dell'app** | in Impostazioni: `firma_nuovi_progetti: true/false` (default `true`); all'importazione, **se il JSON tace**, si materializza quel valore invece di `false`; un `abilitata: false` esplicito vince sempre | basso: tocca solo il default, non i progetti esistenti |
| **C. sempre accesa** | ogni Reel nuovo monta la firma salvo `abilitata: false` esplicito | medio: cambia l'audio di tutti i Reel nuovi, anche dove non serve |

Raccomandazione: **B**, con l'interruttore di P3 per il singolo Reel e la dichiarazione
nel `MANIFEST` di ogni render (assente / riusata / disattivata dal progetto).

---

## 10. Piano di collaudo e criteri di accettazione

### 10.1 Prove automatiche (macchina, prima del pacchetto)

| # | prova | criterio |
|---|---|---|
| T1 | `preferenze.firma` su fixture Teaser 02 (rev 61) | `abilitata: true`, `da` che cita `reel_spec`, **zero** scritture |
| T2 | stessa fixture con `preferences.firma_vocale.abilitata = false` esplicito | `abilitata: false` (l'esplicito vince sempre sul ripiego) |
| T3 | import di un JSON senza blocco, con preferenza dell'app B | `firma_vocale.abilitata` = valore della preferenza; con `abilitata: false` nel JSON → `false` |
| T4 | comando di riallineamento in dry-run | nessun file, nessun DB modificato (sha256 del DB invariato) |
| T5 | comando di riallineamento con `--applica` | preferenze con `firma_vocale`, revisione creata, backup verificato, giornale leggibile |
| T6 | `PATCH /api/projects/{id}/firma` | cambia solo `firma_vocale`, crea revisione, **0** chiamate Cartesia (client mai costruito) |
| T7 | preflight contro pipeline | stesso esito sulla firma in 4 scenari (assente / disattivata / approvata / non approvata) |
| T8 | impronte | accendere la firma cambia `audio_signature` **e** `impronta_progetto`; il mix è dichiarato obsoleto |
| T9 | `mixer.ascolto` | con firma richiesta e asset presente → 1 sorgente; senza → messaggio con il motivo |
| T10 | non regressione | Teaser 01 (`prj_5a32d5e07a`-style prefs completi) esce identico: stesse impronte, stesso mix |

### 10.2 Collaudo sul Mac (lo esegue l'utente, sotto supervisione di ChatGPT)

1. lettura dello stato attuale con il raccoglitore (§12) → **fotografia**;
2. riallineamento in dry-run: nessuna modifica, si legge solo il piano;
3. riallineamento applicato (solo dopo autorizzazione): `preferences.firma_vocale`
   presente, `abilitata: true`, revisione nuova, **Teaser 02 non ricreato**;
4. anteprima: la traccia firma ha una sorgente, «Ascolta da sola» produce un file;
5. produzione: MP4 1080×1920 con la firma a fine Reel, voce narrante ancora spenta;
6. verifica sul manifest del render: `firma: riusata`, `chiamate_api: 0`, parametri
   dichiarati;
7. controllo dell'asset: SHA-256 ancora `d7d6ebae…52b2`, durata 2,586 s, data di
   modifica invariata.

### 10.3 Criteri di accettazione

* il Teaser 02 monta la firma **senza** essere reimportato, rinominato o cancellato;
* la firma ufficiale **non** viene rigenerata: SHA-256 e data di modifica invariati;
* **zero** chiamate a Cartesia durante tutto il collaudo;
* il voiceover resta spento e non viene chiesto nulla a Cartesia per la narrazione;
* il pannello Voce e il Mixer **concordano** sulla decisione del progetto, e la
  divergenza con l'asset del brand è dichiarata;
* accendere o spegnere la firma nel pannello non produce audio nuovo, non rigenera la
  voce e crea una revisione tracciata;
* il Teaser 01 esce **identico** (impronte e file);
* un MP4 prodotto senza firma non può essere dichiarato aggiornato quando la firma è
  accesa;
* l'anteprima non riusa un mix privo di firma quando la firma è richiesta;
* il pacchetto 3.7.5.1 resta sigillato: zip `35ddfe39…f83de18` (3 556 103 byte), nessun
  file toccato; questo audit è un **addendum**, non parte dell'archivio.

---

## 11. Che cosa resta da confermare sul Mac (e come)

| domanda | perché conta | comando |
|---|---|---|
| `preferences.firma_vocale` del Teaser 02 esiste? con quale `abilitata`? | distingue C1 (stato mai materializzato) da «stato scritto a false» | §12, sezione `firma` del rapporto |
| `stato_iniziale.chiavi` contiene `firma_vocale`? | dice se la materializzazione è mai avvenuta per quel progetto | §12 |
| quando è nato il progetto (`created_at`) rispetto all'aggiornamento 3.7.5? | conferma la storia «importato prima della 3.7.5» | §12 |
| `preferences.firma_vocale` del Teaser 01 | conferma la differenza con il Teaser 02 | §12 |
| l'asset ha ancora SHA `d7d6ebae…52b2`? | la firma approvata deve essere intatta | §12 |

---

## 12. Comandi di sola lettura per il Mac

Nessuno di questi comandi avvia l'applicazione, chiama Cartesia, migra, installa o
scrive: il database è aperto in `mode=ro`, i file sono solo letti.

**1. Raccogliere tutto in un file da rimandare** (dalla cartella dell'applicazione, cioè
quella che contiene `kora_studio/` e `kora_data/`):

```bash
cd ~/kora            # ← la cartella dell'applicazione sul Mac
.venv/bin/python tools/audit_3751/raccolta_firma_mac.py --out ~/Desktop/kora_firma.json
shasum -a 256 ~/Desktop/kora_firma.json
```

Se la cartella `tools/audit_3751/` non c'è (installazione 3.7.5 senza gli strumenti di
questo audit), il comando alternativo è la lettura diretta qui sotto.

**2. Lettura diretta, senza toccare nulla** (macOS ha `python3`):

```bash
cd ~/kora
python3 - <<'ZZZ'
import json, sqlite3, hashlib
from pathlib import Path
dati = Path("kora_data")
conn = sqlite3.connect(f"file:{dati/'kora_studio.db'}?mode=ro", uri=True)
conn.row_factory = sqlite3.Row
for r in conn.execute("SELECT id,title,current_version,created_at,updated_at,preferences_json FROM projects"):
    p = json.loads(r["preferences_json"] or "{}")
    f = p.get("firma_vocale") or {}
    rs = (p.get("reel_spec") or {}).get("firma_vocale") or {}
    print(r["id"], "|", r["title"], "| rev", r["current_version"])
    print("   creato", r["created_at"], "aggiornato", r["updated_at"])
    print("   preferences.firma_vocale:", {k: f.get(k) for k in ("abilitata","profilo","testo","volume","velocita")} if f else "ASSENTE")
    print("   reel_spec.firma_vocale  :", {k: rs.get(k) for k in ("abilitata","profilo","testo","velocita")} if rs else "assente")
    print("   stato_iniziale.chiavi   :", (p.get("stato_iniziale") or {}).get("chiavi"))
    print("   voiceover_abilitato:", p.get("voiceover_abilitato"), "| senza_voce:", p.get("senza_voce"))
conn.close()
meta = dati/"brand"/"sonic_signature"/"meta.json"
print("\nasset del brand:", json.loads(meta.read_text()) if meta.is_file() else "meta.json ASSENTE")
if meta.is_file():
    f = Path(json.loads(meta.read_text()).get("file", ""))
    if f.is_file():
        print("sha256:", hashlib.sha256(f.read_bytes()).hexdigest(), "byte:", f.stat().st_size)
ZZZ
```

**3. Gli artefatti del progetto** (mix, manifest e MP4, con date e dimensioni):

```bash
cd ~/kora/kora_data/projects/prj_5a32d5e07a
ls -l audio_mix.wav audio_mix.json render_manifest.json *.mp4 2>/dev/null
shasum -a 256 audio_mix.wav 2>/dev/null | cut -c1-64
```

**4. Cosa rimandare**: `~/Desktop/kora_firma.json` (o l'uscita del comando 2), l'uscita
del comando 3, e la data dell'aggiornamento a 3.7.5 (`ls -ld ~/KORA_backup_3.7.5_*`
basta). Con questi tre elementi la diagnosi si chiude: si saprà se il Teaser 02 è il caso
C1 (dichiarato e mai materializzato) o un caso diverso, e il riallineamento si potrà
proporre con i numeri davanti.

---

## 13. Allegati

Tutti in `consegna_3.7.5.1/evidenze/firma/` (SHA-256 calcolati sui file depositati):

| file | byte | SHA-256 |
|---|---|---|
| `confronto_percorsi.log` | 2083 | `d9e71f16928addad50fefe0a6703ffb32557d5e4f7a9830377e28c77a1e3d6ef` |
| `confronto_percorsi.json` | 3725 | `780bd06faecf766e797f5ac7e74723d2bb521bcf6f15c3cdce72168d04b01da3` |
| `catena_teaser02.log` | 3040 | `8d64981e3f7c7ddedc54bda6ead0ae1501650cb02445c7c936ad70b1f25791b6` |
| `catena_teaser02.json` | 4923 | `f729d93fee44e540b720dd9a3f1ff46c61ee7648466082e78e0e4a7b9125d23c` |
| `impronte_firma.log` | 719 | `7eab2b6524518270d3d7543563258c74cd09f5dc1fedec71b2ad64c1a96d508d` |
| `correzione_json_proposta.log` | 502 | `ba6061d1a1d0272be69076803d5b852263406eefaf304a05b3f106900deb4ab6` |
| `teaser02_contratto_corretto.json` | 2751 | `ca37bd1bb05d524d14a0bbad4682aff2009f34e87d2e5840fe19d4e2558a839a` |

Strumenti (in `tools/audit_3751/`, sola lettura):

| file | SHA-256 |
|---|---|
| `diagnosi_firma_catena.py` | `30ad177f0d33252e0197753e8d887473531333e9f9ca7bd6263cd6c0e684c160` |
| `confronta_firma_due_progetti.py` | `227b500abf29183cb47730faf02fa9a8df53adadba9302b65dc66bdcd41a812a` |
| `impronte_firma.py` | `c98443348785c87f9e1c5931290046d6c046ba6e363dcc1e8a9c7d897d963b1b` |
| `raccolta_firma_mac.py` | `9f7584264d30f2037019d067b558184d0516427db173c1ab29865bc123f792c6` |

> Le impronte degli strumenti sono state ricalcolate **dopo** l'ultima modifica; se un
> file viene toccato, le due righe sopra vanno rigenerate (`shasum -a 256 tools/audit_3751/*.py`).

Verifica, dalla cartella del repository:

```bash
shasum -a 256 consegna_3.7.5.1/evidenze/firma/* tools/audit_3751/*.py
shasum -a 256 consegna_3.7.5.1/KORA_3.7.5.1_aggiornamento_macOS_Intel.zip   # 35ddfe39…f83de18
```

---

## 14. Conferma dei limiti

* `kora_studio/**` **non** è stato modificato: nessuna patch, nessun test alterato.
* Nessun progetto reale è stato aperto, migrato o salvato; la fixture è una copia.
* Il backup `~/KORA_backup_3.7.5_20261218-222156` non è stato toccato.
* La firma approvata non è stata rigenerata, riapprovata, sostituita né sovrascritta:
  nel laboratorio l'asset è un file **finto** in `/tmp`, dichiarato nel proprio
  `meta.json`.
* Nessuna chiamata di rete è stata effettuata dalle prove: `risolvi_per_reel` **non** è
  stato chiamato dal confronto (solo `asset_attuale`, che legge un file), e la produzione
  non è stata eseguita.
* Il pacchetto 3.7.5.1 resta **sigillato**: zip, installer, manifest e documenti `00`–`11`
  invariati. Questo documento e le sue evidenze sono un **addendum** depositato accanto
  all'archivio.
* La 3.7.5 resta la baseline ufficiale; la 3.7.5.1 **non** è dichiarata stabile.
