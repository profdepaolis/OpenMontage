# 03 — Specifica JSON aggiornata: la firma sonora (protocollo `kora-reel/2`)

Questa scheda aggiorna, **solo per la firma sonora**, la specifica
`SPEC_JSON_3.7.5.1.md`. Tutto il resto del protocollo resta com'è: nessun campo
tipografico cambia nome, significato o precedenza.

## 1. Il blocco nel JSON (`audio.firma_vocale`)

Il blocco è **facoltativo**. Il suo silenzio non è un rifiuto.

```json
{
  "audio": {
    "firma_vocale": {
      "stato": "attiva",
      "firma_id": "istituzionale",
      "posizione": "outro",
      "punto_sec": 0.0,
      "ingresso_secondi": 0.2,
      "volume": 0.9,
      "ducking_musica": true,
      "dissolvenza_musica_sec": 0.4,
      "usa_asset_approvato": true
    }
  }
}
```

| campo | tipo | default | significato |
|---|---|---|---|
| `stato` | stringa | — | `attiva` \| `disattivata` \| `non_specificata`. Se c'è, **vince** su `abilitata` |
| `abilitata` | booleano | — | forma storica, accettata: `true` → `attiva`, `false` → `disattivata` |
| `firma_id` | stringa | `istituzionale` | quale firma della libreria montare |
| `posizione` | stringa | `outro` | `intro` \| `outro` \| `fine` \| `secondi` |
| `punto_sec` | numero ≥ 0 | `0.0` | solo con `posizione: "secondi"`: dove entra. Riportato dentro il Reel se eccede |
| `ingresso_secondi` | numero ≥ 0 | `0.1` | ritardo rispetto all'inizio della posizione scelta |
| `volume` | 0…1 | `0.9` | guadagno della traccia firma |
| `ducking_musica` | booleano | `true` | la musica scende quando parla la firma |
| `dissolvenza_musica_sec` | numero | `0.4` | durata della discesa |
| `usa_asset_approvato` | booleano | `true` | riusa l'asset: nessuna sintesi, nessun credito |
| `profilo`, `testo`, `velocita`, `emozione` | — | dal brand | accettati per compatibilità; **non** rigenerano l'asset |
| `asset` | stringa | — | percorso di un audio esterno già importato in libreria |

### Regola del silenzio (novità 3.7.5.2)

| JSON | risultato in `reel_spec.firma_vocale` | decisione |
|---|---|---|
| blocco assente | `{}` | `non_specificata` → predefinita del brand |
| `"firma_vocale": {}` | `{}` | `non_specificata` |
| `{"abilitata": false}` | `{"abilitata": false, "stato": "disattivata"}` | `disattivata` |
| `{"stato": "attiva"}` | `{"stato": "attiva", "abilitata": true}` | `attiva` |

Fino alla 3.7.5.1 il primo caso diventava `abilitata: false`: un rifiuto che il
JSON non aveva mai scritto, e la causa per cui il Teaser 02 usciva muto.

## 2. Dove finisce nello stato del progetto

All'importazione `materializza_stato_iniziale()` porta i valori del JSON in
`preferences` — **solo dove lo stato non ha già una scelta**:

```json
{
  "preferences": {
    "reel_spec": { "firma_vocale": { "abilitata": true, "posizione": "outro" } },
    "firma_vocale": { "stato": "attiva", "abilitata": true, "posizione": "outro", "volume": 0.9 },
    "stato_iniziale": { "protocollo": "kora-stato-iniziale/1", "da": "reel_spec", "chiavi": ["firma_vocale"] }
  }
}
```

Dopo l'importazione **nessun percorso rilegge il `reel_spec` per decidere**: la
riga sopra è l'ultima volta in cui i due mondi si toccano.

## 3. La decisione (risposta di `GET /api/projects/{id}/firma`)

