# 01 — Relazione tecnica 3.7.5.2

## 1. Il difetto, e perché non era un difetto solo

L'audit della 3.7.5.1 (`consegna_3.7.5.1/12_…`, commit `db97d9d`) aveva già
stabilito la causa: la regressione `593d1ad` della 3.7.5, che in
`preferenze.firma()` leggeva **soltanto** `preferences.firma_vocale`. Da lì i
quattro percorsi ricostruiti in `evidenze/firma/confronto_percorsi.json`:

| percorso | decisione | volume traccia firma | sorgenti nel Mixer |
|---|---|---|---|
| reale (Teaser 02) | False | 0,0 | 0 |
| dichiarazione del `reel_spec` | True | 0,9 | 1 |
| solo `firma_vocale` | False | 0,0 | 0 |
| entrambe | True | 0,9 | 1 |

I dati per riaccendere la firma erano **già nel progetto**: mancava il codice che
li leggesse in un modo solo. La 3.7.5.1 non c'entra.

Nel frattempo i consumatori erano diventati cinque, con tre letture diverse:

* `director.firma_per_piano` → `preferenze.firma` (preferenze del progetto);
* `production_json.preflight` → `reel_spec.firma_vocale` (JSON);
* `production_json` pipeline → `preferenze.firma` con `client` vivo (poteva
  sintetizzare durante un render);
* `mixer.stato`/`ascolto` → `preferenze.firma`;
* `piano_composizione.audio_del_progetto` → `preferenze.firma`.

E in nessuno di questi percorsi la firma entrava nelle **impronte**: accendere la
firma non rendeva obsoleto né il mix né il video già prodotti.

## 2. La correzione: una fonte, tre stati

### 2.1 `kora_studio/agents/firma.py` (nuovo, 370 righe)

Protocollo `kora-firma-sonora/1`. Contiene:

* `STATI = ("non_specificata", "attiva", "disattivata")`;
* `PREDEFINITA_NUOVI_PROGETTI = True` — punto A.4;
* `impostazioni()` / `scrivi_impostazioni()` su
  `kora_data/brand/firma_impostazioni.json` (chiavi
  `predefinita_nuovi_progetti`, `firma_predefinita`). **Nessuna `mkdir` in
  lettura**: leggere la decisione non deve avere effetti;
* `stato_dichiarato(blocco)` — normalizza `attivo/spenta/on/off/sì/no` e il
  vecchio `abilitata: true|false`; un blocco assente è `non_specificata`, non
  «spenta»;
* `decisione(progetto_o_preferenze)` — precedenza
  `preferences.firma_vocale` → `preferences.reel_spec.firma_vocale` →
  predefinita del brand. Restituisce `stato`, `abilitata`, `montabile`,
  `origine`, `motivo`, `config`, `firma` (id, sha256, durata, testo, profilo),
  `predefinita`, `coerenza`, `indipendente_dalla_voce`,
  `chiamate_api: 0`, `impronta` (SHA-256 della decisione);
* `posizione_secondi()` — `intro`, `outro`, `fine`, `secondi` (con
  `punto_sec`), sempre dentro la durata del Reel;
* `stato_breve()` per i pannelli.

La decisione **non scrive niente**: nessun file, nessuna revisione, nessuna
chiamata. Per cambiarla serve un atto esplicito.

### 2.2 Gli altri moduli

| file | modifica |
|---|---|
| `reel_spec.py` | `_firma_vocale`: blocco assente → `{}` (era `abilitata: False`, cioè un rifiuto mai scritto); accetta `stato`, `firma_id`, `punto_sec`; restituisce `stato` |
| `preferenze.py` | `firma()` delega a `firma.decisione` e conserva la forma storica: i consumatori vecchi continuano a leggere `abilitata`, `config`, `motivo` |
| `mixer.py` | `stato()` e `ascolto()` leggono la decisione canonica; nuova `imposta_firma(director, project_id, stato)`; blocco `firma` in `stato()` con `comandi` |
| `piano_composizione.py` | la traccia `firma` dichiara `stato`, `origine`, `montabile`, `coerenza`, `firma_id`, `impronta_decisione` |
| `director.py` | `firma_per_piano` usa la decisione canonica e `posizione_secondi`; nuova `firma_impronta()`; `audio_signature(..., firma_sig=)`, `mark_audio_built` e `audio_state` includono la firma; `render_preview` pure |
| `render_state.py` | `impronta_progetto` include il nodo `audio` (firma + `senza_audio` + `voiceover_abilitato`) |
| `production_json.py` | preflight e pipeline usano `firma.decisione`; **`client=None`** sulla firma: durante un render non si sintetizza mai |
| `api/app.py` | `GET`/`PATCH /api/projects/{id}/firma`, `GET /api/brand/firma/libreria`, `POST /api/brand/firma/libreria/predefinita`, `GET`/`PUT /api/brand/firma/impostazioni` |
| `MixerPanel.tsx` + `lib/api.ts` | comando «accendi / spegni / usa la predefinita», motivo, origine, durata, SHA e incoerenze del brand |
| `versions` | `3.7.5.2` in `versione.py`, `frontend/package.json`, `installer/VERSIONE` |

