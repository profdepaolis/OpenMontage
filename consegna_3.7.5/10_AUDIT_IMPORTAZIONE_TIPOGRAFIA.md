# Audit 3.7.5 — importazione di un progetto nuovo: dove si perdono le impostazioni tipografiche

**Diagnosi, non patch.** Nessuna riga del motore è stata modificata, nessun
installer, nessun progetto creato sul Mac, nessun accesso al database reale,
nessuna chiamata a Cartesia, firma sonora non toccata. La riproduzione è stata
fatta in sandbox su un file `kora-reel/2` nuovo e su un file già presente nel
repository.

Progetto riferito: **KORA — Teaser 02 — Il mare si impara**, scena 2 `bottom` 73 px,
scena 4 `top` 80 px → sul Mac entrambe le scene escono `center` 60 px, con
provenienza «ruolo editoriale», riquadro scuro dietro le scritte, e la scena 1
sembra dissolversi morbidamente pur dichiarando `transizione: none`.

## Esito in una riga

**I valori espliciti del JSON non vengono sovrascritti: vengono persi.**
Arrivano intatti fino al protocollo normalizzato (`reel_spec`), e si fermano lì:
la funzione che costruisce l'elemento canonico (`testi.da_import`) legge lo stile
solo da un blocco annidato `testo["stile"]`, mentre il protocollo scrive i campi
**piatti** (`posizione`, `dimensione`, `colore`, …). L'elemento nasce con
`stile: {}` e da lì in poi tutto ciò che si vede — 60 px, `center`, fade delle
animazioni, contrasto automatico — è il **default di ruolo**, esattamente come
dichiara il pannello.

## Come è stato riprodotto (senza migrare nulla)

Tre file, nessun progetto, nessun database:

| file | che cosa dimostra |
| --- | --- |
| `evidenze/riproduzione/teaser02_contratto.json` | il Teaser 02 ricostruito con gli stili **come vuole il protocollo** (campi piatti nel testo): scena 2 `bottom` 73, scena 4 `top` 80, scena 1 `transizione: none` |
| `evidenze/riproduzione/teaser02_blocco_scena.json` | gli stessi valori scritti in un blocco `tipografia` **di scena** — variante che il protocollo ignora in silenzio |
| `docs/KORA_Teaser_01_Il_Vento_v2.json` | il file di riferimento **già nel repository**: `dimensione: 64` e `72` dichiarati, persi allo stesso modo |

Strumento usato (nuovo, sola lettura): `tools/audit_375/diagnosi_import_tipografia.py`.
Importa in memoria, stampa la traccia e l'elenco delle perdite; non scrive nel
database e non disegna niente.

```bash
PYTHONPATH=. python tools/audit_375/diagnosi_import_tipografia.py \
  --json evidenze/riproduzione/teaser02_contratto.json --out rapporto.json
```

Trascrizioni integrali: `evidenze/json/diagnosi_import_tipografia.txt` (tre file);
rapporti JSON: `evidenze/json/diagnosi_import_*.json`.

## La traccia, stadio per stadio

Valori del Teaser 02 ricostruito, scena 2 e scena 4:

| stadio | scena 2 | scena 4 | dove |
| --- | --- | --- | --- |
| file `kora-reel/2` | `posizione: bottom`, `dimensione: 73` | `posizione: top`, `dimensione: 80` | il tuo JSON |
| protocollo normalizzato | `{"posizione": "bottom", "dimensione": 73}` | `{"posizione": "top", "dimensione": 80}` | `kora_studio/reel_spec.py:295` (posizione), `:329` (campi facoltativi), `:333` (contrasto) |
| elemento canonico | **`{}`** | **`{}`** | `kora_studio/agents/testi.py:374` → `:387` |
| mirror `screen_texts` | `"stile": {}` | `"stile": {}` | `kora_studio/agents/testi.py:276-320` |
| Piano Effettivo di Composizione | `center`, **60**, provenienza `ruolo` | `center`, **60**, provenienza `ruolo` | `agents/typography.py:727` (base di ruolo), `:732` (`_campi_testo`: niente da leggere), `agents/piano_composizione.py:105` |
| pannello Typography Studio | `center`, 60, provenienza `ruolo` | idem | `agents/typography_studio.py:53` (stessa funzione `typography.risolvi`) |

