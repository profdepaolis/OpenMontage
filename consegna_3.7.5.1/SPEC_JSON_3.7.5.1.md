# SPECIFICA JSON KORA STUDIO — `kora-reel/2` (versione 3.7.5.1)

Documento autonomo. Contiene tutto quello che serve a **ChatGPT** per scrivere un
file che KORA Studio Light importa senza perdere nulla. Non dipende da altri
documenti della consegna: se cambia una regola, cambia questo file.

- prodotto: **KORA Studio Light 3.7.5.1** (macOS Intel, ma il formato è lo stesso su ogni piattaforma)
- protocollo: **`kora-reel/2`** — la forma `kora-reel/1` è ancora accettata e viene convertita
- stato: **non è ancora baseline stabile**. La baseline ufficiale resta la 3.7.5 fino alla
  conclusione delle verifiche sul Mac Intel. Questo documento descrive il comportamento
  **verificato** della 3.7.5.1 (collaudo isolato 32/32 e suite a confronto, vedi `06_suite_e_limiti.md`).

---

## 1. Forma del file

```json
{
  "formato": "kora-reel/2",
  "progetto": {
    "titolo": "KORA — Teaser 02 — Il mare si impara",
    "obiettivo": "far sentire il mare come una cosa che si impara",
    "pubblico": "adulti curiosi",
    "call_to_action": "29 e 30 dicembre, al Porto Vecchio",
    "tema": "mare",
    "preset": "KORA Cinematic Identity",
    "produzione": "motore",
    "modalita_creativa": "TEASER",
    "formato_video": "9:16",
    "durata_secondi": 20,
    "fps": 25,
    "voiceover_abilitato": false
  },
  "scene": [
    {
      "numero": 1,
      "durata_secondi": 3.0,
      "inquadratura": "primissimo_piano",
      "movimento": "slow_push_in",
      "transizione": "none",
      "materiale": "mare_01.mp4",
      "testi_schermo": [
        {
          "testo": "Il mare si impara.",
          "inizio": 0,
          "fine": 3,
          "ruolo": "titolo",
          "posizione": "center",
          "dimensione": 68,
          "font": "kora_sans",
          "colore": "#F7F3EA",
          "contrasto": { "automatico": true, "autorizzazione": "esplicita" }
        }
      ]
    }
  ]
}
```

Blocchi facoltativi: `musica`, `ambienti`, `mixer`, `materiali`, `testi_outro`,
`testi_contrasto`, `caption_style`, `firma_vocale`, `voce`, `intro`, `outro`,
`limiti_render`, `note`.

---

## 2. `testi_schermo`: la parte che conta

Da 3.7.5.1 ogni campo dichiarato **arriva ai pixel**. Prima si perdeva tutto ciò
che non era nel blocco annidato `stile` (era il difetto D1: l'elemento nasceva
con `stile: {}` e il motore applicava i default del ruolo).

### 2.1 Due forme, la stessa cosa

Ogni testo può dichiarare lo stile **piatto** (forma che il protocollo valida):

```json
{ "testo": "Il mare si impara.", "posizione": "bottom", "dimensione": 73, "font": "kora_sans", "colore": "#B59A62" }
```

oppure **annidato**:

```json
{ "testo": "Il mare si impara.", "stile": { "posizione": "bottom", "dimensione": 73, "famiglia": "space_grotesk", "colore_hex": "#B59A62" } }
```

Se lo stesso campo compare in entrambe le forme **vince il campo piatto**, e il
conflitto viene registrato nell'elemento in `origine.conflitti` (non si risolve
in silenzio). Da 3.7.5.1 i due nomi sono intercambiabili anche per i campi che
prima esistevano solo in una forma.

### 2.2 Vocabolario dei campi

