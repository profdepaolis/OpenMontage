# Importazione e precedenze — come si decide, campo per campo

## 1. Che cosa l'importatore conserva

Prima della 3.7.5.1 `testi.da_import` leggeva **un solo posto**: `testi_schermo[i]["stile"]`.
Il protocollo `kora-reel/2`, però, scrive i campi **piatti** (`posizione`, `dimensione`,
`colore`, …). Il risultato era un elemento con `stile: {}` e i default di ruolo al posto
dei valori dichiarati: un testo nato `bottom`/73 arrivava al montaggio `center`/60.

Ora l'elenco dei campi è esplicito, in un posto solo (`testi.CAMPI_STILE_IMPORT`), e
`reel_spec` pubblica lo stesso vocabolario in `limiti()["testi_schermo"]`:

| gruppo | campi |
| --- | --- |
| testo | `testo`, `text`, `inizio`, `fine`, `ruolo` |
| geometria | `posizione`, `allineamento`, `x`, `y`, `larghezza_massima`, `gestione_righe` |
| carattere | `font`, `famiglia`, `dimensione`, `peso`, `interlinea`, `spaziatura` |
| colore | `colore`, `colore_hex`, `opacita` |
| movimento | `animazione_ingresso`, `animazione_uscita`, `durata_animazione` |
| rinforzi | `ombra`, `contorno`, `gradiente`, `sfondo`, `contrasto` |

Gli stessi campi valgono **anche** dentro `stile` (o `tipografia`), e i nomi alternativi
sono ricondotti al canonico: `dimensione_px`/`size_px`/`font_size`/`dimension` →
`dimensione`; `position` → `posizione`; `align` → `allineamento`; `color` → `colore_hex`;
`style`/`tipografia` → `stile`. Un campo che resta sconosciuto non passa in silenzio:
finisce negli `avvisi` della risposta (`…: campo non riconosciuto, ignorato`).

### Conflitto fra le due forme

Se la stessa chiave compare piatta **e** annidata con valori diversi, vince il campo
piatto (è la forma che il protocollo valida) e il conflitto viene **registrato**:

```json
"origine": {
  "tipo": "import",
  "conflitti": {
    "dimensione": {"vince": "piatto", "piatto": 73, "annidato": 60}
  }
}
```

Un default scritto dall'importatore non è una dichiarazione: se il blocco annidato dice
`posizione: "bottom"` e il file non dichiara nulla di piatto, il default `center`
dell'importatore viene allineato e **non** nasce un falso conflitto.

### `false` e `0` sono valori

`opacita: 0`, `spaziatura: 0`, `sfondo: {attivo: false}`, `correzioni_automatiche: false`
restano quelli che sono: nessun campo viene sostituito «perché è falso».

## 2. Precedenze: chi vince, per ogni singolo campo

`typography.risolvi` applica i livelli dal più debole al più forte, **campo per campo**
(non blocco per blocco):

| ordine | livello | chi lo esprime |
| --- | --- | --- |
| 1 | `ruolo` | default dello stile di ruolo (`editoriale`, `cinematico`, …) |
| 2 | `preset` | preset di progetto applicato dal pannello (`globale_origine: "preset"`) |
| 3 | `import` | valore esplicito del file (`stile_origine: "import"`) |
| 4 | `manuale` | modifica nel pannello: progetto → scena → testo → elemento |

Il risultato porta due mappe, entrambe mostrate nel pannello:

* `livelli[campo] = {livello, ambito}` — chi ha vinto e **dove** è stato deciso
  (`progetto`, `scena`, `testo`, `elemento`, `default`);
* `provenienza[campo]` — la forma storica (`scena`, `elemento`, `ruolo`), invariata per non
  rompere pannello e test esistenti.

Misura di riferimento (dal collaudo, `precedenze.*`):

| situazione | `posizione` | `dimensione` | livello |
| --- | --- | --- | --- |
| solo JSON (scena 2 del Teaser 02) | `bottom` | 73 | `import` |
| preset di progetto 40 px / `top` | `bottom` | **73** | `import` (il preset non scavalca) |
| modifica manuale di progetto 50 px | `bottom` | **50** | `manuale`, ambito `progetto` |
| modifica manuale di scena 58 px / `center` | **`center`** | **58** | `manuale`, ambito `scena` |
| dopo scrittura e rilettura delle preferenze | `center` | **58** | `manuale` (persiste) |
| campi non toccati dal pannello | — | colore `#B59A62`, spaziatura 2 dal JSON | `import` |

## 3. Perché i livelli non si mescolano

Un solo `stile` per elemento, con un livello per campo, evita due difetti visti nella
3.7.5: un preset che riportava indietro i valori del file, e un salvataggio del pannello
che riscriveva **tutto** lo stile (cancellando ciò che il JSON aveva dichiarato). Il
pannello ora salva solo i campi modificati (`differenza()` in `TypographyStudio.tsx`) e
non rispedisce i campi di dichiarazione del motore (`autorizzazione`,
`_correzioni_dichiarate`).

## 4. Ambiti delle modifiche manuali

| ambito | chiave dell'impianto | vale per |
| --- | --- | --- |
| progetto | `globale` | tutti i testi, se nessuno più specifico parla |
| scena | `scene["uid:…"]` (o il numero, per i progetti vecchi) | i testi di quella scena |
| testo | `scene["uid:…"]["testi"]["<id elemento>"]` | quel testo, anche dopo uno spostamento |
| elemento | `elemento_stile` sul singolo elemento | quello che il montaggio ha in mano |

L'override di scena e di testo si aggancia all'**identità** della scena e dell'elemento,
non all'indice: spostare un testo nella scena non trasferisce lo stile a un altro.
