# FASE 0 — Specifica dei contratti

**Documento**: 02 di 09 · **Versione**: 1.0 · **Data**: 19 novembre 2026
**Pacchetto**: `kora_studio/core/` · **Versione del nucleo**: `fase0/1`
**Ambito**: F0.1 Impronte e manifest · F0.2 Resolver e firme · F0.3 Timeline canonica · F0.4 Contratto testuale

Ogni contratto ha un **identificativo di protocollo versionato**. Un dato che entra in
questi moduli porta con sé la versione dello schema con cui è stato prodotto: nessun
consumatore deve indovinare quale forma sta leggendo.

| Protocollo | Modulo | Cosa governa |
|---|---|---|
| `kora-impronte/1` | `impronte.py` | identità dei nodi e propagazione dell'invalidazione |
| `kora-export-manifest/1` | `manifest_export.py` | tracciabilità di un file esportato |
| `kora-firma-resolver/1` | `firma_resolver.py` | quale firma sonora viene montata, e con quale diritto |
| `kora-timeline/1` | `timeline.py` | base temporale unica del Reel |
| `kora-elemento-testo/1` | `elemento_testo.py` | elemento testuale canonico |

---

## 1. F0.1 — Impronte (`kora-impronte/1`)

### 1.1 Il problema che chiude

La baseline calcola **un solo hash per progetto** (`render_state.impronta_progetto`).
Conseguenza: cambiare una virgola in un testo invalida anche il mix, e non si può sapere
quale artefatto va rifatto; viceversa un export può essere registrato con la revisione
«corrente» mentre il file appartiene a un'altra (anomalia A.4 dell'audit).

### 1.2 Nodi e dipendenze

```
testi ─┐
video ─┼─► piano ─► anteprima ─┬─► render ─► export
audio ─┘                       └─► mix ─────┘
```

| Nodo | Dipende da | Se cambia, invalida (propagato) |
|---|---|---|
| `testi` | — | testi, piano, anteprima, render, export |
| `video` | — | video, piano, anteprima, render, export |
| `audio` | — | audio, piano, anteprima, **mix**, render, export |
| `piano` | testi, video, audio | piano, anteprima, render, export |
| `anteprima` | piano | anteprima, render, export |
| `mix` | audio | mix, render, export |
| `render` | piano, anteprima, mix | render, export |
| `export` | render | export |

Il **mix non dipende dai testi**: una correzione tipografica non obbliga a rimixare
l'audio. È il caso d'uso che ha motivato il contratto.

### 1.3 API

```python
canonico(dati) -> str          # JSON canonico: chiavi ordinate, separatori fissi
impronta(dati) -> str          # sha256 del canonico, esadecimale minuscolo
nodo_testi(elementi) -> dict
nodo_video(scene) -> dict
nodo_audio(firma=None, *, voiceover=None, musica=None, ambienti=None) -> dict
nodi_da_progetto(project, *, elementi=None, firma=None, …) -> dict
calcola(nodi_base, *, extra=None) -> dict
invalidati(precedenti, attuali) -> dict   # diretti / propagati / invariati / tutti
prodotti_da_rifare(nodi) -> list[str]     # ordine canonico, senza duplicati
revisione_necessaria(precedenti, attuali) -> dict  # {nuova, motivo, nodi, prodotti}
panoramica() -> dict                      # grafo e prodotti, per GUI e documentazione
```

`calcola` restituisce, per ogni nodo, `impronta`, `impronta_payload`, `dipende_da` e
`impronta_progetto`: l'impronta del progetto è l'impronta delle impronte dei nodi, quindi
cambia se e solo se cambia un nodo.

### 1.4 Regole

* **Nessuna revisione senza modifiche**: `revisione_necessaria` restituisce `nuova: False`
  quando le impronte coincidono, e cita il motivo.
* **Dipendenti inclusi sempre**: `invalidati` calcola la chiusura transitiva, non solo il
  nodo toccato (collaudo obbligatorio n. 1).
* **Sola lettura**: `nodi_da_progetto` non modifica il progetto ricevuto.

---

## 2. F0.1 — Manifest di export (`kora-export-manifest/1`)

### 2.1 Il problema che chiude

Un file esportato non dichiarava da dove veniva: quali revisioni, quali impronte, quali
asset (e con quale contenuto) erano stati usati. Un asset sostituito dopo l'export non era
riconoscibile.

### 2.2 Struttura

