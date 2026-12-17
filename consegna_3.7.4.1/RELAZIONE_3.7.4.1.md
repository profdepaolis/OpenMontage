# Relazione — KORA Studio 3.7.4.1

**Correzione dell'audit macOS Intel sulla 3.7.4** · 19 novembre 2026
Pacchetto: `KORA_Studio_3.7.4.1.zip` · installazione conservativa con backup e rollback.

Questa release **non aggiunge funzioni**. Corregge i tre difetti dimostrati
nell'audit e rende il collaudo capace di dire la verità:

1. **i testi erano alti 8 px** perché i font del Marchio non erano nel pacchetto
   e su macOS i percorsi di ripiego non esistevano (Pillow ripiegava sul bitmap);
2. **il collaudo misurava il colore sbagliato** («blu» con una maschera gialla, mentre
   lo script imposta oro `#FFC400`), riportava una condizione su due e lasciava
   passare il cestino con `video_conservato=False`;
3. **il pacchetto del collaudo non era autosufficiente**: mancava la fixture,
   mancava il Python giusto per Pillow, non si verificava quale codice stesse girando.

La diagnosi completa, con numeri e prove, è in `DIAGNOSI_AUDIT_MAC.md`.

---

## Che cosa cambia, file per file

| File | Cambiamento |
|---|---|
| `kora_studio/agents/fonts.py` | **nuovo**. Un solo punto di risoluzione del font: marca → macOS → Linux → font utente → ripiego scalabile → errore con i percorsi provati. `diagnostica()` dice quale file si sta usando. |
| `kora_studio/agents/cinematic_editor.py` | `_load_font` delega a `fonts.carica_font` (prima: `load_default()` silenzioso). |
| `kora_studio/agents/hyperframes_captions.py` | `load_kora_font` delega allo stesso modulo. |
| `kora_studio/api/app.py` | versione 3.7.4.1; `fonts` entra nel censimento dei moduli caricati (si può verificare **nel processo**). |
| `kora_studio/__init__.py` | `__version__ = "3.7.4.1"`. |
| `kora_studio/agents/production_json.py` | `versione_motore` nel manifest: 3.7.4.1. Solo l'etichetta. |
| `tools/audit_3723/misure.py` | **nuovo**. Le misure del collaudo, in un modulo che i test possono chiamare: maschere dichiarate (`avorio`, `oro`, `blu`, `ink`), altezza del blocco di testo, scheda del video con SHA-256. |
| `tools/audit_3723/collaudo_ab.py` | autosufficiente (fixture accanto allo script, SHA-256 dichiarato, `--fixture`, `--cartella`, ri-esecuzione con il Python dell'app), asserzioni complete, `ok` dei render con i motivi, C9 con percorso+byte+SHA-256 in tre momenti, esiti distinti *superata / fallita / saltata*, `provenienza()` che dice quale codice e quale font stanno girando. |
| `tools/pack_374.py` | il pacchetto include `assets/kora/*.ttf` e `teaser01_originale.json`; parametrizzato (`--versione`, `--consegna`). |
| `tools/audit_3724/collaudo_pannelli.py` | versione attesa 3.7.4.1, riepilogo in `consegna_3.7.4.1/`. |
| `tests/kora_studio/test_v3741_font_e_collaudo.py` | **nuovo**. La dimensione richiesta arriva ai pixel anche senza font di marca; il bitmap sarebbe bocciato dalle nuove soglie; l'oro non conta mai come blu; la scheda del video distingue contenuti; il pacchetto contiene font e fixture. |

Nessun file della firma sonora, del mixer, del Voice Director, delle revisioni o del
database è stato toccato.

---

## Installazione sul Mac (conservativa)

Il pacchetto va scompattato **in una cartella qualsiasi** e lo script va lanciato da lì:
copre `kora_studio/`, aggiunge `assets/kora/*.ttf` e nient'altro.

```bash
# 1. prima si guarda, senza modificare niente
bash aggiorna_kora_3.7.4.1.sh --verifica

# 2. poi si applica (backup automatico in ~/KORA_backup_3.7.4.1_<data>)
bash aggiorna_kora_3.7.4.1.sh --applica

# 3. se qualcosa non va, si torna indietro con una riga
bash aggiorna_kora_3.7.4.1.sh --rollback "$HOME/KORA_backup_3.7.4.1_<data>"
```

Se l'installazione non è in `~/Documents/Kora Studio Light`, si aggiunge
`--cartella "…"`. Lo script **rifiuta** di applicare un pacchetto che non
corrisponde al `MANIFEST.sha256` o che non contiene i font.

Lo script verifica, oltre a quanto faceva la 3.7.4:

* che il processo in esecuzione usi **i file su disco** (impronta SHA-256 dei moduli,
  `fonts` compreso);
* che il testo a **70 e 90 px** sia alto almeno il 40% della dimensione richiesta —
  con il bitmap di Pillow sarebbe 8 px, quindi questa riga da sola avrebbe
  intercettato il difetto;
* che progetto, cestino e schema del database (5) siano intatti.

**Non** tocca: progetti, materiali del Vault, foto, musica, logo, impostazioni,
database, firma sonora, Voice ID, configurazioni Cartesia. Nessuna chiamata a
Cartesia: il collaudo usa un asset già approvato in libreria (0 chiamate).

---

## Come verificare che la correzione sia attiva

```bash
cd "$HOME/Documents/Kora Studio Light"
.venv/bin/python - <<'PY'
from kora_studio.agents import fonts
d = fonts.diagnostica()
print("font di marca:", d["cartella_marca"], "presente:", d["cartella_marca_esiste"])
for stile, scelta in d["scelte"].items():
    print(" ", stile, "→", scelta.get("file") or scelta.get("ripiego"))
for dim in (70, 90):
    f = fonts.carica_font(dim, sans=True)
    b = f.getbbox("IL VENTO CAMBIA")
    print(f"a {dim} px il testo è alto {b[3] - b[1]} px")
PY
```

Atteso: ogni stile punta a `…/assets/kora/*.ttf` e le altezze sono dell'ordine
della dimensione (≈ 51 px a 70, ≈ 82 px a 90). **Se compare `8`**, il pacchetto non
è quello giusto: il bitmap di Pillow è ancora in uso.

Poi, il collaudo completo (due MP4 reali, ambiente isolato, nessuna chiamata a pagamento):

```bash
.venv/bin/python collaudo_ab.py
```

Atteso su questa release: le verifiche superate, **zero fallite**, ed eventuali
**saltate** solo per misure che l'ambiente non permette (per esempio `ffprobe`
assente). Ogni verifica elenca le sue condizioni una per una; il file
`riepilogo.json` nella cartella indicata contiene gli esiti, gli SHA-256 dei due
render e quello della fixture.

