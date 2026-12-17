# MATRICE DI ACCETTAZIONE — KORA STUDIO 3.7.4

Legenda esiti: **✔ verificato qui** · **◐ verificato qui, da confermare sul Mac** ·
**✗ non verificabile in questa sandbox** (con il motivo).

Base: `bb9ff7e` (tag `v3.7.3`) · Consegna: tag `v3.7.4` · Nessuna chiamata a
pagamento ai provider.

---

## A. Interfacce richieste dal mandato

| # | Requisito | Prova | Esito |
|---|---|---|---|
| A1 | Cestino: **elenco** dei progetti eliminati | `GET /api/cestino` + `CestinoPanel`; test `test_il_cestino_elenca_ripristina_e_chiede_il_titolo_per_eliminare` | ✔ |
| A2 | Cestino: **ripristino** | stesso test (ripristino → progetto di nuovo leggibile, sparisce dal cestino) | ✔ |
| A3 | Cestino: **eliminazione definitiva con conferma** | titolo sbagliato → 400; titolo esatto → sparizione definitiva (2 test) + collaudo 33/33 | ✔ |
| A4 | Cestino: progetto in produzione protetto | `DELETE /api/projects/{id}` → 409 con spiegazione (`test_un_progetto_in_produzione_non_si_puo_cestinare`) | ✔ |
| A5 | Revisione: **indicatore di video obsoleto** | `render_state` + badge in barra laterale + `RevisioniPanel`; C8 nel collaudo A/B | ✔ |
| A6 | Revisione: pulsante **Rigenera** | `RevisioniPanel.rigenera()` → `produceProject` + attesa job (120×3 s), blocco spiegato se manca lo storyboard | ◐ l'interfaccia funziona; il render reale va visto sul Mac |
| A7 | Revisione: revisione **esportata** dichiarata | `_dichiara_revisione` + campo `revisione` in `corrente` | ✔ |
| A8 | Revisione: accesso alle **revisioni precedenti** | `GET /api/projects/{id}/versions`, confronto e ripristino nel pannello | ✔ |
| A9 | Revisione: **duplicazione** | `POST /api/projects/{id}/duplica` (C10 nel collaudo A/B: nuovo progetto con 7 scene) | ✔ |
| A10 | Revisione: **confronto/ripristino** fra revisioni | endpoint + `test_` e C10 del collaudo A/B («3 differenze fra revisione 1 e stato attuale») | ✔ |
| A11 | Revisione: **conservazione verificabile delle esportazioni** | `conserva_esportazione_precedente` (storico + scheda), 3 test + 2 prove nel collaudo | ✔ |
| A12 | Voice Director utilizzabile **dopo** il Reel | `voce_diretta` + `/api/projects/{id}/voce`, test e collaudo; progetto senza Reel → risposta ordinata | ◐ l'uso reale con Cartesia si prova sul Mac (0 € qui) |
| A13 | Voice Director: **conferma prima di spendere** | senza `conferma` → `richiede_conferma`, `chiamate_api: 0`, stima caratteri/costo | ✔ |
| A14 | Voice Director: **varianti** e scelta | varianti che si sommano, una sola attiva, scelta a costo zero (3 test) | ✔ |
| A15 | Mixer a **cinque componenti** | `TRACCE` = voce, firma, musica, effetti, clip (2 test + collaudo) | ✔ |
| A16 | Mixer: **ascolto separato** | `GET /mixer/{traccia}/ascolto`, 404 parlante se manca la sorgente | ✔ |
| A17 | Mixer: volume, mute, ducking, dissolvenze | normalizzazione e pannello; test su piano e su traccia muta | ✔ |
| A18 | Mixer: **persistenza** | salvataggio parziale + ripristino + **valori dopo il riavvio** (2 istanze sullo stesso DB) | ✔ |
| A19 | Mixer: **rispetto nel render** | `applica_al_piano` prima di `render_mix`, blocco `mixer` nel manifest, `+7,9 dB` misurati | ◐ l'MP4 reale con musica sul Mac |

## B. Tutela della firma ufficiale

