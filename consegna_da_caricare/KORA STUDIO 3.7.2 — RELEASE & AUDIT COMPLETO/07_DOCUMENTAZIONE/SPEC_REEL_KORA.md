# KORA STUDIO — come si progetta un Reel (istruzioni per ChatGPT)

> **Documento storico del protocollo `kora-reel/1`.**
> La versione in vigore è **[KORA-Studio-ChatGPT-Reel-Spec-v2.md](KORA-Studio-ChatGPT-Reel-Spec-v2.md)**: stesse regole di scrittura, ma limiti più larghi (1–30 scene, 0,5–60 s per scena, 3–180 s di Reel), cinque modalità creative, voiceover facoltativo, clip riusate con `trim_in`/`trim_out`, testi a schermo temporizzati e intro/outro configurabili. I file v1 restano importabili: questo documento serve solo a capire i progetti già fatti.

Questo documento serve a una cosa sola: **far scrivere a ChatGPT un Reel che KORA possa importare senza correzioni a mano**. Contiene il formato esatto accettato dall'app, i limiti reali e le regole di scrittura.

Consegna questo file a ChatGPT (o incollane il contenuto all'inizio della conversazione) insieme alle indicazioni sulla filosofia KORA, e chiudi con:

> «Scrivi il Reel come un unico blocco JSON conforme a `kora-reel/1`. Nessun commento, nessun testo fuori dal JSON. In fondo elenca i nomi esatti dei file che devo mettere nella cartella materiali.»

---

## 1. Cosa deve produrre

Un solo oggetto JSON, con questa forma:

```json
{
  "formato": "kora-reel/1",
  "progetto": {
    "titolo": "…",          
    "tema": "…",            
    "preset": "KORA Cinematic Identity",
    "voce": "brando",
    "modalita": "GUIDATA",
    "obiettivo": "…",       
    "pubblico": "…",        
    "call_to_action": "…"   
  },
  "musica": { "brano": "…", "volume": 0.22, "entrata": "dopo 1 s", "note": "…" },
  "scene": [ { … }, { … } ]
}
```

Più una **cartella di materiali** con i file citati in `scene[].materiale`, con gli stessi nomi (es. `vela_01.jpg`).

### Campi del progetto

| Campo | Obbligatorio | Valori |
|---|---|---|
| `titolo` | sì | testo breve, è il nome del progetto in KORA |
| `tema` | no | una riga di contesto |
| `preset` | no | `KORA Cinematic Identity`, `KORA Experience`, `KORA Seasonal`, `KORA Editorial`, `KORA Custom` |
| `voce` | no | `brando` (maschile), `tiziana` (femminile), `felice` — default `brando` |
| `modalita` | no | `GUIDATA` (default) oppure `AUTO` |
| `obiettivo` | consigliato | cosa deve ottenere la campagna |
| `pubblico` | consigliato | a chi parla |
| `call_to_action` | consigliato | l'invito finale, esatto |
| `senza_voce` | no | `true` per un **teaser muto** (musica, suoni, testi a schermo) |

`durata_secondi` e `fps` si possono indicare ma **non comandano**: KORA ricava la durata dalla somma delle scene e lavora sempre a **25 fps**.

### Campi di ogni scena

| Campo | Obbligatorio | Valori / regola |
|---|---|---|
| `numero` | sì | 1, 2, 3… senza buchi |
| `durata_secondi` | sì | numero, **2–8 s** |
| `obiettivo` | consigliato | il compito narrativo della scena (gancio, radice, offerta, prova, chiusura, firma) |
| `voce` | sì* | il testo **esatto** che la voce fuori campo deve pronunciare |
| `sottotitolo` | consigliato | sintesi leggibile, **max 84 caratteri**, non la copia della voce |
| `inquadratura` | no | `campo_ampio`, `piano_medio`, `dettaglio_ravvicinato`, `primissimo_piano`, `outro_logo` |
| `movimento` | no | `slow_push_in`, `slow_pull_out`, `pan_left`, `pan_right`, `tilt_up`, `tilt_down`, `micro_parallax`, `static_breathe` |
| `transizione` | no | `cross_dissolve`, `warm_fade`, `cut_on_motion`, `fade_black` |
| `materiale` | consigliato | **nome esatto del file** nella cartella materiali |
| `perche` | consigliato | una riga: perché quel materiale funziona lì |
| `sfx` | no | es. `mare`, `onde`, `corda`, `vento` |
| `titolo_schermo` | no | testo sovraimpresso (di solito nella scena finale) |
| `outro` | no | `true` solo nell'ultima scena |

\* obbligatorio tranne quando la scena ha un `titolo_schermo` o quando il Reel è un **teaser muto** (vedi §3.1).

Si accettano anche sinonimi italiani: `"campo ampio"`, `"zoom in"`, `"carrello indietro"`, `"panoramica destra"`, `"dissolvenza"`, `"stacco"`, `"fade a nero"`. KORA li traduce.

---

## 2. Limiti che l'app fa rispettare (rifiuta il file se non tornano)

| Regola | Valore |
|---|---|
| numero di scene | **4–9** |
| durata di una scena | **2–8 s** |
| durata totale del Reel | **15–45 s** |
| fps | 25 (fisso) |
| velocità di lettura | **max 2,6 parole al secondo** — oltre, KORA avvisa ma non taglia |
| sottotitolo | **max 84 caratteri** |
| formati materiali | `.jpg .jpeg .png .heic .mp4 .mov .m4v` |

Sono **errori** (il file viene rifiutato, con l'elenco preciso dei punti da correggere): campi obbligatori mancanti, valori fuori vocabolario, durate fuori intervallo, numero di scene fuori intervallo, numeri di scena ripetuti.
Sono **avvisi** (il file entra, ma KORA te lo dice): voce troppo veloce, sottotitolo troppo lungo, materiale che non trova nella cartella, nessuna scena dichiarata `outro`.

---

### 3.1 Reel senza voce (teaser)

Un teaser può non avere voce fuori campo: musica, suoni, testi a schermo. In quel caso:

- se **nessuna** scena ha `voce`, KORA capisce da sé che è un Reel muto, lo dichiara nel progetto (`senza_voce: true`) e te lo dice nell'esito;
- se **alcune** scene parlano e altre no, le scene mute devono avere un `titolo_schermo`, altrimenti il file viene rifiutato (è un buco nella narrazione);
- per essere espliciti si può sempre scrivere `"senza_voce": true` dentro `progetto`.

## 3. Come si scrive un Reel KORA (regole di contenuto)

1. **Il gancio nei primi 3 secondi.** La prima scena dice una cosa sola, concreta: un fatto, un'immagine, non uno slogan.
2. **Una scena, un'idea.** Se una scena deve dire due cose, sono due scene.
3. **Il testo della voce è parlato, non scritto.** Frasi corte, soggetto e verbo. Niente subordinate incatenate.
4. **Il sottotitolo è una sintesi, non la trascrizione.** Chi legge deve capire in un colpo d'occhio; chi ascolta sente la frase intera.
5. **Il movimento ha un perché.** `slow_push_in` per avvicinare a un dettaglio, `slow_pull_out` per chiudere, `pan` per accompagnare lo sguardo, `static_breathe` per lasciar respirare.
6. **La varietà si costruisce su inquadratura + movimento**, non sul cambio di soggetto: due scene consecutive non dovrebbero avere la stessa coppia.
7. **L'ultima scena è la firma**: `outro: true`, inquadratura `outro_logo`, transizione `fade_black`, testo della voce breve (tipicamente «The Art of Being.»), CTA nel sottotitolo o nel titolo a schermo.
8. **Il materiale si nomina prima di averlo**: nel Reel scrivi il nome file che *dovrai* avere (`vela_03.jpg`) e in fondo alla risposta elenca quei nomi, così sai cosa produrre o scegliere.
9. **Tono KORA**: evocativo e concreto, nessun superlativo pubblicitario, nessun «scopri il nostro fantastico…», nessun punto esclamativo a raffica. Il mare, la luce, il gesto, la memoria. La promessa si vede, non si grida.

---

## 4. Esempio completo (scuola di vela, 7 scene, 30 s)

File pronto: `docs/esempio_reel_scuola_vela.json`. Sintesi:

| # | s | voce | inquadratura | movimento | materiale |
|---|---|---|---|---|---|
| 1 | 4,0 | C'era un vento che nessuno aspettava. | campo_ampio | slow_push_in | vela_01.jpg |
| 2 | 4,5 | A Policoro, il mare insegna da sempre. | piano_medio | pan_right | vela_02.jpg |
| 3 | 4,0 | Da quest'anno, lo insegna KORA. | dettaglio_ravvicinato | static_breathe | vela_03.jpg |
| 4 | 5,0 | Tre giorni, una barca, un equipaggio che impara insieme. | piano_medio | slow_push_in | vela_04.jpg |
| 5 | 4,5 | La mattina si studia il vento, il pomeriggio si esce. | dettaglio_ravvicinato | pan_left | vela_05.jpg |
| 6 | 4,0 | Si torna a terra con qualcosa che resta. | campo_ampio | slow_pull_out | vela_06.jpg |
| 7 | 4,0 | The Art of Being. | outro_logo | static_breathe | logo_kora.png |

Materiali da preparare: `vela_01.jpg … vela_06.jpg`, `logo_kora.png`.

---

## 5. Come entra in KORA

1. Salva il JSON che ti ha dato ChatGPT (es. `reel_vela.json`).
2. Metti i materiali in una cartella (es. `~/Desktop/vela`), con i nomi esatti citati nelle scene.
3. Apri KORA → nella barra laterale, sotto la versione, **Importa Reel da file** (oppure l'indirizzo `/importa`) → scegli il file, indica la cartella, premi **Importa nella app**.
4. KORA controlla tutto, importa i materiali nel Media Vault, crea il progetto con le scene già abbinate e dichiara i sottotitoli «editoriali» (sono una sintesi, non la trascrizione della voce).
5. Nella Home il progetto è in cima: apri Storyboard, genera il voiceover, poi «Ricalcola allineamento» e «Verifica sincronizzazione».

Se il file viene rifiutato, l'app elenca i problemi per punto (`scene[2].movimento: …`): si correggono nel JSON e si reimporta. Nulla viene creato a metà.

---

## 6. Cosa NON può fare il file (per ora)

- **Non sceglie il motore vocale** (Kokoro / Cartesia / ElevenLabs): quello si decide in `/motori`. Il file sceglie solo il *profilo* (`brando`, `tiziana`, `felice`).
- **Non sceglie un brano musicale specifico**: `musica.brano` viene registrato nel progetto e usato come indicazione; la traccia vera si assegna in Storyboard/Audio se è nella libreria suoni.
- **Non monta il video**: crea il progetto completo e le scene; il render si avvia dalla Home come sempre.
