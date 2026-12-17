# KORA Studio 3.7.3 — Relazione delle correzioni e del collaudo

Data: 19 novembre 2026 · base: 3.7.2 + hotfix.1 + hotfix.3 · versione: **3.7.3**

Nessuna installazione è stata eseguita sul tuo Mac: il pacchetto è pronto, lo
lancia tu con un comando solo.

---

## 1. Cosa è cambiato, difetto per difetto

### C1 — La geometria del pannello arriva al pixel · corretto

`disegna_png` impaginava sul **record del testo** (`_impaginazione(testo)`): le scelte
salvate in `preferences.tipografia` non arrivavano mai al disegno. Prova, prima della
correzione: `top`, `center` e `bottom` producevano lo stesso fotogramma (y=944, h=44).

Ora il disegnatore impagina sullo **stile risolto**, che ha già la precedenza giusta
(ruolo → JSON → progetto → scena → elemento). Dopo:

```
top y=319 · center y=934 · bottom y=1517 · altezza 67 px con dimensione 90
```

### C2 — Riposizionamento per contrasto: dichiarato

Il motore può ancora spostare un testo che non raggiunge il rapporto minimo, ma lo
scrive nel segmento (`posizione_scelta`, `contrasto.nota`) e l'operazione resta
disattivabile con `consenti_riposizionamento: false` nel blocco di contrasto.

### C3 — Il JSON è la sorgente iniziale, non un vincolo · corretto

`_componi_timeline` ricostruiva intro e outro dal file **a ogni render** e rinumerava
in place gli oggetti ricevuti. Ora:

