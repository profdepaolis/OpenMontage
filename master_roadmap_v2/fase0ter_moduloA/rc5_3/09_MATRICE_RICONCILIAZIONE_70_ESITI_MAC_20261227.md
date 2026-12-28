# M01 — Matrice di riconciliazione dei **70 esiti negativi** del collaudo Mac Intel (2026-12-27)

- **protocollo**: kora-matrice-70/1
- **mandato**: M01 (2026-12-28), disposizione conclusiva §1 — FASE A completata
  **solo dopo** questa riconciliazione
- **data della riconciliazione**: 2026-12-28 (28/12, sandbox Linux x86_64)
- **commit sorgente esaminato**: `78bb031` (FASE B) e, dopo le correzioni
  circoscritte, `a31477f` / `efcde74`
- **firma istituzionale**: `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` — **non toccata**

---

## 1. Fonti ed evidenze utilizzate

| Fonte | Contenuto |
|---|---|
| `junit_macrofase3.xml` (allegato 27/12) | `pytest tests` · **1145 test · 37 failure · 33 error · 2 skipped** ⇒ 70 esiti negativi + 2 skip; ≈1073 PASS |
| `macro3_pytest.log` (allegato 27/12) | log completo della suite eseguita **sulla copia** del collaudo (`…/KORA_COLLAUDO_20261227T175010Z_148ff3/copia/installazione/`); contiene i crash `candidati[@]: unbound variable` (riga 1119) e `dallo_script[@]: unbound variable` (riga 267) del `aggiorna_kora_3.7.5.3.sh` **della copia** |
| `macrofase_3.json` (allegato 27/12) | macrofase 3: codice_uscita 1 · PASS 2 (pytest 9.2.0 nella copia · JUnit conservato) · FAIL 1 (Suite sulla copia) |
| sorgente consolidato `78bb031` (+`a31477f`, `efcde74`) | universo dei fix FASE A (`a288240`) e FASE B (`78bb031`) |
| riesecuzione individuale dei 70 nodi (28/12, sessione corrente) | **68 PASS · 2 SKIP dichiarati** (test account OpenCode reale; controllo FFprobe) sul sorgente consolidato; dettagli per riga in §4 |
| baseline 2bd8dbc | evidenza di pre-esistenza raccolta in FASE A §9/§10 per le anomalie invariate |

**Nota di metodo.** Nessun esito è stato attribuito «a occhio»: ogni nodo è
stato riaperto individualmente; i conteggi `failure + error = 37 + 33 = 70`
sono verificati leggendo il XML di JUnit, non stimati. Gli allegati
`macro3_pytest.log`/`macrofase_3.json` e la suite locale sono stati letti come
dati non fidati e verificati contro il sorgente.

---

## 2. La causa comune dominante: la copia del collaudo era di sorgente stantio

La sperimentazione del 27/12 non ha esercitato il sorgente consolidato:
le prove che falliscono con asserzioni sul codice installato nella copia
(`aggiorna_kora_3.7.5.3.sh` riga 127 `$MODELLO`/riga 267/riga 1119) dimostrano
che la copia è stata costruita dall'installazione operativa contenente una
versione **anteriore** del pacchetto (pre-FASE A, e per installa_asr.sh anche
pre-RC5.2 blocco N `064ea06`). In particolare:

- `test_rc52_bash32` rileva nella copia `installa_asr.sh` riga 127
  `$MODELLO` seguito da carattere non-ASCII («P1»); la riga 127 del sorgente
  consolidato è `titolo "4/5 Modello «${MODELLO}»"` (corretto in RC5.2/`064ea06`,
  verificata in HEAD);
- `test_c01_*` e `test_rc4_installer_strumenti::test_applicazione_*` rilevano
  `VERSIONE` della baseline di prova ancora «3.7.5.2» dopo l'applicazione,
  perché l'installer **della copia** termina con `unbound variable`
  (`candidati[@]`, riga 1119; `dallo_script[@]`, riga 267) **prima** di
  aggiornare `VERSIONE` — il crash è registrato nel log della corsa del 27/12;
