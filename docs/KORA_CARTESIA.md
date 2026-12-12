# KORA STUDIO — Cartesia (voce)

**Versione documento:** 3.7.0 — 12 dicembre 2026
**Codice:** `kora_studio/agents/cartesia_client.py` (adapter unico) · `kora_studio/agents/cartesia_tts.py` (facciata storica)

---

## 1. Cos'è cambiato rispetto al 3.6.x

| Prima (3.6.x) | Ora (3.7.0) |
|---|---|
| `requests.post` scritto a mano dentro `cartesia_tts.py` | **un solo adapter** (`CartesiaClient`) usato da voce, anteprima e diagnostica |
| nessun retry | retry controllati su 429/5xx/rete, **mai** su 401/402/404/400 |
| eccezione generica con il testo dell'HTTP | **errori tipizzati** (`auth`, `quota`, `voice`, `validation`, `rate_limit`, `server`, `network`, `audio`, `config`) |
| `write_bytes` diretto | **scrittura atomica** (file temporaneo + `os.replace`) |
| nessuna verifica del file | **misura della durata** con FFprobe; file illeggibile ⇒ cancellato e errore |
| nessuna cache | **cache SHA-256** su contratto completo (testo, voce, modello, lingua, velocità, emozione, versione API, formato) |
| nessun timeout per fase | timeout totale configurabile + timeout di connessione |
| nessuna anteprima | `anteprima()` con testo breve, in cache |
| nessuna diagnostica | `stato()` → chiave, raggiungibilità, elenco voci, errore, suggerimento |

---

## 2. Contratto HTTP

```
POST {base}/tts/bytes
  X-API-Key: sk_car_…
  Cartesia-Version: <versione del modello>
  Content-Type: application/json
  Accept: audio/mpeg
  body: {
    "model_id": "sonic-3",
    "transcript": "…",
    "voice": {"mode": "id", "id": "<uuid>"},
    "language": "it",
    "output_format": {"container": "mp3", "sample_rate": 44100, "bit_rate": 128000},
    "generation_config": {"speed": 1.0, "emotion": "…"}   // emotion solo se configurata
  }

GET {base}/voices?limit=100
  stesse intestazioni → {"data": [{"id", "name", "gender", "language", …}]}
```

Base predefinita: `https://api.cartesia.ai` (sovrascrivibile con `KORA_CARTESIA_BASE_URL` per i test).

**Versioni API per modello** (`VERSIONI_API`):

| Modello | `Cartesia-Version` | Stato |
|---|---|---|
| `sonic-3.6` | `2026-08-14` | selezionabile, **non verificato dal vivo** in questa installazione |
| `sonic-3` | `2025-04-16` | predefinito |
| `sonic-2` | `2024-06-10` | retrocompatibile |

Modello attivo: `KORA_CARTESIA_MODEL` (default `sonic-3`).

---

## 3. Parametri

| Parametro | Dove | Valori | Note |
|---|---|---|---|
| `api_key` | `CARTESIA_API_KEY` o Provider AI | `sk_car_…` | se incolli un UUID, l'errore dice esattamente cosa hai sbagliato |
| `model` | `KORA_CARTESIA_MODEL` | `sonic-3` / `sonic-3.6` / `sonic-2` | |
| `language` | `KORA_CARTESIA_LANGUAGE` | `it` (default) | |
| `speed` | `KORA_CARTESIA_SPEED` | 0,6–1,5 | accetta anche `"+8%"`; fuori intervallo viene limitato |
| `emotion` | `KORA_CARTESIA_EMOTION` | stringa del provider | inviata solo se impostata |
| `timeout` | `KORA_CARTESIA_TIMEOUT` | secondi (90 default) | |
| `connect_timeout` | `KORA_CARTESIA_CONNECT_TIMEOUT` | 10 default | |
| `max_retries` | `KORA_CARTESIA_RETRIES` | 0–5 (2 default) | backoff esponenziale + jitter |
| cache | `KORA_CARTESIA_CACHE_DIR` | percorso | default `kora_data/cache/cartesia` |

---

## 4. Voce di riferimento ReelFactoryAI

L'archivio `ReelFactoryAI_Cartesia_Reference.zip` usa come riferimento la voce **Alessio**:

```
c8403b5c-6465-4396-9065-a440d376528a   (italiana, maschile)
```

