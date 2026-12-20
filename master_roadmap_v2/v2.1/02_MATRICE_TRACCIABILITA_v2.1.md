# 02 — MATRICE DI TRACCIABILITÀ: REQUISITO ORIGINALE → SPECIFICA → CRITERIO DI ACCETTAZIONE

Legenda stato codice: **OP** operativo · **PA** parziale · **NO** solo nominale · **AS** assente.
Legenda fase: 0 fondamenta · 1 modulo A · 2 modulo B · 3 modulo C · 4 modulo D.
Riferimenti: `01`–`10` = documenti v2.0; `v2.1/01`, `v2.1/04`–`06` = documenti di questa consegna.

---

## 1. Baselines, salvaguardie e fonti (master §2)

| ID | Requisito | Stato | Specifica | Criterio di accettazione | Fase |
|---|---|---|---|---|---|
| 2.1 | Baseline 3.7.5.2, tag, commit `c84ee02`, pacchetto, collaudo 69/0/7 e 35/0; installazione su **macOS 15.8.1 x86_64**, Python 3.12.10, FFmpeg 8.0.1-tessus | OP | `v2.1/01` §2 (correzione C1) | hash di pacchetto, tag e asset invariati; ogni documento futuro cita 15.8.1 | 0 |
| 2.2 | Backup 801 MB, 13/0/2, DB `integrity_check ok`, venv 81 MB; nessun caricamento su Drive; ripristino **proposto**, non eseguito | OP | `09` §4 v2.0 | nessun file di backup caricato; piano di ripristino su ambiente isolato documentato | 0 |
| 2.3 | Fonti da leggere; distinguere **verificato / dichiarato / ipotizzato / da verificare** | OP | `01` §5, `v2.1/00` §5 | ogni affermazione del progetto ha una fonte o è etichettata | 0 |

## 2. Modulo A — aree e registro anomalie (master §3)

| ID | Requisito | Stato | Specifica | Criterio | Fase |
|---|---|---|---|---|---|
| **A1** | installer/preflight/diagnostica/backup: diagnosi con il **codice nuovo** in ambiente temporaneo di sola lettura; schema prima/dopo comparabile; interprete verificato; manifest con regex corretta; FAIL/WARN/PASS distinti; modello conservativo | PA | `04` v2.0 + `v2.1/01` §4 | A-T1…A-T5 | 1 |
| A.1 | diagnosi eseguita dal codice precedente | PA | `04` A.1 | log con `versione_diagnosi` | 1 |
| A.2 | campi non confrontabili dichiarati, non omessi | PA | `04` A.2 | tre fixture producono tre esiti distinti | 1 |
| A.3 | falso positivo «da reimportare» con 0 testi senza stile | PA | `04` A.3 | fixture 0 testi → nessun avviso | 1 |
| A.5 | interprete effettivo: `sys.executable/prefix/base_prefix`, moduli, cwd | PA | `04` A.5; `api/app.py:698` | health mostra i campi su due ambienti distinti | 1 |
| A.8 | manifest con `^[0-9a-f]{64}  ` e rifiuto di manifest vuoto | PA | `04` A.8 | manifest corrotto → errore bloccante | 1 |
| **A2** | revisione corrente ≠ di generazione ≠ dell'export; niente revisioni per salvataggi identici; invalidazione per nodo; stem audio | PA | `04`, `02` §7 v2.0 | A-T6, A-T7 | 0 |
| A.4 | tre revisioni distinte, stato fresco/obsoleto, manifest di export | PA | `02` §7 v2.0 | esportare, modificare, riaprire: export resta «fresco» | 0 |
| **A3** | motore creativo/provider: indicatore «da collegare» vs OpenCode attivo; nessuna chiamata implicita | PA | `v2.1/01` §4 (`ai_engine/adapters_cli.py`) | A-T8 | 1 |
| **A4** | controlli firma e provenienza; materializzazione esplicita dell'eredità senza due revisioni; 0,95 vs 0,88 | PA | `04` v2.0, `v2.1/01` §4 | A-T9 | 1 |
| A.7 | pulsante disabilitato con firma attiva per eredità (`MixerPanel.tsx:191`) | PA | `04` A.7 | progetto in eredità → pulsante attivo | 1 |
| A.6 | dichiarato 0,95 / effettivo 0,88 senza ricampionare | OP (dato) | `04` A.6 | hash dell'asset invariato | 1 |
| B.1 | mostrare i Reel che ereditano; **nessuna correzione retroattiva** | OP | `04` B.1, `07` §4 v2.0 | GUI mostra origine; impronte dei tre Reel invariate | 1 |
| **A5** | conferme, undo/redo, blocco dei comandi in conflitto, evidenza delle funzioni non implementate, nessun Terminale | PA | `04`, `v2.1/03` Q4 | A-T10 | 1 |

