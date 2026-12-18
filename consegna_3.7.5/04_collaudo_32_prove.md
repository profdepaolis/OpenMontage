# 04 — Collaudo: 32 prove, e il difetto della 3.7.4.3 visto come FAIL

## Correzione del conteggio

Il piano di collaudo della 3.7.4.3-bis dichiarava **26** prove. Il numero giusto è
**32**: `T1–T18` (18) + `P1–P6` (6) + `S1–S4` (4) + `R1–R4` (4) = **32**. Lo
strumento conta le prove che esegue (`prove_totali`), non un numero scritto a mano.

## Esito

| motore | esito | file |
| --- | --- | --- |
| **3.7.5** (questo ramo) | **32/32 PASS** | `evidenze/json/collaudo_375_su_375.json` |
| **3.7.4.3** (checkout pulito al commit `b6a78b1`) | **0/32 PASS** | `evidenze/json/collaudo_375_su_3743.json` |

Lo stesso file di collaudo, puntato al checkout vecchio con `--radice`, fallisce
su tutte e 32 le prove: non è una suite scritta per passare.

## Le prove

### T — elementi di testo

| # | prova | 3.7.5 | 3.7.4.3 |
| --- | --- | --- | --- |
| T1 | dopo la migrazione nessuna scena ha la stessa scrittura in due campi | PASS | **FAIL** — «la stessa frase resta in due campi nelle scene **3, 5, 6, 7**» |
| T2 | il titolo legacy diverso resta un elemento autonomo da verificare | PASS | FAIL — `testi` assente |
| T3 | eliminare marca `attivo: False`, non cancella | PASS | FAIL |
| T4 | gli id non vengono mai riusati | PASS | FAIL |
| T5 | lo specchio `screen_texts` porta l'id dell'elemento | PASS | FAIL |
| T6 | l'uguaglianza dei contenuti è normalizzata | PASS | FAIL |
| T7 | il `title_text` coperto è archiviato in `testi_legacy` | PASS | FAIL |
| T8 | lo stile di scena batte quello importato (s3 = 70 px, `top`) | PASS | FAIL |
| T9 | lo stile scelto dopo (Studio, chiusura) batte scena e progetto | PASS | FAIL — `risolvi()` non conosce `elemento_stile` |
| T10 | l'override si aggancia all'id dell'elemento | PASS | FAIL — `risolvi()` non conosce `elemento_id` |
| T11 | il pannello elenca gli elementi con id, ruolo e stato | PASS | FAIL — il pannello elenca solo `indice` |
| T12 | gli elementi eliminati restano visibili al pannello | PASS | FAIL — `testi_eliminati` assente |
| T13 | aggiungere un testo crea un elemento con id nuovo | PASS | FAIL |
| T14 | modificare il testo conserva l'identità | PASS | FAIL |
| T15 | payoff e nota sono ruoli veri, con stile proprio | PASS | FAIL |
| T16 | nessun elemento esce dalla propria scena | PASS | FAIL |
| T17 | l'impronta degli elementi è deterministica | PASS | FAIL |
| T18 | il piano si costruisce anche senza `screen_texts` | PASS | FAIL — `StoryboardScene` non ha `elementi` |

### P — il piano

| # | prova | 3.7.5 | 3.7.4.3 |
| --- | --- | --- | --- |
| P1 | il piano dichiara protocollo, versione, fonti e impronta | PASS | FAIL |
| P2 | anteprima e montaggio disegnano con lo stesso motore | PASS | **FAIL** — «l'anteprima disegna con `_render_subtitle_overlay_png` (motore parallelo: 5,2% della larghezza, y=60%, tinta (226,208,168)), il montaggio con `text_overlay.segmenti_testo`» |
| P3 | la geometria scala con la risoluzione, la scelta no | PASS | FAIL |
| P4 | l'impronta dei testi ignora i campi che non finiscono nei pixel | PASS | FAIL |
| P5 | l'impronta sente un pixel di differenza (dimensione) | PASS | FAIL |
| P6 | i sottotitoli sono un canale separato dentro il piano | PASS | FAIL |

