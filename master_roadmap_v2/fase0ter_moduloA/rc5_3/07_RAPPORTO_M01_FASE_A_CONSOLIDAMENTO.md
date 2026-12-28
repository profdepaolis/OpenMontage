# RAPPORTO M01 · FASE A — Consolidamento sorgenti 3.7.5.3 (2026-12-28)

- **protocollo**: kora-rapporto-m01/1
- **mandato**: M01 (2026-12-28) — FASE A «audit/consolidamento sorgenti»
- **commit di consolidamento**: vedi il commit che introduce questo documento (branch `arena/36db4987-openmontage`)
- **build di riferimento**: `2bd8dbc` (C10) — superata da questo consolidamento
- **firma istituzionale**: `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` — **non toccata**

> **Nessun PASS audiovisivo e nessuna accettazione sono dichiarati in questo documento.**
> FASE A è un consolidamento tecnico. L'accettazione è solo del Product Owner
> su Mac Intel (FASE C). Il pacchetto di prova prodotto qui **non è la consegna**.

---

## 1. Ambiente e baseline

| Voce | Valore |
|---|---|
| Ambiente di verifica | sandbox Linux x86_64 · Python 3.11.2 · Node v22.22.3 · `pytest 9.2.0` · venv `/home/user/OpenMontage/.venv` |
| Limite esplicito | **macOS Intel (tessus 8.0.1) NON disponibile** in questa sessione; BACKUP-INTERNO non montato; nessun collaudo Mac Intel è stato eseguito qui |
| `ffmpeg` presente | sì — binario reale `imageio-ffmpeg` (v9) su `PATH` (`/usr/local/bin/ffmpeg`), collegato esplicitamente; **non è il binario tessus 8.0.1** e non lo sostituisce |
| `ffprobe` | **assente** (`find_ffprobe()` → `None`); i test che lo richiedono saltano con motivazione dichiarata |
| Suite nel repository — baseline `2bd8dbc` (misurata 2026-12-27, stesso ambiente) | 1105 PASS · 7 FAIL · 33 SKIP (conff. documentata in `04_CONFRONTO_REGRESSIONI_C09_3.7.5.3.md`) |
| Suite nel repository — dopo le correzioni (2026-12-28, 0:23:02) | **1132 PASS · 5 FAIL · 8 SKIP** (dettaglio §6) |
| Suite nel pacchetto estratto (layout collaudo) — prima della decorazione v28 (28/12, A01–A06 già applicate) | 1082 PASS · 5 FAIL · 33 SKIP · 0 ERROR (`/tmp/suite_pkg_sim2.txt`) |
| Suite nel pacchetto estratto — dopo (2026-12-28, v28 decorato con skip ASSETS motivato) | 1081 PASS · 4 FAIL · 35 SKIP · 0 ERROR (`/tmp/suite_pkg_sim3.txt`) |

I numeri esatti della suite eseguita sul Mac Intel il 27/12 (unita in
`tests/kora_studio`) **non sono leggibili in questa sessione**: il junit/suite.xml
del 27/12 non è presente nel repository (i soli junit presenti sono quelli Linux
di `fase0bis/evidenze/`), e BACKUP-INTERNO — che secondo il mandato ne contiene le
evidenze per-test — non è montato. Il riepilogo per-test del 27/12 resta
**NOT_VERIFIED** e va letto dai file `suite.xml`/`processo.json` della sessione di
collaudo sul Mac (oppure rieseguendo la suite sulla Mac corrente, FASE C).
Ciò che questa sessione *ha* potuto verificare è: (a) le evidenze reali del
26/12 (§2), (b) la riproduzione del layout-pacchetto sullo stesso contenuto del
tar di collaudo, con le stesse cause radice dimostrate (§3–5).

---

## 2. Evidenze reali 26/12 21:31–21:52 (verificate in questa sessione)

Le evidenze del collaudo reale `KORA_COLLAUDO_20261226T213106Z_9af926`
(`google_drive/KORA_EVIDENZE_REALI_3.7.5.3.zip`, sha e contenuto letti; RC di
provenienza: `KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate.zip`,
`abb81ddd…`) sono state aperte e verificate qui. Sintesi — **senza
interpretazione d'accettazione**:

