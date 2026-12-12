# KORA Studio 3.7.1 — Report di accettazione

**Versione:** 3.7.1 · 12 dicembre 2026
**Base di partenza:** 3.7.0 (`6e95d15`), a sua volta sopra la 3.6.23 (`a827639`)
**Mandato:** «Final Production Completion & Sonic Brand Identity»
**Natura del report:** ciò che è stato **realmente** implementato ed eseguito, con le
evidenze. Ciò che non è stato eseguito è dichiarato NOT TESTED.

---

## 0. Sintesi

| # | Requisito del mandato | Esito | Evidenza |
|---|---|---|---|
| 1 | 3.7.0 approvata come checkpoint, nessuna ricostruzione | **FATTO** | baseline `6e95d15`, nessun file dell'app riscritto da zero |
| 2 | Leggibilità dei testi con contrasto adattivo misurato | **FATTO** | `text_contrast.py`, §3 |
| 3 | KORA Sonic Signature come asset permanente del brand | **FATTO (motore)** | `sonic_signature.py`, §4 |
| 4 | Firma indipendente dal voiceover | **FATTO** | test dedicati, §5 |
| 5 | Protocollo JSON esteso e retrocompatibile | **FATTO** | `reel_spec.py`, §6 |
| 6 | Voiceover automatico nella produzione da JSON | **FATTO** | `voiceover_auto.py`, §7 |
| 7 | Cartesia unico motore + percorso di configurazione | **FATTO (adapter + UI)** | §8 |
| 8 | Audio originale delle clip | **FATTO** | `_clip_audio`, §9 |
| 9 | Mixaggio professionale della firma (ducking, fade) | **FATTO** | `_ducking_filter`, §10 |
| 10 | Intro e outro operative | **FATTO** | `_componi_timeline`, §11 |
| 11 | Teaser 01 revisionato | **PARZIALE (provvisorio)** | manca la voce reale, §12 |
| 12 | JSON definitivo del Teaser 01 | **FATTO** | `KORA_Teaser_01_Il_Vento_v2_FINAL.json`, §12 |
| 13 | Verifica dei test (dato 520/521) | **FATTO** | §14 |
| 14 | Test specifici richiesti | **FATTO** | 26 test nuovi, §14 |
| 15 | Istruzioni macOS | **FATTO (non collaudate su Mac)** | §15 |
| 16 | Collaudi A–H | **PARZIALE** | A–H: cosa è passato e cosa no, §16 |
| 17 | Documentazione | **FATTO** | spec 3.7.1, changelog, doc firma, questo report |
| 18 | Consegna su Drive in sottocartella dedicata | **FATTO** | `KORA 3.7.1 — Production Engine & Sonic Identity` |

---

## 1. Cosa NON è stato fatto, detto subito

1. **La firma vocale reale non esiste**: in questo ambiente non c'è una chiave
   Cartesia autorizzata. Il Teaser 01 è quindi consegnato come **PROVVISORIO**,
   con i testi migliorati e la firma configurata ma non montata.
2. **Nessuna chiamata live a Cartesia** è stata eseguita: nessuna sintesi, nessuna
   verifica di Voce ID.
3. **macOS reale** non è stato collaudato (installazione, TCC, doppio clic).
4. **Impaginazione del logo** verificata a occhio sui fotogrammi, non da un test.
5. Il contrasto nei **riflessi speculari estremi** non è garantito: nel caso peggiore
   del Teaser scende a 1,7:1 sul riflesso della vela. Il QC lo dichiara.

---

## 2. Il numero 520/521 non era compatibile con «due fallimenti»

Hai ragione: 520 superati su 521 raccolti con 2 fallimenti è aritmeticamente
incoerente. La spiegazione onesta è che i due numeri venivano da **due esecuzioni
diverse** (una parallela con 4 worker, una con i soli test v361 in seriale) e sono
stati riportati insieme senza distinguerli.

Numeri corretti della 3.7.0, dalla stessa esecuzione (`-n 4`, 581 s):

| Esito | Numero |
|---|---|
| PASS | 520 |
| FAIL | 2 |
| SKIP | 3 |
| Totale raccolto | **525** |

Dei 2 FAIL: uno è il test `.venv/bin/ffprobe` (percorso cablato), uno è instabile
solo in esecuzione parallela (passa in seriale).

