# FASE 0 — Risultati comparativi e non regressione

**Documento**: 04 di 09 · **Versione**: 1.0 · **Data**: 20 dicembre 2026
**Confronto**: baseline `c84ee02` (`v3.7.5.2-mac-intel-baseline`) contro HEAD della Fase 0

---

## 1. Metodo

| Voce | Valore |
|---|---|
| Ambiente | **lo stesso** per le due esecuzioni: sandbox Linux, Python 3.11.2, `pytest 9.2.0`, dipendenze di `requirements.txt` |
| Albero baseline | `git archive c84ee02 \| tar -x -C /tmp/om_base` (nessuna modifica al repository, nessun worktree registrato) |
| Comando | `pytest tests/ -q --continue-on-collection-errors --junitxml=…` eseguito prima sulla baseline, poi su HEAD |
| Unità di confronto | **singolo collaudo** (`classname::name`), non il conteggio aggregato |
| Stati | `PASS`, `FAIL`, `ERROR`, `SKIP` — `SKIP` ed `ERROR` **non** sono mai contati come PASS |
| Durata | 869,8 s (baseline) e 870,2 s (HEAD) |

Il mandato riporta come riferimento dell'ambiente operativo Mac i valori
628 PASS / 92 FAIL / 8 ERROR / 33 SKIP. Quei numeri appartengono a un'installazione con
Node, FFmpeg, fontconfig e Media Vault popolato; **in questa sandbox** gli stessi comandi
danno conteggi assoluti diversi (sotto). Il requisito del mandato — «i FAIL/ERROR
preesistenti non devono crescere» e «confronto con identificazione dei singoli test
falliti» — è soddisfatto dal confronto **stesso ambiente**, che è l'unico confronto
metodologicamente valido.

## 2. Esito in una riga

> **0 regressioni.** Nessun collaudo preesistente è peggiorato; 94 collaudi nuovi, tutti
> superati; i collaudi falliti scendono da 166 a 165 e coincidono uno per uno, tranne un
> test instabile che sulla baseline falliva e su HEAD passa.

## 3. Perché la baseline ha 165 collaudi non superati in questa sandbox

Cause, identiche prima e dopo (nessuna introdotta dalla Fase 0):

| Causa | Collaudi | Dettaglio |
|---|---|---|
| `node` non installato | ~95 | `subprocess` riceve `None` come eseguibile: `TypeError: expected str, bytes or os.PathLike object, not NoneType` |
| FFmpeg assente | ~30 | `RuntimeError: FFmpeg non disponibile nel sistema` |
| Fixture multimediali assenti (`mare policoro.mp4`) | ~24 | i test del Media Vault dipendono da file non presenti nella sandbox |
| `fc-list` / fontconfig assente | 7 | misura dei font non disponibile |
| chiavi API non configurate | residui | i test che richiedono credenziali si fermano prima della chiamata |

Sono lacune d'ambiente, non difetti del codice: la Fase 0 non tocca né Node, né FFmpeg,
né i Media Vault (vincolo esplicito del mandato).

---

## 4. Dati integrali

### Conteggi complessivi

| Esecuzione | PASS | FAIL | ERROR | SKIP | Totale |
|---|---|---|---|---|---|
| Baseline `c84ee02` | 3015 | 166 | 20 | 195 | 3396 |
| HEAD `Fase 0` | 3110 | 165 | 20 | 195 | 3490 |

### Confronto per singolo collaudo

- collaudi presenti in entrambe le esecuzioni: **3396**
- collaudi nuovi (solo HEAD): **94**, tutti PASS: **True**
- collaudi peggiorati (PASS/SKIP → FAIL/ERROR): **0**
- collaudi migliorati (FAIL/ERROR → PASS/SKIP): **1**
  - `tests.kora_studio.test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare`: FAIL → PASS (instabile: passa anche da sola sulla baseline, vedi report)
- collaudi falliti solo in HEAD: **0**

### Test falliti per file