```json
{
  "protocollo": "kora-export-manifest/1",
  "generato_il": "2026-11-19T10:00:00+00:00",
  "export": {"file": "…/export.mp4", "esiste": true, "dimensione": 123, "sha256": "…"},
  "revisioni": {"corrente": 7, "generazione": 6, "export": 6},
  "revisioni_distinte": true,
  "impronte": {"protocollo": "kora-impronte/1", "nodi": {…}, "impronta_progetto": "…"},
  "impronta_render": "…",
  "asset": [{"ruolo": "firma", "file": "…", "esiste": true, "sha256": "…", "dimensione": 456}],
  "misure": {"w": 1080, "h": 1920, "fps": 25, "frame": 625, "durata_sec": 25.0},
  "note": null,
  "limiti": ["nessuna misura dichiarata: il manifest non inventa metadati"]
}
```

**Tre revisioni distinte**: `corrente` (progetto), `generazione` (render), `export`
(file). Se coincidono il manifest lo dice (`revisioni_distinte: false`) invece di
far credere che un file vecchio sia la revisione attuale.

### 2.3 API

```python
sha_file(percorso, *, blocco=1 MiB) -> str
costruisci(*, export_file, revisioni, impronte, asset=(), impronta_render=None,
           misure=None, note=None, adesso=None, calcola_hash_export=True) -> dict
scrivi(manifest, percorso) -> dict      # scrive e restituisce lo sha del file scritto
leggi(percorso) -> dict                 # {"errore": …} se illeggibile, mai eccezioni
verifica(manifest, *, verifica_asset=True) -> dict
stato(manifest, impronta_render_attuale) -> dict   # fresco | obsoleto | sconosciuto
riepilogo(manifest) -> dict
```

`verifica` controlla campi obbligatori, esistenza e hash dell'export e **di ogni asset**;
`ok` è falso se anche un solo asset è cambiato dopo l'export.

---

## 3. F0.2 — Resolver unico delle firme (`kora-firma-resolver/1`)

### 3.1 Il problema che chiude

Tre anomalie documentate:

1. `firma.decisione` trasporta `firma_id` ma il mix usa **sempre** `asset_attuale()`: la
   firma scelta può non essere quella montata.
2. La promozione di una variante (`sonic_signature.approva_variante`) **sostituisce**
   l'asset ufficiale salvandone una copia: l'istituzionale cambia sotto i piedi.
3. Non esiste un punto in cui una firma mancante o alterata **blocchi** il montaggio: il
   codice ripiega in silenzio.

### 3.2 Stati della decisione

| Stato | Significato | Comportamento |
|---|---|---|
| `attiva` | l'utente ha scelto una firma (`firma_id`, eventuale `versione`) | si risolve, o si blocca con rimedi |
| `spenta` | l'utente l'ha disattivata | non si monta nulla; nessun errore |
| `non_specificata` | decisione assente (progetto legacy) | snapshot del progetto, poi istituzionale **solo se integro** |

La distinzione fra «non specificata» e «spenta» è deliberata: un progetto vecchio non
deve perdere la firma solo perché il campo non esisteva.

### 3.3 Risoluzione

1. La voce si cerca in `signature_library.elenca()` (istituzionale inclusa).
2. Se è richiesta una versione, si usa quella voce; altrimenti la più recente.
3. Si ricalcola lo **SHA-256 effettivo** del file e si confronta con quello dichiarato.
4. Se `firma_id` è l'istituzionale, si verifica prima l'asset istituzionale contro
   `SHA_ISTITUZIONALE` — l'integrità dell'ufficiale vince su qualsiasi voce di libreria.

Esiti possibili, tutti espliciti:

| Codice del blocco | Quando | Rimedi mostrati |
|---|---|---|
| `firma_non_disponibile` | id assente, file sparito, versione inesistente | 3 azioni concrete |
| `asset_alterato` | hash dichiarato ≠ hash effettivo | ripristino, altra firma, disattivazione |
| `firma_non_approvata` | voce non approvata | approvazione in libreria |
| `istituzionale_alterato` | asset ufficiale diverso da `d7d6ebae…52b2` | ripristino dal backup, altra firma, disattivazione |

Nessun blocco è silenzioso e nessun blocco «aggiusta» il progetto: la timeline e il mix
mostrano il motivo.

### 3.4 Protezione dell'asset istituzionale (Q3)

```python
SHA_ISTITUZIONALE = "d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2"
ID_ISTITUZIONALE  = "istituzionale"

puo_promuovere(base) -> {"consentito": False, "motivo": "…Q3…"}
promuovi_ad_ufficiale(*a, **k) -> {"ok": False, "consentito": False, …}   # sempre
guardia_approvazione_legacy(ident, base) -> {"consentito": False, "alternativa": "approva_in_libreria"}
approva_in_libreria(variante_id, *, base=None, nome=None) -> dict
```

`approva_in_libreria` **aggiunge** una voce alla libreria e non tocca l'asset ufficiale:
prima e dopo l'operazione verifica l'istituzionale e restituisce
`istituzionale_invariato: true`. Rifiuta percorsi che escono dalla cartella delle varianti.