| Macrofase | Esito (valore dai JSON) | Punto chiave |
|---|---|---|
| 1 | **PASS 11/11** · exit 0 | copia isolata 1.1 G; DB riallocato e censito; 39 backup preesistenti non toccati; porta 8022 |
| 2 | **FAIL** · exit 1 | Installazione sulla copia fallita; log/dettaglio **non presenti** nel set di evidenze ⇒ causa non ricostruibile |
| 3 | **assente** · NOT_TESTED | nessuna `macrofase_3.json` |
| 4 | **FAIL** · exit 1 | 22 PASS · 1 FAIL (`Testi attivi: 0 scene con testo, attese 5`) · 4 WARN · 2 NOT_TESTED. Render reale dalle misure: `prj_4feebe32da_preview.mp4`, 625 fotogrammi, 25.0 fps, 24.96 s, 1080×1920/h264, audio aac 25.0 s, PyAV 19.1.0, DB originale `bf61d52a…` **intatto** |
| 5 | PASS con avvisi · exit 2 | rollback ok, 5 avvisi inizialmente **non classificati** (oggi classificabili: la macrofase 5 del Consolidato li classifica) |
| 6 | **PASS 4/4** | DB originale intatto; manifest evidenze 6153 file; indice ok; sessione verificabile |
| 7 | firma istituzionale **PASS** | `firma_diagnostica.json`: asset SHA-256 `d7d6ebae…52b2` integro, 2.5861 s, nel mix del **progetto originale** (rho 0.8403, +3.81 dB sopra il contesto, finestra 20.15 s) — **non misurata sul duplicato** |
| 0–7 conteggi | `analisi_stadi.json` | 15 PASS · 0 FAIL · 3 NOT_TESTED (testi storyboard 0 misurati; payoff assente nelle preferenze; firma nel progetto); `INDICE.md` citava artefatti assenti (difetto di processo già corretto in D10 del Consolidato) |

Root cause dimostrata del FAIL di fase 4 (`Testi attivi — 0/5`): lo strumento
leggeva il campo piatto `screen_text` inesistente nel modello 3.7.5; il Consolidato
(D1/D3) legge `elementi` (migrazione) e lo specchio `screen_texts` con filtri
ruolo/attivo. **La correzione è già presente nel codice di HEAD** e coperta da
`tests/kora_studio/test_rc53_consolidato.py` — la reverifica è obbligatoria sul Mac
in FASE C (protocollo 21 verifiche) e non è stata eseguita qui.

Nota: il set `KORA_EVIDENZE_REALI_3.7.5.3.zip` **non contiene** lo JUnit della
suite regressione del 27/12 ⇒ i 70 esiti negativi del 27/12 non sono leggibili
qui (§1, §3).

---

## 3. Classificazione dei 70 esiti negativi (27/12, collaudo reale)

Ciò che questa sessione misura sul layout estratto è: alla prima estrazione con
A01–A06 già applicate, **5 FAIL dichiarati (0 ERROR)** — 2 test v28 (logo del
PO non distribuito) + 3 pre-esistenti/fluttuazioni — ridotti a **4 FAIL** dopo
lo skip motivato dell'asset PO assente. I negativi iniziali *prima* del
consolidamento non sono misurati in questa sessione (BACKUP-INTERNO assente).

**Metodo e limite.** Il dettaglio per-test del 27/12 non è disponibile in questa
sessione (§1). La classificazione qui sotto è una **ricostruzione per classi
dimostrate**: ciascuna classe è riproducibile nel sandbox sullo *stesso
contenuto* del tar distribuito in collaudo (`app/` + installer in radice), e
nulla in essa dipende da interpretazioni del 27/12. Dove la riproduzione non
coincide con il 27/12 (per es. sul Mac tessus ed `ffprobe` sono presenti), il
divario è dichiarato, non nascosto.

