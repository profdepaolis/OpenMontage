# Suite e limiti

## 1. Come è stata eseguita

```
KORA_DATA_DIR=/tmp/kdata PYTHONPATH=. python -m pytest tests/kora_studio -q
```

Stesso comando, stesso ambiente, due alberi di codice:

* **3.7.5.1** — questo ramo (`arena/36db4987-openmontage`);
* **baseline 3.7.5** — worktree sul tag `v3.7.5-mac-intel-baseline`.

L'ambiente non è il tuo Mac: manca `ffmpeg`, mancano gli asset di brand e la firma sonora.
Per questo il confronto è **per nome di test**, non per numero: se un test fallisce in
entrambi gli alberi, non è una regressione di questa versione.

## 2. Esito

| albero | passati | falliti | saltati | errori |
| --- | --- | --- | --- | --- |
| baseline `v3.7.5-mac-intel-baseline` | 583 | 92 | 33 | 8 |
| **3.7.5.1** (questo ramo) | **601** | **92** | 33 | 8 |

* i test in più che passano sono le **18 prove nuove** di `test_v3751_import_tipografia.py`;
* i 92 test falliti sono **gli stessi nomi** nei due alberi (`diff` degli elenchi:
  nessun test nuovo rotto, nessun test della baseline «riparato per caso»);
* i fallimenti dipendono dall'ambiente: `ffmpeg` assente (`test_v366`, `test_v367`,
  `test_v368`, `test_v36_consolidation`, `test_v370_preflight_qc`, `test_v363`), provider
  audio/LLM non configurati (`test_providers_and_cost`, `test_v31_engine_connect`), media
  di prova non presenti (`test_brand_and_vault`, `test_v362_media_sources`), più due prove
  di anteprima che richiedono materiale video (`test_v3742`, `test_v3743`);
Prove grezze: `evidenze/suite_3751_head.log`, `evidenze/suite_375_baseline.log` e
`evidenze/suite_confronto_diff.txt` (il `diff` fra i due elenchi di test falliti: **0
righe**).

* gli 8 errori di raccolta sono in `test_qc_logo_payoff.py` (logo di brand non presente
  nell'albero dei test), identici nei due alberi.

Due prove sono risultate **instabili** in una singola esecuzione e passano in isolamento:
`test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare` e
`test_v375_pec::test_R2_il_payoff_e_un_elemento_separato` (quest'ultimo era un difetto
vero, trovato dalla suite e corretto: colore di elemento più specifico di quello di scena).
Le due voci sono dichiarate qui invece di essere nascoste in un «tutto verde».

## 3. Pannello

Il pannello non è stato aperto in un browser qui. Quello che è stato fatto:

* `npx tsc --noEmit` — **nessun errore**;
* `npm run build` (Next 16) — **build riuscita**, pagine generate;
* i dati che il pannello riceve sono verificati dal lato server dal collaudo
  (`pannello.provenienza`) e dalla suite (`test_v372_typography_studio.py`, 9 prove).

Il comportamento a schermo (riga «Provenienza dei valori», avviso «correzioni automatiche
SPENTE», salvataggio che non rispedisce i campi di dichiarazione) resta da guardare sul Mac:
punto 4 di `08_COLLAUDO_SUL_MAC.md`.

## 4. Che cosa **non** è stato provato, e perché

| controllo richiesto | stato | motivo |
| --- | --- | --- |
| confronto Typography Studio / anteprima cinematic / MP4 | **non eseguito** | serve `ffmpeg` e un progetto con materiale: non c'è in questo ambiente |
| misure sui fotogrammi del video | **non eseguito** | idem; le misure fatte qui sono sui **PNG** del disegnatore |
| assenza di doppie scritte nel video | parziale | verificata sul piano (4 testi → 4 elementi) e sul PNG; non sul video |
| firma sonora invariata in riproduzione | parziale | l'asset non esiste qui: confrontato il **piano** (identico alla baseline) |
| regressione Teaser 01 sul video | parziale | stile e decisioni di contrasto identici alla baseline (JSON in `evidenze/`), ma nessun render |
| transizioni non applicate | verificato per codice e piano | nessun `xfade` nel montaggio; il piano dichiara `applicata_dal_montaggio: false` |

Nessuno di questi controlli è dichiarato «superato»: sono elencati come da eseguire.

## 5. Limiti dichiarati della 3.7.5.1

1. **transizioni fra scene**: registrate, non applicate (rinvio motivato).
2. **movimento di camera**: `movimento`/`inquadratura` conservati come indicazione, il
   montaggio non li anima.
3. **contrasto con correzioni negate**: il motore misura e dichiara, non corregge; un testo
   sotto soglia resta sotto soglia (e il QC lo dice).
4. **ombre e contorni**: sono stile, non correzioni. Non si accendono e non si rafforzano
   con le correzioni negate; non si tolgono a chi li aveva dichiarati.
5. **campi ignoti**: producono un avviso, non un blocco: un file con un errore di battitura
   importa comunque, e lo dice.
