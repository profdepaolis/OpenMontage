# 02 — PROGETTO ARCHITETTURALE INTEGRATO DEI QUATTRO MODULI

**Fase**: progettazione · **Baseline**: `c84ee02` · nessuna implementazione

---

## 1. Principio unico

Una sola rappresentazione effettiva del progetto, un solo responsabile per ogni
layer. I motori diventano **adattatori** di un piano, non fonti autonome.

```
                    ┌───────────────────────────────────────────┐
                    │   STATO CANONICO DEL PROGETTO (SQLite)    │
                    │   storyboard · elementi testo · clip      │
                    │   decisione firma · audio · revisioni     │
                    └───────────────┬───────────────────────────┘
                                    │  (unica lettura, unica scrittura)
                    ┌───────────────▼───────────────────────────┐
                    │  PIANO EFFETTIVO DI COMPOSIZIONE          │
                    │  piano_composizione: precedenze per campo │
                    │  e per presenza, impronta per nodo        │
                    └───┬───────────┬───────────┬───────────────┘
                        │           │           │
             ┌──────────▼──┐  ┌─────▼─────┐ ┌───▼────────────┐
             │ Adattatore  │  │ Adattatore│ │ Adattatore     │
             │ TESTO       │  │ VIDEO     │ │ AUDIO          │
             │ nativo│hyper│  │ ffmpeg    │ │ mixer + firma  │
             └──────────┬──┘  └─────┬─────┘ └───┬────────────┘
                        └───────────┴───────────┘
                                    ▼
                    Anteprima 540×960 · Master 1080×1920
                    (stesso piano, stessa impronta, stesse regole)
```

## 2. Fonti e precedenze (già esistenti, da estendere)

La precedenza attuale, **verificata nel codice** (`piano_composizione.py`,
`typography.py`, `firma.py`), è:

**manuale > valore esplicito del JSON > preset/ruolo > default**,
valutata **per campo e per presenza** (`0`, `false`, `""` sono valori, non
assenze). Ambiti: progetto → scena → elemento. Origine registrata:
`manuale | json | preset | default | eredità`.

Regola nuova proposta: ogni campo del piano porta con sé **valore + origine +
impronta**, così l'interfaccia può dire «perché è così» senza ricostruirlo.

## 3. Modello dati canonico (bozza, non implementata)

### 3.1 Elemento testuale

```jsonc
{
  "id": "txt_7f3a91",                  // stabile, mai riusato
  "scena": 3,
  "ruolo": "editoriale",               // editoriale|titolo|data|cta|lower_third|payoff|sottotitolo|altro
  "contenuto": "Il mare si impara.",
  "lingua": "it",
  "stile": { "font": "Playfair Display", "peso": 500, "px": 64,
             "colore": "#F7F3EA", "interlinea": 1.15, "tracking": 0.0,
             "allineamento": "center", "larghezza_max": 0.82,
             "ombra": {"on": true, "blur": 12, "opacita": 0.35},
             "sfondo": {"tipo": "none", "colore": null},
             "contrasto": {"minimo": 4.5, "rinforzo_negato": false} },
  "geometria": { "x": 0.5, "y": 0.72, "ancora": "center",
                 "rotazione": 0, "safe_area": true },
  "timing": { "in": 1.2, "out": 3.8, "riferimento": "scena" },
  "motion": { "ingresso": "fade_up", "uscita": "fade", "easing": "easeOutCubic",
              "per": "elemento" },     // elemento|riga|parola|carattere
  "engine": "nativo",                  // nativo | hyperframes
  "template": { "id": "kora_luxury_reveal", "versione": 1, "override": {} },
  "provenienza": { "stile.font": "manuale", "stile.px": "preset" }
}
```

`engine` è **un solo valore per elemento**: è questo che impedisce il doppio
disegno. Il piano espone `engine_effettivo` calcolato, e la GUI lo mostra.

### 3.2 Clip video

```jsonc
{
  "id": "clip_02", "scena": 5, "asset": "vault/KORA_T02_CLIP_02.mp4",
  "sorgente": { "durata": 6.0, "fps": 25, "w": 448, "h": 672 },
  "in": 0.5, "out": 4.5,
  "adattamento": { "modo": "fill", "blur": null },   // fill|fit|blur
  "inquadratura": { "zoom": 1.08, "x": 0.5, "y": 0.45, "crop": null, "rotazione": 0 },
  "velocita": { "fattore": 1.0, "freeze": null, "audio": "muto" },
  "transizione_uscita": { "tipo": "dissolvenza", "durata": 0.4 },
  "provenienza": { "classe": "image_to_video", "strumento": "VidoGrid",
                   "confermata_da": "PO", "data": "2026-12-18" }
}
```

### 3.3 Decisione firma (estende quella attuale di `firma.py`)

```jsonc
{ "stato": "attiva", "firma_id": "teaser-mare-1", "versione": 2,
  "posizione": "outro", "secondo": null, "volume": 0.9, "ducking": true,
  "fade": 0.2, "origine": "progetto" }
```

## 4. Contratto JSON: versioni e compatibilità

| Versione | Stato | Regola |
|---|---|---|
| `reel_spec` attuale (3.7.5.2) | congelato | resta importabile identico |
| `kora-composizione/2` (proposta) | da approvare | aggiunge `engine`, `motion`, `adattamento`, `provenienza`; **nessun campo rimosso** |
| Migrazione | solo dry-run + approvazione | nessuna conversione automatica |

Regole di import: campi piatti e annidati con precedenza dichiarata; chiavi
ignorate e conflitti **elencati** nella risposta; `false`/`0`/`""` preservati;
import ripetuto = nessun effetto se l'impronta è identica.

## 5. API: superficie proposta (additiva, nessuna rimozione)

