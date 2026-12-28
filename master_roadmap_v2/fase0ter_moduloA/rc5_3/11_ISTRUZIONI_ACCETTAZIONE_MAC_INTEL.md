# M01 — Protocollo UNICO di accettazione Mac Intel — KORA Studio 3.7.5.3 Stable Candidate (2026-12-28)

- **protocollo**: kora-accettazione-macchina/1
- **mandato**: M01 (2026-12-28), disposizione conclusiva §5–§6
- **cosa NON è**: non è la suite di sviluppo; non installa sulla 3.7.5.2
  operativa; non promuove a release; non cancella nulla; non avvia moduli B/C/D;
  non richiede ulteriori diagnosi al PO prima della consegna (che è già avvenuta).
- **cosa è**: l'unico intervento del PO dopo la consegna — l'accettazione
  funzionale della Stable Candidate sul Mac Intel, in una corsa e
  in un unico comando.
- **firma istituzionale**: `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` — **intoccabile**;
  il protocollo la verifica e la **non** sostituisce mai.

> **Stato del pacchetto**: la Stable Candidate è un **candidato**, non una
> release. La release si dichiara solo dopo l'accettazione superata e la
> dichiarazione audiovisiva del Product Owner.

---

## 0. Cosa scaricare

Dalla cartella ufficiale Drive:
`https://drive.google.com/drive/folders/1QUHwbQgf6Drfkpx8EAbzNOTVxFuRycpo`

1. `KORA_Studio_3.7.5.3_macOS_Intel_Stable_Candidate.zip` (pacchetto)
2. `KORA_Studio_3.7.5.3_macOS_Intel_Stable_Candidate.zip.sha256` (checksum SHA-256)
3. `11_ISTRUZIONI_ACCETTAZIONE_MAC_INTEL.md` (questo documento)

**Non** installare altro; **non** scompattare manualmente altrove; **non**
estrarre dentro cartelle che contengono già una KORA operativa.

---

## 1. Ambiente atteso (blocca-braccio del precheck)

