# KORA STUDIO 3.7.4 — RELAZIONE DELLA RELEASE

**Base di partenza:** `bb9ff7e` — tag `v3.7.3` (nessuna ricostruzione da versioni
precedenti; C1–C12, test di regressione, stabilità delle anteprime e collaudo A/B
sono stati preservati e ri-eseguiti).
**Identificativo di questa consegna:** `v3.7.4` (nuovo tag, la consegna 3.7.3 resta
intatta e recuperabile).
**Ambiente di verifica:** Linux sandbox, Python 3.13, ffmpeg presente, **ffprobe
assente** (è la causa dei 6 fallimenti dichiarati qui sotto). Nessuna chiamata a
pagamento ai provider è stata effettuata in nessun momento.

---

## 1. Cosa mancava alla 3.7.3 e cosa è stato fatto

La 3.7.3 aveva le fondamenta giuste (eliminazione logica, revisioni, blocchi C1–C12)
ma quattro funzioni erano dichiarate e non utilizzabili dall'interfaccia. In 3.7.4
ognuna di esse ha **motore + endpoint + pannello + prova**.

### 1.1 Voice Director (`kora_studio/agents/voce_diretta.py`)

La voce narrante si dirige **dopo** la produzione del Reel, segmento per segmento.

| Funzione | Comportamento verificato |
|---|---|
| Regia | profilo, velocità (0,6–1,6), emozione, pause prima/dopo, pronuncia (`parola=lettura`) |
| Salvataggio | `chiamate_api: 0` — salvare la regia non costa nulla |
| Rigenerazione di un segmento | **senza `conferma: true` non chiama nessuno**: restituisce `richiede_conferma`, caratteri e costo stimato (es. 41 caratteri → 0,01 €) |
| Varianti | ogni sintesi produce `voce/voNN_<impronta>.mp3` + scheda in `voce/varianti/`; le varianti si **sommano**, non si sovrascrivono |
| Scelta | `scegli_variante` cambia la variante attiva con **0 chiamate** |
| Montaggio | la voce del progetto viene ricomposta in `voce/voce_progetto.mp3` (ffmpeg concat) |
| Import | un MP3 fatto altrove entra come voce del progetto |
| Progetto senza Reel | risposta **200 ordinata** con `serve_reel: true` e la spiegazione (prima era un errore 500) |
| Firma | letta in **sola lettura**, sempre dichiarata, mai rigenerata da questo modulo |

Pannello: `kora_studio/frontend/src/components/VoiceDirectorPanel.tsx`, voce di menu
**Voce**, con la scheda «Firma sonora istituzionale» separata e bloccata.

### 1.2 Mixer (`kora_studio/agents/mixer.py`)

Cinque tracce indipendenti: **voce** (1,05), **firma** (0,90), **musica** (0,17),
**effetti** (0,22), **clip** (0,60).

* volume, muto e — dove ha senso — dissolvenze e ducking (ducking solo per la musica,
  mai per la firma);
* **ascolto separato** di ciascuna traccia (`GET /api/projects/{id}/mixer/{traccia}/ascolto`)
  con `X-Kora-Vera-Volume` / `X-Kora-Volume`, e 404 parlante se la traccia non ha
  sorgenti («la traccia «Musica» non ha sorgenti in questo progetto»);
* **persistenza**: salvataggio parziale (solo le tracce toccate), `mixer_undo` per il
  ripristino, sopravvivenza al riavvio dell'applicazione (provata con una seconda
  istanza sul medesimo database);
* **rispetto nel render**: `production_json.py` applica `applica_al_piano` prima di
  `render_mix` e scrive il blocco `mixer` nel manifest; `sound_designer.render_mix`
  legge dissolvenze e guadagni dal piano, esclude i cue a guadagno 0 **senza**
  dichiarare «nessuna sorgente», e non monta una firma muta.

Misura oggettiva (non una promessa): stesso mix, musica 0,17 → 0,42,
`+7,9 dB` misurati con `volumedetect` — esattamente `20·log10(0,42/0,17) = 7,9 dB`.

### 1.3 Revisioni (`/api/projects/{id}/revisioni` + `RevisioniPanel.tsx`)

Un solo posto per le quattro domande davanti a un Reel:

1. il video è **aggiornato / obsoleto / mai renderizzato**, con la spiegazione;
2. quale revisione contiene il video e quale revisione è il progetto (due dati distinti);
3. si può rigenerare adesso? (produzione + attesa del job, con motivo del blocco);
4. quali esportazioni sono conservate.

**Conservazione delle esportazioni (novità 3.7.4):** il nome dell'esportazione è fisso
(`<progetto>_reel_final.mp4`); prima, rigenerare il Reel **cancellava** l'unica copia
del precedente. Ora `conserva_esportazione_precedente()` sposta il video in
`exports/<progetto>/storico/<nome>_rev<N>_<data>.mp4` e porta con sé la scheda
`.revisione.json`. Duplicazione, confronto fra revisioni e ripristino sono nello
stesso pannello.

### 1.4 Cestino (`CestinoPanel.tsx`)

Elenco reale dal database (eliminazione logica, migrazione v5), ripristino a un clic,
ed eliminazione definitiva che **richiede di riscrivere il titolo esatto**: il pulsante
resta disabilitato finché il testo non coincide, e l'API rifiuta (400) ogni altra
conferma. Un progetto con un job in corso non si cestina (409): è la protezione che
impedisce di perdere un render.

