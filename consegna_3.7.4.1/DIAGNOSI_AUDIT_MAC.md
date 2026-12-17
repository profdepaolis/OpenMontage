# Diagnosi — audit indipendente macOS Intel · KORA Studio 3.7.4

**Versione corretta:** 3.7.4.1 · **data:** 19 novembre 2026
**Materiali esaminati:** archivio `KORA_3.7.4_COLLAUDO_MAC_EVIDENZE.zip`
(4.881.339 byte, 32 fotogrammi, misure della zona tipografica) e la release 3.7.4
così come installata sul Mac (`/Users/rapace/Documents/Kora Studio Light`).

Ogni affermazione qui sotto ha una prova riproducibile in questo repository.
Nessuna funzione nuova: solo i tre difetti dimostrati.

---

## 1. Il difetto tipografico: i font del Marchio non erano nel pacchetto

### Che cosa si vedeva

| | Mac 3.7.4 | Linux 3.7.4 (riferimento sano) |
|---|---|---|
| fotogramma A, scena 3 | zona del testo **≈ 108 × 8 px** | **501 × 187 px** |
| fotogramma B, scena 3 | testo minuscolo, in alto | **595 × 51 px** |
| pixel di testo (inchiostro) | poche decine | **15.581** (A) · **5.969** (B) |

A 7 secondi il testo c'era, era al posto giusto, nel colore giusto — ma alto otto
pixel. Non un problema di dimensione nominale (90 px in A, 70 px in B) né di
posizione (A in basso, B in alto funzionano).

### La causa

`kora_studio/config.py` dichiara gli asset fuori dal pacchetto:

```python
ASSETS_KORA_DIR = REPO_ROOT / "assets" / "kora"
```

`tools/pack_374.py` copiava solo `kora_studio/**`: **i tre `.ttf` del Marchio non
viaggiavano con l'installazione**. I ripieghi scritti nel codice erano percorsi
Linux (`/usr/share/fonts/truetype/dejavu/…`), che su macOS non esistono. Il
risultato era `ImageFont.load_default()` — e il font di ripiego di Pillow è un
**bitmap da 10 px che ignora la dimensione richiesta**. Misurato qui:

```
ImageFont.load_default()            → bbox «IL VENTO CAMBIA» = 84 × 8   (a qualunque size)
ImageFont.load_default(size=44)     → 362 × 32                          (Pillow ≥ 10.1)
assets/kora/SpaceGrotesk.ttf a 44   → 353 × 33                          (il font del Marchio)
```

Otto pixel di altezza: esattamente quello che si vede nei fotogrammi del Mac. Il
render non falliva, nessuna eccezione, nessun avviso: `load_default()` non
solleva errori, restituisce un font più piccolo di dieci volte.

### La correzione (`kora_studio/agents/fonts.py`, nuovo)

Un solo punto di risoluzione per tutti i testi del video:

1. **font di marca** in `assets/kora/` — che ora il pacchetto include;
2. **font di sistema macOS** (`/System/Library/Fonts/Supplemental/{Georgia,Times New
   Roman,Didot,Helvetica,Arial}.ttf`, `Helvetica.ttc`, `/Library/Fonts/Arial.ttf`);
3. **font di sistema Linux** (DejaVu, Liberation) — invariato per il collaudo;
4. **font dell'utente** (`~/Library/Fonts`, `~/.fonts`);
5. ripiego **scalabile** `load_default(size=…)`, che rispetta la dimensione;
6. solo se anche quello manca: `RuntimeError` con **l'elenco dei percorsi provati** —
   meglio un errore chiaro che un video con il testo illeggibile.

`cinematic_editor._load_font` e `hyperframes_captions.load_kora_font` ora delegano
a `fonts.carica_font`: niente più copie divergenti della stessa logica.

Verifica, simulando un Mac senza font di marca e senza DejaVu:

| dimensione richiesta | altezza glifo prima (bitmap) | altezza glifo dopo (ripiego scalabile) |
|---|---|---|
| 70 px | **8 px** | **53 px** |
| 90 px | **8 px** | **82 px** |

---

## 2. Il colore: il test si chiamava «blu» e misurava il giallo

Il collaudo 3.7.4 impostava per la scena 3 del render B il colore manuale
**ORO `#FFC400`** (`stile_pannello()` → `contrasto: {automatico: false, colore: "#FFC400"}`)
e poi verificava:

```python
verifica("B · colore manuale blu rispettato",
         fb["blu"] > 40 and fb["chiari"] > 50, ...)
```

con la maschera

```python
if r > 200 and g > 150 and b < 80:   # chiamata «blu»
```

`r > 200, g > 150, b < 80` **è giallo**, non blu. Su Linux il test «passava»
contando i pixel dorati (1.166 campionati) e chiamandoli blu; sul Mac, con il
testo alto 8 px, ne trovava 1 e falliva. In nessuno dei due casi misurava ciò che
dichiarava.

Correzione: maschere separate e **dichiarate** in `tools/audit_3723/misure.py`
(`avorio` `#F7F3EA`, `oro` `#FFC400`, `blu` vero, `ink`), e l'asserzione dice
quello che verifica: *«B · colore manuale oro #FFC400 rispettato»*, con tre
condizioni elencate una per una. Un test in `tests/kora_studio/` prova che
l'oro non conta mai come blu.

Misure dei render 3.7.4.1 (fotogrammi in `evidenze/`):

