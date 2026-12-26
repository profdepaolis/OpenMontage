# 03 — Specifica JSON per ChatGPT — KORA Studio 3.7.5.3 (protocollo `kora-reel/2`)

Questa scheda **supersede** `SPEC_JSON_3.7.5.2.md` per la 3.7.5.3. Il protocollo
resta `kora-reel/2`: **nessun campo nuovo, nessun campo rimosso, nessuna semantica
cambiata**. §1–§7 della 3.7.5.2 valgono invariati; questa edizione (3.7.5.3)
dichiara ciò che si aggiunge e ciò che non cambia per la consegna RC5.2.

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


---

## 8. Firma audiovisiva e processo: cosa la 3.7.5.3 aggiunge (e cosa NO)

La 3.7.5.3 consolida Fase 0 → Modulo A → RC5 → RC5.1 → RC5.2 applicando P1–P8
(`12_PROPOSTA_PACCHETTO_CORRETTIVO_RC5.2.md`). Punti coerenti col protocollo
esterno dichiarato a ChatGPT:

1. **Nessun nuovo campo JSON e nessuna semantica cambiata.** Il protocollo resta
   `kora-reel/2` con `audio.firma_vocale` invariato; la firma è l'asset
   istituzionale approvato (SHA-256 `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`,
   `testo` «Kora. The Art of Being.», `profilo` `brando`, `velocita` 0.88,
   `impronta_parametri` `e55e558908a6f07250d065ee52a24dba`). Nessuna sintesi.
2. **Tracciabilità**: ogni render dichiara in `manifest_core.json` il timeline
   core e le **impronte** degli input (clip, PNG, mix audio) con `input_precheck`
   e l'esito della stabilità; `render_graph.json` registra `identita_processo`
   (pid, job, hostname, avviato/terminato, durata) e il comando `-nostdin`.
   Questi artefatti non sono campi del protocollo: sono prodotti del processo.
3. **Integrità a monte del montaggio**: input pre-misurati e byte-identici,
   PNG esistenti e non vuoti, mix con sonda all'avvio; incoerenza → errore
   nominato **prima** che ffmpeg parta; nessuna correzione del piano.
4. **Lock di produzione esteso** (clip → montaggio → anteprima → export): un
   secondo ciclo sullo stesso progetto è rifiutato con errore nominato; il lock
   non viene mai rimosso automaticamente.
5. **Duplicazione validata**: i riferimenti assoluti del progetto duplicato sono
   ri-derivati con classificazione e riverifica (mai sostituzioni indiscriminate);
   il sorgente non viene toccato; l'originale protetto da integrità.
6. **QC invariato**: il QC della 3.7.5.2 resta identico; nessun allentamento,
   nessun `KORA_ACCETTA_CLIP_INCOMPLETE`.
7. **Comportamento ignoto**: campi ignoti vengono ignorati (come prima); la
   specifica non richiede feature dei Moduli B/C/D e non ne ammette l'invio.

## 9. Conformità dichiarata (3.7.5.3)

| area | protocollo documentato | implementato in 3.7.5.3 |
|---|---|---|
| `audio.firma_vocale` (`attiva`/`disattivata`/`non_specificata`) | sì | sì, invariato (A.12: al volo, nessuna migrazione) |
| `GET /api/projects/{id}/firma` | sì | sì |
| `PATCH /api/projects/{id}/firma` | sì | sì |
| `GET /api/brand/firma/libreria` | sì | sì (istituzionale non registrabile come importazione) |
| `audio_mix.signature/firma` e `obsoleto` | sì | sì |
| `input_precheck` / `render_graph.identita_processo` | prodotto, non protocollo | sì (RC5.2) |
| `manifest_core.json` con impronte e `revisioni` | prodotto, non protocollo | sì (per l'export) |
| Moduli B/C/D | **non** documentati in questa specifica | **non** implementati |

**Compatibilità verso l'indietro:** un JSON valido 3.7.5.1 o
3.7.5.2 si importa identico; `abilitata: false` resta una disattivazione esplicita;
`abilitata: true` un'accensione; il blocco assente resta la scelta predefinita del
brand. I progetti esistenti nel database non vengono riscritti né migrati.

*Riferimenti: `SPEC_JSON_3.7.5.2.md` (superseded, contenuto §1–§7 incorporato),
`12_PROPOSTA_PACCHETTO_CORRETTIVO_RC5.2.md` (P1–P8), `17_IMPLEMENTAZIONE_APPLICATA_RC5.2.md`.*
