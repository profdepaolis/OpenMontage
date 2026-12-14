# MISURE E PROVE — KORA Studio 3.7.2 (revisione audit)

Ogni numero qui sotto ha un file che lo contiene. Nessun valore è stimato a mano.

## 1. Il video dimostrativo (collaudo del motore, non accettazione)

| Misura | Valore | Fonte |
|---|---|---|
| File | `prj_a9b30ccbb4_reel.mp4` | `04_TEASER_01_VALIDAZIONE/` |
| Risoluzione · fps · durata | 1080 × 1920 · 25,0 · 25,000 s | `qa_finale_file.json` |
| Codec · dimensione | H.264 + AAC · 11,58 MB | idem |
| Loudness · true peak | −14,48 LUFS · −1,3 dBTP | idem |
| QA | 12 controlli, 12 PASS, `pronto: true` | idem |

## 2. Contrasto misurato **sul video** (soglia 4,5)

| Scena | Tempo | Rapporto | Lettere sotto soglia |
|---|---|---|---|
| 1 | 2,10 s | 5,22 | 0,0 % |
| 2 | 5,50 s | 5,15 | 0,6 % |
| 3 | 9,00 s | 5,51 | 0,0 % |
| 4 | 12,95 s | **4,64** | 1,3 % |
| 5 | 17,05 s | 5,51 | 0,8 % |
| 6 | 20,55 s | 4,82 | 1,0 % |
| 7 | 23,55 s | 6,13 | 0,0 % |

`rapporto_effettivo(4,5) = 6,08` (margine 1,35): il video conserva il 73–78 % del
rapporto calcolato. Prima del ciclo il caso peggiore **dichiarato** era 3,28 e non
era mai stato misurato sul file.

## 3. Collaudo end-to-end

**30 PASS · 0 FAIL · 0 WARNING**, render 119,7 s
(`03_TEST_E_QA/collaudo_372_report.json`). Con `--senza-render`: 14 PASS e 3 voci
dichiarate non collaudate.

## 4. Test

| Gruppo | Numero |
|---|---|
| `test_v370_screen_texts.py` | 13 |
| `test_v371_contrast_signature.py` | 31 |
| `test_v372_typography_studio.py` | 14 |
| `test_v372_contrasto_manuale.py` (**nuovo: HEX**) | 10 |
| **Totale del ciclo** | **68** |

Suite completa: **606 passed · 3 skipped · 0 failed · 5 warnings in 1221,51 s**, log integrale in
`03_TEST_E_QA/suite_pytest_finale_ffprobe_reale.txt`, eseguita con **ffprobe 4.0.2 reale** e ffmpeg 9.0.2.

Il test `test_api_bootstrap_and_project_reel`, che falliva a intermittenza, ha una
causa accertata (corsa con il thread `kora-engine-snapshot`) ed è ora deterministico:
**6 esecuzioni consecutive, 6 PASS** (`03_TEST_E_QA/ANOMALIE_APERTE.md` § A1).

## 5. Pannello

| Prova | Esito |
|---|---|
| `npx tsc --noEmit` | exit **0** |
| `npm run build` (Next 16.4.6, con il nuovo riquadro colore) | **compilato**, 3 rotte statiche |
| Log | `03_TEST_E_QA/build_pannello_3.7.2.log` |
| Clic reale in un browser | **non eseguito** (nessun display) |

## 6. Installer macOS — collaudi su installazione simulata (Linux)

| Collaudo | Esito | Evidenza |
|---|---|---|
| Positivo: 3.7.1 → 3.7.2, SHA-256 e commit verificati, backend staccato, health 200 | **21 PASS · 0 FAIL · 1 WARN**, prompt restituito | `08_INSTALLAZIONE_MACOS/evidenze_collaudo/collaudo_positivo_finale.log` |
| Negativo: archivio valido ma SHA diverso | **exit 1** al passo 7, hash del codice identico prima e dopo | `…/collaudo_negativo_sha256_finale.log` |
| Negativo: backup impossibile (HOME in sola lettura) | **exit 1** e messaggio «senza un backup verificato non tocco nulla» | `…/collaudo_negativo_backup_finale.log` |
| Negativo: archivio danneggiato (byte alterato) | **exit 1** («unzip -t fallito») | `…/collaudo_negativo_zip_finale.log` |
| Rollback | codice ripristinato (3.7.2 → 3.7.1); `.env`, `kora_data`, firma intatti | `…/collaudo_rollback_finale.log` |

Il WARN che resta è uno solo: `/api/health` non espone un campo `version`, quindi lo
script non può leggere la versione **dal server** e la legge dal codice. È un limite
dell'endpoint, dichiarato nel riepilogo, non un difetto dell'aggiornamento.

## 7. Cosa questi numeri non dicono

1. Nulla su macOS: ogni prova è su Linux.
2. Nulla sulla firma sonora (assente) e sulla pronuncia (procedura pronta, non eseguita).
3. Nulla sull'accettazione del Teaser originale (materiali assenti: BLOCKED).
4. Il margine 1,35 è calibrato su **un** progetto (7 testi).