| File | Baseline FAIL | Baseline ERROR | HEAD FAIL | HEAD ERROR |
|---|---|---|---|---|
| `` | 0 | 7 | 0 | 7 |
| `tests.contracts.test_atlas_tools` | 1 | 0 | 1 | 0 |
| `tests.contracts.test_character_animation_pipeline` | 1 | 0 | 1 | 0 |
| `tests.contracts.test_dashscope_tools.TestDashscopeRegistryDiscovery` | 1 | 0 | 1 | 0 |
| `tests.contracts.test_hunyuan_cloud_video.TestRegistryDiscovery` | 2 | 0 | 2 | 0 |
| `tests.contracts.test_inworld_tts` | 1 | 0 | 1 | 0 |
| `tests.contracts.test_jimeng_video.TestRegistryDiscovery` | 2 | 0 | 2 | 0 |
| `tests.contracts.test_kling_official_avatar` | 2 | 0 | 2 | 0 |
| `tests.contracts.test_kling_official_core` | 2 | 0 | 2 | 0 |
| `tests.contracts.test_kling_official_image` | 2 | 0 | 2 | 0 |
| `tests.contracts.test_kling_official_video` | 2 | 0 | 2 | 0 |
| `tests.contracts.test_kling_tts` | 2 | 0 | 2 | 0 |
| `tests.contracts.test_phase0_contracts.TestToolRegistry` | 1 | 0 | 1 | 0 |
| `tests.contracts.test_phase1_contracts.TestPhase1ToolDiscovery` | 1 | 0 | 1 | 0 |
| `tests.contracts.test_phase2_contracts.TestCodeSnippetUnit` | 3 | 0 | 3 | 0 |
| `tests.contracts.test_phase2_contracts.TestPhase2ErrorHandling` | 1 | 0 | 1 | 0 |
| `tests.contracts.test_phase2_contracts.TestPhase2ToolContracts` | 2 | 0 | 2 | 0 |
| `tests.contracts.test_phase2_contracts.TestPhase2ToolDiscovery` | 1 | 0 | 1 | 0 |
| `tests.contracts.test_phase3_contracts.TestCapabilityMetadata` | 1 | 0 | 1 | 0 |
| `tests.contracts.test_pika_video.TestDiscoveryAndStatus` | 1 | 0 | 1 | 0 |
| `tests.contracts.test_pika_video.TestSelectorRouting` | 0 | 5 | 0 | 5 |
| `tests.contracts.test_seedance_ark_video.TestInputSafety` | 1 | 0 | 1 | 0 |
| `tests.contracts.test_seedance_ark_video.TestOfficialCostFormula` | 1 | 0 | 1 | 0 |
| `tests.contracts.test_wan_video.TestContract` | 1 | 0 | 1 | 0 |
| `tests.kora_studio.test_brand_and_vault` | 2 | 0 | 2 | 0 |
| `tests.kora_studio.test_pipeline_and_api` | 1 | 0 | 1 | 0 |
| `tests.kora_studio.test_providers_and_cost` | 8 | 0 | 8 | 0 |
| `tests.kora_studio.test_qc_logo_payoff` | 0 | 8 | 0 | 8 |
| `tests.kora_studio.test_upgrade_2_acceptance` | 3 | 0 | 3 | 0 |
| `tests.kora_studio.test_v28_cinematic_intelligence` | 4 | 0 | 4 | 0 |
| `tests.kora_studio.test_v31_engine_connect_and_variety` | 7 | 0 | 7 | 0 |
| `tests.kora_studio.test_v35_renderer_motion` | 1 | 0 | 1 | 0 |
| `tests.kora_studio.test_v35_scene_production` | 1 | 0 | 1 | 0 |
| `tests.kora_studio.test_v361_ai_pipeline` | 1 | 0 | 1 | 0 |
| `tests.kora_studio.test_v362_media_sources` | 2 | 0 | 2 | 0 |
| `tests.kora_studio.test_v363_render_speed` | 2 | 0 | 2 | 0 |
| `tests.kora_studio.test_v364_caption_coherence` | 5 | 0 | 5 | 0 |
| `tests.kora_studio.test_v366_audio_timeline` | 12 | 0 | 12 | 0 |
| `tests.kora_studio.test_v367_speech_sync` | 13 | 0 | 13 | 0 |
| `tests.kora_studio.test_v368_sync_regression` | 13 | 0 | 13 | 0 |
| `tests.kora_studio.test_v369_editorial_captions` | 5 | 0 | 5 | 0 |
| `tests.kora_studio.test_v36_consolidation` | 4 | 0 | 4 | 0 |
| `tests.kora_studio.test_v370_preflight_qc` | 5 | 0 | 5 | 0 |
| `tests.kora_studio.test_v371_contrast_signature` | 1 | 0 | 1 | 0 |
| `tests.kora_studio.test_v3742_tipografia_manuale` | 1 | 0 | 1 | 0 |
| `tests.kora_studio.test_v3743_pipeline` | 1 | 0 | 1 | 0 |
| `tests.kora_studio.test_v374_revisioni_cestino` | 1 | 0 | 0 | 0 |
| `tests.tools.test_3d_asset_generation` | 1 | 0 | 1 | 0 |
| `tests.tools.test_azure_stt.TestDiscovery` | 2 | 0 | 2 | 0 |
| `tests.tools.test_azure_tts.TestDiscovery` | 2 | 0 | 2 | 0 |
| `tests.tools.test_bmts_lite` | 1 | 0 | 1 | 0 |
| `tests.tools.test_code_snippet_cache_identity` | 4 | 0 | 4 | 0 |
| `tests.tools.test_diagram_gen` | 1 | 0 | 1 | 0 |
| `tests.tools.test_documentary_governance` | 1 | 0 | 1 | 0 |
| `tests.tools.test_export_bundle` | 1 | 0 | 1 | 0 |
| `tests.tools.test_fal_elevenlabs_music` | 1 | 0 | 1 | 0 |
| `tests.tools.test_fal_elevenlabs_tts` | 1 | 0 | 1 | 0 |
| `tests.tools.test_fish_audio_tts.TestSelectorRouting` | 1 | 0 | 1 | 0 |
| `tests.tools.test_gemini_omni_video` | 2 | 0 | 2 | 0 |
| `tests.tools.test_hunyuan_image` | 1 | 0 | 1 | 0 |
| `tests.tools.test_hyperframes_compose` | 7 | 0 | 7 | 0 |
| `tests.tools.test_minicut_media` | 2 | 0 | 2 | 0 |
| `tests.tools.test_minicut_music_fit` | 1 | 0 | 1 | 0 |
| `tests.tools.test_minicut_sfx` | 1 | 0 | 1 | 0 |
| `tests.tools.test_minicut_upscale` | 1 | 0 | 1 | 0 |
| `tests.tools.test_minimax_video` | 1 | 0 | 1 | 0 |
| `tests.tools.test_music_library` | 1 | 0 | 1 | 0 |
| `tests.tools.test_new_video_model_support` | 1 | 0 | 1 | 0 |
| `tests.tools.test_sora_video` | 1 | 0 | 1 | 0 |
| `tests.tools.test_threejs_world` | 1 | 0 | 1 | 0 |
| `tests.tools.test_video_selector_routing` | 5 | 0 | 5 | 0 |

