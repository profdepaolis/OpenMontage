# 05 · Piano di collaudo con criteri misurabili

Il collaudo deve poter dire, senza guardare il video a occhio: **una scritta per elemento, nel punto dichiarato, con il colore scelto, per la durata scelta, uguale tra anteprima e MP4**. Oggi non è così: la 3.7.4.3 chiude 13/13 mentre i fotogrammi contengono due testi.

---

## 1. Perché il collaudo attuale non ha visto il difetto

Tre difetti di metodo, non di codice:

1. **nessuna verifica «quante scritte»**: le 13 prove misurano dimensioni e presenza di pixel, mai il numero di testi distinti (`tools/audit_3743/collaudo_3743.py`);
2. **fixture fedele solo a metà**: l'estratto conserva `title_text`/`subtitle_text`, ma lo script ricostruisce il Reel senza `sottotitolo` (`collaudo_3743.py:39-66`), quindi il percorso di prova non è quello reale;
3. **misura sul video compresso senza margine dichiarato**: a 25 px le aste sottili perdono cromia per il sottocampionamento 4:2:0; una verifica di colore fatta così può dire «sbagliato» quando è giusto (osservato in questa sessione) e, all'opposto, non accorgersi di un doppione.

---

## 2. Correzione del pacchetto di collaudo (punto 6 del mandato)

| problema osservato | correzione richiesta | criterio di accettazione |
|---|---|---|
| `python3` di sistema senza `PIL`/`fastapi` | lo script **si riavvia** con l'interprete che ha le dipendenze: cerca `.venv` accanto al pacchetto, poi `KORA_PYTHON`, poi sé stesso; se mancano moduli, stampa **quali** e con quale interprete, e termina con codice 2 (non con un traceback) | eseguito da `python3` di sistema su macchina senza dipendenze: messaggio esplicito, nessuna installazione tentata |
| percorsi costruiti con `parents[2]` | tutti i percorsi derivano da `Path(__file__).resolve().parent` + costanti; la fixture è inclusa nel pacchetto sotto `dati/fixture/`; una variabile `KORA_COLLAUDO_RADICE` permette di puntare altrove | pacchetto scompattato in una cartella qualsiasi: il collaudo parte senza modifiche |
| logo assente dal Media Vault temporaneo | il pacchetto porta `dati/LOGO KORA.PNG` e lo carica nel Vault **prima** dell'outro; se manca, il collaudo si ferma con messaggio esplicito invece di produrre un outro senza logo | controllo «logo intatto» misura davvero qualcosa (SHA della regione logo) |
| errori `pip` curati sostituendo dipendenze che funzionano | nessun `pip install` automatico: si diagnostica (versione interprete, `pip list` filtrato, moduli mancanti) e si propone il comando; le dipendenze esistenti non vengono toccate | collaudo eseguito in un ambiente dove `pip` è rotto: nessuna modifica all'ambiente, diagnosi stampata |
| nessun resoconto leggibile | un `rapporto.md` + `rapporto.json` con, per ogni prova: id, esito, valore misurato, soglia | ogni riga contiene un numero e una soglia |

---

## 3. Fixture

### 3.1 Base fedele (obbligatoria)

Estratto reale della revisione 61 **con tutti i campi legacy**:

* 7 scene, durate 3/2/4/2/5/4/5 s (25 s);
* `title_text` = `Qualcosa sta cambiando.` (3), `Il vento ha una nuova direzione.` (5), `29 · 30 DICEMBRE 2026` (6), `The Art of Being.` (7, outro);
* `subtitle_text` tutte `""`;
* `screen_texts` con i quattro testi veri, 0–4 / 0–5 / 0–4 / 0–5 s;
* `tipografia.globale` completa (60 px, `#F7F3EA`, `bottom`, contrasto **manuale** `automatico: false`, `correzioni_automatiche: false`, ombra attiva);
* override di scena per uid: 3 → 70 px `top`, 5 → 68 px `bottom`, 6 → 80 px `bottom`, 7 → 50 px `bottom` **oro `#B59A62`**;
* `reel_spec` con `testi_contrasto.automatico: true`, `firma_vocale.abilitata: true`, `voce: brando`, `durata_secondi: 25`;
* `voiceover_abilitato: false`, `senza_voce: true`, `senza_audio: false`;
* `mixer` salvato con traccia voce muta, firma attiva.

### 3.2 Varianti (per non nascondere i casi che il difetto confonde)