| | ink | avorio | oro | blu | y medio | blocco di testo |
|---|---|---|---|---|---|---|
| A, scena 3 | 15.581 | 13.904 | 0 | 0 | 1.498 / 1.920 | **187 px** (due righe, 90 px) |
| B, scena 3 | 5.969 | 0 | **4.863** | 0 | 351 / 1.920 | **51 px** (70 px) |

---

## 3. Le asserzioni: due fallimenti su 17 che non dicevano la verità

Il Mac ha riportato 15/17. I due fallimenti:

**a) «B · il testo è in alto dopo la modifica» — y = 304 < 768.** La condizione
era `fb["chiari"] > 50 and fb["y_medio"] < fb["altezza"] * 0.4`. Il messaggio
stampava **solo** `y_medio`: la posizione era corretta (304 < 768), a fallire era
la **quantità di pixel di testo** — conseguenza del font da 8 px. Un messaggio
che mostra una condizione su due manda a cercare il difetto nel posto sbagliato.
Ora ogni verifica elenca tutte le condizioni con sì/NO, e c'è una verifica
dedicata all'altezza del blocco (`0,4 × dimensione` è la soglia che il bitmap non
può superare).

**b) «B · colore manuale blu rispettato» — 1 pixel contro 1.166.** Vedi sopra:
maschera sbagliata + testo minuscolo. Non era un difetto dell'applicazione.

**c) Il test del cestino (C9) passava con `video_conservato=False`.** Il valore
era calcolato **dentro il messaggio**, mai asserito: un `False` stampato accanto a
un OK. Ora il video si segue in tre momenti — prima del cestino, mentre è nel
cestino, dopo il ripristino — con **percorso, dimensione e SHA-256** in tutte e
tre le fasi, e nove condizioni asserite (una voce per condizione). Esecuzione
3.7.4.1: 2.342.598 byte, `sha256 08de4085d392…` identico prima, durante e dopo.

**d) «Entrambi i render con `ok=False`» — il collaudo non lo guardava.** `ok` è
`qc.pronto_per_pubblicazione and qa.pronto`, e `qa.pronto` richiede **zero**
controlli `NOT_TESTED` oltre a zero `FAIL`. Il collaudo 3.7.4 non asseriva `ok` e
non stampava i motivi. 3.7.4.1:

* asserisce `ok=True` per A e per B;
* prima stampa **ogni controllo non-PASS**, diviso fra `qc` e `qa`;
* distingue le cause: `FAIL` = difetto dell'applicazione, `NOT_TESTED` = misura
  non eseguibile in quell'ambiente (es. `ffprobe` assente) → in quel caso la
  verifica è **SALTATA**, non «fallita», e il riepilogo le conta a parte.

Nella sandbox di questo audit `ffprobe` non esiste, quindi le due verifiche sono
onestamente **saltate** (20/22 superate, 0 fallite, 2 saltate). Sul Mac, dove
FFprobe 8.0.1 c'è, la stessa esecuzione dirà il motivo esatto di `ok=False`, se
ancora c'è.

---

## 4. Il confezionamento del collaudo

| Difetto 3.7.4 | Correzione 3.7.4.1 |
|---|---|
| la fixture `teaser01_originale.json` non era nel pacchetto e lo script la cercava in `docs/` e nei percorsi di sviluppo | la fixture viaggia **accanto allo script**; `--fixture PERCORSO` la indica; `--cartella` dichiara l'installazione |
| nessuno verificava **quale** fixture si stesse usando | SHA-256 dichiarato e confrontato all'avvio: `ef645e63…65ef`. Se il file è un altro (per esempio `docs/KORA_Teaser_01_Il_Vento_v2.json`, che è **diverso**), il collaudo lo dice |
| il collaudo non trovava PIL fuori dalla `.venv` | si ri-esegue con il Python dell'applicazione (`<installazione>/.venv/bin/python`) via `os.execv`, oppure dice esattamente quale interprete usare |
| non si sapeva se il codice usato era quello installato | `provenienza()` stampa interprete, percorso di `kora_studio`, SHA-256 di `text_overlay`, `fonts`, `cinematic_editor`, `production_json` e li **confronta** con l'installazione dichiarata |
| i font assenti passavano inosservati | `provenienza()` stampa il font scelto per ogni stile (file o ripiego) |

Nota sull'installer: la build di `cryptography` fallita sul Mac (OpenSSL/pkg-config)
resta un problema dell'ambiente, **non dell'applicazione**: la `.venv` c'era già con
Python 3.12.10 e Pillow 13.0.0, `pip check` pulito. La correzione giusta era usare
l'interprete della `.venv`, non installare pacchetti a mano.

---

## 5. Che cosa non è stato toccato

* **Firma sonora ufficiale**: SHA-256 `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`
  — invariata, non rigenerata.
* **Nessuna chiamata Cartesia** (0 in tutti i collaudi: il collaudo usa un asset
  approvato in libreria).
* **Database e installazione reale del Mac**: nessun intervento; la procedura di
  aggiornamento è `--verifica` → `--applica` (con backup e `--rollback`).
* **Funzionalità 3.7.4**: intatte. Suite `tests/kora_studio`: **640 passed, 5 skipped,
  5 failed** — e i cinque fallimenti sono tutti d'ambiente, verificati uno per uno:
  manca `ffprobe`/PyAV in questa sandbox (`ffprobe non disponibile e PyAV non
  utilizzabile (ModuleNotFoundError)`), mentre sul Mac FFprobe 8.0.1 c'è. Collaudo
  pannelli: **33/33**. Collaudo A/B: **20/22, 0 fallite, 2 saltate** (le due su `ok`
  del render, saltate perché il QA non può misurare il file senza ffprobe).
