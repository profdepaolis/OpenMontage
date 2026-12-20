# FASE 0 — Elenco delle modifiche

**Documento**: 01 di 09 · **Versione**: 1.0 · **Data**: 19 novembre 2026

---

## 1. Riferimenti

| Voce | Valore |
|---|---|
| Branch di lavoro | `arena/36db4987-openmontage` |
| Baseline (tag stabile) | `v3.7.5.2-mac-intel-baseline` → commit **`c84ee02424f214dd9df017ed6978bbf955545ee7`** |
| Commit della Fase 0 | **`3aea0c5a51c9fa08b0b9956fb64fd84dc5bf3573`** |
| Baseline antenata | verificata: `git merge-base --is-ancestor c84ee02 HEAD` → vero |
| Righe aggiunte | **3 840**, in **12** file nuovi |
| Righe rimosse o modificate in file esistenti | **0** |

Il branch è derivato dalla baseline: tutta la storia precedente è conservata, il tag non è
stato spostato e nessun commit della baseline è stato riscritto.

---

## 2. File aggiunti

### 2.1 Codice dei contratti — `kora_studio/core/`

| File | Righe | Componente | Contenuto |
|---|---|---|---|
| `__init__.py` | 29 | — | dichiarazione del pacchetto, `VERSIONE_CORE = "fase0/1"` |
| `impronte.py` | 337 | **F0.1** | `PROTOCOLLO = "kora-impronte/1"`, 8 nodi, dipendenze, `canonico`, `impronta`, `nodo_testi`, `nodo_video`, `nodo_audio`, `calcola`, `invalidati`, `prodotti_da_rifare`, `revisione_necessaria`, `panoramica`, `nodi_da_progetto` |
| `manifest_export.py` | 292 | **F0.1** | `PROTOCOLLO = "kora-export-manifest/1"`, `sha_file`, `costruisci` (tre revisioni + asset con hash effettivo), `scrivi`, `leggi`, `verifica`, `stato`, `riepilogo` |
| `firma_resolver.py` | 645 | **F0.2** | `PROTOCOLLO = "kora-firma-resolver/1"`, `SHA_ISTITUZIONALE`, `verifica_istituzionale`, `normalizza_decisione`, `risolvi`, `puo_promuovere`, `promuovi_ad_ufficiale` (sempre no), `guardia_approvazione_legacy`, `approva_in_libreria`, `capacita`, `coerenza_costanti` |
| `timeline.py` | 432 | **F0.3** | `PROTOCOLLO = "kora-timeline/1"`, `FPS_CANONICO = 25`, `frame_da_secondi`, `secondi_da_frame`, `costruisci`, `_traccia_firma`, `valida`, `confronta`, `impronta_timeline`, `scene_da_timeline`, `testi_da_timeline` |
| `elemento_testo.py` | 644 | **F0.4** | `PROTOCOLLO = "kora-elemento-testo/1"`, `VERSIONE_SCHEMA = 1`, `RUOLI`, `DEFAULT`, `presente`, `normalizza`, `importa`, `normalizza_molti`, `verso_legacy`, `da_legacy`, `valida`, `engine_effettivo`, `disegnatori`, `verifica_unico_disegnatore`, `schema` |

### 2.2 Collaudi — `tests/kora_studio/`

| File | Test | Copre |
|---|---|---|
| `test_fase0_impronte.py` | 13 | impronte per nodo, propagazione, revisioni, panoramica |
| `test_fase0_manifest.py` | 12 | tre revisioni, hash degli asset, verifica, stato, rilettura |
| `test_fase0_firma_resolver.py` | 23 | risoluzione ID/versione/hash, blocchi, immutabilità, nessuna sintesi |
| `test_fase0_timeline.py` | 20 | frame, contiguità, identificativi, testi, transizioni, firma |
| `test_fase0_elemento_testo.py` | 20 | precedenze, presenza, legacy, conflitti, un solo disegnatore |
| `test_fase0_integrazione.py` | 6 | giro completo F0.4 → F0.3 → F0.1 → manifest, nessuna rete |
| **Totale** | **94** | |

Tutti i test usano `tmp_path`: creano un brand sintetico e agganciano `BRAND_DIR` /
`DATA_DIR` dei moduli della baseline. Nessun test scrive in `kora_data`, nessuno apre
connessioni, nessuno sintetizza audio.

---

## 3. File **non** modificati (verifica)

```bash
git diff --stat c84ee02 HEAD -- kora_studio/agents kora_studio/api kora_studio/db kora_data
# (nessun output)
```

Quindi, in particolare, sono intatti:

* `kora_studio/agents/firma.py`, `sonic_signature.py`, `signature_library.py`,
  `render_state.py`, `testi.py`, `mixer.py`, `typography.py`;
* `kora_studio/api/app.py` (compreso l'endpoint `app.py:1695` che chiama ancora
  `approva_variante`: anomalia R2, da chiudere nel Modulo A);
* `kora_studio/db/*` e qualsiasi database;
* `kora_data/` (progetti, revisioni, Media Vault, brand, firma);
* i tre Reel di riferimento `prj_5a32d5e07a` (rev. 100), `prj_4775e0f274` (rev. 6),
  `prj_0614530f2c`;
* l'asset istituzionale `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`;
* il tag `v3.7.5.2-mac-intel-baseline` e i backup consolidati;
* `tools/baseline_3752/consolida_backup_3752.sh`.

---

## 4. Dipendenze e configurazione

| Voce | Stato |
|---|---|
| Pacchetti Python nuovi | **nessuno** (solo libreria standard + moduli della baseline) |
| `requirements.txt` | invariato |
| Node, HyperFrames, Chromium | **non installati, non richiesti** |
| Chiamate TTS / API a consumo | **nessuna** (`chiamate_api == 0`, verificato da test) |
| Configurazione `pytest` | invariata (nessun `conftest` nuovo, nessun marker) |

---

## 5. Documenti di questa consegna

`master_roadmap_v2/fase0/` — nove documenti, dalla relazione tecnica al rollback:
`00_RAPPORTO_TECNICO_FASE_0.md`, `01_ELENCO_MODIFICHE.md`, `02_SPECIFICA_CONTRATTI.md`,
`03_MATRICE_REQUISITI_TEST.md`, `04_RISULTATI_COMPARATIVI.md`,
`05_REGISTRO_ANOMALIE_RESIDUE.md`, `06_PIANO_COLLAUDO_MAC_INTEL.md`, `07_ROLLBACK.md`,
`LINK_DRIVE_FASE_0.md`, più `MANIFEST_SHA256_FASE_0.md` per la verifica degli hash.
