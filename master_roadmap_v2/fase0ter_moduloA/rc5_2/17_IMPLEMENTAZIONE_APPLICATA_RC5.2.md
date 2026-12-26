# RC5.2 · IMPLEMENTAZIONE APPLICATA (P1–P8) — rapporto di stato

**Stato:** pacchetto correttivo proposti (doc. `12_…`) **applicato nel ramo** `arena/36db4987-openmontage`. Questo documento non dichiara audiovisivo, non dichiara consegna, non autorizza installazioni: sono tutte decisioni del Product Owner.
**Data:** 2026-12-26. **Canale:** repository only — nessuna voce Drive aggiunta.
**Commit (sul ramo, pushati su `origin`):**

| commit | contenuto |
|---|---|
| `f238a7b` | P1–P8 applicati (`media_tools.py`, `cinematic_editor.py`, `sound_designer.py`, `director.py`, `scene_cache.py`, `export_manager.py` non ancora toccato; `tests/kora_studio/test_rc52_processo_render.py` creato — 8 test) |
| `44cfa0e` | fix `run_ffmpeg`: `Popen` esplicita (il pid del figlio serve al log forense); `CompletedProcess` non espone il pid |
| `7ef1e08` | test `test_v3743_pipeline.py` adattato al contratto P2 (fixture: input esistente + `valida` finta + `run_ffmpeg` finta che crea il temporaneo) |
| `2fe1f6c` | P4 esteso all'intero ciclo (anteprime, `export_bundle`, duplicazione sotto lock del **sorgente**); lock acquisito con scrittura `.tmp` + **hard link atomico** (rename non offre esclusione); `.kora_produzione.lock` e `.tmp/` non si ereditano nella copia; percorsi PNG dei testi normalizzati a `str`; fixture RC5 (`_clip` con `-f mp4`) e test del grafo con clip vere e contrassegnate |

## 1. Mappa P1–P8 → codice

| proposta | implementazione | verifica |
|---|---|---|
| P1 stdin isolata | `media_tools.run_ffmpeg`: `Popen(..., stdin=DEVNULL)`, `-nostdin` nei comandi applicativi; esito con `_kora_pid/_kora_cwd/_kora_avviato_utc/_kora_terminato_utc/_kora_durata_sec` anche nel ramo d'eccezione | test P1 (test_rc52_processo_render.py) |
| P2 pre-misura montaggio | `cinematic_editor._precheck_montaggio`: `scene_cache.valida(decodifica=False)` per clip (frame, contrassegno, eseguibile), doppia istantanea byte/mtime/sha256, PNG testi esistenti e non vuoti, mix audio con sonda → binario, `AnomaliaInputPrecheck` **prima** che ffmpeg parta | test P2 testa il rifiuto; test v3743/v363/e2e verdi |
| P2-bis scrittura atomica | `percorso_tmp`/`pubblica_atomico` (rename + fsync directory): clip scene_cache, output del montaggio, mix audio; `-f mp4` / `-f wav` espliciti; il finale compare solo dopo la misura | test RC5 frame/cache verdi (scrittura reale su `.tmp/`) |
| P3 identità del processo | `render_graph.json`: `input_precheck`, `eseguibili.ffprobe`, `comando.{cwd, stdin:"devnull", durata_sec deprecata, render_wallclock_sec}`; `montaggio_ffmpeg.log` (JSONL): precheck/fallito/timeout/completato/pubblicato con pid/cwd/segnale/env ammesse | test P2/P4; analisi grafo sui log di suite |
| P4 lock di produzione | `produzione_lock`: `O_CREAT|O_EXCL` su `.kora_produzione.lock`, contenuto pid/hostname/job/fase/orario/timeout, scrittura `.tmp` + hard-link atomica, fsync directory; rilascio in `finally`; ri-entrata solo per **nesting** (contatore); stale solo con pid assente (o host diverso) **e** età > 2×timeout (del detentore se dichiarato); **mai** auto-rimozione (rimozione solo manuale, messaggio con percorso); esteso: rigenerazione clip → montaggio → anteprima scena → anteprima progetto → export; duplicazione sotto lock del sorgente | test P4 (4 casi + nesting); suite duplicazione/anteprime |
| P5 osservabilità mux | gradi + `montaggio_ffmpeg.log` con esito e tempi reali misurati dal processo; `env_allowlist` (PATH/TMPDIR/LANG/KORA_* non sensibili); `descrivi_segnale` (SIGINT/SIGTERM/SIGKILL/…) | suite (analisi montaggio in test grafo/e2e) |
| P6 duplicazione validata | `director._rideriva_riferimenti_duplicato`: backup `*.bak-rc52-<ts>` per colonna blob, classificazione esplicita (operativo / screen_text_creativo / asset_condiviso / esterno_storico / sconosciuta / progetto_duplicato), riscrittura **solo operativi + creativi verificati** a prefisso esatto, riverifica zero-residui **operativi**, rollback per colonna dal backup; **fallimento esplicito** (`RuntimeError` + rapporto `riderivazione_riferimenti.json` + backup) se un riferimento creativo non ha gemello; firma sonora **mai** toccata; esterni_storico solo elencati; asset condivisi dentro `kora_data` mai riscritti, solo verificati (esiste/firma) | test P6 (2 casi) in suite duplicazione |
| P7 testo diagnostico | `scene_cache.diagnosi_frame` stadio=montaggio: checklist INPUT_CORTO/SEGNALE/CONCORRENZA come testo di aiuto; verdetto invariato | test diagnosi (preesistente, invariato) |
| P8 test di regressione | `tests/kora_studio/test_rc52_processo_render.py`: P1, P2, P4 (rifiutato / rilascio-su-eccezione / stale / nesting), P6 (successo + esito-fallimento) | 8/8 verdi |