```json
{
  "protocollo": "kora-firma-sonora/1",
  "stato": "attiva",
  "abilitata": true,
  "montabile": true,
  "origine": "reel_spec",
  "motivo": "firma richiesta dal progetto: si monta l'asset approvato (zero chiamate) — dichiarazione del reel_spec, non ancora materializzata nello stato",
  "config": { "abilitata": true, "firma_id": "istituzionale", "posizione": "outro", "volume": 0.9 },
  "firma": {
    "id": "istituzionale",
    "approvata": true,
    "file": "…/brand/sonic_signature/kora_sonic_signature.mp3",
    "durata_sec": 2.586,
    "sha256": "d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2",
    "testo": "Kora. The Art of Being.",
    "profilo": "brando",
    "velocita": 0.88,
    "impronta_parametri": "e55e558908a6f07250d065ee52a24dba"
  },
  "predefinita": { "predefinita_nuovi_progetti": true, "firma_predefinita": "istituzionale" },
  "coerenza": { "ok": true, "note": [], "confronto": { "velocita": { "brand": 0.88, "asset": 0.88 } } },
  "indipendente_dalla_voce": true,
  "chiamate_api": 0,
  "impronta": "…",
  "comandi": ["attiva", "disattivata", "non_specificata"]
}
```

* `origine`: `progetto` | `reel_spec` | `predefinita_brand`;
* `montabile`: c'è l'asset approvato **e** il file esiste su disco;
* `coerenza.note`: le differenze fra preferenze del brand e asset approvato.
  **Vale l'asset** (è quello che si sente) e la differenza si mostra: non si
  riscrive niente;
* `impronta`: SHA-256 della decisione, usato dalle cache (§5).

## 4. Il comando (`PATCH /api/projects/{id}/firma`)

Richiesta: `{"stato": "attiva" | "disattivata" | "non_specificata", "motivo": "…"}`
(`abilitata: true|false` è accettato come alias).

Risposta: `{"ok": true, "cambiata": true, "stato": "attiva", "abilitata": true,
"montabile": true, "origine": "progetto", "motivo": "…", "chiamate_api": 0,
"stato_progetto": {…}, "mixer": {…}}`.

Effetti: **solo** `preferences.firma_vocale` del progetto indicato; una
revisione; mix dichiarato obsoleto. Con `cambiata: false` non scrive nulla.
`non_specificata` **rimuove** la chiave.

Codici: `400` stato non riconosciuto, `404` progetto inesistente.

## 5. Le impronte (cache)

| impronta | contiene | quando cambia |
|---|---|---|
| `director.firma_impronta(progetto)` | stato, abilitata, origine, config, id/sha/file/durata | ogni cambio di decisione o di asset |
| `audio_signature(scene, fps, firma_sig=…)` | testi, voci, frame, ordine **+ firma** | accendere/spegnere la firma |
| `render_state.impronta_progetto()` | timeline, testi, impianto, outro, preset, fps **+ nodo `audio`** | accendere/spegnere la firma |

`audio_mix.json` conserva `signature` e `firma`: se non corrispondono, il mix è
`obsoleto` e viene rifatto al prossimo render.

## 6. La libreria (`GET /api/brand/firma/libreria`)

```json
{
  "protocollo": "kora-signature-library/1",
  "firme": [
    {
      "id": "istituzionale",
      "nome": "Firma istituzionale KORA",
      "sha256": "d7d6ebae…52b2",
      "durata_sec": 2.586,
      "approvata": true,
      "origine": "istituzionale",
      "riferimento": "brand/sonic_signature",
      "modificabile": false
    }
  ],
  "predefinita": "istituzionale",
  "sintesi_abilitata": false,
  "conteggio": 1
}
```

`istituzionale` è un **riferimento**: la libreria non ne tiene una copia, e
`registra_importazione()` rifiuta quell'id.

## 7. Compatibilità

* Un JSON della 3.7.5.1 o precedente continua a importarsi: `abilitata: false`
  resta una disattivazione esplicita, `abilitata: true` un'accensione.
* Un progetto **già** nel database non viene migrato né riscritto: la sua
  decisione si calcola al volo con le nuove regole (A.12).
* `preferenze.firma()` mantiene la forma storica: `abilitata`, `config`,
  `motivo`, e in più `stato`, `origine`, `montabile`, `coerenza`, `impronta`.
