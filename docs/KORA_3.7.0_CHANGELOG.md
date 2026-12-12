# KORA STUDIO 3.7.0 — Production Engine

**Data:** 12 dicembre 2026
**Base:** 3.6.23 (commit `a827639`)
**Tipo:** consolidamento del motore di produzione (nessuna ricostruzione, nessuna perdita di dati)

---

## Cosa cambia per chi usa KORA

1. **I testi a schermo ora si vedono nel video.** Prima erano validati e conservati, ma il montaggio non li disegnava. Ora ogni testo esce con posizione, font, dimensione, colore, allineamento, spaziatura, opacità e dissolvenze, anche senza voiceover.
2. **Nessun Reel esce più muto per sbaglio.** Se non c'è nessuna sorgente audio reale e il silenzio non è dichiarato, la produzione si ferma con il motivo. Se il mix esce comunque silenzioso, viene misurato e bloccato.
3. **Il controllo qualità dice la verità.** Ogni controllo ha un esito: PASS, FAIL, WARNING o NOT TESTED. Un controllo non eseguito non è un PASS.
4. **Produzione da JSON senza agenti creativi.** Un Reel progettato fuori da KORA viene solo prodotto: nessuna rigenerazione di concept, storyboard, testi, materiali o durata.
5. **Preflight prima del render.** Materiali, durata, testi, audio e logo vengono verificati prima di montare: niente dieci minuti di CPU per fallire alla fine.
6. **Cartesia con un solo client serio.** Errori tipizzati, retry controllati, cache SHA-256, scrittura atomica, verifica della durata, diagnostica e anteprima.
7. **Errore 02 chiuso.** `narrative_arc` e `visual_mood` accettano liste e diventano frasi, senza perdere contenuto né ordine; un concept rotto non porta via gli altri.

---

## Dettaglio tecnico

### Nuovi moduli

| File | Ruolo |
|---|---|
| `kora_studio/concept_text.py` | coercizione sicura lista→stringa per i campi testuali dei concept |
| `kora_studio/agents/cartesia_client.py` | adapter Cartesia unico (HTTP, retry, cache, errori, durata) |
| `kora_studio/agents/audio_qc.py` | misura reale dell'audio: stream, durata, LUFS/RMS, picco, silenzio, clip, sincronia |
| `kora_studio/agents/text_overlay.py` | PNG RGBA dei testi + filtri FFmpeg (dissolvenze, slide) |
| `kora_studio/agents/reel_qc.py` | controllo qualità con PASS / FAIL / WARNING / NOT TESTED |
| `kora_studio/agents/production_json.py` | preflight + pipeline «motore» da JSON (`preflight`, `produci_da_json`) |
| `tools/render_reel_json.py` | produzione da riga di comando di un Reel `kora-reel/2` |

### File modificati

| File | Modifica |
|---|---|
| `kora_studio/db/models.py` | validatori `mode="before"` sui campi testuali e sulle liste di `CreativeConcept` |
| `kora_studio/agents/creative_director.py` | normalizzazione del payload, validazione per singolo concept, recupero degli elementi validi, **un** retry correttivo, prompt allineato allo schema |
| `kora_studio/agents/cartesia_tts.py` | la sintesi e l'elenco voci passano dall'adapter; nuova `diagnostica()`; rimossa la chiamata HTTP diretta |
| `kora_studio/agents/sound_designer.py` | `MixAudioVuoto`: rifiuto del mix vuoto e del mix silenzioso; verifica post-render; alias SFX dichiarati (`mare`→`onde`); volumi ambienti dal JSON |
| `kora_studio/agents/cinematic_editor.py` | overlay dei `testi_schermo` nel montaggio; parametro `screen_texts`; referto dei testi disegnati |
| `kora_studio/agents/quality_controller.py` | invariato nella logica; il nuovo QC convive e riporta esiti espliciti |
| `kora_studio/reel_spec.py` | limiti di render aggiornati alla realtà (i testi ora sono resi) |
| `kora_studio/api/app.py` | versione **3.7.0**; `POST /api/reel/{id}/preflight`; `POST /api/reel/{id}/produzione` |
| `docs/KORA-Studio-ChatGPT-Reel-Spec-v2.md` | §5 riscritta (cosa è importato / cosa è reso), §12 stato reale, nuove §13 e §14 |

### Nuovi test

| File | Test |
|---|---|
| `tests/kora_studio/test_v370_concept_normalization.py` | 15 |
| `tests/kora_studio/test_v370_cartesia_adapter.py` | 27 |
| `tests/kora_studio/test_v370_audio_safety.py` | 11 |
| `tests/kora_studio/test_v370_screen_texts.py` | 13 |
| `tests/kora_studio/test_v370_preflight_qc.py` | 14 |

---

## Compatibilità

- **Database**: nessuna migrazione. Schema e tabelle restano quelli della 3.6.23.
- **Progetti esistenti**: intatti. I nuovi campi sono facoltativi con default innocui.
- **Media Vault**: intatto. Nessun file rinominato, nessun logo rigenerato.
- **Protocolli**: `kora-reel/1` e `kora-reel/2` restano validi; i testi prima ignorati dal render ora compaiono.
- **Motori TTS**: ElevenLabs, Kokoro e gli altri restano al loro posto. **Nessuna dismissione** è stata eseguita: la decisione richiede il collaudo positivo di Cartesia con una chiave reale, che in questo ambiente non c'era.

## Rollback

Vedi `docs/KORA_PRODUCTION_ENGINE_ACCEPTANCE_REPORT.md` §Rollback: la 3.6.23 è
recuperabile dal pacchetto `pacchetti/KORA_Studio_Light_3.6.23_installer.zip` e dal
commit `a827639`; nessun dato utente è stato modificato, quindi il rollback è solo
codice.
