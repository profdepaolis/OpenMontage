# KORA STUDIO LIGHT 3.7.1 — aggiornamento automatico da Terminale (macOS)

Questo documento descrive **esattamente** cosa fa `aggiorna_kora_3.7.1.sh`: la procedura
usata per le distribuzioni precedenti (`aggiorna_kora.sh`), portata a 3.7.1 con i
controlli richiesti e un riepilogo PASS/FAIL finale.

- Pacchetto ufficiale: `KORA_Studio_Light_3.7.1_installer.zip`
  (Drive `1ZBOGx81Jr3ZB9mRRcEXGIulYgPbgMqGF`)
- MD5 dichiarato del pacchetto: `c0fef0ba785647b53ac3470df2bcbadc`
- Commit di riferimento: `22f716d`, `b187155`
- Aggiornatore: `aggiorna_kora_3.7.1.sh`
- Collaudo: sandbox Linux con installazione 3.7.0 simulata (dettagli in fondo)

## 1. Il comando unico

```bash
curl -fsSL "https://raw.githubusercontent.com/profdepaolis/OpenMontage/cb42408/aggiorna_kora_3.7.1.sh" \
  -o /tmp/aggiorna_kora_3.7.1.sh \
  && echo "376882c5658b560d45042267b5ee572b3cdc4d79b8ff63fb3cdf569f7c2c8b4f  /tmp/aggiorna_kora_3.7.1.sh" \
     | shasum -a 256 -c - \
  && bash /tmp/aggiorna_kora_3.7.1.sh
```

Lo script è nel repository pubblico (commit `cb42408`, file `aggiorna_kora_3.7.1.sh`,
45 362 byte, SHA-256 `376882c5…c8b4f`): se il controllo di integrità non torna, il comando
si ferma prima di eseguire qualsiasi cosa. La stessa copia è nella cartella Drive della
distribuzione 3.7.1 e, dopo il primo aggiornamento, dentro l'installazione
(`aggiorna_kora_3.7.1.sh` e `aggiorna_kora.sh`).

Se il download da Drive richiede l'accesso, lo script **non aggira nulla**: si scarica il
pacchetto dal browser e si rilancia con
`bash /tmp/aggiorna_kora_3.7.1.sh --da-zip "$HOME/Downloads/KORA_Studio_Light_3.7.1_installer.zip"`.
Se invece il pacchetto è già in `~/Downloads` o sul Desktop, l'aggiornatore lo usa da solo
(senza scaricare niente).

## 2. Cosa fa, nell'ordine

