# PROCEDURA DI RIPRISTINO

**Baseline 3.7.5.2 · Mac Intel · 19 dicembre 2026**

Quattro livelli, dal più leggero al più radicale. Si sceglie il livello **più
basso che risolve il problema**: ogni livello superiore costa tempo e tocca più
cose.

| Livello | Quando | Cosa tocca | Dati |
|---|---|---|---|
| **A** — codice al tag | si vuole esattamente il codice accettato | solo il codice | non toccati |
| **B** — rollback dell'installazione | l'aggiornamento appena fatto va annullato | codice + (su richiesta) dati | dal backup dell'installer |
| **C** — macchina nuova o guasta | il Mac non c'è più | tutto | dall'archivio consolidato |
| **D** — sola firma sonora | la firma è stata spostata o sovrascritta | un solo file | dal backup |

Dove si trova l'installazione, salvo scelta diversa:

```
~/Documents/Kora Studio Light
   kora_studio/  kora_data/  assets/  .venv/  start.sh  .env  config.yaml
```

---

## A. Ripristinare il codice del tag, senza toccare i dati

Serve quando il codice è stato modificato a mano o si vuole ricostruire
un'installazione identica alla baseline accettata.

```bash
git clone https://github.com/profdepaolis/OpenMontage.git /tmp/kora-baseline
cd /tmp/kora-baseline
git checkout v3.7.5.2-mac-intel-baseline
git rev-parse HEAD        # deve stampare c84ee02424f214dd9df017ed6978bbf955545ee7
```

Poi si confronta, non si copia alla cieca:

```bash
diff -r --brief /tmp/kora-baseline/kora_studio ~/Documents/"Kora Studio Light"/kora_studio
```

Se le differenze sono solo in `frontend/out` o in file generati, l'installazione
è già quella accettata. Se ci sono differenze in `agents/`, `api/` o `frontend/src/`,
il modo corretto di riportarle è **rilanciare l'installer** (livello B), non
copiare cartelle a mano: l'installer fa backup, verifica e può tornare indietro.

