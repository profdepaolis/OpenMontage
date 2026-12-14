# PRONUNCIA INSODDISFACENTE NEL REEL — come distinguere le tre cause

L'utente ha segnalato che la firma, pur approvata sul suo Mac, «suonava male» nel
Reel esportato. Le cause possibili sono **tre**, e si distinguono con misure, non a
orecchio. Nessuna di queste verifiche è stata eseguita qui: richiedono l'asset
originale e il MP4 che l'utente ha ascoltato.

## Causa A — difetto dell'asset (la sintesi ha sbagliato la parola)

**Come si riconosce:** l'asset isolato, ascoltato da solo, contiene già l'errore.
Non dipende dal montaggio.

**Verifica:**

```bash
# ascolto dell'asset, senza musica e senza ducking
afplay ~/kora_data/brand/sonic_signature/*.wav      # macOS
```

```bash
# confronto con il testo dichiarato nella configurazione
python3 - <<'PY'
import json, pathlib
meta = json.loads(pathlib.Path.home().joinpath("kora_data/brand/sonic_signature/meta.json").read_text())
print("testo dichiarato:", meta.get("testo"))
print("profilo:", meta.get("profilo"), "voce:", meta.get("voice_id"))
print("approvato:", meta.get("approvato"), "file:", meta.get("file"))
PY
```

Se l'errore c'è qui, la correzione è **rifare la sintesi** (o caricare un asset
diverso): nessun intervento di montaggio lo risolve.

## Causa B — sovrapposizione o montaggio (l'asset è buono, il mix lo rovina)

**Come si riconosce:** l'asset è corretto da solo, ma nel Reel la firma si
sovrappone a musica, ambiente o voiceover, oppure entra tagliata.

**Verifica:**

```bash
# 1. la finestra della firma nel video: ultimi secondi della coda
ffmpeg -ss <durata-3> -i <reel>.mp4 -af "highpass=f=80,volume=2" coda.wav -y
ffprobe -v error -show_entries format=duration -of csv=p=0 coda.wav
```

```bash
# 2. la configurazione di montaggio effettivamente usata dal progetto
python3 - <<'PY'
from kora_studio.db.database import Database
from kora_studio.agents.director import KoraDirector
d = KoraDirector(db=Database())
for p in d.list_projects():
    prefs = p.get("preferences") or {}
    print(p["id"], prefs.get("firma_vocale") or prefs.get("reel_spec", {}).get("firma_vocale"))
PY
```

Si cerca: `ducking_musica` falso, `ingresso_secondi` troppo lungo (la firma
parte sopra la musica), `posizione` diversa da `outro`, volume della musica non
abbassato sotto la firma.

## Causa C — riuso di un asset diverso (nel Reel è finita un'altra firma)

**Come si riconosce:** l'impronta del file montato **non coincide** con quella
dell'asset approvato. Succede quando il progetto ha un override o quando la cache
contiene una firma vecchia.

**Verifica:**

```bash
python3 - <<'PY'
import hashlib, json, pathlib
from kora_studio.agents import sonic_signature
asset = sonic_signature.asset_attuale()
print("asset approvato:", asset and asset.get("file"))
print("impronta dichiarata:", (asset or {}).get("impronta"))
if asset:
    impronta = hashlib.sha256(pathlib.Path(asset["file"]).read_bytes()).hexdigest()[:16]
    print("impronta su disco:", impronta, "→", "COERENTE" if impronta == str(asset.get("impronta"))[:16] else "DIVERSA")
PY
```

Nel Reel esportato, il manifest (`kora_data/exports/<progetto>/manifest.json`,
campo `firma`) dice **quale file** è stato montato: se non è quello approvato, la
causa è C e la correzione è riallineare l'asset approvato e riesportare.

## Ordine di esecuzione consigliato

1. Causa A (5 minuti, non serve KORA): ascoltare l'asset isolato.
2. Causa C (1 minuto): confrontare l'impronta del manifest con quella approvata.
3. Solo se A e C sono escluse: Causa B, con la finestra della coda e la
   configurazione di montaggio.

## Cosa non è stato fatto

**Nessuna** di queste tre verifiche è stata eseguita durante l'audit: l'asset
approvato è sul Mac dell'utente e non è nella sandbox; il Reel che l'utente ha
ascoltato non è tra i file consegnati (il video in consegna è un altro export).
La procedura è quindi pronta e non eseguita — **BLOCKED**, non «risolta».
