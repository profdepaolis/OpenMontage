# 10 — Protocollo del collaudo reale sul Mac Intel (sotto supervisione di ChatGPT)

Questo documento è la procedura da eseguire **sulla tua macchina**, in ordine.
Ogni passo dice: comando, cosa deve apparire, cosa fare se non appare.
Nessun passo installa nulla da solo: l'installazione è sempre un comando che
scrivi tu, e ogni passo che scrive ha un rollback.

Riferimenti: pacchetto `KORA_3.7.5.1_aggiornamento_macOS_Intel.zip` (vedi
`09_PACCHETTO_DI_AGGIORNAMENTO_3.7.5.1.md` per impronta, byte e comandi di
verifica), specifica JSON `SPEC_JSON_3.7.5.1.md`, verifica sui progetti
esistenti `11_TEASER02_E_PROGETTI_ESISTENTI.md`.

> La 3.7.5 resta la **baseline stabile ufficiale** fino alla tua approvazione
> conclusiva. Fino a quel momento la 3.7.5.1 è «candidata»: il collaudo serve a
> decidere, non a confermare.

---

## 0. Prima di cominciare (5 minuti, nessuna scrittura)

```bash
# 1. non deve esserci un processo che scrive mentre aggiorniamo
lsof -nP -iTCP:8020 -sTCP:LISTEN
# se compare un PID: chiudi KORA dall'interfaccia, oppure
#   kill <PID>       (poi verifica che la porta sia libera)

# 2. il backup stabile che va protetto, e la sua impronta di partenza
ls -la ~/KORA_backup_3.7.5_20261218-222156
shasum -a 256 ~/KORA_backup_3.7.5_20261218-222156/codice.tar.gz

# 3. spazio libero (il backup completo ne vuole qualche GB)
df -h ~

# 4. versione installata adesso
grep -n 'VERSIONE = ' ~/Documents/Kora\ Studio\ Light/kora_studio/versione.py
```

**Atteso:** porta 8020 libera, backup stabile presente, versione `3.7.5`.
**Se manca il backup stabile**: fermati e dillo — è la copia da cui si torna
indietro, la 3.7.5 non è più ricostruibile dall'installazione corrente da sola.

Annota le due impronte (`shasum` del punto 2 e la versione): servono al passo 7.

---

## 1. Scarica il pacchetto e verifica che sia **quello** (nessuna scrittura)

Dal Drive, cartella ufficiale, scarica `KORA_3.7.5.1_aggiornamento_macOS_Intel.zip`
in `~/Downloads`. Poi:

```bash
cd ~/Downloads
shasum -a 256 KORA_3.7.5.1_aggiornamento_macOS_Intel.zip
wc -c < KORA_3.7.5.1_aggiornamento_macOS_Intel.zip
unzip -tq KORA_3.7.5.1_aggiornamento_macOS_Intel.zip | tail -1
```

**Atteso:** l'impronta e il numero di byte **identici** a quelli di
`09_PACCHETTO_DI_AGGIORNAMENTO_3.7.5.1.md`, e `No errors detected`.
**Se differiscono**: il download è incompleto o è un altro file — riscarica.
Non proseguire con un'impronta diversa.

---

## 2. Estrai e verifica le impronte **dentro** il pacchetto

```bash
cd ~/Downloads
unzip -q KORA_3.7.5.1_aggiornamento_macOS_Intel.zip
cd KORA_3.7.5.1_aggiornamento_macOS_Intel
shasum -a 256 -c SHA256SUMS | grep -v ': OK$' ; echo "esito: $?"
cat VERSIONE
```

**Atteso:** nessuna riga diversa da `OK` (il `grep -v` non stampa niente, esito
`1` perché non trova righe), `VERSIONE` = `3.7.5.1`.
**Se una riga non è OK**: il contenuto è danneggiato, fermati.

---

## 3. `--verifica`: fotografia dell'installazione (scrive solo un rapporto)

```bash
cd ~/Downloads/KORA_3.7.5.1_aggiornamento_macOS_Intel
bash aggiorna_kora_3.7.5.1.sh --verifica
```