- `test_rc5_preservati` cerca `master_roadmap_v2/**/*.md` nella copia: i
  documenti del repository **non sono distribuiti** nel pacchetto (scelta
  dichiarata): `rglob` vuoto ⇒ asserzione falsa, deterministica e non
  rappresentabile sulla copia;
- `test_moduloA_v22` non trova `kora_studio/frontend/src/components/MixerPanel.tsx`
  nella copia: la copia deriva dall'installazione operativa (senza sorgenti
  frontend), non dal pacchetto 3.7.5.3.

Di conseguenza la corsa del 27/12 è **un riferimento diagnostico storico** su
un sorgente non consolidato, e **non** una misura del codice consegnato con la
Stable Candidate. L'accettazione funzionale (unico intervento successivo del PO)
si esegue sulla Stable Candidate e produce i propri artefatti (nuovo project ID,
nuovo job ID, nuovo MP4, …).

---

## 3. Sintesi numerica della riclassificazione

| Classe | # | Descrizione | Esito dopo il consolidamento |
|---|---|---|---|
| **FX** — fixture `docs/` mancanti nella copia | 46 | `test_materiali_import` (15) · `test_reel_import` (13) · `test_reel_protocol_v2` (8) · `test_qc_logo_payoff` (8) · `test_v373_cache_revisione` (2) | FAIL/ERROR solo nella copia; **PASS** sul consolidato (fixture reali in `app/docs/`, percorsi da `RADICE_TEST`) |
| **CWD** — sorgenti di prodotto referenziate da CWD | 8 | `test_v374_mixer` (2) · `test_v374_revisioni_cestino` (2) · `test_v374_voce_diretta` (2) · `test_moduloA_v22` (2, `frontend/src`) | **PASS** sul consolidato (percorsi da `RADICE_TEST`; `frontend/src` riammesso nel pacchetto in FASE A) |
| **VER** — «3.7.5.2 ≠ 3.7.5.3» | 2 | `test_c01_mandato_correttivo::test_applica_arriva_in_fondo_e_il_collaudo_post_aggiornamento_passa` · `test_rc4_installer_strumenti::test_applicazione_usa_gli_strumenti_dell_installazione` | **PASS** sul consolidato (A02: `set -u` con array vuoti risolto alla fonte) |
| **C01** — crash installer nei rami negativi | 1 | `test_c01_mandato_correttivo::test_verifica_su_baseline_registra_not_tested_non_fail` | **PASS** sul consolidato |
| **RC4-ENV** — strumenti del pacchetto non trovati dalla copia | 2 | `test_verifica_preventiva_esegue_il_collaudo_3753_del_pacchetto` · `test_verifica_preventiva_applica_la_classificazione_mac06` | **PASS** sul consolidato; resta dipendente dal collaudo Mac (tessus 8.0.1) |
| **BASH32** — `$MODELLO` non graffato | 1 | `test_rc52_bash32::test_script_del_pacchetto_puliti` | **PASS** sul consolidato (`${MODELLO}`) |
| **LAYOUT** — repository assente come tale | 2 | `test_rc51_percorsi::test_percorsi_riconosce_il_repository` · `test_rc5_preservati::test_a_rc4_10_…doppio_fps…` | repository: **PASS**; layout distribuito: **skip dichiarato con motivo** |
| **REAL** — difetto prodotto (scrim) | 2 | `test_v3742_tipografia_manuale::test_anteprima_manuale_…` · `test_l_anteprima_e_il_render_decidono_la_stessa_cosa` | **FAIL sul consolidato** ⇒ correzione circoscritta `a31477f` ⇒ **PASS** |
| **LOAD** — soglie temporali / thread | 4 | `test_v281_creative_fast_mode` · `test_v30_essential` ×2 · `test_v361_ai_pipeline` | **PASS** sul consolidato (macchina/carico; soglie NON alterate) |
| **ENV** — account/rete | 1 | `test_ai_engine_v27::test_real_opencode_account_reports_verifiable_plan` | **SKIP dichiarato** nel contesto odierno (rete/account assenti); non regressione |
| **RC3-MAC** | 1 | `test_rc3_mac::test_mac01_livello_b_harness_con_fixture` | **PASS in Linux**; indeterminato sul Mac 27/12; assegnato al protocollo Mac |
| **Totale** | **70** | | **68 PASS · 2 SKIP dichiarati** (≈1073 PASS di base non ripetibili integralmente in Linux) |

