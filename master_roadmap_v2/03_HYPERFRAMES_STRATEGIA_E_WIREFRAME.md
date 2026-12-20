# 03 — TYPOGRAPHY & HYPERFRAMES: STATO REALE E SCELTA DI STRATEGIA

**Fase**: progettazione · **Baseline**: `c84ee02` · **Nessuna installazione eseguita**

---

## 1. Che cosa è oggi «HyperFrames» in KORA STUDIO

**Fatto verificato nel codice.**

1. `hyperframes_captions.py` dichiara `engine: "kora_native"` per **tutti** gli stili di
   `CAPTION_STYLES` e disegna con **PIL** (`ImageDraw`, `load_kora_font` r.62,
   `render_styled_caption_png` r.295): i PNG RGBA vengono poi composti da FFmpeg.
2. `build_hyperframes_vf_filters` (r.655) costruisce i filtri `overlay`/`scale` per FFmpeg.
3. `export_hyperframes_workspace` (r.75, invocata da `cinematic_editor.py:639`) scrive
   `project_dir/hyperframes_captions/` con HTML/CSS/GSAP **per una CLI esterna**.
4. `HYPERFRAMES_OPTIONS_CATALOG` (r.445) è il catalogo che la GUI chiama «Hyperframes»:
   Caption, Title Card, Grana, Vignettatura, Cornice, Ritmo. Sono **preset nativi**.

**Conclusione**: le voci «Hyperframes» nella GUI sono **preset nativi KORA**; del motore
HyperFrames esiste solo un **export di workspace mai verificato** contro una CLI reale.
Non esiste, oggi, alcuna dipendenza runtime dal motore esterno. Questa è la risposta
al quesito B0 del mandato, ed è **verificata**, non dedotta.

Conseguenza: la roadmap può parlare di «HyperFrames» solo come **direzione possibile**,
non come capacità acquisita. Il vocabolario dell'interfaccia va corretto: dove oggi si
legge «Hyperframes» va scritto il nome del preset o «Animazione KORA».

## 2. Le tre strategie

### S1 — Tutto nativo (PIL + FFmpeg), HyperFrames rimosso dal discorso
Si consolidano gli attuali preset, si aggiungono motion e template, si cancellano
l'etichetta e l'export.

### S2 — HyperFrames come motore principale del testo
Il testo lo disegna HyperFrames; KORA prepara il piano e consuma il risultato.

### S3 — Ibrido con adattatori (raccomandato)
Un solo piano, un solo modello dell'elemento; `engine` per elemento.
Nativo (PIL/FFmpeg) è il **default stabile**; HyperFrames è un **adattatore opzionale**
attivabile solo dove serve motion che il nativo non sa fare, con fallback **esplicito**.

## 3. Matrice di confronto

Legenda: **++** favorevole · **+** accettabile · **0** neutro · **−** sfavorevole · **−−** bloccante.
*Nota di metodo*: il documento ufficiale contiene una matrice B1 su dodici criteri che
il mio strumento di lettura non ha restituito integralmente. I dodici criteri qui sotto
sono quelli desunti dal resto del testo e dagli obiettivi dichiarati; vanno **riconciliati**
con la matrice ufficiale nella revisione.