Riga decisiva, `kora_studio/agents/testi.py:387`:

```python
"stile": testo.get("stile") if isinstance(testo.get("stile"), dict) else {},
```

e confronto con la riga gemella, `kora_studio/agents/testi.py:168`
(`_da_testi_schermo`, il percorso che deriva gli elementi dai campi di ieri):

```python
"stile": {
    k: v for k, v in testo.items()
    if k not in ("testo", "inizio", "fine", "ruolo", "stile", "attivo", "id")
    and not isinstance(v, (dict, list))
},
```

Il percorso **legacy** solleva i campi piatti nello stile; il percorso **di
importazione** no. È l'unica differenza fra i due, ed è tutta la causa.

### Quanto è generale

Non riguarda solo posizione e dimensione. Nella prova con una scena che dichiara
`posizione: bottom`, `dimensione: 73`, `animazione_ingresso: "nessuna"`,
`animazione_uscita: "nessuna"`, `contrasto: {automatico: false, colore: "#00FF88",
sfondo: {attivo: false}}` l'elemento canonico riceve `{}` e il piano produce
`center`, `60`, `fade_in`, contrasto assente. **Si perdono: posizione,
dimensione, colore, allineamento, spaziatura, opacità, font, animazioni,
contrasto.** Cioè tutto ciò che il JSON poteva dire sull'aspetto.

## Le cause, in ordine di gravità

### D1 — I campi di stile piatti non entrano nell'elemento (causa primaria)

* Dove: `kora_studio/agents/testi.py:374-397` (`da_import`), chiamata da
  `kora_studio/reel_spec.py:864-869` (`costruisci_scene`).
* Effetto: l'elemento nasce con `stile: {}`; ogni livello successivo non ha nulla
  da correggere e si applicano i default di ruolo.
* È **silenzioso**: il protocollo non produce avvisi, il rapporto di importazione
  non dice nulla, il pannello mostra «ruolo» come se fosse normale.

### D2 — Il blocco `contrasto` del testo si perde insieme al resto

* Dove: `reel_spec.py:333` valida il blocco e lo mette in `voce["contrasto"]`;
  `testi.py:387` non lo copia (non è dentro `testo["stile"]`).
* Effetto: dal JSON **non si può chiedere** un colore manuale né spegnere il velo.
  In `reel_spec._contrasto_testo` (`:217-262`) non passa nemmeno `consentito`
  (accetta `attivo`, `opacita`, `raggio`, `margine`), mentre il motore ragiona su
  `consentito`/`attivo` (`text_contrast.py:769-772`).

### D3 — La precedenza è rovesciata rispetto a quella richiesta

Oggi `typography.risolvi` applica, dall'ultimo al primo (l'ultimo vince):

| # | livello | riga | vince su |
| --- | --- | --- | --- |
| 1 | ruolo (`STILI_RUOLO`) | `typography.py:727` | — |
| 2 | campi del testo importato | `:732-735` | ruolo |
| 3 | impianto **globale** del progetto | `:737-741` | importato |
| 4 | stile di **scena** | `:757-760` | globale |
| 5 | stile per indice nella scena | `:761-771` | scena |
| 6 | stile scritto **nell'elemento** | `:775-778` | tutto |

Misurato (`evidenze/json/precedenza_livelli.txt`): un elemento che dichiara
73/bottom con un globale di progetto a 60/center finisce a **60/center,
provenienza `progetto`**. Il JSON perde contro il progetto.

Richiesta dall'audit: **manuale > JSON esplicito > preset e ruolo > default**.
Oggi la coppia «JSON» / «progetto» è invertita, e — punto importante — le scelte
manuali del pannello **non** vivono nell'elemento: `typography_studio.salva`
(`:206-266`) le scrive nell'impianto (`globale`, `scene`, `scene.testi[indice]`).
Quindi «manuale» oggi coincide con «progetto/scena», ed è per questo che
l'inversione non si può correggere senza distinguere **da dove viene** il globale.

### D4 — Il riquadro scuro: correzione applicata senza una scelta esplicita