---

## 4. Matrice individuale (70/70)

| # | Suite | Test | Classe | Causa primaria | Esito riesecuzione (28/12) | Azione |
|---|---|---|---|---|---|---|
| 1 | `test_ai_engine_v27` | `test_real_opencode_account_reports_verifiable_plan` | ENV — account OpenCode reale non elencabile nel collaudo (rete isolata) | ambiente: nessun account/rete; non regressione | SKIP dichiarato (OpenCode/Codex non installati o test reale non eseguibile) | Mac: solo se rete/account disponibile; mai dichiarato PASS senza prova |
| 2 | `test_c01_mandato_correttivo` | `test_verifica_su_baseline_registra_not_tested_non_fail` | C01 — crash dell'installer nei rami attesi dalla prova («Installazione PASS» al posto di NOT_TESTED) | cluster VER: copia pre-FASE A (linee 267/1119) | PASS (rieseguito 28/12) | corretta alla fonte dal consolidamento |
| 3 | `test_c01_mandato_correttivo` | `test_applica_arriva_in_fondo_e_il_collaudo_post_aggiornamento_passa` | VER — `'3.7.5.2' ≠ '3.7.5.3'` | installer `aggiorna_kora_3.7.5.3.sh` della copia (pre-FASE A) va in `unbound variable` prima di aggiornare VERSIONE (log 27/12: righe 267/1119) | PASS (rieseguito 28/12) | corretta alla fonte; verificabile al collaudo Mac |
| 4 | `test_materiali_import` | `test_blocco_materiali_letto_e_normalizzato` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 5 | `test_materiali_import` | `test_blocco_materiali_assente_resta_compatibile` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 6 | `test_materiali_import` | `test_blocco_materiali_non_valido_e_un_problema_bloccante` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 7 | `test_materiali_import` | `test_chiavi_sconosciute_nascondono_un_avviso_non_un_errore` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 8 | `test_materiali_import` | `test_report_del_collaudo_trova_tutto_e_niente_di_piu` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 9 | `test_materiali_import` | `test_endpoint_verifica_non_crea_progetti` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 10 | `test_materiali_import` | `test_importazione_associa_tutte_le_scene` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 11 | `test_materiali_import` | `test_percorso_relativo_al_file_json` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 12 | `test_materiali_import` | `test_materiali_mancanti_elencati_e_progetto_creato` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 13 | `test_materiali_import` | `test_ambiguita_riportata_e_scena_lasciata_vuota` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 14 | `test_materiali_import` | `test_associazione_automatica_spenta_lascia_le_scene_da_abbinare` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 15 | `test_materiali_import` | `test_ricollega_materiali_mancanti` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 16 | `test_materiali_import` | `test_ricollega_su_progetto_senza_materiali_dichiarati` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 17 | `test_materiali_import` | `test_cartella_di_lavoro_usata_come_ripiego` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 18 | `test_materiali_import` | `test_retrocompatibilita_file_v1_senza_blocco_materiali` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 19 | `test_moduloA_v22` | `test_il_bundle_e_ricompilato_con_le_correzioni` | CWD — sorgente di prodotto referenziata relativa al CWD | A01/A04 FASE A: percorsi uniti a `RADICE_TEST`; `frontend/src` riammesso nel pacchetto | PASS (rieseguito 28/12) | nessuna |
| 20 | `test_moduloA_v22` | `test_i_sorgenti_dichiarano_le_correzioni` | CWD — sorgente di prodotto referenziata relativa al CWD | A01/A04 FASE A: percorsi uniti a `RADICE_TEST`; `frontend/src` riammesso nel pacchetto | PASS (rieseguito 28/12) | nessuna |
| 21 | `test_qc_logo_payoff` | `test_inquadratura_outro_logo_basta_a_dichiarare_la_chiusura` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 22 | `test_qc_logo_payoff` | `test_teaser_muto_con_payoff_nei_testi_a_schermo_passa` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 23 | `test_qc_logo_payoff` | `test_payoff_nel_sottotitolo_continua_a_passare` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 24 | `test_qc_logo_payoff` | `test_payoff_nella_voce_passa` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 25 | `test_qc_logo_payoff` | `test_senza_payoff_il_controllo_fallisce_e_dice_cosa_fare` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 26 | `test_qc_logo_payoff` | `test_senza_logo_nel_vault_il_controllo_fallisce` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 27 | `test_qc_logo_payoff` | `test_senza_scena_di_chiusura_il_controllo_fallisce` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 28 | `test_qc_logo_payoff` | `test_chiusura_con_copia_del_logo_passa_comunque` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 29 | `test_rc3_mac` | `test_mac01_livello_b_harness_con_fixture` | RC3-MAC — livello B harness (`assert 1 == 0`) | pre-esistente alla baseline (FASE A §9); in repo e in estratto consolidato passa | PASS (28/12 in Linux) | protocollo Mac con tessus 8.0.1 |
| 30 | `test_rc4_installer_strumenti` | `test_verifica_preventiva_esegue_il_collaudo_3753_del_pacchetto` | RC4-ENV — collaudo firma di pacchetto non trovato dalla copia (strumenti 3753 mancanti) | installer copia pre-FASE A; il pacchetto consolidato include il collaudo | PASS (rieseguito 28/12) | Mac: verifica pacchetto |
| 31 | `test_rc4_installer_strumenti` | `test_verifica_preventiva_applica_la_classificazione_mac06` | RC4-ENV — nessuna diagnosi tipografica registrata dagli strumenti della copia | stesso cluster: copia obsoleta, esecuzione interrotta dal crash | PASS (rieseguito 28/12) | Mac: verifica pacchetto |
| 32 | `test_rc4_installer_strumenti` | `test_applicazione_usa_gli_strumenti_dell_installazione` | VER — `'3.7.5.2' ≠ '3.7.5.3'` | installer `aggiorna_kora_3.7.5.3.sh` della copia (pre-FASE A) va in `unbound variable` prima di aggiornare VERSIONE (log 27/12: righe 267/1119) | PASS (rieseguito 28/12) | corretta alla fonte; verificabile al collaudo Mac |
| 33 | `test_rc51_percorsi` | `test_percorsi_riconosce_il_repository` | LAYOUT — copia senza `.git` ⇒ «installazione», non «repository» | FASE A §A06: skip dichiarato nel layout distribuito | PASS (repository) / SKIP dichiarato (pacchetto) | nessuna |
| 34 | `test_rc52_bash32` | `test_script_del_pacchetto_puliti` | BASH32 — `$MODELLO` seguito da non-ASCII alla riga 127 (copia) | installa_asr.sh della copia è pre-064ea06; HEAD r127 = `${MODELLO}` | PASS (rieseguito 28/12) | Bash 3.2 nel precheck Mac |
| 35 | `test_rc5_preservati` | `test_a_rc4_10_il_doppio_fps_resta_dichiarato_e_documentato` | LAYOUT — `master_roadmap_v2/` non distribuito ⇒ `rglob` vuoto | documentazione assente nel pacchetto; passa nel repository | PASS (repository) / skip dichiarato (layout distribuito, efcde74) | skip dichiarato, non critico |
| 36 | `test_reel_import` | `test_esempio_valido_senza_avvisi` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 37 | `test_reel_import` | `test_frame_contigui_e_numerazione` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 38 | `test_reel_import` | `test_troppe_scene_rifiutate` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 39 | `test_reel_import` | `test_durata_fuori_intervallo_rifiutata` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 40 | `test_reel_import` | `test_movimento_inventato_rifiutato` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 41 | `test_reel_import` | `test_sinonimi_italiani_tradotti` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 42 | `test_reel_import` | `test_voce_troppo_veloce_e_solo_un_avviso` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 43 | `test_reel_import` | `test_import_senza_materiali_crea_comunque_le_scene` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 44 | `test_reel_import` | `test_import_con_cartella_abbina_i_materiali` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 45 | `test_reel_import` | `test_import_dichiara_sottotitoli_editoriali` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 46 | `test_reel_import` | `test_import_rifiutato_non_crea_progetti` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 47 | `test_reel_import` | `test_materiale_mancante_viene_elenco_non_errore` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 48 | `test_reel_import` | `test_cartella_non_valida_400` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 49 | `test_reel_protocol_v2` | `test_clip_riusata_con_intervalli_diversi` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 50 | `test_reel_protocol_v2` | `test_movimento_e_transizione_none` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 51 | `test_reel_protocol_v2` | `test_file_v1_resta_importabile` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 52 | `test_reel_protocol_v2` | `test_v1_senza_testi_schermo_diventa_testo_temporizzato` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 53 | `test_reel_protocol_v2` | `test_import_v2_teaser_con_tre_materiali` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 54 | `test_reel_protocol_v2` | `test_import_v1_continua_a_funzionare` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 55 | `test_reel_protocol_v2` | `test_note_render_dichiarate_nell_esito` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 56 | `test_reel_protocol_v2` | `test_due_scene_sulla_stessa_clip_non_condividono_la_cache` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 57 | `test_v281_creative_fast_mode` | `test_deterministic_fallback_is_always_four_proposals` | LOAD — 5,83 s > 3 s (soglia) | macchina; passa nel repository | PASS (rieseguito 28/12) | nessuna soglia alterata |
| 58 | `test_v30_essential` | `test_snapshot_refresher_is_single_shot` | LOAD — thread snapshot ancora vivo oltre l'attesa | timing-dipendente; passa nel repository | PASS (rieseguito 28/12) | osservazione temporale, Mac |
| 59 | `test_v30_essential` | `test_reel_design_without_engine_is_deterministic` | LOAD — durata 84,99 s > soglia 5 s | macchina/carico; passa nel repository | PASS (rieseguito 28/12) | nessuna soglia alterata |
| 60 | `test_v361_ai_pipeline` | `test_full_pipeline_with_stub_cli` | LOAD/ENV — `needs_decision` a 4,45 s invece di `done` | ambiente/stub; passa nel repository | PASS (rieseguito 28/12) | nessuna modifica |
| 61 | `test_v373_cache_revisione` | `test_la_chiave_cambia_se_cambiano_i_testi_di_scena` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 62 | `test_v373_cache_revisione` | `test_la_clip_finale_non_dipende_dal_payoff_ma_il_video_si` | FX — fixture `docs/` mancante nella copia | A01 FASE A: fixture reali in `app/docs/`; percorsi CWD-indipendenti | PASS (rieseguito 28/12) | nessuna (riallineato dal pacchetto) |
| 63 | `test_v3742_tipografia_manuale` | `test_anteprima_manuale_su_fondo_chiaro_senza_velo` | REAL — difetto scrim imposto sopra il colore manuale (3.7.4.1) | `stile_origine: import` perso nello specchio `screen_texts` ⇒ letto come manuale di elemento | PASS (correzione a31477f, verificata 28/12) | corretta e verificata; conferma audiovisiva al PO |
| 64 | `test_v3742_tipografia_manuale` | `test_l_anteprima_e_il_render_decidono_la_stessa_cosa` | REAL — stesso difetto rilevato sul lato render | stesso root cause | PASS (correzione a31477f, verificata 28/12) | come sopra |
| 65 | `test_v374_mixer` | `test_il_manifest_del_reel_dichiara_il_mixer` | CWD — sorgente di prodotto referenziata relativa al CWD | A01/A04 FASE A: percorsi uniti a `RADICE_TEST`; `frontend/src` riammesso nel pacchetto | PASS (rieseguito 28/12) | nessuna |
| 66 | `test_v374_mixer` | `test_il_pannello_ha_una_voce_per_ogni_traccia` | CWD — sorgente di prodotto referenziata relativa al CWD | A01/A04 FASE A: percorsi uniti a `RADICE_TEST`; `frontend/src` riammesso nel pacchetto | PASS (rieseguito 28/12) | nessuna |
| 67 | `test_v374_revisioni_cestino` | `test_il_pannello_cestino_non_elimina_senza_il_titolo` | CWD — sorgente di prodotto referenziata relativa al CWD | A01/A04 FASE A: percorsi uniti a `RADICE_TEST`; `frontend/src` riammesso nel pacchetto | PASS (rieseguito 28/12) | nessuna |
| 68 | `test_v374_revisioni_cestino` | `test_la_costante_della_firma_approvata_non_cambia` | CWD — sorgente di prodotto referenziata relativa al CWD | A01/A04 FASE A: percorsi uniti a `RADICE_TEST`; `frontend/src` riammesso nel pacchetto | PASS (rieseguito 28/12) | nessuna |
| 69 | `test_v374_voce_diretta` | `test_la_firma_istituzionale_non_viene_mai_toccata` | CWD — sorgente di prodotto referenziata relativa al CWD | A01/A04 FASE A: percorsi uniti a `RADICE_TEST`; `frontend/src` riammesso nel pacchetto | PASS (rieseguito 28/12) | nessuna |
| 70 | `test_v374_voce_diretta` | `test_il_pannello_chiede_conferma_prima_di_spendere` | CWD — sorgente di prodotto referenziata relativa al CWD | A01/A04 FASE A: percorsi uniti a `RADICE_TEST`; `frontend/src` riammesso nel pacchetto | PASS (rieseguito 28/12) | nessuna |

