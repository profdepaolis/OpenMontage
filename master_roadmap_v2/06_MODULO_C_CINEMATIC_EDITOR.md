# 06 — MODULO C · CINEMATIC VIDEO EDITOR

**Fase**: progettazione · **Baseline**: `c84ee02`
**Etichetta di versione**: indicativa (non fissata dal documento).

---

## 1. Requisito per requisito

| ID | Requisito | Stato verificato nel codice | Proposta | Prova |
|---|---|---|---|---|
| C1 | Sfondo Fill / Fit / Blur quando il rapporto non è 9:16 | **DA VERIFICARE** (nessun modulo dedicato individuato) | `adattamento.modo ∈ {fill, fit, blur}` con `blur` = copia scalata+sfocatura dietro, soglia di deviazione dichiarata | clip 544×544 in scena 9:16 nei tre modi; nessun pixel di bordo nero |
| C2 | Inquadratura non distruttiva (pan/zoom/crop senza alterare l'asset) | **PARZIALE**: lo storyboard dichiara `framing`/`motion`, il file non viene toccato ma non c'è editor | trasformazioni **nel piano** (`zoom, x, y, rotazione`), mai riscrittura del media | modifica → asset invariato (hash), render nuovo |
| C3 | Trim IN/OUT senza allungamenti nascosti | **PARZIALE**: esiste `in/out` come dichiarazione; nessun controllo che la durata risultante sia quella mostrata | la timeline è la fonte della durata; se `out > sorgente` → **errore esplicito**, non freeze silenzioso; se manca materiale → rallentamento dichiarato e confermato | clip da 4,0 s con out 6,0 s → blocco con messaggio |
| C4 | Movimento, velocità, freeze | **PARZIALE**: `velocita` non editabile, freeze assente | `velocita.fattore` 0,25–4,00; `freeze` come clip sintetica con durata dichiarata; audio della clip muto o time-stretch **solo** se confermato | 0,5× cambia la durata visibile e la dichiara |
| C5 | Transizioni **realmente applicate** | **NOMINALE**: `cinematic_editor.py:1079` e `piano_composizione.py:392` dicono «registrata, non applicata»; nessun `xfade` | implementare con `xfade` per tipo `dissolvenza` (e altri dichiarati solo se resi); finché non applicate, la GUI scrive «transizione non applicata» | conteggio `xfade` nel comando = numero di transizioni attive; differenza misurata sui frame di giunzione |
| C6 | Risoluzioni clip (01/05/06 ≈400×736, 02 448×672, 03 544×544, 04 720×1280) vs master 1080×1920 | **DICHIARATO** (non rimisurato in questa fase: richiede `ffprobe` sui file) | scheda tecnica per clip: `w,h,fps,durata,codec,upscale_fattore,qualita_attesa` mostrata in GUI prima del render | `ffprobe` sulle sei clip del progetto `prj_0614530f2c` |
| C7 | Provenienza (VidoGrid) tracciata | **ASSENTE** | `provenienza: {classe, strumento, confermata_da, data}` nel Vault e nel piano; esportata nel manifest | ogni clip ha la scheda; export contiene la provenienza |
| C8 | Timeline unica | **ASSENTE** come modello unico (esistono durate in più punti) | timeline di `02` §6, condivisa con B e D | una sola durata per scena in tutto il piano |

## 2. Modello temporale e regole

```
durata_scena = durata_timeline            (fonte unica)
clip_effettiva = sorgente[in : out] / velocita
testo.in_scena = riferimento == "scena" ? in_scena : assoluto
firma.inizio   = posizione == "intro" ? 0
               : posizione == "outro" ? durata_master - durata_firma - coda
               : secondo
```

Ogni scarto fra ciò che l'utente ha chiesto e ciò che il render può fare diventa
**un avviso nel piano** (`scarto: {campo, richiesto, ottenibile, motivo}`), non un
aggiustamento invisibile. Ciò vale per: out oltre la sorgente, zoom oltre il limite
di nitidezza, transizione più lunga della clip, firma più lunga della scena finale.

## 3. Transizioni: dalla dichiarazione all'effetto

Sono **cinque** i punti da cambiare insieme, altrimenti l'etichetta resta falsa:

1. il piano calcola la durata della scena **al netto** della transizione (o la somma, secondo la semantica scelta e documentata);
2. il comando FFmpeg include `xfade` in catena, non solo `concat`;
3. l'anteprima usa la **stessa** catena (altrimenti l'anteprima mente);
4. l'impronta del nodo `video` include le transizioni;
5. la GUI mostra il tipo applicato e, se il tipo è dichiarato ma non realizzato, `non applicata`.

