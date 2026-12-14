# COMPATIBILITÀ macOS DELLO SCRIPT — esito della verifica

**Verifica fatta il 19/11/2026 su `aggiorna_kora_3.7.2.sh`** (SHA-256 del file consegnato:
vedi `ALLINEAMENTO_RELEASE.md`, sezione «Lo script»). Ambiente di prova: Linux con
installazione simulata; **macOS non è disponibile qui** e questo documento dice, riga
per riga, cosa è stato verificato nel codice, cosa è stato provato davvero e cosa no.

## 1. `setsid` — il difetto vero, trovato e corretto

Il comando era:

```bash
nohup setsid bash "$CARTELLA/start.sh" >"$LOG_SERVER" 2>&1 &
```

**Su macOS `setsid` non esiste** (non è in `/usr/bin`, non è in BSD base). Con
`set -uo pipefail` e senza `-e` lo script non moriva, ma il comando falliva e il
backend non partiva: al passo 11 si sarebbe visto `FAIL Backend non risponde entro
90 s` e sarebbe scattato il rollback automatico — un aggiornamento perfettamente
valido annullato per un comando assente.

**Correzione** — una funzione, nessuna dipendenza nuova:

```bash
avvia_staccato() { # log comando...
  local log="$1"; shift
  if command -v setsid >/dev/null 2>&1; then
    nohup setsid "$@" </dev/null >"$log" 2>&1 &
  else
    nohup "$@" </dev/null >"$log" 2>&1 &
  fi
  STACCATO_PID=$!
  disown "$STACCATO_PID" 2>/dev/null || true
  sleep 0.3
  if ! kill -0 "$STACCATO_PID" 2>/dev/null; then
    esito FAIL "Il backend non è rimasto attivo" "log: $(abbrevia "$log")"
    return 1
  fi
  return 0
}
```

`nohup` c'è su macOS, `disown` è un builtin di bash (presente anche nella 3.2), e il
controllo `kill -0` dopo 0,3 s distingue «partito e staccato» da «morto subito»: senza
quel controllo un processo che muore all'istante verrebbe dichiarato avviato.

**Come è stato provato** (senza Mac, ma non solo leggendo il codice):

| Prova | Comando | Esito |
|---|---|---|
| ramo **senza** `setsid` (quello di macOS) | `PATH=/tmp/fakebin bash /tmp/prova.sh` con un PATH che contiene solo `bash`, `nohup`, `sleep`, `env`, `kill` | processo **vivo dopo l'uscita della shell madre** (pid 3817, `ppid` 1) |
| ramo **con** `setsid` (Linux) | stessa funzione, PATH completo | processo staccato: `ppid` 1, **gruppo di processi proprio** (pid 3829, pgid 3829) |

La funzione è la stessa nei due casi: cambia solo la prima riga.

## 2. Bash 3.2 (`/bin/bash` di macOS)

| Costrutto | Presente? | Nota |
|---|---|---|
| `${var,,}` / `${var^^}` | no | non usati |
| `${var/#modello/sostituzione}` | **era presente** in 6 punti | **rimosso**: sostituito dalla funzione `abbrevia()` che usa `${1#"$HOME"/}`, valida dalla bash 2 |
| `mapfile` / `readarray` | no | — |
| `declare -A` (array associativi) | no | — |
| `local -n` (nameref) | no | — |
| `&>>`, `|&`, `;;&` | no | — |
| `disown <pid>` | sì, ma con `2>/dev/null || true` | bash 3.2 accetta solo job spec, non pid: se fallisce, `nohup` ha già fatto il suo lavoro |
| `[[ ]]`, `$(( ))`, `local`, `case`, `printf` | sì | compatibili |

Verifica eseguita: scansione statica dei costrutti bash≥4 (`grep` su tutti i pattern
noti) → **nessun riscontro**; `bash -n` sullo script → sintassi valida.

## 3. Comandi BSD di macOS

| Comando | Come è usato | Su macOS |
|---|---|---|
| `tar -czf/--exclude/-tzf` | backup e verifica archivi | bsdtar supporta `--exclude` e `-tzf` |
| `shasum -a 256` | impronte | c'è; lo script ha anche il ramo `sha256sum` |
| `stat` | **non usato** | (evitato: `-f` su BSD, `-c` su GNU) |
| `sed -i` | **non usato** | (evitato: BSD richiede `-i ''`) |
| `xargs -r` | **non usato** | (`-r` non esiste su BSD) |
| `realpath` / `readlink -f` | **non usati** | (evitati) |
| `grep -oE` | lettura versione e commit | BSD grep li supporta |
| `pgrep -f`, `lsof -ti tcp:PORTA` | chiusura processi | presenti su macOS |
| `mktemp -d "$TMPDIR/…XXXXXX"` | cartella di lavoro | template con `X` finali: corretto |
| `sleep 0.5` | attese | BSD sleep accetta i decimali |
| `date +%Y%m%d-%H%M%S` | marca temporale | identico |
| `python3 -m venv` / `-m pip` | dipendenze | corretti anche su 3.12 |

## 4. Percorsi con spazi

Ogni espansione di percorso è fra virgolette doppie (verificato a mano su tutte le
occorrenze di `$CARTELLA`, `$DATI`, `$BACKUP_DIR`, `$ZIP_FILE`, `$LOG_SERVER`,
`$LAVORO`). Il percorso dell'utente — `/Users/rapace/Documents/Kora Studio Light` —
contiene **due** spazi, ed è quello su cui girano i collaudi simulati (`/tmp/sim_kora`
non li contiene: è un limite dichiarato, vedi § 8). Il comando di installazione
avvolge il percorso fra virgolette semplici.