| variante | scopo | contenuto |
|---|---|---|
| **V-doppio-intenzionale** | impedire l'eliminazione indiscriminata | scena con `title_text` **diverso** da `screen_texts[0]`: devono restare **due** elementi, entrambi disegnati |
| **V-solo-titolo** | un titolo voluto deve arrivare al video | scena con `title_text` e nessun `screen_texts` |
| **V-eliminazione** | l'eliminazione applicata | elemento rimosso dal pannello: nel fotogramma non deve restare nulla di quel testo, né dal ramo legacy |
| **V-sottotitoli-parlati** | i sottotitoli non sono testi editoriali | `subtitle_text` pieno + `screen_texts`: i due canali convivono senza sovrapporsi |
| **V-manuale** | il colore manuale non si perde | contrasto manuale `#F7F3EA`, ombra spenta, soglia 7,0 |
| **V-durate** | durate personalizzate | testo 1,0–2,4 s dentro una scena da 5 s; fade 0,6 s in / 0,9 s out |
| **V-vuoti** | `false`/`0`/`""` espliciti | `dissolvenza_finale_sec: 0`, `attivo: false`, payoff `""`, `posizione` esplicita |
| **V-revisione-65** | stato dell'utente | progetto reale con le modifiche fatte dopo la 61 (tipografia applicata, testi modificati) |

---

## 4. Metodi di misura

**M1 · Differenza con la clip senza testi.** Per ogni istante si estrae il fotogramma dal video e il fotogramma corrispondente dalla clip di scena **prima** delle sovrapposizioni (`preview/clips/…`, `scene_cache/…`). La differenza pixel a pixel isolata sopra una soglia dà **le regioni aggiunte**: si contano come blocchi di testo. È il metodo primario: non dipende dai colori né dal codec.

**M2 · Conteggio per tinta.** Il titolo legacy ha una tinta unica in codice, `(226,208,168)` (`cinematic_editor.py:275`), che nessuno stile tipografico produce: `pixel_titolo_legacy == 0` è un criterio secco. Le altre tinte si verificano **sul PNG del livello**, non sul video.

**M3 · Colore nel video.** Solo su testi con altezza ≥ 40 px oppure con tolleranza dichiarata (ΔRGB ≤ 40 e confronto sul canale di luminanza). A 25 px il 4:2:0 scolorisce le aste: misurato in questa sessione (oro `#B59A62` che appare grigio-avorio).

**M4 · Curve temporali.** Presenza del blocco di testo per ogni fotogramma della scena: si ricava `t_inizio`, `t_fine` e le rampe di dissolvenza dalla curva di opacità misurata; tolleranza ±1 fotogramma.

