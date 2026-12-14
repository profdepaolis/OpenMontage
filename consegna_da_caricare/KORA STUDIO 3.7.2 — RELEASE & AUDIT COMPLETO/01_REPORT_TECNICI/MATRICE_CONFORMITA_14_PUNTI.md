# MATRICE DI CONFORMITÀ — KORA Studio 3.7.2

**Commit del codice:** `9473bd3` · base `2e003e65fa99a0f329478a2c1cdcf26bc481933a`

## Nota metodologica (leggere prima delle tabelle)

> L'elenco numerato dei 14 capitoli, come formulato nella richiesta originale, **non è presente nel
> workspace**. I 14 capitoli sono **ricostruiti** dalle fonti reali del ciclo: **la numerazione è una
> ricostruzione dichiarata**, non la trascrizione dell'originale.

Regole: nessun **PASS** per la sola esistenza di un endpoint o di un controllo in UI; stati ammessi solo
**PASS · PARTIAL · FAIL · NOT TESTED · BLOCKED**; ciò che Linux non permette di provare è NOT TESTED o
BLOCKED, mai PASS; nessun numero stimato.

## Riepilogo

| Capitolo | Titolo | Esito |
|---|---|---|
| 1 | Un solo motore tipografico (pannello = anteprima = render) | **PASS** |
| 2 | Contrasto misurato sotto la sagoma delle lettere | **PASS** |
| 3 | Margine di compressione non aggirabile | **PASS** |
| 4 | Otto strategie in ordine di invasività | **PASS** |
| 5 | QA sul file esportato | **PARTIAL** |
| 6 | KORA Typography Studio nel pannello | **PARTIAL** |
| 7 | Testi a schermo dal file Reel, con ruolo | **PASS** |
| 8 | Manifest e tracciabilità | **PASS** |
| 9 | Collaudo end-to-end rieseguibile | **PASS** |
| 10 | Test di regressione e suite completa | **PARTIAL** |
| 11 | Documentazione del ciclo | **PARTIAL** |
| 12 | Firma sonora approvata | **FAIL** |
| 13 | Evidenza visiva dell'interfaccia | **BLOCKED** |
| 14 | Compatibilità e installazione macOS | **PARTIAL** |

---

## Capitolo 1 — Un solo motore tipografico

| # | Sottorequisito | Implementazione | Test | Evidenza | Esito |
|---|---|---|---|---|---|
| 1.1 | Ruoli e limiti (18–170, 100–900, 0,05–1, 0,9–2,4, −4…24, ±900, 0,30–1,00, ±8°) | `typography.py` · `normalizza_stile`, `_limita` | `test_i_limiti_si_applicano_alla_scrittura` | Collaudo: «9999 → 170, −500 → −4,0, 3 → 1,0» | **PASS** |
| 1.2 | Ereditarietà a 5 livelli con provenienza | `typography.py` · `risolvi` | `test_salvataggio_globale_e_di_scena_con_ereditarieta_visibile` | Collaudo: «scena 3: 96,0 px, #F7F3EA dal progetto; scena 4 eredita 62,0 px» | **PASS** |
| 1.3 | Anteprima e render con la stessa impaginazione | `typography_studio.py` · `anteprima` | `test_anteprima_usa_la_stessa_impaginazione_del_render` | 14 test del file v372 | **PASS** |
| 1.4 | Safe area 9:16 (96/96/220/320) | `typography.py` · `safe_area`, `verifica_safe_area` | `test_anteprima_disegna_il_testo_…` | QA MP4: testi dentro i margini | **PASS** |
| 1.5 | Nessuna seconda serie di costanti nel pannello | `TypographyStudio.tsx` legge i limiti dall'API | `test_stato_espone_ruoli_limiti_preset_e_testi` | — | **PASS** |

## Capitolo 2 — Contrasto sotto le lettere

| # | Sottorequisito | Implementazione | Test | Evidenza | Esito |
|---|---|---|---|---|---|
| 2.1 | Maschera vera dei glifi | `_maschera_lettere`, `misura_lettere` | `test_contrasto_misurato_su_clip_in_movimento` | Collaudo: 7/7 testi con maschera | **PASS** |
| 2.2 | 5 fotogrammi nella durata | `misura_lettere` | idem | idem | **PASS** |
| 2.3 | Distribuzione completa, caso peggiore per colore (p98/p5) | `_statistiche`, `_distribuzione_da`, `_scegli_colore` | `test_il_fondo_scuro_conta_per_un_testo_scuro` | — | **PASS** |
| 2.4 | Foto con ritaglio «cover» identico a FFmpeg | `_grigio_immagine`, `_ritaglia_box`, `_dimensioni_misura` | `test_misura_del_contrasto_su_una_foto` | fotogramma scena 4 | **PASS** |
| 2.5 | Ripiego dichiarato, niente coda scura inventata | `_distribuzione_da` | `test_testo_su_fondo_chiaro_usa_blu_kora` | Collaudo: «9,43 contro 8,21» | **PASS** |

