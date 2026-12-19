# CONSOLIDARE IL BACKUP DELLA VERSIONE STABILE SUL MAC REALE

**Baseline 3.7.5.2 · Mac Intel · 19 dicembre 2026**

---

## 1. Il comando

Dalla cartella dell'app (`~/Documents/Kora Studio Light`), dove lo script viene
installato dal pacchetto:

```bash
# 1. prima si guarda il piano: non scrive niente
bash tools/baseline_3752/consolida_backup_3752.sh

# 2. poi si esegue
bash tools/baseline_3752/consolida_backup_3752.sh --applica
```

Se lo script non è nella cartella dell'app, si prende dal pacchetto:

```bash
unzip -o KORA_3.7.5.2_aggiornamento_macOS_Intel.zip \
      'app/tools/baseline_3752/*' -d /tmp/kora_3752
bash /tmp/kora_3752/app/tools/baseline_3752/consolida_backup_3752.sh \
     --cartella ~/Documents/"Kora Studio Light" \
     --destinazione ~/Backup \
     --applica
```

Opzioni: `--cartella DIR` (installazione), `--destinazione DIR` (dove scrivere,
default `~/KORA_backup_baseline`), `--nome NOME`, `--con-backup` (include anche
`kora_data/backups`, cioè i backup degli aggiornamenti precedenti), `--applica`.

## 2. Che cosa fa

1. **Riconosce l'installazione**: presenza di `start.sh`, `kora_studio`,
   `kora_data`; legge `VERSIONE` e pretende `3.7.5.2`.
2. **Legge, non scrive**, i punti di fedeltà: impronta della firma istituzionale
   (deve essere `d7d6ebae…52b2`), SHA-256 del database, `.env`, `config.yaml`,
   conteggio di progetti e file del Vault.
3. **Crea** `KORA_backup_baseline_3.7.5.2_<data>_<ora>.tar.gz` nella
   destinazione scelta: codice + `kora_data` + `assets` + `.env` + `config.yaml`.
4. **Verifica** l'archivio appena scritto: lo rilegge con `tar -tzf`, controlla
   che la firma sia dentro, estrae il database dall'archivio e confronta la sua
   impronta con l'originale.
5. **Scrive** accanto all'archivio:
   * `<archivio>.sha256` — impronta dell'archivio;
   * `<archivio>.txt` — riepilogo leggibile con data, percorso, impronta,
     tag di codice, impronta della firma e tutti i controlli eseguiti.

L'archivio **non** contiene, di proposito: `.venv` (reinstallabile con
`requirements.txt`), `kora_data/logs`, `kora_data/cache`, `kora_data/backups`
(salvo `--con-backup`), `__pycache__`, `.git`, `node_modules`.

## 3. Output atteso sul Mac reale

```
KORA Studio — consolidamento del backup della baseline 3.7.5.2
  installazione : /Users/<utente>/Documents/Kora Studio Light
  dati          : /Users/<utente>/Documents/Kora Studio Light/kora_data
  archivio      : /Users/<utente>/KORA_backup_baseline/KORA_backup_baseline_3.7.5.2_<data>.tar.gz
  modalità      : APPLICA (scrive solo nella destinazione)

== 1. Riconoscimento dell'installazione ==
  [PASS] start.sh presente
  [PASS] kora_studio presente
  [PASS] kora_data presente
  [PASS] VERSIONE è 3.7.5.2
  [PASS] Installer 3.7.5.2 presente · ripristino possibile sul posto

== 2. Punti di fedeltà (letti, mai scritti) ==
  [PASS] Firma sonora istituzionale intatta · sha-256 d7d6ebae…52b2 · <file>
  [PASS] Database presente · <dimensione> · sha-256 <…>
  [PASS] .env presente · sha-256 <…>
  [PASS] config.yaml presente
  [PASS] Progetti e materiali contati · <N> progetti · <M> file nel Vault

== 4. Creazione dell'archivio ==
  [PASS] Archivio creato · …tar.gz
  [PASS] Archivio leggibile · <voci> voci · <dimensione>
  [PASS] Impronta dell'archivio · <…> · …tar.gz.sha256
  [PASS] La firma sonora è nell'archivio · brand/sonic_signature
  [PASS] Il database nell'archivio è identico all'originale · <…>

  Esito: 14 PASS · 0 FAIL · 0 WARN
```

Se la firma non viene riconosciuta, il controllo esce **FAIL** e il resto
prosegue: significa che l'asset approvato non è dove ci si aspetta, e va cercato
prima di considerare valido il backup.

## 4. Verifica dell'archivio, anche a distanza di mesi

```bash
cd ~/KORA_backup_baseline
shasum -a 256 -c KORA_backup_baseline_3.7.5.2_<data>.tar.gz.sha256
tar -tzf KORA_backup_baseline_3.7.5.2_<data>.tar.gz | head
tar -xzOf KORA_backup_baseline_3.7.5.2_<data>.tar.gz \
    ./kora_data/brand/sonic_signature/<file> | shasum -a 256
#    attesa: d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2
```

## 5. Dove tenerlo

* **due copie**, su due supporti diversi (disco esterno e uno dei servizi di
  copia già in uso), perché un backup sullo stesso disco dell'installazione non
  protegge dal guasto del disco;
* **non** dentro la cartella dell'app: l'archivio verrebbe incluso nel backup
  successivo e crescerebbe a ogni giro;
* l'archivio è **autosufficiente**: contiene anche `.env` e `config.yaml`, quindi
  va trattato come materiale riservato (contiene credenziali).

## 6. Quando rifarlo

* subito dopo questa accettazione (è il punto di ripristino della baseline);
* dopo ogni operazione che cambia i progetti in modo sostanziale (migrazione,
  produzione di nuovi Reel);
* prima di qualunque versione futura: si consolida la baseline **prima** di
  aggiornare, così il ritorno indietro è sempre possibile.

## 7. Ripristino

Vedi `04_PROCEDURA_RIPRISTINO.md`, livello C. In sintesi: scompattare
l'archivio verificato in una cartella nuova, ricreare la `.venv` con
`requirements.txt`, avviare con `start.sh`, controllare `VERSIONE` e l'impronta
della firma.