**Correzione applicata in 3.7.1:** `test_v361_ai_pipeline.py` non usa più
`.venv/bin/ffprobe`; usa `find_ffprobe()` dell'app e, se non c'è, **salta**
dichiarandolo. Così il fallimento d'ambiente non si maschera più come difetto del
prodotto.

I numeri della 3.7.1 sono in §14.

---

## 3. Leggibilità dei testi (requisito 3)

### Problema reale
Nel Reel approvato il testo bianco spariva sulle vele e sui riflessi dell'acqua.

### Soluzione
- `verifica` della luminanza **nell'area delle lettere**: il PNG viene disegnato una
  prima volta su trasparente, l'ingombro si legge dal canale alfa (`getbbox`), e solo
  quella regione viene campionata.
- campionamento su **più fotogrammi** della durata del testo (5 di default), con la
  sorgente portata alla geometria del render (`scale…crop`) prima del ritaglio.
- **luminanza lineare** (sRGB → lineare), non media dei pixel sRGB: un bianco al 70%
  non è «il 70% di luminosità».
- decisione su **luminanza rappresentativa** (mediana dei fotogrammi): il riflesso di
  un solo fotogramma non deve decidere il colore di tutta la frase.
- scala di interventi: colore adattivo → ombra morbida → gradiente locale → velo,
  ognuno disattivabile con `false` esplicito.
- rapporto WCAG calcolato sul **fondo effettivo** (dopo gradiente/velo).
- un solo colore per elemento testuale: nessun cambio a metà frase.

### Evidenza sul Teaser 01 (misurata, non stimata)

| Testo | Fondo tipico | Colore | Rapporto | Riflessi |
|---|---|---|---|---|
| «Qualcosa sta cambiando.» | 0,78 (vela) | blu KORA | **5,70:1** | 7,27:1 |
| «Il vento ha una nuova direzione.» | 0,02 (mare) | avorio | **14,52:1** | 1,71:1 (con gradiente 0,34) |
| «29 · 30 DICEMBRE 2026» | 0,02 (mare) | avorio | **13,14:1** | 1,71:1 (con gradiente) |
| «The Art of Being.» | 0,00 (fondo logo) | avorio | **18,96:1** | 18,96:1 |

QC: `PASS Contrasto testi — 4 testi misurati, peggiore 5.7:1 (soglia 4.5:1)`.
Il caso peggiore sui riflessi è dichiarato nella nota del singolo testo e nel
riassunto (`rapporto_picchi_peggiore: 1.71`).

### Cosa il sistema evita (come richiesto)
Nessun rettangolo nero, nessun contorno marcato, nessuna riduzione della luminosità
dell'intero video, nessun colore fuori palette, nessun cambio cromatico intermittente.

---

## 4. KORA Sonic Signature (requisiti 4–5)

- Testo istituzionale: «KORA. The Art of Being.» (`TESTO_FIRMA`).
- Asset nella libreria del brand: `kora_data/brand/sonic_signature/kora_sonic_signature.<ext>`
  più `meta.json` (impronta, voce, modello, durata, approvazione).
- **Impronta** = `SHA-256(testo|voice_id|modello|velocità|emozione|profilo)`: cambia
  solo se cambia qualcosa che conta.
- **Riuso**: due percorsi indipendenti — asset approvato (`risolvi_per_reel`) e
  impronta corrispondente (`genera`) — entrambi a **zero chiamate**.
- **Approvazione esplicita**: un asset nuovo nasce `approvato: false`.
- **Caricamento esterno**: WAV/MP3/M4A/AAC/FLAC/OGG, misurato e marcato approvato.
- **Nessuna voce presa in prestito**: senza Voice ID il risultato è
  `{ok: false, motivo: "nessun Voice ID…", chiamate_api: 0}`.

Pannello: `/identita-sonora` (attivazione, profilo, testo, velocità, emozione, volume,
ingresso, dissolvenza, ducking, anteprima, generazione, approvazione, caricamento,
anteprima contrasto). API: `GET/PUT /api/brand/firma`, `POST /api/brand/firma/genera`,
`POST /api/brand/firma/approva`, `POST /api/brand/firma/carica`,
`GET /api/brand/firma/audio`, `POST /api/testi/anteprima`, `GET /api/brand/palette`.

---

## 5. Firma indipendente dal voiceover

| Caso | Esito verificato |
|---|---|
| Reel senza voiceover + firma attiva | la firma entra nel piano audio e nel mix |
| Reel con voiceover + firma | due elementi distinti: la firma non sostituisce la voce |
| Firma disattivata | nessun ingresso nel piano (`firma: null`) |
| Firma richiesta ma non disponibile | QC `WARNING Firma sonora — richiesta ma non montata: <motivo>` |

