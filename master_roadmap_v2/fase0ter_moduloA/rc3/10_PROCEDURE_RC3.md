# 10 — Procedure RC3: copia isolata, collaudo Mac, rollback, deposito

Tutte le procedure presuppongono una cosa sola: **l'installazione in uso non si
tocca**. `~/Documents/Kora Studio Light` resta com'è; si lavora su
`~/KORA_prova_3.7.5.3/installazione`.

Tre regole valgono per ogni comando qui sotto:

1. **l'impronta si verifica prima dell'estrazione** — un `.zip` la cui SHA-256 non
   corrisponde al `.sha256` non viene aperto né applicato;
2. **i percorsi sono isolati** — tutto ciò che si scrive resta sotto
   `~/KORA_prova_3.7.5.3` e `~/KORA_evidenze_3.7.5.3`; nessun comando tocca
   `~/Documents/Kora Studio Light`, la baseline 3.7.5.2 del PO, il backup stabile
   e `IMPRONTA_BACKUP_STABILE`;
3. **i dati originali sono in sola lettura** — i collaudi aprono il database e
   l'asset in lettura, ne verificano l'impronta prima e dopo, e nessuna prova
   chiama un provider esterno (nessuna chiave, nessuna rete, zero chiamate
   dichiarate nei rapporti).

---

## 1. Aggiornare la copia isolata RC2 alla RC3

```bash
cd ~/KORA_prova_3.7.5.3

# 0. impronta di partenza (per il confronto e per il rollback)
shasum -a 256 installazione/VERSIONE
find installazione/kora_studio -type f -name '*.py' -print0 | sort -z | xargs -0 shasum -a 256 | shasum -a 256

# 1. PRIMA l'impronta, POI l'estrazione: un archivio non verificato non si apre
shasum -a 256 -c KORA_3.7.5.3_aggiornamento_macOS_Intel_rc3.zip.sha256
#   deve rispondere: ..._rc3.zip: OK
#   (la cifra attesa è anche in consegna_3.7.5.3/LINK_DRIVE_RC3.md)
unzip -q KORA_3.7.5.3_aggiornamento_macOS_Intel_rc3.zip

# 2. coerenza interna del pacchetto (manifest, SHA256SUMS, commit dichiarato)
python3 KORA_3.7.5.3_aggiornamento_macOS_Intel_rc3/collaudo/verifica_pacchetto.py \
    --zip KORA_3.7.5.3_aggiornamento_macOS_Intel_rc3.zip

# 3. applicazione sulla COPIA, porta dedicata, senza avvio automatico
bash KORA_3.7.5.3_aggiornamento_macOS_Intel_rc3/aggiorna_kora_3.7.5.3.sh \
     --applica --no-avvio --sì --porta 8021 \
     --cartella "$HOME/KORA_prova_3.7.5.3/installazione" \
     --da-zip  KORA_3.7.5.3_aggiornamento_macOS_Intel_rc3.zip
echo "codice di uscita: $?"      # 0 PASS · 2 PASS con avvisi · 1 FAIL
```

Le evidenze finiscono in `~/KORA_evidenze_3.7.5.3/<data-ora>/` (oppure in
`--evidenze DIR`): `installer.log`, `esiti.txt`, `riepilogo.txt`,
`rapporto_installer.json`, `codice_uscita.txt` e i rapporti dei collaudi.

### Se si preferisce ripartire dalla baseline

```bash
# BACKUP = la cartella di backup 3.7.5.2 del PO (quella che l'installer elenca
#          in --solo-verifica); si dichiara qui, non si indovina:
BACKUP="$HOME/KORA_backup_3.7.5_<data-ora>"
shasum -a 256 "$BACKUP/VERSIONE"        # deve dire 3.7.5.2
cp -R "$BACKUP" "$HOME/KORA_prova_3.7.5.3/baseline_375"
# poi: --applica con --cartella "$HOME/KORA_prova_3.7.5.3/baseline_375"
# (la baseline non si modifica: si lavora sulla sua copia)
```

## 2. Rollback verificabile

```bash
bash aggiorna_kora_3.7.5.3.sh --rollback "$HOME/KORA_backup_3.7.5.3_<data-ora>" \
     --cartella "$HOME/KORA_prova_3.7.5.3/installazione"
echo "codice di uscita: $?"
```

* il rollback **rimette** il codice precedente e la `VERSIONE` dichiarata;
* `--ripristina-dati` va aggiunto **solo** se si vogliono indietro anche i dati
  (la copia precedente di `kora_data` viene conservata, non sovrascritta);