| Requisito | Valore |
|---|---|
| Hardware | Mac Intel x86_64 (`uname -m` → `x86_64`) |
| Shell | Bash 3.2 (default macOS) — tutti gli script del pacchetto sono compatibili (verifica automatica del precheck, `verifica_bash32_3753.py`) |
| Python | 3.12.x ufficiale python.org (atteso 3.12.10) — usato per strumenti/collaudo |
| FFmpeg/FFprobe | **8.0.1-tessus** per macOS Intel (Mach-O x86_64); selezionati e verificati dagli strumenti (`risolvi_binari_3753.sh`): prima i binari della `.venv` di installazione, poi PATH, poi percorsi noti; rifiutano build ≠ 8.0.1 |
| Spazio disco | **≥ 10 Gi liberi sul volume BACKUP-INTERNO** (destinazione autorizzata di collaudo, copie, rendering, backup e evidenze) e ≥ 2 Gi sul disco di avvio (download + estrazione) |
| BACKUP-INTERNO | montato su `/Volumes/BACKUP-INTERNO` (o esportato con `KORA_BACKUP_INTERNO=/percorso/volume`); **non è un backup fisicamente indipendente**: è la destinazione autorizzata per questa corsa |
| Rete | **isolata** durante la corsa (`HTTP(S)_PROXY=http://127.0.0.1:9`; `sandbox-exec` per le sonde `rete_chiusa_3753.py`, solo macOS, dichiara NOT_TESTED se non disponibile) |
| Credenziali | **nessuna** richiesta: la corsa azzera nell'ambiente di collaudo i nomi di credenziali (`CARTESIA_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `ELEVENLABS_API_KEY`, `KORA_MASTER_KEY`) e non ne legge i valori; il report dichiara solo nomi e posizioni |
| Processi | nessun processo KORA attivo sulle porte di lavoro (la porta di collaudo è selezionata automaticamente libera) |
| Baseline | installazione 3.7.5.2 operativa **sigillata** dal protocollo (SHA-256 dell'albero) e **riverificata a fine corsa**: mai modificata |

---

## 2. Avvio (una riga oppure doppio click)

Sul Mac Intel, in Terminal, sostituendo il nome file dove indicato:

```bash
set -e
cd "$HOME/Downloads" && \
ZIP="KORA_Studio_3.7.5.3_macOS_Intel_Stable_Candidate.zip" && \
shasum -a 256 -c "$ZIP.sha256" && \
RC_DIR="$HOME/Downloads/KORA_ACCETTAZIONE_$(date +%Y%m%d-%H%M%S)" && mkdir -p "$RC_DIR" && \
unzip -oq "$ZIP" -d "$RC_DIR" && \
bash "$RC_DIR/KORA_Studio_3.7.5.3_macOS_Intel_Stable_Candidate/KORA_Collaudo_3753.command"
```

Oppure: doppio click su `KORA_Collaudo_3753.command` nella radice del
pacchetto estratto.

Se la verifica SHA-256 fallisce, **nulla viene estratto e nulla viene
avviato**: fermarsi, conservare il file, segnalare.

### Cosa fa il comando (e cosa NON fa)

Fa, in ordine: (A) precheck completo; (B) sigillo della baseline 3.7.5.2;
(C) creazione copia autonoma sotto BACKUP-INTERNO con HOME dedicata, porta
dedicata, rete chiusa, riallocazione dei riferimenti e credenziali escluse;
(D) installazione **solo sulla copia** (`--no-avvio`) con backup di sessione;
(E) le 21 verifiche M01 + i controlli Mac Intel (Parte A–C); (F) rollback
isalato; (G) verifica finale della baseline; (H) conservazione integrale
delle evidenze (anche in caso di fallimento); (I) apertura del Reel duplicato
per la dichiarazione audiovisiva del PO.

Non fa: installazioni sulla baseline, promozione, migrazione del progetto
operativo (`prj_0614530f2c` resta intoccato), generazione/sostituzione della
firma, chiamate a provider AI a pagamento, esecuzione dei moduli B/C/D,
cancellazione di alcun file.

---

## 3. Parte A — Precheck (automatico, blocca in caso di non conformità)

| # | Controllo | Atteso |
|---|---|---|
| P1 | Integrità ZIP (`shasum -a 256 -c`) | `OK` sul companion `.sha256` |
| P2 | Architettura `x86_64` | sì |
| P3 | Bash ≥ 3.2, tutti gli script del pacchetto conformi | `verifica_bash32_3753.py`: PASS |
| P4 | Python 3.12.x | versione stampata |
| P5 | FFmpeg/FFprobe 8.0.1 tessus Mach-O x86_64 (`file`/`lipo -archs`) | versione base 8.0.1; hash `ffmpeg` registrato nel rapporto |
| P6 | Spazio BACKUP-INTERNO ≥ 10 Gi (`df` misurata, non dichiarata) | PASS |
| P7 | BACKUP-INTERNO montato e non sovrapposto a cartelle esistenti | PASS |
| P8 | Porta libera selezionata | numero porta stampato |
| P9 | Rete isolabile (`sandbox-exec` presente su macOS) | sonde `rete_chiusa_3753.py --sonde` |
| P10 | Credenziali: esclusione dichiarata; `.env` assente dalla copia | solo nomi dichiarati |
| P11 | Fixture del collaudo presenti nel pacchetto: `docs/KORA_Teaser_01_Il_Vento_v2.json`, `KORA_Teaser_01_Il_Vento_v2_FOTO.json`, `docs/esempio_reel_scuola_vela.json`, fixture `prj_5a32d5e07a_estratto.json`, logo fixture | PASS |
| P12 | Baseline 3.7.5.2 rilevata e sigillabile (`aggiorna_kora_3.7.5.3.sh` presente) | PASS o STOP |

Una qualsiasi voce in FAIL/STOP ferma il protocollo **fail-closed** prima di
toccare la baseline; l'uscita è 3 (prerequisito mancante).

---

## 4. Parte B — Le 21 verifiche end-to-end del mandato M01 (sulla copia)

| # | Verifica | Evidenza prodotta |
|---|---|---|
| V1 | ZIP integro e avviabile; estratto dichiarato non sovrascritto | `evidenze/processo.json` |
| V2 | Copia autonoma dell'installazione (nessun file esistente toccato) | `evidenze/macrofase_1.json` |
| V3 | HOME dedicata + riferimenti (`KORA_DATA_DIR`, `KORA_DB_PATH`) sulla copia | `macrofase_1.json` |
| V4 | Database della copia verificato; originale identificato e **sigillato** | impronta dichiarata in `macrofase_1.json` |
| V5 | Riallocazione dei riferimenti verificata su file, metadati, database | `evidenze/rilocalizzazione.json` |
| V6 | Rete chiusa: proxy di scarto + sonde `sandbox-exec` (se disponibile) | `evidenze/rete_chiusa.json` (NOT_TESTED fuori macOS) |
| V7 | Asset protetti (brand/vault) copiati e presenti | `macrofase_1.json` |
| V8 | Installazione sulla copia (`--no-avvio`): pacchetto applicato | `evidenze/macrofase_2.json` |
| V9 | Backup di sessione creato su BACKUP-INTERNO e registrato | `SHA256SUMS_SESSIONE.txt` |
| V10 | Versione installee = 3.7.5.3 (non 3.7.5.2): `VERSIONE`, codice, collaudo atteso | `collaudo_installazione_3753.py --versione-attesa 3.7.5.3` |
| V11 | Firma istituzionale intatta (asset byte-identico d7d6ebae…52b2) | `collaudo_firma_3753.py` livello A/azione |
| V12 | Importazione JSON del Teaser (`KORA_Teaser_01_Il_Vento_v2_FOTO.json`) con materiali da cartella | `import/` + progetto creato |
| V13 | **Duplicazione nativa** di `prj_0614530f2c`: nuovo **project ID** | `duplicazione.json` |
| V14 | Rendering **reale** sulla copia: 1080×1920 · 25 fps · 625 fotogrammi · 25,0 s | `render_reale.json` |
| V15 | **Job di render** reale con nuovo **job ID**; report, log e manifeste generati | `render_graph.json`, `manifest_core.json` |
| V16 | Uscita: **7 scene · 5 testi attivi** (contratto 3.7.5.3), nuovo **MP4** esportato | `qc_report.json` · MP4 su BACKUP-INTERNO |
| V17 | **Firma istituzionale nel mix del duplicato** (analisi per stadi: correlazione/SNR nella finestra allineata; asset invariato) | `analisi_stadi.json`, `firma_diagnostica.json`; rho indicativo ≥ 0,80 |
| V18 | **QC effettivo** del duplicato (conteggio frame `nb_read_frames` esatto, logo/payoff, sottotitoli) | `qc_report.json` — atteso `detail=nb_read_frames` (tessus) |
| V19 | **Manifest** e **revisioni conservate**; export bundle completo | `manifest*.json`, `export_bundle.json`, `revisions.json` |
| V20 | **Rollback isolato**: ripristino esplicito, DB copia ripristinato, **baseline 3.7.5.2 riverificata** (confronto byte per byte con il sigillo V4), avvisi classificati | `macrofase_5/6.json` |
| V21 | Conservazione evidenze su BACKUP-INTERNO (anche se fallisce): MP4, rapporti, junit, log, SHA256SUMS di sessione, `INDICE.md` | sessione su BACKUP-INTERNO |

**Dichiarazione PO** — fuori dal comando: solo il Product Owner può dichiarare
«superato» e «accettazione audiovisiva»; il pacchetto apre il Reel duplicato
e lo chiude senza alcuna dichiarazione di merito.

---

## 5. Parte C — Controlli specifici Mac Intel (obbligatori, incluso ciò che Linux non ha)

| # | Controllo | Perché |
|---|---|---|
| C1 | `test_mac01_livello_b_harness_con_fixture` (livello B, asset fixture) | Verifica sull'harness reale (ascolto, durata, anti-bypass, integrità prima/dopo) con tessus — **eseguire**, non leggere |
| C2 | `collaudo_installazione_3753.py --versione-attesa 3.7.5.3` | Attesa di versione dal parametro, mai dall'installazione |
| C3 | `verifica_bash32_3753.py` sull'estratto | Bash 3.2: `$VAR` seguiti da non-ASCII, array vuoti, costrutti Bash 4 |
| C4 | `risolvi_binari_3753.sh` + report binari | FFmpeg/FFprobe Mach-O tessus, versione 8.0.1 base; rifiuto build 7.x |
| C5 | `rete_chiusa_3753.py --sonde` | `sandbox-exec` operativo su macOS (NOT_TESTED è dichiarato, non nascosto) |
| C6 | Suite **mirata** su copia — non la suite di sviluppo | V14–V19 la coprono; la suite intera **non** è richiesta |
| C7 | `junit_macrofase3.xml` conservato nelle evidenze | Requisito di consolidamento (regola «JUnit conservato») |
| C8 | Confronto export: revisioni conservate ≥ 1 (rollback eseguito) | Prova che il rollback non perde storia |
| C9 | Logo fixture montato nella chiusura (senza usarla come «firma») | Verifica integration delle fixture di collaudo |
| C10 | `test_upgrade_2_acceptance::test_scenario_12_manual_elevenlabs_voiceover_roundtrip` e `test_v28_cinematic_intelligence::test_editor_really_consumes_the_shot_plan` eseguiti con ffmpeg/ffprobe tessus risolti | Sono i due test `ffmpeg`-dipendenti rimasti aperti dall'ambiente Linux (pre-esistenti); atteso **PASS** con toolchain tessus |
| C11 | `test_un_progetto_in_produzione_non_si_puo_cestinare` (cestino) | Fluttuazione nota: deve essere osservata con esito registrato, **non** dichiarata risolta; se FAIL, il collaudo è FAIL e le evidenze si conservano |
| C12 | Verifica assenza regressione **cache key / duplicazione** (contrasto, MixerPanel, CestinoPanel, VoiceDirectorPanel) | Riallineamento dei 27/12: attese PASS delle 4 suite `v374*` sulla copia |

---

## 6. In caso di FAIL (sempre, senza eccezioni)

1. il protocollo si ferma (**fail-closed**): la baseline 3.7.5.2 non viene toccata;
2. **le evidenze restano dove sono** su BACKUP-INTERNO (mai cancellate):
   `KORA_COLLAUDO_<timestamp>_*/evidenze/` con junit, log, MP4 (se esistente),
   rapporti JSON, `SHA256SUMS_SESSIONE.txt`, `INDICE.md`;
3. nessun PASS è dichiarato per le fasi mai raggiunte (`NOT_TESTED` dichiarato
   con motivo, mai PASS);
4. l'exit code reale è registrato in `…/KORA_COLLAUDO_3753_LOG/ULTIMO_EXIT_CODE.txt`;
5. il PO (o il deposito, su richiesta esplicita) legge il `macrofase_*.json`
   fallito; **nessuna ulteriore diagnosi al PO prima che il pacchetto sia
   stato fatto girare**: queste istruzioni sono il percorso completo;
6. riprovare solo dopo aver corretto la causa reale (mai disabilitando prove).

## 7. Durata e spazio stimati (motivati)

- **Durata**: 25–45 minuti totali. Copia (1–3 min) · installazione copia
  (2–4 min) · verifiche V10–V13 (3–5 min) · **render reale V14–V16
  (10–20 min)** · analisi stadi/QC (2–5 min) · rollback e baseline (2–3 min).
  Su BACKUP-INTERNO lento o con .venv grande può arrivare a ~60 min: non è un
  FAIL di per sé (il tempo non entra nei criteri di accettazione).
- **Spazio**: la copia KORA (~2 Gi includendo kora_data) + backup sessione
  (~1–2 Gi) + MP4/evidenze (~1 Gi) ⇒ **≥ 10 Gi su BACKUP-INTERNO**; più
  ~1,5 Gi temporanei sul disco di avvio per ZIP/estrazione (cancellabili solo
  su decisione esplicita del PO — il protocollo non cancella nulla).
- **Uscite**: exit `0` = tutte le fasi PASS (accettazione **non** dichiarata);
  exit `1` = FAIL; exit `3` = prerequisito; exit `64` = argomenti.
  **Exit 0 ≠ accettazione**: accettazione = collaudo superato + dichiarazione
  audiovisiva del PO registrata.

## 8. Registrazione dell'esito

1. Leggere `…/evidenze/INDICE.md` e `macrofase_*.json`;
2. allegare su Drive ufficiale (stessa cartella del pacchetto) i soli esiti
   **più** il verdetto del PO; niente credenziali, niente evidenze personali
   non sanificate, niente `.env`;
3. l'accettazione si dichiara in forma scritta dal PO (data, esito, firma
   audiovisiva sì/no); nessun processo automatico può dichiararla.