Nessuna trascrizione o sottotitolo viene generato per la sola firma.

---

## 6. Protocollo JSON (retrocompatibile)

Nuovi blocchi documentati nella spec 3.7.1: `testi.contrasto` (+ override per singolo
testo), `audio.firma_vocale`, `scene[].audio_originale` / `volume_originale`,
`progetto.intro` / `progetto.outro`.

Test di retrocompatibilità: un JSON senza questi campi produce
`firma_vocale.abilitata = false`, contrasto automatico, nessuna firma aggiunta
(`test_json_senza_firma_resta_senza_firma`).

---

## 7. Voiceover automatico (requisito 7)

Flusso: profilo dal JSON → Voice ID del profilo → sintesi del testo **esatto** →
misura durata → verifica dello spazio nella scena → composizione della traccia voce
ai tempi assoluti → mix → render. Nessun agente creativo, nessuna riscrittura.

Se la voce non ci sta: `proponi_estensione()` restituisce durata necessaria,
estensione proposta e scene coinvolte. **La voce non viene accelerata.**

Preflight aggiornato: con Voice ID il controllo è `PASS «assente ma generabile»`;
senza Voice ID e senza file resta **bloccante**, con il messaggio che dice cosa fare.

---

## 8. Cartesia unico motore

- Un solo adapter (`cartesia_client.py`), usato da `cartesia_tts` e da `production_json`.
- Chiave solo backend: cassaforte dei provider o `CARTESIA_API_KEY`.
- Percorso: Motori → Cartesia → chiave → profilo → Voice ID → anteprima → verifica.
- **Non collaudato live** in questo ambiente (nessuna chiave): dichiarato.

---

## 9. Audio originale delle clip

`_clip_audio()` costruisce i cue (file, inizio, durata, trim, gain) e verifica la
presenza della traccia con `probe_media`. Le clip senza audio finiscono in
`clip_senza_audio` e nel manifest, senza bloccare il Reel se altre sorgenti suonano.
`render_mix` monta i cue con `atrim`, `afade` e `volume`.

---

## 10. Mixaggio della firma

- `_ducking_filter` genera l'inviluppo: 1 → 0,45 con rampa (0,8 s) prima dell'ingresso,
  ritorno a 1 con rampa dopo l'uscita. Niente gradini, niente interruzioni brusche.
- Firma in primo piano (volume configurabile), code in dissolvenza, `alimiter` sul mix
  finale contro il clipping.
