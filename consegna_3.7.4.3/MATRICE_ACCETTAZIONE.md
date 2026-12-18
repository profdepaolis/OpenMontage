# Matrice di accettazione — KORA Studio 3.7.4.3

Criterio generale: una correzione è accettata solo se **il difetto è stato
riprodotto** prima, e se esiste una prova che fallisce senza la correzione e
passa con essa. Le prove automatiche sono in `tests/kora_studio/test_v3743_pipeline.py`
(11 prove) e in `collaudo_3743.py` (13 controlli dagli endpoint).

## A. Le cinque priorità del mandato

| # | Priorità | Prova | Esito sandbox |
|---|---|---|---|
| 1 | **Override tipografici nella produzione FFmpeg** | `test_override_di_scena_arrivano_al_disegnatore` (70 px nel disegnatore vs 60 del default, PNG più alto); `test_il_montaggio_da_interfaccia_riceve_gli_argomenti_dello_studio`; collaudo #2, #3, #11, #13 | ✓ |
| 2 | **Preferenze e invalidazione della cache** | `test_chiave_della_clip_ignora_i_testi_e_segue_il_resto`; `test_impronta_anteprima_cambia_con_la_tipografia`; collaudo #4, #5 | ✓ |
| 3 | **Firma sonora indipendente dalla narrazione** | `test_firma_montata_anche_senza_voce` (voce spenta, firma montabile, `chiamate_api: 0`, SHA dichiarato); collaudo #10, #12 | ✓ |
| 4 | **Tracciabilità di revisioni ed esportazioni** | `test_scheda_di_esportazione_dichiara_revisione_e_versione`; `test_l_archivio_dichiara_la_revisione`; `test_la_scheda_dice_perche_i_sottotitoli_sono_vuoti`; collaudo #7, #8, #9 | ✓ |
| 5 | **Verifica dagli endpoint reali** | `test_preferenze_e_firma_visibili_negli_endpoint`; `test_l_anteprima_disegna_gli_override_e_si_invalida_quando_cambiano`; collaudo #1–#13 | ✓ |

## B. Vincoli non negoziabili

| Vincolo | Verifica | Esito |
|---|---|---|
| Partire **solo** dalla 3.7.4.2 | `git merge-base` / base `861a494`, tag `v3.7.4.2` | ✓ |
| Firma sonora ufficiale preservata | SHA-256 atteso `d7d6ebae…52b2` invariato nel codice e nel contratto (`sonic_signature.SHA256_UFFICIALE`); il collaudo usa un tono di prova e lo dichiara | ✓ |
| **Zero** nuove chiamate Cartesia | `firma_per_piano` → `risolvi_per_reel(client=None)`, `chiamate_api: 0` nel piano e nel manifest; nessuna generazione vocale attiva | ✓ |
| Nessuna riscrittura dell'editor | solo funzioni aggiunte o parametri: `preferenze.py` nuovo, nessun file rimosso, nessuna funzione pubblica cambiata di firma | ✓ |
| Nessuna cancellazione di progetti o materiali | il collaudo lavora in una cartella temporanea; `kora_data/` non è toccato | ✓ |
| Nessuna installazione sul Mac senza approvazione | l'installer richiede `--applica`; `--verifica` non modifica nulla | ✓ |
| Deposito solo nella cartella `1UGouN_…` | vedi `LINK_DRIVE.md` | ✓ (zip caricato lì) |

## C. Funzioni che non dovevano rompersi

| Area | Prova | Esito |
|---|---|---|
| Testi a schermo e contrasto | `test_v370_screen_texts.py`, `test_v371_contrast_signature.py` | ✓ 100% |
| Typography Studio manuale (3.7.4.2) | `test_v3742_tipografia_manuale.py` | ✓ 20/20 |
| Cache e revisioni (3.7.3) | `test_v373_cache_revisione.py` | ✓ |
| Sicurezza audio / firma (3.7.0) | `test_v370_audio_safety.py` | ✓ |
| Import del Reel (kora-reel/2) | `test_reel_import.py` | ✓ |
| Suite completa | `pytest tests/kora_studio` | 665 passati · 5 falliti · 5 saltati |

I 5 fallimenti sono **d'ambiente**, non di codice:

| Test | Perché |
|---|---|
| `test_qc_counts_exact_frames_and_never_estimates` | richiede `ffprobe` (assente nella sandbox) |
| `test_api_endpoints_and_full_e2e_reel_production` | idem (`health["ffprobe"]`) |
| `test_scenario_10_export_and_real_video_verification` | idem («Verifica esatta dei fotogrammi») |
| `test_preview_manifest_has_all_card_elements_and_cache` | idem |
| `test_provider_manager_registry_and_zero_spend_selection` | provider locale (Ollama) non in esecuzione |

Sul Mac `ffprobe` è presente: lì questi cinque vanno riqualificati (comando in
[`ROLLBACK.md`](ROLLBACK.md) §4).

## D. Cosa resta aperto — da chiudere sul Mac dell'utente

1. **Il collaudo reale**: sul progetto `prj_5a32d5e07a`, con la firma ufficiale
   (`d7d6ebae…`), verificare a orecchio e a fotogramma che il Reel contenga la
   tipografia del pannello e la firma sonora.
2. **Il confronto visivo** fra il pannello e il video finale, sul progetto vero
   (nella sandbox è stato fatto su una ricostruzione fedele, non sull'originale).
3. **La qualificazione dei 5 test d'ambiente** (sopra).
4. **`project_timeline.json`**: il motore non lo scrive in questa versione. La
   scheda lo dichiara (`sottotitoli.cues: null` + nota) invece di produrre artefatti
   vuoti in silenzio. Se si vuole il sync parola per parola, serve un passo di
   allineamento: è una funzione nuova, non una correzione — non è stata aggiunta
   qui per non allargare il perimetro.