## Capitolo 3 — Margine non aggirabile

| # | Sottorequisito | Implementazione | Test | Evidenza | Esito |
|---|---|---|---|---|---|
| 3.1 | `rapporto_effettivo(4,5)=6,08`; minimo = max(...) | `rapporto_effettivo`, `decide` | `test_il_margine_di_compressione_non_viene_scavalcato` | — | **PASS** |
| 3.2 | Margine calibrato (73–78 %) | changelog §3 | QA sul MP4 | peggiore 4,64:1 | **PASS** |
| 3.3 | Nessun «garantito» senza superamento | `decide`, `qa_finale.py` | `test_sotto_soglia_viene_dichiarato_non_nascosto` | QA 12/12 | **PASS** |

*Limite:* calibrazione su 7 testi di un solo progetto.

## Capitolo 4 — Otto strategie

| # | Sottorequisito | Implementazione | Test | Evidenza | Esito |
|---|---|---|---|---|---|
| 4.1 | Ordine per invasività | `elenco_strategie`, `decide` | `test_gradiente_vietato_dall_utente_resta_vietato` | Collaudo: strategie usate | **PASS** |
| 4.2 | Ombra/contorno non risolutive | `elenco_strategie` | — | — | **PASS** |
| 4.3 | Riposizionamento dentro la safe area | `decide` + `safe_area` | `test_sotto_soglia_…` | QA safe area | **PASS** |
| 4.4 | Strategia nel manifest | `production_json.py` | Collaudo verifiche 6, 16 | idem | **PASS** |
| 4.5 | Divieti dell'utente rispettati | `decide` (`rinforzo`) | `test_rinforzo_spento_ma_consentito_puo_attivarsi` | — | **PASS** |

*Limite:* nessun caso sintetico estremo che obblighi alla strategia 4.

## Capitolo 5 — QA sul file esportato

| # | Sottorequisito | Implementazione | Test | Evidenza | Esito |
|---|---|---|---|---|---|
| 5.1 | Fotogrammi veri dal MP4 | `_fotogramma` | Collaudo verifica 21 | 7 fotogrammi | **PASS** |
| 5.2 | Contrasto sull'anello dei glifi | `verifica_output` | idem | 4,64:1 a 12,95 s | **PASS** |
| 5.3 | 12 controlli | `verifica_output` | Collaudo 17–29 | `qa_finale_file.json`, `pronto: true` | **PASS** |
| 5.4 | Cinque stati | `_controllo` | — | idem | **PASS** |
| 5.5 | QA su varianti | — | — | nessuna esecuzione | **NOT TESTED** |
| 5.6 | QA su un secondo progetto | — | — | nessuna esecuzione | **NOT TESTED** |

**Esito del capitolo: PARTIAL.**

## Capitolo 6 — Typography Studio

| # | Sottorequisito | Implementazione | Test | Evidenza | Esito |
|---|---|---|---|---|---|
| 6.1 | Stato completo | `GET /api/tipografia/{id}` · `stato` | `test_endpoint_tipografia_stato_e_salvataggio` | — | **PASS** |
| 6.2 | Salvataggio a tre livelli con eredità | `PUT` · `salva` | `test_salvataggio_globale_e_di_scena_…` | Collaudo verifica 9 | **PASS** |
| 6.3 | Applica a tutte / Ripristina / Annulla | `applica`, `ripristina`, `annulla` | 3 test | Collaudo 11–12 | **PASS** |
| 6.4 | Testi: aggiunta/modifica/eliminazione/errori | `aggiorna_testi` | 3 test | Collaudo 13 | **PASS** |
| 6.5 | Preset + export/import | `salva_preset`, `esporta`, `importa` | Collaudo 14 | idem | **PASS** |
| 6.6 | Anteprima sul materiale reale | `anteprima` | `test_anteprima_disegna_il_testo_…` | `anteprima_pannello_372.jpg` | **PASS** |
| 6.7 | Componente React montato e compilato | `TypographyStudio.tsx` | nessun test di UI | compilazione dichiarata dal ciclo | **PARTIAL** |
| 6.8 | Pannello cliccato in un browser | — | — | nessun browser | **NOT TESTED** |

**Esito del capitolo: PARTIAL.**

## Capitolo 7 — Testi a schermo dal file Reel

| # | Sottorequisito | Implementazione | Test | Evidenza | Esito |
|---|---|---|---|---|---|
| 7.1 | `testi_schermo[].ruolo` | `reel_spec.py` · `_testi_schermo` | `test_protocollo_json_accetta_firma_e_contrasto` | — | **PASS** |
| 7.2 | Tempi relativi → assoluti | `text_overlay.py` | `test_i_tempi_diventano_assoluti_…` | — | **PASS** |
| 7.3 | Trim dentro la clip | `reel_spec.py`, preflight | preflight | Collaudo: «9 controlli, 0 bloccanti» | **PASS** |
| 7.4 | I testi finiscono nel video | `text_overlay.py`, `cinematic_editor.py` | `test_il_testo_finisce_nel_video_renderizzato` | Collaudo: 7 testi disegnati; QA 7 misurati | **PASS** |

