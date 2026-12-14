# INSTALLAZIONE E AGGIORNAMENTO SU macOS — KORA Studio 3.7.2

> **Nessuna di queste istruzioni è stata eseguita su un Mac**, e non va eseguita prima
> della chiusura dell'audit: l'aggiornamento **non** è stato applicato al computer
> dell'utente. Le prove sono su **Linux**, con un'installazione simulata nella stessa
> forma di quella reale (`08_INSTALLAZIONE_MACOS/evidenze_collaudo/`).

C'è **un solo** script, e questo è: `aggiorna_kora_3.7.2.sh`.
Il vecchio `installa_kora_3.7.2_macos.sh` è stato **rimosso**: chiedeva un repository
Git, citava un commit inesistente, lanciava `exec bash start.sh` e non si fermava se il
backup falliva.

## Dove si installa

```
/Users/rapace/Documents/Kora Studio Light     ← cartella dell'installazione
```

Lo script la cerca da solo (`~/Documents`, `~/Documenti`, Desktop, `~/Applications`,
poi una ricerca limitata). Se la trova in un altro punto, si indica con `--cartella`.

**Non serve Git.** L'installazione è una cartella di file: lo script non fa `pull`,
non cambia ramo, non tocca `.git` (se esiste, la ignora).

## Requisiti

| | |
|---|---|
| macOS | 13 Ventura o successivo (Apple Silicon o Intel) |
| Python | 3.11 o 3.12 |
| Node | 20 LTS o successivo (solo per ricostruire il pannello) |
| FFmpeg | `brew install ffmpeg` — serve `ffprobe` vero |
| Spazio | ~4 GB per l'installazione e i render |
| Porta | **8020** (API + pannello) |

## Passi, nell'ordine

```bash
# 0. scarica il pacchetto (dal link Drive ricevuto) e verifica l'impronta
shasum -a 256 ~/Downloads/KORA_Studio_Light_3.7.2_installer.zip
#    atteso: 9b36ed4e57e96464daede31f375b1b0a71548f71aaeb0153109e8035d7351b8c

# 1. mettiti nella cartella di questo documento
cd ~/Downloads/KORA_3.7.2   # dove hai scompattato il pacchetto documentale

# 2. sola verifica, nessuna modifica
bash aggiorna_kora_3.7.2.sh --solo-verifica

# 3. aggiornamento vero
bash aggiorna_kora_3.7.2.sh

# 4. se preferisci indicare il pacchetto a mano (senza download automatico)
bash aggiorna_kora_3.7.2.sh --da-zip ~/Downloads/KORA_Studio_Light_3.7.2_installer.zip
```

Alla fine lo script stampa il riepilogo con `PASS / FAIL / WARN`, il percorso del
backup e il comando di rollback. Il Terminale **torna disponibile**: il backend viene
avviato staccato (`nohup setsid`), non con `exec`.

## Cosa fa, passo per passo (i 12 passi dell'output)

| Passo | Cosa succede | Se fallisce |
|---|---|---|
| 1 | trova l'installazione | chiede `--cartella`, non indovina |
| 2 | legge la versione installata | avvisa, non blocca |
| 3 | chiude i processi KORA, in modo controllato | 1 |
| 4 | censisce `.env`, Vault, progetti, `kora_data`, firma | 1 |
| 5 | **backup completo e verificato** | **1 — non tocca nulla** |
| 6 | ottiene il pacchetto (download o `--da-zip`) | 1 |
| 7 | verifica `unzip -t`, **SHA-256** e **commit** | 1 |
| 8 | sostituisce l'applicazione, lascia `kora_data` ed `.env` | rollback automatico |
| 9 | dipendenze nel venv + import essenziali | rollback automatico |
| 10 | ricontrolla i dati (conteggi e impronta `.env`) | rollback automatico |
| 11 | avvia il backend **staccato** e attende `/api/health` | rollback automatico |
| 12 | HTTP 200 su `/`, `/api/tipografia/preset`, `ffprobe` presente | riporta e chiede il rollback |

## Codici di uscita

| Codice | Significato |
|---|---|
| `0` | tutto PASS |
| `1` | errore bloccante, installazione **non** modificata o ripristinata |
| `2` | PASS con avvisi (oggi: `/api/health` non espone la versione) |

## Se qualcosa va storto

| Sintomo | Cosa fare |
|---|---|
| `ffmpeg non trovato` | `brew install ffmpeg`, poi rilanciare |
| `porta 8020 occupata` | chiudere l'altra istanza (`lsof -i :8020`) o `KORA_PORT=8021 ./start.sh` |
| `Backup: cartella non creabile` | liberare spazio o cambiare `HOME`; **nulla** è stato modificato |
| `SHA-256 diverso dal pacchetto ufficiale` | il download è incompleto o alterato: riscaricare |
| `Commit del pacchetto diverso dalla release` | pacchetto sbagliato: usare quello con SHA `1b4ca8d1…` |
| il pannello non carica | guardare `kora_data/logs/aggiornamento_*.log` e `./verifica.sh` |

## Rollback

```bash
bash aggiorna_kora_3.7.2.sh --rollback "/Users/rapace/KORA_backup_3.7.2_AAAAmmgg-HHMMSS" \
     --cartella "/Users/rapace/Documents/Kora Studio Light"
```

Dettagli e cosa viene (e non viene) ripristinato: `ROLLBACK.md`.

## Cosa non è stato verificato, dichiarato

1. L'esecuzione **su macOS**: mai avvenuta.
2. Il download da Google Drive **dal Mac**: nella sandbox la rete è limitata; il
   percorso `--da-zip` è quello provato.
3. Gatekeeper sullo script: nessuna firma notarile; si esegue con `bash`, quindi non
   serve autorizzazione speciale.
4. `lsof` e `setsid`: usati dallo script, provati solo su Linux.