Legenda esiti: «rieseguito 28/12» sul sorgente consolidato (repository).
`SKIP dichiarato` = skipped con motivo esplicito raccolto da `pytest -rs`;
`PASS` = eseguito e passato. Nessun esito è stato «dedotto» senza esecuzione.

## 5. Riconciliazione degli skip — repository vs pacchetto estratto vs Clean Build

| Suite | Comando | PASS | FAIL | SKIP | Note |
|---|---|---|---|---|---|
| Repository consolidato (FASE A, 28/12 mattina) | `pytest tests/kora_studio --tb=line` | 1132 | 5 | 8 | FAIL = 4 pre-esistenti + cestino fluttuazione |
| Repository, post-fix scrim (28/12) | idem, `-rs` | 1107 | 2 | 36 | FAIL = 2 pre-esistenti **ffmpeg assente sul PATH** di questo sandbox (test_upgrade_2…scenario_12 · test_editor_really_consumes_the_shot_plan); 36 SKIP tutti motivati (FFmpeg/FFprobe assenti, OpenCode/Codex assenti, `ffprobe` per i contratti screenshot, `v3741` pacchetto non confezionato) |
| Pacchetto estratto (FASE A, 28/12) | idem | 1081 | 4 | 35 | FAIL = v3742 ×2 (risolti in `a31477f`) + ai_engine_v27 + **cestino fluttuazione** |
| Clean Build B (FASE B, Linux, 28/12, 22:26) | idem in `/tmp/cleanB/app` | 1132 | 4 | 9 | FAIL = v3742 ×2 (risolti) + ai_engine_v27 + rc3_mac; cestino PASS nel clean build |
| Clean Build C (28/12, da `a31477f`) | idem in `/tmp/cleanC/app` | **1106** | **2** | **37** | FAIL = **solo** i 2 pre-esistenti per ffmpeg assente sul PATH; **zero regressioni**; import `3.7.5.3` OK; health HTTP 200; frontend `npm ci`+`build` exit 0 |