## Capitolo 8 — Manifest e tracciabilità

| # | Sottorequisito | Implementazione | Evidenza | Esito |
|---|---|---|---|---|
| 8.1 | Maschera, ingombro, strategia, rapporti | `production_json.py` | Collaudo: 7/7 con maschera e ingombro | **PASS** |
| 8.2 | Provenienza dei valori | `typography.risolvi` | — | **PASS** |
| 8.3 | Manifest separato dal report | `tools/collaudo_372.py` | `collaudo_372_manifest.json` | **PASS** |

## Capitolo 9 — Collaudo end-to-end

| # | Sottorequisito | Evidenza | Esito |
|---|---|---|---|
| 9.1 | Ricrea da zero in cartella isolata | campo `ambiente_isolato` | **PASS** |
| 9.2 | Copre import, API, render, QA, fotogrammi | 30 PASS / 0 FAIL | **PASS** |
| 9.3 | Senza rete e senza chiavi | eseguito in sandbox senza credenziali | **PASS** |
| 9.4 | `--senza-render` dichiara i limiti | 14 PASS, 3 non collaudati | **PASS** |

## Capitolo 10 — Test e suite

| # | Sottorequisito | Evidenza | Esito |
|---|---|---|---|
| 10.1 | Test del ciclo | 58 test (14+31+13), nessun fallimento | **PASS** |
| 10.2 | Suite completa dichiarata anche quando sfavorevole | Run 2: 596 passed / 0 failed. **Run 3: 595 passed, 3 skipped, 1 failed** (`test_v30_essential::test_api_bootstrap_and_project_reel`, ripiego deterministico, causa non accertata) | **PARTIAL** |
| 10.3 | Test saltati e anomalie documentate | `ESITO_SUITE_E_NOTA_SHIM.md` | **PASS** |
| 10.4 | Nessuna regressione sulle versioni precedenti | suite intera | **PARTIAL** |

**Esito del capitolo: PARTIAL.**

## Capitolo 11 — Documentazione

| # | Sottorequisito | Evidenza | Esito |
|---|---|---|---|
| 11.1 | Changelog con difetti trovati misurando | `07_DOCUMENTAZIONE/KORA_3.7.2_CHANGELOG.md` | **PASS** |
| 11.2 | Cause accertate | `KORA_3.7.2_CAUSE_ACCERTATE.md` | **PASS** |
| 11.3 | Guida utente del pannello | **assente** | **FAIL** |
| 11.4 | 5 esempi JSON | 3 reali, 2 mancanti non inventati | **PARTIAL** |
| 11.5 | JSON Schema formale | solo `LIMITI_PROTOCOLLO_kora-reel-2.json` (dal codice) | **PARTIAL** |

**Esito del capitolo: PARTIAL.**

## Capitolo 12 — Firma sonora

| # | Sottorequisito | Evidenza | Esito |
|---|---|---|---|
| 12.1 | Asset approvato presente | **nessun WAV/MP3 approvato** | **FAIL** |
| 12.2 | Video con firma sonora | il MP4 non la contiene | **FAIL** |
| 12.3 | Sintesi reale | non eseguita: nessuna autorizzazione, nessuna credenziale | **BLOCKED** |
| 12.4 | Video dichiarato provvisorio | `NOTA_PROVVISORIETA.md` | **PASS** |

**Esito del capitolo: FAIL.**

## Capitolo 13 — Evidenza visiva

| # | Sottorequisito | Evidenza | Esito |
|---|---|---|---|
| 13.1 | Screenshot reali | nessuno: niente browser né display | **BLOCKED** |
| 13.2 | Descrizione testuale | `PANNELLO_TIPOGRAFIA_descrizione.md` | **PASS** |
| 13.3 | Anteprima del motore (non screenshot) | `anteprima_pannello_372.jpg` | **PASS** |

**Esito del capitolo: BLOCKED.**

## Capitolo 14 — macOS

| # | Sottorequisito | Evidenza | Esito |
|---|---|---|---|
| 14.1 | Procedura e script | `bash -n` eseguito | **PASS** (sintassi) |
| 14.2 | Esecuzione su Mac | non eseguito | **NOT TESTED** |
| 14.3 | Rollback documentato ed eseguito | procedura scritta, non eseguita | **PARTIAL** |
| 14.4 | Nessuna migrazione DB | `preferences_json` | **PASS** |
| 14.5 | Installazione sul Mac dell'utente | non eseguita per protocollo | **BLOCKED** (per scelta) |

**Esito del capitolo: PARTIAL.**

---

## Conteggio finale

**PASS 7 · PARTIAL 5 · FAIL 1 · NOT TESTED 0 · BLOCKED 1.**
Voci non-PASS e azioni necessarie: `REPORT_FINALE_AUDIT_3.7.2.md` §13.