## 5. Python 3.12.10

- Lo script cerca `python3.12`, poi `python3.11`, poi `python3` (`python_scelto`).
- `venv` viene creato con l'interprete trovato e la versione stampata nel passo
  «Ambiente».
- `pip install -r kora_studio/requirements_kora.txt`: 15 pacchetti, tutti con wheel
  per macOS arm64 e 3.12 (nessun build da sorgente, nessun Rust).
- Provato qui con Python **3.11.2** (l'unico presente): la stessa catena
  `venv → pip → import fastapi, uvicorn, PIL, yaml` è passata. **3.12.10 non è stato
  provato**: è l'unico punto di questa sezione che resta dichiaratamente non eseguito.

## 6. FFmpeg e FFprobe già presenti

Lo script **non li installa** e non li sostituisce: li cerca con `command -v` e li
riporta nel passo «Ambiente» (versione) e al passo 12 (`ffprobe disponibile`). Se manca
`ffprobe` avvisa (`brew install ffmpeg`) senza bloccarsi: l'aggiornamento del codice
non dipende dal media tool. Provato con `ffprobe 4.0.2` e `ffmpeg 9.0.2` presenti:
`PASS ffprobe · ffprobe version 4.0.2-static`.

## 7. Configurazione Cartesia, Voice ID, firma sonora

Prima di toccare qualunque file lo script **censisce**, e dopo la sostituzione
**verifica**:

| Cosa | Come | Esito nel collaudo |
|---|---|---|
| `.env` (chiave Cartesia compresa) | SHA-256 prima/dopo | `PASS .env e credenziali intatti` |
| presenza della chiave Cartesia | `grep -qi CARTESIA_API_KEY` — il **valore non viene mai letto né stampato** | `PASS Configurazione Cartesia conservata` |
| Voice ID e parametri dell'asset della firma | SHA-256 di `kora_data/brand/sonic_signature/meta.json` prima/dopo | `PASS Voice ID e parametri della firma intatti` |
| profilo/identità sonora | SHA-256 di `kora_data/brand/identita_sonora.json` | `PASS Configurazione dell'identità sonora intatta` |
| file della firma | conteggio file nella libreria | `PASS Firma sonora conservata · 2 file` |
| Vault, progetti, database | conteggi prima/dopo | `PASS Vault conservato`, `PASS Progetti conservati` |

Questi controlli sono stati aggiunti in questa revisione: prima esistevano solo per
`.env`, Vault, progetti e numero di file della firma — **non** per il Voice ID, che
vive dentro `meta.json`. Se l'aggiornamento avesse riscritto quel file, la firma
sarebbe rimasta sul disco ma con un altro Voice ID, e il Reel avrebbe rigenerato
l'audio (una chiamata Cartesia) senza che nessuno se ne accorgesse.

## 8. Backup e rollback

Invariati nella sostanza, riprovati dopo le modifiche:

| Prova | Esito |
|---|---|
| Backup con archivio rileggibile + presenza di `kora_studio/api/app.py` | PASS |
| Backup impossibile (`HOME` in sola lettura) | `FAIL Backup: cartella non creabile` → **exit 1**, nessun file toccato (hash del codice identico prima e dopo) |
| Rollback dal backup | codice 3.7.2 → 3.7.1, `.env`, `kora_data` e firma intatti |
| Archivio corrotto | `FAIL unzip -t fallito`, exit 1 |
| SHA-256 diverso | `FAIL SHA-256 diverso dal pacchetto ufficiale`, exit 1 |

## 9. Cosa resta non provato (dichiarato, non nascosto)

1. **L'esecuzione su un Mac vero**: nessun macOS disponibile. Le parti specifiche
   (`sw_vers`, Gatekeeper, `lsof` reale, bash 3.2 di sistema) sono scritte per
   funzionare, ma non sono state eseguite lì.
2. **Python 3.12.10**: provato 3.11.2.
3. **Percorso con spazi**: nei collaudi il percorso simulato è `/tmp/sim_kora`. Il
   percorso vero dell'utente ha due spazi; le virgolette sono state controllate una
   per una, ma non eseguite.
4. **Il download da Google Drive** dal Mac: qui la rete verso Drive non è raggiungibile;
   è provato il percorso `--da-zip`.

## 10. Riepilogo del collaudo con lo script corretto

```
1/12 Installazione            PASS
1b/12 Ambiente                WARN Sistema non macOS (Linux) · PASS Python · PASS ffprobe · PASS ffmpeg
2/12 Versione installata      PASS 3.7.1
3/12 Chiusura processi        PASS
4/12 Dati utente              PASS (.env, vault, progetti, firma, db)
5/12 Backup verificato        PASS
6-7/12 Pacchetto              PASS SHA-256 · PASS commit · PASS versione
8/12 Sostituzione             PASS
9/12 Dipendenze               PASS
10/12 Conservazione dati      PASS .env · PASS Vault · PASS Progetti · PASS Firma
                              PASS Voice ID e parametri · PASS identità sonora · PASS Cartesia
11/12 Avvio staccato          PASS (nohup+disown su macOS, setsid se c'è) · risposta in 1 s
12/12 Verifiche finali        PASS HTTP 200 backend · PASS pannello · PASS endpoint · WARN versione non esposta · PASS ffprobe

RIEPILOGO: PASS 24 · FAIL 0 · WARN 3
```

Log integrale: `evidenze_collaudo/collaudo_positivo_macos_compat.log` e
`evidenze_collaudo/solo_verifica_conservazione.log`.
