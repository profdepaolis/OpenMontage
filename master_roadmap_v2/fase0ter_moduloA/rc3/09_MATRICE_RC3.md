# 09 — Matrice anomalie · cause · correzioni · prove (RC3)

Ogni riga è verificabile: la colonna «prova» rimanda a un file in `rc3/evidenze/`
o a un test che si può rieseguire.

| ID | anomalia (sintomo) | causa accertata | correzione (dove) | prova | stato |
|---|---|---|---|---|---|
| MAC-01 | Prove 1, 9, 11 FAIL su installazione 3.7.5.3 corretta; `montabile False`, `durata_sec None` | la fixture scrive un WAV con sha `f665dfab…` e lo dichiara istituzionale; la costante attesa è `d7d6ebae…52b2`; il resolver ricalcola l'hash dal file (3.7.5.3) | **nessuna modifica al motore.** Livello A: `collaudo_firma_3753.py` (costante sostituita solo nel processo di prova); livello B: `collaudo_asset_autentico_3753.py` (asset vero, copia byte-identica) | `01`, `02`, `03`, `03bis`; test `test_mac01_*` | corretto (A) / da eseguire sul Mac (B) |
| MAC-02 | `collaudo_installazione_3752.py` fallisce la prova di versione su 3.7.5.3 | `VERSIONE = "3.7.5.2"` rigida nello strumento | `collaudo_installazione_3753.py`: attesa da `--versione-attesa`, `KORA_VERSIONE_ATTESA` o `VERSIONE` del pacchetto (mai dall'installazione); installer passa `--versione-attesa $VERSIONE` | `04`; test `test_mac02_*` | corretto |
| MAC-02-bis | `VERSIONE` di radice fermo a 3.7.5.2 mentre il codice è 3.7.5.3 | disallineamento dopo il bump del Modulo A | `VERSIONE` → `3.7.5.3`; test che confronta le quattro dichiarazioni | test `test_mac02_le_versioni_dichiarate_concordano` | corretto |
| MAC-03 | `--applica` con 2 FAIL e RIEPILOGO «Esito: FAIL» usciva con **0** | `riepilogo` → `echo …` → `exit $?`: il codice letto era quello dell'ultimo `echo` | cattura immediata (`esito_applica=$?`) prima degli `echo`; rimosso ogni `exit $?` dopo un `echo` | `05_mac03_ab_applica.md` (A/B: 0 → 1); test `test_mac03_*` | corretto |
| MAC-03-bis | collaudo obbligatorio con FAIL nel rapporto ma uscita 0 dello strumento ⇒ PASS nell'installer | l'installer guardava solo il codice di uscita | `esegui_collaudo` e `collaudo_firma` leggono i conteggi del rapporto: `FAIL>0` ⇒ FAIL, `WARN>0` ⇒ WARN | test `test_mac03_*`; `05` | corretto |
| MAC-04 | log e rapporti persi; cartella temporanea mai rimossa | nessuna conservazione, nessun `trap`; pulizia assente | `prepara_evidenze` (transcript integrale) + `conserva_evidenze` su `trap EXIT`: log, esiti, riepilogo, JSON, codice di uscita, backup, comando di rollback; pulizia **dopo** | test `test_mac03_verifica_…evidenze` e `test_mac04_le_evidenze_non_contengono_credenziali` | corretto |
| MAC-05 | timore che il ramo 526–539 permetta il montaggio senza hash verificato | nessuna anomalia: il gate `integro` (riga 516) precede il ramo; `sha256_verificato` ridondante ma coerente | **nessuna modifica**; documentazione delle condizioni d'accesso + test anti-bypass | test `test_mac05_*` | verificato, motore intatto |
| §8 | tre progetti storici «da reimportare» con zero testi senza stile | regola binaria: qualunque assenza di stile ⇒ reimportare | quattro categorie (`perdita_effettiva`, `stile_ereditato`, `assenza_intenzionale`, `non_verificabile`); reimport solo con perdita effettiva | `06`; test `test_rc3_tipografia.py` | corretto sullo strumento; dato reale `NOT_TESTED` qui |
| §8-bis | due prove preesistenti e il valore di riserva dell'installer citavano la **vecchia** regola (`testi_senza_stile > 0`) e la vecchia dicitura del verdetto | MAC-06 ha cambiato regola e dicitura; le prove misuravano la regola vecchia | aspettative aggiornate in `test_moduloA_v21.py` (2 punti) e `test_moduloA_v22.py` (1), valore di riserva dell'installer e di `confronta_rapporti.py` allineati; **nessuna asserzione disattivata** | `12_confronto_per_identita.json` (regressione trovata e poi `identita_conservata`) | corretto |
| §3-bis | due build RC3 con impronte diverse: «sono pacchetti diversi?» | nessuna differenza di contenuto: solo la riga del commit nel manifest | nessuna correzione al pacchetto; nuovo strumento `confronta_pacchetti.py` e artefatto ufficiale ricostruito da un commit antenato del ramo pubblicato | `10_confronto_due_build.json` (`solo_manifest`), `10bis_ricostruzione_vs_ufficiale.json` (`identici`) | chiarito |
| §12 | rischio di dichiarare «pronta per la produzione» | pressione implicita del mandato | nessuna installazione sul Mac del PO, nessuna approvazione, nessun Modulo B | questo rapporto | rispettato |

## Che cosa **non** è stato fatto (e per quale motivo)

| non fatto | motivo | dove è dichiarato |
|---|---|---|
| rigenerare la firma o modificarne l'impronta | vietato dal mandato | §2 |
| distribuire o caricare l'MP3 istituzionale | vietato: l'asset resta nella copia d'installazione | §2.3 |
| allentare `SHA_ISTITUZIONALE` nel codice di produzione | vietato: la sostituzione esiste solo nel contesto di prova | §2.2, test MAC-01 |
| correggere i FAIL d'ambiente delle suite (`ffmpeg`, `node`, raccolta) | fuori mandato e vietato mascherarli con SKIP | §10.2 |
| reimportare o riscrivere i tre progetti storici | vietato dal §8 | §7 |
| installare dipendenze, aggiornare HyperFrames/Node/Chromium | fuori mandato | §10 |
| toccare l'installazione originale del PO | l'aggiornamento si collauda su copia isolata | `10_PROCEDURE_RC3.md` |

## Conteggi delle prove aggiunte

| file di test | test | esito |
|---|---|---|
| `tests/kora_studio/test_rc3_mac.py` | 13 | 13 PASS |
| `tests/kora_studio/test_rc3_tipografia.py` | 3 | 3 PASS |
| **totale** | **16** | **16 PASS** (JUnit: `evidenze/07_pytest_rc3.xml`) |

Le 16 prove sono **aggiunte**: nel confronto per identità `tests/kora_studio` passa
da 986 a 1002 prove, con **985 prove comuni dall'esito invariato**, **0 sparite** e
verdetto `identita_conservata` (`evidenze/12_confronto_per_identita.json`).

Tre aspettative di **due file preesistenti** sono state aggiornate (riga §8-bis):
fissavano la regola e la dicitura che la MAC-06 ha corretto. Nessuna prova è stata
disattivata, saltata o cancellata, e nessuna prova è stata toccata per far tornare
un conteggio: la correzione è dichiarata, con l'evidenza che l'ha trovata.

Il codice di produzione non è cambiato (0 file in `kora_studio/`): le 92 FAIL e le
8 ERROR d'ambiente sono le stesse di prima, prova per prova.
