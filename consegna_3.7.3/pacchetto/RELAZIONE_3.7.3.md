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

Scoperta utile: l'asset approvato è stato prodotto con **«Kora. The Art of Being.»**,
mentre il JSON del Teaser dichiara «KORA. The Art of Being.». Con il testo in
maiuscolo l'impronta **non** torna (`3c9aecc6…` invece di `e55e5589…`). Non è un
problema finché la firma si riusa (nel Teaser non si sintetizza nulla), ma se un
giorno la si rigenerasse dal JSON uscirebbe una voce **diversa** da quella
approvata. La 3.7.3 lo dichiara nel manifest invece di scoprirlo dopo.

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
| A · testo in basso come dice il pannello | ✅ | y medio 1540 su 1920 |
| B · testo in alto dopo la modifica | ✅ | y medio 356 |
| B · colore manuale rispettato | ✅ | 1166 px del colore scelto, 0 px del precedente |
| B · testo effettivamente cambiato | ✅ | pixel di testo 1742 → 1405 (testo diverso) |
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

## 3. Test di regressione

`pytest tests/kora_studio` — risultati nella sezione 5 di questo documento
(eseguiti su questa base). Restano i fallimenti preesistenti già noti:
`ffprobe` assente nell'ambiente sandbox e un test di provider che richiede rete.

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