**Atteso:** `PASS` su installazione, `.venv`, dipendenze, database
(`integrity_check`), firma sonora (se c'è), interfaccia compilata; una sezione
«Protezione del backup stabile 3.7.5» con l'impronta registrata; una sezione
«Stili importati nei progetti esistenti» con l'elenco dei progetti.

Exit code: `0` = tutto PASS · `2` = PASS con avvisi (normale: ffmpeg assente,
backend spento, firma non presente in questa cartella) · `1` = c'è un FAIL.

Il rapporto resta in `~/KORA_verifica_3.7.5.1_<data>.json`: allegalo a ChatGPT.

**Se compare un FAIL**: non proseguire. Un FAIL qui è quasi sempre `.venv`
assente/danneggiata, database non integro o campi di installazione mancanti;
l'aggiornamento si fermerebbe comunque allo stesso punto.

---

## 4. `--applica`: backup verificato + codice nuovo (scrive, ed è reversibile)

```bash
cd ~/Downloads/KORA_3.7.5.1_aggiornamento_macOS_Intel
bash aggiorna_kora_3.7.5.1.sh --applica
```

Che cosa fa, nell'ordine: verifica il pacchetto (`SHA256SUMS`), controlla il
backup stabile (impronta), registra l'impronta di `kora_data`, chiude il backend
sulla 8020, **crea il backup completo e lo rilegge**, sostituisce il codice
(`kora_studio`, `lib`, `tools`, `pipeline_defs`, `schemas`, `skills`, `styles`,
`tests`), verifica la versione e i moduli con la **tua `.venv`** (nessun
`pip install`), crea il backup nel formato di `manutenzione`, ricontrolla
credenziali/firma/materiali, confronta `kora_data` e il database **byte per
byte**, riavvia il backend, esegue il collaudo dell'installazione e il dry-run
della migrazione.

**Atteso:** `PASS` e, alla fine, un riepilogo con `PASS n · FAIL 0 · WARN n`
e due righe decisive:

```
   kora_data identica prima e dopo (log esclusi) · … · nessun progetto toccato
   Database identico byte per byte prima e dopo · … · nessuna revisione scritta
   Backup stabile 3.7.5: ~/KORA_backup_3.7.5_20261218-222156 — impronta … (mai scritto)
```

Exit code: `0` tutto PASS · `2` PASS con avvisi · `1` errore (in quel caso lo
script **rimette da solo** il codice precedente dal backup appena fatto).

**Il progetto NON viene migrato in questo passo** (`scrive: False` nel dry-run).
Il rapporto di dry-run resta in
`kora_data/logs/aggiornamento_3.7.5.1/dry_run_prj_5a32d5e07a_<data>.json`.

---

## 5. Il pannello: quello che nessuno script può guardare

Con il backend riavviato:

1. apri l'interfaccia e controlla che carichi senza schermata bianca
   (la build è inclusa: nessun `npm` sul tuo Mac);
2. apri **Teaser 01** (`prj_5a32d5e07a`, revisione 61): i testi devono essere
   identici a prima — stessa posizione, stessa dimensione, stesso colore,
   stessa ombra;
3. apri **Teaser 02** già importato: **non deve essere cambiato nulla**
   (l'aggiornamento non riscrive i progetti; vedi `11_…` per la diagnosi);
4. nell'editor tipografico guarda la provenienza di ogni campo (ruolo, preset,
   import, manuale) e l'avviso quando le correzioni automatiche sono spente;
5. se il pannello non si apre, non toccare niente: dillo, e si torna indietro
   con `--rollback` (passo 7).

---

## 6. Migrazione del progetto, solo se il dry-run convince

```bash
cd ~/Downloads/KORA_3.7.5.1_aggiornamento_macOS_Intel
bash aggiorna_kora_3.7.5.1.sh --migra          # mostra il rapporto, non scrive
bash aggiorna_kora_3.7.5.1.sh --migra --approva # applica, con giornale su file
```

**Atteso:** revisione `61 → 62`, `"applicato": true`, giornale scritto in
`kora_data/logs/aggiornamento_3.7.5.1/migrazione_<data>.jsonl`.
Se nel frattempo il progetto è cambiato, la migrazione viene **rifiutata**
(exit `3`) e va rifatto il dry-run.

Se preferisci **non** migrare: non è obbligatorio per il collaudo della
tipografia, e il progetto resta alla revisione 61. Dillo, e lo si dichiara.

---

## 7. Rollback (in qualsiasi momento, anche a collaudo finito)

```bash
# solo il codice
bash aggiorna_kora_3.7.5.1.sh --rollback

# codice e dati (kora_data attuale viene SPOSTATA, mai cancellata)
bash aggiorna_kora_3.7.5.1.sh --rollback --ripristina-dati
```

**Atteso:** `Versione del codice in cartella · 3.7.5`, e `kora_data` intatta
(o ripristinata con la copia precedente conservata accanto).
Il backup usato è l'ultimo `~/KORA_backup_3.7.5.1_*`; il backup stabile
`~/KORA_backup_3.7.5_20261218-222156` **non è mai coinvolto**: lo script non lo
sceglie e non ci scrive.

---

## 8. Controllo finale degli invarianti

```bash
# la firma sonora non è cambiata
shasum -a 256 ~/Documents/Kora\ Studio\ Light/kora_data/brand/sonic_signature/*.mp3 2>/dev/null
# atteso: d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2

# il backup stabile è identico a prima (confronta con il passo 0)
shasum -a 256 ~/KORA_backup_3.7.5_20261218-222156/codice.tar.gz

# nessun file di progetto cancellato o riscritto dai passi 3-4
ls -la ~/Documents/Kora\ Studio\ Light/kora_data/projects | head

# credenziali: il file non è stato toccato (impronta nel MANIFEST del backup)
shasum -a 256 ~/Documents/Kora\ Studio\ Light/.env
grep 'sha256 .env' ~/KORA_backup_3.7.5.1_*/MANIFEST.txt | tail -1
```

**Atteso:** firma identica, backup stabile identico, `.env` identico al valore
nel `MANIFEST.txt` del backup creato durante l'aggiornamento.

---

## 9. Che cosa mandare a ChatGPT (e a me) per la validazione

Allegati, in una cartella:

1. `~/KORA_verifica_3.7.5.1_<data>.json` (passo 3);
2. il `MANIFEST.txt` del backup `~/KORA_backup_3.7.5.1_<data>/` (passo 4);
3. il rapporto del dry-run (passo 4) e, se fatta, del giornale di migrazione;
4. `collaudo_3.7.5.1/collaudo_installazione.json` prodotto dentro l'installazione
   (lo script lo lascia in `kora_data/logs/aggiornamento_3.7.5.1/`, oppure
   rilanciabile con `bash aggiorna_kora_3.7.5.1.sh --collaudo`);
5. `~/Documents/Kora Studio Light/kora_data/logs/aggiornamento_3.7.5.1/tipografia_progetti_<data>.json`
   (qual è lo stato degli stili nei progetti esistenti);
6. due fotogrammi: uno del Teaser 01 e uno del Teaser 02 aperti nel pannello,
   **prima** e **dopo** l'aggiornamento se li hai;
7. l'esito dei comandi dei passi 7 e 8, copiato dal Terminale.

Solo con questi il collaudo è verificabile. Un «sembra tutto ok» non è un esito.

---

## 10. Criteri di accettazione (quelli che decidono, non io)

| # | criterio | esito richiesto |
| --- | --- | --- |
| 1 | impronta e byte dello ZIP | identici a `09_…` |
| 2 | `SHA256SUMS` dentro il pacchetto | nessuna riga non `OK` |
| 3 | `--verifica` | 0 FAIL |
| 4 | `--applica` | 0 FAIL; `kora_data` e database identici byte per byte; backup stabile identico |
| 5 | Teaser 01 | testi identici a prima (posizione, dimensione, colore, ombra) |
| 6 | Teaser 02 già importato | nessuna modifica automatica; diagnosi che dice se serve reimportare |
| 7 | firma sonora | SHA-256 `d7d6ebae…52b2` invariato |
| 8 | `.env` e credenziali | impronta invariata |
| 9 | pannello | si apre, mostra la provenienza dei campi, nessuna schermata bianca |
| 10 | rollback | codice torna a 3.7.5, dati intatti |

Se uno qualunque dei punti 1–4, 7, 8 fallisce, il pacchetto non è accettabile e
si torna alla 3.7.5 con `--rollback`. I punti 5, 6 e 9 richiedono il tuo occhio:
sono gli unici che il mio collaudo non può sostituire.