## 3. Modulo B — Typography & HyperFrames (master §4)

| ID | Requisito | Stato | Specifica | Criterio | Fase |
|---|---|---|---|---|---|
| **B0** | audit; accertare se «Hyperframes» è preset o motore | **fatto** | `01` §2.1, `03` §1 v2.0; `v2.1/01` §5 | risposta documentata: **preset nativi** (`engine:"kora_native"`) | — |
| **B1** | tre strategie + matrice su 12 criteri + raccomandazione con go/no-go e fallback **esplicito**; non sostituire il motore stabile | **fatto** | `v2.1/01` §5 (12 criteri ufficiali), `03` §3–§4 v2.0, `v2.1/04` §5 | S3 con nativo per default; G1–G8 elencati | — |
| **B2** | editor unificato: crea e apre subito; placeholder solo nell'editor; ruoli; preset/reset all'eredità; un solo elemento fra le viste | AS | `03` §7 v2.0, `05` §1 v2.0 | B-T1…B-T5 | 2 |
| **B3** | stili, geometria, precedenze, contrasto misurabile senza correzione | PA | `v2.1/01` §6 | B-T6, B-T7 (pixel, non JSON) | 2 |
| **B4** | motion: ingresso/uscita, reveal, maschere, per parola/carattere/riga, scrittura progressiva, tracking animato, scorrimento, zoom, multilayer, easing, keyframe; nessun preset nominale | AS | `v2.1/01` §7, `05` §5 v2.0 | B-T8; nessun nome senza effetto | 2 |
| **B5** | catalogo di 8 template parametrizzati, ispezionabili, versionati, con engine dichiarato; logo solo originale; applicazione e disapplicazione senza perdere override | AS | `03` §6 v2.0 | B-T9 per ogni template | 2 |
| **B6** | Template Director opzionale, locale, proposte prima della conferma, nessuna spesa | AS | `05` §1 v2.0 (B6) | con opzione spenta: nessuna chiamata | 2 |
| **B7** | timing in/out relativi alla scena + posizione assoluta; 25 fps; effetti della modifica di durata | PA | `05` §1 v2.0 (B7) | B-T10, B-T11 | 2 |
| **B8** | contratto versionato; **un solo percorso di disegno**; specchi legacy derivati; import piatto/annidato con conflitti dichiarati; `SPEC_JSON_3.7.5.2` compatibile | NO | `02` §3–§4 v2.0 | B-T12, B-T13 | 2 |
| **B9** | adattatori da un unico piano; alpha, antialias, font effettivi, colori, coordinate; anteprima 540×960 equivalente; **tolleranze misurabili**; cache; motore mancante → avviso e scelta | AS | `05` §2/§4 v2.0; `v2.1/04` §4.1 (emendamento al contratto) | B-T14 (equivalenza), B-T15 (fallback esplicito) | 2 |
| **B10** | tre Reel intatti; nessuna reimportazione; fixture/copie | vincolo | `08` §1 v2.0 | R-T1…R-T3 | 0 |
| **B11** | matrice di prove (add/edit/duplicate/delete/undo, multilinea, precedenze, salvataggio, nessun doppione, contrasto negato, font reale, safe area, template, keyframe, timing, equivalenza, legacy, «Nuovo testo» non editabile) | AS | `05` §3 v2.0 | B-T1…B-T15 | 2 |
| **B12** | consegna progettuale completa (audit, diagramma, matrice, raccomandazione, wireframe, catalogo, modello dati, integrazione, inventario dipendenze, rischi, ordine, criteri, stima) | **fatto** | `v2.1/00`, `v2.1/01`, `01`–`10` v2.0 | elenco di `v2.1/00` §3 | — |
| **B13** | solo progettazione: nessun HyperFrames/Remotion/Node/browser, nessun codice | **rispettato** | `v2.1/00` §5 | nessuna installazione, nessun import | — |

