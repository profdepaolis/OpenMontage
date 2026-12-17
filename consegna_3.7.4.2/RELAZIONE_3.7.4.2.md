# Relazione — KORA Studio 3.7.4.2

**Il Typography Studio torna governabile** · 19 novembre 2026
Base: 3.7.4.1 (`b65181a`, tag `v3.7.4.1`). Intervento circoscritto: motore del
contrasto, livello di testo, API del pannello, pannello. Nessuna funzione nuova,
nessuna modifica alla firma sonora, zero chiamate Cartesia.

---

## 1. Che cosa era rotto (riprodotto prima di correggere)

Tutto nasce dal progetto reale `Teaser 01 · Il vento`, ricostruito in un ambiente
isolato (`tools/audit_3742/riproduzione_tipografia.py`, eseguito **sulla 3.7.4.1
prima** di toccare il codice: 3 prove su 5 passate).

| Difetto | Prova misurata | Causa |
|---|---|---|
| **Il colore manuale non governava il fondo**: scegliendo un colore, il motore accendeva lo stesso lo scrim nero e il gradiente | `decide()` con fondo chiaro e colore manuale → `sfondo.attivo: true`, `intervento: "velo"` | il montaggio copiava `contrasto.automatico: true` dentro **ogni** testo (`reel_spec`, riga «contrasto_voce = dict(contrasto_default)»); quel default, un livello più stretto, scavalcava la scelta manuale del progetto |
| **Toccare un parametro ne ripristinava altri** | modifica di colore + dimensione → il salvataggio rimandava **tutto** lo stile risolto | il pannello inviava l'intero `bozza`, non la differenza |
| **Scrim/strategie non governabili** | `stato.contraste` elencava le strategie senza dire quale campo le spegne | `strategie` era un elenco informativo; rinforzi (colore ombra, margini velo, durata animazioni) senza limiti né passaggio al motore |
| **Override di scena invisibile** | `provenienza.posizione: "scena"` ma `override_scena: null` | `stato()` cercava l'override per **numero** di scena, mentre si scrive per identità stabile `uid:…` |
| **Anteprima con override vuoto** | `POST /anteprima` con `override_testo: {}` → colore manuale perso | un `{}` sostituiva lo stile salvato |
| **Valori `0` non rispettati** | margine velo `0` → disegnato a 26 px | `float(x or default)`: lo zero è falsy |

## 2. Che cosa cambia

| File | Cambiamento |
|---|---|
| `kora_studio/agents/typography.py` | `normalizza_contrasto` non lascia che un `automatico: true` **senza `colore`** (il default copiato dal montaggio) spenga una scelta manuale; `LIMITI` con `x` e `durata_animazione`; nuovi `RINFORZI`, `normalizza_rinforzo()`, `STRATEGIE_CONTROLLI`, `strategie_controllabili()`; le strategie si accendono per nome (`strategie: {id: bool}`) |
| `kora_studio/agents/text_contrast.py` | `decide()`: nuovo `correzioni_automatiche` (spento di default) e `manuale_bloccato`. In manuale non accende gradiente, né scrim, né sposta il testo; il QA dichiara il contrasto insufficiente senza imporre nulla. La decisione porta `manuale` e `correzioni_automatiche` **in ogni ramo**, anche quando il fondo non è misurabile |
| `kora_studio/agents/text_overlay.py` | il riposizionamento è saltato anche nel render in manuale senza correzioni; `_velo_sfondo` accetta colore e margine verticale; gradiente, ombra e contorno usano il colore scelto; `0` è un valore (margine, distanza, raggio, sfocatura) |
| `kora_studio/agents/typography_studio.py` | `stato()` espone `strategie_interattive` (id, etichetta, invasività, **campo**, stato) e `rinforzi` (booleani/colori/numeri con limiti); l'override di scena si legge con l'identità stabile; un override **vuoto** non cancella più lo stile salvato nell'anteprima |
| `kora_studio/api/app.py`, `kora_studio/__init__.py`, `production_json.py` | versione 3.7.4.2 |
| `kora_studio/frontend/src/components/TypographyStudio.tsx` | **riscritto**: salvataggio per differenza, bozza che si riallinea solo al cambio di selezione o dopo un salvataggio, sezioni Geometria (X/Y/rotazione/opacità), Carattere, Colore e contrasto (automatico/manuale, HEX, palette, soglia, **interruttore correzioni automatiche**), quattro rinforzi con colore e numeri (ombra: colore/intensità/distanza/sfocatura; contorno: colore/spessore/intensità; gradiente: colore/intensità; sfondo: colore/opacità/raggio/margine orizzontale e verticale), Animazioni con ingresso, uscita e **durata**, Strategie con interruttori veri, tre livelli di salvataggio, Annulla/Ripristina/Applica a tutte, anteprima con verdetto. Si apre sulla **prima scena che ha testi** |
| `kora_studio/frontend/src/lib/api.ts` | tipi aggiornati (`x`, `durata_animazione`, `correzioni_automatiche`, `strategie_interattive`, `rinforzi`) |
| `tests/kora_studio/test_v3742_tipografia_manuale.py` | **nuovo**, 14 prove: motore, limiti, pixel, API, tre livelli, anteprima ↔ render |
| `tools/audit_3742/riproduzione_tipografia.py` | **nuovo**, 8 prove di riproduzione (erano 5; le prove 6, 6b e 7 sono i difetti trovati durante le correzioni) |
| `tools/audit_3742/cattura_pannello.py` | **nuovo**: cattura i dati veri dell'API per provare il pannello |
| `tools/audit_3742/collaudo_pannello.mjs` + `pannello_prova.tsx` + `pannello_mock.ts` | **nuovo**: monta il componente **vero** in jsdom, tocca i controlli e registra cosa il pannello manda al motore (32 prove) |
| `tools/audit_3742/confronto_anteprima_mp4.py` | **nuovo**: anteprima contro fotogramma di MP4, misurato sui pixel |
| `tools/audit_3724/collaudo_pannelli.py` | 5 prove nuove sulla tipografia; scena di collaudo con testo a schermo; scrive in `consegna_3.7.4.2/` |

