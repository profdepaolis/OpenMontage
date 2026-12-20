# 00 — LEGGIMI · Release candidata 3.7.5.3 (Fase 0-ter + Modulo A)

**Versione obiettivo**: 3.7.5.3 «Maintenance & Reliability»
**Baseline**: 3.7.5.2 `c84ee02` (tag `v3.7.5.2-mac-intel-baseline`), deposito Drive
`15HvActXUwTrzcNYVssAEPjj2_WqBhlx9`
**Punto di partenza di questo lavoro**: `a68ac49` (Fase 0-bis chiusa e depositata)
**Ramo**: `arena/36db4987-openmontage`
**Ambiente di collaudo**: sandbox Linux x86_64, Python 3.11.2, Node 22.22.3,
`ffmpeg` **assente** (i collaudi che lo richiedono falliscono per ambiente, non per
regressione: vedi `04` e `05`)

---

## Che cosa contiene questa consegna

Due checkpoint, nell'ordine imposto dal mandato.

### CHECKPOINT 1 — Fase 0-ter (condizione del Modulo A)

1. **Un solo resolver della firma.** `kora_studio/core/firma_resolver.py` espone
   `risolvi_per_reel()`, l'unico contratto di risoluzione. Mixer, Director, piano di
   composizione, anteprima, render, QC e manifest lo usano; `sonic_signature.risolvi_per_reel`
   resta solo come facciata dichiaratamente deprecata che **delega**.
2. **Nessun fallback silenzioso.** Un resolver che fallisce viene *dichiarato* nel piano
   (`bloccato`, `errore`, `motivo`), non inghiottito da un `try/except` muto.
3. **Protezione dell'asset istituzionale.** L'asset ufficiale si risolve dal meta e
   dall'hash: se è alterato **non si monta** (`istituzionale_alterato`), e la risoluzione
   non riscrive mai il file. Un asset di libreria si monta solo con l'hash verificato dal
   file; senza hash dichiarato non si monta (`hash_mancante`).
4. **Compatibilità con i progetti esistenti.** Un progetto che sceglie esplicitamente
   l'istituzionale continua a montarlo anche quando `libreria.json` non ha una voce per
   lui (l'asset ufficiale non vive nella libreria). Zero migrazioni del database.
5. **Strumento di collaudo Teaser** (`tools/collaudo_teaser_originale.py`): non copia più
   l'asset ufficiale con `carica_esterno`; registra una **firma di libreria**
   (`registra_importazione` + `imposta_predefinita`), la sceglie nel JSON per id e dichiara
   che l'asset istituzionale non è stato toccato.
6. **Contratti del core nei percorsi operativi.** `agents/integrazione_core.py` esegue
   timeline canonica, elementi testuali e impronte per nodo **dentro** il render; il render
   scrive `manifest_core.json` (protocollo `kora-export-manifest/1`) e registra
   `contratti_core` nel risultato. La timeline canonica dichiara la quantizzazione al frame.

### CHECKPOINT 2 — Modulo A (affidabilità operativa)

| Voce | Che cosa è cambiato | Dove |
|---|---|---|
| A.1 | la diagnosi «prima» usa il codice del **pacchetto nuovo** e dichiara sé stessa (`versione_diagnosi`, `strumento_file`, `strumento_sha256`, `interprete`) | `tools/collaudo_3753/diagnosi_progetti_tipografia.py`, `aggiorna_kora_3.7.5.3.sh` |
| A.2 | confronto **per campo**: `identico` · `cambiato` · `non_confrontabile(motivo)` | `tools/collaudo_3753/confronta_rapporti.py` |
| A.3 | `da_reimportare = testi_senza_stile > 0`; con zero testi il verdetto è «tipografia a posto» | diagnosi + riepilogo dell'updater |
| A.4 | tre revisioni separate (`corrente`, `generazione`, `export`) + stato `fresco/obsoleto`, lette dal manifest e mostrate nel pannello Revisioni | `manifest_core.json`, `GET /api/projects/{id}/revisioni`, `RevisioniPanel.tsx` |
| A.5 | `/api/health` espone `python`: `executable`, `prefix`, `base_prefix`, `version`, `venv_attivo`, `cwd`, `moduli` | `api/app.py` |
| A.6 | «dichiarato · effettivo · causa: sorgente», senza ricampionare l'asset | `sonic_signature.coerenza_velocita`, `stato()` |
| A.7 | il pulsante della firma è attivo anche quando la firma è **ereditata**, con il motivo scritto | `MixerPanel.tsx` |
| A.8 | manifest scritto e verificato con la **stessa** regex `^[0-9a-f]{64}  \./`; conteggio inatteso = rifiuto di scrivere | `tools/collaudo_3753/aggiorna_manifest.py` |
| — | un salvataggio identico **non** crea una revisione, e il salvataggio dichiara cosa ha prodotto | `director.save_project_snapshot`, `mixer.salva` |
| — | interfaccia **ricompilata** e verificata sorgente↔bundle | `kora_studio/frontend/out` |

---

## Cosa **non** è stato fatto (dichiarato, non nascosto)

* **Nessuna installazione** su Mac operativo e nessun `git switch`: il pacchetto è una
  **candidata** da collaudare su copia isolata.
* **Nessuna chiamata Cartesia/TTS**, nessuna rigenerazione o sostituzione dell'asset
  istituzionale (SHA-256 `d7d6ebae…52b2` invariato: vedi `05`).
* **Nessuna migrazione** del database; i campi nuovi sono additivi e opzionali.
* Moduli B, C, D **non avviati**; HyperFrames **non installato**; nessuna dipendenza di
  prodotto aggiunta.
* I collaudi che richiedono `ffmpeg` non sono eseguibili in questa sandbox: restano FAIL
  **ambientali**, identici prima e dopo (confronto per identità in `04`).

---

## Documenti

| File | Contenuto |
|---|---|
| `01_RAPPORTO_FASE_0_TER.md` | rapporto tecnico del Checkpoint 1, con le prove |
| `02_RAPPORTO_MODULO_A.md` | rapporto tecnico del Checkpoint 2, voce per voce |
| `03_MATRICE_REQUISITI_COLLAUDI.md` | requisito → test → esito |
| `04_CONFRONTO_PER_IDENTITA.md` | PRE `a68ac49` vs HEAD: per identità, non per conteggio |
| `05_ANOMALIE_RESIDUE.md` | registro delle anomalie e dei limiti dichiarati |
| `06_ADDENDUM_E_PROCEDURE.md` | addendum alle consegne precedenti, procedura su copia isolata, rollback |
| `MANIFEST_SHA256.md` | impronte dei file di questa cartella (9 righe, verificate) |
| `evidenze/*.xml` | JUnit XML delle suite |

---

## Esito dichiarato

**CHECKPOINT 1: superato.** **CHECKPOINT 2: superato.**

La release è **candidata**: si ferma qui, in attesa della validazione indipendente di
ChatGPT e dell'autorizzazione finale del PO. Nessun passo ulteriore è stato compiuto.

---

## Come si verifica questa cartella

```
grep -E '^[0-9a-f]{64}  \./' MANIFEST_SHA256.md | shasum -a 256 -c
```

La stessa espressione regolare con cui le righe sono state scritte (`A.8`): un file
mancante o alterato compare come `FAILED`, e il conteggio delle righe valide deve essere
**9**. In alternativa, con lo strumento della consegna:

```
python collaudo/aggiorna_manifest.py --verifica documenti
```