`coerenza_costanti()` confronta `SHA_ISTITUZIONALE` con `sonic_signature.SHA256_UFFICIALE`
della baseline: due costanti uguali in due moduli sono accettabili solo se qualcuno le
controlla, e quel qualcuno è un test.

### 3.5 Nessun consumo

Il resolver non sintetizza, non rigenera, non chiama servizi: `chiamate_api` è sempre `0`
e `capacita()` dichiara `sintesi_abilitata: false` (letto da
`signature_library.SINTESI_ABILITATA`).

---

## 4. F0.3 — Timeline canonica (`kora-timeline/1`)

### 4.1 Il problema che chiude

La durata di una scena vive in `duration_sec`, nei `trim_in/trim_out` della clip, nel
`fine` dei testi e nella posizione della firma, senza che nessuno li riconcili: i testi
sfondano la scena, la firma viene tagliata dal fade, il numero di frame dichiarato non
torna.

### 4.2 Struttura

```json
{
  "protocollo": "kora-timeline/1",
  "fps": 25, "totale_frame": 625, "durata_sec": 25.0,
  "scene": [{"numero": 1, "uid": "a0000001-…", "inizio_frame": 0, "fine_frame": 250,
             "durata_sec": 10.0, "outro": false,
             "clip": {"asset": "clip_01", "asset_mode": "auto", "trim_in_sec": 0.0,
                      "trim_out_sec": 10.0, "movimento": "lento"},
             "testi": ["el:a0000001:0"]}],
  "tracce": {
    "video":  [{"scena": 1, "inizio_frame": 0, "fine_frame": 250, …}],
    "testi":  [{"id": "el:a0000001:0", "inizio_frame": 10, "fine_frame": 100,
                "riferimento": "scena", "dentro_la_scena": true, …}],
    "transizioni": [{"tipo": "dissolvenza", "scena": 1, "durata_sec": 0.4,
                     "stato": "registrata_non_applicata", "consuma_durata": false}],
    "audio": {"firma": {"montata": true, "inizio_sec": 22.264, "inizio_frame": 557,
                        "fine_frame": 622, "conflitto_durata": false, …},
              "voiceover": [], "musica": [], "ambienti": []}
  },
  "avvisi": [], "limiti": ["…"], "impronta": "…"
}
```

### 4.3 Regole

* **25 fps, frame interi**: `frame = round(secondi × fps)` con arrotondamento dei mezzi in
  su; le scene si posizionano sui **secondi cumulati**, quindi un decimale non fa scivolare
  tutto il Reel. 25 s = **625 frame**.
* **Identificativi stabili**: `scene_uid` del progetto se c'è, altrimenti `scena_NN`;
  per i testi l'id dell'elemento, altrimenti `txt_NN_II`. Mai un numero casuale.
* **Relazioni esplicite**: `riferimento: "scena" | "assoluto"` per i testi; la firma è
  posizionata da `firma.posizione_secondi()` della baseline — **una sola regola di
  posizionamento** in tutta l'applicazione.
* **Transizioni registrate e non applicate** (Q4): compaiono nella traccia con
  `stato: "registrata_non_applicata"` e `consuma_durata: false`, e non alterano il totale.
* **Conflitti dichiarati**: se la firma supera la fine del Reel, `conflitto_durata: true`
  e un avviso che elenca le scelte possibili. Nessun taglio automatico.
* **Nessuna migrazione**: i progetti si leggono come sono; i campi mancanti producono un
  avviso, non un valore inventato.

### 4.4 API

```python
frame_da_secondi(secondi, fps=25) -> int
secondi_da_frame(frame, fps=25) -> float
costruisci(project, *, fps=None, firma=None) -> dict
valida(timeline) -> {"ok", "errori", "avvisi", "fps", "totale_frame"}
confronta(prima, dopo) -> {"identiche", "differenze", "impronta_uguale"}
impronta_timeline(timeline) -> str
scene_da_timeline(timeline) -> list[dict]   # payload per il nodo video di F0.1
testi_da_timeline(timeline) -> iteratore     # payload per il nodo testi di F0.1
```

`valida` controlla contiguità, durate positive, intervalli dei testi, coerenza del totale
e posizione della firma.

---

## 5. F0.4 — Elemento testuale canonico (`kora-elemento-testo/1`)

### 5.1 Il problema che chiude

Tre moduli leggono l'elemento testuale in tre modi (campi piatti `testo/inizio/fine`,
campi annidati del JSON, stile dei preset): da qui il rischio di **doppio rendering** della
stessa scritta e di precedenze diverse fra GUI, anteprima e render.

### 5.2 Schema