* la firma sonora viene confrontata prima e dopo: se cambia, l'esito è FAIL;
* prova automatica già eseguita: `collaudo/prova_copia_isolata_3753.sh` (19/19,
  albero del codice identico byte per byte dopo il rollback).

## 3. Piano di collaudo sul Mac (rendering reale e isolamento a runtime)

Da eseguire **sulla copia aggiornata**, non sull'installazione in uso.

```bash
INST="$HOME/KORA_prova_3.7.5.3/installazione"
PY="$INST/.venv/bin/python"
EV="$HOME/KORA_evidenze_3.7.5.3/$(date +%Y%m%d-%H%M%S)"; mkdir -p "$EV"

# A. le due versioni di collaudo dell'installazione
"$PY" collaudo/collaudo_installazione_3753.py --versione-attesa 3.7.5.3 \
      --cartella "$INST" --fixtures collaudo/fixtures --out "$EV/installazione.json"

# B. firma, livello A (fixture sintetica isolata)
"$PY" collaudo/collaudo_firma_3753.py --cartella "$INST" --out "$EV/firma_livelloA.json"

# C. firma, livello B (asset autentico: sola lettura, copia byte-identica)
"$PY" collaudo/collaudo_asset_autentico_3753.py --cartella "$INST" \
      --out "$EV/firma_livelloB.json"          # exit 2 = NOT_TESTED se l'asset manca

# D. tipografia: classificazione dei progetti veri (sola lettura)
"$PY" collaudo/diagnosi_progetti_tipografia.py \
      --db "$INST/kora_data/kora_studio.db" --cartella "$INST" \
      --out "$EV/tipografia.json"

# E. rendering reale sulla copia, porta 8021
bash "$INST/start.sh" --porta 8021 &        # solo se start.sh accetta la porta
#   oppure: KORA_PORT=8021 "$PY" -m kora_studio.api.app
open http://127.0.0.1:8021
#   controllare a schermo: firma nel Reel, ascolto isolato dal Mixer,
#   posizione nell'outro, durata 2,586 s, esportazione con audio.
```

Che cosa **deve** risultare:

| controllo | atteso |
|---|---|
| `installazione.json` | 0 FAIL; i `NOT_TESTED` dichiarati con il motivo |
| `firma_livelloA.json` | 19/19 PASS, `costante_ripristinata: true` |
| `firma_livelloB.json` | B0–B4, B6, B7 PASS, **B5 PASS** (FFmpeg c'è), `sha256_prima == sha256_dopo`; B5 è la **composizione audio**: il mix con la firma viene scritto in `mix_con_firma.wav`, non in un video |
| `tipografia.json` | nessun progetto «da reimportare» senza `perdita_effettiva`; i tre storici classificati |
| isolamento | porta 8020 non toccata; nessun `pip install` nei log; nessun processo estraneo segnalato |
| evidenze | in `$EV`, più `~/KORA_evidenze_3.7.5.3/<data>/` dell'installer |

Se B5 fallisce: conservare `firma_livelloB.json` e il log FFmpeg, **non**
ritoccare l'asset. Se l'asset non c'è: resta `NOT_TESTED` con codice 2 — non è
un PASS e non va annotato come tale.

## 4. Che cosa caricare e dove

Cartella Drive ufficiale: `1eFLI_WOkdm7lKhW2llsBxxPKZ_G_i6E2`, **sottocartella
dedicata** `RC3` (le release precedenti restano intatte: nessun file sovrascritto).

| file | contenuto |
|---|---|
| `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc3.zip` | pacchetto completo |
| `…_rc3.zip.sha256` | impronta |
| `aggiorna_kora_3.7.5.3.sh` | installer, da solo |
| `08_RAPPORTO_TECNICO_RC3.md` | rapporto consolidato |
| `09_MATRICE_RC3.md` | matrice anomalie/cause/correzioni/prove |
| `10_PROCEDURE_RC3.md` | questo documento |
| `07_pytest_rc3.xml` | JUnit delle 16 prove |
| `evidenze/*` | riproduzione, livello A, livello B, A/B dei codici di uscita, tipografia, copia isolata, verifiche pacchetto |

## 5. Arresto (§12)

Dopo il deposito **ci si ferma**: nessuna installazione sul Mac del PO, nessuna
dichiarazione di approvazione per la produzione, nessun Modulo B. La validazione
indipendente è un passo successivo e separato.