| # | Classe (mandato) | Esempi di test (riprodotti) | Causa primaria dimostrata | Correzione | Stato |
|---|---|---|---|---|---|
| 1 | Working directory relativa / percorsi CWD | `test_materiali_import`, `test_reel_import`, `test_reel_protocol_v2`, `test_v373_cache_revisione`, `test_v374_mixer`, `test_v374_revisioni_cestino`, `test_v374_voce_diretta`, `test_qc_logo_payoff` | `Path("docs/…")` e `Path("kora_studio/…")` relativi al CWD, non alla radice | join via `RADICE_TEST = Path(__file__).resolve().parents[2]` | **RISOLTO** (verificato) |
| 2 | Confezionamento / fixture nel pacchetto | `test_qc_logo_payoff` (6), `test_brand_and_vault` (3), `test_pipeline_and_api`, `test_upgrade_2_acceptance::test_scenario_12…`, `test_providers_and_cost::test_elevenlabs_reason_preservation…`, `test_v28_cinematic_intelligence` (2) | il tar escludeva `docs/*.json` reali (fixture) e `assets/` (dati del PO, **correttamente non distribuiti**) | fixture copiate in `app/docs/`; per gli asset: **skip motivati** (`_precondizioni.ASSETS_MANCANTI`) — mai PASS senza prova, mai fallimento fuorviante; nel pacchetto estratto i 2 test v28 e i 16 analoghi saltano con motivo | **RISOLTO** (skip dichiarati, 0 PASS dichiarati) |
| 3 | Frontend sorgenti↔bundle | `test_moduloA_v22` (`frontend/out` vs `frontend/src`) | `frontend/src` escluso dal tar ⇒ confronto sorgente↔bundle impossibile in pacchetto | esclusione rimossa; la suite legge `frontend/src` anche in layout pacchetto; bundle riprodotto (`npm ci && npm run build`, exit 0): identico salvo **build-id** | **RISOLTO** (verificato) |
| 4 | Spazio disco misurato sul volume sbagliato | `collaudo_mac_intel_rc52.sh`, `collaudo_definitivo_3753.sh` | `df -k "$HOME"`/`"$VOLUME"` misurano la partizione principale | misura sul fs di **destinazione** (`SPAZIO_DEST`/`COLLAUDO_BASE`); PASS rinominato «Spazio disco (destinazione collaudo)» | **RISOLTO** (`bash -n` OK) |
| 5 | Bash 3.2 · `set -u` · array vuoti | `aggiorna_kora_3.7.5.3.sh` (righe 265, 267, 1149) | `"${arr[@]}"` su array non impostato ⇒ `unbound variable` | idiom `${arr[@]+"${arr[@]}"}` | **RISOLTO** (`bash -n` OK; esecuzione su bash 3.2 reale **NOT_VERIFIED**) |
| 6 | Installer/diagnostica (contesto di build) | `test_c01_mandato_correttivo` (4+), `test_rc3_mac`, `test_rc4_installer_strumenti`, `test_rc51_percorsi::test_percorsi_riconosce_il_repository`, `test_rc5_preservati` | test assumono il contesto **repository** (installer a `RADICE`); nel layout pacchetto l'installer è alla radice del pacchetto, non in `app/` | **skip di modulo/testo motivati**; `test_moduloA_v22` riceve fallback a `RADICE.parent`; `test_rc51` skipif `.git` assente; `test_rc52_bash32::test_script_del_pacchetto_puliti` esamina **entrambi** i layout (assert immutati, somma dei file) | **RISOLTO** (skip dichiarati) |
| 7 | Repository-only | `test_rc52_bash32::test_script_del_pacchetto_puliti` | conteggio file sul solo `app/` (18 < 20) | vedi classe 6 | **RISOLTO** (verificato PASS in repo e in estratto) |
| 8 | Dipendenze / ambiente (ffprobe assente qui) | `test_providers_and_cost::test_provider_manager_registry_and_zero_spend_selection`, `test_v28_cinematic_intelligence::test_preview_manifest_has_all_card_elements_and_cache`, `test_pipeline_and_api::test_api_endpoints_and_full_e2e_reel_production` | `find_ffprobe() == None` nel sandbox | **skip motivati** (`FFPROBE_ASSENTE`) / `interprete_conforme()` per `test_la_fase_0_dichiara_ambiente_e_avvisi`; sulla Mac conforme tornano a eseguire | **RISOLTO** (skip dichiarati) |
| 9 | Pre-esistenti (non regressioni) | `test_v3742_tipografia_manuale` ×2 (scrim 3.7.4.1), `test_ai_engine_v27::test_qc_counts_exact_frames_and_never_estimates` (PyAV/`nb_read_frames`), `test_rc3_mac::test_mac01_livello_b_harness_con_fixture`, `test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare` (**fluttuazione già documentata in fase0**: passa in isolamento, fallisce in alcune suite intere) | difetti pre-esistenti noti (3.7.4.1/PyAV) e fluttuazione d'ordine | **non corretti** — nessuna asserzione alterata; la fluttuazione è stata riverificata (passa 3/3 in isolamento; FAIL in un run completo su estratto) | **PRE-ESISTENTI** (invariati) |
| 10 | Incompatibilità rete/servizi esterni | — | nessun test della suite chiama la rete in 3.7.5.3 | — | **NESSUN CASO** |
| 11 | Regressioni introdotte dal consolidamento | — | diff di FAILED identico alla baseline per identità | §7 | **0 REGRESSIONI** |