## 4. Modulo C — Cinematic Video Editor (master §5)

| ID | Requisito | Stato | Specifica | Criterio | Fase |
|---|---|---|---|---|---|
| **C1** | Fill/Fit/Blur + sfondo uniforme; aree escluse mostrate; nessun blur imposto | AS | `06` §1 v2.0 | C-T1 | 3 |
| **C2** | zoom, X/Y, crop, ancoraggio, rotazione con reset; file del Vault intatti; risoluzione effettiva dichiarata | PA | `06` §1 v2.0 | C-T2 (hash asset invariato) | 3 |
| **C3** | separare sorgente / IN-OUT / durata scena / durata dopo velocità; nessun allungamento nascosto; audio originale se richiesto | PA | `06` §1–§2 v2.0 | C-T3 (out oltre sorgente → blocco) | 3 |
| **C4** | velocità, slow/fast, freeze esplicito, pan/zoom, easing; audio clip distinto da firma e voiceover | PA | `06` §1 v2.0; Q5 | C-T4, C-T5 | 3 |
| **C5** | cut, dissolvenza, crossfade, fade a nero **realmente applicati**; durata totale; caption e audio; fade=0 = nessuna dissolvenza; nessun frame nero | **NO** (`cinematic_editor.py:1079`, `piano_composizione.py:392`) | `06` §3 v2.0; Q4 (voce visibile e disabilitata) | C-T6: presenza `xfade`, anteprima = master | 3 |
| **C6** | risoluzione originale ed effettiva, fps, codec, upscale, qualità attesa; avviso **prima** del render; misure delle sei clip da riverificare con `ffprobe` | PA | `06` §1/§4 v2.0 | C-T7 (scheda = `ffprobe`) | 3 |
| **C7** | provenienza: reale, ritoccata/IA, image-to-video, generato, ignota; strumento e interventi; conferma dell'utente; **nessuna classificazione automatica** né riclassifica di massa | AS | `06` §1 v2.0 | C-T8 | 3 |
| **C8** | timeline unica con tutte le tracce; base temporale unica; playhead, IN/OUT, split/trim, snapping, zoom; 25 fps/625 frame conservati; conflitti segnalati | AS | `02` §6 v2.0, `06` §2 | C-T9 | 0 (modello) → 3 |

## 5. Modulo D — Sonic Signature Studio (master §6)

