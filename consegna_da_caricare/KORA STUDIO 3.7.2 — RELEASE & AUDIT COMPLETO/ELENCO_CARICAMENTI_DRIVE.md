# ELENCO DEI CARICAMENTI SU DRIVE — KORA Studio 3.7.2 (revisione audit)

Radice: **https://drive.google.com/drive/folders/1YFInhx7Wrtk0arHQrzUvYnXi7iP-IZF2**

## Scorciatoia

Trascina nella **radice** il file `KORA_3.7.2_pacchetto_completo.zip`: contiene tutte
le sottocartelle già strutturate. In alternativa, carica cartella per cartella con la mappa qui sotto.

## Mappa cartelle → Drive

| Cartella locale | Cartella Drive | Contenuto |
|---|---|---|
| `00_README/` | `1ZjNNmKy47CRvjZEM705mJCiK99GQsF0d` | `LEGGIMI_PRIMA.md`, `RIEPILOGO_ESECUTIVO.md` |
| `01_REPORT_TECNICI/` | `1aZiSChZiro13eJ8CQr44xKNXPLVfnA2F` | `REPORT_FINALE_AUDIT_3.7.2.md`, `MATRICE_CONFORMITA_14_CAPITOLI_ORIGINALI.md`, `MATRICE_PRECEDENTE_SUPERATA.md`, `MISURE_E_PROVE.md` |
| `02_CODICE_SORGENTE/` | `1GzszOLvjm3hp6nW6bupmc0l7NQ_qqVZL` | `FILE_MODIFICATI.md`, `INVENTARIO_FILE_CON_CHECKSUM.txt`, `CALCOLA_CHECKSUM_GRANDI.txt`, `DIFF_ARTEFATTI_3.7.1_3.7.2.patch` |
| `03_TEST_E_QA/` | `1CHV4FZyLAcibdTWluePcNHkSdjJbpG2c` | **`suite_pytest_finale_ffprobe_reale.txt`** (il log della suite: 606 passed, 0 failed), `ESITO_SUITE_E_NOTA_SHIM.md`, `ANOMALIE_APERTE.md`, `TEST_DI_REGESSIONE.md`, `COMANDI_ESEGUITI.md`, `build_pannello_3.7.2.log`, `collaudo_teaser_originale.py`, `collaudo_372_report.json`, `collaudo_372_manifest.json`, `evidenze_test_3.7.2.md`, `RIEPILOGO_3.7.2.md` |
| `04_TEASER_01_VALIDAZIONE/` | `1KH2LtcJU9adZ22D_tCMTDrUtgRHu2RjD` | **`KORA_Teaser_01_Il_Vento_v2_FINAL_25s_ACCETTAZIONE.json`**, `ACCETTAZIONE_ORIGINALE.md`, `prj_a9b30ccbb4_reel.mp4`, `KORA_Teaser_372_Il_Vento.json`, `qa_finale_file.json`, `fotogrammi_372.json`, `fotogrammi/*.jpg`, `SCHEDA_TEASER_01.md`, `NOTA_PROVVISORIETA.md` |
| `05_IDENTITA_SONORA/` | `10D3BceD9Ubbk9-GIR5kmVWIRHUPfIneK` | `IDENTITA_SONORA.md`, `PROCEDURA_DIAGNOSI_PRONUNCIA.md` |
| `06_INTERFACCIA/` | `1hXZ2vPEWoiI0Fu5tkDzKXOWPGYS4TJkq` | `PANNELLO_TIPOGRAFIA_descrizione.md`, **`GUIDA_RAPIDA_PANNELLO.md`**, `anteprima_pannello_372.jpg` |
| `07_DOCUMENTAZIONE/` | `1XNIxCjhdum_N-maHlS17VyX7zPCVBgaH` | changelog 3.7.2 e 3.7.1, cause accertate, spec, limiti protocollo, `ESEMPI_JSON/*.json` (3), `LEGGIMI.md` |
| `08_INSTALLAZIONE_MACOS/` | `1Z2tXYaIpcIjDiyOb3lL8LZEkvgywG5qe` | **`aggiorna_kora_3.7.2.sh`** (script nuovo), `INSTALLAZIONE_MACOS.md`, `REQUISITI_E_VERIFICA.md`, `ROLLBACK.md`, `LIMITI_DICHIARATI.md`, `evidenze_collaudo/*_finale.log` (positivo, SHA, archivio corrotto, backup, rollback) |
| radice | `1YFInhx7Wrtk0arHQrzUvYnXi7iP-IZF2` | `KORA_Studio_Light_3.7.2_installer.zip` (pacchetto applicativo con SHA-256), `KORA_3.7.2_pacchetto_completo.zip` (tutta la documentazione), `CHECKSUMS_SHA256.txt`, `MANIFEST_DELIVERABLE.json`, `ALLINEAMENTO_RELEASE.md`, questo elenco |

## File da SOSTITUIRE su Drive (versioni superate)

| File | Perché |
|---|---|
| `MATRICE_CONFORMITA_14_PUNTI.md` | capitoli inventati: sostituito da `MATRICE_CONFORMITA_14_CAPITOLI_ORIGINALI.md` |
| `installa_kora_3.7.2_macos.sh` | chiedeva un repository Git, citava un commit inesistente, `exec bash start.sh`: **sostituito da `aggiorna_kora_3.7.2.sh`** |
| `ESITO_SUITE_E_NOTA_SHIM.md` | parlava di shim ffprobe e del run 4: ora riporta il run finale (606 passed) |
| `REPORT_FINALE_AUDIT_3.7.2.md` | conteggi e capitoli aggiornati |
| `RIEPILOGO_ESECUTIVO.md` | conteggi aggiornati |
| `FILE_MODIFICATI.md` | elenco e impronte rigenerati |

## Cosa non è su Drive, e non ci sarà

| Assente | Perché |
|---|---|
| asset della firma sonora | non esiste un asset approvato; inventarlo sarebbe peggio |
| screenshot del pannello | nessun display nella sandbox: capitolo 3 `NOT TESTED` |
| materiali del Teaser originale | non sono nella sandbox: capitolo 13 `BLOCKED` |
| video del Teaser originale | conseguenza del punto sopra |
| log degli shim precedenti | non esistono più; la loro storia è raccontata in `ESITO_SUITE_E_NOTA_SHIM.md` |

## Verifica dopo il caricamento

```bash
# lo ZIP della documentazione deve avere questo SHA
sha256sum KORA_3.7.2_pacchetto_completo.zip     # confronta con MANIFEST_DELIVERABLE.json
# il pacchetto applicativo
sha256sum KORA_Studio_Light_3.7.2_installer.zip # confronta con ALLINEAMENTO_RELEASE.md
```