| # | Criterio | S1 nativo | S2 HyperFrames principale | S3 ibrido |
|---|---|---|---|---|
| 1 | Integrità (firma, DB, asset, baseline) | ++ nessun nuovo componente | − introduce un runtime nuovo | + runtime confinato, spento per default |
| 2 | Un solo piano / nessun doppio rendering | ++ | + (ma sostituisce, non affianca) | ++ `engine` per elemento |
| 3 | Fedeltà tipografica (kerning, hinting, font locali) | + PIL: buona, non perfetta | ++ rendering browser | ++ nativo, browser solo dove serve |
| 4 | Potenza di animazione (per parola, curve, maschere) | − limitata a ritardi/trasformate | ++ | ++ delegata per eccezione |
| 5 | Determinismo anteprima ↔ master | ++ stesso codice | + dipende da browser/versione | + con impronta di versione nell'export |
| 6 | Prestazioni (625 frame, 8-12 testi) | ++ secondi | − decoding + browser per frame | + solo gli elementi delegati |
| 7 | Dipendenza esterna (Node, browser, CLI) | ++ nessuna | −− nuova catena | + facoltativa, assente per default |
| 8 | Mac Intel 10.15 offline, installazione | ++ | −− da verificare, forte rischio | + |
| 9 | Manutenibilità e test | ++ test esistenti | − nuovo dominio di test | + confini netti |
| 10 | Rollback e isolamento | ++ | − stato condiviso | ++ interruttore |
| 11 | Costo (relativo) | basso | alto | medio |
| 12 | Compatibilità con i tre Reel e con l'import attuale | ++ | − richiede riscrittura | ++ nessuna reimportazione |

## 4. Raccomandazione

**S3 — ibrido con adattatori, default nativo.** Motivazione:

* è l'unica che **non sostituisce ora il motore stabile** (vincolo esplicito del PO);
* non introduce dipendenze obbligatorie su una macchina Mac Intel con 10.15 e senza rete;
* mantiene il requisito «un solo percorso di disegno» grazie a `engine` per elemento;
* lascia la porta aperta a HyperFrames **dopo** una prova di fattibilità, non prima.

### 4.1 Condizioni go/no-go per accendere l'adattatore HyperFrames

Tutte devono essere vere, altrimenti resta spento:

| Gate | Domanda | Come si prova |
|---|---|---|
| G1 | Esiste una versione **fissata** di CLI HyperFrames installabile offline su macOS Intel 10.15? | documento ufficiale + archivio locale, versione registrata |
| G2 | Il rendering è **deterministico** fra due esecuzioni? | due render identici, confronto SHA-256 dei PNG |
| G3 | L'anteprima 540×960 è geometricamente equivalente a 1080×1920? | differenza di posizione ≤ 1 px scalato, font identico per nome/peso |
| G4 | Un elemento delegato produce lo **stesso** risultato dentro il master FFmpeg? | confronto con tolleranza dichiarata |
| G5 | Senza HyperFrames il progetto si apre, si modifica e si renderizza? | rimozione del componente in un ambiente prova |
| G6 | Il tempo di render resta entro +30% del nativo su un Reel da 625 frame? | misura su fixture |

**Se un gate cade, la decisione è: nativo, con la funzione dichiarata non disponibile.**
Il fallback non è mai silenzioso: la GUI mostra «animazione non disponibile su questo
sistema» e il piano registra `engine_effettivo = nativo` con la causa.

### 4.2 Perché non S2 ora
S2 violerebbe tre vincoli contemporaneamente: sostituirebbe il motore stabile, imporrebbe
una catena Node/browser su una macchina non verificata, e renderebbe i tre Reel esistenti
non riproducibili senza riscrittura. Resta l'esito possibile **dopo** i gate.

## 5. Cosa resta comunque da costruire, in qualunque strategia

1. **Editor del singolo testo** (il difetto B0): «+ testo» oggi crea l'elemento ma non
   apre un editor con un campo di contenuto libero — in `TypographyStudio.tsx` esistono
   controlli numerici, colore e preset, **non** un campo di testo collegato all'elemento.
2. **Modello unico dell'elemento** (v. `02` §3.1) con `engine`, `motion`, `timing`.
3. **Vocabolario di animazione** chiuso e documentato (ingresso/uscita/per), così che
   nativo e HyperFrames condividano i nomi.
4. **Catalogo template** (§6) parametrizzato, versionato, senza duplicare gli stili.
5. **Timeline unica** condivisa con il Modulo C.

## 6. Catalogo template proposto (B5)