| ID | Requisito | Stato | Specifica | Criterio | Fase |
|---|---|---|---|---|---|
| **D1** | protezione assoluta dell'istituzionale; ID `istituzionale` non eliminabile/sovrascrivibile/rigenerabile/duplicabile/promuovibile; audit dei percorsi legacy; approvazione salva **solo** nuova versione | **rischio**: `sonic_signature.py:204 approva_variante` promuove | `07` §2–§3 v2.0; Q3 | D-T1, D-T2, D-T3 | 0 (resolver) → 4 |
| **D2** | Prepara→Genera→Ascolta→Approva; testo libero, lingua, voce, provider, velocità, emozione, durata stimata; 0 chiamate in preparazione | PA | `07` §2 v2.0 | D-T4 | 4 |
| **D3** | decisione 1/5: tutte le voci disponibili, profili risolti, nessuna disponibilità finta | da verificare | `07` §1 v2.0 | D-T5 | 4 |
| **D4** | decisione 2/5: nessun limite rigido, avviso a 3 bozze con costi, registro chiamate, nessun costo in preview/render | AS | `07` §2 v2.0 | D-T6 | 4 |
| **D5** | libreria: ID stabile, versione immutabile, SHA-256, metadati, stato; import esterno con hash; l'istituzionale è un **riferimento**, non una copia | PA | `07` §2 v2.0 | D-T7 | 4 |
| **D6** | default **solo** per Reel nuovi; snapshot/pinning; stato mancante ≠ disattivato; nessuna migrazione retroattiva | PA (implicito) | `07` §2 v2.0; Q6 (snapshot alla creazione) | D-T8 | 0 (schema) → 4 |
| **D7** | archivio manuale e reversibile; segnalazione dopo 30 giorni; niente cancellazioni; file referenziati non indisponibili | AS | `07` §2 v2.0; Q7 | D-T9 | 4 |
| **D8** | duplicazione: (1) elaborazione locale, (2) nuova sintesi con conferma; disponibilità, durata, qualità, provenienza; originale conservato | AS | `07` §2 v2.0; Q5 (time-stretch con conferma) | D-T10 | 4 |
| **D9** | Mixer: firma approvata, ID/versione/hash, stato, origine, posizione, volume, fade, ducking, ascolto isolato; durata/coda; **nessun taglio silenzioso**; revisione coerente | PA | `v2.1/01` §8 | D-T11, D-T12 | 4 |
| **D10** | resolver unico (preflight, director, mixer, piano, preview, produzione, manifest, QC); **ID assente/corrotto → blocco** con rimedi; impronta con asset+hash effettivi; ascolto e finale contengono il file scelto | **NO** (`firma.py:272`) | `v2.1/01` §9, `07` §3 v2.0 | D-T13, D-T14, D-T15 | 0 |

## 6. Trasversali (master §7–§13)

| ID | Requisito | Specifica | Criterio | Fase |
|---|---|---|---|---|
| §7 | identità KORA: palette, logo originale, payoff esatto, safe area, nessun dato inventato, 9:16 Full HD | `03` §6 v2.0 | M-T1 (controllo visivo su fixture) | 2–3 |
| §8 | tre Reel intatti; misurare ogni export separatamente; fixture isolate | `08` §1 v2.0 | R-T1…R-T3 | 0 |
| §9 | matrice requisito→test→evidenza→soglia→ambiente→esito; target −14 LUFS e ≤ −1 dBTP; nessun test saltato chiamato PASS | `v2.1/06` | M-T2, R-T4 | 0 |
| §10 | pacchetti A–D e priorità; consegne con branch dal tag, build, SHA256SUMS, preflight, backup bloccante, `.venv`/asset preservati, no rinnovo dipendenze, rollback, dry-run migrazioni | `09` §4 v2.0, `v2.1/05` | verifica di consegna (§4 di `v2.1/06`) | ogni fase |
| §11 | deposito in sottocartella dedicata, indice, manifest, link; niente backup/credenziali | `LINK_DRIVE.md` + `v2.1/` | 13 + 9 file con manifest verificato | — |
| §12 | dieci deliverable della fase preventiva | `v2.1/00` §3 | elenco completo, nessuna omissione | — |
| §13 | confini dell'autorizzazione | `v2.1/00` §5 | nessuna modifica a codice, dati, tag, firma; nessuna sintesi | — |

## 7. Copertura e lacune dichiarate

* **Requisiti tracciati**: 5 aree A + 9 codici registro + 14 requisiti B + 8 requisiti C +
  10 requisiti D + 7 trasversali = **53 voci**, tutte con specifica e criterio.
* **Stato del codice**: 6 operativi, 20 parziali, 4 nominali, 17 assenti, 6 «fatto/vincolo».
* **Lacune che restano dopo v2.1**: nessun requisito ignoto; restano **tre verifiche tecniche**
  (R1–R3 di `v2.1/03` §4) che richiedono il Mac e un'autorizzazione separata.