**M5 · Geometria.** Centro verticale del blocco (in % dell'altezza) e altezza delle maiuscole (px), confrontati con lo stile risolto; tolleranza ±0,8% e ±1 px.

**M6 · Integrità.** SHA-256 di regioni (logo), del file firma, del manifest, del video.

---

## 5. Le prove (26) e i criteri

### Testi — il cuore del mandato

| id | prova | metodo | soglia |
|---|---|---|---|
| **T1** | nessun doppione da titolo legacy | M2 su anteprima **e** MP4, scene 3/5/6 | `pixel_titolo_legacy == 0` in entrambi |
| **T2** | una sola scritta per elemento | M1, per ogni scena con testi | numero di blocchi == numero di elementi disegnabili dichiarati |
| **T3** | doppio intenzionale conservato | M1 sulla variante V-doppio-intenzionale | esattamente **2** blocchi, testi diversi |
| **T4** | solo-titolo arriva al video | M1/M4 sulla variante V-solo-titolo | 1 blocco nell'anteprima **e** nell'MP4 |
| **T5** | posizione rispettata | M5 su top/center/bottom | centro entro ±0,8% dall'ancora dichiarata |
| **T6** | dimensione rispettata | M5 (altezza maiuscole) | entro ±1 px dal valore risolto (scalato in anteprima) |
| **T7** | colore manuale persistente | M3/M6 sul PNG del livello + controllo su MP4 ≥ 40 px | HEX identico al dichiarato; nel video ΔRGB ≤ 40 |
| **T8** | cambiare posizione o dimensione non riaccende il contrasto | prova dedicata: si salva **solo** `posizione`, poi si legge il piano effettivo | `contrasto.automatico` invariato, `colore` invariato, `correzioni` invariate |
| **T9** | eliminazione applicata | V-eliminazione, M1 | 0 blocchi con quel testo, in anteprima **e** MP4 |
| **T10** | fade in/out | M4 | rampa misurata entro ±1 fotogramma dal dichiarato; nessun testo «a blocco» |
| **T11** | durate personalizzate | M4 | inizio/fine entro ±1 fotogramma da 1,0–2,4 s |
| **T12** | safe area e bordi | M5 + controllo limiti | nessun pixel di testo oltre il 4% dai bordi |
| **T13** | sottotitoli ≠ testi editoriali | V-sottotitoli-parlati, M1 | due blocchi distinti, nessuna sovrapposizione di riquadro |

### Anteprima ↔ MP4

| id | prova | metodo | soglia |
|---|---|---|---|
| **T14** | stesso insieme di elementi | confronto degli elenchi del manifest (anteprima e MP4) | insiemi identici (id, ruolo, testo normalizzato) |
| **T15** | stessa geometria in coordinate normalizzate | M5 su entrambi | centro entro ±0,8%; altezza normalizzata entro ±2% |
| **T16** | stessi colori | M3 | stessi HEX dichiarati; nel video entro tolleranza |
| **T17** | stesso ordine di sovrapposizione | M1 su fotogrammi con due elementi sovrapposti | ordine identico |
| **T18** | nessun ramo esclusivo | ispezione del piano: ogni elemento ha **un solo** `disegnato_da` | 0 elementi con due disegnatori |

### Precedenze e stato

| id | prova | metodo | soglia |
|---|---|---|---|
| **P1** | `false`/`0`/`""` espliciti prevalgono | V-vuoti: `dissolvenza_finale_sec: 0`, `attivo: false`, payoff `""` | dissolvenza 0 s; elemento assente; payoff assente |
| **P2** | lo Studio vince sul `reel_spec` | ombra spenta + soglia 7,0 nel pannello | piano effettivo: ombra spenta, soglia 7,0, `da` coerente |
| **P3** | il percorso JSON e quello dell'interfaccia danno lo stesso piano | due produzioni, confronto manifest | impronta dei testi identica |
| **P4** | cache coerente | cambiare `title_text`; cambiare `screen_texts`; cambiare tipografia | clip invariata nel primo caso; impronta testi cambiata nel secondo e nel terzo |
| **P5** | revisioni conservate e ripristinate | esporta, modifica, ripristina | revisione e impronta tornano a quelle attese; video precedente intatto |
| **P6** | provenienza dichiarata e vera | lettura del piano per ogni campo | `provenienza[campo]` corrisponde al livello che ha davvero fornito il valore |

### Suono, firma, brand

| id | prova | metodo | soglia |
|---|---|---|---|
| **S1** | firma sonora intatta | SHA-256 dell'asset | `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`, durata 2,586 s, impronta `e55e558908a6f07250d065ee52a24dba` |
| **S2** | firma presente con voiceover disabilitato | piano audio + analisi del mix (energia nella finestra della firma) | firma montata; narrazione assente |
| **S3** | zero chiamate a Cartesia | contatore del client + nessuna chiave nell'ambiente | 0 chiamate, 0 spend |
| **S4** | logo originale intatto | M6 sulla regione logo | SHA identico all'asset del Vault |

### Riproducibilità

| id | prova | metodo | soglia |
|---|---|---|---|
| **R1** | pacchetto autonomo | esecuzione da cartella arbitraria, interprete di sistema | parte e spiega, senza installare nulla |
| **R2** | determinismo | due esecuzioni consecutive | manifest e impronte identici (a parte tempi) |
| **R3** | regressione 3.7.4.3 | riesecuzione delle 13 prove esistenti | 13/13 |
| **R4** | suite | `pytest tests/kora_studio` | nessuna nuova regressione (base: 665 passed, 5 ambientali, 5 skipped) |

---

## 6. Matrice di accettazione

La release è **non** approvabile se anche uno solo di questi punti è falso:

```
T1 = 0 doppioni                          (anteprima e MP4)
T2 numero di scritte == numero di elementi
T3 doppio intenzionale conservato
T4 titolo voluto presente nel MP4
T8 modifica di posizione/dimensione senza effetti sul contrasto
P1 false/0/"" rispettati
P2 Studio > reel_spec
P3 percorso JSON == percorso interfaccia
T10 fade misurato
T14-T18 anteprima == MP4
S1-S4 firma e logo intatti, 0 chiamate
R1-R4 pacchetto autonomo, determinismo, nessuna regressione
```

Tutti i valori sono numeri con soglia: nessuna prova si chiude con «sembra giusto».

---

## 7. Evidenze già raccolte in questa fase (diagnosi)

| file | che cosa contiene |
|---|---|
| `evidenze/strumenti/audit_stato_3743bis.py` | script di diagnosi (doppioni, precedenze, cache, firma, stile risolto) |
| `evidenze/misure_stato_3743bis.json` | esito: `A_doppioni` (3 scene), `B_scelta_studio_contro_reel_spec` (il JSON vince), `C_argomenti_montaggio` (`false`), `D_dissolvenza_finale` (0 → 0,5), `E_firma` (divergenza), `F_cache` (invertita), `G_stile_effettivo` (70/68/80/50 px, oro sulla 7) |
| `evidenze/strumenti/misura_fotogrammi_3743bis.py` | conteggio dei blocchi di testo nei fotogrammi |
| `evidenze/misure_anteprima.json`, `evidenze/misure_finale.json` | titolo legacy 364/286/169 px nell'anteprima, **0** nel finale |
| `evidenze/fotogrammi/` | fotogrammi delle scene 3, 5, 6, 7 (anteprima) e 3, 5, 7 (finale) |
| `evidenze/log_riesecuzione_collaudo_3743.txt` | il collaudo della 3.7.4.3 rieseguito: **13/13 OK** con il difetto nei fotogrammi |

Questi strumenti sono la base del collaudo della release successiva: la versione definitiva dovrà solo aggiungere le prove T1-T18, P1-P6, S1-S4, R1-R4 e le soglie qui dichiarate.