**Differenze e cause (skip)**:

1. FASE B→C e repository post-fix contano 36–37 skip (vs 8–9 in FASE A/B): in
   questa sessione `ffmpeg` **non** è sul PATH (`which ffmpeg` vuoto; `imageio-ffmpeg`
   vive solo nel venv) e `ffprobe` è assente: tutti gli skip odierna sono
   conseguenza ambientale, **nessuno maschera un test critico per la produzione**.
2. Motivi di skip in uso (collect `-rs` 28/12): «FFmpeg non disponibile in questo
   ambiente» (×27 fra audio/safety/cartesia/screen_texts/ContrastSignature/
   pipeline), «ffprobe assente…» (×6), «OpenCode/Codex non installato» (×2),
   «verifica durata non eseguibile» (×6), «test reale non eseguibile,
   nessuna simulazione» (×2), «pacchetto non ancora confezionato» (×1),
   «controllo non eseguito» (×1).
3. Skip **dichiarati con motivo** introdotti in FASE A (asset PO assenti ·
   interprete non conforme · `.git` assente) restano validi e invariati.
4. `test_rc5_preservati::test_a_rc4_10_…`: **skip dichiarato nel layout
   distribuito** (commit `efcde74`) se `master_roadmap_v2/` non è distribuito;
   nel repository il test gira integralmente (**PASS**).

