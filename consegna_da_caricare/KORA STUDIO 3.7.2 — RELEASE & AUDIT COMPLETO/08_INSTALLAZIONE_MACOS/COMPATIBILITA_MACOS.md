# COMPATIBILITÀ macOS DELLO SCRIPT — esito della verifica

**Verifica fatta il 19/11/2026 su `aggiorna_kora_3.7.2.sh`** (SHA-256 del file consegnato:
vedi `ALLINEAMENTO_RELEASE.md`, sezione «Lo script»). Ambiente di prova: Linux con
installazione simulata; **macOS non è disponibile qui** e questo documento dice, riga
per riga, cosa è stato verificato nel codice, cosa è stato provato davvero e cosa no.

## 0. Il difetto che il collaudo reale ha trovato (e che qui non si era visto)

**Prima esecuzione sul Mac dell'utente, 14/12/2026 20:08, macOS 15.8.1, bash 3.2.57:**

```
1b/12 Ambiente   PASS macOS · 15.8.1 · x86_64
                 WARN Bash 3.2.57 · 3.2 di sistema: lo script è scritto per funzionare anche così
                 PASS Distacco del backend · setsid assente (normale su macOS): uso nohup + disown
                 PASS Python 3.12.10 · PASS ffprobe 8.0.1 · PASS ffmpeg 8.0.1
4/12 Dati        PASS (vault 55 file · progetti 3 · firma sonora 2 file)
5/12 Backup      PASS KORA_backup_3.7.2_20261214-200800
6/12 Pacchetto   ← qui si è fermato: «line 367: ZIP_NOME?: unbound variable»
```

**Causa.** Riga 367:

```bash
info "scarico $ZIP_NOME…"          # «…» è un carattere UTF-8 (E2 80 A6)
```

La bash **3.2** di macOS, leggendo `$ZIP_NOME` seguito immediatamente da un carattere
non ASCII, **ingloba quei byte nel nome della variabile**: cerca `ZIP_NOME<E2><80><A6>`,
non lo trova e, con `set -u`, si ferma con «unbound variable» — su una variabile che
esiste ed è valorizzata alla riga 36. `ZIP_NOME?` nell'output è il byte mangiato,
stampato come `?` dal Terminale.

**Perché non si era visto nella sandbox.** Tutti i collaudi precedenti usavano
`--da-zip`, che salta la funzione `scarica()`: la riga 367 era **l'unica** del file
con quella sequenza, e non veniva mai eseguita. Il difetto era nel ramo che su macOS
prende sempre chi lo lancia senza `--da-zip`.

**Correzione.**

```bash
info "scarico ${ZIP_NOME} ..."     # graffe + tre punti ASCII
```

Le graffe chiudono il nome in modo esplicito (immune al byte successivo) e i tre punti
ASCII tolgono il carattere multi-byte: il difetto non può ripresentarsi anche
riscrivendo il messaggio. Controllo aggiunto: scansione automatica di **tutte** le
occorrenze di `$VAR` seguite da un carattere non ASCII nei tre file della consegna
(`aggiorna_kora_3.7.2.sh`, `diagnosi_firma_sonora.py`, `tools/collaudo_teaser_originale.py`).
Esito dopo la correzione: **0 casi** (prima: 1, la riga 367).

**Collaudo del ramo che aveva fallito** — per la prima volta eseguito:
`scarica()` è stata provata con un `curl` sostitutivo che, alla richiesta verso
`drive.usercontent.google.com`, consegna il pacchetto ufficiale locale (Drive non è
raggiungibile dalla sandbox). Percorso completo, non solo la riga:

```
6/12 Pacchetto ufficiale   ·  scarico KORA_Studio_Light_3.7.2_installer.zip ...
7/12 Integrità             PASS SHA-256 conforme al pacchetto ufficiale · 969af76ae36a5b51…
8/12 Sostituzione          PASS
10/12 Conservazione        PASS .env · PASS Vault 1 · PASS Progetti 1 · PASS Firma sonora 2 file
                           PASS Voice ID e parametri della firma intatti · PASS identità sonora
                           PASS Cartesia conservata
11/12 Avvio staccato       PASS (nohup + disown) · risposta in 2 s
12/12 Verifiche finali     PASS backend · PASS pannello · PASS endpoint · PASS ffprobe

RIEPILOGO: PASS 27 · FAIL 0 · WARN 2      (exit 2)
```

Rollback riprovato dopo quell'aggiornamento: codice tornato a 3.7.1, firma e dati
intatti, exit 0.

**Dove il difetto NON ha fatto danni.** Si è fermato al passo 6, **prima** della
sostituzione dell'applicazione (passo 8): sul Mac l'installazione è rimasta **3.7.1**,
`kora_data`, `.env` e firma non sono stati toccati. L'unico effetto collaterale è un
backup in più in `~/KORA_backup_3.7.2_20261214-200800` (innocuo, si può cancellare).

**Lezione registrata.** Un collaudo che salta un ramo (`--da-zip`) non collauda quel
ramo: la funzione di download è ora provata a ogni revisione, con il pacchetto locale
al posto della rete.

## 1. `setsid` — il secondo difetto, trovato leggendo il codice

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
4. **Il download reale da Google Drive**: dalla sandbox Drive non è raggiungibile.
   Sul Mac dell'utente il download **ha risposto**, ma con una **pagina web di 918.700 byte**
   invece dell'archivio («troppi download recenti» di Drive, dopo tre scaricamenti ravvicinati).
   Lo script se ne accorge: `FAIL Pacchetto troppo piccolo · 918700 byte: è una pagina web,
   non l'archivio`, e stampa i tre passi da fare (apri il link, scarica dal browser, rilancia
   lo stesso comando). Da questa revisione il pacchetto viene anche **cercato in `~/Downloads`
   e sul Desktop**, comprese le copie rinominate dal browser (`… (1).zip`), con l'impronta
   SHA-256 verificata come sempre: verificato con un file `(1).zip` reale → PASS 23 · FAIL 0. Il ramo
   di download è però **eseguito** con il pacchetto ufficiale consegnato al posto della
   risposta di Drive (curl sostitutivo): passo 6, 7, 8 e seguenti tutti PASS. Se sul Mac
   Drive rispondesse con una pagina HTML (invece dell'archivio), lo script se ne accorge
   (`Pacchetto troppo piccolo`, forse una pagina HTML) e indica di usare `--da-zip`.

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

RIEPILOGO: PASS 27 · FAIL 0 · WARN 2   (dopo la correzione della riga 367, ramo di download incluso)
```

Log integrali in `evidenze_collaudo/`: `collaudo_scarica_da_drive_e_conservazione.log`
(percorso completo, download compreso) e `collaudo_rollback_simulato.log`.
