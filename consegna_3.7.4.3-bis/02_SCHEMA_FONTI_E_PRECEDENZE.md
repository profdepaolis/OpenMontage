# 02 · Schema delle fonti e regole di precedenza

Questo documento definisce **una** risposta alla domanda che oggi ha nove risposte: *che cosa disegna questo progetto, in questa revisione, adesso?*

È una proposta di struttura, non un'implementazione: nessun file del motore è stato modificato.

---

## 1. Principio

> Il JSON importato **inizializza** il progetto. Dopo l'importazione l'unica fonte autorevole è lo stato salvato del progetto (scene + preferenze + revisioni). Una modifica dell'utente prevale **sempre**, anche quando vale `false`, `0` o `""`. Il JSON non viene mai riletto per decidere i pixel; viene letto solo per mostrare «cosa era stato chiesto all'inizio».

Conseguenze operative:

1. **niente doppia rappresentazione**: un testo è *un* elemento con *un* identificativo;
2. **precedenza per presenza**, non per verità: `chiave in dict` decide chi vince, non `if valore:`;
3. **provenienza dichiarata e vera**: per ogni campo del piano effettivo si dice da quale livello arriva;
4. **un solo consumatore**: Typography Studio, anteprima, MP4, varianti ed esportazioni leggono lo stesso oggetto.

---

## 2. Le fonti, dopo la correzione

| # | fonte | contenuto | vita | chi la scrive | chi la legge |
|---|---|---|---|---|---|
| F0 | **JSON originale** (`kora-reel/1|2`) | richiesta iniziale: testi, durate, contrasto, firma, musica | immutabile, archiviata accanto al progetto | importazione | solo il pannello «origine dati» e la diagnosi; **mai** il render |
| F1 | **scene** (`storyboard_json`) | elementi di testo con identità stabile, tempi, ruolo, stile proprio; sottotitoli del parlato; titoli autonomi; logo/payoff | modificabile, versionata | pannelli Testi/Tipografia/Scena, Caption | piano effettivo |
| F2 | **tipografia** (`preferences.tipografia`) | stile di progetto, di scena, di elemento; contrasto | modificabile, versionata | Typography Studio | piano effettivo |
| F3 | **mixer** (`preferences.mixer`) | cinque tracce, volumi, muti, dissolvenze | modificabile, versionata | Mixer | piano audio |
| F4 | **voce** (`preferences.voce_diretta`, `voiceover_abilitato`, `senza_voce`, `senza_audio`) | narrazione on/off, profilo, velocità | modificabile, versionata | Voice Director | piano audio |
| F5 | **chiusura** (`preferences.outro_testi`, `reel_spec.testi_outro` solo come valore iniziale) | payoff, footer, dissolvenza finale | modificabile | pannello Chiusura | piano effettivo |
| F6 | **preset di montaggio** | stile caption di ripiego, warmth, transizioni | costante di prodotto | codice | piano effettivo, come **livello più basso** |
| F7 | **revisioni** (`project_versions`) | fotografia dell'intero stato a ogni scrittura | append-only | `_persist_scenes`, `salva_preferenze` | ripristino, tracciabilità |

**Regola F0**: a partire dalla prima scrittura dell'utente, F0 non partecipa più al calcolo. Se un campo manca in F1-F5, si scende a F6 e poi al default dichiarato — *non* si risale al JSON.

---

## 3. L'elemento di testo: una sola forma

```jsonc
{
  "id": "el:8ecfe606:0",            // stabile: uid scena + progressivo assegnato una volta
  "ruolo": "editoriale",            // titolo | editoriale | sottotitolo | payoff | logo | cta | nota
  "testo": "Qualcosa sta cambiando.",
  "inizio": 0.0,                    // secondi relativi alla scena
  "fine": 4.0,
  "attivo": true,                   // false = elemento eliminato ma conservato (annullabile)
  "origine": {
    "fonte": "import",              // import | titolo_legacy | sottotitolo_parlato | utente
    "campo_originale": "title_text",// da dove viene, per la tracciabilità
    "revisione": 61,
    "nota": "testo identico a testi_schermo[0]: unificato in migrazione"
  },
  "stile": {                        // solo ciò che questo elemento dichiara
    "dimensione": 70, "posizione": "top", "colore": "#F7F3EA"
  }
}
```

Proprietà che oggi mancano e che servono al mandato:

* `id` stabile: eliminare un elemento **non** deve rinumerare gli altri (oggi gli stili per-elemento sono indicizzati per posizione: `typography_studio.py:236-247`, `typography.py:717-722`);
* `attivo: false` invece della cancellazione: l'eliminazione è una scelta, non una perdita; e non può «riemergere» da un campo legacy;
* `ruolo` esplicito: distingue testo editoriale, sottotitolo del parlato, titolo autonomo intenzionale, payoff/logo, CTA;
* `origine`: dice se il testo è nato dal JSON, da un titolo legacy unificato o da una scrittura dell'utente — è l'informazione senza cui non si può migrare senza distruggere.

