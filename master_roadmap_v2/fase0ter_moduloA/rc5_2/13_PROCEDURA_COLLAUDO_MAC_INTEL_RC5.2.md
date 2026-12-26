# RC5.2 · Procedura cumulativa di collaudo Mac Intel (pacchetto 3.7.5.3+rc52-fix-processo)

> **SUPERSEDED (2026-12-26):** l'unica procedura operativa supportata oggi è l'unico comando in `21_UNICO_COMANDO_COLLAUDO_MAC_INTEL_RC5.2.md` (`collaudo_mac_intel_rc52.sh`). Questo documento resta come storia del metodo (macrofasi); non è da eseguire così com'era.

**Mandato:** RC5.2 §7 — «Procedura cumulativa di collaudo Mac Intel». Da eseguire **solo dopo** l'autorizzazione esplicita del PO e **solo su copia isolata**: `~/Documents/Kora Studio Light` (installazione operativa) **non viene mai toccata** da questa procedura.
**Basi:** mandato RC5/RC5.1/RC5.2; `01_REGISTRO_ANOMALIE_RC5.2.md`; `02_MATRICE_REQUISITO_TEST_ESITO.md`; `11_RAPPORTO_COMPARATIVO_RC5.2.md`; `12_PROPOSTA_PACCHETTO_CORRETTIVO_RC5.2.md`; baseline 3.7.5.2 e `fb7b710`.
**Terminologia:** PASS = evidenza misurata; NOT_TESTED = assente; FAIL = misurato e difforme. Mai convertire NOT_TESTED in PASS.

---

## Fase 0 — Precondizioni (fermarsi se una manca)

1. Autorizzazione scritta del Product Owner per il pacchetto (riferimento a `12_PROPOSTA…`).
2. Mac Intel acceso e sbloccato, sessione con HFS+ journal ok (`mount | grep ' / '` rw), ≥ 25 Gi liberi (oggi 18 Gi: liberarne almeno 7 prima del collaudo; **non** usare `Documents/Kora Studio Light` come area di lavoro).
3. Nessun processo `ffmpeg`, `python` KORA o `Remotion` attivo sulla cartella del progetto (`pgrep -fl ffmpeg`).
4. Sessione di collaudo nuova: `SESSA="$HOME/KORA_COLLAUDO_RC52_$(date -u +%Y%m%d-%H%M%S)"`; nessun backup preesistente riusato.
5. Hash di riferimento della baseline (da confrontare a fine procedura): `cinematic_editor.py a978689c…`, `composizione.py 4ad61a37…`, `text_overlay.py 284af719…`, firma `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`.
6. Rete: nessuna chiamata esterna durante il collaudo (`KORA_COLLAUDO_OFFLINE=1` se previsto; nessun provider AI).

## Fase 1 — Isolamento e registrazione dello stato iniziale

```bash
mkdir -p "$SESSA" && cd "$SESSA"
cp -a "$HOME/Documents/Kora Studio Light" "$SESSA/installazione"   # copia, mai l'originale
shasum -a 256 "$HOME/Documents/Kora Studio Light/kora_data/kora_studio.db" \
              "$HOME/Documents/Kora Studio Light/kora_data/brand/sonic_signature/kora_sonic_signature.mp3" \
              "$HOME/KORA_prova_3.7.5.3_RC51/evidenze/macro1_20261223-160755/tmp/kora_collaudo/KORA_COLLAUDO_20261223T150758Z_ccdea5/copia/installazione/kora_data/projects/prj_62154ab84c/prj_62154ab84c_preview.mp4" \
              > "$SESSA/SHA_INIZIALI.txt"
ls -la "$SESSA/installazione" | head
```
Registra in `$SESSA/STORICO_MACCHINA.txt`: macOS, CPU, RAM libera (`vm_stat`), spazio disco, versione Python della venv `.venv`, `ffmpeg -version` del binario selezionato, PATH del processo che lancerà KORA.

