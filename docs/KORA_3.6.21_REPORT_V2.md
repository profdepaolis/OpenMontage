# KORA STUDIO 3.6.21 — Report del protocollo `kora-reel/2`

Data: 12 dicembre 2026. Ambito: flessibilità creativa e produttiva, protocollo v2, gestione clip, voce facoltativa.
Ambiente dei test: sandbox Linux **senza FFmpeg, senza FFprobe, senza Remotion**. Il Mac dell'utente ha tutti e tre.

---

## 1. Modifiche implementate

**Protocollo e validazione** (`kora_studio/reel_spec.py`, riscritto)
- `kora-reel/2` con limiti tecnici nuovi: 1–30 scene, 0,5–60 s per scena, 3–180 s in totale, fps 24/25/30/60, formati 9:16, 4:5, 1:1, 16:9.
- Consigli editoriali **separati** dai limiti (`CONSIGLI`): parole al secondo, lunghezza sottotitoli, numero di scene → solo avvisi.
- Cinque modalità creative con default di voiceover; `produzione` (AUTO/GUIDATA) distinta da `modalita_creativa`.
- Voiceover facoltativo a livello di progetto e di scena; `voce` può essere assente, `""` o `null`.
- Clip: `trim_in` / `trim_out`, `audio_originale`, `volume_originale`; nessuna copia del file, più intervalli dello stesso file in scene diverse.
- Testi a schermo multipli e temporizzati (relativi alla scena), con posizione, font, dimensione, colore, allineamento, opacità, animazioni; il vecchio `titolo_schermo` diventa il primo testo.
- Intro/outro configurabili (tipo, durata, materiale, testo) e `senza_audio`.
- `none` ammesso per movimento e transizione.
- Retrocompatibilità: i file `kora-reel/1` restano validi e vengono letti con le regole v2, dichiarandolo nell'esito.

**Modello e importer**
- `StoryboardScene` estesa con `voiceover_enabled`, `screen_texts`, `trim_in_sec`, `trim_out_sec`, `original_audio`, `original_audio_volume` (tutti con default innocui: i progetti esistenti non cambiano).
- `POST /api/reel/importa` accetta v1 e v2, riporta protocollo, modalità, fps, formato, `voiceover_abilitato`, `limiti_render`.
- `GET /api/reel/spec` espone il contratto v2 completo.
- Il progetto conserva in `preferences`: voiceover, modalità, formato, protocollo, intro/outro, audio, limiti di render.

**Montaggio**
- `cinematic_editor`: quando la scena dichiara un intervallo almeno lungo quanto la scena, il clip si legge da `trim_in` (nessuna copia, nessuna modifica del file); altrimenti resta il comportamento precedente.
- La chiave di cache del montaggio include i trim: due scene sulla stessa clip non si scambiano il file.
- `ai_media_lab.motion_expressions`: `none` = fotogramma fermo (nessuna zoomata), per non aggiungere movimento a clip già animate.

**Documentazione e file**
- `docs/KORA-Studio-ChatGPT-Reel-Spec-v2.md` — documento permanente per ChatGPT (schema, limiti, esempi narrativo/cinematografico/teaser, checklist).
- `docs/KORA_Teaser_01_Il_Vento_v2.json` — caso di collaudo reale, 5 scene / 23 s / 3 materiali.
- `docs/SPEC_REEL_KORA.md` resta come riferimento storico del protocollo v1.

---

## 2. Test eseguiti — PASS / FAIL

| Verifica richiesta | Esito | Nota |
|---|---|---|
| Importazione di un progetto v1 | **PASS** | `esempio_reel_scuola_vela.json` → 7 scene, 30 s, `protocollo: kora-reel/1` |
| Importazione di un progetto v2 | **PASS** | Teaser v2 → 5 scene, 23 s, `kora-reel/2`, TEASER, voiceover off |
| Reel composto da una sola clip | **PASS** | 1 scena × 10 s, VISUAL_ONLY, import 200 |
| Reel con due clip da 10 s usate a intervalli diversi | **PASS** | 4 scene su 2 file: trim 0–3, 3–10, 0–6, 6–10 |
| Reel senza voiceover | **PASS** | nessun testo richiesto, `voiceover_abilitato: false` |
| Reel senza sottotitoli | **PASS** | nessun sottotitolo né testo obbligatorio |
| Reel senza intro e outro | **PASS** | `intro/outro: nessuna` accettati |
| Riuso non distruttivo dello stesso video | **PASS (a livello di dati)** | stesso `asset_id` in due scene, trim diversi, un solo file nel Vault; la chiave di cache li distingue |
| Testi multipli temporizzati | **PASS** | due testi nella stessa scena, tempi relativi, oltre-scena rifiutato |
| Limiti tecnici (1 scena, 30 scene, 60 s, 180 s, fps, formati) | **PASS** | casi validi accettati, 31 scene e 0,3 s rifiutati |
| Movimento/transizione `none` | **PASS** | nessuna zoomata generata, transizione senza effetti |
| Sincronizzazione audio | **FAIL (non eseguita)** | richiede FFmpeg; qui non è installato |
| Durata reale del video esportato | **FAIL (non eseguita)** | richiede render FFmpeg |
| Compatibilità dei progetti esistenti | **PASS (a livello di modello)** | campi nuovi facoltativi; nessuna migrazione necessaria |
| Render completo del Teaser 01 | **FAIL (non eseguito)** | materiali originali non disponibili e FFmpeg assente |

Test automatici eseguiti in sandbox: **75 passati**, 0 falliti nei moduli dell'import e del protocollo (25 nuovi del protocollo v2 + 19 dell'import + 31 di regressione su preferenze, motori, cartesia). I 5 test del file `test_v369_editorial_captions.py` falliscono **solo** per `FFmpeg non disponibile nel sistema` (verificato: costruiscono audio di prova con ffmpeg). Sul Mac, con FFmpeg installato, devono passare; la verifica spetta a `verifica.sh`.

---

## 3. Limiti residui, dichiarati

1. **Render a 25 fps e 9:16.** Le richieste di altri fps o formati vengono validate e registrate nel progetto, ma il motore di montaggio attuale produce 1080×1920 a 25 fps. L'esito dell'import lo dice esplicitamente (`limiti_render`); non viene finto.
2. **Testi a schermo**: i tempi, lo stile e i contenuti sono importati e conservati, ma l'impaginazione grafica nel video non è ancora guidata da questi campi (il render usa i sottotitoli attuali).
3. **Audio originale delle clip**: dichiarato e conservato; non entra ancora nel mix (il render monta il video senza audio di scena).
4. **Intro/outro**: configurabili e registrate; il montaggio automatico non le inserisce. Per vederle, oggi, la strada è una scena dedicata (come fa il Teaser v2 con il logo).
5. **Interfaccia**: le modalità creative e i formati si dichiarano nel file JSON; non c'è ancora un selettore nell'interfaccia. La pagina `/importa` accetta già i file v2 e mostra gli avvisi e i limiti di render.
6. **Trim più corto della scena**: se l'intervallo scelto è più breve della durata, il materiale viene ripetuto (comportamento precedente). L'import avvisa prima.

Nessuno di questi limiti è silenzioso: ognuno compare nell'esito dell'importazione.
