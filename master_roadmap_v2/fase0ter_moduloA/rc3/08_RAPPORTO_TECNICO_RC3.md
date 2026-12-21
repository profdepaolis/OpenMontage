# 08 — Rapporto tecnico RC3 · KORA Studio Light 3.7.5.3

**Mandato correttivo RC3** · ramo `arena/36db4987-openmontage` · base `491e36c`
(consegna RC2) · data 2026-11-19 · ambiente di questa esecuzione: Linux x86_64,
Python 3.11, **senza FFmpeg, senza `node`, senza l'asset istituzionale, senza
`kora_data`**. Tutto ciò che questi limiti rendono impossibile è dichiarato
`NOT_TESTED`, mai PASS.

> Questo rapporto è scritto **dopo** aver eseguito le prove, non prima: ogni
> numero che compare qui ha un file in `rc3/evidenze/`.

---

## 1. Che cosa è stato riprodotto

Il collaudo della RC2 (`tools/collaudo_3752/collaudo_firma_3752.py`) sulla 3.7.5.3
riproduce **esattamente** il risultato del Mac:

```
esiti: 16 PASS · 3 FAIL · 0 WARN        (evidenze/01_riproduzione_rc2.json)
FAIL: «1. firma attiva + voce spenta»
      «9. ascolto isolato della firma»
      «11. durata della firma disponibile nell'outro»
```

Lo strumento esce con **0** malgrado i tre FAIL: è il difetto MAC-03 visto dal
lato degli strumenti (corretto, vedi §4).

## 2. MAC-01 — la causa, dimostrata e non raccontata

### 2.1 Causa

La fixture del 3.7.5.2 scrive un WAV sintetico e nel `meta.json` del brand finto
lo dichiara «firma istituzionale approvata»:

| grandezza | valore |
|---|---|
| SHA-256 della fixture sintetica | `f665dfab32a179cc…` |
| SHA-256 dell'asset approvato (`firma_resolver.SHA_ISTITUZIONALE`) | `d7d6ebae185d64c8…52b2` |

Dalla 3.7.5.3 il resolver **non si fida del meta**: ricalcola l'hash del file
(`verifica_istituzionale()`, riga 148 del resolver) e lo confronta con la
costante. Con la fixture il confronto è falso ⇒ `istituzionale_alterato` ⇒
`montabile False`, `file None`, `durata_sec None` ⇒ le prove 1, 9 e 11 cadono.
Le altre sedici non dipendono dal montaggio e passano: è la firma della causa.

### 2.2 Livello A — fixture sintetica isolata

`tools/collaudo_3753/collaudo_firma_3753.py` esegue **le stesse diciannove prove**
con una sola differenza, dichiarata nel rapporto: durante il processo di prova la
costante attesa viene sostituita, **in memoria**, con l'impronta della fixture;
il codice di produzione non viene toccato (sha del repo identico prima e dopo) e
al termine la costante è ripristinata e **verificata**.

```
esiti: 19 PASS · 0 FAIL · 0 WARN (19 prove) · costante ripristinata: sì   (exit 0)
evidenze/02_livelloA.json · evidenze/02_livelloA.log
```

Il test `test_mac01_la_causa_e_la_fixture_non_il_motore` esegue i due rami sullo
**stesso strumento** e verifica che l'elenco delle prove sia identico: cambia solo
l'attesa dell'impronta. Nessuna asserzione funzionale è stata modificata.

### 2.3 Livello B — asset autentico

`tools/collaudo_3753/collaudo_asset_autentico_3753.py` lavora **solo** su una
copia byte-identica dell'MP3 presente nella copia d'installazione, con SHA-256
prima e dopo, senza distribuirlo e senza trasferirlo da nessuna parte.

| prova | che cosa dimostra |
|---|---|
| B0 · B0-bis | l'asset è quello approvato; la copia isolata è byte-identica |
| B1 | Mixer + Director + piano audio: `montabile`, `file`, 0 chiamate |
| B2 | ascolto isolato: una sorgente, hash uguale a quello approvato |
| B3 | durata approvata, inizio nell'outro, posizioni intro/secondi |
| B4 | `verifica_istituzionale().integro`, hash invariato prima/dopo |
| B5 | **composizione audio** con FFmpeg: il grafo `adelay`+`volume`+`amix` del Mixer scrive `mix_con_firma.wav`; durata ±0,2 s rispetto al piano e `volumedetect` mostrano che la firma si sente dove dice il piano e non prima. **Non** è un rendering video: nessun MP4 end-to-end in questa consegna |
| B6 | anti-bypass: 1 byte alterato con meta complice, file assente ⇒ nessuna via monta |
| B7 | l'asset originale non è stato modificato |