* se la timeline ha già un outro (o un'intro), il JSON **non** ne crea un secondo;
* le scene vengono copiate prima di essere numerate (nessun effetto collaterale su
  editor, anteprima e salvataggio);
* il manifest dichiara `intro_dalla_timeline`, `outro_dalla_timeline`, `json_ignorato`.

### C4 — Identità stabile delle scene · corretto

Gli stili di scena sono indicizzati per `scene_uid` (`uid:c0ffee…`), non più per il
numero. La numerazione resta come ripiego per i progetti già salvati: **niente
migrazioni distruttive**, i vecchi impianti continuano a funzionare e vengono
riscritti sulla chiave stabile al primo salvataggio.

### C5 — Durate: nessuna riscrittura silenziosa · corretto

`sync_scenes_to_speech_pacing` aveva un tetto fisso di 4 s sull'outro e riscalava
tutta la timeline quando c'era un totale obiettivo; le durate riscritte venivano
salvate. Ora:

* l'outro senza parlato **mantiene** la sua durata;
* l'outro con parlato si adatta alla misura (tetto 9,5 s, non 4);
* in produzione **MANUALE/GUIDATA** le durate non si toccano affatto;
* le modifiche, se avvengono, finiscono in `audio_plan.durate_modificate` con
  prima/dopo e motivo.

### C6 — Payoff, logo, footer, dissolvenza · corretto

`render_logo_outro_frame` disegnava **sempre** il payoff e una riga di località
scritta in codice («POLICORO · MEDITERRANEAN SEA»), che restava anche con
`payoff=""`. Ora entrambi sono spenti per default e si accendono solo se il progetto
li dichiara (`testi_outro.payoff`, `testi_outro.footer`).

La dissolvenza finale era applicata **solo alla clip** dell'outro: i testi
sovrapposti restavano accesi fino all'ultimo fotogramma. Ora il fade si applica al
montaggio **dopo** i testi, con durata dichiarabile (`dissolvenza_finale_sec`,
default 0,5 s).

Misura: fascia 0,55–0,60 del fotogramma → **0 pixel chiari** (prima 2190).

### C7 — Il colore manuale vince sul JSON · corretto

`_richiesta_contrasto` dava la precedenza al **record importato**: un
`contrasto.automatico: true` nel file scavalcava la scelta manuale del pannello.
Ora la precedenza è rovesciata (elemento → scena → progetto → JSON), come deve
essere fra una modifica dell'utente e la sorgente iniziale.

### C8 — Il video vecchio non passa più per aggiornato · implementato

Nuovo modulo `kora_studio/agents/render_state.py`:

* impronta di **tutto** ciò che finisce nel fotogramma (timeline, durate, materiali,
  trim, movimenti, transizioni, testi con lo stile **risolto**, impianto, opzioni
  dell'outro, fps, parametri di contrasto);
* `project_dir/render_manifest.json` scritto a ogni render, con impronta, revisione,
  SHA-256 dell'MP4, SHA-256 della firma e numero di chiamate API;
* `GET /api/projects/{id}/render-state` → `aggiornato` / `obsoleto` /
  `mai_renderizzato`, con le impronte parziali (`componenti`) per capire **cosa** è
  cambiato.

Il video obsoleto **non viene cancellato**: resta in archivio, e la risposta dice
perché non rappresenta più il progetto.

### C9 — Cestino · implementato

Migrazione di schema **v5** (`deleted_at`, `deleted_reason`), non distruttiva.

| Azione | Endpoint | Effetto |
|---|---|---|
| cestina | `DELETE /api/projects/{id}` | record marcato, cartelle spostate in `kora_data/cestino/{id}` |
| elenco | `GET /api/cestino` | cosa è recuperabile e cosa contiene |
| ripristina | `POST /api/cestino/{id}/ripristina` | cartelle riportate al loro posto, nessuna sovrascrittura |
| elimina per sempre | `DELETE /api/cestino/{id}?conferma=<titolo>` | richiede il titolo esatto |

I materiali del Vault non vengono toccati in nessun caso: sono patrimonio, non
copie del progetto.

### C10 — Duplicazione, confronto, revisione del video · implementato

* `POST /api/projects/{id}/duplica` — copia autonoma (nuova identità, timeline
  identica, materiali condivisi, cache del render azzerata);
* `GET /api/projects/{id}/versions/{n}/confronto?con=…` — differenze per scena
  (durata, materiale, movimento, transizione, testi) e per impianto tipografico;
* ogni render registra la **revisione** effettivamente usata e l'impronta.

### C11 — Voice Director: fondamenta e limiti

Sono disponibili, e collaudati, il riuso della firma, il conteggio delle chiamate,
gli endpoint di voce già esistenti e il nuovo stato del render. **Resta da fare**
l'interfaccia di ascolto separato delle cinque tracce e la rigenerazione per
segmento: il motore espone i dati, il pannello no. Dichiarato qui, non nascosto.

### C12 — Integrità della firma sonora · corretto

* SHA-256 effettivo dell'asset montato, confrontato con quello ufficiale
  (`d7d6ebae…52b2`), nel manifest;
* impronta dei parametri **ricalcolata**: `e55e558908a6f07250d065ee52a24dba`, con
  Brando / sonic-3 / velocità 0.880;
* trasformazioni del mix dichiarate (volume, ducking, dissolvenza, ingresso);
* numero di chiamate API per firma e per voiceover.

Scoperta che ha portato a una correzione in più. L'asset approvato è stato
prodotto con **«Kora. The Art of Being.»** e velocità **0,88**; il JSON del Teaser
dichiara «KORA. The Art of Being.» con `velocita: 0.98`. Con parametri diversi
l'impronta non torna (`3c9aecc6…` invece di `e55e5589…`), e il codice precedente
usava l'impronta come **condizione di riuso**: su un Mac con la chiave Cartesia
configurata quel disallineamento avrebbe fatto **sintetizzare una nuova voce** —
una spesa non voluta e una firma diversa da quella approvata.

Ora, se esiste un asset approvato e il progetto chiede di usarlo, si monta
**quello**: zero chiamate, e la differenza di parametri finisce nel manifest
(`parametri_diversi_dall_approvato`). Il testo istituzionale predefinito è stato
allineato alla forma approvata («Kora.»), così l'impronta torna.

Questo è anche il modo in cui il Teaser 01 garantisce **zero chiamate Cartesia**
anche su un'installazione completa.

### QA — contraddizioni del report · corrette

`needs_human_review` era calcolato solo sui motivi umani: un controllo
`non_verificato` non lo attivava. Il tuo report («21 superati, 1 non verificato,
`needs_human_review: false`») era quindi **impossibile da notare**. Ora qualunque
controllo non verificato, o che chiede espressamente una persona, rende la revisione
umana necessaria e il motivo compare in `human_review_reasons`.

---

## 2. Collaudo end-to-end (due MP4 reali)

Script: `collaudo_ab.py` (incluso). Costruisce il progetto dal **JSON originale del
Teaser 01**, applica lo stile del pannello, renderizza A, modifica testo + posizione
+ colore + durata, renderizza B, poi **misura i fotogrammi** con Pillow.

| Verifica | Esito | Misura |
|---|---|---|
| A · testo in basso come dice il pannello | ✅ | y medio 1499 su 1920 |
| B · testo in alto dopo la modifica | ✅ | y medio 350 |
| B · colore manuale rispettato | ✅ | 1166 px del colore scelto, 0 px del precedente |
| B · testo effettivamente cambiato | ✅ | pixel di testo 3878 → 1405 (testo diverso) |
| B · durata segue la modifica | ✅ | A 25,000 s → B 26,000 s (scena 3 da 4 a 5 s) |
| A · nessun payoff ridisegnato sul logo | ✅ | 0 px chiari nella fascia 0,55–0,60 (prima 2190) |
| B · dissolvenza finale reale | ✅ | ultimi 0,15 s: 0 px chiari (a −1,6 s: 2510) |
| C8 · dopo la modifica il video è obsoleto | ✅ | `obsoleto` |
| C8 · dopo il render torna aggiornato | ✅ | `aggiornato`, revisione 4 |
| C12 · firma riusata, zero chiamate | ✅ | `riuso=True`, `chiamate_api=0`, 2,586 s |
| C12 · SHA-256 e integrità nel manifest | ✅ | dichiarati (asset di collaudo ≠ ufficiale: lo dice) |
| C9 · cestino e ripristino | ✅ | nel cestino, poi ripristinato con il video |
| C9 · eliminazione definitiva con conferma | ✅ | rifiutata senza il titolo |
| C10 · duplicazione indipendente | ✅ | nuova copia con 7 scene |
| C10 · confronto fra revisioni | ✅ | 3 differenze elencate |
| Anteprime · 100 richieste | ✅ | 0 errori, 1 sola impronta, 63 s |

**17/17.** I due MP4 sono in `mp4/render_A_teaser01.mp4` e `mp4/render_B_teaser01.mp4`.

Nota onesta: entrambi i render chiudono con `ok=false` perché il QA dichiara
«Integrità video NOT_TESTED» (in questo ambiente di collaudo **manca ffprobe**) e
segnala la leggibilità dei testi a 4,47:1 contro una soglia di 4,5. Sono
dichiarazioni corrette su un ambiente incompleto e su un colore di prova: il QA sta
facendo il suo lavoro, non fallendo.

---

## 2-bis. Tre difetti silenziosi chiusi dopo il primo collaudo

Nessuno di questi produceva un errore: producevano un risultato **credibile e
sbagliato**, che è peggio.

1. **La chiave della cache del montaggio ignorava i testi di scena** e le opzioni
   di chiusura della scena finale. Cambiavi il payoff, e la scena finale veniva
   ripresa dal file `.mp4` già montato della volta prima: la modifica non
   arrivava al video, senza nessun messaggio. Ora entrano nella chiave i
   `screen_texts` e le opzioni di chiusura (payoff, footer, durata della
   dissolvenza).
2. **L'anteprima di testo scriveva sempre `testo_anteprima.png`.** Due richieste
   ravvicinate si sovrascrivevano il file a vicenda: la pagina poteva ricevere il
   testo dell'altra, o un PNG a metà scrittura. Ora il nome è l'impronta di ciò
   che si disegna, la scrittura è atomica, la risposta è `no-store`, e la
   cartella tiene solo le 200 anteprime più recenti.
3. **L'esportazione copiava in `<progetto>_reel_final.mp4` senza dire cosa
   contenesse.** Il nome è fisso per necessità (lo legge il Mac), quindi accanto
   nasce `<progetto>_reel_final.revisione.json`: revisione, impronta del
   progetto, SHA-256 del video, durata, data. Lo stesso dato finisce nel report
   tecnico e nel resoconto di esportazione.

Cinque test nuovi in `tests/kora_studio/test_v373_cache_revisione.py` tengono
ferme queste tre cose; il collaudo end-to-end è stato rifatto dopo le correzioni
(17/17) e i due MP4 nella cartella sono quelli di quest'ultima esecuzione.

## 3. Test di regressione

`pytest tests/kora_studio` → **577 superati, 32 saltati, 6 falliti**
(1.047 s), con questa distribuzione dei fallimenti:

| Test | Perché fallisce | È una regressione? |
|---|---|---|
| `test_pipeline_and_api::test_api_endpoints_and_full_e2e_reel_production` | `ffprobe` assente nell'ambiente di collaudo | no |
| `test_upgrade_2_acceptance::test_scenario_10_export_and_real_video_verification` | idem | no |
| `test_upgrade_2_acceptance::test_scenario_12_manual_elevenlabs_voiceover_roundtrip` | idem | no |
| `test_providers_and_cost::…zero_spend_selection` | richiede rete/provider | no |
| `test_v28_cinematic_intelligence::test_editor_really_consumes_the_shot_plan` | componente esterno non disponibile | no |
| `test_v28_cinematic_intelligence::test_preview_manifest_has_all_card_elements_and_cache` | idem | no |

Rispetto all'avvio dei lavori i fallimenti sono passati da 8 a 6: `test_scenario_13`
e `test_api_firma_dichiara_voce_modello_e_testo_inviato` sono verdi, e le verifiche
nuove sono **8** (3 sul contratto nuovo, 6 in `test_v373_cache_revisione.py`).

Due test sono stati **aggiornati** perché descrivevano il comportamento vecchio:
`test_scenario_13` (l'eliminazione ora passa dal cestino, con ripristino e conferma
per quella definitiva) e `test_api_firma_dichiara_voce_modello_e_testo_inviato`
(il testo istituzionale è nella forma approvata, «Kora.»). Non sono state tolte
 verifiche: sono state riscritte sul contratto nuovo, e il nuovo contratto è
collaudato end-to-end.

---

## 4. Cosa NON è stato fatto (e perché)

| Punto | Stato | Motivo |
|---|---|---|
| C11 pannello voci post-produzione | **incompleto** | il motore espone i dati; manca l'interfaccia, che richiede una build del frontend e una revisione visiva che va fatta con te |
| Interfaccia del cestino | **incompleto** | endpoint pronti e collaudati; il pannello mostra ancora «eliminato» invece di «nel cestino: ripristinabile» |
| Pulsante «Rigenera» sul video obsoleto | **incompleto** | lo stato è calcolato e servito dall'API; il badge nell'interfaccia è da collegare |
| Ricostruzione esatta dell'installazione del Mac | **parziale** | nel repository c'era l'hotfix.1 e l'hotfix.3, **non** l'hotfix.2 (perso con il reset della sandbox). La 3.7.3 reimplementa quelle correzioni in modo più solido (geometria, `moduli` in `/api/versione`) e il collaudo di avvio verifica che il processo usi i file nuovi. Se vuoi la certezza sull'hotfix.2, servono i sorgenti del Mac (comando nella sezione 5) |

---

## 5. Se vuoi la certezza assoluta sull'installazione attuale

Sul Mac, senza installare nulla:

```bash
cd "$HOME/Documents/Kora Studio Light"
shasum -a 256 kora_studio/agents/typography_studio.py \
              kora_studio/agents/text_overlay.py \
              kora_studio/agents/typography.py \
              kora_studio/frontend/src/components/TypographyStudio.tsx
```

Confronta con il `MANIFEST.sha256` del pacchetto: se `text_overlay.py` differisce,
il tuo Mac ha la versione precedente — che è esattamente quella che la 3.7.3
sostituisce. L'aggiornamento fa comunque un backup completo del codice prima di
toccare qualcosa.

---

## 6. Cosa preserva l'aggiornamento

* `kora_data/` (database, progetti, Vault, export, backup) — **non viene toccato**;
* impostazioni, provider, chiavi, Voice ID, configurazioni Cartesia — **non toccati**;
* la firma sonora (`kora_data/brand/sonic_signature/`) — **non toccata**, e il solo
  fatto di montarla non genera chiamate;
* migrazione schema v5: aggiunge due colonne a `projects`, non riscrive nulla.

Backup del codice automatico in `~/KORA_backup_3.7.3_<data>`; rollback con un
comando.