## 2. Suite di regressione — numeri misurati

**Ambiente:** Linux sandbox, CPython 3.11, `imageio-ffmpeg` (ffmpeg), `ffprobe` statico Linux x64 4.0.2, PyAV 18.1.1 (wheel da PyPI). Nessuna installazione sull'installazione operativa; nessuna chiamata a provider AI; nessun artefatto audiovisivo prodotto da questa verifica.

Baseline (`fdcb0d3` in worktree isolato, stesso ambiente): **7 failed, 1108 passed**.

Gli stessi 7 falliscono su RC5.2 e sono **identici e ambientali**:

| test | motivo |
|---|---|
| `test_mac01_livello_b_harness_con_fixture` | harness collaudo Mac: richiede l'ambiente Mac Intel |
| `test_rc4_installer_strumenti` (×4) | installer/collaudo pacchetto: richiede `tools/collaudo_3753` completo e `aggiorna_kora_3.7.5.3.sh` verificato sul Mac |
| `test_anteprima_manuale_su_fondo_chiaro_senza_velo`, `test_l_anteprima_e_il_render_decidono_la_stessa_cosa` | tipografia manuale: misurano pixel su rendering reale — ambiente |

Su RC5.2 (`2fe1f6c`): **7 failed, 1116 passed, 4 skipped** → **+8 test (i nuovi P8), 0 regressioni, 0 errori**.

Note oneste:
- Gli **intermittenti** ERRORS da `ENOSPC` misurati a inizio sessione sono stati tracciati alla saturazione di `/tmp` (`pytest-of-user` ≈ 7,1 GB); ripulendo e rieseguendo: 0 errori persistenti.
- `test_un_progetto_in_produzione_non_si_puo_cestinare` è **timing-dipendente** (DELETE dopo auto-start può vedere il job già in errore): apparso anche sulla baseline in una run sotto pressione disco; non è una regressione (riconfermato verde su baseline e su 3 run RC5.2 su 4; verde nella run finale).
- `test_v3743_pipeline.py` è stato **adattato** al contratto P2 (il fake del montaggio crea gli input e il temporaneo); comportamento verificato (la fixture è più aderente alla realtà: input preesistenti e contrassegnati).
- Nessun test QC attenuato; nessun `KORA_ACCETTA_CLIP_INCOMPLETE=1` introdotto.

## 3. Non fatto / non valido fuori da questo ambiente

- **Collaudo Mac Intel** (`13_PROCEDURA_COLLAUDO_MAC_INTEL_RC5.2.md`): **NOT_TESTED**. Nessun PASS audiovisivo dichiarato: nessuna delle verifiche «625/625/25,00 s, A/V all'unisono, firma udibile, QC superato» è stata eseguita su Mac Intel.
- **Analisi forense retrospettiva** (`15_…`): non eseguita — acquisizione unica da decidere sul Mac.
- `PACLIA_AUTHORITATIVE`: nessun cambio a piano, tempi, filtri compositivi, firma, QC, baseline 3.7.5.2, moduli B/C/D.
- **Rimozione automatica** di un lock stale: **non implementata** per costruzione (rimozione solo manuale, come da `14_…`), anche quando pid assente + età > 2×timeout.
- Bundle `.tmp` → destinazione solo via `pubblica_atomico` (rename); un eventuale crash tra measure e publish può lasciare un `.tmp` orfano sotto `.tmp/` (stesso nome con pid+ms): è **tracciabile** per costruzione, va rimosso manualmente.
- Nessun ZIP/pacchetto costruito in questa sessione; nessuna voce Drive aggiunta; l'installazione sull'installazione operativa resta vietata fino ad autorizzazione del PO in sequenza `12_…` §6.

## 4. Cosa serve perché questo diventi una consegna

1. Autorizzazione PO all'applicazione (questo documento + `11_RAPPORTO_COMPARATIVO` + `12_PROPOSTA`).
2. Copia isolata 3.7.5.3 (procedura RC5.2 macro1) su **Mac Intel**.
3. Suite su Mac Intel + collaudo `13_PROCEDURA_COLLAUDO_MAC_INTEL_RC5.2.md` (obiettivo: stessi numeri qui, o migliori, senza i 7 ambientali).
4. PASS audiovisivo reale (video ≥ atteso, firma, testi, QC) → poi ordine PO per l'installazione operativa.
5. `14_ROLLBACK_VERIFICABILE_RC5.2.md` se qualcosa fallisce: una volta, senza ripetizioni manuali.
