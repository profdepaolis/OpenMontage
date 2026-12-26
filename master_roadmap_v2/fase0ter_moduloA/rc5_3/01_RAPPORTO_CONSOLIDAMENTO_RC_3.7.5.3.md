# Rapporto di consolidamento — RC 3.7.5.3 (Consolidated Release Candidate)

- **protocollo**: kora-consolidamento-rc/1
- **data**: 2026-12-26 (UTC)
- **ramo**: `arena/36db4987-openmontage`, commit di partenza `968183f`
- **sorgente primaria**: evidenze reali della sessione Mac Intel
  `KORA_COLLAUDO_20261226T213106Z_9af926` (copia:
  `consegna_3.7.5.3/evidenze_collaudo_20261226T213106Z_9af926/`, non ancora
  committate; lo ZIP di evidenze è su Drive, sha `19c4d772…`)
- **scopo del documento**: dichiarare che cosa è stato osservato sul Mac Intel,
  che cosa è stato corretto e con quale prova, e che cosa resta NOT_TESTED.
  Nessun PASS audiovisivo è dichiarato qui; l'installazione operativa non è stata
  toccata; la firma istituzionale non è stata toccata.

## 1. Ambiente della sessione reale

| voce | valore (rilevato dalle evidenze) |
|---|---|
| Macchina | Mac Intel x86_64, Bash 3.2 |
| Ambiente atteso | Python 3.12.10 (python.org), FFmpeg/FFprobe 8.0.1 |
| Pacchetto collaudato | `KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate.zip` · 4 313 893 byte · SHA-256 `abb81ddd…` (verificato al rientro, manifest `1130` righe · `SHA256SUMS` `1129/1129` · commit `fe57edd`) |
| Sessione | `/Users/rapace/KORA_ACCETTAZIONE_REALE/KORA_COLLAUDO_20261226T213106Z_9af926` |
| Installazione operativa | `/Users/rapace/Documents/Kora Studio Light` · VERSIONE **3.7.5.2** (baseline) |
| Database originale | `kora_studio.db` · `bf61d52ac5333688…` (verificato intatto a fine sessione) |
| Copia isolata | 1.1 GB · HOME dedicata · **porta dedicata 8022** registrata in `PORTA.txt` della sessione |
| Sigillo dell'installazione operativa | `ORIGINE_SHA256_TREE.txt` (iniziale) → `ORIGINE_SHA256_TREE_FINALE.txt` (finale) — confrontati a fine corsa: identici |
| Backup preesistenti in HOME vera | 39, **non toccati** |
| Backup di sessione | `KORA_backup_3.7.5.3_20261226-223213` |

## 2. Esito per fase (secondo le evidenze, senza interpretazione)