### Ruoli e motori

| ruolo | disegnato da | note |
|---|---|---|
| `editoriale`, `titolo`, `cta`, `nota` | motore tipografico (`text_overlay`) | tipografia, contrasto, animazioni, safe area |
| `sottotitolo` | motore caption (`hyperframes_captions`) | karaoke/word timing, stile caption |
| `payoff`, `logo` | clip di chiusura (`render_logo_outro_frame`) | incisi nella clip, mai sovrapposti |

Un elemento con ruolo `titolo` **non** è un sottotitolo e **non** viene disegnato dal motore caption; un sottotitolo **non** viene disegnato dal motore tipografico. La doppia scrittura nasce proprio dal non avere questa distinzione.

---

## 4. Precedenza, campo per campo

Ordine dal più basso al più alto; **vince il primo che dichiara il campo** (presenza, non verità).

| grandezza | 1 (basso) | 2 | 3 | 4 | 5 (alto) |
|---|---|---|---|---|---|
| testo, inizio, fine, attivo | default di ruolo | import (F0 → F1, solo all'import) | scena | elemento | scrittura utente nella revisione corrente (è la stessa riga F1: prevale perché *ultima*) |
| famiglia, dimensione, peso, interlinea, spaziatura, colore, posizione, allineamento, larghezza_massima, gestione_righe | stile di ruolo (`STILI_RUOLO`) | import del testo | progetto (`tipografia.globale`) | scena | elemento |
| animazione ingresso/uscita, durata animazione | ruolo | import | progetto | scena | elemento |
| contrasto: `automatico`, `colore`, `correzioni_automatiche`, `consenti_riposizionamento` | default | **solo come base iniziale all'import** (F0 → F2) | progetto | scena | elemento |
| contrasto: `ombra`, `contorno`, `gradiente`, `sfondo` | default | idem | progetto | scena | elemento |
| `rapporto_minimo` | 4,5 | import | progetto | scena | elemento |
| sottotitoli: stile, tempi | preset (F6) | scena (`caption_style`, `caption_overrides`) | — | — | scrittura utente |
| payoff, footer, dissolvenza finale | spento / 0,5 s | import | progetto (`outro_testi`) | — | scrittura utente |
| voce: profilo, velocità, emozione | preset | import (`reel_spec.voce`) | progetto (`voce_diretta`, `project.voice_id`) | — | scrittura utente |
| narrazione on/off | default | `senza_voce` | `voiceover_abilitato` (più specifico) | `senza_audio` (spegne tutto) | scrittura utente |
| firma sonora | spento | import (`firma_vocale`) | progetto (Mixer) | — | scrittura utente |
| musica, ambienti, effetti, clip | default | import | progetto (Mixer) | — | scrittura utente |

**Eccezioni dichiarate** (non silenziose):

* `senza_audio: true` spegne musica e voce, **non** la firma sonora (è brand, non narrazione);
* `voiceover_abilitato` prevale su `senza_voce` (più specifico) e il conflitto viene mostrato;
* nell'outro, un testo `center`/`top` viene portato in `bottom` **solo** se l'utente non ha dichiarato una posizione per quell'elemento (oggi viene forzato sempre: `text_overlay.py:651-659`).

### Le tre regole che il mandato chiede esplicitamente

1. **`false`, `0`, `""` sono valori, non assenze.** Nessun `or` di comodo su un campo dichiarato.
   Casi oggi sbagliati: `render_state.opzioni_outro` (`0` → 0,5); `text_overlay.segmenti_testo` (`fine: 0` → fine scena); `scene_editor.py:226-229` (`subtitle_text` vuoto → riscritto dal parlato); `preferenze.testi` (rinforzi del `reel_spec` sovrascritti sul progetto).
2. **Modificare posizione o dimensione non tocca il contrasto.** Lo stile risolto è immutabile nella parte non modificata; il contrasto manuale resta manuale e il colore scelto resta scelto. Oggi il pannello si comporta così (§4.4 della diagnosi), ma i percorsi di render possono riaccendere l'automatico quando il livello di contrasto manca: la correzione è che il piano effettivo porti **sempre** un blocco `contrasto` risolto, e che nessun chiamante possa passare un `contrasto_auto` che scavalchi lo stile.
3. **Nessun doppione per costruzione.** All'import, se il titolo legacy coincide (a meno di spazi/maiuscole) con il primo testo editoriale, **non** si crea un secondo elemento: si annota `origine.campo_originale = "title_text"`. Se i due testi sono diversi, restano entrambi e il pannello li mostra come due elementi distinti (nessun «titolo» implicito).

---

## 5. Il Piano Effettivo di Composizione (PEC)

Un solo oggetto, calcolato una volta per revisione, consumato da tutti:

```jsonc
{
  "protocollo": "kora-piano-composizione/1",
  "progetto": "prj_5a32d5e07a",
  "revisione": 66,
  "impronta": "sha256:…",             // su tutto ciò che segue
  "risoluzione": {"larghezza": 1080, "altezza": 1920, "fps": 25},
  "scene": [
    {
      "numero": 3, "uid": "8ecfe606…", "inizio": 5.0, "fine": 9.0,
      "elementi": [
        {
          "id": "el:8ecfe606:0", "ruolo": "editoriale",
          "testo": "Qualcosa sta cambiando.", "inizio": 0.0, "fine": 4.0,
          "stile": {"famiglia": "brand_default", "dimensione": 70, "posizione": "top",
                    "colore": "#F7F3EA", "allineamento": "center",
                    "animazione_ingresso": "fade_in", "animazione_uscita": "dissolvenza_lenta",
                    "durata_animazione": 0.45,
                    "contrasto": {"automatico": false, "colore": "#F7F3EA",
                                  "correzioni_automatiche": false,
                                  "ombra": {"attiva": true, "opacita": 0.45,
                                            "raggio": 7, "offset": 3}}},
          "provenienza": {"dimensione": "scena", "posizione": "scena",
                          "colore": "scena", "contrasto": "progetto"},
          "contrasto_deciso": {"rapporto": 7.1, "sotto_soglia": false, "colore_hex": "#F7F3EA",
                               "spostato": false, "correzioni": "spente"},
          "disegnato_da": "tipografia"
        }
      ],
      "sottotitoli": [],                       // motore caption: vuoto o cue
      "chiusura": {"payoff": "", "footer": ""}
    }
  ],
  "audio": {"voce": {...}, "firma": {...}, "musica": {...}, "effetti": {...}, "clip": {...}},
  "conflitti": [ {"chiavi": ["senza_voce","voiceover_abilitato"], "risoluzione": "voiceover_abilitato"} ]
}
```

Regole del PEC:

* **chi costruisce**: una sola funzione (`preferenze.piano_composizione(project)`), che legge F1-F6 e **mai** F0;
* **chi consuma**: Typography Studio (per l'anteprima di un elemento), `CinematicPreviewRenderer.render`, `CinematicEditor.render_reel`, `export_manager` (varianti), `render_state.scrivi` (manifest);
* **differenza ammessa tra anteprima e MP4**: solo `risoluzione`, `fps`, `crf`, timeout; il piano si riscala con una funzione unica (`preferenze.scala_impianto`, già esistente) e l'impronta registra la risoluzione per cui è stato usato;
* **manifest**: accanto a `impronta`, il manifest elenca per ogni scena gli elementi **disegnati** con `id`, ruolo, box, colore e provenienza. Se un pixel non è nel piano, è un difetto misurabile — oggi non lo è.

### Cosa garantisce, rispetto al difetto

| oggi | con il PEC |
|---|---|
| l'anteprima disegna `title_text` con un motore parallelo | il piano contiene un elemento `el:…` con ruolo `editoriale` e un solo `disegnato_da` |
| il MP4 ignora `title_text` | stesso piano, stessa lista di elementi |
| la produzione da JSON passa un contrasto diverso | il contrasto è dentro lo stile risolto; il chiamante non può scavalcarlo |
| modificare la posizione può riaccendere il contrasto | lo stile è risolto una volta; il contrasto non dipende dai campi modificati |
| il manifest non dice quante scritte ci sono | il manifest elenca gli elementi disegnati, uno per uno |

---

## 6. Identità e cache

* **Identità**: `scene_uid` (esiste già) + `elemento.id` (nuovo, assegnato una volta e conservato). Gli override di tipografia puntano all'`id`, non all'indice.
* **Impronta dei testi** (`impronta_testi`): deve coprire **tutti** gli elementi disegnati — editoriali, titoli, sottotitoli, chiusura — perché è ciò che entra nei pixel.
* **Chiave della clip di scena**: deve **escludere** tutto ciò che è testo (`title_text`, `subtitle_text`, `screen_texts`, `caption_style`, `caption_overrides`), come già dichiara il commento alle righe 142-148 di `cinematic_editor.py`, e includere solo ciò che è inciso: materiale, crop, movimento, durata, warmth, opzioni della clip di chiusura.
* **Nome dei PNG dei testi**: deve contenere l'impronta dello stile (`text_s03_el8ecfe606_0_<hash>.png`) per rendere ripetibili le verifiche sui livelli; oggi il nome è fisso e i file si sovrascrivono.

---

## 7. Che cosa **non** cambia

* Il formato `kora-reel/1|2` accettato in importazione resta valido: si aggiungono campi, non si tolgono.
* `storyboard_json` resta la persistenza delle scene: gli elementi di testo sono una lista dentro la scena, come oggi `screen_texts`.
* Le revisioni restano fotografie complete: la migrazione produce **una nuova revisione**, non riscrive le precedenti.
* I pannelli esistenti (Testi, Tipografia, Scena, Caption, Mixer, Voice Director) restano: cambia da dove leggono, non cosa mostrano.