### S — migrazione

| # | prova | 3.7.5 | 3.7.4.3 |
| --- | --- | --- | --- |
| S1 | il dry-run è in sola lettura | PASS | FAIL |
| S2 | non si scrive senza backup verificato | PASS | FAIL |
| S3 | la migrazione è idempotente | PASS | FAIL |
| S4 | il ripristino è selettivo e conserva il resto | PASS | FAIL |

### R — chiusura e audio

| # | prova | 3.7.5 | 3.7.4.3 |
| --- | --- | --- | --- |
| R1 | dissolvenza a zero resta zero | PASS | **FAIL** — `{'dissolvenza_finale_sec': 0.5}` con `0` richiesto |
| R2 | la dissolvenza finale si applica dopo i testi | PASS | **FAIL** — «il montaggio non passa da un compositore unico» |
| R3 | payoff e footer sono elementi della chiusura, non testo inciso | PASS | FAIL |
| R4 | voce spenta e firma accesa: zero chiamate alla sintesi | PASS | FAIL |

## Le due prove che vedono direttamente il difetto

**T1** non si limita a cercare un modulo: misura i **doppioni nei dati** del
progetto reale. Sulla 3.7.4.3 li trova e li nomina: scene `[3, 5, 6, 7]`. Sulla
3.7.5, dopo la migrazione, non ne resta nessuno.

**P2** non si limita a cercare un file: legge il codice che disegna e dice chi
disegna che cosa. Sulla 3.7.4.3 l'anteprima usa `_render_subtitle_overlay_png`
(motore parallelo: 5,2% della larghezza, `y = 60%`, tinta `(226, 208, 168)`)
mentre il montaggio usa `text_overlay.segmenti_testo`. Sulla 3.7.5 entrambi
passano da `composizione.segmenti_piano`.

## La suite del repository

`tests/kora_studio/test_v375_pec.py` contiene 27 prove rapide (nessun ffmpeg,
nessuna rete) che coprono le stesse regole: elementi, precedenze, impronte,
migrazione, dissolvenza, audio. Girano in ~2 s e sono il presidio quotidiano;
il collaudo a 32 prove è la verifica formale di consegna.

## I criteri originali della 3.7.4.3-bis, rimisurati sul 3.7.5

Le 32 prove qui sopra sono **aggiuntive** rispetto ai criteri concordati in
`consegna_3.7.4.3-bis/05_PIANO_DI_COLLAUDO.md`. Quei criteri (T1–T18, P1–P6,
S1–S4, R1–R4) sono rimisurati sugli **artefatti veri** di una produzione
end-to-end (anteprima MP4, video finale, PNG dei livelli, piano, manifest, righe
del database) dallo strumento `tools/audit_375/collaudo_originale_375.py`.