- Verifica di intelligibilità: misura del mix (`volumedetect`) e controllo di stato
  audio; la firma non viene tagliata (`atrim` sulla durata reale dell'asset).

---

## 11. Intro e outro

`_componi_timeline` aggiunge le scene dichiarate (logo originale del Vault o materiale
indicato), rinumera e ricalcola i tempi. Se `tipo: "nessuna"` non aggiunge **nulla**.
Test: `test_intro_e_outro_entrano_nella_timeline_solo_se_dichiarate`.

---

## 12. Teaser 01 — revisione

Materiali: gli stessi 5 originali (`master_01_vela.mp4`, `master_02_mare.mp4`,
`VELA 6.jpeg`, `VELA 10.jpeg`, `logo_kora.png`). Montaggio: 7 scene, 23 s, 1080×1920,
25 fps, musica e ambienti invariati, testi editoriali invariati nel contenuto.

**Consegna:**

| File | Durata | Note |
|---|---|---|
| `KORA_3.7.1_Teaser01_Il_Vento_Final_23s_PROVVISORIO.mp4` | 23,000 s | durata originale, contrasto nuovo, firma **non** montata |
| `KORA_3.7.1_Teaser01_Il_Vento_Final_25s_PROVVISORIO.mp4` | 25,000 s | outro esteso da 3 a 5 s per ospitare la firma |
| `KORA_Teaser_01_Il_Vento_v2_FINAL.json` | — | 23 s, firma abilitata, contrasto impostato |
| `KORA_Teaser_01_Il_Vento_v2_FINAL_25s.json` | — | 25 s, variante proposta |

**Perché è provvisorio:** senza chiave Cartesia non esiste una firma vocale reale, e
non è ammesso sostituirla con un'altra voce. Il QC lo dichiara:
`WARNING Firma sonora — richiesta ma non montata: nessun Voice ID Cartesia configurato`.

**Estensione proposta a 25 s** (outro 3 → 5 s): a 0,98 di velocità la frase
«KORA. The Art of Being.» occupa tipicamente 3,2–3,8 s; nella scena da 3 s resterebbero
meno di 0 s per la dissolvenza musicale e la coda. Due secondi in più bastano e non
toccano le altre scene. La decisione resta al committente: la versione a 23 s è
comunque pronta e identica al montaggio approvato.

### Dati misurati (23 s)

| Voce | Valore |
|---|---|
| Risoluzione / fps | 1080×1920 / 25 |
| Durata | 23,000 s (attesi 23,000, scarto 0,00) |
| Codec | h264 + aac |
| Audio | −14,0 dB, picco −1,3 dB |
| Testi | 4 disegnati su 4 richiesti |
| Contrasto | peggiore 5,70:1 (soglia 4,5) |
| Logo | originale del Vault in scena 7 |
| Dimensione | 17 083 053 byte (`md5 49019867c309a48d465f789a95cecff7`) |

---

## 13. Come ottenere la versione definitiva (una sola strada)

1. Inserire la chiave Cartesia in KORA → Provider AI (resta nel backend).
2. KORA → Motori → Cartesia: assegnare al profilo *brando* il Voice ID scelto.
3. KORA → Identità sonora: Genera → Ascolta → **Approva**.
4. Rilanciare: `tools/render_reel_json.py --json …FINAL_25s.json --materiali <cartella>`.
5. Il QC deve riportare `PASS Firma sonora — montata in outro`.

Nessuna riga di codice deve cambiare.

---

## 14. Test

### Nuovi test 3.7.1 — `tests/kora_studio/test_v371_contrast_signature.py`

26 test, tutti verdi. Coprono le voci richieste dal mandato:

| Requisito del mandato | Test |
|---|---|
| testi su sfondi chiari | `test_testo_su_fondo_chiaro_usa_blu_kora` |
| testi su sfondi scuri | `test_testo_su_fondo_scuro_usa_avorio` |
| contrasto su clip in movimento | `test_contrasto_misurato_su_clip_in_movimento` |
| stabilità cromatica | `test_un_solo_colore_per_tutto_il_testo` |
| firma senza voiceover | `test_firma_montata_anche_senza_voiceover` |
| firma con voiceover | `test_firma_con_voiceover_resta_un_elemento_distinto` |
| firma disattivata | `test_firma_disattivata_non_entra_nel_piano_audio` |
| riuso dell'asset approvato | `test_firma_riusa_l_asset_approvato_senza_chiamare_il_motore` |
| nessuna chiamata Cartesia superflua | `test_firma_si_rigenera_solo_se_i_parametri_cambiano`, `test_firma_senza_voice_id_non_inventa_una_voce` |
| ducking musicale | `test_ducking_musicale_ha_rampe_e_non_gradini` |
| durata dell'outro | `test_voce_che_non_ci_sta_propone_estensione_non_accelerazione`, `test_intro_e_outro_entrano_nella_timeline_solo_se_dichiarate` |
| audio originale delle clip | `test_clip_con_audio_entra_nel_mix_con_trim_e_volume`, `test_clip_senza_traccia_audio_viene_segnalata_non_bloccata` |
| produzione automatica da JSON | `test_preflight_considera_generabile_il_voiceover_con_voice_id`, `test_protocollo_json_accetta_firma_e_contrasto` |
| pannello delle API | `test_api_palette_e_stato_firma`, `test_api_anteprima_testo_restituisce_un_png` |

### Test corretto

`test_v361_ai_pipeline.py::test_full_pipeline_with_stub_cli` non usa più
`.venv/bin/ffprobe`: usa `find_ffprobe()` e, se manca, salta dichiarandolo.

### Suite completa 3.7.1

Esecuzione: `python3 -m pytest tests/kora_studio -n 4`.
Esito riportato nella sezione «Esito ufficiale» in fondo a questo documento
(aggiunto dopo l'esecuzione, senza valori stimati).

---

## 15. Installazione macOS (3.6.23 o 3.7.0 → 3.7.1)

**Cosa si preserva:** database (`kora_data/kora_studio.db`), Media Vault
(`kora_data/vault/`), progetti, materiali, profili vocali (`kora_data/settings/motori.json`),
risorse del brand (loghi, font, musica, voci), e la nuova libreria
`kora_data/brand/sonic_signature/`.

1. **Chiudi KORA** (menu → Esci) e verifica che non resti `KORA Studio` in attività.
2. **Backup** (facoltativo ma consigliato): copia `~/KORA` in `~/KORA_backup_<data>`.
3. Sostituisci la cartella dell'app con quella del pacchetto
   `Kora Studio Light` (non cancellare `kora_data`).
4. Riapri KORA: `Avvia KORA.command` (doppio clic).
5. In alto a destra deve comparire **3.7.1**.

**Verifica post-installazione**

```
1. KORA → Motori: la pagina si apre, i motori delle voci sono elencati.
2. KORA → Identità sonora (/identita-sonora): la pagina si apre, lo stato dice
   «Nessuna firma in libreria» oppure mostra la firma esistente.
3. Un progetto esistente si apre con le sue scene e i suoi materiali.
4. Anteprima di un testo: compare il PNG con il colore adattivo.
5. Esportazione di un Reel breve: il report contiene la riga «Contrasto testi».
```

Se il doppio clic viene bloccato: `Impostazioni di Sistema → Privacy e sicurezza →
Apri comunque`. Non è stato collaudato su un Mac reale in questa sessione.

---

## 16. Collaudi A–H

| Collaudo | Esito | Evidenza |
|---|---|---|
| **A** Teaser 01 con contrasto + firma | **PARZIALE** | contrasto sì (misurato), firma no (nessuna chiave): consegnato come provvisorio |
| **B** Reel narrativo da JSON con voiceover, sottotitoli, musica | **OFFLINE** | flusso coperto da test con motore simulato; **non** eseguito live |
| **C** Reel con audio originale delle clip | **FATTO** | `test_clip_con_audio_entra_nel_mix_con_trim_e_volume`; cue nel mix |
| **D** Reel intenzionalmente muto | **FATTO** | test 3.7.0 ancora verdi (QC «muto come dichiarato») |
| **E** Reel con intro e outro | **FATTO (logica)** | `test_intro_e_outro_…`; montaggio verificato a livello di timeline |
| **F** Reel senza voce ma con firma | **FATTO (piano audio)** | `test_firma_montata_anche_senza_voiceover`; manca solo la voce reale |
| **G** Testi su superfici molto luminose | **FATTO** | test sfondo chiaro + Reel reale: blu KORA 5,70:1 sulla vela |
| **H** Riuso della firma senza nuova chiamata | **FATTO** | `chiamate_api == 0` in due test distinti |

**Offline vs live vs visivo.** Offline: tutti i test (mock e fixture). Live: nessuno
(manca la chiave). Visivo: fotogrammi 7 s, 13 s, 18 s, 22,5 s ispezionati a mano.

---

## 17. Rollback

| Obiettivo | Comando |
|---|---|
| tornare alla 3.7.0 | `git checkout 6e95d15 -- kora_studio docs tools tests` |
| tornare alla 3.6.23 | `git checkout a827639 -- kora_studio docs tools tests` |

Il database e il Vault non vengono toccati dal rollback del codice: `kora_data` è fuori
dal repository.

---

## Esito ufficiale della suite

Esecuzione: `python3 -m pytest tests/kora_studio -q -n 4 -p no:cacheprovider` — 478,61 s.

| Esito | Numero |
|---|---|
| PASS | **547** |
| FAIL (asserzioni) | **0** |
| SKIP | **3** |
| Worker caduti | **1** |
| Totale raccolto | **551** |

L'unico «fallimento» riportato è un **worker terminato dal sistema** mentre eseguiva
`test_v36_consolidation.py::test_qc_measures_real_loudness` (`node down: Not properly
terminated`): non è un'asserzione fallita. Rieseguito in seriale:

```
pytest tests/kora_studio/test_v36_consolidation.py -q  →  12 passed in 17.76 s
```

I 3 SKIP sono dichiarati dai test stessi quando lo strumento non c'è (FFmpeg/FFprobe)
o quando il controllo dipende da un ambiente che non è quello di collaudo.

Riepilogo dei test nuovi e corretti:

| Gruppo | Test | Esito |
|---|---|---|
| Contrasto e firma 3.7.1 | 26 | **26 PASS** |
| Suite KORA completa | 551 raccolti | **547 PASS, 3 SKIP, 0 FAIL reali** |
| Test `.venv/bin/ffprobe` corretto | 1 | **PASS** (o skip dichiarato se FFprobe manca) |
| Test v361 completo in seriale | 11 | **11 PASS** |
