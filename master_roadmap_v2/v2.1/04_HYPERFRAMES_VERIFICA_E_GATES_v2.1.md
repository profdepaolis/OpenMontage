# 04 — HYPERFRAMES: VERIFICA DOCUMENTALE E STATO DEI GATE (Q2)

**Metodo**: sola lettura di fonti ufficiali e di registro. **Nessuna installazione**, nessun
`npm install`, nessun import, nessuna esecuzione del motore. Consultati: repository GitHub
ufficiale, API GitHub, registro npm, README ufficiale, pacchetto pubblicato (solo lettura del
contenuto per verificare opzioni e requisiti). Nessun file del progetto KORA è stato toccato.

---

## 1. Identità del progetto (verificato)

| Voce | Valore | Fonte |
|---|---|---|
| Repository ufficiale | `github.com/heygen-com/hyperframes` | API GitHub `repos/heygen-com/hyperframes` |
| Autore | HeyGen | README ufficiale |
| Linguaggio | TypeScript | API GitHub |
| Licenza | **Apache-2.0** | API GitHub + metadati npm |
| Creato | 2026-03-10 | API GitHub |
| Ultimo push | 2026-12-20T02:24Z | API GitHub |
| Popolarità | 110 620 stelle, 10 331 fork, 287 issue aperte | API GitHub |
| Pacchetto CLI | `hyperframes` **0.10.55** | registro npm |
| Pubblicazione 0.10.55 | 2026-12-20T00:54Z (0.10.52 → 0.10.55 in ~9 ore) | registro npm |
| Licenza commerciale | nessun costo per render, nessuna soglia d'uso | README |

**Pacchetti**: `hyperframes` (CLI) · `@hyperframes/core` (modello, parser, linter, runtime,
adattatori) · `@hyperframes/engine` (cattura pagina→video) · `@hyperframes/producer` (pipeline
completa) · `@hyperframes/studio`, `studio-server`, `player`, `sdk`, `shader-transitions`,
`inspector`, `share` · adattatori `aws-lambda`, `gcp-cloud-run`.

## 2. Requisiti tecnici (verificato)