Non sono stati toccati: firma sonora, Voice Director, Mixer, Revisioni, Cestino,
database, schema delle migrazioni, font del Marchio.

## 3. Come è stato verificato (numeri, non impressioni)

| Prova | Prima | Dopo |
|---|---|---|
| Riproduzione dei difetti (`riproduzione_tipografia.py`) | **3/5** | **8/8** |
| Test nuovi `test_v3742_tipografia_manuale.py` | — | **14 passed** |
| Pannello vero in DOM (`collaudo_pannello.mjs`) | — | **32/32**, 46 controlli trovati |
| Suite `tests/kora_studio` (intera) | 6 fallimenti d'ambiente | **653 passed, 6 fallimenti d'ambiente** (ffprobe e motore locale assenti: dichiarati, non corretti) |
| Collaudo A/B con due MP4 reali | 20/22 · 0 fallite · 2 saltate | **20/22 · 0 fallite · 2 saltate** (le stesse, d'ambiente) |
| Collaudo pannelli (Voice Director, Mixer, Revisioni, Cestino) | 33/33 | **38/38** (5 nuove sulla tipografia) |
| Anteprima ↔ MP4 | non verificato | **colore, modalità e pixel uguali** (oro 16,1 % nell'anteprima, 17,2 % nel fotogramma; 0 pixel scuri nella fascia sotto il testo in entrambi) |

I numeri del confronto sono in `evidenze/confronto_anteprima_mp4.json` e la tavola
in `evidenze/confronto_visuale.png`: anteprima, fotogramma dell'MP4, e — per
memoria — com'era la 3.7.4.1 con il velo imposto.

## 4. Cosa l'utente vede adesso

* Sceglie **Completamente manuale**, mette il suo HEX: il colore resta quello, e
  **nessuno scrim, nessun gradiente, nessuno spostamento**. Se il contrasto non
  basta, il pannello lo scrive («sotto soglia»), non lo nasconde e non lo
  «risolve» al posto suo.
* Vuole il velo? Accende **Sfondo e scrim**, sceglie colore, opacità, raggio,
  margine orizzontale e verticale: quei numeri arrivano ai pixel.
* L'**interruttore delle correzioni automatiche** è spento di default. Acceso,
  il motore può aggiungere il velo per raggiungere la soglia — senza cambiare il
  colore scelto.
* Ogni **strategia** ha il suo interruttore: spegnerla vale sia per l'anteprima
  sia per l'MP4.
* Si salva **solo ciò che ha toccato**, al livello che sceglie: progetto, scena o
  singolo testo. I tre livelli si sommano e il pannello dice da dove viene ogni
  valore.

## 5. Installazione sul Mac (conservativa)

```bash
cd ~/Downloads/KORA_Studio_3.7.4.2
bash aggiorna_kora_3.7.4.2.sh --verifica   # non modifica nulla
bash aggiorna_kora_3.7.4.2.sh --applica    # backup in ~/KORA_backup_3.7.4.2_<data>
bash aggiorna_kora_3.7.4.2.sh --rollback "$HOME/KORA_backup_3.7.4.2_<data>"
```

Il pacchetto contiene l'interfaccia **già compilata** (`kora_studio/frontend/out`):
sul Mac non si compila niente. Lo script verifica il `MANIFEST.sha256`, ferma e
riavvia il backend, controlla che il processo usi i file installati e — novità di
questa release — che il motore rispetti la modalità manuale e che i controlli
nuovi siano nella UI compilata.

## 6. Limiti dichiarati

* **`ffprobe` non è nella sandbox** usata per la verifica: i due controlli che lo
  richiedono restano **saltati**, non «corretti». Sul Mac, dove `ffprobe` c'è,
  girano.
* I sei fallimenti della suite intera sono **d'ambiente** (ffprobe assente,
  engine locale non installato), gli stessi della 3.7.4.1.
* Le prove del pannello girano in jsdom: verificano controlli, etichette,
  comportamento e payload, **non i pixel dello schermo**. Le immagini del pannello
  si vedono aprendo `evidenze/pannello.html` (HTML del componente vero) e
  l'anteprima disegnata dal motore è in `evidenze/anteprima_manuale.jpg`.
