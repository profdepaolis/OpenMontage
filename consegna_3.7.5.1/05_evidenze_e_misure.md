# Evidenze e misure

Tutto quello che segue è prodotto da un comando solo, riproducibile:

```
KORA_DATA_DIR=/tmp/kdata PYTHONPATH=. python tools/collaudo_3751/collaudo_3751.py --out /tmp/collaudo_3751
```

Gli output sono in `evidenze/`: `collaudo_3751.json` (le 32 verifiche, con le misure),
`fotografia_3751.json` (Teaser 01 e piano della firma, per il confronto con la baseline),
`collaudo_baseline_375.json` (lo stesso collaudo eseguito sul motore 3.7.5) e tre PNG.

## 1. Il carattere arriva ai pixel

Due disegni della stessa scena (Teaser 02, scena 2, `bottom`, oro `#B59A62`):
uno con la dimensione del file, uno con il default di ruolo di prima.

| PNG | dimensione dichiarata | altezza reale delle lettere | larghezza | posizione |
| --- | --- | --- | --- | --- |
| `evidenze/scena2_bottom73.png` | 73 px | **67 px** | 564 px (x = 257) | y = 1527 (in basso) |
| `evidenze/scena2_bottom60_riferimento.png` | 60 px | 55 px | 468 px (x = 305) | y = 1540 |

Le due immagini sono la stessa scritta con la stessa frase: cambia solo il numero che il
file dichiarava. Sulla baseline la prima sarebbe uscita identica alla seconda (`58 px` di
lettere, `center`).

## 2. Il colore dichiarato arriva ai pixel

Nella baseline il colore del file restava in `colore_hex` mentre il disegnatore leggeva
`colore` (l'avorio di ruolo): il PNG usciva **avorio** con un file che chiedeva oro. La
prova ora guarda i pixel, non i dizionari (`test_il_colore_importato_non_diventa_avorio`):
oltre metà dei pixel opachi del PNG sono entro ±24 dal valore `#B59A62`.

Lo stesso difetto valeva per il carattere: `kora_sans` non era un nome del motore
tipografico e veniva ricondotto a `brand_default` (Playfair). Ora il protocollo e il
motore parlano la stessa lingua (`kora_sans → space_grotesk`, `kora_serif →
brand_default`), verificato in `test_la_famiglia_del_protocollo_arriva_al_disegnatore`.

## 3. Contrasto negato: nessun intervento, misura dichiarata

Fondo chiaro simulato (p98 = 0,95 — il caso in cui nasceva lo scrim), testo con
`correzioni_automatiche: false`:

| campo | valore |
| --- | --- |
| `sfondo.attivo` (velo) | `false` |
| `gradiente.attivo` | `false` |
| `posizione_scelta` | `null` |
| `colore_hex` | `#F7F3EA` (dichiarato, non scelto dal motore) |
| `rapporto` | **1,07** — sotto la soglia 6,08 richiesta con margine |
| `sotto_soglia` | `true` (dichiarato, non nascosto) |
| `correzioni_applicate` | `[]` |
| `intervento` | `ombra` (l'ombra è stile, non correzione) |

Con `correzioni_automatiche: true` lo stesso fondo produce `["ombra",
"scrim_localizzato"]` e `intervento: "velo"`: la differenza fra «misurare» e «poter
cambiare» è misurabile, non raccontata.

## 4. Il piano dichiara ciò che farà

| scena | autorizzazione | correzioni permesse | livello della dimensione |
| --- | --- | --- | --- |
| 1 | `ereditata` | `true` | `import` |
| 2 | `ereditata` | `true` | `import` |
| 3 | `ereditata` | `true` | `import` |
| 4 | **`negata`** | **`false`** | `import` |
| 5 | — (nessun testo) | — | — |

Transizioni: `none, cross_dissolve, warm_fade, cross_dissolve, fade_black` — tutte
`applicata_dal_montaggio: false`, e `fonti.transizioni` dice «registrate, non applicate
dal montaggio».

## 5. Nessuna doppia scritta

Il file dichiara 4 testi; il progetto prodotto ha 4 elementi, uno per testo
(`import.doppie_scritte`). Nessuna derivazione dai campi legacy `title_text` /
`subtitle_text`, che nella 3.7.5 producevano la scritta doppia.

## 6. Teaser 01: stessa fotografia, decisioni identiche

`evidenze/fotografia_3751.json` contiene, per i 4 testi del progetto reale migrato:
dimensione, posizione, colore, famiglia, ruolo, spaziatura, opacità e — per il contrasto —
colore, intervento, ombra, contorno, gradiente, sfondo, spostamento. Confronto con la
baseline 3.7.5:

* **stile identico** in tutti e 4 i testi (unica differenza: il campo nuovo
  `autorizzazione: negata`, che è una dichiarazione, non un cambiamento);
* **decisioni di contrasto identiche** (`decisioni_teaser01`): stesso colore, stessa
  ombra, nessun velo, nessun gradiente, nessuno spostamento.

## 7. Firma sonora: piano identico

`fotografia.firma` (normalizzazione di `firma_vocale` su un Reel con firma abilitata) è
**identica** fra baseline e 3.7.5.1. L'asset non è stato rigenerato né toccato: il file
con SHA-256 `d7d6ebae…52b2` vive solo sul Mac e qui non esiste.

## 8. Il collaudo sa fallire

Lo stesso script, puntato al motore 3.7.5 (`git worktree add /tmp/base375
v3.7.5-mac-intel-baseline`), produce **10 PASS e 22 FAIL**:

| verifica | baseline 3.7.5 | 3.7.5.1 |
| --- | --- | --- |
| `import.scena2.geometria` | `center`/60 (campi persi) | `bottom`/73 |
| `import.scena4.geometria` | `center`/60 | `top`/80 |
| `import.scena3.sinonimi` | persi | `colore`, `peso`, `interlinea` |
| `pannello.provenienza` | assente | `import`, con ambito |
| `precedenze.preset_non_scavalca_import` | il preset vince (40/top) | resta 73/bottom |
| `contrasto.autorizzazione_negata` | `None` | `negata` |
| `contrasto.nessun_intervento` | velo acceso, `intervento: velo` | nessun intervento |
| `piano.contrasto_dichiarato` | nessuna dichiarazione | 1 testo negato, dichiarato |
| `piano.transizioni_non_applicate` | nessuna dichiarazione | 5 dichiarate, 0 applicate |
| `evidenza.il_carattere_arriva_ai_pixel` | 73 px → 58 px (perso) | 73 px → 67 px |
| **totale** | **10 PASS / 22 FAIL** | **32 PASS / 0 FAIL** |