**Totale.** Le classi 1–8 spiegano i negativi riprodotti nel layout pacchetto
(5 FAIL alla prima estrazione verificata → 4 dopo lo skip motivato asset-PO;
0 ERROR). I 70 esiti del
27/12 appartengono presumibilmente alle stesse classi (l'installer atteso dal mandato, il
contesto di build, i percorsi CWD, i fixture e gli asset non distribuibili);
l'associazione per-test **non è dimostrabile qui**, e la ripartizione
FAILED vs ERROR **non è verificabile qui**
(§1). Nessun esito del 27/12 è stato dichiarato «passato» senza prova.

---

## 4. Correzioni applicate (A01–A08)

| Item | Azione | File |
|---|---|---|
| **A01** fixture | `docs/KORA_Teaser_01_Il_Vento_v2{,_FOTO}.json`, `docs/esempio_reel_scuola_vela.json` copiate in `app/docs/`; percorsi CWD-relativi → join `RADICE_TEST` | `tools/collaudo_3753/costruisci_pacchetto_3753.sh` + 8 file di test |
| **A02** Bash 3.2 | empty-array `${arr[@]+"${arr[@]}"}` (righe 265/267/1149) | `aggiorna_kora_3.7.5.3.sh` |
| **A03** installer/diagnostica | nessuna modifica comportamentale: i FIX del Consolidato (D1–D10: testi attivi, macrofasi NOT_TESTED, avvisi rollback classificati, rete `sandbox-exec`, preferenza `.venv`) **restano**; qui si consolida solo la robustezza shell/misure | — (ispezione statica; §8) |
| **A04** frontend | `frontend/src` riammesso nel tar; `npm ci && npm run build` exit 0; contenuto identico al committato **salvo build-id**; il bundle rigenerato **non è stato committato** (contratti di hash soltanto; vedi §5 nota) | `costruisci_pacchetto_3753.sh` |
| **A05** spazio disco | misura sul fs di destinazione; `mkdir -p` prima della misura; PASS rinominato | `collaudo_mac_intel_rc52.sh`, `collaudo_definitivo_3753.sh` |
| **A06** separazione layout | `tests/kora_studio/_precondizioni.py` (`ASSETS_MANCANTI`, `FFPROBE_ASSENTE`, `interprete_conforme()`); skip di modulo motivati dove la copertura richiede il contesto repository; skipif con motivo dove basta; `test_rc52_bash32` verifica entrambi i layout; **zero asserzioni modificate** | `tests/kora_studio/*` |
| **A07** importatore JSON `kora-reel/2` | nessun difetto riproducibile ⇒ **nessuna modifica**; copertura da `test_reel_import`/`test_reel_protocol_v2`/`test_materiali_import` (PASS) | — |
| **A08** motore | nessun difetto riproducibile ⇒ **nessuna modifica**; lo scrim v3742 è pre-esistente (classe 9) e va diagnosticato sul Mac Intel, non alterato qui | — |

