# REQUISITI E VERIFICA — macOS

## Prima di iniziare, sul Mac devono esserci

```bash
sw_vers -productVersion     # 13.0 o superiore
python3 -V                  # 3.11 o 3.12
node -v                     # v20 o superiore
ffmpeg -version | head -1   # qualsiasi versione recente con ffprobe
```

Se manca qualcosa:

```bash
brew install python@3.12 node@20 ffmpeg
```

## Verifica dopo l'installazione

```bash
cd <cartella della release>
./verifica.sh
```

Deve riportare, in ordine: moduli importabili, `ffprobe` funzionante, porta 8020 libera, asset presenti.

Controllo manuale, se `verifica.sh` non è disponibile:

```bash
source .venv/bin/activate
python3 -c "import kora_studio.api.app; print('API importabile')"
ffprobe -version | head -1
lsof -nP -iTCP:8020 -sTCP:LISTEN || echo "porta 8020 libera"
ls assets/kora/videos/ assets/fonts/
```

## Verifica che il motore tipografico sia attivo

```bash
curl -s http://localhost:8020/api/tipografia/prj_a9b30ccbb4 | python3 -m json.tool | head -40
```

Deve comparire `ruoli`, `limiti`, `testi`, `preset`, `stato`. Se compare `404`, l'id progetto è diverso:
chiederlo all'elenco progetti.

## Soglia di accettazione dell'installazione

| Controllo | Atteso |
|---|---|
| `python3 -c "import kora_studio.api.app"` | nessun errore |
| `ffprobe -version` | stampa una versione |
| `GET /api/tipografia/<id>` | JSON con ruoli e limiti |
| `GET /` (browser) | la pagina del pannello si apre |
| `./start.sh` | resta in ascolto senza traceback |

## Tempi attesi (stima, non misurati su Mac)

Installazione dipendenze Python 1–3 min · `npm ci` + build 2–5 min · verifica < 1 min. Il primo render
di un reel richiede alcuni minuti, come misurato su Linux (119,7 s nel collaudo).

## Cosa NON è stato verificato

Tutto ciò che riguarda l'esecuzione reale su macOS: lo script è stato controllato solo con `bash -n`,
il frontend non è stato compilato in questa sandbox, Gatekeeper non è stato provato. Il capitolo 14
della matrice è **PARTIAL** per questo motivo.