* Il velo nasce in `text_contrast.decide` (`:860-935`): se il contrasto misurato
  sotto le lettere è sotto soglia, il motore prova, nell'ordine, gradiente
  localizzato → riposizionamento → scrim localizzato → sfondo semitrasparente.
* I default (`text_contrast.py:74-79`) sono: ombra **attiva**, gradiente
  *consentito*, sfondo/velo *consentito*, contorno spento.
* `correzioni_automatiche` (default `False`, `typography.py:377`) viene letta **solo**
  nel ramo del colore manuale (`text_contrast.py:868-874`): in modalità automatica
  — che è la modalità predefinita — non ferma nulla.
* Con D1, la richiesta di contrasto del testo è vuota: `_richiesta_contrasto`
  (`text_overlay.py:402-421`) parte dai default, quindi il motore decide da solo.

Distinzione richiesta, in chiaro:

| correzione | chi la autorizza oggi |
| --- | --- |
| ombra morbida | default (`attiva: true`), nessuna scelta |
| gradiente localizzato | default `consentito: true` + modalità automatica |
| scrim / velo (il «riquadro scuro») | default `consentito: true` + modalità automatica |
| riposizionamento del testo | default (`consenti_riposizionamento: true`) |
| colore manuale con velo consentito | **scelta esplicita**: `correzioni_automatiche: true` |
| niente velo | **solo scelta esplicita**: `sfondo.consentito: false` o manuale senza correzioni |

Quindi: nel progetto nuovo il velo non è stato «autorizzato» da nessuno, ed è
anche più probabile del dovuto perché il testo non sta dove il JSON lo voleva
(73 px `bottom` invece di 60 px `center`) e il motore misura un fondo diverso.

### D5 — Le transizioni dichiarate non vengono applicate: il campo è inerte

* Il protocollo valida `transizione` (`reel_spec.py:715-721`, default
  `cross_dissolve` se il campo manca) e `costruisci_scene` la salva
  (`:844`). Il pannello la mostra, il manifest la esporta
  (`cinematic_editor.py:847`, `:1079`).
* **Nessuno la esegue.** Non esiste alcun `xfade` nel motore: la parola compare
  zero volte in `kora_studio/`. Il montaggio concatena le clip
  (`cinematic_editor.py:587`), l'anteprima pure (`:1099`); l'unica
  dissolvenza applicata è quella **finale** del Reel.
* Conseguenza per la scena 1 del Teaser 02: il `none` dichiarato non può essere
  «violato» dal montaggio, perché il montaggio non lo legge — ma non può nemmeno
  essere rispettato, perché non c'è nulla che lo rispetti. Quella morbidezza ha
  un'altra origine, e le candidate sono tre, in quest'ordine:
  1. **il fade d'ingresso del testo** — `animazione_ingresso` vale `fade_in` per
     default di ruolo (0,45 s di alpha): una scritta che «appare piano» su un
     taglio secco si legge come dissolvenza. Se il JSON chiedeva
     `animazione_ingresso: "nessuna"`, quel «nessuna» è stato perso da **D1**;
  2. **il movimento di camera** — `movimento` è `static_breathe` quando il campo
     non c'è (`reel_spec.py:673`), cioè uno zoom lentissimo che ammorbidisce
     il primo secondo;
  3. **il materiale stesso** (i primi fotogrammi della clip sorgente).

## Proposta di correzione (da approvare, non applicata)

Sei interventi, in ordine di necessità. Nessuno tocca l'audio, la firma, la
migrazione o i progetti esistenti.

