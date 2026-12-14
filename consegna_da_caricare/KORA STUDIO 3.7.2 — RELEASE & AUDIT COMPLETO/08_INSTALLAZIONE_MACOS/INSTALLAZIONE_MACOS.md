# INSTALLAZIONE SU macOS — KORA Studio 3.7.2

> **Nessuna di queste istruzioni è stata eseguita su un Mac.** Sono state scritte leggendo il codice e
> verificate solo per sintassi (`bash -n`). L'audit è stato svolto su Linux: **l'installazione su Mac è
> PARTIAL al capitolo 14**, e non è stata fatta sul computer dell'utente perché il protocollo lo vieta
> prima della chiusura dell'audit.

## Requisiti

| | |
|---|---|
| macOS | 13 Ventura o successivo (Apple Silicon o Intel) |
| Spazio | ~4 GB (codice + `node_modules` + asset + video) |
| Python | 3.11 o 3.12 |
| Node | 20 LTS o successivo |
| FFmpeg | installato via Homebrew (obbligatorio: serve `ffprobe` vero) |
| Rete | solo per l'installazione delle dipendenze; il render funziona offline |
| Porta | **8020** (API + pannello) |

## Ordine dei passi

1. **Aprire il Terminale** in questa cartella (`cd` sulla cartella che contiene `installa_kora_3.7.2_macos.sh`).
2. **Rendere eseguibile lo script:** `chmod +x installa_kora_3.7.2_macos.sh`
3. **Eseguirlo:** `./installa_kora_3.7.2_macos.sh`
4. **Leggere l'output** fino alla riga `VERIFICA FINALE: OK`.
5. **Avviare:** `./start.sh` (oppure doppio clic su `Installa KORA.command` la prima volta).
6. **Aprire il browser** su `http://localhost:8020`.

Lo script **non** tocca `~/.kora` se contiene già dati: fa un backup datato prima di qualunque modifica.

## Cosa fa lo script (in ordine)

1. Controlla macOS, `python3`, `node`, `brew`, `ffmpeg`; si ferma con un messaggio chiaro se manca
   qualcosa, **senza installare nulla al posto dell'utente**.
2. Crea il venv `.venv` e installa `kora_studio/requirements.txt` + `requirements_kora.txt`.
3. `npm ci` (o `npm install` se non c'è il lockfile) nel frontend e `npm run build`.
4. Copia gli asset in `assets/` se assenti e **non li sovrascrive** se presenti.
5. Backup di `~/.kora/preferences.json` in `~/.kora/backup_AAAAMMGG-HHMM/` e **nessuna migrazione**:
   la 3.7.2 legge lo stesso `preferences_json` della 3.7.1.
6. Esegue la verifica (`verifica.sh`): import dei moduli, `ffprobe` funzionante, porta libera.
7. Stampa il riepilogo e l'istruzione di avvio.

## Se qualcosa va storto

| Sintomo | Cosa fare |
|---|---|
| `ffmpeg non trovato` | `brew install ffmpeg`, poi rilanciare |
| `porta 8020 occupata` | chiudere l'altra istanza o `KORA_PORTA=8021 ./start.sh` |
| `python3 troppo vecchio` | `brew install python@3.12` |
| `npm run build` fallisce | cancellare `kora_studio/frontend/node_modules` e rilanciare |
| il pannello non carica i font | verificare `assets/fonts/` (PlayfairDisplay, SpaceGrotesk) |

## Rollback

1. Fermare il processo (Ctrl+C nella finestra di `start.sh`).
2. `cp ~/.kora/backup_<data>/preferences.json ~/.kora/preferences.json`
3. Usare la cartella della 3.7.1: **non** c'è migrazione distruttiva, quindi tornare indietro non perde
   nulla; l'unica differenza è che i nuovi campi `tipografia` vengono ignorati dalla 3.7.1.

## Cosa non è stato verificato

- l'esecuzione reale dello script (mai su macOS);
- `npm run build` (nessun `node_modules` in questa sandbox);
- il comportamento di Gatekeeper sullo script (nessuna firma notarile).

Se lo script fallisce sul Mac dell'utente, il messaggio d'errore è progettato per dire **quale** passo è
fallito e **cosa** manca: incollarlo nel canale di lavoro è sufficiente per correggere.