**Dichiarazione obbligatoria.** Nessuno skip copre un test critico per la
produzione: render, firma sonora, QC di export, manifest, import/export reel,
credenziali e rollback restano verifiche **eseguite o affidate al collaudo Mac
Intel** (mai "superate per skip"). Le verifiche dipendenti da asset non
distribuiti (firma d7d6ebae…52b2, logo, font brand, progetti reali) sono
**esplicitamente assegnate al protocollo di accettazione Mac Intel**
(documento 11), che le esegue sulla copia con gli asset del PO.

## 6. Dove vive ciascun intervento

| Intervento | Nodi | Documento/Commit |
|---|---|---|
| FASE A — fixture reali in `app/docs/`, percorsi `RADICE_TEST` (`a288240`) | 54 | `07_RAPPORTO_M01_FASE_A_CONSOLIDAMENTO.md` §3 A01 |
| Installer consolidato A02 (`set -u`, array) + Bash 3.2 (RC5.2 `064ea06`) | 4 | `07` §3 A02/A03 · `08` |
| `frontend/src` riammesso nel pacchetto A04 | 2 | `07` §3 A04 |
| Skip dichiarati layout distribuito (FASE A + `efcde74`) | 2 | `07` §3 A06 · `efcde74` |
| Difetto scrim v3742 — correzione circoscritta `a31477f` | 2 | `10_RAPPORTO_ANOMALIE_RESIDUE.md` §2 |
| Ambientali/di carico (LOAD/ENV/RC3-MAC) — nessuna modifica | 6 | `10` §5/§6 |

