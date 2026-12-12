# KORA Studio Light 3.7.1-hotfix.1 — la voce Cartesia della firma sonora

**Data:** 19 novembre 2026
**Tipo:** hotfix mirato. Non è una nuova installazione: si sostituiscono 10 file
di codice e 1 file di test, con backup e rollback.
**Installazione di riferimento:** `/Users/rapace/Documents/Kora Studio Light`
(codice 3.7.1, backend `127.0.0.1:8020`)

---

## 1. Cosa non funzionava

Tre sintomi, due cause, entrambe nel codice — non nella configurazione.

| Dove | Sintomo |
|---|---|
| `/motori` | Cartesia **pronto**, Brando e Tiziana con Voice ID dichiarati |
| `/identita-sonora` → *Genera / riusa* | «Non generata: nessun Voice ID Cartesia configurato per il profilo brando» |
| `/identita-sonora` → *Ascolta* | si apriva una scheda bianca con `{"detail":"Nessuna firma in libreria"}` |

### Causa 1 — il Voice ID non veniva mai letto

`kora_studio/agents/sonic_signature.py`, funzione `_voce_per_profilo`:

```python
from kora_studio.prefs import leggi_preferenze   # funzione inesistente
```

`prefs` espone `leggi`, `voce_cartesia`, `genere_cartesia`, `imposta_cartesia`:
`leggi_preferenze` non è mai esistita. L'`ImportError` era catturato da un
`except Exception: return ""` e il profilo risultava **sempre** senza voce.
Il pannello Motori invece leggeva `prefs.voce_cartesia(...)` e mostrava la voce
giusta: due strade diverse per la stessa domanda, una rotta e una silenziosa.

Verifica eseguita in sandbox (preferenze di prova con Brando dichiarato):

```
prefs.voce_cartesia('brando')                  → c8403b5c-6465-4396-9065-a440d376528a
cartesia_tts.voce_per_profilo('brando')        → c8403b5c-6465-4396-9065-a440d376528a
sonic_signature._voce_per_profilo('brando')    → ''        ← il difetto
hasattr(prefs, 'leggi_preferenze')             → False
```

### Causa 2 — il testo arrivava a Cartesia con i tag rotti

