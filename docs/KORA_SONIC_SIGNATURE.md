# KORA Sonic Signature — identità sonora del brand

**Versione:** 3.7.1 · 12 dicembre 2026
**Testo istituzionale:** «KORA. The Art of Being.»
**File nella libreria del brand:** `kora_data/brand/sonic_signature/kora_sonic_signature.<formato del motore>`

---

## 1. Cos'è (e cosa non è)

È un **elemento autonomo dell'identità audiovisiva KORA**: la voce che dice il nome e
il payoff. Non è un voiceover narrativo.

| | Voiceover narrativo | KORA Sonic Signature |
|---|---|---|
| Dice | il testo delle scene | solo «KORA. The Art of Being.» |
| Quando | durante il Reel | nella scena finale / a fine Reel |
| Se il Reel non ha voce | assente | **può comunque suonare** |
| Trascrizione/sottotitoli | sì (se richiesti) | **no**, mai automatici |
| Rigenerazione | per ogni copione | **solo** se cambiano testo o voce, o su richiesta |

---

## 2. Come si crea e si approva

1. KORA → **Identità sonora** (`/identita-sonora`).
2. Scegli il profilo Cartesia (consigliato **Brando**), controlla testo, velocità
   (0,98 di partenza: calma, non enfatica) e interpretazione.
3. **Genera / riusa**: se esiste già un asset con gli stessi parametri, KORA lo
   riusa e non chiama Cartesia (il pannello dice «chiamate a Cartesia: 0»).
4. **Ascolta** l'anteprima.
5. **Approva questa versione**: da questo momento l'asset è la firma del brand e i
   Reel la riusano.
6. In alternativa **Carica file**: se la firma è stata prodotta in studio, KORA la
   registra così com'è (WAV/MP3/M4A/FLAC/OGG), la misura e la marca come approvata.

L'impronta dei parametri è `SHA-256(testo | voice_id | modello | velocità | emozione | profilo)`:
se uno di questi cambia, l'asset non è più valido e va rigenerato.

---

## 3. Come si usa in un Reel

```json
"audio": {
  "firma_vocale": {
    "abilitata": true,
    "profilo": "brando",
    "testo": "KORA. The Art of Being.",
    "usa_asset_approvato": true,
    "posizione": "outro",
    "volume": 0.9,
    "ducking_musica": true,
    "ingresso_secondi": 0.2,
    "dissolvenza_musica_sec": 0.8
  }
}
```

- `usa_asset_approvato: true` → riuso, **zero** chiamate a Cartesia.
- `posizione: "outro"` → entra nella scena finale; `"fine"` → a fine Reel.
- `ducking_musica: true` → la musica scende a 0,45 con rampe di 0,8 s prima e dopo.
- Se la firma è più lunga dello spazio disponibile, il report propone l'estensione
  della scena finale (Δ in secondi). **La voce non viene mai accelerata.**

---

## 4. Collaudo Cartesia (da eseguire con una chiave autorizzata)

La chiave si inserisce **solo nel backend**: KORA → Provider AI → «Cartesia Voice API»,
oppure `CARTESIA_API_KEY` nell'ambiente dell'app. Non va mai incollata in chat, nei
report o su Drive.

1. KORA → **Motori** → Cartesia: incolla la chiave, salva.
2. **Verifica**: il pannello deve dire «Cartesia pronta (modello …, voce …)».
3. **Voci**: elenca le voci dell'account e assegna al profilo *brando* il Voice ID
   scelto (UUID). Nessun fallback implicito su un'altra voce.
4. **Anteprima**: in `Motori` genera una frase breve e ascoltala.
5. **Firma**: `Identità sonora` → Genera → Ascolta → Approva.
6. **Reel**: `python3 tools/render_reel_json.py --json …FINAL.json --materiali …`
   Il report deve contenere `"firma": {"montata": true, "riuso": true, "chiamate_api": 0}`
   a partire dal secondo Reel.

### Comandi di diagnostica (nessuna chiamata se la chiave manca)

```
python3 -m kora_studio.agents.cartesia_client --check
python3 -m kora_studio.agents.cartesia_client --list-voices
```

---

## 5. Cosa resta da fare per la versione definitiva del Teaser 01

1. Inserire la chiave Cartesia e il Voice ID del profilo *brando*.
2. `Identità sonora` → Genera → Ascolta → **Approva**.
3. Rilanciare la produzione sul JSON `KORA_Teaser_01_Il_Vento_v2_FINAL_25s.json`
   (outro esteso a 5 s per ospitare voce e dissolvenza):
   il QC passerà da `WARNING Firma sonora — richiesta ma non montata`
   a `PASS Firma sonora — montata in outro (…, asset riusato: sì)`.

Nessun altro intervento è necessario: testi, contrasto, montaggio e audio sono già
quelli definitivi.