Esiti in questo ambiente:

* **senza asset** → `NOT_TESTED`, **exit 2**, zero PASS (`evidenze/03_livelloB_not_tested.json`);
* **asset diverso** → `FAIL`, **exit 1**, nessun montaggio tentato (`evidenze/03bis_livelloB_asset_diverso.json`);
* impianto B0–B7 validato con una fixture e la costante sostituita **solo nel
  test** (`test_mac01_livello_b_harness_con_fixture`): nessun FAIL, hash invariato.
* B5 resta `NOT_TESTED` anche col test, perché qui FFmpeg non c'è: sul Mac è la
  prova da guardare per prima.

## 3. MAC-02 — l'attesa di versione non viene dall'installazione

**Difetto**: `collaudo_installazione_3752.py` ha `VERSIONE = "3.7.5.2"` rigida; su
un'installazione 3.7.5.3 la prova «versione del codice» fallisce per costruzione.

**Correzione**: `tools/collaudo_3753/collaudo_installazione_3753.py` **non
riscrive** il collaudo: carica il 3.7.5.2, gli passa l'attesa e ne conserva tutti
i controlli. L'attesa viene, in quest'ordine, da

1. `--versione-attesa X.Y.Z` (parametro esplicito, usato dall'installer);
2. `KORA_VERSIONE_ATTESA`;
3. il file `VERSIONE` **del pacchetto**, e solo se non sta dentro l'installazione
   sottoposta a verifica.

Nessuna fonte ⇒ **FAIL con il motivo**, non un'attesa indovinata. L'installer
inoltre applica il contratto: `FAIL > 0` ⇒ FAIL, `WARN > 0` ⇒ WARN.

Verifica in sandbox (`evidenze/04_installazione_3753.{log,json}`): la prova
«versione del codice» passa contro la 3.7.5.3 dichiarata; restano 2 FAIL
d'ambiente (`kora_data/kora_studio.db` assente, fixture del progetto assente) e
5 `NOT_TESTED`: sono dichiarati, non mascherati. Uscita: **1**, coerente.

Coerenza delle dichiarazioni di versione (test `test_mac02_le_versioni_dichiarate_concordano`):
`kora_studio/versione.py`, `VERSIONE` di radice (era rimasto 3.7.5.2: **corretto**),
`kora_studio/installer/VERSIONE`, `frontend/package.json` — tutte 3.7.5.3.

## 4. MAC-03 — contratto dei codici di uscita

Contratto: **0** PASS senza avvisi · **2** PASS con WARN · **1** FAIL o errore
bloccante · **3** migrazione rifiutata (solo `--migra --approva`).

**Difetto trovato (dinamico, non ipotetico)**: alla fine di `--applica` la sequenza
era `riepilogo` → `echo …` → `exit $?`: il codice letto era quello dell'ultimo
`echo`, cioè 0. Con il RIEPILOGO «PASS 58 · FAIL 2 · WARN 14 — Esito: FAIL» lo
script usciva con **0**.

**A/B sullo stesso scenario e sullo stesso pacchetto** (`evidenze/05_mac03_ab_applica.md`):

| script | RIEPILOGO | uscita |
|---|---|---|
| RC2 `491e36c` | PASS 58 · FAIL 2 · WARN 14 · «Esito: FAIL» | **0** |
| RC3 corretto | PASS 58 · FAIL 2 · WARN 14 · «Esito: FAIL» | **1** |

Altre correzioni dello stesso contratto:

* `esegui_collaudo`: se il rapporto dichiara `FAIL > 0` l'esito è FAIL anche se lo
  strumento è uscito con 0; `WARN > 0` diventa WARN (prima era sempre PASS).
* `collaudo_firma`: stessa regola sul rapporto; preferisce lo strumento 3.7.5.3 e
  dichiara nel dettaglio quale ha usato.
* `tests/kora_studio/test_rc3_mac.py` verifica staticamente che nessun
  `exit $?` segua un `echo`, e dinamicamente che `--verifica` su una cartella
  senza installazione esca **1** conservando le evidenze.

Applicazione parziale: quando `--applica` si ferma, il RIEPILOGO dichiara i FAIL,
il codice è 1, il backup è citato nel riepilogo e nelle evidenze, e il ripristino
è `--rollback <backup> [--ripristina-dati]` (procedura in `10_PROCEDURE_RC3.md`).

## 5. MAC-04 — evidenze conservate, sempre

Ogni esecuzione dell'installer (qualunque modalità, PASS o FAIL) scrive in
`--evidenze DIR` (default `~/KORA_evidenze_3.7.5.3/<data-ora>`, env `KORA_EVIDENZE`):

| file | contenuto |
|---|---|
| `installer.log` | transcript integrale (stdout + stderr via `tee`) |
| `esiti.txt` | le righe `PASS/FAIL/WARN · testo · dettaglio` (attesi/effettivi) |
| `riepilogo.txt` | versione, data, modalità, ambiente, commit del pacchetto, conteggi, codice di uscita, backup, comando di rollback |
| `rapporto_installer.json` | gli stessi dati in forma verificabile (`kora-evidenze-installer/1`) |
| `codice_uscita.txt` | il codice, anche quando nessuno legge il terminale |
| `*.log`, `*.json` | i log e i rapporti dei singoli collaudi (firma, installazione, diagnosi, confronto, migrazione) |

La cartella temporanea si cancella **dopo** la conservazione (prima restava lì per
sempre: difetto minore corretto dallo stesso `trap`). Nessuna credenziale: il test
`test_mac04_le_evidenze_non_contengono_credenziali` esporta una
`CARTESIA_API_KEY` finta e verifica che non compaia in nessun file delle evidenze;
l'installer non copia `.env`, chiavi o dati.

## 6. MAC-05 — il ramo 526–539 e le vie alternative

**Il motore non è stato modificato**: `git diff --name-only` non contiene alcun
file di `kora_studio/`.

* `verifica_istituzionale()` calcola `integro = esiste and sha_effettivo == SHA_ISTITUZIONALE`
  **dal file**, non dal meta (riga 148).
* Il gate `if not istituzionale["integro"]: return esito` sta a riga 516 e
  **precede** il ramo 526–539: quel ramo è raggiungibile solo con un asset
  verificato. Gli altri gate (459, 560) sono coerenti.
* `montabile=True` e `sha256_verificato` sono assegnati nello stesso ramo;
  `sha256_verificato` è ridondante rispetto a `integro`, ma **coerente**: non
  esiste percorso in cui `montabile` sia vero e l'hash falso.
* Consumatori verificati: `firma.decisione`, `director.firma_per_piano`,
  `mixer.stato/_sorgenti/ascolto`, piano di composizione, anteprima, render, QC,
  manifest — tutti passano da `risolvi`/`risolvi_per_reel`.

**Anti-bypass** (`test_mac05_una_firma_alterata_non_si_monta_per_nessuna_via`):
un byte alterato con meta che **dichiara** l'impronta buona ⇒ `integro False`,
`risolvi` e `risolvi_per_reel` non montabili e senza `file`, Director non
montabile, Mixer senza sorgenti; file assente ⇒ idem. Ripristino verificato.

## 7. §8 — diagnosi tipografica: classificare, non allarmare

La regola binaria «qualunque testo senza stile ⇒ da reimportare» è sostituita da
quattro categorie, una per testo senza stile:

| categoria | significato | azione |
|---|---|---|
| `perdita_effettiva` | canonico, importato, stile vuoto | **reimportare il JSON** |
| `stile_ereditato` | stile dichiarato in forma grezza | nessuna: lo stile c'è |
| `assenza_intenzionale` | nessuno stile dichiarato | nessuna: non c'era niente da perdere |
| `non_verificabile` | canonico senza origine dichiarata | il dato non dice: si dichiara |

`reimport_consigliato` è vero **solo** con `perdita_effettiva > 0`; il riepilogo
porta il conteggio per categoria. Dimostrazione con i tre identificativi storici
su fixture sintetica (`evidenze/06_tipografia_classificazione.json`):

```
prj_5a32d5e07a → con_stile
prj_4775e0f274 → stile_ereditato        (non da reimportare)
prj_0614530f2c → assenza_intenzionale   (non da reimportare)
riepilogo: da_reimportare = []
```

**Sul Mac**: la classificazione dei tre progetti **veri** si ottiene con lo stesso
comando sul `kora_data` reale; qui è `NOT_TESTED` perché il database non è nel
repository. Nessun progetto è stato reimportato o riscritto: la diagnosi apre il
database in sola lettura (`mode=ro`) e confronta l'impronta prima e dopo.

## 8. §10 — i criteri di accettazione, uno per uno

| # | criterio | stato | prova |
|---|---|---|---|
| 1 | riproduzione dei FAIL della RC2 | **PASS** | `01_riproduzione_rc2.json` (16/3/0) |
| 2 | causa di ciascun FAIL | **PASS** | §2; test `test_mac01_la_causa_e_la_fixture_non_il_motore` |
| 3 | correzione minima e circoscritta | **PASS** | 4 file di strumenti/installer, 0 file di `kora_studio/` |
| 4 | ripetizione delle 19 prove firma | **PASS** | `02_livelloA.json` 19/19 |
| 5 | test con l'asset autentico | **NOT_TESTED** | asset assente qui; comando pronto (§2.3) |
| 6 | confronto PRE/POST per identità | **PASS** | `12_confronto_per_identita.json`: 985 prove comuni con esito invariato, 16 nuove tutte PASS, 0 sparite, verdetto `identita_conservata` (uno strumento nuovo, `confronta_junit.py`, e una regressione trovata e corretta: §11.3) |
| 7 | codici di uscita 0/2/1 | **PASS** | §4; `05_mac03_ab_applica.md`; test MAC-03 |
| 8 | log conservati anche in errore | **PASS** | §5; test MAC-04 |
| 9 | installer + rollback su copia isolata | **PASS** | `08_prova_copia_isolata_rc3.json` 19/19 |
| 10 | equivalenza sorgente ↔ pacchetto | **PASS** | `verifica_pacchetto.py` su `…_rc3.zip` (§9) |
| 11 | piano di collaudo Mac con rendering reale | **PRONTO, NON ESEGUITO** | `10_PROCEDURE_RC3.md` §3 |

## 9. Pacchetto e verifiche

`KORA_3.7.5.3_aggiornamento_macOS_Intel_rc3.zip` — impronta e dimensione esatte
nel file `.sha256` accanto e in `LINK_DRIVE_RC3.md`: sono scritte lì perché il
pacchetto non può contenere la propria impronta.

| verifica | risultato |
|---|---|
| `verifica_pacchetto.py --commit d46ed0c` | `ok: true` — manifest 1034 voci, `SHA256SUMS` 1033 righe, **1005 file identici** a quelli del commit, 0 diversi, 0 assenti |
| `prova_copia_isolata_3753.sh` | 19 controlli · 19 PASS · 0 FAIL |
| JUnit delle prove RC3 | 16 PASS (`evidenze/07_pytest_rc3.xml`) |
| confronto PRE/POST per identità | `evidenze/12_confronto_per_identita.json` — `identita_conservata` |

Il pacchetto ufficiale è **uno solo**: 3 888 282 byte, SHA-256
`336413082eee4485213a920837e7e576d63f9e05061aa29e4383b849b25080f2`, build dal
commit `d46ed0c` (antenato del ramo pubblicato: il riferimento nel manifest si
risolve). Le due build precedenti restano sul Drive come `SUPERATO_97d5017_…`.

Manifest interno `MANIFEST_SHA256.md`, `SHA256SUMS`, `VERSIONE`, e in
`documenti/` i documenti 00–07 più `rc3_08…`, `rc3_09…`, `rc3_10…`.
Contenuto nuovo rispetto alla RC2: `collaudo/collaudo_firma_3753.py`,
`collaudo/collaudo_asset_autentico_3753.py`, `collaudo/collaudo_installazione_3753.py`,
la diagnosi tipografica con la classificazione, l'installer corretto, i documenti
RC3. Nessun asset istituzionale, nessun dato reale, nessuna chiave.

## 10. Anomalie residue dichiarate

1. **B5 (rendering reale)** e **classificazione dei tre progetti veri**: eseguibili
   solo sul Mac. Non sono PASS: sono `NOT_TESTED`.
2. `tests/tools`, `tests/contracts`, `tests/qa` hanno errori di raccolta
   preesistenti in entrambi gli alberi; le suite complete hanno ~194 FAIL / 52
   ERROR d'ambiente (FFmpeg, `node`). Non corretti e non mascherati.
3. `test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare`
   è instabile per stato condiviso in **entrambe** le direzioni: non è una
   regressione e non è contato come merito.
4. La sandbox non ha `ffmpeg`, `node`, l'asset, il database: nessuna prova che
   dipenda da questi elementi è stata dichiarata superata.
5. `IMPRONTA_BACKUP_STABILE` e il backup stabile 3.7.5 restano intatti: mai
   scritti, mai spostati (verifica nell'installer).
6. Il confronto per identità ha trovato **una** regressione, già corretta: vedi
   §11.3. Non resta aperta, ma è dichiarata perché è la prova che il confronto
   serve — se le prove fossero state solo contate, non si sarebbe vista.

## 11. Repliche sulle evidenze distributive

### 11.1 Le due build della RC3 hanno lo stesso contenuto

Due pacchetti `.zip` della 3.7.5.3 sono stati prodotti in momenti diversi, con
impronte diverse:

| build | commit nel manifest | byte | SHA-256 dell'archivio |
|---|---|---|---|
| D | `bfdb9a1` | 3 876 774 | `97d50172…14f5` |
| E | `fdf3a4e` | 3 876 775 | `2370e3be…12b1` |

Confrontate voce per voce sul SHA-256 dei byte decompressi
(`tools/collaudo_3753/confronta_pacchetti.py`, evidenza
`10_confronto_due_build.json`): **1032 voci comuni, 1031 identiche, 1 diversa**,
nessun file aggiunto o rimosso, verdetto **`solo_manifest`**. L'unica differenza è
la riga che dichiara il commit del motore, in un file di 114 577 byte da entrambe
le parti.

Che l'impronta dell'archivio non sia un'identità del contenuto è dimostrato:
ricostruendo la build E dal commit `fdf3a4e` si ottiene un archivio di **3 876 775
byte** — la stessa dimensione — con SHA-256 `d5b8e312…`, diversa da `2370e3be…`,
ma **1032 voci su 1032 identiche** al pacchetto ufficiale
(`10bis_ricostruzione_vs_ufficiale.json`: verdetto `identici`). Gli orari di
compressione entrano nell'archivio; il contenuto è riproducibile.

### 11.2 Perché il percorso GitHub dava 404

Il manifest della build E cita `fdf3a4e`, che **non è raggiungibile sul ramo
pubblicato**: la storia pubblicata passa da `491e36c` a `389a6c7`, e `fdf3a4e`
(come `bfdb9a1`) è un fratello abbandonato. Non è perdita di dati — i commit
esistono ancora nel repository locale — ma un riferimento che GitHub non può
risolvere.

Rimedio: l'artefatto ufficiale **non** si corregge ritoccando il manifest, si
ricostruisce da un commit che sia **antenato del ramo pubblicato**, e si verifica
con `verifica_pacchetto.py --commit <sha>`. Così il riferimento nel manifest si
risolve per chiunque abbia il ramo.

### 11.3 Confronto PRE/POST per identità, e la regressione che ha trovato

Strumento nuovo: `tools/collaudo_3753/confronta_junit.py` — confronta due JUnit
per identità (`classe::nome`), non per conteggi; una prova dichiarata instabile si
può togliere dal giudizio con `--escludi`, e resta elencata.

| voce | PRE | POST |
|---|---|---|
| `tests/kora_studio` (986 → 1002) | 853 P · 92 F · 33 S · 8 E | 869 P · 92 F · 33 S · 8 E |
| prove comuni con esito invariato | — | **985 / 985** |
| prove nuove, tutte PASS | — | **16** |
| prove sparite | — | **0** |
| verdetto | — | **`identita_conservata`** |

La prima esecuzione del confronto dà **una** regressione:
`test_moduloA_v21::test_la_diagnosi_dichiara_lo_strumento_e_la_regola`
passava prima e falliva dopo. Causa accertata: il test preesistente fissava la
**vecchia** regola (`testi_senza_stile > 0`) e la vecchia dicitura del verdetto
(«nessun testo da importare»), che la MAC-06 ha sostituito con
`perdita_effettiva > 0` e «nessuna perdita effettiva di stile». Non era il motore
a rompersi: era la prova che misurava la regola corretta.

Correzione: aspettative aggiornate in `test_moduloA_v21.py` (due punti) e
`test_moduloA_v22.py` (uno), valore di riserva dell'installer allineato alla nuova
dicitura, valore di riserva di `confronta_rapporti.py` allineato alla nuova
regola. Nessuna asserzione è stata disattivata o cancellata. Dopo la correzione la
suite è stata rieseguita per intero: **92 FAIL d'ambiente come nel PRE**, 869 PASS
(+16), e il confronto per identità dà `identita_conservata` con exit 0.

### 11.4 Correzioni documentali

| osservazione | correzione |
|---|---|
| «B5 = rendering» ambiguo | B5 è **composizione audio**: il grafo `adelay`+`volume`+`amix` scrive `mix_con_firma.wav`; nessun MP4 end-to-end in questa consegna (dichiarato nel §2.3 e nella tabella di `10_PROCEDURE_RC3.md` §3) |
| impronta verificata dopo l'estrazione | `10_PROCEDURE_RC3.md` §1: **prima** `shasum -a 256 -c`, poi `unzip`; un archivio non verificato non si apre |
| baseline citata con un nome fisso | `BACKUP` dichiarato dall'operatore e verificato (`VERSIONE` = 3.7.5.2), non indovinato |
| isolamento e dati | tre regole in testa a `10_PROCEDURE_RC3.md`: percorsi isolati sotto `~/KORA_prova_3.7.5.3`, dati originali in sola lettura con impronta prima/dopo, nessuna chiamata ai provider |