| # | intervento | file / funzione | rischio |
| --- | --- | --- | --- |
| P1 | `da_import` conserva i campi piatti: lo stile dell'elemento si costruisce come in `_da_testi_schermo` (stessa lista di esclusione), più `contrasto` | `agents/testi.py:374-397` | basso: riempie un dizionario che oggi è sempre vuoto; nessun progetto esistente cambia (gli elementi in archivio hanno già `stile: {}` o uno stile scritto dal pannello) |
| P2 | precedenza: `ruolo` → `preset/globale se preset` → **importato** → `globale/scena/testi` (manuale) → `elemento_stile` | `agents/typography.py:727-778` | medio: tocca l'ordine con cui si decide lo stile. Richiede un marcatore `impianto["globale_origine"]` = `preset` \| `manuale` (assente = `manuale`, così i progetti di oggi non cambiano) e `impianto["scene"][…]["origine"]` per gli override di scena |
| P3 | l'importazione **dichiara** ciò che non ha letto: avviso per ogni chiave sconosciuta in `testi_schermo[]` e per ogni campo di stile non riconosciuto; sezione «tipografia» nel rapporto di importazione | `reel_spec._testi_schermo` (`:265-343`, come già fa `_contrasto_testo`), `api/app.py` (rapporto) | basso: solo avvisi |
| P4 | il contratto pubblica il vocabolario dei testi: `limiti()["testi_schermo"]` con i campi ammessi e i loro sinonimi | `reel_spec.limiti()` | basso, ma va riallineato il documento dato a ChatGPT |
| P5 | contrasto: `_contrasto_testo` accetta anche `consentito`; `correzioni_automatiche: false` vale anche in modalità automatica **oppure** il piano dichiara «correzione automatica: scrim/gradiente» con il motivo | `reel_spec.py:217-262`, `text_contrast.py:868`, `piano_composizione` | alto se si cambiano i default: i testi dei progetti esistenti cambierebbero aspetto. Consigliata la seconda strada (dichiarare, non cambiare) |
| P6 | transizioni: o si implementa il `xfade` per i quattro tipi dichiarati, o si dichiara nel pannello e nel manifest «registrata, non applicata» | `cinematic_editor.py` (montaggio) | alto se si implementa (cambiano durate e fotogrammi); basso se si dichiara |

### Prove da aggiungere prima della patch

1. **Importazione**, unitaria: un file con `posizione`/`dimensione`/animazioni/contrasto
   piatti → gli elementi hanno quei valori in `stile`, con `stile_origine: "import"`.
2. **Precedenza**, unitaria: importato 73/bottom + globale manuale 60/center →
   vince il manuale; importato 73/bottom + preset → vince l'importato;
   + scelta manuale sull'elemento → vince il manuale.
3. **Regressione**: `docs/KORA_Teaser_01_Il_Vento_v2.json` importa 64 e 72 px, non 60.
4. **Contrasto**: con `sfondo.consentito: false` nel testo, il piano non applica
   velo; in automatico senza scelta, il piano **dichiara** la correzione.
5. **Transizioni**: o un test che verifica il fotogramma di giunzione, o un test
   che verifica la dichiarazione «non applicata» — purché una delle due sia vera.

### Cosa va ricollaudato dopo la patch

Le 32 prove della 3.7.5 (`04_collaudo_32_prove.md`), in particolare P1–P6
(posizionamento ed elementi), più la suite completa e il collaudo reale su un
progetto nuovo — perché P2 cambia l'ordine delle precedenze, che è esattamente
ciò che il collaudo del Teaser 01 aveva verificato nel verso opposto.

## Cosa non è stato toccato

- motore 3.7.5: nessuna riga modificata (nessuna patch, nessun installer);
- firma sonora `d7d6ebae…52b2`: non rigenerata, non sfiorata;
- nessuna chiamata a Cartesia;
- database reale e progetti esistenti: non aperti, non migrati, non modificati;
  la riproduzione usa file e memoria, `KORA_DATA_DIR` punta a una cartella
  temporanea, e nessun progetto viene creato;
- baseline `v3.7.5-mac-intel-baseline`: intatta; questa diagnosi è sola lettura.

## Se vuoi che la diagnosi giri sul *tuo* JSON

Sul Mac, senza installare niente:

```bash
cd "$HOME/Documents/Kora Studio Light"
PYTHONPATH=. .venv/bin/python tools/audit_375/diagnosi_import_tipografia.py \
  --json "/percorso/al/teaser02.json"
```

Lo strumento è in questo repository (`tools/audit_375/diagnosi_import_tipografia.py`)
e non fa altro che leggere: se il tuo file dichiara i valori in un blocco
`tipografia` di scena o con nomi come `dimensione_px`, il rapporto lo dice alla
riga «campi di scena ignorati»; se li dichiara piatti nel testo, li vedrai
arrivare al protocollo e sparire subito dopo, con la causa accanto.
