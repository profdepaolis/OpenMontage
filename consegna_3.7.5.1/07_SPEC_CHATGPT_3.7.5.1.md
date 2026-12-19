# Scheda per ChatGPT — cosa può scrivere nel JSON, da 3.7.5.1

Il documento di riferimento completo è `docs/KORA-Studio-ChatGPT-Reel-Spec-v2.md`
(aggiornato: nuova **§5.2**, più §10 retrocompatibilità e §12 «cosa l'app non fa»). Qui la
versione da incollare in un prompt di sistema o in una conversazione.

## Regola

Un campo scritto nel JSON **o arriva al video, o produce un avviso**. Non esiste il terzo
caso, quello silenzioso. Se un valore è conservato ma non applicato dal montaggio, la
risposta dell'importazione lo dice.

## `testi_schermo[]` — forma consigliata

```json
{
  "testo": "Il vento ha una nuova direzione.",
  "inizio": 1.0,
  "fine": 6.5,
  "posizione": "bottom",
  "dimensione": 73,
  "font": "kora_serif",
  "colore": "#F7F3EA",
  "allineamento": "center",
  "spaziatura": 1,
  "opacita": 1.0,
  "interlinea": 1.15,
  "peso": 500,
  "animazione_ingresso": "fade_in",
  "animazione_uscita": "fade_out",
  "contrasto": {
    "automatico": true,
    "correzioni_automatiche": false,
    "consenti_riposizionamento": false,
    "rapporto_minimo": 4.5
  }
}
```

Il blocco `stile` (o `tipografia`) è equivalente, e può contenere gli stessi campi:
usarlo quando il file è generato da un sistema che ragiona per oggetti.

## Che cosa ottiene, campo per campo

| campo | arriva al video | note |
| --- | --- | --- |
| `testo`, `inizio`, `fine` | sì | tempi relativi all'inizio della scena; `fine` non oltre la durata |
| `posizione` | sì | `center top bottom top_left top_right bottom_left bottom_right` |
| `dimensione` | sì | 18–220 px; **vince sul default di ruolo e sul preset** |
| `font` | sì | `kora_serif` (Playfair), `kora_sans` (Space Grotesk), `brand_default` |
| `colore` | sì | `#RRGGBB`, `#RGB` o nome della palette (`avorio`, `oro`, `blu_kora`) |
| `allineamento`, `spaziatura`, `interlinea`, `peso` | sì | spaziatura in px, interlinea moltiplicatore |
| `opacita` | sì | `0` è un valore, non «non impostato» |
| `animazione_ingresso` / `_uscita` | sì | `fade_in`, `slide_up`, `slide_down`, `scale_in`, `fade_out`, `nessuna` |
| `ombra`, `contorno`, `gradiente`, `sfondo` | sì | `{"attiva": false}` o `{"attivo": false}` = vietato, non «scegli tu» |
| `contrasto.correzioni_automatiche` | sì (come autorizzazione) | `false` = il motore misura e dichiara, non corregge |
| `contrasto.consenti_riposizionamento` | sì | `false` = il testo non si sposta mai |
| `stile` / `tipografia` | sì | blocco annidato, stessa priorità dei campi piatti |
| sinonimi (`color`, `size_px`, `font_size`, `position`, `align`, `style`) | sì | ricondotti al campo canonico |

## Precedenze — come scrivere un file che «vince»

1. se un valore deve essere quello del file, **scrivilo nel file** (`dimensione`, `colore`, …): un preset applicato dopo non lo scavalca più;
2. una modifica fatta nel pannello **dopo** l'importazione ha la precedenza: è una scelta umana, e vince per quel singolo campo;
3. se dichiari la stessa cosa in due forme (piatta e dentro `stile`), vince la piatta e il conflitto viene registrato in `origine.conflitti`;
4. i campi che non scrivi seguono il ruolo (`editoriale`, `cinematico`, `sottotitolo`, …).

## Contrasto: cosa dire, e cosa non aspettarsi

* `correzioni_automatiche: false` (consigliato quando il colore è una scelta di marca): il motore **misura** il rapporto e lo riporta nel QC; non aggiunge velo, gradiente, ombra più forte, contorno, non sposta il testo e non cambia il colore. Se il contrasto non basta lo **dichiara**, non lo aggiusta.
* `correzioni_automatiche: true`: il motore può aggiungere velo o gradiente locale per raggiungere la soglia, senza cambiare il colore dichiarato.
* senza dichiarazione: comportamento delle versioni precedenti (nessun progetto esistente cambia aspetto).

## Transizioni: dichiararle è lecito, aspettarsele no

`transizione` accetta `none`, `cross_dissolve`, `warm_fade`, `cut_on_motion`, `fade_black`.
Il valore viene registrato e mostrato, ma **il montaggio non lo applica** (3.7.5.1): nel
video le scene si susseguono senza cross-fade; l'unica dissolvenza è quella finale del
Reel. Il piano di composizione lo dice (`transizione.applicata_dal_montaggio: false`).

## Cosa non promettere (e non scrivere in un file come se funzionasse)

* movimento di camera / Ken Burns (`movimento`, `inquadratura`): conservati come indicazione editoriale, non mossi dal montaggio;
* formati diversi da 1080×1920 e 25 fps: validati, non resi;
* `scale_in`: reso come dissolvenza con micro-slide;
* più di 4 righe per segmento: il testo va a capo automaticamente ma si ferma lì.

## Checklist prima di consegnare un file

1. ogni testo ha `inizio` e `fine` dentro la durata della scena;
2. le posizioni sono nell'elenco; le animazioni nell'elenco;
3. se il colore è una scelta, dichiara anche `correzioni_automatiche: false`;
4. se vuoi che il testo non si sposti, dichiara `consenti_riposizionamento: false`;
5. non contare sulle transizioni fra scene;
6. controlla la risposta dell'importazione: se c'è un avviso «campo non riconosciuto», quel valore non è arrivato.