`kora_studio/agents/cartesia_client.py`, `pulisci_testo`: la classe di caratteri
`[#*_>`~]+` includeva `>`, quindi la pulizia di markdown spezzava ogni tag
SSML **prima** dell'invio:

```
prima:  KORA. <break time="0.6s"/> The Art of Being.
dopo:   KORA. <break time="0.6s"/ The Art of Being.     ← tag malformato
```

La funzione è usata da `payload()`: qualunque tag scritto nel testo veniva
corrotto, sempre.

### Perché l'audio dava 404

`GET /api/brand/firma/audio` risponde 404 (giusto: nessun asset) e la pagina lo
apriva con `window.open`, quindi una scheda bianca con il JSON. Nessun lettore
integrato, nessun pulsante disabilitato, nessuno stato visibile.

---

## 2. Cosa cambia (e cosa no)

### Una sola fonte per la voce

`cartesia_tts.risolvi_voce(profilo)` è ora l'unico punto che decide quale voce
parla, e dichiara sempre **da dove viene**:

ordine: `motori.json` → `KORA_CARTESIA_VOICE_<PROFILO>` →
`KORA_CARTESIA_VOICE_ID` → voce predefinita dell'account.

Restituisce `voice_id`, `origine`, `dichiarata`, `genere`, `modello`, `motivo`.
Ci passano: pannello Motori, anteprima vocale, voiceover automatico,
Sonic Signature, produzione da JSON, preflight e rendering
(`voce_per_profilo` resta come nome storico e delega). Il salvataggio di un
Voice ID da Motori è visibile dovunque **subito**, senza riavvii.
Nessun `except` silenzioso: se la risoluzione fallisce, il motivo arriva
all'interfaccia (`origine: "errore"`, `motivo: …`).

### Il testo arriva com'è scritto

`prepara_testo()` (usata da `pulisci_testo`) conserva i soli tag documentati da
Cartesia per sonic-3 e successivi e dichiara ogni correzione:

| Tag | Comportamento |
|---|---|
| `<break time="0.6s"/>` | conservato; `600ms` → `0.6s`; oltre 30 s riportato a 30 s |
| `<speed ratio="0.6–1.5"/>` | conservato; fuori scala riportato nel limite |
| `<volume ratio="0.5–2.0"/>` | conservato; fuori scala riportato nel limite |
| `<emotion value="…"/>` | conservato; valore ridotto a lettere e spazi |
| `<spell>…</spell>` | conservato; se non chiuso, viene chiuso |
| altri tag (`<prosody>`, `<say-as>`…) | rimossi, con il motivo mostrato in pagina |

Markdown, URL ed emoji continuano a essere tolti come prima. La pulizia è
idempotente (applicarla due volte non cambia il testo).

### Velocità ed emozione: nel testo, non in `generation_config`

La versione API che KORA usa per `sonic-3` è `2025-04-16` e il contratto di
quella versione descrive `generation_config.speed` come un valore **-1…+1 con
0 = normale** (non 0.6–1.5) e **non prevede** il campo `emotion`. Inviare
`0.98` su quella scala significa «quasi il massimo»: l'opposto della regia
calma voluta. Per questo velocità ed emozione viaggiano ora come tag
documentati dentro il testo — `<speed ratio="0.98"/>`, `<emotion value="…"/>` —
che hanno un solo significato possibile e sono visibili in pagina nel campo
«Testo inviato». Nessun campo sperimentale nel corpo della richiesta.

Riferimenti consultati (nessuna chiamata a pagamento):
documentazione Cartesia *SSML Tags* (tag ammessi, scale, limiti delle pause),
*Text-to-Speech (Bytes)* versione 2025-04-16, e le annotazioni di tipo
dell'SDK ufficiale `cartesia` 3.0.0b2 (versione API predefinita `2025-04-16`,
`voice: {mode:"id", id:…}`, `generation_config.speed` -1…+1).

### Intestazioni: una in più, non una in meno

Le richieste portavano solo `X-API-Key`. Cartesia documenta
`Authorization: Bearer <chiave>`; ora si mandano **entrambe**: una credenziale
ridondante non fa danno, una mancante sì.

### Firma: ascoltare senza pagare due volte

Una firma generata ma non ancora approvata, premendo di nuovo *Genera / riusa*,
veniva rifiutata («Cartesia non disponibile») perché l'app costruisce il client
solo quando serve. Adesso viene **riusata**: `chiamate_api: 0`, motivo
«firma già generata: ascoltala e approvala». Il riuso dell'asset approvato
resta identico. Nessuna sintesi doppia, nessun costo nascosto.

### API del pannello

`GET /api/brand/firma` (accetta `?profilo=`) risponde con:

| Campo | Significato |
|---|---|
| `voce_effettiva` | il Voice ID che parlerebbe adesso |
| `voce_origine` | `motori`, `ambiente:profilo`, `ambiente:generale`, `predefinita` |
| `voce_motivo` | frase leggibile sull'origine |
| `modello` | modello effettivo (`sonic-3`) |
| `cartesia_pronta` | chiave presente e utilizzabile |
| `motivo` | perché Cartesia non è pronta (se non lo è) |
| `testo_inviato` | il testo esatto che parte, tag compresi |
| `testo_note` | cosa è stato corretto o rimosso, e perché |

`GET /api/brand/firma/audio` serve il file con il tipo corretto, `inline` e
`Cache-Control: no-store`; se non c'è, 404 con la frase «Nessuna firma in
libreria: premi «Genera» in Identità sonora».

### Pagina Identità sonora

Scheda di stato in cima: Cartesia (pronta / non pronta con motivo), profilo
scelto con origine della voce, Voice ID effettivo, modello, testo inviato con le
note, stato dell'asset (durata, approvazione, data). Lettore `<audio>`
integrato al posto della scheda bianca. *Ascolta* e *Approva* partono
disabilitati e si abilitano solo quando esiste un file valido; se il file non è
leggibile il lettore lo dice. Il cambio di profilo nella tendina aggiorna subito
la scheda (senza toccare i campi già modificati).

### Cosa non cambia

Database, `kora_data`, Media Vault, progetti, media, Brand Profile, loghi e
font, preset, profili vocali, chiave API Cartesia, Voice ID salvati, preferenze,
cache, JSON di produzione esistenti (`audio.firma_vocale` resta facoltativo e
non viene aggiunto a chi non lo usa), testi editoriali, montaggio approvato.

---

## 3. Installazione: un solo comando

```bash
curl -fsSL "https://raw.githubusercontent.com/profdepaolis/OpenMontage/0355e0a321bb9933cbddcfdd6521adfb3a31f1ee/aggiorna_kora_3.7.1_hotfix1.sh" -o /tmp/aggiorna_kora_3.7.1_hotfix1.sh && echo "d782c26cc3c88d5df4a89bc50ce92f55788354a75dc6fcd95c8297cf1da8608c  /tmp/aggiorna_kora_3.7.1_hotfix1.sh" | shasum -a 256 -c - && bash /tmp/aggiorna_kora_3.7.1_hotfix1.sh
```

Lo `shasum` verifica che il file scaricato sia esattamente questo: se il
controllo non passa, il comando si ferma senza eseguire nulla.

### Cosa fa lo script, in ordine

1. trova l'installazione (`~/Documents/Kora Studio Light` e le altre posizioni
   consuete) e legge la versione;
2. dice, file per file, cosa è già corretto e cosa va sostituito;
3. fotografa i dati: progetti, asset, `.env`, `motori.json`, libreria della
   firma, Voice ID di Brando;
4. chiude i processi KORA di **quella** installazione (TERM, poi KILL);
5. backup verificato (SHA-256 di ogni file copiato) in
   `kora_data/backups/hotfix-3.7.1.1-<data-ora>/`;
6. scarica gli 11 file e confronta lo SHA-256 con quello atteso;
7. sostituisce i file uno per uno, in modo atomico, verificando l'hash dopo
   ogni copia;
8. controlli offline sul codice installato: tag conservati, voce unica fra
   Motori/firma/JSON, payload senza campi incerti, intestazioni, pagina;
9. test di regressione offline (pytest, nessuna rete);
10. confronta i dati con la fotografia iniziale (conteggi identici, `.env` e
    `motori.json` intatti);
11. riavvia KORA e verifica dal vivo: `/api/brand/firma` dichiara la voce,
    l'endpoint audio risponde 200 o 404 con messaggio, la pagina ha il lettore;
12. stampa il riepilogo PASS/FAIL e cosa fare adesso.

Se un file scaricato non corrisponde, se il backup non è verificabile o se una
copia non riesce, lo script **si ferma prima di modificare** (o ripristina dal
backup) e lascia l'installazione precedente al suo posto.

**Nessuna chiamata a Cartesia.** Lo script non chiede mai una sintesi: le
verifiche sono offline. La sintesi della firma la fai tu, una volta, dal
pannello.

### Opzioni utili

```bash
bash aggiorna_kora_3.7.1_hotfix1.sh --solo-verifica          # nessuna modifica
bash aggiorna_kora_3.7.1_hotfix1.sh --no-avvio               # non riavvia KORA
bash aggiorna_kora_3.7.1_hotfix1.sh --no-browser
bash aggiorna_kora_3.7.1_hotfix1.sh --cartella "…"           # installazione non standard
bash aggiorna_kora_3.7.1_hotfix1.sh --da-cartella ~/OpenMontage   # sorgente locale
bash aggiorna_kora_3.7.1_hotfix1.sh --rollback               # torna com'era prima
```

Nessun `sudo`, nessuna modifica alle impostazioni di sicurezza di macOS,
nessuna credenziale stampata.

---

## 4. Collaudo eseguito (sandbox Linux, installazione 3.7.1 finta)

| Prova | Esito |
|---|---|
| Applicazione su installazione 3.7.1 con backend attivo | **27 PASS · 0 FAIL · 0 WARN** |
| Rilancio dello stesso script (idempotenza) | «hotfix già applicato», solo verifiche, **24 PASS · 0 · 0** |
| `--rollback` | 11 file ripristinati e verificati, backend riavviato, **2 PASS · 0 · 0** |
| Sorgente con hash sbagliati (`--da-cartella` su codice vecchio) | fermato **prima** di scrivere, «nessun file è stato modificato», exit 1 |
| `--cartella` inesistente | messaggio chiaro, exit 1, nulla toccato |
| Backend non avviabile (uvicorn assente nella finta installazione) | WARN, hotfix applicato, nessun FAIL |
| Dati dopo l'aggiornamento | progetti 1→1, asset 14→14, `.env` md5 identico, `motori.json` identico, Voice ID di Brando identico |
| Verifica dal vivo prima/dopo | vecchio codice: `voce_effettiva` assente → nuovo codice: `c8403b5c-…`, origine `motori`, modello `sonic-3`, testo inviato `<speed ratio="0.98"/> KORA. The Art of Being.` |

Suite automatica su questa modifica:

- `tests/kora_studio/test_v371_hotfix1_voce_cartesia.py` — **29 test nuovi**,
  tutti offline (trasporto HTTP simulato, nessuna rete);
- `tests/kora_studio` — **542 PASS, 6 FAIL preesistenti** (gli stessi 6 anche
  sul codice 3.7.1 non modificato: dipendono dall'assenza di FFmpeg
  nell'ambiente di collaudo, non dall'hotfix), 32 SKIP.

---

## 5. Adesso, sul Mac

1. esegui il comando del §3 (una volta sola, ~1 minuto);
2. alla fine il browser apre `http://127.0.0.1:8020/identita-sonora`;
3. la scheda deve dire: Cartesia **pronta**, profilo `brando — voce scelta in
   KORA → Motori`, Voice ID `c8403b5c-6465-4396-9065-a440d376528a`, modello
   `sonic-3`, testo inviato `<speed ratio="0.98"/> KORA. The Art of Being.`;