---

## Risultati di questa release (sandbox Linux, per confronto)

| Prova | Esito |
|---|---|
| Collaudo pannelli (Voice Director, Mixer, Revisioni, Cestino, anteprime) | **33/33** |
| Collaudo A/B funzionale | **20/22 superate · 0 fallite · 2 saltate** (le due su `ok`: senza `ffprobe` il QA sul file non può misurare, quindi sono dichiarate saltate e non «fallite») |
| Testi del render A (90 px, due righe) | blocco alto **187 px**, 15.581 pixel di testo, in basso (y medio 1.498/1.920) |
| Testi del render B (70 px, una riga) | blocco alto **51 px**, **4.863 pixel oro `#FFC400`**, **0 blu**, in alto (y medio 351/1.920) |
| Cestino con sha256 del video | 2.342.598 byte, `sha256 08de4085d392…` identico prima, durante e dopo il ripristino |
| Suite `tests/kora_studio` | **640 passed · 5 skipped · 5 failed** (i cinque dovuti alla sandbox: manca `ffprobe`/PyAV; sul Mac FFprobe 8.0.1 c'è) |
| Firma sonora | invariata: `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` |
| Chiamate Cartesia | 0 |

Le evidenze (fotogrammi A/B della scena 3, riepiloghi JSON dei due collaudi) sono
nella cartella `evidenze/` e nei file `collaudo_ab.json` / `collaudo_pannelli.json`.

---

## Che cosa resta da verificare, e dove

1. **Sul Mac**, dopo l'aggiornamento: lo script stampa le altezze a 70 e 90 px. Se
   sono dell'ordine della dimensione, il difetto tipografico è chiuso e i due render
   devono uscire con il testo leggibile in entrambi i fotogrammi.
2. **La causa esatta di `ok=False`** sui due render: la 3.7.4 non la diceva. La
   3.7.4.1 stampa ogni controllo non-PASS con il suo esito — `FAIL` significa
   difetto dell'applicazione, `NOT_TESTED` significa misura non eseguibile. Se sul
   Mac compaiono `NOT_TESTED`, la causa è ambientale (per esempio un controllo che
   richiede un dato non dichiarato) e va letta come tale, non come guasto.
3. **Nessun intervento su database e installazione** è stato fatto da qui: la
   procedura è quella dello script, con backup e rollback.