| Passo | Azione | Se qualcosa non va |
|---|---|---|
| 1 | Cerca l'installazione in `~/Documents`, `~/Documenti`, Desktop, `~/Kora Studio Light`, `/Applications`, cartella corrente | si ferma, indica `--cartella` |
| 2 | Legge la versione da `kora_studio/api/app.py` e da `kora_data/installed_version.txt` | procede in modo conservativo |
| 3 | Chiude i processi KORA (porta + riga di comando dell'installazione): `TERM`, attesa 10 s, poi `KILL` | segnala i PID residui |
| 4 | Elenca `kora_data/`, `vault/`, `projects/`, `brand/`, `voices/`, `sound_library/`, `backups/`, `cache/`, `exports/` con i conteggi, e verifica la presenza di `.env` e `.kora_master.key` (contenuti mai letti) | — |
| 5 | Backup in `~/KORA_backup_3.7.1_<data-ora>/`: `app.tar.gz` (applicazione, senza `kora_data` né `.venv`), `dati.tar.gz` (kora_data senza `backups/` e `cache/`), copia di `.env`, `.kora_master.key`, `identita_sonora.json`, `MANIFEST.txt` con md5 e comandi di ripristino. Ogni archivio viene riaperto (`tar -tzf`) per verificarlo | si **ferma** senza toccare nulla |
| 6 | Usa il pacchetto già in `~/Downloads`/Desktop, oppure `--da-zip`, oppure lo scarica da Drive (poi con il link di conferma) | indica il rimedio, non aggira l'autorizzazione |
| 7 | Verifica che sia uno ZIP vero (`unzip -t`), che non sia una pagina HTML e che l'**MD5** coincida con `c0fef0ba…` | si ferma: nessun file modificato |
| 8 | Estrae in una directory temporanea (`mktemp -d`) | si ferma |
| 9 | Controlla la struttura: `setup.sh`, `start.sh`, `verifica.sh`, `api/app.py`, `frontend/out/index.html`, `requirements_kora.txt`, font, `text_contrast.py`, `sonic_signature.py`, `voiceover_auto.py`, `identita_sonora.html`, e che la versione dichiarata sia `3.7.1` | si ferma |
| 10 | Sostituisce `kora_studio/`, `assets/kora/`, `docs/`, `tests/`, aggiorna `demo/` senza cancellare file tuoi, copia gli script di primo livello. **Mai** `kora_data/`, `.venv/`, `.env`, `.kora_master.key`. Installa se stesso come `aggiorna_kora.sh` (il pacchetto contiene la 3.6.23: non la copia) | rollback automatico all'istante |
| 11 | Esegue `setup.sh` (venv, dipendenze, FFmpeg/FFprobe, seed, doctor) e poi verifica gli import; se manca qualcosa installa **solo** quei pacchetti | errori non bloccanti riportati come WARN |
| 12 | Controlla davvero `python3`, il Python del `.venv`, Node.js, FFmpeg e FFprobe (`-version`, non la presenza del file) | FFmpeg/FFprobe mancanti = FAIL con `brew install ffmpeg` |
| 13 | Verifica che `.env` abbia lo stesso md5 di prima, che la chiave locale, il Brand Profile, i loghi/font, la firma sonora e `identita_sonora.json` siano intatti | `.env` diverso = FAIL con la copia nel backup |
| 14 | Avvia `start.sh` sulla porta 8020 (o `KORA_PORT`), attende `/api/health` fino a 60 s | rollback automatico + log del server |
| 15-19 | Verifica versione, `/api/health`, `/` (frontend), `/motori`, DB (`PRAGMA integrity_check`), conteggi progetti/asset/Vault prima-dopo, `/api/impostazioni/motori-voce` (Cartesia pronta e motivo), `/identita-sonora`, `/api/brand/firma`, `/api/brand/palette`, firma esistente riusata | ogni controllo ha PASS/FAIL/WARN |
| 19b | Prova l'importatore JSON su un'**istanza separata** con `KORA_DATA_DIR` temporaneo e la ferma subito: nessun progetto viene creato nei tuoi dati | FAIL se l'import non risponde |
| 20 | Apre il browser su `http://127.0.0.1:8020` (tranne `--no-browser`) e stampa il riepilogo PASS/FAIL, con versione, percorso del backup e comando di rollback | codice di uscita 0 solo senza FAIL |

## 3. Cosa non viene mai toccato

Database (`kora_data/kora_studio.db`), `kora_data/` intera, Media Vault, progetti,
materiali, profili vocali e pesi TTS, configurazione Cartesia e credenziali dei provider
(`.env`, `.kora_master.key`, tabella `providers`), Brand Profile, loghi e font originali,
preset e preferenze, audio già generati, cache, `identita_sonora.json` e gli asset della
firma sonora.

Regole rispettate dallo script:

- nessuna credenziale stampata: la chiave Cartesia non viene letta; lo stato arriva dal
  campo `disponibilita.cartesia` dell'app, che riporta solo «pronta / non pronta» e il motivo;
- nessuna cancellazione irreversibile: gli alberi sostituiti finiscono in una cartella
  temporanea, `kora_data` non viene mai spostata né cancellata (nemmeno col rollback dei
  dati, che la sposta accanto con un nome datato);
- nessun `sudo`, nessun `chmod` di sistema, nessun `xattr`, nessuna modifica alle
  impostazioni di sicurezza di macOS;
- nessuna chiamata Cartesia a pagamento: nessuna sintesi, nessun `POST` di generazione;
- nessuna nuova firma sonora se l'asset esiste già: viene solo contato e riusato.

## 4. Rollback

Automatico: se la copia dei file non riesce, se la versione non risulta 3.7.1 o se il server
non parte, lo script ripristina `app.tar.gz` prima di uscire, con `kora_data` intatta.

Manuale:

```bash
bash "$HOME/Documents/Kora Studio Light/aggiorna_kora.sh" --rollback
# oppure indicando un backup preciso
bash "$HOME/Documents/Kora Studio Light/aggiorna_kora.sh" --rollback "$HOME/KORA_backup_3.7.1_20261119-101500"
# solo se serve davvero tornare anche ai dati (la kora_data attuale viene spostata, non cancellata)
bash "$HOME/Documents/Kora Studio Light/aggiorna_kora.sh" --rollback --ripristina-dati
```

Il rollback estrae il backup in una cartella di servizio **prima** di toccare
l'installazione: se l'archivio è rotto, non succede nulla. Poi sostituisce
`kora_studio/`, `assets/`, `docs/`, `tests/`, `demo/` e gli script di primo livello, lasciando
al loro posto `kora_data/`, `.venv/`, `.env` e la chiave locale. Ogni backup riporta in
`MANIFEST.txt` i propri md5.

## 5. Opzioni

```
--cartella DIR      installazione da aggiornare (se non viene trovata da sola)
--da-zip FILE       usa un pacchetto già scaricato (stesso controllo md5)
--porta N           porta del server (predefinita 8020, oppure KORA_PORT)
--solo-verifica     nessuna modifica: solo controlli (utile per un check periodico)
--no-avvio          aggiorna e verifica, senza avviare il server
--no-browser        non apre il browser
--rollback [DIR]    ripristina l'installazione precedente
--ripristina-dati   insieme a --rollback, ripristina anche kora_data (spostandola, non cancellandola)
-h | --help
```

## 6. Collaudo eseguito (e limiti dichiarati)

Prove in sandbox Linux, con un'installazione 3.7.0 **simulata**: `kora_data` con 41 file
nel Vault, 14 asset nel database, 1 progetto su disco, Brand Profile, `.env` con chiavi
finte, `.kora_master.key`, un `kora_sonic_signature.wav` e `identita_sonora.json`, `.venv`
completo con FFmpeg/FFprobe. Pacchetto ricostruito con `tools/pack_kora.py` e md5 sostituito
solo nella copia di prova.

| Prova | Esito |
|---|---|
| Aggiornamento completo 3.7.0 → 3.7.1 | **40 PASS · 0 FAIL · 0 WARN**, uscita 0 |
| Dati dopo l'aggiornamento | Vault 41 → 41 file, asset 14 → 14, progetti 0 → 0, firma 1 → 1, `.env` md5 invariato |
| Rilancio quando è già 3.7.1 | riconosce la versione e passa a sola verifica: **25 PASS · 0 FAIL** |
| Pacchetto preso da `~/Downloads` (senza download) | riconosciuto e usato: aggiornamento riuscito |
| MD5 sbagliato | interrotto prima di toccare i file, versione resta 3.7.0, uscita 1 |
| File non ZIP (2 KB casuali) | «file troppo piccolo… è una pagina HTML»: nessun file modificato |
| Installazione inesistente (`--cartella`) | si ferma al passo 1 con il comando corretto da usare |
| `--rollback` | codice e script riportati a 3.7.0, `kora_data` intatta (64 file), `.env` intatto |
| `--solo-verifica` con server attivo | 25 controlli, nessuna scrittura, nessun processo residuo |

Cosa **non** è stato collaudato, e quindi non viene dichiarato:

- l'esecuzione su un **Mac reale** (le prove sono su Linux: `open`, `md5 -q`, `lsof` e i
  percorsi macOS restano da vedere sul campo; lo script li gestisce, ma non li ho eseguiti);
- il download da Drive con `curl`: in sandbox la rete non raggiunge Drive, quindi la prova
  ha usato `--da-zip` e la cartella `~/Downloads`. Il md5 del pacchetto caricato
  (75 072 076 byte) è quello dichiarato;
- la generazione reale della firma sonora Cartesia (nessuna chiave, e comunque lo script
  non la richiede mai).

Nota sull'unica riga fuori posto nel riepilogo: `setup.sh` del pacchetto dichiara al suo
interno la versione `3.6.23` e la scrive in `kora_data/installed_version.txt`. Il pacchetto
è già consegnato e non viene ricostruito, quindi lo script lo dice apertamente e riscrive
subito dopo la versione vera, verificandola al passo 15.