### 2.3 La regola dell'indipendenza (A.8)

`abile` della firma non guarda `voiceover_abilitato` né `senza_voce`: sono due
elementi distinti che convivono, con il ducking della musica come accordo
esplicito. L'unico silenziamento totale è `senza_audio`, che il piano audio
applica come **guadagno 0 dichiarato** e registra fra i conflitti — non
riscrive lo stato del progetto (A.12).

## 3. Il comando per progetto (A.5, A.6)

`mixer.imposta_firma(director, project_id, stato=…, motivo=…)` e
`PATCH /api/projects/{id}/firma`:

1. leggono la decisione attuale e la confrontano con quella richiesta
   (**impronta**): se non cambia niente, non scrivono;
2. scrivono **solo** `preferences.firma_vocale` del progetto indicato,
   conservando i parametri già scelti; `non_specificata` **toglie la chiave**
   invece di scrivere un falso «spenta»;
3. creano una revisione del progetto (`project_versions`);
4. dichiarano obsoleto il mix audio (`invalidate_audio`);
5. restituiscono `chiamate_api: 0`.

Sul Teaser 02 il comando è disponibile come strumento da riga di comando:
`attiva_firma_progetto.py` (dry-run di default, `--applica` per scrivere, backup
verificato, controllo che nessun **altro** progetto cambi). Vedi `04`.

## 4. Cache e impronte (A.9)

Prima: `audio_signature` dipendeva da testo, voce, durata, ordine;
`render_state.impronta_progetto` da timeline, testi, impianto tipografico,
outro, preset, fps. La firma **non entrava in nessuna delle due**, quindi
accenderla non invalidava niente.

Ora:

* `director.firma_impronta(progetto)` = impronta della decisione (stato,
  abilitata, origine, config, id/sha/file/durata dell'asset);
* `audio_signature(..., firma_sig=…)` la include → il sidecar `audio_mix.json`
  non corrisponde più e il mix risulta **obsoleto**;
* `render_state.impronta_progetto` include il nodo `audio` → il video prodotto
  senza firma risulta **da rifare** quando la firma si accende;
* `render_preview` usa la stessa revisione.

## 5. La libreria (C — solo architettura)

`kora_studio/agents/signature_library.py`, protocollo
`kora-signature-library/1`:

* cartella `kora_data/brand/signature/` con `libreria.json`;
* la firma **istituzionale** entra in libreria come `istituzionale` ed è un
  **riferimento** a `brand/sonic_signature`: non copiata, non spostata, non
  rinominata;
* `registra_importazione()` copia un audio esterno, calcola lo SHA-256, non
  sovrascrive mai un id esistente e rifiuta l'id `istituzionale`;
* `archivia()` conserva le versioni in `signature/<id>/versioni/<n>/`;
* `imposta_predefinita()` — solo una firma approvata può diventare predefinita;
* **`SINTESI_ABILITATA = False`**: `pianifica_sintesi()` dichiara caratteri e
  durata stimata senza preventivi inventati; `sintetizza()` **rifiuta sempre**
  con `chiamate_api: 0`. Il modulo di sintesi nascerà con il Sonic Signature
  Studio, su richiesta esplicita e con il costo dichiarato.

## 6. Cosa resta aperto

1. `KORA_DIAGNOSI_FIRMA.json` (punto A.1) **non esiste** né nel workspace né su
   Drive: non è stato inventato. La diagnosi si rifà sul Mac con
   `diagnosi_firma_3752.py` e sostituisce quel documento.
2. Conflitto di identificativo del progetto: il mandato dice
   `prj_4775e0f274`, l'audit del 3.7.5.1 diceva `prj_5a32d5e07a`. Lo strumento
   accetta qualunque id e stampa titolo e stato **prima** di scrivere: la
   scelta resta all'utente.
3. La validazione sul Mac (installer, apertura dell'interfaccia, resa del Reel)
   è dell'utente: qui non c'è né macOS né ffmpeg.

## 7. Numeri della consegna

* suite `tests/kora_studio` (`evidenze/suite_completa_3752.txt`):
  **628 passati · 92 falliti · 33 saltati · 8 errori**. La baseline 3.7.5.1
  era 601 passati · 92 falliti: **+27 passati** (i test nuovi della firma) e
  **nessun fallimento nuovo**. I 92 fallimenti sono quelli di sempre, dovuti a
  questo ambiente (FFmpeg/ffprobe assenti, media di prova mancanti): sono stati
  riconfrontati eseguendo la stessa lista di test sul commit `788ce08` in un
  worktree separato — la differenza è zero;
* collaudo isolato `collaudo_firma_3752.py`: 19 PASS, 0 FAIL
  (`evidenze/collaudo_firma.json`);
* `py_compile` e `ruff check --select F,E9` puliti sui moduli toccati;
* `npm run build` (Next.js) e `tsc --noEmit`: puliti.