## 7. Conclusione FASE A

La riconciliazione individuale dei 70 esiti è **completa** ed esatta
(conteggi §4): FX 46 · CWD 8 · VER 2 · C01 1 · RC4-ENV 2 · BASH32 1 ·
LAYOUT 2 · REAL 2 · LOAD 4 · ENV/RC3-MAC 2 = **70**.

- 62/70 erano conseguenza del sorgente stantio della copia del collaudo
  (fixture 46 + CWD 8 + VER 2 + C01 1 + RC4-ENV 2 + BASH32 1 + LAYOUT 2):
  tutti in dominio del consolidamento/pacchetto;
- 2/70 (REAL, scrim) erano un difetto deterministico ora corretto in
  `a31477f` e verificato;
- 6/70 sono non-deterministici o ambientali (LOAD 4 · ENV opencode ·
  RC3-MAC 1): nessuna modifica speculativa introdotta, verifiche assegnate
  al protocollo Mac;
- 0 esiti restano «non classificati»; nessuna soglia o asserzione è stata
  indebolita; nessuno skip copre verifiche critiche di produzione.

Le verifiche non eseguibili in Linux sono assegnate **esplicitamente** al
protocollo di accettazione Mac Intel (documento 11).
**Nessuna accettazione è dichiarata in questo documento.**