### 1.5 Tipografia e firma (portate dalla hotfix.2, non perse)

Geometria X/Y estesa, contorno colorato, **contrasto manuale vincolante**, varianti
della firma in `varianti/<data>/` con approvazione esplicita che **conserva l'asset
ufficiale precedente**. Verifica dedicata: **50 passati / 5 saltati**.

### 1.6 Un difetto trovato e riparato per strada

`KoraDirector.cancel_job` costruiva l'SQL con `'Annullato dall\'utente'` interpolato:
l'apostrofo rompeva la query e **il pulsante «annulla» non annullava niente**, da una
release precedente. Ora il testo è un parametro e l'annullamento funziona (c'è una
prova dedicata).

---

## 2. Prove eseguite (e cosa non è stato verificato)

### 2.1 Suite completa

| Esito | Numero | Note |
|---|---|---|
| Passati | **605** | include i nuovi `test_v374_mixer.py` (9), `test_v374_voce_diretta.py` (9), `test_v374_revisioni_cestino.py` (10) |
| Saltati | **32** | richiedono rete o modelli non presenti nella sandbox |
| Falliti | **6** | tutti per **ffprobe assente** (`health["ffprobe"] is None`) o rete provider: `test_pipeline_and_api`, `test_providers_and_cost`, `test_upgrade_2×2`, `test_v28×2` |

I 6 fallimenti **non sono classificati come estranei**: la procedura di verifica sul
Mac Intel con ffmpeg/ffprobe è nella scheda di collaudo, e il comando è
`python -m pytest tests/kora_studio -q`.

### 2.2 Collaudo delle interfacce — `consegna_3.7.4/collaudo_pannelli.json`

**33/33 superate.** Apre l'applicazione come fa il frontend e verifica: versione e
moduli caricati, Voice Director (senza Reel, regia senza sintesi, stima senza spesa,
variante con conferma, scelta a costo zero, firma intatta), Mixer (cinque tracce,
salvataggio parziale, ascolto separato, 404 parlante, **valori dopo il riavvio**),
Revisioni (stato, revisione dichiarata, archivio con scheda), Cestino (elenco,
titolo sbagliato rifiutato, ripristino), **30 anteprime → 30 impronte diverse**.

### 2.3 Collaudo A/B dei render (invariato nella sostanza, rifatto in 3.7.4)

**17/17 verifiche superate** sui fotogrammi reali:

* testo in basso nell'A (y medio 1499/1920), in alto nel B (350/1920), colore manuale blu rispettato (1166 pixel blu, 0 rossi);
* durata A 25,000 s · B 26,000 s (la modifica di scena sposta la durata);
* nessun payoff ridisegnato sopra il logo; dissolvenza finale reale (2510 → 0 pixel chiari);
* C8: dopo la modifica il video è **obsoleto**, dopo il render B **aggiornato, revisione 4**;
* C12: firma riusata, **zero chiamate Cartesia**, 2,586 s;
* C9/C10: cestino+ripristino, eliminazione definitiva che chiede il titolo, duplicazione indipendente, confronto fra revisioni;
* anteprime: 100 richieste, 0 errori.

MP4 prodotti: **A `151861e250349160…`** · **B `6cc7ed4a7276de67…`** (SHA-256 completi in
`collaudo_riepilogo.json`).

### 2.4 Firma sonora ufficiale

| Dato | Valore |
|---|---|
| SHA-256 MP3 ufficiale | `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` |
| Durata | 2,586 s |
| Velocità | 0,88 |
| Impronta | `e55e558908a6f07250d065ee52a24dba` |
| Riuso | sì, **nessuna rigenerazione automatica** |
| Montaggio della firma reale nel MP4 | **dichiarato nel manifest, non ancora verificato sul Mac** (nel collaudo A/B l'asset è di prova: `integro=False`) |

### 2.5 Cosa resta da fare sul Mac Intel

1. `bash aggiorna_kora_3.7.4.sh --verifica` → poi `--applica`;
2. `python -m pytest tests/kora_studio -q` con ffmpeg **e** ffprobe installati: i 6
   fallimenti devono sparire, altrimenti sono difetti veri;
3. aprire un progetto con Reel, usare Voce e Mixer, riavviare l'app e verificare che i
   valori restino (persistenza);
4. esportare due volte e controllare che in `exports/<progetto>/storico/` ci siano
   entrambe le esportazioni con la loro scheda;
5. ascoltare un MP4 e confrontarlo con il mixer: le impostazioni devono corrispondere.

---

## 3. Contenuto della consegna

```
consegna_3.7.4/
├── KORA_Studio_3.7.4.zip          ← pacchetto completo (codice + interfaccia compilata)
├── aggiorna_kora_3.7.4.sh         ← installer con backup e rollback
├── RELAZIONE_3.7.4.md             ← questo documento
├── MATRICE_ACCETTAZIONE.md        ← ogni requisito → prova → esito
├── collaudo_pannelli.json         ← 33/33 con dettaglio delle prove
└── pacchetto/                     ← contenuto dello zip, con MANIFEST.sha256
```

Il pacchetto **non contiene** progetti, materiali del Vault, database, chiavi,
impostazioni o cache: nessun dato dell'utente viaggia con il codice.