| id | Nome | Ruolo tipico | Parametri | Motion | Note |
|---|---|---|---|---|---|
| `kora_luxury_reveal` | Luxury Reveal | titolo | testo, font, px, tracking, colore, linea | riga per riga, maschera | solo font di sistema KORA |
| `kora_editorial_title` | Editorial Title | editoriale | testo, px, interlinea, allineamento | fade_up | + linea di separazione opzionale |
| `kora_event_date` | Event Date | data | data, formato, lingua | contatore leggero | nessun logo |
| `kora_brand_signature` | Brand Signature | outro | payoff, logo | fade + respiro | **logo originale**, mai ridisegnato |
| `kora_minimal_caption` | Minimal Caption | sottotitolo | testo, px, colore, bordo | fade | contrasto minimo 4,5:1 |
| `kora_kinetic_storytelling` | Kinetic Storytelling | sequenza | parole, ritmo | per parola | richiede motion avanzato (gate) |
| `kora_cinematic_outro` | Cinematic Outro | chiusura | payoff, durata | dissolvenza | compatibile con la coda firma |
| `kora_lower_third` | Lower Third | lower third | nome, ruolo, linea | slide_in | rispetto della safe area |

Regole: i template sono **parametrizzati** e non contengono valori del brand
hard-coded; la versione è immutabile (usare una versione nuova cambia l'impronta);
nessun template può introdurre un logo diverso dall'originale.

## 7. Interfaccia — wireframe testuali

### 7.1 Pannello Testi (destra)

```
┌──────────────────────────────────────────┐
│ TESTI · scena 3          [+ Nuovo testo] │
│ ──────────────────────────────────────── │
│ ▸ Titolo «Il mare si impara.»   editoriale│
│ ▸ Data «12 luglio 2027»          data    │
│ ▸ (nessun testo)      ← stato vuoto reale │
└──────────────────────────────────────────┘
```
Solo gli elementi **realmente presenti**; niente righe segnaposto.
«+ Nuovo testo» crea l'elemento, **apre subito l'editor** e mette il cursore nel
campo contenuto. Duplicazione: nuova `id`, stesso stile, nessuna modifica all'originale.
Eliminazione: con annullamento immediato.

### 7.2 Editor del testo (modale o pannello espanso)

```
┌ CONTENUTO ───────────────┬ ANTEPRIMA 540×960 ─┐
│ [Il mare si impara.   ]  │   (scena 3,        │
│ Ruolo  [editoriale ▾]    │    tempo 1,2 s)    │
│ Template [Luxury Reveal] │                    │
├ STILE ───────────────────┤                    │
│ Font [Playfair ▾] Peso 500│                    │
│ Dimensione 64  ▲▼       │                    │
│ Colore #F7F3EA  Contr. OK│                    │
│ Interlinea 1,15 Tracking 0│                   │
│ Ombra ☑ 12 / 35%         │                    │
├ POSIZIONE ───────────────┤                    │
│ X 50%  Y 72%  Safe area ☑│                    │
├ TEMPO ───────────────────┤                    │
│ In 1,2 s  Out 3,8 s      │                    │
│ ○ relativo alla scena ● assoluto            │
├ ANIMAZIONE ──────────────┤                    │
│ Ingresso [fade_up ▾] Uscita [fade ▾]        │
│ Per [elemento ▾]  Easing [easeOutCubic ▾]   │
├──────────────────────────┤                    │
│ [Annulla] [Salva] [Salva e chiudi]          │
└──────────────────────────┴────────────────────┘
```
Ogni comando ha **effetto immediato sull'anteprima**; «Annulla» torna allo stato
precedente; «Ripristina eredità» riporta ai valori del preset, non ai default inventati.
La scritta `engine_effettivo` è visibile (nativo / hyperframes).

### 7.3 Libreria template

```
┌ TEMPLATE ────────────────────────────────┐
│ [Luxury Reveal][Editorial][Event Date]   │
│ [Brand Signature][Minimal][Kinetic]      │
│ [Cinematic Outro][Lower Third]           │
│ Anteprima animata · parametri · v1       │
│ [Applica] — l'originale resta modificabile│
└──────────────────────────────────────────┘
```