KORA la usa **solo** come valore predefinito storico del motore (era già così prima
del 3.7.0): **nessuna associazione automatica** ai profili Brando / Tiziana / Felice è
stata introdotta con questo aggiornamento. Per associarla davvero a un profilo:

1. `GET /api/motori` → apri il pannello **Motori** dell'interfaccia;
2. incolla l'UUID nella voce del profilo (o imposta `KORA_CARTESIA_VOICE_<PROFILO>`);
3. verifica la disponibilità con `GET /api/tts/cartesia` (elenco voci dell'account).

Se la voce non è accessibile al tuo account l'API risponde `404` e l'errore è
tipizzato `voice`: **non si ripiega mai** su un'altra voce o su un altro genere.

**Non verificato dal vivo in questa installazione:** l'effettiva disponibilità della
voce Alessio sull'account dell'utente (nessuna chiave autorizzata disponibile in
questo ambiente). Si verifica in un secondo con `cartesia.tts.diagnostica()`.

---

## 5. Cache

- chiave = `sha256` del contratto completo, quindi cambiare **velocità, voce, modello o
  emozione** invalida la cache (nessun audio sbagliato riusato);
- ogni voce ha `.mp3` + `.json` (durata, voce, modello, caratteri, velocità);
- `svuota_cache(giorni=None)` pulisce tutto; `svuota_cache(giorni=30)` fa prune;
- una sintesi servita da cache lo dichiara: `RisultatoSintesi.da_cache = True`.

---

## 6. Errori e cosa fare

| Tipo | HTTP | Retry | Cosa dice all'utente |
|---|---|---|---|
| `config` | — | no | chiave assente o UUID incollato al posto della chiave |
| `auth` | 401/403 | no | chiave non valida o senza permessi |
| `quota` | 402 | no | credito esaurito o piano insufficiente |
| `voice` | 404 | no | voce inesistente o non accessibile all'account |
| `validation` | 400/422 | no | payload rifiutato (testo vuoto, formato non ammesso) |
| `rate_limit` | 429 | sì | troppe richieste, rispetta `Retry-After` |
| `server` | 5xx | sì | errore temporaneo del provider |
| `network` | — | sì | DNS, connessione, timeout |
| `audio` | 200 | no | risposta non audio, troppo corta o con durata 0 |

Nessun errore viene mascherato: se la voce non può essere prodotta, la produzione si
ferma e il motivo arriva all'interfaccia.

---

## 7. Collaudo

| Verifica | Stato | Evidenza |
|---|---|---|
| Payload, intestazioni, versione API | **PASS** | `tests/kora_studio/test_v370_cartesia_adapter.py` |
| Errori tipizzati per 401/402/404/422 | **PASS** | idem (`test_errori_non_ritentabili_sono_tipizzati`) |
| Retry su 429 e 5xx, esaurimento tentativi | **PASS** | idem |
| Errore di rete tipizzato | **PASS** | idem |
| Scrittura atomica, nessun file parziale | **PASS** | idem |
| Verifica della durata e rifiuto dell'audio illeggibile | **PASS** | idem + `test_cartesia_tts.py` |
| Cache SHA-256 (hit, invalidazione, prune) | **PASS** | idem |
| Elenco voci e diagnostica senza chiave | **PASS** | idem |
| **Sintesi live con chiave reale** | **NOT TESTED** | nessuna chiave autorizzata in questo ambiente |

---

## 8. Rapporto con il riferimento ReelFactoryAI

Analizzati `CARTESIA_REFERENCE.md`, `INTEGRATION_MAP.md` e il codice effettivo
(`cartesia_reference/client.py`, `audio.py`, `cache.py`, `errors.py`).

Adottato: endpoint, intestazioni, struttura del payload, clamp della velocità,
atomicità, cache, errori tipizzati, retry selettivi, verifica della durata.

**Differenza voluta:** ReelFactory invia `"voice": "<uuid>"`, KORA invia
`{"mode": "id", "id": "<uuid>"}` — è la forma che l'integrazione KORA usa dal 3.6.x ed
è quella documentata dall'API; adottare la stringa avrebbe significato cambiare un
contratto già in uso senza un motivo verificato.

Non importato: nulla del resto di ReelFactoryAI (nessun secondo client, nessun
doppione della pipeline, nessuna dipendenza nuova).
