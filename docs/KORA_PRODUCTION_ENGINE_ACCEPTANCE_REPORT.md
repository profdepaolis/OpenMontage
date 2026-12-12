# KORA STUDIO — PRODUCTION ENGINE — ACCEPTANCE REPORT

**Versione consegnata:** KORA Studio 3.7.0 «Production Engine»
**Baseline:** 3.6.23, commit `a827639`
**Checkpoint ripristinabile:** commit `46b4e76` («checkpoint 3.6.23: stato pre-consolidamento»)
**Data:** 12 dicembre 2026
**Ambiente di collaudo:** Linux x86_64 · Python 3.11 · FFmpeg 9.0.2 · FFprobe 4.0.2 · nessuna chiave API, nessun accesso al Mac dell'utente

Legenda esiti: **PASS** verificato qui, **NOT TESTED** non eseguibile in questo ambiente, **PARZIALE** implementato ma con limiti dichiarati.

---

## Sintesi in una tabella

| # | Requisito | Stato | Evidenza |
|---|---|---|---|
| 1 | Accesso ai materiali tecnici | **PASS** (con 1 assenza) | archivio ReelFactoryAI, JSON teaser, media reali scaricati dal Drive; `KORA_Test_Media.zip` presente |
| 2 | Checkpoint + preservazione | **PASS** | commit `46b4e76`; DB, Vault, progetti e loghi non toccati |
| 3 | Separazione dei flussi | **PASS** | `POST /api/reel/{id}/produzione` — nessun agente creativo |
| 4 | Errore 02 — CreativeConcept | **PASS** | 15 test dedicati; validatori + recupero per concept + 1 retry |
| 5 | Importatore e materiali | **PARZIALE** | già solido in 3.6.22; aggiunto preflight. Ricollegamento manuale non riprovato dal vivo |
| 6 | Cartesia come motore unico | **PARZIALE** | adapter unico, 27 test; sintesi live **NOT TESTED**; dismissione motori **non eseguita** (richiede collaudo reale) |
| 7 | Voiceover facoltativo | **PASS** | teaser reso senza voce, con musica, ambienti e testi |
| 8 | Motore audio / export muto | **PASS** | `MixAudioVuoto` + misura LUFS/RMS; 11 test |
| 9 | Sincronizzazione e sottotitoli | **PARZIALE** | misura di sincronia audio/video PASS; ASR live **NOT TESTED** |
| 10 | Rendering e testi temporizzati | **PASS** (con limiti) | 4/4 testi disegnati nel Reel reale; `scale_in` approssimato |
| 11 | Controllo qualità automatico | **PASS** | report PASS/FAIL/WARNING/NOT TESTED |
| 12 | Collaudo Teaser 01 | **PASS** | MP4 23,00 s, 1080×1920, 25 fps, audio −14 LUFS, logo originale |
| 13 | Collaudo Cartesia | **PARZIALE** | offline completo; live **NOT TESTED** (nessuna chiave) |
| 14 | Test di regressione | **PASS** | 521 test KORA: 520 PASS, 3 skip, 2 FAIL (1 preesistente d'ambiente, 1 instabile solo in parallelo) — §14 |
| 15 | Documentazione aggiornata | **PASS** | `docs/KORA-Studio-ChatGPT-Reel-Spec-v2.md` 3.7.0 |
| 16 | Consegna finale | **PASS** | pacchetto, changelog, report, specifiche, MP4 di collaudo, rollback |

---

## 1. Accesso ai materiali tecnici

| Materiale | Presente | Uso |
|---|---|---|
| `KORA_Studio_Full_Source_Audit.zip` | sì | baseline di codice (non riscaricato: è la copia del workspace) |
| `ReelFactoryAI_Cartesia_Reference.zip` | **sì** (172 951 B) | analizzato: `CARTESIA_REFERENCE.md`, `INTEGRATION_MAP.md`, `cartesia_reference/client.py`, `audio.py`, `cache.py`, `errors.py` |
| `AUDIT_EXPORT_REPORT.md` | sì | riferimento audit |
| `KORA-Studio-ChatGPT-Reel-Spec-v2.md` | sì | aggiornato in 3.7.0 |
| `KORA_Teaser_01_Il_Vento_v2_FOTO.json` | sì | collaudo reale (§12) |
| `risposta-da-agente…reelfactory.txt` | sì | note sulla voce Alessio |
| `documenti/` | sì | documentazione audit |
| `KORA_Test_Media.zip` | **sì** (22 473 489 B) | materiali reali del teaser |

Nessun problema di accesso alla cartella Drive.

---

## 2. Checkpoint e preservazione

- Checkpoint creato **prima** di ogni modifica: commit `46b4e76`, che contiene lo stato 3.6.23 del codice.
- **Non toccati**: `kora_data/` (database, progetti, Vault), loghi in `assets/kora/logo/`, preset, identità grafica, funzionalità operative.
- **Nessuna migrazione** di database: lo schema resta quello della 3.6.23 (4 migrazioni in `db/database.py`).
- Rollback: §Rollback in fondo.

---

## 3. Separazione dei flussi produttivi

**Prima:** qualsiasi produzione passava da `run_production_pipeline`, che ricostruisce concept, storyboard e selezione materiali tramite gli agenti creativi. Un JSON esterno veniva quindi *reinterpretato*.

**Ora:** `POST /api/reel/{id}/produzione` → `production_json.produci_da_json()`:

```
JSON → validazione (già in importazione) → materiali → preflight
     → timeline (le scene importate, intatte) → audio → render → QC → MP4
```

Nessuna chiamata a `creative`, `curator`, `storyboard`; testi, durata, materiali, ordine e CTA restano quelli del file. Evidenza: nel collaudo §12 la timeline ha esattamente le 7 scene e i 23 s dichiarati, e i 4 testi hanno gli stessi tempi del JSON.

**Limite:** la modalità «motore» non genera il voiceover (richiede un file già presente); se il JSON lo richiede e il file manca, il preflight blocca con il motivo.

---

## 4. Correzione CreativeConcept (Errore 02)

| Voce | Dettaglio |
|---|---|
| Stato precedente | `CreativeConcept.narrative_arc` e `visual_mood` erano `str`; il modello AI rispondeva con liste; `_parse_and_validate_llm_concepts` riempiva solo i campi mancanti → `ValidationError` non catturata, nessun fallback |
| Modifica | nuovo `kora_studio/concept_text.py` (`testo_da_valore`, `lista_di_testi`, `normalizza_payload_concept`); validatori `mode="before"` su 14 campi testuali e 5 campi lista di `CreativeConcept`; parser per singolo concept con `try/except ValidationError`, recupero degli elementi validi e registrazione del motivo; **un** retry correttivo verso il provider (`KORA_AI_SCHEMA_RETRY=0` per disattivarlo); prompt di sistema allineato allo schema (le stringhe sono stringhe, le liste sono liste) |
| File | `kora_studio/concept_text.py` (nuovo), `kora_studio/db/models.py`, `kora_studio/agents/creative_director.py` |
| Test | `tests/kora_studio/test_v370_concept_normalization.py` — **15 test** |
| Risultato | **PASS** — `["Apertura","Attesa","Rivelazione"]` → `"Apertura → Attesa → Rivelazione"`, ordine e contenuto conservati; un concept con `feasibility_score` non numerico viene scartato **da solo** e gli altri restano |
| Limitazione | la coercizione vale per i campi testuali; un tipo davvero sbagliato (durata non numerica) continua a fallire, come deve |

---

## 5. Importatore JSON e materiali

| Voce | Stato |
|---|---|
| Percorsi assoluti, relativi, `~` | **già in 3.6.22**, verificato dai test esistenti (`test_materiali_import.py`, `test_reel_import.py`) |
| Cartelle adiacenti, principale configurabile, scelta manuale | già in 3.6.22 |
| Ricerca ricorsiva, nome esatto, spazi/accenti, omonimie | già in 3.6.22 (stato `ambiguo`) |
| Ricollegamento file mancanti | endpoint esistente `POST /api/projects/{id}/materiali/ricollega`; **non riprovato dal vivo** in questo collaudo |
| Riutilizzo stesso materiale in più scene | sì (`master_01_vela.mp4` usato nelle scene 1 e 3, `master_02_mare.mp4` in 5 e 6) |
| Trim non distruttivo | sì: il file non viene toccato, l'intervallo resta dichiarato |
| Materiali non rinominati / non sostituiti | sì: nessuna scrittura sui file originali; nessuna sostituzione con altri contenuti del Vault |
| **Preflight prima del render** | **nuovo (3.7.0)**: `POST /api/reel/{id}/preflight` |

**Evidenza:** nel collaudo, 5 materiali su 5 riconosciuti nella cartella reale, 7 scene abbinate, 0 mancanti.

**Limite:** se manca un materiale il preflight blocca (FAIL): è la scelta richiesta, ma significa che un Reel con un file assente non viene montato nemmeno parzialmente.

---

## 6. Cartesia come motore unico

| Elemento richiesto | Stato |
|---|---|
| Endpoint `/tts/bytes` | PASS |
| Consultazione `/voices` | PASS (offline; 1 test dedicato) |
| Modello vocale configurabile | PASS (`KORA_CARTESIA_MODEL`) |
| Supporto Sonic 3.6 | **selezionabile**, non verificato dal vivo |
| Sintesi in italiano | PASS nel payload (`language: "it"`), **live NOT TESTED** |
| Voice ID UUID | PASS (validazione e verifica presenza) |
| Controllo della velocità | PASS (0,6–1,5, anche `"+8%"`) |
| Parametri emozionali | PASS: `emotion` inviata solo se configurata |
| Timeout | PASS (totale + connessione) |
| Retry controllati | PASS (solo 429/5xx/rete) |
| Errori tipizzati | PASS (9 categorie) |
| Scrittura atomica | PASS |
| Verifica della durata | PASS (file non misurabile ⇒ cancellato + errore) |
| Cache SHA-256 | PASS (hit, invalidazione, prune) |
| Anteprima vocale | PASS |
| Diagnostica provider | PASS (`stato()`, `diagnostica()`) |
| Profili Brando/Tiziana/Felice | invariati; **nessuna** associazione automatica della voce Alessio |
| Credenziali solo lato backend | sì: nessuna chiave nei log, nei manifest o nei nomi dei file |
| **Dismissione ElevenLabs/Kokoro** | **NON ESEGUITA** — richiede collaudo positivo con chiave reale (vedi sotto) |

**Perché la dismissione non è stata fatta:** la richiesta la subordina a un «collaudo positivo di Cartesia». In questo ambiente non esiste una chiave autorizzata, quindi il collaudo live è **NOT TESTED**. Rimuovere motori funzionanti sulla base di test con un finto trasporto HTTP sarebbe esattamente il tipo di dichiarazione non verificata che l'audit chiede di evitare. Gli audio storici restano dove sono; ASR (Groq/faster-whisper) resta al suo posto.

---

## 7. Voiceover facoltativo

Nel collaudo reale il JSON dichiara `voiceover_abilitato: false`:

- nessuna chiamata Cartesia (verificabile: nessuna chiave presente, nessun errore di rete);
- nessuna sintesi, nessuna trascrizione, nessun sottotitolo automatico;
- musica, ambienti (vento/mare), effetti e testi funzionanti;
- il render è arrivato in fondo senza blocchi.

Test: `test_v370_audio_safety.py` (mix senza voce), `test_v370_preflight_qc.py` (voiceover richiesto senza file ⇒ blocco), `test_v370_concept_normalization.py` (irrilevante qui).

Modalità NARRATIVE / CINEMATIC / TEASER / VISUAL_ONLY / CUSTOM: restano quelle del protocollo (`modalita_creativa`), validate da `reel_spec`.

---

## 8. Motore audio (Errore 01)

| Voce | Prima | Ora |
|---|---|---|
| Mix senza sorgenti | produceva un WAV di silenzio, il Reel usciva muto | `MixAudioVuoto` con l'elenco delle cause |
| Musica richiesta ma file assente | la musica spariva in silenzio | errore esplicito, nessuna sostituzione |
| Verifica del risultato | nessuna | LUFS (EBU R128), picco, silenzio, clipping, sincronia |
| Silenzio voluto | indistinguibile da un difetto | `silenzio_esplicito` dal campo `senza_audio` |
| Montaggio | `anullsrc` quando `audio_mix.wav` mancava | invariato nel montaggio, ma la produzione non ci arriva più con un mix vuoto |

Misura reale del collaudo: mix −33,2 LUFS (poi normalizzato dal montaggio a −14,0 LUFS, picco −1,4 dB) → **audio udibile: PASS**.

Componenti gestite separatamente nel piano audio: voiceover, musica (con volume e fade), effetti e ambienti (categoria + gain dal JSON), ducking statico, fade in/out.

**Limite dichiarato:** l'**audio originale delle clip** non entra ancora nel mix; i campi `audio_originale` e `volume_originale` delle scene restano registrati ma non montati.

---

## 9. Sincronizzazione e sottotitoli

- Sottotitoli sincronizzati alla voce, sottotitoli editoriali, titoli a schermo, CTA, logo e payoff restano livelli distinti.
- Nuova verifica automatica `sincronia_audio_video()`: nel collaudo «Audio e video hanno la stessa durata» (23,000 s / 23,000 s) → **PASS**.
- La stima proporzionale dei timestamp resta dichiarata come tale (nessun timestamp stimato viene presentato come reale).
- ASR live (Groq Whisper / faster-whisper) **NOT TESTED**: nessuna chiave Groq, `faster-whisper` non installato in questo ambiente.

---

## 10. Rendering e testi temporizzati

**Prima:** i `testi_schermo` erano validati e conservati, ma il montaggio non li disegnava.

**Ora:** `kora_studio/agents/text_overlay.py` genera un PNG RGBA per testo (font di marca Playfair Display / Space Grotesk dagli asset KORA) e `cinematic_editor.render_reel` lo sovrappone con i tempi assoluti (inizio scena + `inizio`), applicando dissolvenza in/out e, dove richiesto, slide.

Rendering effettivo dei parametri richiesti: testo ✓, inizio ✓, fine ✓, posizione ✓, font ✓, dimensione ✓, colore ✓, allineamento ✓, spaziatura ✓, opacità ✓, animazioni di ingresso/uscita ✓ (`scale_in` reso come dissolvenza + micro-slide, dichiarato).

**Evidenza nel collaudo:** 4 testi richiesti, 4 disegnati; fotogramma a 18 s con «29 · 30 DICEMBRE 2026» sopra il mare, fotogramma a 22,5 s con logo originale + «The Art of Being.».

Altri punti della richiesta:

| Requisito | Stato |
|---|---|
| Testi visibili anche senza voiceover | PASS (collaudo interamente senza voce) |
| Pipeline unica / regole condivise | le tre strade di render restano, ma i testi e le verifiche audio passano da moduli comuni |
| Materiali approvati, durata, trim, camera, transizioni | invariati rispetto a 3.6.23 |
| `movimento: none` = nessun movimento artificiale | rispettato (le scene del teaser usano `none`) |
| 1080×1920 a 25 fps | PASS |
| Nessuna intro/outro/scena/secondo aggiunto | PASS (23,00 s esatti) |

---

## 11. Controllo qualità automatico

`kora_studio/agents/reel_qc.py` produce un report per ogni Reel:

| Controllo | Esito nel collaudo |
|---|---|
| File esportato | PASS (16,55 MB) |
| Integrità video | PASS (h264) |
| Risoluzione | PASS (1080×1920) |
| Frame rate | PASS (25,00 fps) |
| Durata | PASS (23,00 s, scarto 0,00) |
| Numero di scene | PASS (7) |
| Audio udibile | PASS (−14,0 LUFS, picco −1,4 dB) |
| Sincronia audio/video | PASS |
| Testi a schermo | PASS (4 su 4) |
| Logo originale | PASS (la scena finale monta il logo originale del Vault) |
| Impaginazione logo | **NOT TESTED** (valutazione visiva) |

Un errore **critico** impedisce di dichiarare il Reel pronto (`pronto_per_pubblicazione: false`).
Un controllo non eseguito è `NOT TESTED`, **mai** `PASS`.

---

## 12. Collaudo Teaser 01 «Il vento»

**Materiali reali** da `KORA_Test_Media.zip`: `master_01_vela.mp4` (720×1280, 24 fps), `master_02_mare.mp4`, `VELA 6.jpeg`, `VELA 10.jpeg`, `logo_kora.png`.

| Parametro richiesto | Risultato misurato |
|---|---|
| 7 scene, 5 materiali | 7 scene, 5 materiali riconosciuti |
| 23 secondi | **23,000 s** |
| 1080 × 1920 | **1080 × 1920** |
| 25 fps | **25,00 fps** |
| Voiceover disattivato | nessuna chiamata TTS |
| Musica cinematografica | `Next to You — Joth (CC0)`, volume 0,22, fade in 1 s / out 1,8 s |
| Suoni ambientali vento e mare | `vento` (0,5) e `onde` (0,35, alias dichiarato di `mare`) |
| Testi editoriali | 4 su 4 disegnati |
| Firma finale KORA — The Art of Being | logo originale + testo «The Art of Being.» |
| Audio udibile | −14,0 LUFS, picco −1,4 dB |

**Nota onesta sull'alias:** il JSON chiede `mare` come effetto; il catalogo KORA ha `onde`. La mappatura `mare → onde` è esplicita, limitata a sinonimi certi e riportata nel piano audio (`alias_applicati`). Non è una sostituzione arbitraria, ma è una decisione: se preferisci che quel suono manchi invece di essere interpretato, basta togliere la riga `"mare": "onde"` da `ALIAS_SFX` in `kora_studio/agents/sound_designer.py`.

---

## 13. Collaudo Cartesia

| Verifica | Esito |
|---|---|
| Sintesi (mock HTTP, payload e file) | **PASS** |
| Disponibilità Voice ID (elenco voci) | **PASS** offline |
| Velocità, emozione, modello nei parametri | **PASS** |
| Cache | **PASS** |
| Errori API (401, 402, 404, 422, 429, 5xx, rete) | **PASS** |
| Sottotitoli e mix musicale con voce | **PARZIALE**: il mix voce+musica è verificato; la trascrizione reale richiede una chiave/ASR |
| Sintesi **live** italiana con voce Alessio | **NOT TESTED** — nessuna chiave autorizzata, nessun costo sostenuto |

Per il collaudo completo servono: `CARTESIA_API_KEY` dell'utente e un breve giro con
`cartesia.tts.diagnostica()` → `anteprima()` → produzione di un Reel narrativo.

---

## 14. Test di regressione

Comando eseguito (suite KORA completa, 4 worker):

```
PYTHONPATH=. python3 -m pytest tests/kora_studio -q -n 4
→ 2 failed, 520 passed, 3 skipped in 581 s
```

### Esito dei 521 test

| Gruppo | Test | Esito |
|---|---|---|
| Nuovi test 3.7.0 | 80 | **80 PASS** |
| Suite KORA completa | 521 | **520 PASS**, 3 skip, **2 FAIL** |
| Test che richiedono FFmpeg | inclusi | eseguiti davvero (FFmpeg 9.0.2, FFprobe 4.0.2) |
| Test che richiedono rete/chiavi API | nessuno (mock) | dichiarati |

### I due fallimenti, uno per uno

| Test | Causa | Correlato alla 3.7.0? |
|---|---|---|
| `test_v361_ai_pipeline.py::test_full_pipeline_with_stub_cli` | `FileNotFoundError: '.venv/bin/ffprobe'`: il test richiama un percorso cablato che in questo ambiente non esiste (qui FFprobe è in `/home/user/bin`) | **No**: il file di test non è stato toccato (ultima modifica: commit di checkpoint) |
| `test_v361_ai_pipeline.py::test_ask_policy_keeps_the_request_and_never_returns_local_proposals` | sotto `-n 4` un worker (`gw2`) è terminato in modo anomalo; lo stesso test **passa in esecuzione seriale** | **No**: instabilità da parallelismo, non da codice |

Verifica di controllo eseguita separatamente, in seriale:

```
pytest tests/kora_studio/test_v361_ai_pipeline.py -q → 10 passed, 1 failed (solo il test .venv/bin/ffprobe)
pytest tests/kora_studio/test_reel_protocol_v2.py tests/kora_studio/test_reel_import.py -q → 44 passed
pytest tests/kora_studio -q -k "render or editor" → 25 passed
```

Aree coperte: importazione v1/v2, percorsi, materiali mancanti, omonimie, trim, CreativeConcept, produzione da JSON, Reel con e senza voiceover, Reel muto dichiarato, musica, effetti, audio silenzioso non richiesto, testi temporizzati, logo, Cartesia, cache, timeout, retrocompatibilità.

**Dichiarazione onesta:** la suite completa non è 100% verde in questo ambiente, e i due
fallimenti non sono stati nascosti né "aggiustati" allargando le maglie dei test.

---

## 15. Documentazione

- `docs/KORA-Studio-ChatGPT-Reel-Spec-v2.md` — versione 3.7.0: tabella «importato vs reso» per i testi, §12 riscritta con lo stato reale, nuove §13 (produzione da JSON) e §14 (Cartesia).
- `docs/KORA_CARTESIA.md` — documento tecnico completo (contratto, parametri, cache, errori, collaudo, confronto con ReelFactoryAI).
- `docs/KORA_3.7.0_CHANGELOG.md` — modifiche, compatibilità, rollback.
- Questo report.

---

## 16. Consegna

| Elemento | Dove |
|---|---|
| Codice sorgente aggiornato | repository, ramo `arena/36db4987-openmontage`, commit della 3.7.0 |
| Pacchetto di aggiornamento macOS | `KORA_Studio_Light_3.7.0_installer.zip` (cartella `pacchetti/`) |
| Changelog | `docs/KORA_3.7.0_CHANGELOG.md` |
| Report tecnico | questo documento |
| Report dei test | §14 + log `pytest` |
| Documentazione Cartesia | `docs/KORA_CARTESIA.md` |
| Specifiche JSON aggiornate | `docs/KORA-Studio-ChatGPT-Reel-Spec-v2.md` |
| Reel di collaudo | `KORA_Studio_Light_3.7.0_Teaser01_Il_Vento.mp4` |
| Limitazioni residue | §Limitazioni |
| Procedura di rollback | §Rollback |

---

## Limitazioni residue (tutte dichiarate, nessuna nascosta)

1. Render fissato a **1080×1920, 25 fps**: gli altri formati sono validati ma non resi.
2. **Audio originale delle clip** non montato.
3. **Intro/outro** del blocco `progetto` non montate: si usa una scena dedicata.
4. **`scale_in`** reso come dissolvenza + micro-slide.
5. Testi su **massimo 4 righe** per segmento.
6. **Voiceover in modalità «motore»** richiede un file già esistente.
7. **Sottotitoli** disattivati per default nella produzione da JSON.
8. **Cartesia live** e **ASR live** non collaudati (nessuna chiave).
9. **Dismissione** di ElevenLabs/Kokoro/altri motori TTS non eseguita.
10. **Alias SFX** `mare → onde` (dichiarato nel piano audio).
11. La verifica **visiva** di logo e impaginazione resta manuale (NOT TESTED).
12. Collaudo su **macOS reale** (permessi TCC, doppio clic, installazione) non eseguito: questo ambiente è Linux.

---

## Rollback

Il rollback è **solo codice**: nessun dato utente è stato modificato.

```bash
# nel repository
git checkout a827639 -- kora_studio docs tools tests
# oppure ripristino completo dal pacchetto precedente
unzip -o pacchetti/KORA_Studio_Light_3.6.23_installer.zip -d ~/Desktop
```

Dopo il ripristino, cancellare `kora_data/cache/cartesia` è facoltativo (la cache
della 3.7.0 non è letta dalla 3.6.23).

Se il rollback avviene dopo aver importato progetti con la 3.7.0, i progetti restano
validi: nessun campo obbligatorio nuovo è stato aggiunto allo schema.
