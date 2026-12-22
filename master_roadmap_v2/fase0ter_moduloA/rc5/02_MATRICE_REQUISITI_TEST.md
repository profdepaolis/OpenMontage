# RC5 — matrice requisito → correzione → prova → esito

Legenda: **PASS** = eseguito in questo ambiente (Linux, Python 3.11.2, FFmpeg
`n9.0.2-17-g2a571b6068-20260930` di `imageio-ffmpeg`; `ffprobe` **assente**);
**WARN** = eseguito con una limitazione dichiarata; **NOT_TESTED** = previsto,
strumentato, non eseguibile qui (Mac Intel, asset istituzionale, media privati,
provider reali, ascolto/visione).

| # | Requisito del mandato | Correzione | Prova | Esito |
|---|---|---|---|---|
| A-RC4-07 | dire quanti fotogrammi produce il montaggio | `-frames:v` su clip e su montaggio | `test_rc5_frame_e_cache.py` (9 prove) | PASS |
| A-RC4-07 | misurare il numero reale di fotogrammi | `scene_cache.misura_clip` conta i fotogrammi **decodificati** (PyAV) | `…::test_la_misura_conta_i_fotogrammi_decodificati` | PASS |
| A-RC4-07 | dire in quale stadio si perdono | `scene_cache.diagnosi_frame` (piano/clip/montaggio) + `render_graph.json` | `…::test_la_diagnosi_dice_in_quale_stadio…`; `…::test_il_montaggio_deposita_il_grafo…` | PASS |
| A-RC4-07 | grafo effettivo del render: ingressi, filtri, comando, eseguibile | `render_graph.json` con `comando`, `filtri`, `ingressi`, `eseguibili` | `…::test_il_montaggio_deposita_il_grafo_con_eseguibili_e_misure` | PASS |
| A-RC4-07 | riprodurre il difetto e dichiarare la causa | meccanismo isolato: clip troncata riusata | `…::test_una_clip_troncata_non_si_riusa_e_il_montaggio_torna_coerente` | PASS (meccanismo) · **NOT_TESTED sul progetto reale** |
| A-RC4-07 | consegnare un video più corto è un errore, non un caso | `AnomaliaClipFrame` + `KORA_ACCETTA_CLIP_INCOMPLETE=1` dichiarato | `…::test_una_clip_incompleta_ferma_il_montaggio` | PASS |
| A-RC4-08 | duplicazione: separare creativo e derivato | `director.duplica_progetto` + `_DERIVATI_FILE/_CARTELLE/_COLONNE` | `test_rc5_duplicazione.py` (2 prove) | PASS |
| A-RC4-08 | invalidazione esplicita e ricostruibile | `derivati_invalidati.json` con motivo per ogni voce | `…::test_la_copia_si_rigenera_i_derivati_senza_toccare_il_sorgente` | PASS |
| A-RC4-08 | nessun export valido per un derivato obsoleto | la copia nasce senza cartella export | `…::test_la_copia_non_eredita_anteprima_cache_ne_esportazioni` | PASS |
| A-RC4-09 | cache: hash/frame/durata/fps/dimensioni/codec/leggibilità | `agents/scene_cache.py` | `test_rc5_frame_e_cache.py` | PASS |
| A-RC4-09 | rigenerazione selettiva, non totale | si rigenera **solo** la clip che non supera la misura | `…::test_una_clip_troncata_non_si_riusa…` (una scena, non tutte) | PASS |
| A-RC4-10 | doppio fps non dimostrato difettoso: non rimuovere alla cieca | invariante documentata, nessuna modifica al filtro | `test_rc5_preservati.py::test_a_rc4_10_…` | PASS (preservato) |
| A-RC4-11 | eseguibili reali e versioni nel manifest | `core/eseguibili.py` + blocco `eseguibili` nel manifest | `test_rc5_manifest_eseguibili.py` (7 prove) | PASS |
| A-RC4-11 | nessun aggiornamento automatico degli strumenti | `verifica_blocco` produce avvisi, `riscritto: false` | `…::test_un_binario_diverso_e_un_avviso_e_non_una_riscrittura` | PASS |
| A-RC4-02 | `.env` assente ≠ credenziali assenti | tre stati + «non determinabile»; presenza delle chiavi d'ambiente, mai il valore | `test_rc5_installer_verita.py` (3 prove, installer vero in `--verifica`) | PASS |
| A-RC4-02 | nessun segreto nelle evidenze | test che cerca il valore della chiave in **tutti** i file prodotti | `…::test_una_chiave_nell_ambiente_si_vede_senza_stamparla` | PASS |
| Home | motore configurato / disponibile / attivo / ultima inferenza storica | `model_manager._stato_motore` (a livello di modulo, in coda al file) | `test_rc5_revisioni_home.py` (5 prove) | PASS |
| Home | nessuna riconnessione automatica | `riconnessione_automatica: false` nella diagnosi | `…::test_la_configurazione_non_riattiva_nulla` | PASS |
| Revisioni | tre revisioni spiegate, stato dell'export esplicito | `revisioni_export.spiegazione` + `stato_export` | `test_rc5_revisioni_home.py` (2 prove) | PASS |
| F0 | contratto del manifest preservato | nessun campo rimosso: `eseguibili` è aggiuntivo | `test_rc5_preservati.py::test_f0_…` | PASS |
| A | firma istituzionale immutabile | nessuna modifica a `firma_resolver` | `test_rc5_preservati.py::test_il_contratto_a_…` | PASS |
| Accettazione | collaudo cumulativo, **un comando per fase** | `collaudo_cumulativo_3753.sh --fase 0…5` | `test_rc5_collaudo_fasi.py`; fase 0 eseguita: PASS 7 · WARN 2 · FAIL 0 | PASS (strumento) |
| Accettazione | render integrale 625 frame, 1080×1920 25 fps, QC, export, revisioni | `collaudo_render_3753.py --fase 4` | eseguito qui solo su MP4 sintetico (`test_rc5_collaudo_fasi.py`) | **NOT_TESTED sul progetto reale** (media privati assenti) |
| Accettazione | firma montata e verificata | fase 4 voce R12 | — | **NOT_TESTED** (asset `d7d6ebae…` assente in Arena) |
| Accettazione | Teaser01/02 reali | fase 5, voci S1–S5 | — | **NOT_TESTED** (copie non disponibili) |
| Accettazione | nessuna regressione rispetto a RC4 | confronto JUnit nodo per nodo con `c774661` | `06_CONFRONTO_SUITE_E_PACCHETTO.md` | vedi §2 di quel documento |
| Accettazione | ascolto e visione del montaggio | non automatizzabile | — | **NOT_TESTED** (spetta al PO) |
| Accettazione | Mac Intel reale | non disponibile in Arena | harness pronto (fasi 0–5) | **NOT_TESTED** |
| Provenienza clip AI / concept discordante | documentare, non riclassificare | nessuna riclassificazione | `05_ANOMALIE_RESIDUE.md` | NOT_TESTED (nessun dato reale qui) |

## Cosa non è stato dichiarato PASS senza esecuzione

* il montaggio **sul progetto reale** e **sul Mac Intel**: qui le misure girano su
  clip e MP4 prodotti in questo ambiente; il progetto vero lo misura la fase 4;
* la **firma istituzionale montata**: l'asset non è in questa cartella, quindi R12
  è NOT_TESTED;
* **Teaser01/02 reali**: la fase 5 legge lo storyboard; le copie dei due teaser
  vanno indicate dal PO;
* **provider reali** (Gemini/OpenCode): gli stati sono misurati come logica; nessun
  provider è interrogato qui (nessuna rete, nessuna spesa);
* **rollback sull'installazione del PO**: provato solo su copia isolata (fase 2).