| fase | rapporto | esito | note |
|---|---|---|---|
| 0–1b | — | PASS¹ | sessione creata, pacchetto integro (manifest+SHA256SUMS ok) |
| 1c | `macrofase_1.json` | **PASS 11/11** | copia creata (1.1G), rilocalizzazione.json con **0 residui**, credenziali assenti, asset brand/vault copiati, DB riallocato, 39 backup preesistenti censiti e non toccati, porta dedicata 8022 libera |
| 2 | `macrofase_2.json` | **FAIL** (exit 1 dell'installer; backup sessione registrato) | causa specifica **non ricostruibile** dalle evidenze: il log `macro2_applica.log` non è tra i file. Al collaudo consolidato è stato aggiunto il dettaglio (vedi §5 D2) |
| 3 | _assente_ | **NOT_TESTED** | nessuna `macrofase_3.json`; `INDICE.md` non la elenca; log non presente |
| 4 | `macrofase_4.json` → `render_reale.json` | **FAIL** (exit 1) | 22 PASS · **1 FAIL** · 4 WARN · 2 NOT_TESTED |
| 5b / 7 | `macrofase_7.json` → `analisi_stadi.json` | **PASS non conclusivo** | 3 PASS su macrofase; dentro `analisi_stadi.json`: 15 PASS · **3 NOT_TESTED** (testi storyboard: 0 misurati; payoff: assente nelle preferenze; firma nel progetto). Il mix misurato era il **progetto originale**, non il duplicato |
| 5c | `INDICE.md` cita `revisions.json` + `export_bundle.json` | **NOT_TESTED** | i due file **non sono presenti** nel set di evidenze consegnato; l'export non è valutabile dalle evidenze. L'indice pubblicato in sessione elenca anche file assenti (difetto di processo: l'indice andrebbe scritto solo su artefatti esistenti) |
| 6 | `macrofase_5.json` | **PASS con avvisi** | exit 2 dell'installer = «PASS con 5 avvisi»; gli avvisi **non erano classificati** nel rapporto |
| 6b | `macrofase_6.json` | **PASS 4/4** | DB originale intatto · manifest delle evidenze 6153 file · indice ok · sessione verificabile |
| 7 | `INDICE.md` | PASS | generato |

¹ Fase 0/1/1b non produce un `macrofase_*.json` per disegno; è stata eseguita
(nessun'interruzione registrata nei file di Fase 1–7).

**Render reale (Fase 4), valori misurati** — `render_reale.json`:
625/625 fotogrammi · 25.0 fps · 24.96 s · 1080×1920 · audio 25.0 s aac ·
duplice identità `prj_4feebe32da` ← `prj_0614530f2c` · job `job_3e884e49fd` ·
100.1 s · PyAV 19.1.0 · Logo `LOGO KORA.PNG` `50053c1d…` · revisioni: originale 28 /
duplicato 2 · QC 19 voci · manifest export coerente · nessuna credenziale
nell'ambiente del render → **PASS tecnico**; l'approvazione audiovisiva è
**esclusivamente del Product Owner**.

**FAIL della Fase 4 (l'unico)**: `Testi attivi — 0 scene con testo, attese 5`.
Causa radice dimostrata: lo strumento contava un campo piatto `screen_text`
inesistente nel modello 3.7.5; le scene portano gli elementi nella migrazione
(`elementi`) con specchio `screen_texts`. Vedi §4.

**Diagnostica firma (`firma_diagnostica.json`)**: asset `d7d6ebae…52b2` ·
2.586 s · correlazione `0.8403` nel mix (finestra 20.15 s) → l'asset istituzionale
è **intatto e riconoscibile nel mix del progetto originale**. Non valutato sul
duplicato (il mix usato era quello originale).

## 3. Cosa resta NOT_TESTED dopo la sessione reale (prima del consolidamento)

1. Macrofase 3 (suite di release sulla copia) — mai eseguita.
2. Causa specifica del FAIL dell'installer in macrofase 2 — non ricostruibile
   dalle evidenze.
3. Rete di fatto chiusa — i proxy `127.0.0.1:9` non sono una prova; sonde
   `sandbox-exec` non richieste o non sufficienti.
4. Testi attivi nelle evidenze indipendenti (analisi stadi): 0 misurati.
5. Payoff finale conservato — assente nelle preferenze (non dimostrabile).
6. Firma nel mix del **duplicato** — non misurata.
7. Avvisi del rollback (5) — non classificati come attesi/da verificare.
8. Export del pacchetto Reel dalla copia — `revisions.json` e `export_bundle.json`
   citati in `INDICE.md` **assenti** dal set di evidenze; esito non valutabile.
8. Rollback non riletto sulla copia con dettaglio voci (vedi §5 D10).

## 4. Difetti dimostrati → correzioni applicate → prove

| n | difetto (osservato) | causa radice (dimostrata) | correzione | prova |
|---|---|---|---|---|
| D1 | Fase 4: `Testi attivi — 0/5` | lo strumento leggeva il campo piatto `screen_text` (schema RC5.2) | `collaudo_render_reale_3753._testi_per_scena` legge `elementi` (migrazione) e `screen_texts` (specchio, con filtri ruolo/attivo) e campi legacy solo in lettura | `tests/kora_studio/test_rc53_consolidato.py` (10 prove) |
| D2 | Fase 3 assente; causa del FAIL dell'installer persa | le righe FAIL del log non erano acquisite nel rapporto | macrofase 2 incolla le righe FAIL/`Esito` del log in `macrofase_2.json`; macrofase 3 conserva lo JUnit e dichiara se assente | `bash -n` sullo script; comportamento verificabile alla prima run reale (il dettaglio non è ricostruibile ora: il log non c'è) |
| D3 | `analisi_stadi`: conta 0 testi | stessa classe di errore nel tool indipendente | identico intervento in `analisi_stadi_3753._testi_scena`/`_conta_testi` | `test_rc53_consolidato.py` |
| D4 | `Grafo del render — render_state.json non presente` | `render_state.json` **non è prodotto dal motore**; il manufatto reale è `render_graph.json` | lo strumento accetta solo `render_graph.json` come grafo (mancante ⇒ WARN/FAIL, mai PASS) e se ne avvale anche per i binari e i byte | `test_trova_grafo_accetta_solo_il_grafo_reale` |
| D5 | `Manifest eseguibili — non trovato` | si cercavano file mai scritti (`render_manifest.json`, `manifest_core.json` in percorsi non verificati) | precedenza a `render_graph.json` (voce `eseguibili` con sha256/versione), poi i nomi storici solo in lettura | `test_manifest_eseguibili_legge_render_graph` |
| D6 | `Firma vocale istituzionale — SHA_ISTITUZIONALE non dichiarato` | (a) l'import era indistinguibile dal "non dichiarato" (dettaglio non acquisito); (b) la ricerca dell'asset avveniva **nella cartella progetto**, dove non vive | import con motivo registrato; ricerca per **SHA-256** in `kora_data/brand/**` e `kora_data/**` (mai per nome, mai rigenerata) | `test_trova_firma_per_impronta`; sintaxe validata |
| D7 | Duplicazione: i creativi del piano puntavano a `subtitles/…` del sorgente; `subtitles/` è un derivato e NON si copia ⇒ `non_verificabili`; l'operatore del Mac ha dovuto copiarne a mano (`preview/subtitles/`) | la duplicazione invalidava i derivati ma non materializzava i **creativi realmente referenziati** | `director.duplica_progetto` copia i creativi verificati byte per byte (`creativi_copiati`, SHA-256 in `riderivazione_riferimenti.json`) **e** riclassifica `preview/…` come creativo (non derivato); gemello ricostruito anche da `subtitles/` del sorgente con verifica di hash; su qualsiasi mancata verifica ⇒ `RuntimeError` esplicito (mai un riferimento pendente) | `tests/kora_studio/test_rc53_duplicazione_creativi.py` (2 prove) |
| D8 | Gate Finder/resolver: `KORA_COLLAUDO_PYTHON` precedeva la `.venv` dell'installazione | un `python3` di sistema (senza PyAV) veniva scelto prima dell'interprete dell'app | ordine: `radice/.venv` → `cartella/.venv` → `sessione/venv` → `KORA_COLLAUDO_PYTHON` → interprete corrente → `python3` | `test_candidati_preferiscono_la_venv_dell_installazione` |
| D9 | Sessione di collaudo con base evidenze in `/tmp` (sparita al riavvio) | `TMPDIR` non persistente | base di default persistente `$HOME/KORA_COLLAUDO` (saltabile con `--base`/`KORA_COLLAUDO_BASE`) | `test_sessione_base_default_persistente` |
| D10 | Macrofasi mai raggiunte sparivano dai rapporti; macrofase 7 PASS nonostante 3 NOT_TESTED; la firma veniva misurata sul progetto **originale**; avvisi del rollback non classificati; rete non sondata; `INDICE.md` elenca artefatti assenti | contabilità monca del collaudo | `macrofase_N.json` **NOT_TESTED** per le fasi non raggiunte · `processo.json` con pid/exit/fasi · macrofase 7: NOT_TESTED dichiarati e mix **preferito al duplicato** (fallback sul sorgente ⇒ WARN esplicito) · macrofase 5: avvisi acquisiti e classificati (`atteso`/`da verificare`), PASS solo se tutti classificati e **zero** righe FAIL nel log · Fase 2b: `rete_chiusa_3753.py --sonde` (sandbox-exec, solo macOS) prima dell'installazione sulla copia · Fase 7: l'indice segnala i rapporti mancanti invece di tacerli | sessione su fixture locale; `python3 -c ast/bash -n` su tutte le shell; funzione di classificazione esercitata su log sintetico; indici con artefatti mancanti segnalati |

Le voci **PASS tecnico/tecniche** misurate dal collaudo (625/625, 25 fps, 1.080×1.920,
identità duplicato, revisioni 28→2, QC 19, export coerente, nessuna credenziale
in ambiente) **non sono state ri-dichiarate**: servono le nuove evidenze Mac
Intel con questo pacchetto.

## 5. Cosa è stato verificato fuori dal Mac (Linux, fixture)

- Unità: `.venv` (Python 3.11.2) — 10 prove di `test_rc53_consolidato.py` +
  2 di `test_rc53_duplicazione_creativi.py` → **12/12** verdi.
- Suite completa `tests/kora_studio`: **1099 passati · 7 falliti · 33 saltati**;
  i **7 fallimenti sono preesistenti** (stesse identiche 7 su `HEAD` prima delle
  modifiche, verificato con `git stash`) — nessuna regressione introdotta.
- Strumenti esercitati su fixture: `sessione_collaudo_3753.py --crea`,
  `ambiente_python_3753.py --richiede sqlite3,av`, `rete_chiusa_3753.py`,
  `verifica_pacchetto.py` su ZIP sintetico, classificatore degli avvisi su log
  sintetico (4 avvisi: 3 attesi, 1 da verificare, 1 riga FAIL → **non** PASS).
- Bash 3.2: gate di build (`verifica_bash32_3753.py`) incluso nella costruzione;
  i file modificati passano `bash -n`.
- **Mac Intel reale: non eseguito in questa sessione** — è il motivo per cui
  questo è un *Release Candidate*, non una release.

## 6. Cosa NON è stato fatto (violazioni evitate)

- Nessuna installazione sulla installazione operativa (`KORA_3.7.5.2/8020`).
- Nessuna promozione in produzione; nessun modulo B/C/D; nessuna bonifica SSD.
- Nessuna rigenerazione/spostamento/alterazione della firma istituzionale
  `d7d6ebae…52b2`; nessun PASS audiovisivo dichiarato da questo deposito.
- Nessuna migrazione del progetto operativo: l'approvazione è un ordine scritto
  del Product Owner (il collaudo consolidato esegue solo il dry-run dell'installer,
  mai `--migra --approva`).
- Nessun file eliminato dal disco (la copia isolata e i backup restano dove sono).