Nota A04: il bundle committato resta il bundle consegnato nel Consolidato
(stesso contenuto, hash build-id incluso). Il rigenerato differiva
**solo** in `build-id` (`I0UV-xbprmcXHV_4gN4TO` → `19R8HpcSRrmpNOio7Ocu-`):
nei chunk (contenuti) non erano cambiati byte. Riconsegnare hash nuovi senza
neccessità è rumore, non correzione; FASE B decide sul bundle ricostruito da
zero.

---

## 5. Verifiche eseguite

| Verifica | Esito |
|---|---|
| `bash -n` su `aggiorna_kora_3.7.5.3.sh`, `collaudo_mac_intel_rc52.sh`, `collaudo_definitivo_3753.sh`, `costruisci_pacchetto_3753.sh` | **OK tutti** |
| Suite `tests/kora_studio` nel repository — baseline `2bd8dbc` (conff. `04_CONFRONTO_REGRESSIONI_C09_3.7.5.3.md`) | 1105 PASS · 7 FAIL · 33 SKIP |
| Suite nel repository — dopo le correzioni | **1132 PASS · 5 FAIL · 8 SKIP** (`/tmp/suite_repo_faseA.txt`); FAIL: `test_ai_engine_v27`, `test_rc3_mac::test_mac01…`, `test_v3742_tipografia_manuale` ×2 (tutti presenti alla baseline) + `test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare` (**fluttuazione fase0**: passa 3/3 in isolamento, FAIL nelle due suite intere del 28/12 — repo ed estratto) |
| Suite del pacchetto estratto — 1a esecuzione completa con A01–A06 (28/12) | 1082 PASS · 5 FAIL · 33 SKIP · 0 ERROR (`/tmp/suite_pkg_sim2.txt`) |
| Suite del pacchetto estratto — dopo decorazione v28 (28/12) | **1081 PASS · 4 FAIL · 35 SKIP · 0 ERROR** (`/tmp/suite_pkg_sim3.txt`; `4 failed, 1081 passed, 35 skipped`; FAIL: v3742 ×2, `test_ai_engine_v27`, e `test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare` — fluttuazione documentata; passa 3/3 in isolamento) |
| `npm ci && npm run build` (Node 22.22.3) | **exit 0**; `out/` identico salvo build-id; non committato (§4 A04) |
| `pytest --collect-only` sui file modificati | nessun errore di raccolta; `compileall tests/kora_studio` OK |
| `/tmp/buildA` (prova intermedia, NON la consegna) | 4 529 753 byte · SHA-256 `3781276ba0d467932274faf5ec948caf89a4a56a0cb82e187c7296a16771682a` |
| Richieste ffprobe-dipendenti (`test_provider_manager_registry…`, `test_preview_manifest…`, `test_api_endpoints…`) | SKIP dichiarati nel sandbox; sulla Mac Intel tornano a girare |
| Evidenze 26/12 aperte e verificate | sì (§2); lo ZIP resta in `google_drive/`; il MP4 reale **non è stato estratto nel repository** |

## 6. Baseline ↔ consolidata (stesso ambiente Linux)

Confronto per identità dei FAILED (repository):

| Test | Baseline (C09/2bd8dbc) | Consolidata |
|---|---|---|
| `test_v3742_tipografia_manuale::test_anteprima_manuale_su_fondo_chiaro_senza_velo` | FAIL | FAIL (invariato) |
| `test_v3742_tipografia_manuale::test_l_anteprima_e_il_render_decidono_la_stessa_cosa` | FAIL | FAIL (invariato) |
| `test_ai_engine_v27::test_qc_counts_exact_frames_and_never_estimates` | FAIL | FAIL (invariato) |
| `test_rc3_mac::test_mac01_livello_b_harness_con_fixture` | FAIL | FAIL (invariato) |
| `test_pipeline_and_api::test_api_endpoints_and_full_e2e_reel_production` | FAIL (ffprobe) | **SKIP** (ffprobe assente — dichiarato) |
| `test_providers_and_cost::test_provider_manager_registry_and_zero_spend_selection` | FAIL (ffprobe) | **SKIP** (ffprobe assente — dichiarato) |
| `test_v28_cinematic_intelligence::test_preview_manifest_has_all_card_elements_and_cache` | FAIL (ffprobe) | **SKIP** (ffprobe assente — dichiarato) |
| `test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare` | PASS (baseline repository) · instabile in fase0 | FAIL nelle suite intere del 28/12 (fluttuazione nota); 3/3 in isolamento — **nessuna asserzione alterata** |
| `test_v28_cinematic_intelligence::test_single_scene_revision_keeps_other_scenes` · `…test_preview_api_flow_and_vision_endpoints` (solo pacchetto) | FAIL (logo assente in tar) | **SKIP** (asset di PO non distribuiti — dichiarato) |