```json
{
  "protocollo": "kora-elemento-testo/1",
  "versione_schema": 1,
  "id": "el:a0000001:0",
  "scena": 1,
  "ruolo": "titolo",
  "contenuto": "Il mare si impara.",
  "attivo": true,
  "stile": {"px": 96, "colore": "#FFFFFF", "peso": 700},
  "geometria": {"x": 0.5, "y": 0.5, "ancora": "center", "rotazione": 0.0,
                "larghezza_max": 0.82, "allineamento": "center", "ordine": 0,
                "safe_area": true},
  "timing": {"in": 0.4, "out": 4.0, "riferimento": "scena"},
  "motion": {"ingresso": "fade", "uscita": "fade", "per": "elemento", "easing": "easeOutCubic"},
  "engine": "nativo",
  "template": null,
  "provenienza": {"contenuto": "json", "ruolo": "preset", "geometria.x": "manuale", …}
}
```

**Ruoli**: `titolo`, `editoriale`, `cta`, `nota`, `payoff` (quelli della baseline),
più `data`, `lower_third`, `brand_signature`, `sottotitolo`, `altro`.
Un ruolo non ammesso diventa `editoriale` e la validazione lo segnala.

### 5.3 Precedenze per campo e per presenza

```
manuale  >  esplicito del JSON  >  preset / ruolo  >  default
```

Il merge è **per campo**, non per blocco: il manuale che sposta solo `y` non cancella la
`x` del preset. E `0`, `false`, `""` sono **valori**, non assenze (`presente()`): una
dimensione a zero o un elemento disattivato non vengono sovrascritti dal default.

Ogni campo scritto dichiara la sua fonte in `provenienza`, così una GUI può mostrare
«questo valore viene dal preset» senza indovinare.

### 5.4 Compatibilità legacy

| Forma legacy | Forma canonica |
|---|---|
| `testo` | `contenuto` |
| `inizio` | `timing.in` |
| `fine` | `timing.out` |
| `stile.x`, `stile.y`, … | `geometria.x`, `geometria.y`, … (solo se `geometria` manca) |

`importa()` dichiara per ogni elemento la `forma` (`piatta`, `annidata`, `mista`), i
**conflitti** fra campo piatto e annidato (con la regola di precedenza applicata: vince
l'annidato) e le **chiavi ignorate**. `verso_legacy()` riscrive la forma che
`testi.normalizza_elemento` sa rileggere, senza perdite: il giro completo è collaudato.

### 5.5 Un solo responsabile del rendering

`engine` è un valore singolo: `nativo` o `hyperframes`. Se l'elemento chiede un motore non
disponibile, `engine_effettivo()` restituisce il nativo con `fallback: true` e il motivo
scritto per esteso. `verifica_unico_disegnatore()` controlla che nessun id abbia due
motori e restituisce l'elenco dei fallback: è il collaudo «assenza di doppio rendering».

### 5.6 API

```python
presente(dati, chiave) -> bool
normalizza(elemento=None, *, scena=None, scene_uid=None, ruolo_default=None,
           durata_scena=None, preset=None, manuale=None, usati=None) -> dict
normalizza_molti(elementi, *, scena=None, scene_uid=None, durata_scena=None) -> list[dict]
importa(dati, *, scena=None, durata_scena=None, manuale=None) -> dict
verso_legacy(elemento) -> dict
da_legacy(elemento, *, scena=None, durata_scena=None) -> dict
valida(elemento) -> {"ok", "errori", "avvisi"}
engine_effettivo(elemento, *, disponibili=("nativo",)) -> dict
disegnatori(elementi, *, disponibili=("nativo",)) -> list[dict]
verifica_unico_disegnatore(elementi, *, disponibili=("nativo",)) -> dict
schema() -> dict
```

---

## 6. Regole comuni ai cinque moduli

1. **Sola lettura**: nessun modulo modifica progetti, database, revisioni, Media Vault,
   asset o configurazioni.
2. **Nessuna rete**: nessuna chiamata HTTP, nessun SDK; verificato da un test che legge il
   sorgente dei moduli.
3. **Nessuna sintesi vocale**: il resolver non chiama `sintetizza` né `approva_variante`.
4. **Nessuna dipendenza nuova**: solo la libreria standard e i moduli della baseline
   (`agents.firma`, `agents.testi`, `agents.signature_library`, `agents.sonic_signature`),
   importati **dentro** le funzioni dove servono.
5. **Dizionari puri**: le uscite sono serializzabili in JSON, senza oggetti opachi.
6. **Disaccoppiamento**: nessun consumatore esistente è stato ricablato. La Fase 0
   consegna i contratti; il collegamento all'interfaccia appartiene ai moduli successivi.