### Elenco integrale dei collaudi non superati in HEAD

_Nessuno SKIP o ERROR è conteggiato come PASS._

**FAIL (165)**

- `tests.contracts.test_atlas_tools::test_registry_discovers_atlas_tools`
- `tests.contracts.test_character_animation_pipeline::test_character_tools_discover_in_registry`
- `tests.contracts.test_dashscope_tools.TestDashscopeRegistryDiscovery::test_all_three_tools_discoverable`
- `tests.contracts.test_hunyuan_cloud_video.TestRegistryDiscovery::test_discoverable`
- `tests.contracts.test_hunyuan_cloud_video.TestRegistryDiscovery::test_distinct_from_local_hunyuan_tool`
- `tests.contracts.test_inworld_tts::test_selector_can_choose_inworld`
- `tests.contracts.test_jimeng_video.TestRegistryDiscovery::test_discoverable`
- `tests.contracts.test_jimeng_video.TestRegistryDiscovery::test_distinct_from_other_minimax_tools`
- `tests.contracts.test_kling_official_avatar::test_registry_discovers_kling_avatar`
- `tests.contracts.test_kling_official_avatar::test_registry_discovers_kling_lip_sync`
- `tests.contracts.test_kling_official_core::test_elements_helper_read_only_endpoints_do_not_enter_registry`
- `tests.contracts.test_kling_official_core::test_phase3_does_not_register_audio_or_video_effect_tools`
- `tests.contracts.test_kling_official_image::test_image_selector_prefers_official_provider`
- `tests.contracts.test_kling_official_image::test_registry_discovers_kling_official_image`
- `tests.contracts.test_kling_official_video::test_registry_discovers_kling_official_video`
- `tests.contracts.test_kling_official_video::test_video_selector_prefers_official_provider_without_fal_upload`
- `tests.contracts.test_kling_tts::test_registry_discovers_kling_tts`
- `tests.contracts.test_kling_tts::test_tts_selector_prefers_kling_official`
- `tests.contracts.test_phase0_contracts.TestToolRegistry::test_support_envelope`
- `tests.contracts.test_phase1_contracts.TestPhase1ToolDiscovery::test_all_phase1_tools_discoverable`
- `tests.contracts.test_phase2_contracts.TestCodeSnippetUnit::test_render_different_themes`
- `tests.contracts.test_phase2_contracts.TestCodeSnippetUnit::test_render_python`
- `tests.contracts.test_phase2_contracts.TestCodeSnippetUnit::test_render_with_title`
- `tests.contracts.test_phase2_contracts.TestPhase2ErrorHandling::test_image_selector_no_provider`
- `tests.contracts.test_phase2_contracts.TestPhase2ToolContracts::test_dry_run_returns_dict[ImageSelector]`
- `tests.contracts.test_phase2_contracts.TestPhase2ToolContracts::test_get_info_returns_valid_dict[ImageSelector]`
- `tests.contracts.test_phase2_contracts.TestPhase2ToolDiscovery::test_all_phase2_tools_discoverable`
- `tests.contracts.test_phase3_contracts.TestCapabilityMetadata::test_registry_catalog_views`
- `tests.contracts.test_pika_video.TestDiscoveryAndStatus::test_registry_discovers_tool`
- `tests.contracts.test_seedance_ark_video.TestInputSafety::test_short_local_audio_never_reaches_network`
- `tests.contracts.test_seedance_ark_video.TestOfficialCostFormula::test_valid_audio_data_uri_reaches_mocked_create`
- `tests.contracts.test_wan_video.TestContract::test_registry_discovers_tool`
- `tests.kora_studio.test_brand_and_vault::test_brand_brain_versioning_rollback_and_palette`
- `tests.kora_studio.test_brand_and_vault::test_media_vault_immutability_dedup_and_semantic_search`
- `tests.kora_studio.test_pipeline_and_api::test_api_endpoints_and_full_e2e_reel_production`
- `tests.kora_studio.test_providers_and_cost::test_creative_director_generates_3_distinct_concepts_and_anti_repetition`
- `tests.kora_studio.test_providers_and_cost::test_dynamic_scene_count_sync_and_hyperframes_captions`
- `tests.kora_studio.test_providers_and_cost::test_elevenlabs_free_plan_switches_to_own_premade_voice`
- `tests.kora_studio.test_providers_and_cost::test_elevenlabs_plan_block_without_premade_gives_actionable_error`
- `tests.kora_studio.test_providers_and_cost::test_elevenlabs_reason_preservation_and_full_hyperframes_api`
- `tests.kora_studio.test_providers_and_cost::test_gemini_invalid_key_produces_readable_error`
- `tests.kora_studio.test_providers_and_cost::test_provider_manager_registry_and_zero_spend_selection`
- `tests.kora_studio.test_providers_and_cost::test_voice_director_never_reuses_old_recording_for_new_script`
- `tests.kora_studio.test_upgrade_2_acceptance::test_scenario_10_export_and_real_video_verification`
- `tests.kora_studio.test_upgrade_2_acceptance::test_scenario_12_manual_elevenlabs_voiceover_roundtrip`
- `tests.kora_studio.test_upgrade_2_acceptance::test_scenario_5_brando_tiziana_two_voice_mode`
- `tests.kora_studio.test_v28_cinematic_intelligence::test_editor_really_consumes_the_shot_plan`
- `tests.kora_studio.test_v28_cinematic_intelligence::test_preview_api_flow_and_vision_endpoints`
- `tests.kora_studio.test_v28_cinematic_intelligence::test_preview_manifest_has_all_card_elements_and_cache`
- `tests.kora_studio.test_v28_cinematic_intelligence::test_single_scene_revision_keeps_other_scenes`
- `tests.kora_studio.test_v31_engine_connect_and_variety::test_connect_gemini_does_not_switch_the_creative_engine`
- `tests.kora_studio.test_v31_engine_connect_and_variety::test_connect_gemini_rejects_empty_key`
- `tests.kora_studio.test_v31_engine_connect_and_variety::test_connect_gemini_reports_invalid_key_without_activating`
- `tests.kora_studio.test_v31_engine_connect_and_variety::test_connect_options_lists_real_engines`
- `tests.kora_studio.test_v31_engine_connect_and_variety::test_deterministic_concepts_rotate_and_never_repeat_a_hook`
- `tests.kora_studio.test_v31_engine_connect_and_variety::test_reel_script_variants_rotate_for_same_theme`
- `tests.kora_studio.test_v31_engine_connect_and_variety::test_voiceover_is_substantial`
- `tests.kora_studio.test_v35_renderer_motion::test_rendered_clip_changes_with_intensity`
- `tests.kora_studio.test_v35_scene_production::test_single_scene_preview_is_low_res_and_labelled`
- `tests.kora_studio.test_v361_ai_pipeline::test_full_pipeline_with_stub_cli`
- `tests.kora_studio.test_v362_media_sources::test_engine_inventory_is_honest`
- `tests.kora_studio.test_v362_media_sources::test_engine_test_route_really_executes`
- `tests.kora_studio.test_v363_render_speed::test_render_reel_records_time_and_preset`
- `tests.kora_studio.test_v363_render_speed::test_render_timeout_gives_actionable_italian_error`
- `tests.kora_studio.test_v364_caption_coherence::test_delivery_block_message_is_not_duplicated`
- `tests.kora_studio.test_v364_caption_coherence::test_divergent_text_blocks_with_scene_numbers_and_repair_hint`
- `tests.kora_studio.test_v364_caption_coherence::test_message_with_different_subject_still_blocks`
- `tests.kora_studio.test_v364_caption_coherence::test_paraphrased_subtitle_is_a_warning_not_a_block`
- `tests.kora_studio.test_v364_caption_coherence::test_shortened_subtitle_is_a_warning_not_a_block`
- `tests.kora_studio.test_v366_audio_timeline::test_api_timeline_rebuild_transcript_and_verify`
- `tests.kora_studio.test_v366_audio_timeline::test_asr_unavailable_does_not_invent_text`
- `tests.kora_studio.test_v366_audio_timeline::test_cues_follow_word_timings_not_uniform_split`
- `tests.kora_studio.test_v366_audio_timeline::test_frames_are_exact_and_keep_seconds`
- `tests.kora_studio.test_v366_audio_timeline::test_manual_edit_rebuilds_words_and_cues`
- `tests.kora_studio.test_v366_audio_timeline::test_qc_blocks_when_voice_is_cut`
- `tests.kora_studio.test_v366_audio_timeline::test_qc_marks_estimated_alignment_as_not_verified`
- `tests.kora_studio.test_v366_audio_timeline::test_qc_without_timeline_declares_not_measured`
- `tests.kora_studio.test_v366_audio_timeline::test_subtitle_files_share_the_same_timings`
- `tests.kora_studio.test_v366_audio_timeline::test_uploaded_voiceover_builds_declared_manifest_and_timeline`
- `tests.kora_studio.test_v366_audio_timeline::test_voice_longer_than_reel_is_refused_not_cut`
- `tests.kora_studio.test_v366_audio_timeline::test_words_stay_inside_measured_speech_regions`
- `tests.kora_studio.test_v367_speech_sync::test_api_asr_mode_without_engine_declares_unavailable`
- `tests.kora_studio.test_v367_speech_sync::test_api_rebuild_estimated_mode_is_declared`
- `tests.kora_studio.test_v367_speech_sync::test_caption_timings_come_from_transcript_segments`
- `tests.kora_studio.test_v367_speech_sync::test_editorial_caption_is_marked_as_such`
- `tests.kora_studio.test_v367_speech_sync::test_editorial_mode_keeps_subtitles`
- `tests.kora_studio.test_v367_speech_sync::test_forced_alignment_label_is_not_verified`
- `tests.kora_studio.test_v367_speech_sync::test_offset_beyond_reel_is_declared_not_hidden`
- `tests.kora_studio.test_v367_speech_sync::test_offset_shifts_words_segments_and_cues[0.0]`
- `tests.kora_studio.test_v367_speech_sync::test_offset_shifts_words_segments_and_cues[0.1]`
- `tests.kora_studio.test_v367_speech_sync::test_offset_shifts_words_segments_and_cues[0.25]`
- `tests.kora_studio.test_v367_speech_sync::test_offset_shifts_words_segments_and_cues[0.5]`
- `tests.kora_studio.test_v367_speech_sync::test_transcript_updates_scene_text_but_not_locked_scenes`
- `tests.kora_studio.test_v367_speech_sync::test_upload_without_script_does_not_pretend_to_transcribe`
- `tests.kora_studio.test_v368_sync_regression::test_asr_words_are_verified_and_counted`
- `tests.kora_studio.test_v368_sync_regression::test_forced_aligned_words_are_not_verified`
- `tests.kora_studio.test_v368_sync_regression::test_locked_scene_caption_is_not_rewritten`
- `tests.kora_studio.test_v368_sync_regression::test_offset_is_consistent_everywhere[0.0]`
- `tests.kora_studio.test_v368_sync_regression::test_offset_is_consistent_everywhere[0.1]`
- `tests.kora_studio.test_v368_sync_regression::test_offset_is_consistent_everywhere[0.25]`
- `tests.kora_studio.test_v368_sync_regression::test_offset_is_consistent_everywhere[0.5]`
- `tests.kora_studio.test_v368_sync_regression::test_real_kora_mp3_import_preserves_audio_and_marks_unverified[voce_brando.mp3]`
- `tests.kora_studio.test_v368_sync_regression::test_real_kora_mp3_import_preserves_audio_and_marks_unverified[voce_tiziana.mp3]`
- `tests.kora_studio.test_v368_sync_regression::test_script_mode_calls_asr_and_forces_alignment`
- `tests.kora_studio.test_v368_sync_regression::test_script_mode_reports_mismatched_words`
- `tests.kora_studio.test_v368_sync_regression::test_script_mode_without_asr_declares_estimated`
- `tests.kora_studio.test_v368_sync_regression::test_uploaded_voiceover_keeps_asr_when_script_is_given`
- `tests.kora_studio.test_v369_editorial_captions::test_creative_caption_is_not_overwritten_by_the_transcript`
- `tests.kora_studio.test_v369_editorial_captions::test_declared_editorial_captions_are_declared_not_blocking`
- `tests.kora_studio.test_v369_editorial_captions::test_default_is_faithful_and_blocks_with_two_remedies`
- `tests.kora_studio.test_v369_editorial_captions::test_faithful_caption_still_follows_the_spoken_text`
- `tests.kora_studio.test_v369_editorial_captions::test_timeline_built_as_editorial_replaces_transcript_cues`
- `tests.kora_studio.test_v36_consolidation::test_qc_audio_checks_are_not_applicable_for_silent_export`
- `tests.kora_studio.test_v36_consolidation::test_qc_marks_sync_not_applicable_without_voiceover`
- `tests.kora_studio.test_v36_consolidation::test_qc_measures_real_loudness`
- `tests.kora_studio.test_v36_consolidation::test_thumbnail_of_a_video_asset_uses_first_frame`
- `tests.kora_studio.test_v370_preflight_qc::test_preflight_blocca_il_file_sparito`
- `tests.kora_studio.test_v370_preflight_qc::test_preflight_blocca_la_scena_senza_materiale`
- `tests.kora_studio.test_v370_preflight_qc::test_preflight_blocca_voiceover_richiesto_senza_file`
- `tests.kora_studio.test_v370_preflight_qc::test_preflight_con_senza_audio_non_chiede_voce_ne_musica`
- `tests.kora_studio.test_v370_preflight_qc::test_preflight_ok_con_materiali_presenti`
- `tests.kora_studio.test_v371_contrast_signature::test_preflight_considera_generabile_il_voiceover_con_voice_id`
- `tests.kora_studio.test_v3742_tipografia_manuale::test_anteprima_manuale_su_fondo_chiaro_senza_velo`
- `tests.kora_studio.test_v3743_pipeline::test_l_anteprima_disegna_gli_override_e_si_invalida_quando_cambiano`
- `tests.tools.test_3d_asset_generation::test_registry_discovers_separate_3d_capabilities`
- `tests.tools.test_azure_stt.TestDiscovery::test_capability_routing`
- `tests.tools.test_azure_stt.TestDiscovery::test_discoverable`
- `tests.tools.test_azure_tts.TestDiscovery::test_capability_routing`
- `tests.tools.test_azure_tts.TestDiscovery::test_discoverable`
- `tests.tools.test_bmts_lite::test_schema_and_registry_expose_a_reference_free_local_tool`
- `tests.tools.test_code_snippet_cache_identity::test_code_card_destination_only_change_remains_cache_hit`
- `tests.tools.test_code_snippet_cache_identity::test_presentation_changes_match_uncached_producer[change0]`
- `tests.tools.test_code_snippet_cache_identity::test_presentation_changes_match_uncached_producer[change1]`
- `tests.tools.test_code_snippet_cache_identity::test_presentation_changes_match_uncached_producer[change2]`
- `tests.tools.test_diagram_gen::test_provider_menu_summary_warns_when_mermaid_is_missing`
- `tests.tools.test_documentary_governance::test_provider_menu_preserves_tool_discovery_metadata`
- `tests.tools.test_export_bundle::test_registry_discovers_export_bundle`
- `tests.tools.test_fal_elevenlabs_music::test_registry_discovers_provider`
- `tests.tools.test_fal_elevenlabs_tts::test_registry_discovers_fal_tts`
- `tests.tools.test_fish_audio_tts.TestSelectorRouting::test_selector_call_with_model_id_and_voice_id_reaches_fish_audio`
- `tests.tools.test_gemini_omni_video::test_gemini_omni_is_discovered_as_video_provider`
- `tests.tools.test_gemini_omni_video::test_gemini_omni_is_routed_by_video_selector`
- `tests.tools.test_hunyuan_image::test_hunyuan_image_is_discovered_by_registry`
- `tests.tools.test_hyperframes_compose::test_provider_menu_summary_deduplicates_providers_across_buckets`
- `tests.tools.test_hyperframes_compose::test_provider_menu_summary_is_cp1252_safe`
- `tests.tools.test_hyperframes_compose::test_provider_menu_summary_returns_expected_shape`
- `tests.tools.test_hyperframes_compose::test_run_final_review_includes_transcript_comparison_section`
- `tests.tools.test_hyperframes_compose::test_runtime_check_fails_when_npm_package_unresolvable`
- `tests.tools.test_hyperframes_compose::test_runtime_swap_detected_flips_when_proposal_packet_disagrees`
- `tests.tools.test_hyperframes_compose::test_runtime_swap_detected_stays_false_when_proposal_matches`
- `tests.tools.test_minicut_media::test_each_capability_is_discovered_under_one_provider`
- `tests.tools.test_minicut_media::test_selectors_route_to_minicut`
- `tests.tools.test_minicut_music_fit::test_minicut_music_is_discovered_as_free_local_music_provider`
- `tests.tools.test_minicut_sfx::test_minicut_sfx_is_discovered_as_sound_effects_provider`
- `tests.tools.test_minicut_upscale::test_minicut_upscale_is_found_next_to_local_upscale`
- `tests.tools.test_minimax_video::test_minimax_video_is_discovered_as_direct_provider`
- `tests.tools.test_music_library::test_registry_discovers_music_library`
- `tests.tools.test_new_video_model_support::test_fal_gemini_omni_and_minimax_h3_are_discovered_and_submit`
- `tests.tools.test_sora_video::test_sora_video_is_discovered_as_openai_video_provider`
- `tests.tools.test_threejs_world::test_threejs_world_contract_and_registry_discovery`
- `tests.tools.test_video_selector_routing::test_fallback_excludes_image_selector_for_image_to_video`
- `tests.tools.test_video_selector_routing::test_fallback_excludes_image_selector_for_reference_to_video`
- `tests.tools.test_video_selector_routing::test_fallback_keeps_image_selector_for_text_to_video`
- `tests.tools.test_video_selector_routing::test_no_image_keeps_text_to_video`
- `tests.tools.test_video_selector_routing::test_static_fallback_tools_property_still_lists_image_selector`