| Metodo | Percorso | Funzione | Modulo |
|---|---|---|---|
| GET | `/api/progetti/{id}/piano` | piano effettivo con origini e impronte | A/B/C |
| GET/PATCH | `/api/progetti/{id}/testi/{txt_id}` | leggi/modifica **contenuto** e stile | B |
| POST | `/api/progetti/{id}/testi` | crea con role/template, restituisce l'id aperto in editor | B |
| POST | `/api/progetti/{id}/testi/{txt_id}/duplica` | duplica senza toccare l'originale | B |
| DELETE | `/api/progetti/{id}/testi/{txt_id}` | elimina con possibilità di annullare | B |
| GET | `/api/template` | catalogo con parametri e versione | B |
| GET/PATCH | `/api/progetti/{id}/clip/{clip_id}` | trim, inquadratura, velocità, adattamento | C |
| PATCH | `/api/progetti/{id}/transizioni` | transizioni per scena (durata, tipo) | C |
| GET | `/api/progetti/{id}/timeline` | timeline unica (tracce, playhead) | B/C/D |
| GET/PATCH | `/api/progetti/{id}/firma` | già esistente, esteso a `firma_id` | D |
| GET | `/api/brand/firme` | libreria con versioni, hash, stato | D |
| POST | `/api/brand/firme/{id}/bozza` | sintesi **esplicita** con conferma | D |
| POST | `/api/brand/firme/{id}/approva` | approva **in libreria** (non promuove) | D |
| POST | `/api/brand/firme/{id}/promuovi` | atto separato, **disattivato** | D |
| GET | `/api/health` | + interprete, cwd, versioni, capacità motori | A |

Tutte le scritture: `_require_local_trust` (come le attuali operazioni sensibili),
impronta in risposta, revisione solo se l'impronta cambia.

## 6. Timeline unica (modello, non ancora implementato)

```jsonc
{
  "fps": 25, "durata_frame": 625, "riferimento": "master 3.7.5.2",
  "tracce": [
    {"tipo": "video", "clip": ["clip_01", "…"]},
    {"tipo": "transizioni"},
    {"tipo": "testi_editoriali", "elementi": ["txt_7f3a91"]},
    {"tipo": "sottotitoli_parlato"},
    {"tipo": "voiceover"}, {"tipo": "musica"}, {"tipo": "ambienti_sfx"},
    {"tipo": "audio_nativo_clip"}, {"tipo": "firma"}
  ]
}
```

Regola: **una sola base temporale**. La durata della scena viene dalla timeline,
non da tre campi diversi. Cambiare durata o transizione ricalcola gli elementi
e **segnala** i conflitti (testo oltre la scena, firma che sfonda il finale)
invece di ritagliare in silenzio.

## 7. Cache, impronte, revisioni, export

**Impronta per nodo** (estende `render_state.impronta_progetto`):

| Nodo | Contiene |
|---|---|
| `testo` | id, contenuto, stile normalizzato, timing, motion, engine, versione template |
| `video` | clip, in/out, trasformazioni, velocità, codec sorgente, transizioni |
| `audio` | firma (id, versione, sha256, posizione, volume, ducking), voiceover (testo, voce, parametri), musica, ambienti |
| `piano` | impronta dei tre nodi + versione contratto |

**Invalidazione**: un nodo invalidato invalida solo i prodotti che lo contengono.
Cambiare il testo **non** rigenera la voce (nessuna sintesi); cambiare il colore
**non** rigenera il mix; cambiare la firma invalida mix e render, non la voce.

**Revisione**: creata solo se l'impronta del progetto cambia; mai per apertura,
diagnosi o visione.

**Export manifest** (nuovo, per A.4):

```jsonc
{ "export_id": "…", "file": "…mp4", "sha256": "…",
  "revisione_corrente_al_momento": 6, "revisione_generazione": 6,
  "impronta_piano": "…", "data": "…", "stato": "fresco|obsoleto",
  "misure": { "w": 1080, "h": 1920, "fps": 25, "frame": 625,
              "durata": 25.0, "lufs": -14.5, "peak": -1.4 } }
```

La GUI mostra **tre** numeri di revisione (corrente, di generazione, dell'export)
e non li confonde con un errore.

## 8. Regole anti-duplicazione (vincolanti)

1. Un elemento testuale ha **un** `engine`; il piano calcola l'`engine_effettivo` e la GUI lo mostra.
2. `text_overlay` e `hyperframes_captions` non possono disegnare lo stesso elemento: si dividono per `engine`.
3. Il campo `motore` del piano diventa **verificabile** (deriva da `engine_effettivo`, non è una stringa scritta a mano).
4. La decisione della firma resta **una** (`firma.decisione`); ogni consumatore la legge, nessuno la ricalcola.
5. Nessun secondo database, nessuna seconda timeline, nessun secondo stato del progetto.
6. Gli export e le revisioni non vengono mai riscritti: si aggiungono.

## 9. Dipendenze reali fra i moduli

```
A ──(impronte, revisioni, health)──► B, C, D      (A è prerequisito trasversale)
B ──(timeline, timing)────────────► C
C ──(durata scena, outro)─────────► D (compatibilità firma)
D ──(id, versione, hash)──────────► B? no: nessuna dipendenza
D ──(impronta audio)──────────────► C (mix e render)
```

* **B dipende da C** per la timeline e per il timing assoluto; per questo il progetto comune B/C deve nascere prima delle due implementazioni.
* **D dipende da C** solo per la durata/coda e per l'invalidazione del render.
* **A è trasversale**: senza impronte coerenti nessuno degli altri moduli può dire «fresco» o «da rifare» in modo affidabile.

Nessuna di queste dipendenze richiede un motore nuovo: richiede che i quattro
moduli leggano lo stesso piano.
