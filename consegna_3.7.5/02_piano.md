# 02 — Il Piano Effettivo di Composizione

`kora_studio/agents/piano_composizione.py` — protocollo
`kora-piano-composizione/1`, versione motore `3.7.5`.

## Che cosa contiene

```jsonc
{
  "protocollo": "kora-piano-composizione/1",
  "versione_motore": "3.7.5",
  "progetto": "prj_…", "revisione": 61,
  "risoluzione": {"larghezza": 1080, "altezza": 1920, "fps": 25},
  "scene": [{
    "numero": 3, "uid": "…", "inizio": 5.0, "fine": 9.0, "durata": 4.0,
    "elementi": [{
      "id": "el:8ecfe606:0", "ruolo": "editoriale",
      "testo": "Qualcosa sta cambiando.", "inizio": 0.0, "fine": 4.0,
      "attivo": true, "origine": {"fonte": "import", "campo_originale": "screen_texts"},
      "stile": {"dimensione": 70.0, "posizione": "top", …},
      "provenienza": {"dimensione": "scena", "posizione": "scena", …},
      "disegnabile": true, "disegnato_da": "tipografia"
    }],
    "sottotitoli": {"attivo": false, "stile": "serif_ivory",
                    "motore": "hyperframes_captions", "motivo": "nessun sottotitolo nella scena"},
    "duplicati": []
  }],
  "chiusura": {"logo": "vault:logo", "payoff": "", "footer": "",
               "payoff_stile": {}, "dissolvenza_finale_sec": 0.0,
               "da": "preferences.outro_testi"},
  "audio": {"voce": {...}, "firma": {...}, "musica": {...}, "effetti": {...},
            "clip": {...}, "master_muto": false, "narrazione_attiva": false,
            "conflitti": [...]},
  "conflitti": [...],
  "fonti": {"scene": "storyboard (elementi)", "tipografia": "preferences.tipografia",
            "chiusura": "preferences.outro_testi", "audio": "preferences.mixer + preferenze",
            "json": "solo inizializzazione: non partecipa al calcolo"},
  "impronta": "…64 hex…", "impronta_testi": "…64 hex…"
}
```

## Precedenze (una sola regola, dichiarata)

```
ruolo  <  import (JSON)  <  progetto  <  scena  <  elemento (scelto dopo)
```

- il valore **importato** dal JSON è un punto di partenza: progetto e scena
  possono correggerlo (è il caso della scena 3: 60 px nel JSON, **70 px** nello Studio);
- lo stile scelto **dopo** (Studio, chiusura, payoff) è una decisione e vince su tutto;
- l'override si aggancia all'**id** dell'elemento (`el:…`), non alla posizione:
  aggiungere un testo non trasferisce più lo stile di un altro;
- `provenienza` dice, campo per campo, da quale livello viene il valore.

## Chi legge il piano

| percorso | come |
| --- | --- |
| anteprima (`CinematicPreviewRenderer.render`) | `preferenze.scala_piano(piano, 0.5)` → `composizione.segmenti_piano` |
| montaggio (`CinematicEditor.render_reel`) | `piano` → `composizione.segmenti_piano` (1080×1920) |
| esportazione e varianti (`export_manager`) | `preferenze.argc_render` (+ piano della variante «senza musica») |
| produzione da JSON (`production_json`) | `argc_render` → `piano`, `piano_audio` |
| pannello Tipografia | legge gli **elementi** (`id`, `ruolo`, `attivo`, `testi_eliminati`) |
| Mixer | `piano_composizione.audio_del_progetto` |

Il JSON del `reel_spec` si consulta **soltanto** all'inizializzazione:
`piano_composizione.materializza_stato_iniziale(prefs, normalizzato)` trasferisce
chiusura, contrasto, mixer e stile dei sottotitoli nelle preferenze del progetto
al momento dell'importazione, e lascia traccia in `preferences.stato_iniziale`.

## Il canale sottotitoli (decisione 2)

Non è un elemento: ha motore proprio (`hyperframes_captions`), stile proprio
(`caption_style` di scena o di progetto), attivazione indipendente e tempi
propri. Nel piano compare come `scene[].sottotitoli`, con `motivo` quando è
spento (`"stile sottotitoli spento"`, `"nessun sottotitolo nella scena"`,
outro). Spegnerlo non tocca gli elementi editoriali.

## L'audio (una sola decisione)

`audio_del_progetto()` restituisce le cinque tracce con guadagno, muto,
dissolvenze e ducking, più i conflitti dichiarati:

- `voce` — spenta se `voiceover_abilitato` è falso, con `motivo`;
- `firma` — **indipendente** dalla voce: si monta anche con la narrazione spenta,
  `config` dal progetto, `chiamate_api: 0` (asset approvato riusato);
- `master_muto` (`senza_audio`) — silenziamento totale, distinto dalla narrazione
  spenta: azzera i guadagni e resta dichiarato come conflitto con la firma.

## Perché non è un doppione in più

`impronta` e `impronta_testi` sono SHA-256 del piano: le cache (clip di scena,
anteprima, revisione) si invalidano su ciò che **finisce nei pixel**, non su un
campo legacy. `impronta_della_clip` copre solo chiusura e risoluzione: la clip di
scena non contiene testo, e una correzione di testo non deve rigenerare sette
clip.