Esito: **31 PASS, 0 FAIL, 0 WARNING, 1 NOT_TESTED** (solo S1). La prova R4 è
chiusa passando allo strumento il log della suite completa
(`evidenze/json/suite_375.log`: 706 passati, 5 falliti d'ambiente, 5 saltati).
Matrice completa con i numeri misurati:
`evidenze/json/matrice_originale_375.json`.

| # | criterio misurato | esito |
| --- | --- | --- |
| T1 | `pixel_titolo_legacy == 0` in anteprima e MP4 | PASS (0 px su 3 fotogrammi d'anteprima e sul finale) |
| T2 | blocchi disegnati == elementi disegnabili (scena 3) | PASS |
| T3 | titolo diverso + testo editoriale = due elementi distinti | PASS |
| T4 | un titolo senza testi editoriali arriva al disegno | PASS |
| T5 | centro del blocco entro ±8% dall'ancora dichiarata | PASS |
| T6 | altezza del blocco coerente con la dimensione risolta | PASS (misurata sul livello 1080) |
| T7 | il colore del PNG è quello risolto (oro `#B59A62`, scena 7) | PASS |
| T8 | cambiare la posizione non cambia il colore (conteggio pixel d'oro) | PASS |
| T9 | l'elemento eliminato (`attivo: false`) non produce segmenti | PASS |
| T10 | la dissolvenza finale è coerente con il piano | PASS |
| T11 | il testo è visibile dentro la finestra dichiarata e assente dopo | PASS |
| T12 | nessun pixel di testo oltre il 4% dai bordi | PASS |
| T13 | sottotitoli e testi editoriali convivono senza sovrapporsi | PASS (due motori, due fasce) |
| T14 | anteprima 540×960 e produzione 1080×1920, stesso piano, stessa geometria (±2%) | PASS (scarto massimo 0,02) |
| T15 | geometria unica per elemento | PASS |
| T16 | ogni elemento ha un colore risolto | PASS |
| T17 | ordine di sovrapposizione esplicito e stabile fra due costruzioni | PASS |
| T18 | nessun elemento con due disegnatori | PASS |
| P1 | `0` e `""` espliciti restano tali | PASS |
| P2 | mutando solo il `reel_spec` archiviato, il piano non cambia | PASS (dopo la correzione: vedi sotto) |
| P3 | materializzazione dal JSON == stato del progetto importato | PASS |
| P4 | cambiare il testo invalida l'impronta del video, non la chiusura | PASS |
| P5 | revisioni conservate dopo export e ripristino | PASS |
| P6 | ogni elemento dichiara la provenienza di ogni campo | PASS |
| S1 | firma ufficiale intatta | **NOT_TESTED** — l'asset ufficiale (SHA-256 `d7d6ebae…`, 2,586 s, impronta `e55e5589…`) non è in questo repository: nei collaudi si monta un tono locale **dichiarato fittizio**. Nulla è stato rigenerato o sostituito |
| S2 | firma montata anche con voiceover spento | PASS |
| S3 | zero chiamate alla sintesi | PASS (`chiamate_api: 0`) |
| S4 | il logo del video è l'asset originale del Vault (impronta ricalcolata sul file) | PASS |
| R1 | lo strumento parte da una cartella diversa dalla propria | PASS |
| R2 | due costruzioni consecutive danno la stessa impronta | PASS |
| R3 | collaudo end-to-end 3.7.4.3 rieseguito | PASS (13/13) |
| R4 | suite eseguita | **PASS** — `pytest tests/kora_studio` sul ramo di consegna: **706 passati, 5 falliti, 5 saltati** in 18 m 26 s; i 5 fallimenti sono gli stessi d'ambiente del punto di partenza (`ffprobe`/PyAV e registro provider). Log: `evidenze/json/suite_375.log`, dettaglio in `06_suite_e_limiti.md` |

### Due difetti del motore trovati da questa rimisura (e corretti nel 3.7.5)

1. **Il margine del testo era in pixel assoluti** (`96` px, calibrato sul 1080):
   a 540 px di larghezza diventava il 17,8% invece dell'8,9%, quindi l'anteprima
   mandava a capo una frase che il video teneva su una riga. Ora è proporzionale
   (`larghezza × 96 / 1080`).
2. **L'impronta del piano leggeva ancora la musica dal `reel_spec`**: cambiare
   il JSON archiviato cambiava l'impronta del video. Trovato da **P2** — la
   prova ha fatto il suo lavoro. Ora la musica arriva da `preferences.musica`.

Il confronto anteprima↔produzione (T14) viene fatto **ridisegnando entrambe le
risoluzioni dallo stesso piano corrente**: i PNG su disco possono essere
anteriori all'ultimo salvataggio del pannello, e confrontarli misurerebbe la
storia dei salvataggi, non il motore.