**ERROR (20)**

- `::tests.contracts.test_agent_skill_pointers`
- `::tests.contracts.test_skill_execute_examples`
- `::tests.qa.test_04_audio_mix`
- `::tests.qa.test_05_video_compose`
- `::tests.qa.test_06_video_stitch`
- `::tests.qa.test_08_end_to_end`
- `::tests.tools.test_explicit_route_open_model`
- `tests.contracts.test_pika_video.TestSelectorRouting::test_explicit_route_by_tool_and_model`
- `tests.contracts.test_pika_video.TestSelectorRouting::test_ranked_for_each_operation[image_to_video]`
- `tests.contracts.test_pika_video.TestSelectorRouting::test_ranked_for_each_operation[reference_to_video]`
- `tests.contracts.test_pika_video.TestSelectorRouting::test_ranked_for_each_operation[text_to_video]`
- `tests.contracts.test_pika_video.TestSelectorRouting::test_selector_passes_local_frame_through_without_fal`
- `tests.kora_studio.test_qc_logo_payoff::test_chiusura_con_copia_del_logo_passa_comunque`
- `tests.kora_studio.test_qc_logo_payoff::test_logo_canonico_e_quello_del_brand`
- `tests.kora_studio.test_qc_logo_payoff::test_payoff_nel_sottotitolo_continua_a_passare`
- `tests.kora_studio.test_qc_logo_payoff::test_payoff_nella_voce_passa`
- `tests.kora_studio.test_qc_logo_payoff::test_senza_payoff_il_controllo_fallisce_e_dice_cosa_fare`
- `tests.kora_studio.test_qc_logo_payoff::test_senza_scena_di_chiusura_il_controllo_fallisce`
- `tests.kora_studio.test_qc_logo_payoff::test_teaser_muto_con_payoff_nei_testi_a_schermo_passa`
- `tests.kora_studio.test_qc_logo_payoff::test_una_copia_piu_recente_non_prende_il_posto_del_logo`


---

## 5. Nota sul collaudo instabile

`tests/kora_studio/test_v374_revisioni_cestino.py::test_un_progetto_in_produzione_non_si_puo_cestinare`
è passato da FAIL (baseline, suite completa) a PASS (HEAD, suite completa). Non dipende
dalla Fase 0: eseguito **da solo** sulla baseline dà `10 passed in 16.07s`, su HEAD
`10 passed in 15.86s`. È un test dipendente dall'ordine e dallo stato lasciato da altri
test nella cartella dati, non dal codice introdotto qui. È registrato nel
`05_REGISTRO_ANOMALIE_RESIDUE.md` come anomalia preesistente da stabilizzare.

## 6. Cosa NON è stato fatto

* Nessun test esistente è stato modificato, disattivato, marcato `xfail` o reso
  condizionale.
* Nessun `SKIP` è stato trasformato in `PASS`.
* Non è stata cambiata la configurazione di `pytest`, né aggiunto un `conftest` che
  alteri la raccolta.
* I 7 errori di raccolta (`tests/qa/*`, `tests/contracts/*`, `tests/tools/*`) sono
  preesistenti e identici nelle due esecuzioni: dipendono da FFmpeg e Node assenti.