Verifica finale (dalla cartella dell'app):

```bash
cat VERSIONE                                             # 3.7.5.2
shasum -a 256 kora_studio/agents/firma.py                # 331940d4a0723fb0…
shasum -a 256 kora_studio/api/app.py                     # 500dc0eedf16946d…
```

Le impronte attese sono in `01_COMMIT_STABILE.md` §4.

---

## B. Annullare l'aggiornamento (rollback dell'installer)

Vale per l'aggiornamento fatto con `aggiorna_kora_3.7.5.2.sh`, che crea un
backup completo **prima** di toccare qualsiasi cosa.

```bash
# 1. vedere i backup disponibili (non modifica niente)
bash aggiorna_kora_3.7.5.2.sh --verifica

# 2. tornare al codice precedente, conservando i dati attuali
bash aggiorna_kora_3.7.5.2.sh --rollback

# 3. solo se anche i dati vanno riportati indietro (esplicito, distruttivo sui dati)
bash aggiorna_kora_3.7.5.2.sh --rollback <DIR_BACKUP> --ripristina-dati
```

Regole dello script, verificate nel codice:

* `--rollback` **sposta**, non cancella: la versione presente viene messa da
  parte, non eliminata;
* `--ripristina-dati` è **separato**: senza quel flag il database e i progetti
  restano quelli attuali, quindi nessuna revisione prodotta dopo
  l'aggiornamento va persa;
* `.env`, `config.yaml` e le chiavi non vengono toccati in nessun caso;
* la firma sonora non viene mai riscritta.

Dopo il rollback la versione installata torna quella precedente: se era 3.7.5,
si è di nuovo sulla baseline **3.7.5**, che resta disponibile con il tag
`v3.7.5-mac-intel-baseline`.

---

## C. Ricostruire su una macchina nuova (o dopo un guasto)

Serve l'archivio consolidato creato con il comando di `06_BACKUP_MAC.md`.

```bash
# 1. dove mettere l'installazione
mkdir -p ~/Documents/"Kora Studio Light"

# 2. scompattare l'archivio verificato
tar -xzf KORA_backup_baseline_3.7.5.2_<data>.tar.gz -C ~/Documents/"Kora Studio Light"

# 3. controllare l'impronta dell'archivio prima di usarlo
shasum -a 256 -c KORA_backup_baseline_3.7.5.2_<data>.tar.gz.sha256
```

Poi si ricostruisce solo ciò che l'archivio **non** contiene di proposito:

```bash
cd ~/Documents/"Kora Studio Light"
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
chmod +x start.sh
```

Infine si verifica che sia davvero la baseline:

```bash
cat VERSIONE                                   # 3.7.5.2
shasum -a 256 kora_data/brand/sonic_signature/*.wav | grep d7d6ebae
shasum -a 256 kora_studio/agents/firma.py      # 331940d4a0723fb0…
bash start.sh
```

Se la firma non compare con l'impronta `d7d6ebae…52b2`, **fermarsi**: non
rigenerarla, cercarla nel backup (livello D).

---

## D. Ripristinare la sola firma sonora

```bash
# 1. individuala nel backup
tar -tzf KORA_backup_baseline_3.7.5.2_<data>.tar.gz | grep sonic_signature

# 2. estraila in una cartella di lavoro, mai sopra l'originale
mkdir -p /tmp/firma_ripristino
tar -xzf KORA_backup_baseline_3.7.5.2_<data>.tar.gz -C /tmp/firma_ripristino \
    ./kora_data/brand/sonic_signature

# 3. verifica l'impronta PRIMA di rimetterla a posto
shasum -a 256 /tmp/firma_ripristino/kora_data/brand/sonic_signature/*
#    attesa: d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2
```

Solo se l'impronta coincide, si copia al suo posto **conservando** il file
attuale:

```bash
DEST=~/Documents/"Kora Studio Light"/kora_data/brand/sonic_signature
mv "$DEST/<file>" "$DEST/<file>.sostituito-$(date +%Y%m%d)"
cp -p /tmp/firma_ripristino/kora_data/brand/sonic_signature/<file> "$DEST/<file>"
shasum -a 256 "$DEST/<file>"      # deve tornare d7d6ebae…52b2
```

Poi si riapre l'app, si guarda il riquadro della firma nel **Mixer** e si
ricontrolla che il progetto di riferimento (`prj_4775e0f274`, revisione 6) sia
ancora quello.

---

## E. Che cosa non si fa, in nessun caso

* **Non si rigenera la firma.** Se manca, si ripristina dal backup o si chiede
  un asset nuovo **con un id nuovo**: l'impronta approvata non si ricrea.
* **Non si modifica il database a mano.** Gli stati della firma si cambiano dai
  comandi del Mixer o dagli strumenti di collaudo, che creano una revisione.
* **Non si copiano cartelle di dati sopra un'installazione viva.** Prima si
  ferma il backend, poi si sposta, poi si riparte.
* **Non si spostano i tag.** La baseline 3.7.5 e la 3.7.5.2 sono due punti
  fermi.
* **Non si "aggiusta" il pacchetto.** Il pacchetto collaudato è congelato: le
  correzioni eventuali vanno in una versione nuova.

---

## F. Controllo di salute dopo qualunque ripristino

```bash
cat VERSIONE                                            # 3.7.5.2
shasum -a 256 kora_data/brand/sonic_signature/*.wav | grep d7d6ebae
curl -s http://127.0.0.1:8000/api/health | head -c 200   # backend vivo
```

Nell'app: aprire `prj_4775e0f274`, nav **Mixer**, riquadro *Firma sonora di
questo Reel* → devono comparire stato, origine, motivo e la riga di coerenza
del brand. Se il riquadro dichiara la firma `attiva`, il ripristino è completo.
