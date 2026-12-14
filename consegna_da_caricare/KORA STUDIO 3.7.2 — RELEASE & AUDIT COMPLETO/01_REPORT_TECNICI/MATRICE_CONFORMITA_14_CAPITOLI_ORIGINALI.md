# MATRICE DI CONFORMITÀ — I 14 CAPITOLI DEL MANDATO ORIGINALE

**KORA Studio 3.7.2 · revisione dell'audit indipendente del 19/11/2026**

I quattordici capitoli sono **quelli del mandato originale**, non una
classificazione ricostruita. La matrice precedente (14 capitoli inventati
dall'audit) è sostituita da questa: `MATRICE_PRECEDENTE_SUPERATA.md` spiega cosa
non andava in quella versione.

Stati ammessi: **PASS · PARTIAL · FAIL · NOT TESTED · BLOCKED**. Nessun PASS per
la sola esistenza di un endpoint: serve una prova misurata.

## Riepilogo

| # | Capitolo | Stato |
|---|---|---|
| 1 | Evidenza dei problemi reali | **PASS** |
| 2 | Audit della pipeline | **PASS** |
| 3 | KORA Typography Studio | **PARTIAL** |
| 4 | Adaptive Contrast Engine 2.0 | **PASS** |
| 5 | KORA Voice Director | **FAIL** |
| 6 | Gestione dei teaser senza narrazione | **PARTIAL** |
| 7 | Trascrizione e sincronizzazione | **NOT TESTED** |
| 8 | Integrità dei progetti JSON | **PASS** |
| 9 | Regia artistica | **PARTIAL** |
| 10 | Mix audio professionale | **PARTIAL** |
| 11 | Quality Assurance sul video finale | **PARTIAL** |
| 12 | Correzioni tecniche pregresse | **PASS** |
| 13 | Collaudo con il Teaser reale | **BLOCKED** |
| 14 | Consegna | **PARTIAL** |

**5 PASS · 6 PARTIAL · 1 FAIL · 1 NOT TESTED · 1 BLOCKED**

---

## 1 — Evidenza dei problemi reali · **PASS**

| Sottorequisito | Implementazione / evidenza | Prova | Stato |
|---|---|---|---|
| Mostrare i difetti con numeri, non con impressioni | `docs/KORA_3.7.2_CAUSE_ACCERTATE.md` (9 difetti, ciascuno con causa, prova, correzione) | confronto 3.7.1 ↔ 3.7.2 negli artefatti | PASS |
| Dimostrare che il contrasto dichiarato non era misurato sul video | la 3.7.1 calcolava la media del riquadro **prima** di disegnare il testo; il file finale non era mai misurato | prima: caso peggiore dichiarato **3,28**; ora: **4,64** misurato sui fotogrammi del MP4 | PASS |
| Caso ripetibile | `consegna_371/` (artefatti 3.7.1) e `04_TEASER_01_VALIDAZIONE/` (3.7.2) | file, non screenshot | PASS |

## 2 — Audit della pipeline · **PASS**

I nove difetti trovati leggendo il codice e misurando l'output, con la correzione:

| Difetto | Effetto reale | Correzione |
|---|---|---|
| `colore_hex` scavalcava il colore deciso dopo la misura | testo di colore diverso da quello garantito | un solo punto di decisione (`decide`), PNG disegnato con il colore deciso |
| il valore della richiesta scavalcava il margine di compressione | garanzie ottimistiche | `rapporto_effettivo(4,5)=6,08`, massimo fra richiesta e margine |
| `_grigio_immagine` inesistente | eccezione sulla misura con foto | funzione reale + geometria «cover» identica a FFmpeg |
| foto ritagliata senza la geometria del render | misura su pixel sbagliati | `_ritaglia_box` / `_dimensioni_misura` |
| griglia di misura usata come larghezza (64×11 px) | campionamento insufficiente | misura sulla maschera vera delle lettere |
| posizione poteva uscire dalla safe area | testo tagliato da Instagram | `verifica_safe_area` bloccante nel preflight |
| trim oltre la durata della clip | scena nera | controllo bloccante |
| «coda scura» inventata quando il fondo non era misurabile | falso senso di sicurezza | ripiego dichiarato `NOT TESTED`, nessun velo inventato |
| velo a campana (62 % ai bordi) | contrasto disomogeneo | scrim/gradiente con copertura dichiarata |

Evidenza: `02_CODICE_SORGENTE/DIFF_ARTEFATTI_3.7.1_3.7.2.patch`, 9 test dedicati in
`test_v371_contrast_signature.py`.

## 3 — KORA Typography Studio · **PARTIAL**

| Sottorequisito | Implementazione | Prova | Stato |
|---|---|---|---|
| Un solo motore (pannello = anteprima = render) | `typography.risolvi` + `text_overlay` | `test_anteprima_usa_la_stessa_impaginazione_del_render` | PASS |
| Ereditarietà a 5 livelli visibile | `stato()` con `provenienza` per ogni campo | test dedicato | PASS |
| Limiti su ogni campo | `LIMITI` + `normalizza_stile` | `test_i_limiti_si_applicano_alla_scrittura` | PASS |
| Applica a tutte / Ripristina / Annulla | API + pannello | 3 test + collaudo voci 11-12 | PASS |
| Testi: aggiunta, modifica, eliminazione | `aggiorna_testi` | 3 test | PASS |
| Preset, export, import | `salva_preset`, `esporta`, `importa` | collaudo voce 14 | PASS |
| **Colore HEX personalizzato** (nuovo, chiesto dall'audit) | `normalizza_contrasto`, `PALETTE_MANUALE`, campo `contrasto` in `stato`/`GET`/`PUT`, riquadro nel pannello | `test_v372_contrasto_manuale.py` — **10 test** | PASS |
| Pannello compilato | `npx tsc --noEmit` **exit 0** · `npm run build` **compilato** (Next 16.4.6, TypeScript OK) | log in `03_TEST_E_QA/build_pannello_3.7.2.log` | PASS |
| Pannello cliccato in un browser | non eseguito: nessun display nella sandbox | — | **NOT TESTED** |
| Guida utente del pannello | `GUIDA_RAPIDA_PANNELLO.md`: uso del pannello, colore manuale, cosa fare se il contrasto non basta | `06_INTERFACCIA/GUIDA_RAPIDA_PANNELLO.md` | PASS |

**Capitolo PARTIAL** per un solo punto: il pannello non è stato cliccato in un browser
(non esiste un display nella sandbox). La guida ora c'è; cosa dice è verificato sui test
e sul codice, non su uno schermo.

## 4 — Adaptive Contrast Engine 2.0 · **PASS**

| Sottorequisito | Implementazione | Prova | Stato |
|---|---|---|---|
| Misura sotto la sagoma delle lettere | `misura_lettere` con maschera vera, 5 fotogrammi | 7/7 testi del video | PASS |
| Caso peggiore per colore, non media | distribuzione + `_rapporto_fondo` (p98/p5) | `test_il_fondo_scuro_conta_per_un_testo_scuro` | PASS |
| Otto strategie in ordine di invasività | `elenco_strategie`, `decide` | collaudo voce 16 | PASS |
| Margine di compressione non aggirabile | `rapporto_effettivo` | `test_il_margine_…_non_viene_scavalcato` | PASS |
| Divieti dell'utente rispettati | `_normalizza_rinforzo` | 4 test | PASS |
| Colore manuale senza scavalcare la misura | `decide` usa il colore richiesto e misura | `test_un_colore_manuale_illeggibile_viene_dichiarato_non_nascosto` | PASS |

Limite dichiarato: il margine 1,35 è calibrato su **un** progetto (7 testi).

## 5 — KORA Voice Director · **FAIL**

| Sottorequisito | Stato reale | Evidenza |
|---|---|---|
| Firma vocale attiva nel JSON definitivo | **il JSON del Reel importato la dichiara `abilitata: false`** | `consegna_372/KORA_Teaser_372_Il_Vento.json` |
| Asset approvato presente | **nessun asset approvato** nel Vault né nella consegna | `05_IDENTITA_SONORA/IDENTITA_SONORA.md` |
| Firma montata nel video | **assente**: il MP4 contiene musica e voiceover, non la firma | `qa_finale_file.json` → «non richiesta da questo progetto» |
| QA che assegna PASS perché «non richiesta» | **comportamento da correggere**: un requisito del mandato non può diventare PASS disattivandolo | riportato in `05_IDENTITA_SONORA` e in `REPORT_FINALE` §10 |
| Diagnosi della pronuncia insoddisfacente | **non eseguibile qui**: richiede l'asset originale e il Reel che l'utente ha ascoltato | procedura in `05_IDENTITA_SONORA/PROCEDURA_DIAGNOSI_PRONUNCIA.md` |
| Sintesi di una nuova firma | **non eseguita**: nessuna autorizzazione alla spesa, nessuna credenziale | — |

Codice disponibile e non esercitato: `voice_director.py` (adattamento script, pause,
motori ElevenLabs/OpenAI, override per progetto), `sonic_signature.py` (carica
esterno / genera / approva / risolvi_per_reel), `asr.py` (trascrizione).

**Capitolo FAIL**: il requisito non è soddisfatto e non è declassabile.

## 6 — Gestione dei teaser senza narrazione · **PARTIAL**

| Sottorequisito | Implementazione | Prova | Stato |
|---|---|---|---|
| `voiceover_abilitato: false` rispettato | `reel_spec` + montaggio | JSON originale: `voiceover_abilitato: false`; collaudo: nessuna traccia voce | PASS |
| Voce non inventata quando il voiceover è spento | `voiceover_auto` non attivato | test 3.7.1 | PASS |
| Musica e ambienti al posto della narrazione | `audio_timeline` + ducking | mix −14,48 LUFS | PASS |
| Teaser **originale** senza narrazione, con i suoi materiali | **manca il test**: materiali assenti nella sandbox | `13` di questa matrice | **BLOCKED** |
| Firma istituzionale in coda (che nel teaser senza narrazione è il solo testo parlato) | assente | `05` | **FAIL** |

**Capitolo PARTIAL**: il percorso funziona, il test di accettazione no.

## 7 — Trascrizione e sincronizzazione · **NOT TESTED**

`kora_studio/agents/asr.py` (faster-whisper, word-level) e
`audio_timeline.py` esistono; i test 3.6.6/3.7.0 coprono la timeline.
**Nessuna trascrizione è stata eseguita in questo audit**: il modello ASR non è
installato nella sandbox (`installa_asr.sh` scarica pesi da host non raggiungibili)
e il Teaser 01 non ha voiceover da sincronizzare. Dichiararlo NOT TESTED è
l'unica risposta onesta: non c'è prova.

## 8 — Integrità dei progetti JSON · **PASS**

| Sottorequisito | Prova | Stato |
|---|---|---|
| Import con materiali abbinati o dichiarati mancanti | `collaudo_372_report.json` voce 1-3 | PASS |
| Protocollo `kora-reel/2` validato | `LIMITI_PROTOCOLLO_kora-reel-2.json` estratto dal codice | PASS |
| Preflight bloccante su trim oltre durata, safe area, materiali | 9 controlli, 0 bloccanti sul progetto importato | PASS |
| Export/import dell'impianto tipografico | collaudo voce 14 | PASS |
| Tre esempi reali verificati | `07_DOCUMENTAZIONE/ESEMPI_JSON`, 0 problemi | PASS |

## 9 — Regia artistica · **PARTIAL**

Implementata da `art_director.py`, `colorist.py`, `scene_editor.py`,
`visual_intelligence.py` (3.6.x) e usata dal render 3.7.2. Il video dimostrativo ha
un grading coerente; **non esiste un metro di giudizio oggettivo** e nessun
confronto cieco A/B è stato fatto. Stato: PARTIAL, con la motivazione scritta.

## 10 — Mix audio professionale · **PARTIAL**

| Misura | Valore | Soglia | Esito |
|---|---|---|---|
| Loudness integrato | −14,48 LUFS | −14,0 ± 1 | PASS |
| True peak | −1,3 dBTP | ≤ −1,0 | PASS |
| Ducking musica sotto voce | presente, rampe dichiarate | — | PASS |
| **Firma sonora montata e misurata** | assente | — | **FAIL** |
| Misura sul **teaser originale** | non eseguita (materiali assenti) | — | BLOCKED |

## 11 — Quality Assurance sul video finale · **PARTIAL**

| Sottorequisito | Prova | Stato |
|---|---|---|
| 12 controlli sul file esportato | `qa_finale_file.json`: 12 PASS, `pronto: true` sul video dimostrativo | PASS |
| Contrasto misurato sull'anello delle lettere | 4,64 : 1 peggiore | PASS |
| Stati distinti (PASS/FAIL/WARN/NOT TESTED) | implementati | PASS |
| QA su **due** progetti diversi | solo «Il Vento» (dimostrativo) | NOT TESTED |
| QA con il JSON originale e materiali sostitutivi | **anomalia trovata**: 2 controlli `NOT_TESTED` («nessun testo dichiarato dal render», «nessun logo di riferimento») nonostante 4 testi nel manifest | **da verificare** |
| Firma sonora non declassabile a PASS | **da correggere**: oggi «non richiesta» = PASS | **FAIL** |

**Capitolo PARTIAL**, con due voci aperte scritte per esteso in
`03_TEST_E_QA/ANOMALIE_APERTE.md`.

## 12 — Correzioni tecniche pregresse · **PASS**

Import `python-multipart` in `requirements.txt`; `config.DATA_DIR` valutato a
runtime (i test non scrivono più nei dati utente); `safe_area` corretta; quattro
MP4 di prova rimossi dalla consegna; shim `ffprobe` sostituito da **ffprobe reale**
(4.0.2) per questa tornata di test.

## 13 — Collaudo con il Teaser reale · **BLOCKED**

Il test di accettazione richiede i materiali originali e il JSON
`KORA_Teaser_01_Il_Vento_v2_FINAL_25s.json`:

| Requisito | Verifica eseguita sul JSON | Esito |
|---|---|---|
| 7 scene | 7 | PASS |
| 25 secondi | 25,0 s | PASS |
| Outro 5 s | 5 s | PASS |
| Firma sonora attiva | `abilitata: true`, `usa_asset_approvato: true` | PASS |
| Voiceover disabilitato | `false` | PASS |
| Materiali originali | `master_01_vela.mp4`, `master_02_mare.mp4`, `VELA 6.jpeg`, `VELA 10.jpeg`, `logo_kora.png` — **assenti nella sandbox** | **BLOCKED** |

Comando da eseguire sul Mac dove i materiali esistono:

```bash
python3 tools/collaudo_teaser_originale.py --materiali "/percorso/con/i/5/materiali"
```

Lo script (eseguito qui sulle parti possibili) si ferma con `BLOCKED` e codice 2
elencando i file mancanti, oppure 3 se manca la firma approvata. Il video
dimostrativo resta **collaudo del motore tipografico**, non accettazione.

## 14 — Consegna · **PARTIAL**

| Sottorequisito | Stato |
|---|---|
| Report, matrice, codici, QA, documentazione in cartella strutturata | PASS |
| Pacchetto sorgente con SHA-256 e inventario | PASS |
| Script macOS riscritto e collaudato (positivo, negativo, rollback) | PASS |
| Caricamento su Drive completo | **in corso**: 00_README e 03_TEST_E_QA erano vuote, ora caricate |
| Log della suite nella cartella persistente | PASS (`03_TEST_E_QA/suite_pytest_finale_ffprobe_reale.txt`, 606 passed / 3 skipped / 0 failed) |
| Firma sonora e screenshot del pannello | assenti e dichiarati |
| Installazione sul Mac dell'utente | **non eseguita** (vietata dal protocollo) |

**Capitolo PARTIAL**: la consegna è completa nei materiali, non nei due elementi
che dipendono dall'utente (firma approvata, esecuzione reale su macOS).

---

## Cosa deve succedere perché i capitoli non-PASS diventino PASS

| Capitolo | Azione richiesta | Chi |
|---|---|---|
| 3 | solo il clic reale in un browser (la guida rapida è stata scritta) | utente |
| 5 | fornire o approvare la firma sonora; autorizzare (o no) la sintesi | utente |
| 6, 10, 11 | rieseguire con il Teaser originale e la firma montata | dopo 5 e 13 |
| 7 | installare ASR sul Mac e trascrivere un reel con voce | utente + noi |
| 9 | confronto cieco A/B su due grading | noi |
| 13 | eseguire `collaudo_teaser_originale.py` con i materiali | utente |
| 14 | completare i caricamenti e decidere sull'installazione | noi / utente |
