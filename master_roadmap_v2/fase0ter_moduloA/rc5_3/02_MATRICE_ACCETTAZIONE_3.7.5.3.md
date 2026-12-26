# Matrice di accettazione — 3.7.5.3 (Consolidated RC)

- **protocollo**: kora-matrice-accettazione/1
- **data**: 2026-12-26
- **convenzione**:
  - `PASS (reale)` — misurato sulla sessione Mac Intel `KORA_COLLAUDO_20261226T213106Z_9af926`;
  - `PASS (fixture)` — provato su fixture in questo ambiente di sviluppo (non è una prova sul Mac Intel);
  - `NOT_TESTED` — non provato; **non** equivale a PASS;
  - `FIX→retest` — difetto corretto, **richiede** riesecuzione sul Mac Intel.
- **regola di promozione (nessuna eccezione)**: promozione in produzione solo con
  ordine scritto del Product Owner **dopo** un collaudo Mac Intel superato
  (macrofasi 1–7 con esiti PASS, o PASS esplicitamente accettati e avvisi classificati),
  **e** firma istituzionale verificata nel mix del duplicato **per ascolto del PO**.

| # | requisito | evidenza sessione reale | Consolidamento RC | stato per l'accettazione |
|---|---|---|---|---|
| 1 | Copia isolata autonoma (HOME, porta, DB, proxy) | PASS (11 voci, 1.1 GB, 8022) | invariato + contabilità NOT_TESTED | **PASS (reale)**, da confermare alla corsa |
| 2 | Installazione operativa 3.7.5.2 non toccata (sigillo albero iniziale/finale) | PASS (inizio/fine; 6153 file manifestati a fine corsa) | invariato; Fase 7 registra `processo.json` (pid/exit) | **PASS (reale)** |
| 3 | Baseline VERSIONE = 3.7.5.2 | PASS | invariato | **PASS (reale)** |
| 4 | Firma istituzionale intatta (SHA `d7d6ebae…52b2`) prima e dopo | PASS | firma verificata **per impronta su kora_data/brand** (mai per nome) | **PASS (reale)** |
| 5 | 39 backup preesistenti nella HOME vera intatti | PASS (censiti, non toccati) | invariato | **PASS (reale)** |
| 6 | DB originale `bf61d52a…` intatto | PASS | invariato | **PASS (reale)** |
| 7 | Copia rende il Reel (625/625, 25 fps, 1080×1920, 25 s) | PASS (job `job_3e884e49fd`) | stesso contratto; interprete del render risolto per import di PyAV con NOT_TESTED esplicito se assente | **PASS (reale) → retest** su Consolidato |
| 8 | Testi attivi 5 (A-RC51-09) | **FAIL** (`0 scene con testo`) | strumento conta ciò che il renderer disegna (elementi/specchio filtrato) | **FIX→retest** |
| 9 | Logo finale previsto | PASS | invariato | PASS (reale) |
| 10 | QC 19 voci; manifest export; revisioni 28→2 | PASS | invariato | PASS (reale) → retest |
| 11 | Graf del render (A-RC51-13) | PASS (`render_graph.json`) | richiesto come manufatto ufficiale; `render_state.json` non più atteso | PASS (reale) → retest |
| 12 | Eseguibili ffmpeg/ffprobe tracciati (A-RC51-12) | WARN (strumento cercava file non prodotti) | letti da `render_graph.json` (sha256/versione) | **FIX→retest** |
| 13 | Suite di release sulla copia (macrofase 3) | **NOT_TESTED** (mai prodotta) | JUnit conservato (`junit_macrofase3.xml`); se pytest assente → NOT_TESTED | **NOT_TESTED → retest** |
| 14 | Export del pacchetto Reel dalla copia (Fase 5c) | **NOT_TESTED** (`revisions.json`/`export_bundle.json` assenti dal set consegnato) | l'indice ora registra **mancanti** ⇒ FAIL di consegna (mai più indice silenzioso) | **NOT_TESTED → retest** |
| 15 | Firma nel mix del **duplicato** | non misurata (mix del progetto originale); diagnostica `firma_diagnostica.json` → correlazione 0.84 nel sorgente | la macrofase 7 preferisce il mix del duplicato; fallback sul sorgente ⇒ WARN esplicito | **NOT_TESTED → retest** |
| 16 | Payoff finale previsto (A-RC51-17) | NOT_TESTED (assente nelle preferenze) | invariato (non dimostrabile) | **NOT_TESTED** (ordine PO richiesto per confermarlo) |
| 17 | Rete di fatto chiusa | NOT_TESTED (proxy non sono prova) | sonde `sandbox-exec` prima dell'installazione sulla copia (`Fase 2b`); `--rete-json` consumato dalla macrofase 4 | **FIX→retest** |
| 18 | Rollback verificato nell'ambiente isolato (Fase 6) | PASS con exit 2 «PASS con 5 avvisi», **non classificati** | avvisi acquisiti e classificati (atteso/informativo vs da verificare); PASS solo se tutti attesi e zero righe FAIL | **FIX→retest** |
| 19 | Duplicazione del progetto — creativi | creativi copiati **a mano** dall'operatore | copia automatica e verificata hash (`creativi_copiati` in `riderivazione_riferimenti.json`) | **PASS (fixture) → retest** |
| 20 | Duplicazione — `preview/` non derivato | non gestito | `preview/subtitles/…` ricollocato come **creativo**; `subtitles/` resta derivato (rimosso) ma i **creativi referenziati** si materializzano con verifica | **PASS (fixture) → retest** |
| 21 | `preview/…` scartati in blocco alla duplicazione | latente | stessa correzione del punto 20 | **PASS (fixture) → retest** |
| 22 | Mac Intel reale con questo pacchetto | non eseguito | ——— | **NOT_TESTED** (obbligatorio) |
| 23 | Baseline non promossa | rispettata | rispettata | invariato |
| 24 | Migrazione del progetto operativo | non eseguita; approvazione richiesta solo con ordine scritto | invariato (dry-run sì, `--migra --approva` mai implicito) | **PO order required** |
| 25 | PASS audiovisivo del deposito | mai dichiarato | mai dichiarato (lo dichiara solo il PO) | **PO required** |

## Lettura unica della matrice

- **Dimostrati/corretti nel codice** (punti 8, 11, 12, 15, 17, 18, 19, 20, 21): il
  consolidato contiene le correzioni; le prove di unità/fixture sono verdi
  (10 + 2 + 133 RC, suite complessiva 1099/7-preesistenti).
- **Non valutabili dalla sessione reale** (punti 13, 14, 16, 17, 22): richiedono
  il **nuovo collaudo Mac Intel** con questo pacchetto e, per il payoff, una
  decisione scritta sul testo.
- **Decisioni del Product Owner** (punti 16, 24, 25): nessun ordine scritto =
  nessun passo aggiuntivo.
