# Diagnosi — progetto reale `prj_5a32d5e07a`, revisione 61

Fonte: `KORA_AUDIT_3742_20261217-234921.zip` (archivio diagnostico fornito
dall'utente). File letti: `VERSIONE_BACKEND.json`, `FIRMA_SONORA_SHA256.txt`,
`IMPRONTE_VIDEO.txt`, `esportazione/prj_5a32d5e07a_progetto_modificabile.json`,
`esportazione/*.revisione.json`, `progetto/*`.

Backend in esercizio al momento dell'archivio: **3.7.4.2**, canale Arena,
PID 33908, avviato `2026-12-17T20:22:13+00:00`.

Progetto: «KORA — Teaser 01 — Il vento — 25 s», 7 scene, frame
75/50/100/50/125/100/125, `voiceover_abilitato: false`, `senza_voce: true`,
`senza_audio: false`.

---

## Difetto 1 — La tipografia salvata non arrivava al montaggio

Il pannello aveva scritto quattro override di scena:

| Scena | uid | pannello chiede | posizione | colore |
|---|---|---|---|---|
| 3 | `8ecfe606…` | **70 px** | `top`, y −240 | `#F7F3EA` |
| 5 | `e42445af…` | **68 px** | `bottom` | `#F7F3EA` |
| 6 | `e3a1be0b…` | **80 px** | `bottom`, y −60 | `#F7F3EA` |
| 7 (outro) | `b829dfd1…` | **50 px** | `bottom` | **`B59A62`** (oro) |

Il piano con cui è stato montato il Reel (`edit_plan.screen_texts`) dice altro:

| Scena | dimensione usata | posizione usata | colore usato | riquadro misurato |
|---|---|---|---|---|
| 3 | **60.0 px** | `center` | `#F7F3EA` | 665 × 59 px |
| 5 | **52.0 px** | `center` | `#F7F3EA` | 746 × 43 px |
| 6 | **60.0 px** | `center` | `#F7F3EA` | 629 × 55 px |
| 7 | **60.0 px** | `bottom` | `#F7F3EA` | 455 × 59 px |

Cioè: **le quattro dimensioni del pannello non sono mai state usate**, la scena 3
non è andata in alto, e l'oro dell'outro è diventato avorio.

Causa nel codice (`861a494`): `typography.risolvi()` e
`production_json.render_reel(tipografia=…)` funzionavano. Il difetto era nel
**chiamante**: `director.py:1944` (pipeline) ed `export_manager.py:288,311`
(varianti «senza sottotitoli» e «senza musica») chiamavano `render_reel()` senza
`tipografia`, quindi il motore ricadeva sui default di ruolo.

In più, il colore dell'outro era scritto senza `#` (`"B59A62"`): il motore non lo
riconosceva come colore e ripiegava sull'avorio **senza dirlo**.

## Difetto 2 — La cache non si invalidava quando doveva

`edit_plan.scene_render_stats`: **7 scene su 7 con `cache_hit: true`**, anche dopo
aver cambiato testi e colore. `IMPRONTE_VIDEO.txt` mostra impronte ripetute per
le stesse scene (`scene_04` due hash uguali, `scene_01` due hash uguali, ecc.),
con orari diversi (01:10 e 20:29).

Cause: `_scene_cache_key` non includeva l'impianto tipografico né le opzioni
outro, e — al contrario — la chiave dell'anteprima includeva `screen_texts`, che
non stanno nella clip. Risultato: la cache non si invalidava quando serviva
(tipografia) e si invalidava quando non serviva (testo).

## Difetto 3 — La firma sonora spariva con la narrazione spenta

Richiesta esplicita nel progetto:

```json
"reel_spec.firma_vocale": {"abilitata": true, "usa_asset_approvato": true,
  "profilo": "brando", "posizione": "outro", "volume": 0.9, "ducking_musica": true,
  "ingresso_secondi": 0.2, "dissolvenza_musica_sec": 0.8, "testo": "KORA. The Art of Being."}
"mixer.tracce.firma": {"volume": 0.9, "muto": false}
```

Misurato: **`audio_plan.firma: null`**, `audio_plan.voiceover: null`,
`mix_verifica.lufs: −36.0 dB` (praticamente silenzio), durata 25.0 s.

Causa: in `production_json.py` la firma era montata **dentro il ramo del
voiceover**. Con `voiceover_abilitato: false` il ramo non veniva eseguito e la
firma non entrava nemmeno nel piano.

Asset ufficiale (intatto): `kora_sonic_signature.mp3`, SHA-256
`d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`.

## Difetto 4 — Tracciabilità rotta

`*.revisione.json` del progetto: `revisione: null`, `impronta_progetto: null`,
`versione_motore: "3.7.3"` — pur essendo il backend 3.7.4.2.

`IMPRONTE_VIDEO.txt`:

```
prj_5a32d5e07a_preview.mp4                    e5ff00bb4aad6d4b…e2e1
exports/…/prj_5a32d5e07a_reel_final.mp4       e5ff00bb4aad6d4b…e2e1
exports/…/storico/…_revnd_20261217-233748.mp4 e5ff00bb4aad6d4b…e2e1
exports/…/storico/…_revnd_20261217-203117.mp4 357990274af700e7…f456
```

Due esportazioni con lo stesso nome, revisioni diverse, e **niente** che dicesse
quale revisione contenesse quale video: la scheda era vuota proprio nei campi che
servivano.

Cause: `export_manager._dichiara_revisione` leggeva `project["revisione"]` (mai
scritto), `versione_motore` era una costante `"3.7.3"`, e l'archivio in
`storico/` non annotava la revisione.

## Difetto 5 — Cues vuote senza spiegazione

`*_cues.json: []`, `transcript` vuoto, `alignment: "none"`. È coerente con un
progetto senza voce (nessuna parola da allineare), ma nessun documento lo diceva:
chi apriva l'esportazione vedeva un file vuoto e pensava a un guasto.

---

## Le cinque priorità del mandato e dove sono state risolte

| Priorità | Dove |
|---|---|
| 1. tipografia → FFmpeg | `preferenze.argc_render` + `director.argomenti_testi` usati da pipeline, anteprima e varianti |
| 2. preferenze e cache | `preferenze.risolvi` (conflitti dichiarati), `_scene_cache_key` senza testi, `impronta_anteprima` con tipografia e outro |
| 3. firma indipendente dalla voce | `director.firma_per_piano` + `preferenze.firma` + `plan_audio(firma=…)` |
| 4. tracciabilità | scheda con revisione/versione/impronta/orari, archivio annotato, `render_state` con la versione reale, `/revisioni` e `/render-state` leggibili |
| 5. verifica dagli endpoint veri | `tools/audit_3743/collaudo_3743.py` (13 controlli, tutti superati) |