| campo | valori / forma | note |
| --- | --- | --- |
| `testo` (o `text`) | stringa | obbligatorio |
| `inizio`, `fine` | secondi nella scena | `fine > inizio` |
| `ruolo` | `titolo`, `sottotitolo`, `didascalia`, `payoff`, `altro` | decide i default |
| `posizione` (o `position`) | `center`, `top`, `bottom`, `top_left`, `top_right`, `bottom_left`, `bottom_right` | |
| `dimensione` (o `dimensione_px`, `size_px`, `font_size`, `dimension`) | pixel interi, 12–320 | è la dimensione **delle lettere**, verificata sui pixel |
| `font` / `famiglia` | `kora_sans`, `kora_serif`, `kora_serif_italic`, `space_grotesk`, `playfair`, `brand_default` | vedi §2.3 |
| `peso` | 300–900 | |
| `colore` / `colore_hex` (o `color`) | `#RRGGBB` | un colore dichiarato **è una scelta**: vince su avorio/blu automatici |
| `opacita` | 0–1 | |
| `allineamento` (o `align`) | `left`, `center`, `right` | |
| `interlinea` | moltiplicatore 0,8–2,0 | |
| `spaziatura` | px | |
| `larghezza_massima` | px o `null` | |
| `gestione_righe` | `auto`, `una_riga`, `a_capo` | |
| `animazione_ingresso` / `animazione_uscita` | `nessuna`, `fade_in`, `fade_out`, `fade_in_out`, `slide_up`, `slide_down`, `scale_in` | |
| `durata_animazione` | secondi | |
| `ombra`, `contorno`, `gradiente`, `sfondo` | blocco o `none` | vedi §3 |
| `contrasto` | blocco | vedi §3 |

`stile` (o `style`, `tipografia`) è il contenitore annidato: accetta gli stessi
nomi di campo, senza i sinonimi.

### 2.3 Famiglie: due vocabolari, una traduzione

Il protocollo e il motore tipografico usano nomi diversi per la stessa famiglia.
La traduzione è fissa e verificata:

| nel file | nel motore |
| --- | --- |
| `kora_sans`, `sans`, `grotesk` | `space_grotesk` |
| `kora_serif`, `serif` | `brand_default` |
| `kora_serif_italic`, `serif_italic` | `playfair` |
| `space_grotesk`, `playfair`, `brand_default` | invariati |

Scrivere `kora_sans` e `space_grotesk` produce **lo stesso risultato**: non è
più un campo «sconosciuto» che ricadeva su Playfair.

### 2.4 Precedenza, per campo

Ogni campo dello stile si risolve da solo, dal più forte al più debole:

1. **modifica manuale** nel pannello (a livello di testo, scena o progetto);
2. **valore esplicito del file** (piatto o annidato) — `stile_origine: "import"`;
3. **preset del progetto**;
4. **default del ruolo**.

La conseguenza pratica: un preset non può più scavalcare quello che il file ha
dichiarato. Se serve cambiare un valore importato, si cambia **quel campo** nel
pannello: gli altri restano come nel file.

A parità di livello decide la specificità dell'ambito:
`elemento > testo > scena > progetto > default`. È la regola che, nella 3.7.5.1,
impedisce a un colore globale di cancellare la scelta fatta su una scena.

### 2.5 Il rapporto dell'importazione

`POST /api/reel/importa` restituisce, dentro `report`:

```json
"tipografia": {
  "testi": 6,
  "con_stile_esplicito": 6,
  "senza_stile": 0,
  "campi_conservati": ["colore_hex", "dimensione", "famiglia", "posizione"],
  "conflitti_risolti": {},
  "precedenza": ["modifica manuale (pannello: progetto, scena, testo)", "..."]
}
```

Se `senza_stile` non è `0`, il file dichiarava testi senza alcuno stile: non è un
errore, ma conviene scriverlo.

---

## 3. Contrasto: misurare non è correggere

Il blocco `contrasto` si può mettere in testa al testo o dentro `stile`; se ci
sono entrambi, campo per campo vince quello in testa al testo.