4. premi **Genera / riusa**: è l'unica chiamata a Cartesia di questa operazione;
5. ascolta nel lettore della pagina;
6. se ti convince, **Approva questa versione**: la firma entra in libreria e i
   Reel la riusano senza altre chiamate;
7. da lì si torna al Teaser 01: la firma approvata è l'elemento che mancava.

Se la voce non ti convince, cambiala in **Motori → Cartesia** (o modifica
`<speed ratio="…"/>` nel testo) e premi di nuovo *Genera / riusa*: il file
precedente resta in libreria finché non approvi quello nuovo.

---

## 6. Se qualcosa non torna

```bash
bash /tmp/aggiorna_kora_3.7.1_hotfix1.sh --rollback
```

Ripristina i file dal backup più recente (verificati con SHA-256) e riavvia
KORA. I dati dell'utente non vengono mai toccati, né in avanti né indietro.

Da riportare, se serve assistenza: l'ultima riga del riepilogo
(`PASS n · FAIL n · WARN n`), il nome della cartella di backup stampata, e il
testo che compare nella scheda di stato. **Non** la chiave API.

---

## 7. Limiti dichiarati

- **Nessuna sintesi reale è stata eseguita** per questo hotfix: nessuna spesa,
  e quindi nessuna prova dell'audio finito. La prima sintesi la fai tu al punto
  5 del §5; se Cartesia rispondesse con un errore, il messaggio dell'API
  comparirà nella scheda (con il dettaglio del provider).
- Lo script è stato collaudato su Linux contro un'installazione 3.7.1 reale ma
  finta; **non** è stato eseguito su macOS. Usa solo comandi presenti di serie
  su macOS (`curl`, `shasum`, `md5`, `lsof`, `pgrep`, `open`) e non richiede
  `sudo`.
- I tag `<emotion>` sono dichiarati **beta** da Cartesia: possono non avere
  effetto su voci non «Emotive». Il campo in pagina resta facoltativo e
  vuoto per impostazione predefinita.
- `sonic-3.6` è disponibile come opzione documentata
  (`KORA_CARTESIA_MODEL=sonic-3.6`, versione API `2026-08-14`): non è il
  default di questa installazione e non è stato provato dal vivo.