| Requisito | Valore | Conseguenza per KORA |
|---|---|---|
| Node.js | **≥ 22.19.0** (campo `engines` del pacchetto) | nuovo runtime sulla macchina: oggi non richiesto (v. master §10 «niente npm richiesto all'utente») |
| FFmpeg | richiesto nel PATH | già presente (8.0.1-tessus nei log del collaudo) |
| Browser | **Chrome/Chromium headless** via `puppeteer-core` + `@puppeteer/browsers` (`chrome-headless-shell`) | primo uso richiede **download** del browser: non offline |
| Dipendenze rilevanti | `puppeteer-core`, `@puppeteer/browsers`, `esbuild`, `fontkit`, `hono`, `postcss`, `css-tree`, `undici`, `yazl/yauzl`, `adm-zip` | superficie di dipendenze ampia per un'app Python |
| Sistema | linux/macOS/windows dichiarati | **nessuna dichiarazione specifica su macOS Intel x64** |
| Telemetria | il frontend Studio invia analitiche anonime a `us.i.posthog.com` con chiave incorporata; disattivabili via `localStorage['hyperframes-studio:telemetryDisabled']` | **da neutralizzare** in un'eventuale integrazione: nessun traffico non dichiarato |

## 3. Come funziona il rendering (verificato sulla documentazione ufficiale)

1. Una composizione è **HTML** con attributi `data-start`, `data-duration`, `data-track-index`;
   l'animazione vive in una timeline **in pausa** registrata su `window.__timelines`.
2. Il renderer **non riproduce** la pagina: per ogni frame calcola `t = N × fps.den / fps.num`,
   chiama `window.__hf.seek(t)`, fotografa il frame e lo invia a FFmpeg.
3. Determinismo dichiarato: nessun `Date.now()`, nessun `Math.random()` non seminato, nessun
   fetch in fase di render; `-bf 0`, spazio colore fissato a BT.709.
4. Parallelismo: più processi Chrome (≈256 MB ciascuno) su intervalli contigui di frame.
5. Audio: gli `<audio>` vengono mixati da FFmpeg; i `<video>` sono estratti in immagini.

## 4. Tre punti critici per KORA (verificati o dichiaratamente incerti)

### 4.1 Il motore produce **video**, non layer con trasparenza
Tutta la documentazione descrive l'output come MP4/WebM di una **composizione intera**. Non esiste
documentazione su esportazione con **canale alpha** per sovrapporre un layer testo a un video
girato. Questo cambia il contratto dell'adattatore progettato nella v2.0 (`disegna → png | filtri`):

> **Emendamento v2.1 al contratto** — `disegna()` può restituire anche una **sequenza di frame**
> (segmento video) relativa alla sola composizione testuale, che FFmpeg compone sopra il video
> di scena. Se il canale alpha non è disponibile, l'adattatore **non è utilizzabile come layer**
> e resta attivo solo il nativo: è il fallback dichiarato.

### 4.2 25 fps non è documentato
La CLI documenta `--fps 24|30|60`; i percorsi distribuiti validano contro un elenco fisso
(`DISTRIBUTED_FPS`), mentre l'API di render locale richiede «un razionale positivo». **Il
supporto di 25 fps nel render locale non è quindi né escluso né provato**: va verificato
sperimentalmente. KORA lavora a 25 fps e 625 frame: se 25 fps non fosse disponibile, un frame
su cinque andrebbe ricampionato — inaccettabile sul master.

### 4.3 Offline e Intel
Nessun documento attesta l'esecuzione su **macOS 15.8.1 Intel x64**. Chrome per macOS x64 esiste,
ma questo è un ragionamento, non una prova: resta un gate. Inoltre il primo avvio richiede rete
per Chromium e, negli esempi ufficiali, i font arrivano da CDN: **un'installazione offline va
predisposta** (browser e font locali), non è il comportamento predefinito.

## 5. Stato dei gate G1–G6

| Gate | Domanda | Stato oggi | Cosa manca per chiuderlo |
|---|---|---|---|
| **G1** installabilità offline, versione fissata, Mac Intel | esiste una versione fissata installabile senza rete su 15.8.1 x64? | **NON SUPERATO (parziale)** | versione fissata 0.10.55 ✅, licenza ✅, Node ≥22.19 da verificare sul Mac, Chromium da pre-scaricare, prova su Intel assente |
| **G2** determinismo e 25 fps | due render identici? 25 fps disponibili? | **NON SUPERATO** | due render con confronto SHA-256 dei frame; prova `--fps 25` o razionale equivalente |
| **G3** equivalenza anteprima 540×960 ↔ 1080×1920 | geometria e font identici? | **NON VERIFICABILE ORA** | misura di posizione/font sui due render (tolleranze v2.0 `05` §4) |
| **G4** stesso risultato dentro il master FFmpeg | il layer è componibile senza doppio overlay? | **NON SUPERATO — rischio alpha (§4.1)** | prova di compositing: frame del layer sopra il video di scena, senza aloni né doppioni |
| **G5** il progetto vive senza HyperFrames | se il componente manca, l'app funziona? | **SUPERATO PER PROGETTO** (S3, adattatore spento) | implementazione con interruttore (fase futura) |
| **G6** tempo di render ≤ +30% del nativo | costo accettabile su Intel? | **NON MISURABILE ORA** | benchmark su un Reel da 625 frame, stessa macchina |
| **G7** nessun traffico non dichiarato | telemetria e CDN spenti? | **NON SUPERATO** | neutralizzazione telemetria + asset locali, verifica con rete disattivata |
| **G8** licenze di blocchi, font e runtime | tutto utilizzabile commercialmente? | **DA VERIFICARE** | licenza del catalogo blocchi (~450 voci dichiarate), GSAP, font usati nei template |

## 6. Esito

1. **S3 (ibrido con adattatori) confermato come orientamento**, con **nativo per default**.
2. **HyperFrames non è adottabile ora**: nessun gate decisivo è superato, e B13 vieta comunque
   l'introduzione di Node/browser in questa fase.
3. Il nome «HyperFrames» resta **riservato al motore esterno**: le voci oggi in GUI sono preset
   nativi e vanno rinominate (Q1).
4. L'editor tipografico nativo **non dipende** da HyperFrames: si sviluppa comunque (mandato v2.1 §3).
5. Il punto 4.1 (alpha) è la scoperta più rilevante di questa verifica: **cambia il contratto
   dell'adattatore** e rende il gate G4 il vero decisore.

## 7. Cosa resta da verificare in una fase autorizzata (nessuna azione ora)

| Prova | Strumento | Criterio |
|---|---|---|
| Node presente e versione | `node -v` sul Mac | ≥ 22.19 |
| Render 25 fps locale | `hyperframes render --fps 25` su un HTML di prova | 625 frame, durata 25,000 s |
| Determinismo | due render, confronto frame | SHA-256 identiche |
| Alpha / compositing | render di un layer su fondo trasparente | canale alpha o assenza dichiarata |
| Prestazioni | stesso HTML su Intel | ≤ +30% del nativo |
| Offline | rete disattivata dopo il pre-cache | render completa |
| Telemetria | rete in ascolto durante il render | nessuna chiamata a `us.i.posthog.com` |

Queste prove richiedono **autorizzazione separata**, Mac disponibile e non producono effetti sui
progetti reali: sono elencate qui perché il PO possa decidere se e quando ordinarle.