| # | Requisito | Prova | Esito |
|---|---|---|---|
| B1 | SHA-256 ufficiale `d7d6ebae…` invariato | asset mai scritto dai nuovi moduli; costante dichiarata in `sonic_signature`/`voce_diretta` | ✔ |
| B2 | Durata 2,586 s, velocità 0,88 | manifest del render (C12) e scheda firma | ✔ |
| B3 | **Nessuna rigenerazione automatica** | il Voice Director importa la firma in sola lettura (test dedicato); varianti solo su richiesta esplicita | ✔ |
| B4 | Indipendente dal voiceover | nel collaudo A/B la firma viene riusata con **zero chiamate Cartesia** anche con voce rigenerata | ✔ |
| B5 | Varianti separate, ufficiale conservato | `varianti/<data>/`, approvazione che conserva `ufficiale_precedente_<data>` | ✔ |
| B6 | Montaggio della firma **reale** nel MP4 | nel collaudo A/B l'asset è di prova (`integro=False`) | ✗ serve la firma ufficiale + Mac |

## C. Correzioni della hotfix.2 da non perdere

| # | Requisito | Prova | Esito |
|---|---|---|---|
| C1 | Geometria X/Y estesa | `test_v372_typography_studio` + tipografia | ✔ |
| C2 | Contorno colorato | `test_v371_contrast_signature` | ✔ |
| C3 | **Contrasto manuale vincolante** | `test_v372_contrasto_manuale` | ✔ |
| C4 | Varianti della firma (hotfix.2) | `sonic_signature` + 4 endpoint + scheda nel pannello Voce | ✔ |
| C5 | Nessun controllo tipografico perso dalla 3.7.3 | 50 passati / 5 saltati sui moduli tipografia+contrasto | ✔ |

## D. Qualità e ambiente

| # | Requisito | Prova | Esito |
|---|---|---|---|
| D1 | Suite completa | **605 passati / 32 saltati / 6 falliti** | ◐ i 6 vanno riprovati con ffprobe |
| D2 | I 6 falliti qualificati | tutti con `health["ffprobe"] is None` o rete provider; procedura sul Mac inclusa | ✔ |
| D3 | Nessuna chiamata a pagamento nei test | client TTS finto in tutti i test nuovi; 0 chiamate dichiarate nel collaudo | ✔ |
| D4 | Collaudo delle interfacce | `collaudo_pannelli.json` — **33/33** | ✔ |
| D5 | Collaudo A/B dei render | **17/17**, MP4 A `151861e2…`, B `6cc7ed4a…` | ◐ da ripetere sul Mac |
| D6 | Stabilità delle anteprime | 30 richieste → 30 impronte (collaudo) · 100 richieste → 0 errori (A/B) | ✔ |
| D7 | Persistenza dopo riavvio | mixer e regia voce riletti da una nuova istanza dell'app | ✔ |
| D8 | Corrispondenza impostazioni↔anteprima↔MP4 | A/B: posizione, colore manuale, durata, obsoleto/aggiornato | ◐ da confermare sul Mac |
| D9 | Difetto trovato e riparato | `cancel_job` (SQL con apostrofo): «annulla» ora funziona | ✔ |

## E. Consegna

| # | Requisito | Esito |
|---|---|---|
| E1 | Frontend **compilato** incluso (`frontend/out`) | ✔ `npm run build` → 32 chunk, `out/index.html` presente |
| E2 | Backend + installer + inventario SHA-256 | ✔ `pacchetto/MANIFEST.sha256` (ogni file) |
| E3 | Backup e rollback | ◐ simulazione installer (`--verifica`, `--applica`, `--rollback`) eseguita nella sandbox |
| E4 | **Nuovo identificativo immutabile** | ✔ tag `v3.7.4` (la 3.7.3 resta intatta) |
| E5 | Comando completo da Terminale per il Mac Intel | ✔ nella scheda di consegna (download → verifica → installa) |
| E6 | Link diretti Drive di tutti i materiali | ◐ caricati e riportati nella risposta finale |
