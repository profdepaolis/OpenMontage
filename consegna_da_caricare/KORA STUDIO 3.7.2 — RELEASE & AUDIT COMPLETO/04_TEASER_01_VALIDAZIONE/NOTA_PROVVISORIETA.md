# NOTA DI PROVVISORIETÀ — Teaser 01 «Il Vento»

**Il video `KORA_Teaser_372_Il_Vento.mp4` è PROVVISORIO.**

## Perché

Il protocollo stabilisce che il Teaser 01 è definitivo solo se contiene la **firma sonora approvata
dall'utente**. Qui:

- **non esiste** alcun asset di firma sonora approvato (nessun WAV/MP3, nessuna approvazione nei
  metadati);
- **non è stata eseguita** alcuna sintesi: richiede credenziali e una spesa non autorizzata.

Il video contiene musica (traccia CC0 `next_to_you_joth_cc0.mp3`) e voiceover, ma **non** la firma.

## Cosa questo non mette in discussione

30 PASS nel collaudo, 0 FAIL · 12 PASS nel QA sul MP4, `pronto: true` · contrasto peggiore **4,64:1**
misurato sul video · nessuna correzione manuale: è l'output del render.

## Per renderlo definitivo

1. L'utente fornisce o approva un file di firma sonora (o autorizza per iscritto la sintesi).
2. `sonic_signature.carica_esterno(...)` oppure `genera(...)` con `voice_id`; poi `approva()`.
3. Riesportazione completa del teaser.
4. Nuovo QA sul **nuovo** file: solo allora il video si dichiara definitivo, con i numeri del nuovo QA.