## Fase 2 — Applicazione del pacchetto SOLO sulla copia

1. `git archive`/`cp` dei tre file del prodotto e del test dentro `$SESSA/installazione` (mai su Git dei sorgenti operativi qui: il pacchetto arriva come bundle chiuso dal PO).
2. `cd "$SESSA/installazione" && .venv/bin/python -m pytest tests/kora_studio -q` ⇒ **tutti verdi come identità di test** (48+4; nessuna nuova condizione JUnit in più/meno rispetto alla base, salvo i 4 RC5.2).
3. Se anche un solo test fallisce: **STOP**, nessuna applicazione, procedere con `14_ROLLBACK_VERIFICABILE_RC5.2.md` §3.

## Fase 3 — Collaudo applicativo end-to-end sulla copia

1. Duplica `prj_0614530f2c` dentro la copia isolata (UI o CLI KORA): il duplicato registra `derivati_invalidati.json` (deve ora contenere le nuove classificazioni e **zero riferimenti assoluti** al sorgente al di fuori dei `segnalati_storici`; riverifica `grep -r "prj_0614530f2c" "$SESSA/installazione/kora_data/projects/<nuovo_dup>"` deve restituire **0** o solo voci `provenienza_legittima` dichiarate).
2. Render completo dalla normale pipeline applicativa (anteprima + montaggio) del duplicato.
3. Attese di accettazione (mandato §6) — ognuna va **misurata**, non spuntata a occhio:

| # | requisito | misura | soglia |
|---|---|---|---|
| A1 | 7 scene | storyboard del duplicato | 7 |
| A2 | 625 fotogrammi decodificabili | `av` decode sul MP4 finale | == 625 (zero tolleranza) |
| A3 | 25,00 s video e audio | PTS/durata flusso | |Δ| ≤ 0,10 s |
| A4 | 1080×1920 @ 25 fps | flusso video | esatto |
| A5 | Cinque testi originali corretti | conteggio + confronto visivo PO | 5/5 |
| A6 | Logo e payoff originali | visivo PO + contrasto | PO approva |
| A7 | Firma istituzionale udibile | ρ/SNR nella finestra allineata (analisi RC5.2) | udibile (PO conferma) |
| A8 | Musica corretta | ascolto PO + durata mix | PO approva |
| A9 | Job completato senza errori | exit 0 + nessun `AnomaliaClipFrame` | exit 0 |
| A10 | QC effettivamente eseguito e superato | voci QC ≥ attese, provenienza dichiarata | superato |
| A11 | Manifest completi | eseguibili / render_graph / export_bundle presenti e coerenti | presenti |
| A12 | Revisioni tracciabili | `project_versions` ultima revisione | tracciata |
| A13 | Asset protetti integri | sha DB, firma `d7d6ebae…`, progetti `prj_5a32d5e07a`, `prj_4775e0f274`, `prj_0614530f2c` | invariati |

4. Conserva in `$SESSA/evidenze/`: `render_graph.json`, `montaggio_ffmpeg.log` (P3), rapporti QC, manifest, SHA_FINALE.txt (stessi file della Fase 1 → confronto), e il video finale.
5. Protezioni ricontrollate **dopo** il collaudo (le 9+ impronte iniziali + progetti protetti).

## Fase 4 — Decisione

- **Tutto A1–A13 PASS** ⇒ referto tecnico al PO con le evidenze; **solo su ordine scritto del PO** si valuta l'installazione operativa (passaggio separato, fuori da questa procedura).
- **Anche un solo FAIL** ⇒ STOP, si conserva tutto, si esegue `14_ROLLBACK_VERIFICABILE_RC5.2.md` **una volta**, e si riporta al PO. Nessun secondo tentativo «a mano».

## Fase 5 — Consegna

Il referto elenca: esiti A1–A13 con misure, log del montaggio, grafo, manifest, evidenze, e la dichiarazione esplicita del PO su audio/video. Nessuna rivendicazione di PASS senza A1–A13 completi.