| chiave | valori | significato |
| --- | --- | --- |
| `automatico` | `true` / `false` | il motore misura la luminanza dell'area sotto le lettere |
| `colore` / `colore_hex` | `#RRGGBB` o `auto` | un colore dichiarato è una scelta: non viene sostituito |
| `rapporto_minimo` | numero, tipicamente 4.5–7.0 | soglia; si usa sempre il più severo fra richiesta e margine di compressione |
| `consenti_riposizionamento` | `true` / `false` | se `false` il motore non sposta il testo |
| `correzioni_automatiche` | `true` / `false` (default `false`) | autorizza velo, gradiente, spostamento |
| `autorizzazione` | `"negata"`, `"esplicita"`, `"ereditata"` | **nuovo in 3.7.5.1**: vedi sotto |
| `ombra`, `contorno`, `gradiente`, `sfondo` | blocco o `none` | rinforzi dichiarati |

Semantica di `autorizzazione`:

- **`negata`** — l'utente ha spento le correzioni automatiche. Il motore misura,
  dichiara il rapporto e **non** aggiunge velo, gradiente o spostamenti, **non**
  cambia il colore dichiarato. Ombra e contorno **già dichiarati** restano: non
  si accendono e non si spengono. Nel risultato: `correzioni_applicate: []`,
  `intervento: "ombra"` se un'ombra dichiarata c'è, `posizione_scelta` assente.
- **`esplicita`** — le correzioni sono autorizzate: il motore può aggiungere
  scrim, gradiente localizzato, riposizionamento, e lo dichiara in
  `correzioni_applicate`.
- **`ereditata`** (default, e comportamento dei progetti creati prima) — si
  comporta come la 3.7.5: nulla cambia d'aspetto senza una decisione.

Regola che vale sempre: **un contrasto sotto soglia non viene mai nascosto**.
Se il rapporto misurato è 1,07 su una soglia di 6,08 con le correzioni negate,
il rapporto QC lo dice con quel numero.

Un blocco `stile` che dichiara `colore` sopra `colore_hex` (o viceversa) non è un
conflitto: sono lo stesso campo, e vale quello del livello più forte.

---

## 4. Transizioni: dichiarate, non applicate

`transizione` accetta `none`, `cross_dissolve`, `warm_fade`, `cut_on_motion`,
`fade_black` (anche in italiano: `nessuna`, `dissolvenza`, `dissolvenza
incrociata`, …).

**In questa versione il montaggio non applica transizioni fra le scene.** Il
valore viene registrato nel progetto, mostrato nel pannello, scritto nel piano di
composizione (`applicata_dal_montaggio: false`) e nel manifest
(`transition_applied: false`). L'unica dissolvenza realmente applicata è quella
finale del Reel (`testi_outro.dissolvenza_finale_sec`; il progetto la conserva
come `dissolvenza_finale_sec`).

Scrivere una transizione è lecito e utile: resta nel progetto per quando il
montaggio la applicherà. Non aspettarti di vederla nel video.

---

## 5. Limiti del formato

| limite | valore |
| --- | --- |
| numero di scene | 1–30 |
| durata di una scena | 0,5–60 s |
| durata totale | 3–180 s |
| testi per scena | massimo 6 |
| fps ammessi | 24, 25 (default), 30, 60 |
| formati video | `9:16` (default), `4:5`, `1:1`, `16:9` |
| materiali | `.jpg .jpeg .png .heic .mp4 .mov .m4v` |
| preset | `KORA Cinematic Identity`, `KORA Experience`, `KORA Seasonal`, `KORA Editorial`, `KORA Custom` |
| voci | `brando`, `tiziana`, `felice` |
| modalità creative | `NARRATIVE`, `CINEMATIC`, `TEASER`, `VISUAL_ONLY`, `CUSTOM` |

Consigli non bloccanti: ≤ 2,6 parole al secondo, sottotitoli ≤ 84 caratteri,
4–9 scene, 15–45 s.

---

## 6. Che cosa KORA garantisce e che cosa no

Garantisce, con prove sui pixel:

- la **dimensione** dichiarata è quella delle lettere disegnate (non quella del
  riquadro), con scarto misurato entro il 15 %;
- la **posizione** dichiarata è quella usata per il disegno;
- la **famiglia** dichiarata arriva al font usato (`kora_sans` ≠ Playfair);
- il **colore** dichiarato è quello dei pixel del testo.

