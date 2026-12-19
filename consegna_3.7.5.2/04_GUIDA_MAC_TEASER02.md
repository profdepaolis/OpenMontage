# 04 — Sul Mac: accendere la firma sul Teaser 02 (senza reimportare il JSON)

Tutti i comandi si lanciano dalla cartella dell'installazione, con l'interprete
dell'installazione. Sostituisci il percorso se la tua cartella è diversa.

```bash
cd "$HOME/Documents/Kora Studio Light"
```

## 0. Prima di tutto: la diagnosi (sola lettura)

```bash
.venv/bin/python diagnosi_firma_3752.py \
    --db "kora_data/kora_studio.db" --cartella . --out ~/KORA_firma_progetti.json
```

Stampa, per ogni progetto, `stato`, `origine`, se la firma è montabile, il
motivo in chiaro e le eventuali incoerenze fra brand e asset. Apre il database
con `mode=ro` e, alla fine, dichiara se lo SHA-256 dell'asset è rimasto identico.

**Questo comando sostituisce `KORA_DIAGNOSI_FIRMA.json`**, che non è mai
arrivato: il confronto con la diagnosi del mandato si fa su
`~/KORA_firma_progetti.json`.

## 1. Individuare il progetto giusto

Il mandato indica `prj_4775e0f274`, l'audit della 3.7.5.1 parlava di
`prj_5a32d5e07a`. Lo strumento stampa **titolo e stato prima di scrivere**:
si lancia in dry-run e si guarda che il titolo sia il Teaser 02.

```bash
.venv/bin/python attiva_firma_progetto.py --progetto prj_4775e0f274
```

Se il progetto non è quello, rilancia con l'id corretto: non scrive niente.

Output atteso (esempio reale, su un campione):

```
progetto: prj_4775e0f274 — Teaser 02
PRIMA
  stato attiva · origine reel_spec · abilitata True
  motivo: firma richiesta dal progetto: si monta l'asset approvato (zero chiamate)
          — dichiarazione del reel_spec, non ancora materializzata nello stato
DOPO
  stato attiva · origine progetto · abilitata True
impronta della decisione: 92711965f38fb01a… → 65e1bac90a3057db…
chiamate previste a Cartesia: 0 (si riusa l'asset approvato)

DRY-RUN: non ho scritto niente. Per applicare aggiungi --applica.
```

## 2. Applicare

```bash
.venv/bin/python attiva_firma_progetto.py --progetto prj_4775e0f274 --applica
```

Cosa fa, nell'ordine:

1. copia il database in `~/KORA_backup_firma_<data>/` e **verifica** che la copia
   abbia lo stesso SHA-256 dell'originale (se non torna, si ferma);
2. salva `preferenze_<progetto>.json` nella stessa cartella;
3. scrive **solo** `preferences.firma_vocale` di quel progetto, conservando i
   parametri già scelti (posizione `outro`, volume `0.9`, ducking);
4. crea una revisione del progetto e dichiara obsoleto il mix audio;
5. ricontrolla: le preferenze degli **altri** progetti devono essere identiche
   (ne confronta l'impronta prima e dopo) e lo SHA-256 dell'asset della firma
   deve essere invariato. Se qualcosa non torna esce con codice 6 o 7.

Output finale:

```
APPLICATO
  stato attiva · origine progetto · montabile True
  revisione creata: sì (2 versioni in archivio)
  mix audio: assente (obsoleto = sarà rifatto al prossimo render)
  asset della firma: invariato
  altri progetti modificati: nessuno
  chiamate a Cartesia: 0
```

## 3. Verificare nell'interfaccia

Apri il Reel nel **Mixer**: in alto compare il riquadro «Firma sonora di questo
Reel» con stato, origine, motivo, durata, SHA-256 e i tre comandi:

* **accendi la firma** → `attiva`
* **spegni la firma** → `disattivata`
* **usa la predefinita** → toglie la decisione, vale il brand

Il pulsante non presente non si preme: `genera una variante` del pannello Voce
resta un atto esplicito, con consumo di crediti, e in questa fase non va usato.

## 4. Rifare il Reel

La firma compare nel render **successivo**: il mix e il video già prodotti sono
marcati «da rifare» (è il punto A.9). Rilancia la produzione del Reel e
controlla, nel manifest, il blocco `firma`:

```json
{ "richiesta": true, "montata": true, "durata_sec": 2.586,
  "start_sec": 12.2, "posizione": "outro", "sha256": "d7d6ebae…52b2",
  "integrita": true, "chiamate_api": 0 }
```

## 5. Se qualcosa non torna

* **«nessun asset approvato in libreria»** → la firma non è montabile: l'asset in
  `kora_data/brand/sonic_signature/` manca o non è marcato approvato. Non
  rigenerarlo da qui: va ripristinato dal backup.
* **`product/preflight` dice «la firma è richiesta ma non è montabile»** → è la
  stessa informazione vista dal render: controlla `sha256` e `file` nella
  risposta di `GET /api/projects/<id>/firma`.
* **Rollback**: il database copiato in `~/KORA_backup_firma_<data>/` è una
  fotografia completa; per tornare indietro chiudi l'app e ricopialo sopra
  `kora_data/kora_studio.db` (il file `preferenze_<progetto>.json` serve solo a
  leggere com'era prima).
