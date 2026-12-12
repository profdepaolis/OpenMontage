# KORA Studio 3.7.1 — «Production Engine & Sonic Identity»

**Versione:** 3.7.1 · 12 dicembre 2026
**Base:** 3.7.0 (checkpoint ripristinabile `6e95d15`, poi `a827639` per la 3.6.23)
**Mandato:** completamento della produzione automatica JSON → MP4 e identità sonora
istituzionale di KORA.

---

## Cosa cambia per chi usa KORA

### 1. I testi si leggono anche sul bianco delle vele

Prima: il colore del testo era quello scritto nel JSON (quasi sempre bianco/avorio).
Sul riflesso dell'acqua e sulle vele chiare il bianco spariva.

Adesso: KORA **misura** la luminanza dell'area sotto le lettere — non la media
dell'intero fotogramma, ma il rettangolo delle lettere vere, campionato su più
fotogrammi della durata del testo — e decide:

| Fondo misurato | Colore scelto | Rinforzi |
|---|---|---|
| scuro (mare, controluce) | **avorio** `#F7F3EA` | ombra morbida |
| chiaro (vela, cielo, sabbia) | **blu KORA** `#224C66` | ombra morbida |
| chiaro con riflessi forti | colore migliore + **gradiente cinematografico locale** | ombra + velo sfumato a ellisse |
| contrasto impossibile | colore migliore | avviso nel QC, mai un PASS finto |

Il contrasto viene calcolato in scala WCAG (4,5:1 per i testi ordinari) sul fondo
**effettivo**, cioè tenendo conto del gradiente. Il colore è scelto **una volta**
per elemento: nessun cambio di colore a metà frase.

### 2. KORA Sonic Signature: la firma vocale del brand

«KORA. The Art of Being.» detta una volta, approvata, riusata. Non è un voiceover:
può suonare in un Reel TEASER o CINEMATIC che non ha narratore.

- si genera dall'app (KORA → `Identità sonora`), si ascolta, si **approva**;
- l'asset vive nella libreria del brand: il Reel successivo lo **riusa senza chiamare Cartesia**;
- si rigenera solo se cambiano testo, voce o parametri vocali, o se lo chiedi tu;
- al suo ingresso la musica si **abbassa con rampe** (ducking), non a gradini;
- nessuna voce presa in prestito: se il profilo non ha Voice ID, la firma non si monta e lo dice.

### 3. Il voiceover automatico funziona davvero

Nella 3.7.0 il JSON poteva chiedere `voiceover_abilitato: true`, ma la voce doveva
esistere già come file. Adesso KORA legge il profilo, prende il Voice ID, sintetizza
il testo esatto (senza riscriverlo), misura la durata, verifica che ci stia nella
scena e — se non ci sta — **propone l'estensione** invece di accelerare la voce.

### 4. Audio originale delle clip

`audio_originale` e `volume_originale` non sono più solo registrati: la traccia della
clip entra nel mix con trim, dissolvenze e gain. Se la clip non ha audio, il QC lo
dice; il Reel non si blocca se ci sono altre sorgenti valide.

### 5. Intro e outro operative

Le scene dichiarate in `progetto.intro` / `progetto.outro` entrano in timeline con la
loro durata, il logo originale del Vault e i testi previsti. Se sono disattivate non
aggiungono **nessun** fotogramma.

### 6. Nuova pagina «Identità sonora»

`http://127.0.0.1:8787/identita-sonora` — attivazione, profilo, testo, velocità,
interpretazione, volume, posizione, ducking, anteprima audio, generazione, approvazione,
caricamento di un file già prodotto, anteprima del contrasto dei testi.

---

## Dettaglio tecnico

| Area | File | Cosa fa |
|---|---|---|
| Contrasto | `kora_studio/agents/text_contrast.py` (nuovo) | luminanza lineare, WCAG, campionamento fotogrammi, scelta colore, scala di interventi |
| Disegno testi | `agents/text_overlay.py` | ombra gaussiana, contorno, gradiente ellittico locale, velo arrotondato, misura `bbox` dal canale alfa |
| Firma sonora | `agents/sonic_signature.py` (nuovo) | libreria, impronta SHA-256 dei parametri, riuso, approvazione, caricamento esterno |
| Voiceover | `agents/voiceover_auto.py` (nuovo) | sintesi per scena, allineamento ai tempi, proposta di estensione |
| Mix | `agents/sound_designer.py` | clip audio, firma, `_ducking_filter` con rampe |
| QC | `agents/reel_qc.py` | controlli «Contrasto testi» e «Firma sonora» |
| Protocollo | `reel_spec.py` | `testi.contrasto`, `audio.firma_vocale`, avvisi aggiornati |
| Pipeline | `agents/production_json.py` | timeline con intro/outro, VO, firma, clip audio, contrasto, QC |
| API | `api/app.py` | `/api/brand/firma*`, `/api/testi/anteprima`, `/api/brand/palette`, pagina `/identita-sonora` |

### Nuovi campi JSON (retrocompatibili)

```json
{
  "testi": {
    "contrasto": { "automatico": true, "rapporto_minimo": 4.5,
                   "ombra": {"attiva": true, "opacita": 0.45},
                   "gradiente": {"opacita": 0.28},
                   "sfondo": {"attivo": false} }
  },
  "audio": {
    "firma_vocale": {
      "abilitata": true, "profilo": "brando", "testo": "KORA. The Art of Being.",
      "usa_asset_approvato": true, "posizione": "outro", "volume": 0.9,
      "ducking_musica": true, "ingresso_secondi": 0.2, "dissolvenza_musica_sec": 0.8
    }
  },
  "scene": [{ "audio_originale": true, "volume_originale": 0.4 }]
}
```

Un JSON 3.6/3.7 senza questi campi continua a funzionare: firma disattivata,
contrasto automatico, audio clip spento.

---

## Compatibilità e rollback

- I progetti esistenti non vengono migrati né toccati.
- Il contrasto automatico si applica ai testi disegnati dal motore; chi vuole il
  colore fisso scrive `contrasto.automatico: false` e il `colore`.
- **Rollback:** `git checkout 6e95d15 -- kora_studio docs tools tests` (torna alla 3.7.0)
  oppure `git checkout a827639 -- kora_studio docs tools tests` (torna alla 3.6.23).

## Limiti dichiarati (non nascosti)

1. La firma vocale **reale** non è stata generata: in questo ambiente non c'è una
   chiave Cartesia autorizzata. Il Reel è quindi **provvisorio**.
2. Il contrasto nei riflessi speculari molto forti (vela bianca che attraversa il
   testo) arriva a 1,7:1 nel caso peggiore: il QC lo dichiara.
3. L'impaginazione del logo resta una verifica visiva, non automatica.
4. macOS reale: non collaudato.