Non garantisce (dichiarato, non nascosto):

- transizioni fra scene (registrate, non applicate);
- un contrasto minimo quando le correzioni sono negate: in quel caso il rapporto
  è misurato e dichiarato, non aggiustato;
- che un progetto importato **prima** della 3.7.5.1 recuperi gli stili persi:
  quelli non sono più nel progetto e servono una reimportazione del JSON
  (l'aggiornamento non riscrive i progetti esistenti).

---

## 7. Prima di consegnare un file a KORA

1. `formato` = `kora-reel/2`; `progetto.titolo`, `durata_secondi`, `fps` presenti.
2. ogni scena ha `numero`, `durata_secondi`, `inquadratura`, `movimento`,
   `transizione`, `materiale`.
3. ogni `testi_schermo` ha `testo`, `inizio`, `fine` e, se conta, `posizione`,
   `dimensione`, `font`, `colore` **in forma piatta**.
4. `fine > inizio`, testo interamente dentro la durata della scena.
5. se le correzioni automatiche non devono toccare il visual:
   `"contrasto": { "autorizzazione": "negata" }`.
6. nessuna transizione dichiarata «come se» fosse visibile: §4.
7. i materiali citati esistono, con il nome esatto (maiuscole comprese), o sono
   nella sottocartella `materiali/` accanto al JSON.

Un file che rispetta questi sette punti si importa senza avvisi di protocollo e
con `report.tipografia.senza_stile = 0`.

---

## 8. Esempio minimo completo

```json
{
  "formato": "kora-reel/2",
  "progetto": {
    "titolo": "KORA — Teaser 02 — Il mare si impara",
    "obiettivo": "il mare come cosa che si impara",
    "pubblico": "adulti curiosi",
    "call_to_action": "29 e 30 dicembre",
    "tema": "mare",
    "preset": "KORA Cinematic Identity",
    "produzione": "motore",
    "modalita_creativa": "TEASER",
    "formato_video": "9:16",
    "durata_secondi": 12,
    "fps": 25,
    "voiceover_abilitato": false,
    "testi_contrasto": { "automatico": true, "autorizzazione": "negata" }
  },
  "musica": { "traccia": "kora_mare", "volume": 0.35 },
  "scene": [
    {
      "numero": 1,
      "durata_secondi": 3.0,
      "inquadratura": "primissimo_piano",
      "movimento": "slow_push_in",
      "transizione": "none",
      "materiale": "mare_01.mp4",
      "testi_schermo": [
        {
          "testo": "Il mare si impara.",
          "inizio": 0, "fine": 3, "ruolo": "titolo",
          "posizione": "bottom", "dimensione": 73,
          "font": "kora_sans", "colore": "#B59A62",
          "contrasto": { "autorizzazione": "negata" }
        }
      ]
    },
    {
      "numero": 2,
      "durata_secondi": 3.0,
      "inquadratura": "campo_ampio",
      "movimento": "static_breathe",
      "transizione": "cross_dissolve",
      "materiale": "mare_02.mp4",
      "testi_schermo": [
        {
          "testo": "Non si spiega.",
          "inizio": 0, "fine": 3, "ruolo": "sottotitolo",
          "posizione": "top", "dimensione": 80,
          "font": "kora_serif", "colore": "#F7F3EA"
        }
      ]
    }
  ],
  "testi_outro": { "payoff": "The Art of Being.", "footer": "KORA", "dissolvenza_finale_sec": 0.5 }
}
```

Con questo file: la scena 1 tiene `bottom` e 73 px in `space_grotesk`, colore
`#B59A62`; la scena 2 tiene `top` e 80 px in `brand_default`; la transizione
`cross_dissolve` è **registrata e non applicata**; il contrasto della scena 1 è
misurato e non corretto.

---

*Specifica JSON KORA Studio Light 3.7.5.1 · documento autonomo, generato dalla
consegna `consegna_3.7.5.1/`. Riferimento permanente per ChatGPT: se una regola
di questo file contraddice un altro documento, vale questo.*