Senza il punto 3 non si può accettare il modulo: l'anteprima è il metro dell'utente.

## 4. Interfaccia — wireframe

```
┌ TIMELINE ─────────────────────────────────────────────────────────────┐
│ 0s      5s      10s     15s     20s     25s           playhead ┃      │
│ V1 [clip_01][clip_02 ][clip_03 ][clip_04 ][clip_05 ][clip_06]         │
│ T  ══dissolvenza══╪══dissolvenza══╪═══ …                              │
│ TX [  «Il mare si impara.»  ]  [  «12 luglio»  ]                      │
│ AU [ voiceover ][ musica ][ ambienti ][ firma ▉ ]                     │
└───────────────────────────────────────────────────────────────────────┘
┌ CLIP 02 · scena 5 ───────────────────────────────────────────────────┐
│ sorgente 448×672 · 6,00 s · 25 fps                                   │
│ IN 0,50 ──●──────────── OUT 4,50        velocità [1,00×▾] freeze ☐   │
│ adattamento (●) fill ( ) fit ( ) blur                                 │
│ inquadratura  zoom 1,08  x 0,50  y 0,45   [ripristina]                │
│ transizione uscita  tipo [dissolvenza▾]  durata 0,40 s                │
│ avvisi: nessuno                                                       │
└───────────────────────────────────────────────────────────────────────┘
```
La scheda della clip mostra **anche** la qualità attesa: `upscale 2,41× → nitidezza
limitata: usare un'inquadratura più stretta o un asset migliore`. Onestà prima del render.

## 5. Prove del modulo C

| # | Prova | Atteso |
|---|---|---|
| C-T1 | Fill/Fit/Blur su 544×544 | nessun bordo nero in fill/blur; in fit bande dichiarate |
| C-T2 | Zoom e pan | asset invariato (hash), render aggiornato |
| C-T3 | OUT oltre la sorgente | blocco esplicito, nessun freeze silenzioso |
| C-T4 | Velocità 0,5× e 2× | durata coerente con la formula; audio secondo la scelta |
| C-T5 | Freeze | durata dichiarata; nessun allungamento implicito |
| C-T6 | Transizione | `xfade` presente; anteprima e master coincidono sui frame di giunzione |
| C-T7 | Scheda tecnica | risoluzioni e upscale corrispondono a `ffprobe` |
| C-T8 | Provenienza | ogni clip ha classe e strumento; manifest li contiene |
| C-T9 | Master 1080×1920 25 fps | parametri identici al master accettato (625 frame, H.264/AAC, −14,5 LUFS, −1,4 dBTP) |

## 6. Rischi del modulo C

| Rischio | Prob. | Impatto | Mitigazione |
|---|---|---|---|
| L'anteprima non usa le transizioni e resta indietro rispetto al master | alta | alto | catena unica condivisa; test C-T6 come guardiano |
| L'upscale delle clip a bassa risoluzione peggiora la resa | alta | medio | scheda qualità + suggerimento, nessun upscale esagerato automatico |
| Il modello timeline entra in conflitto con `piano_composizione` | media | alto | un solo calcolo della durata, il piano lo legge |
| Time-stretch audio introduce artefatti | media | basso | default: audio clip muto; time-stretch solo su conferma |
