# 06 — ADDENDUM ALLE CONSEGNE PRECEDENTI, PROCEDURA SU COPIA ISOLATA, ROLLBACK

## 1. Addendum alle consegne precedenti

### 1.1 A `01_RELAZIONE_TECNICA` della 3.7.5.2

Le affermazioni sulla firma restano valide, con **due precisazioni**:

1. «la firma si risolve in un solo punto» era vera per la **decisione** (`agents/firma.decisione`)
   ma non per la **risoluzione dell'asset**: Mixer, Director e render chiamavano
   `sonic_signature.risolvi_per_reel(config)` per conto proprio. Dalla 3.7.5.3 la risoluzione
   ha un solo punto (`core/firma_resolver.risolvi_per_reel`).
2. l'asset istituzionale alterato **non viene più montato**: la 3.7.5.2 lo montava
   dichiarando `integrita: False` nel manifest. La protezione è ora bloccante, e il blocco è
   dichiarato con `blocco.codice = "istituzionale_alterato"`.

### 1.2 A `02_MATRICE_COLLAUDI` della 3.7.5.2

Le voci restano valide. Si aggiungono: `test_fase0ter_v11`…`v14` (36 test, Checkpoint 1) e
`test_moduloA_v20`…`v22` (24 test, Checkpoint 2). I collaudi del Teaser ora misurano una
**firma di libreria**, non una copia dell'ufficiale.

### 1.3 A `05_INSTALLER_E_ROLLBACK` della 3.7.5.2

`aggiorna_kora_3.7.5.2.sh` resta lo script della **sua** versione. Il nuovo
`aggiorna_kora_3.7.5.3.sh` cambia tre cose:

* la diagnosi «prima» usa il codice del pacchetto nuovo e dichiara sé stessa;
* il confronto prima/dopo è per campo (`confronta_rapporti.py`);
* il riepilogo stampa il verdetto della regola `testi_senza_stile > 0`.

Backup, rollback, protezione della firma e assenza di chiamate Cartesia restano identici.

### 1.4 Alla Fase 0-bis

I contratti della Fase 0-bis (timeline, impronte, elementi testuali, manifest) **non sono
cambiati**: è cambiato il fatto che ora vengono eseguiti dentro il render. Il manifest
canonico vive in `exports/<id>/manifest_core.json`, accanto al manifest storico
(`manifest.json`), che resta invariato per compatibilità.

---

## 2. Procedura di collaudo su copia isolata (macOS Intel)

Nessun passo tocca l'installazione in uso. La cartella di lavoro è una **copia**.

```
# 0. dove sono le cose
INST="$HOME/Documents/Kora Studio Light"
PROVA="$HOME/KORA_prova_3.7.5.3"
```

### 2.1 Preparazione della copia (nessun `git switch`, nessun `rm -rf`)

```
mkdir -p "$PROVA"
# copia dell'installazione con le esclusioni dichiarate
rsync -a --exclude '.venv' --exclude 'node_modules' \
      "$INST/" "$PROVA/installazione/"

# copia della .venv: un secondo ambiente identico, senza installare nulla nel sistema
python3 -m venv "$PROVA/venv"
"$PROVA/venv/bin/python" -m pip install -q -r "$PROVA/installazione/requirements.txt"
```

### 2.2 Applicazione del pacchetto sulla copia

```
cd "$PROVA"
unzip -q KORA_3.7.5.3_aggiornamento_macOS_Intel.zip
shasum -a 256 -c KORA_3.7.5.3_aggiornamento_macOS_Intel.zip.sha256   # deve dire OK

# la verifica (sola lettura) PRIMA di applicare
bash KORA_3.7.5.3_aggiornamento_macOS_Intel/aggiorna_kora_3.7.5.3.sh \
     --cartella "$PROVA/installazione" --verifica --no-avvio

# applicazione sulla COPIA, non sull'installazione
bash KORA_3.7.5.3_aggiornamento_macOS_Intel/aggiorna_kora_3.7.5.3.sh \
     --cartella "$PROVA/installazione" --applica --sì
```

### 2.3 Collaudi da eseguire sulla copia (con FFmpeg presente)

```
"$PROVA/venv/bin/python" -m pytest "$PROVA/installazione/tests/kora_studio" -q \
    --junitxml "$PROVA/evidenze/isolata.xml"

"$PROVA/venv/bin/python" "$PROVA/installazione/tools/collaudo_3752/collaudo_installazione_3752.py" \
    --cartella "$PROVA/installazione" --out "$PROVA/evidenze/collaudo.json"

"$PROVA/venv/bin/python" "$PROVA/installazione/tools/collaudo_3753/diagnosi_progetti_tipografia.py" \
    --db "$PROVA/installazione/kora_data/kora_studio.db" --out "$PROVA/evidenze/diagnosi.json"
```

**Criterio di accettazione della copia**: `/api/health` dichiara `python.venv_attivo == true`
e l'interprete della copia; `diagnosi.json` ha `versione_diagnosi: "3.7.5.3"` e
`riepilogo.verdetto` coerente; i test che nella sandbox erano `AMBIENTE` passano qui.

### 2.4 Confronto con l'installazione in uso

```
shasum -a 256 "$INST/kora_data/brand/sonic_signature/"*.wav   # prima
shasum -a 256 "$INST/kora_data/brand/sonic_signature/"*.wav   # dopo il collaudo
```

Deve essere `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` in entrambi i
momenti: il collaudo sulla copia **non** tocca l'asset dell'installazione in uso.

---

## 3. Rollback

Il rollback non cancella e non riscrive dati: sposta e conserva.

```
# ultimo backup creato dall'aggiornamento
bash "$INST/aggiorna_kora_3.7.5.3.sh" --rollback --cartella "$INST"

# backup specifico, con ripristino dei dati
bash "$INST/aggiorna_kora_3.7.5.3.sh" --rollback "$HOME/KORA_backup_.../..." \
     --cartella "$INST" --ripristina-dati
```

Regole:

* `kora_data` viene **spostata** in `kora_data_pre_rollback_<data>` prima del ripristino, mai
  cancellata;
* il backup stabile 3.7.5 (`~/KORA_backup_3.7.5_20261218-222156`) non viene mai scritto,
  spostato o cancellato: l'updater ne verifica solo l'impronta prima e dopo;
* se il rollback non basta, si torna all'installazione copiata in `$PROVA/installazione` (che
  è una copia, quindi l'originale è intatto per definizione).

---

## 4. Che cosa fare se un collaudo della copia fallisce

1. **non** applicare il pacchetto sull'installazione in uso;
2. conservare `$PROVA/evidenze/` (JUnit XML, collaudo.json, diagnosi.json);
3. aprire il `05_ANOMALIE_RESIDUE.md` e verificare se il fallimento è una voce già dichiarata;
4. riportare al PO con: test, messaggio, `04_CONFRONTO_PER_IDENTITA.md` e la versione
   dichiarata da `/api/health`.