Regressioni **deterministiche** (PASS→FAIL): **nessuna**. Unica PASS→FAIL del 28/12: la fluttuazione fase0 `test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare` (presente in entrambe le suite intere del 28/12; 3/3 in isolamento; documentata in `fase0`). Non è alterata alcuna asserzione e non è stato introdotto nessun test che la solleciti; un effetto d'ordine indotto dagli skip dichiarati non è escludibile con certezza e va osservato in FASE B/C.

## 7. Limiti e non-verifiche (dichiarati)

1. **Per-test del 27/12**: non leggibile qui (§1); la classificazione è per
   classi dimostrate in riproduzione sul layout pacchetto; la ripartizione
   FAILED/ERROR esatta va confermata con le evidenze BACKUP-INTERNO o con FASE C.
2. **Bash 3.2 reale** non disponibile: `bash -n` + idiom; conferma solo dal
   collaudo Mac Intel.
3. **macOS Intel**: nessuna prova eseguita qui (né tessus 8.0.1, né Mach-O, né
   API dei volumi esposta dal sandbox).
4. **Firma istituzionale** non misurata qui: nessuna rigenerazione eseguita;
   l'evidenza più vicina è il 26/12 nel **progetto originale** (rho 0.8403 nel
   mix) — nel duplicato **non** è stata misurata.
5. Questo rapporto **non** è un'accettazione: exit code 0 ≠ accettazione.
6. `test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare`:
   fluttuazione d'ordine nota da fase0; FAIL nelle due suite intere del 28/12
   (repo ed estratto); 3/3 in isolamento; da osservare in FASE B/C; asserzione
   non alterata.
7. `ffmpeg` del sandbox è `imageio-ffmpeg`, non tessus 8.0.1.
8. Il pacchetto `/tmp/buildA` è **intermedio**: la consegna finale è prodotta
   in FASE D dal commit consolidato, e dichiara manifest/SHA256 aggiornati.
9. `google_drive/KORA_EVIDENZE_REALI_3.7.5.3.zip` non è materializzato nel
   repository (18,6 MB); le prove citate in §2 derivano dalla sua lettura
   temporanea in `/tmp` e sono riproducibili dallo ZIP.

---

## 8. Stato FASE A e prerequisiti per FASE B

FASE A: consolidamento sorgenti **completato e verificato nel limite del
sandbox** (le lezioni del 26/12 — testi nello storyboard, grafo del render,
macrofasi NOT_TESTED — sono **già** nel codice di HEAD e non sono state
alterate; la reverifica è FASE C sul Mac).

Prerequisiti per FASE B (clean build riproducibile):

1. committare questo consolidamento (branch `arena/36db4987-openmontage`);
2. costruire da zero dal commit consolidato (`git archive`): venv da zero,
   `npm ci`, build frontend, `import kora_studio`, suite completa, health API;
3. dichiarare la parte non riproducibile qui (macOS Intel);
4. FASE C: protocollo mirato + **21 verifiche** end-to-end **sul Mac Intel** con
   il PO (render reale da `prj_0614530f2c`, firma nel duplicato, testi attivi
   attesi 5/5, analisi stadi, QC, rollback, rete-chiusa, ecc.);
5. FASE D: unico zip `KORA_Studio_3.7.5.3_macOS_Intel_Stable_Candidate.zip` +
   rapporto di consegna sul Drive ufficiale.

**Nessun pacchetto intermedio viene consegnato.** La promozione richiede
collaudo Mac Intel superato e dichiarazione del PO.
