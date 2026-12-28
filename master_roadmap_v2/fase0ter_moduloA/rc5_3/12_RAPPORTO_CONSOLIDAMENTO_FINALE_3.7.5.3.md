# M01 — Rapporto di consolidamento finale 3.7.5.3 (Stable Candidate) — 2026-12-28

- **protocollo**: kora-rapporto-consolidamento/1
- **mandato**: M01 (2026-12-28), disposizione conclusiva §§3–8
- **non è**: una release; un'installazione sulla 3.7.5.2; una promozione; una
  dichiarazione di accettazione (solo il PO sul Mac Intel, dopo il protocollo
  del documento 11).
- **firma istituzionale**: `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` — **non toccata**
  (verificata in ogni passo: firma_diagnostica del collaudo 26/12,
  e `test_la_costante_della_firma_approvata_non_cambia` PASS).

---

## 1. Identità del pacchetto consegnato

| Voce | Valore |
|---|---|
| ZIP | `KORA_Studio_3.7.5.3_macOS_Intel_Stable_Candidate.zip` |
| Companion | `KORA_Studio_3.7.5.3_macOS_Intel_Stable_Candidate.zip.sha256` |
| Commit sorgente definitivo | **`0973208`** (codice consolidato `efcde74`; i commit `efcde74..0973208` contengono solo test dichiarativi e documenti `09–13`, nessun'altra riga di prodotto) |
| Procedura | **Clean Build C** da `a31477f` (+ chiusura documenti): venv da zero, `npm ci`+`build` exit 0, suite completa, health HTTP 200 — vedi §4 |
| Status | **Stable Candidate** — mai «release stabile» prima del collaudo Mac Intel del PO |

## 2. Baseline e cronologia dei consolidamenti (tutti su `arena/36db4987-openmontage`)

| Commit | Contenuto |
|---|---|
| `2bd8dbc` | Consolidato C10 (baseline di confronto) |
| `a288240` | **FASE A** — consolidamento sorgenti: zero regressioni deterministiche; fixture JSON reali in `app/docs/`; percorsi `RADICE_TEST`; skip dichiarati; Bash 3.2 (A02); frontend/src riammesso (A04); disco misurato A05; spazio/collaudo Mac intel (07) |
| `78bb031` | **FASE B** — Clean build riproducibile 3.7.5.3: import 3.7.5.3 · health 200 · suite 1132/4/9 · zero regressioni (08) |
| `a31477f` | **Correzione circoscritta** — `screen_texts` conserva `stile_origine`: il difetto scrim 3.7.4.1 non rientra più dopo il giro dal DB (10 §1) |
| `efcde74` | **Skip dichiarato** — `test_rc5_preservati::test_a_rc4_10_…` si salta solo dove `master_roadmap_v2/` non è distribuito (motivo nel test; asserzione concat invariata) |

## 3. Differenze rispetto al collaudo Mac del 27/12 (55→0 nuove regressioni)

Il collaudo del 27/12 ha esercitato un **sorgente stantio** (l'installazione
3.7.5.2 operativa su BACKUP-INTERNO, con installer `aggiorna_kora_3.7.5.3.sh`
pre-A02: crash `unbound variable` alle righe 267/1119 prima di scrivere
`VERSIONE`; `installa_asr.sh` pre-RC5.2). Le conseguenze sono riconciliate
novantuno esiti negativi nel documento 09; i 2 difetti reali trovati (scrim)
sono stati corretti; 6 esiti sono ambientali/non deterministici; 0 sono stati
«spiegati via» senza prova; nessun test critico è coperto da skip.

## 4. Clean Build C — eseguita da zero sul sorgente consolidato (28/12)

Procedura (da zero, come FASE B):

```
git archive a31477f | tar -x -C /tmp/cleanC/app          # senza .git, layout distribuito
python3 -m venv /tmp/cleanC/app/.venv
pip install --upgrade pip
pip install -r requirements.txt -r requirements-dev.txt imageio-ffmpeg av watchfiles
npm ci --no-audit --no-fund && npm run build             # exit 0
import kora_studio → 3.7.5.3     ·     uvicorn /api/health → HTTP 200
.venv/bin/python -m pytest tests/kora_studio -q --tb=line
```

**Esito misurato (letta direttamente dai log `/tmp/cleanC/`)**:

| Voce | Valore |
|---|---|
| frontend | `npm ci` + `npm run build` → **exit 0** |
| import | `kora_studio` → **3.7.5.3** |
| health API | **HTTP 200**, `ok:true` |
| suite | **1106 PASS · 2 FAIL · 37 SKIP** (0:21:37) |
| i 2 FAIL | i pre-esistenti `test_upgrade_2_acceptance::test_scenario_12_manual_elevenlabs_voiceover_roundtrip` e `test_v28_cinematic_intelligence::test_editor_really_consumes_the_shot_plan` — **entrambi `FileNotFoundError: 'ffmpeg'`**, ovvero ffmpeg non sul PATH di questo sandbox (identici su `78bb031`); **non** legati al consolidamento |
| regressioni introdotte | **zero** (la baseline conteggia 2 FAIL in più rispetto a FASE B solo per il PATH: FASE B aveva `ffmpeg` visibile via `/usr/local/bin/ffmpeg`) |
| skip | 37, tutti motivati (FFmpeg/FFprobe assenti in questo sandbox · OpenCode/Codex assenti · ffprobe per contratti screenshot · v3741 pacchetto) |

Ripetizione dei 70 nodi del Mac sulla copia: **68 PASS · 2 SKIP dichiarati**
(OpenCode non installato · FFprobe assente) — vedi documento 09 §4.

Repository consolidato (efcde74, `-rs`): **1107 PASS · 2 FAIL · 36 SKIP** con
statistiche per motivo in documento 09 §5.

## 5. Cosa è stato corretto, cosa no

**Corretto oggi** (circoscritto, riproducibile, verificato):

1. `a31477f` — `screen_texts` conserva `stile_origine` (scrim 3.7.4.1);
2. `efcde74` — skip dichiarato nel layout distribuito per il controllo
   documentale A-RC4-10 (l'asserzione sul concat fps resta vincolante).

**Confermato non riproducibile / non correggibile in Linux** (assegnato al Mac
Intel o al PO, con motivo): PyAV `nb_read_frames` (tessus) · livello B harness
rc3_mac · timing ×4 · account OpenCode reale (§6 del documento 10).
**Non dichiarato risolto**: fluttuazione cestino.

**Mai alterato**: ogni asserzione di prodotto; ogni soglia temporale; ogni
atteso di render; la firma istituzionale; l'installazione operativa 3.7.5.2.

## 6. Contenuto della consegna (Drive ufficiale)

| File | Scopo |
|---|---|
| `KORA_Studio_3.7.5.3_macOS_Intel_Stable_Candidate.zip` | il pacchetto |
| `…_Stable_Candidate.zip.sha256` | companion SHA-256 |
| `07` / `08` | rapporti FASE A / FASE B (storia, motivazioni) |
| `09_MATRICE_RICONCILIAZIONE_70_ESITI_MAC_20261227.md` | i 70 esiti, uno per uno + skip riconciliati |
| `10_RAPPORTO_ANOMALIE_RESIDUE.md` | 4 anomalie residue + cestino fluttuante + radici sistemiche |
| `11_ISTRUZIONI_ACCETTAZIONE_MAC_INTEL.md` | protocollo unico del PO (21 verifiche + controlli Mac Intel + precheck + durata/spazio) |
| `12_RAPPORTO_CONSOLIDAMENTO_FINALE_3.7.5.3.md` | questo documento |
| `13_VERIFICA_INTEGRITA_PACCHETTO.md` | verifica ZIP: SHA-256, contenuto, manifest, import dall'estratto, commit ID dichiarato (`0973208`) |
| identificativo del commit definitivo | **`0973208`** (dichiarato in §1, documento 13 e nel manifest del pacchetto) |

Niente credenziali, niente `.env`, niente evidenze personali non sanificate.

## 7. Commit e tracciabilità

- Codice consolidato: **`efcde74`** (parent `a31477f`, `78bb031`, `a288240`, `2bd8dbc`)
- Documenti di consegna: commit di chiusura successivo a `efcde74` (solo
  `.md`, nessuna riga di codice; il pacchetto è costruito dal commit
  dichiarato in documento 13 e include i documenti aggiornati).
- Branch: `arena/36db4987-openmontage` (nessun altro branch toccato; nessun
  force-push; niente tag di release).

## 8. Limiti dichiarati (non colmabili in Linux)

1. macOS Intel reale: **non eseguita qui** — Mach-O, tessus 8.0.1,
   `sandbox-exec`, Bash 3.2 reale: compito del protocollo Mac (documento 11).
2. Asset PO (logo, font, firma, progetti reali, BACKUP-INTERNO): non
   distribuiti; le verifiche che li richiedono sono nel protocollo Mac, non
   nella suite.
3. Bundle ffmpeg di questo sandbox ≠ tessus 8.0.1; health dichiara
   `ffmpeg=imageio v9.0.2, ffprobe=null`: fotografia dell'ambiente, non del Mac.
4. Il clean build è sandbox-driven; la riproducibilità sul Mac Intel è
   compito del collaudo autorizzato.
5. Le evidenze del 26/12 restano **diagnostico storico**; l'accettazione si
   misura sul nuovo collaudo (nuovo project ID/job ID/MP4).

## 9. Dichiarazioni di conformità

- La Stable Candidate **non è** una release; nessuna promozione è stata
  richiesta o eseguita;
- la 3.7.5.2 operativa **non è** stata toccata, installata, aperta in scrittura;
- BACKUP-INTERNO è stato usato solo per evidenze/collaudi autorizzati;
- nessuna cancellazione di file su Mac (nessuna operazione sul Mac è stata
  eseguita da questa sessione);
- moduli B/C/D: **non avviati**;
- firma istituzionale: **intoccata**;
- le 19 sezioni del mandato M01 restano integralmente vincolanti e valide.
