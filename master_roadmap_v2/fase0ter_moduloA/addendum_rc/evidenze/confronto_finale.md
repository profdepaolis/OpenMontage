# Confronto per identità — riesecuzione sul **codice definitivo** (addendum correttivo RC)

PRE = `git archive a68ac49` · HEAD = `git archive` del commit definitivo della 3.7.5.3,
che contiene la correzione di una riga in `agents/production_json.py`.

Confronto **per identità dei test**, non per conteggio: ogni nodo presente in entrambe le suite è confrontato con il proprio esito. SKIP ed ERROR non sono contati come PASS.

## Totali

| Suite | test | PASS | FAIL | ERROR | SKIP |
|---|---|---|---|---|---|
| PRE (`a68ac49`) | 2962 | 2494 | 226 | 52 | 190 |
| HEAD (3.7.5.3) | 3022 | 2587 | 194 | 52 | 189 |

## Per identità

| Voce | Valore |
|---|---|
| test comuni | 2962 |
| test nuovi in HEAD | 60 |
| test spariti | 0 |
| **peggiorati** (PASS → FAIL/ERROR) | **1** |
| migliorati (FAIL/ERROR → PASS) | 33 |

### Peggiorati

* `tests.kora_studio.test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare` — pass → failure

### Migliorati

* `tests.tools.test_elevenlabs_timestamps::test_default_path_is_unchanged`
* `tests.tools.test_elevenlabs_timestamps::test_missing_alignment_fails_loudly`
* `tests.tools.test_elevenlabs_timestamps::test_with_timestamps_calls_endpoint_and_returns_words`
* `tests.tools.test_elevenlabs_timestamps::test_with_timestamps_pcm_output_is_wrapped_as_wav`
* `tests.tools.test_gemini_omni_video::test_gemini_omni_recovery_payload_without_interaction_id_is_schema_valid`
* `tests.tools.test_hyperframes_compose::test_schemas_require_render_runtime_at_the_approval_boundary`
* `tests.tools.test_openai_image_multi_output::test_all_requested_images_are_written`
* `tests.tools.test_openai_image_multi_output::test_artifacts_match_billed_image_count`
* `tests.tools.test_openai_image_multi_output::test_single_image_keeps_exact_output_path`
* `tests.tools.test_provider_oct23::test_bfl_resume_cannot_send_key_to_other_host`
* `tests.tools.test_provider_oct23::test_bfl_resume_does_not_resubmit`
* `tests.tools.test_provider_oct23::test_bfl_string_reference_and_dimension_pair`
* `tests.tools.test_provider_oct23::test_bria_fal_url_edit_maps_instruction`
* `tests.tools.test_provider_oct23::test_catalog_preserves_returned_codec`
* `tests.tools.test_provider_oct23::test_grok_alignment_envelope`
* `tests.tools.test_provider_oct23::test_grok_lite_and_pinned_frame_validation`
* `tests.tools.test_provider_oct23::test_heygen_bad_extension_rejected_before_charge`
* `tests.tools.test_provider_oct23::test_heygen_rate_limit_never_changes_model`
* `tests.tools.test_provider_oct23::test_heygen_stream_wav_containers_are_decoded`
* `tests.tools.test_provider_oct23::test_heygen_truncated_stream_is_failure`
* `tests.tools.test_provider_oct23::test_mai_image_area_rejected_before_post`
* `tests.tools.test_provider_oct23::test_mai_selector_normalizes_controls`
* `tests.tools.test_provider_oct23::test_mai_voice_qualified_name`
* `tests.tools.test_provider_oct23::test_media_inputs_participate_in_cache_identity[tools.analysis.mistral_stt-MistralSTT-audio_path]`
* `tests.tools.test_provider_oct23::test_media_inputs_participate_in_cache_identity[tools.audio.elevenlabs_soundtrack-ElevenLabsSoundtrack-video_paths]`
* `tests.tools.test_provider_oct23::test_media_inputs_participate_in_cache_identity[tools.audio.heygen_catalog_tts-HeyGenCatalogTTS-engine]`
* `tests.tools.test_provider_oct23::test_media_inputs_participate_in_cache_identity[tools.audio.heygen_voice_convert-HeyGenVoiceConvert-audio_path]`
* `tests.tools.test_provider_oct23::test_media_inputs_participate_in_cache_identity[tools.audio.mistral_tts-MistralTTS-reference_audio_path]`
* `tests.tools.test_provider_oct23::test_mistral_tts_decodes_json_audio`
* `tests.tools.test_provider_oct23::test_nano_host_specific_routing`
* `tests.tools.test_provider_oct23::test_new_fal_routes_validate_exact_contracts`
* `tests.tools.test_provider_oct23::test_soundtrack_zip_traversal_rejected`
* `tests.tools.test_provider_oct23::test_v4_uses_dialogue_contract`

## Test nuovi (tutti in HEAD)

| Famiglia | test nuovi | esito |
|---|---|---|
| `test_fase0ter_v11` | 14 | tutti PASS |
| `test_fase0ter_v12` | 7 | tutti PASS |
| `test_fase0ter_v13` | 4 | tutti PASS |
| `test_fase0ter_v14` | 11 | tutti PASS |
| `test_moduloA_v20` | 6 | tutti PASS |
| `test_moduloA_v21` | 9 | tutti PASS |
| `test_moduloA_v22` | 9 | tutti PASS |

## FAIL/ERROR residui in HEAD, per classe di ambiente

* test preesistenti: 246

I 194 FAIL e i 52 ERROR residui sono gli stessi nodi nei due alberi: `ffmpeg` assente nella sandbox, fixture non disponibili, errori di raccolta preesistenti in `tests/tools`, `tests/contracts`, `tests/qa`. Nessuno è stato mascherato con SKIP.

**I due scarti del confronto (33 migliorati, 1 peggiorato) sono spiegati e provati in
`isolamento_test_stato.md`: isolando i test, i due alberi danno lo stesso risultato.**
