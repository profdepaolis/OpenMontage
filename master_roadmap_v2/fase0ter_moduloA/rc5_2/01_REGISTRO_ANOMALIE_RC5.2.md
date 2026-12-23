# RC5.2 · Registro delle 18 anomalie

Ogni anomalia dichiara **dove sta il difetto** (prodotto, collaudo, ambiente), **cosa è stato fatto**, **quale prova lo dimostra** e **cosa resta da verificare sul Mac**. Uno stato `NOT_TESTED` non è un PASS e non si colora di verde.

Legenda attribuzione: **P** prodotto · **C** collaudo · **A** ambiente · **?** non attribuita (serve l'evidenza del render reale).

| # | anomalia | attr. | correzione in RC5.2 | prova | stato |
|---|---|---|---|---|---|
| 01 | Bash 3.2 + espansione variabili seguita da Unicode | A | 9 punti corretti con le graffe in 3 script; `verifica_bash32_3753.py` controlla P1 (Unicode) e P2 (costrutti Bash 4) | `test_rc52_bash32` (3 prove): rileva il difetto, rifiuta i costrutti moderni, **24 script puliti** | **corretta** |
| 02 | Riallocazione incompleta dei riferimenti operativi | C | `rilocalizza_3753.py`: cerca in file **e** database, riscrive con backup, **riverifica** dopo la riscrittura; macrofase 1 lo esegue e ne fa esito | `test_rc52_rilocalizza` (6): trova metadati e righe DB, riscrive, verifica zero residui, conserva i backup | **corretta** |
| 03 | Percorso assoluto originale nel `meta.json` della firma | C | stessa correzione del 02; la riscrittura copre `.json`, `.yaml`, `.env`, `.txt` e le colonne di testo SQLite | prova 02 + `test_rc52_analisi_stadi::test_riferimenti_assoluti_nei_metadati` | **corretta** |
| 04 | Incompatibilità del collaudo firma PRE con il percorso riallocato | C | la diagnosi della firma non assume più il percorso: riceve `--asset`, `--mp4`, `--progetto-cartella` e legge il manifest | `test_rc52_firma_diagnostica` (6) | **corretta** |
| 05 | Diagnostica firma incompleta (nessuna collocazione) | C | se nessun manifest dichiara la finestra → FAIL *«diagnostica incompleta»*, distinto da «non udibile» | `test_rc52_firma_diagnostica::test_senza_collocazione_la_diagnostica_e_incompleta` | **corretta** |
| 06 | Fixture autentiche mancanti (Teaser 01/02) | C | nessuna fixture fabbricata: il pacchetto cerca gli originali e dichiara NOT_TESTED se mancano | — | **aperta (serve il PO)** |
| 07 | 298 fotogrammi invece di 625 | ? | `analisi_stadi_3753.py`: catena per stadi con atteso e misurato; la cache mostra le clip incomplete prima del video | `test_rc52_analisi_stadi::test_frame_mancanti_attribuiti_al_render` (623 dichiarati → 298 misurati, FAIL allo stadio MP4) | **misurabile, causa non attribuita** |
| 08 | Durata video/audio non conforme (11,92 s / 11,908 s) | ? | stessa catena: durata video e audio contro `frame_dichiarati / fps`; formato e fps verificati | `test_rc52_analisi_stadi` (durata FAIL con 298 su 623) | **misurabile** |
| 09 | Testi alterati e conteggio errato | C (+P da verificare) | conteggio sul campo che il renderer legge, con `--testi-visti` che rende il confronto un esito nominato | `test_testi_dichiarati_contro_testi_visti` (FAIL del **conteggio**), `test_cinque_testi_originali_conservati` | **conteggio corretto; stile/timing da verificare sul render** |
| 10 | QC vuoto | ? | l'analisi dichiara quante voci, **da quale progetto** e con quale fonte; QC vuoto su progetto renderizzato = FAIL | `test_rc52_analisi_stadi` (QC vuoto → FAIL) | **misurabile** |
| 11 | `FREELLMAPI_API_KEY` ereditata | A | `--escludi-credenziali`: azzera per nome nei file di ambiente della copia, backup conservato, **solo nomi** nel rapporto; macrofase 1 lo fa e lo dichiara | `test_credenziali_nominate_mai_mostrate`, `test_credenziali_escluse_senza_toccare_il_resto` | **corretta** |
| 12 | Manifest eseguibili non rilevato | C (+P da verificare) | ricerca in più posizioni (cartella progetto, `kora_data`, `tools`), e dichiara **dove** | `test_rc52_analisi_stadi` (manifest eseguibili FAIL se assente ovunque) | **strumento corretto; prodotto da verificare** |
| 13 | Grafo del render non rilevato | C (+P da verificare) | come 12, con `render_graph.json` / `render_state.json` / `*graph*.json` | idem | **strumento corretto; prodotto da verificare** |
| 14 | Manifest export non rilevato | C (+P da verificare) | legge `export_bundle_json` **e** la cartella `exports/` | idem | **strumento corretto; prodotto da verificare** |
| 15 | Verifica della firma nel prodotto insufficiente | P | fuori mandato riscrivere il mixer; il collaudo ora ha il controllo indipendente che mancava | `test_rc52_firma_diagnostica` | **aperta (prodotto)** |
| 16 | Firma non udibile | P | ρ e SNR nella finestra allineata: distingue **assente**, **sepolta**, **udibile** | `test_firma_udibile_misurata` (ρ 0,51 / −4,5 dB → PASS), `test_mix_senza_firma_lo_dice_chiaro` (ρ 0,02 → FAIL) | **misurabile sul Mac** |
| 17 | Conservazione payoff non dimostrata | P | l'analisi verifica payoff previsto e coda del mix non muta; la conservazione del fotogramma si giudica sul render | `test_rc52_firma_diagnostica` (coda) | **aperta** |
| 18 | Falsa segnalazione «da reimportare» tipografia | C | il giudizio è per **identità di test** (`confronta_junit.py`); un test che fallisce uguale su `c774661` non è una regressione | confronto JUnit per identità | **riconosciuta** |

## Regola di lettura

- **corretta** = il difetto è nel collaudo o nell'ambiente ed esiste una prova che lo dimostra corretto;
- **misurabile** = il difetto può essere del prodotto; esiste lo strumento che lo attribuisce, ma il verdetto arriva dal render reale;
- **aperta** = nessuna correzione possibile senza un dato che oggi non abbiamo (fixture autentiche, fotogramma finale, verifica interna del mixer).

Sette voci su diciotto sono chiuse nel collaudo. Le altre undici non sono «quasi chiuse»: sono **in attesa di un numero** che la RC5.2 sa finalmente dove andare a prendere.
