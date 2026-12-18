# Rollback e verifica sul Mac — 3.7.4.3

Tutto ciò che segue **non** tocca progetti, materiali, database, impostazioni,
firma sonora, Voice ID o configurazioni Cartesia. Si sostituisce solo il codice
(`kora_studio/`) e i font del Marchio (`assets/kora/*.ttf`).

## 1. Prima di applicare

```bash
cd <cartella della consegna>
shasum -a 256 KORA_Studio_3.7.4.3.zip          # confronta con MANIFEST_RELEASE.md
bash aggiorna_kora_3.7.4.3.sh --verifica       # non modifica nulla
```

`--verifica` controlla il `MANIFEST.sha256` del pacchetto, l'installazione, la
presenza di `.venv`, `kora_data`, i font del Marchio e il modulo
`kora_studio/agents/preferenze.py` (il cuore della correzione).

## 2. Applicare

```bash
bash aggiorna_kora_3.7.4.3.sh --applica
```

Lo script:

1. verifica ogni file contro `MANIFEST.sha256` (se un byte non torna, non applica);
2. ferma il backend sulla porta indicata (`--porta`, default 8020);
3. salva il codice attuale in `~/KORA_backup_3.7.4.3_<data-ora>`;
4. sostituisce `kora_studio/` e copia i font in `assets/kora/`;
5. riavvia il backend e verifica che `/api/versione` risponda `3.7.4.3` e che i
   moduli caricati in memoria siano **gli stessi file su disco** (hash);
6. esegue `verifica_preferenze` (firma indipendente dalla voce, colori, argomenti
   del montaggio), `verifica_tracciabilita` (scheda e manifest) e, se non è stato
   passato `--salta-collaudo`, il collaudo end-to-end `collaudo_3743.py`.

Esce con codice diverso da zero se una verifica fallisce, **senza** annullare
l'installazione: il codice nuovo resta, il backup è indicato a schermo.

## 3. Tornare indietro

```bash
bash aggiorna_kora_3.7.4.3.sh --rollback "$HOME/KORA_backup_3.7.4.3_<data-ora>"
```

Ferma il backend, rimette il `kora_studio/` salvato, riavvia e verifica che
`/api/versione` risponda. Progetti e materiali non sono mai stati toccati, quindi
non c'è nulla da ripristinare oltre al codice.

Se il backend non riparte e si vuole tornare alla 3.7.4.2 in fretta:

```bash
# il codice della 3.7.4.2 è nel pacchetto della consegna precedente
bash consegna_3.7.4.2/aggiorna_kora_3.7.4.2.sh --applica --cartella "<installazione>"
```

## 4. Verifica sul Mac (la parte che conta)

Sul progetto reale `prj_5a32d5e07a`:

1. **Tipografia** — Typography Studio: la scena 3 deve risultare a 70 px, la 5 a
   68, la 6 a 80, la 7 a 50 con oro `#B59A62`. Premere **Anteprima**: il testo in
   scena 3 è in alto e più grande di prima. Cambiare la dimensione e ripremere
   Anteprima: il video deve cambiare (non deve tornare quello di prima).
2. **Firma** — con la narrazione spenta e «firma sonora» richiesta, produrre il
   Reel: negli ultimi secondi si deve sentire «Kora. The Art of Being.». Nella
   cartella del progetto, `render_manifest.json` deve contenere
   `"firma": {..., "sha256": "d7d6ebae…52b2", "integrita": true}`.
3. **Tracciabilità** — in `kora_data/exports/prj_5a32d5e07a/`,
   `prj_5a32d5e07a_reel_final.revisione.json` deve riportare `revisione` numerica,
   `versione_motore: "3.7.4.3"`, `impronta_progetto` valorizzata, `sha256` uguale a
   quello del video e `esportato_il_utc`. In `storico/`, i file devono contenere
   la revisione nel nome.
4. **Endpoint** — `curl -s http://127.0.0.1:8020/api/projects/prj_5a32d5e07a/revisioni`
   deve mostrare `video.revisione`, `video.impronta`, `preferenze.firma.abilitata: true`.
5. **Suite completa**:

```bash
cd "<installazione>"
.venv/bin/python -m pytest tests/kora_studio -q
```

Atteso: **670 passati** (665 + i 5 che qui falliscono solo per `ffprobe`/Ollama),
5 saltati. Se restano fallimenti, annotare quali: sono la qualificazione che in
sandbox non era possibile.

6. **Collaudo end-to-end**, senza toccare il progetto reale:

```bash
.venv/bin/python collaudo_3743.py --json ~/collaudo_3743_mac.json
```

Atteso: 13 controlli su 13. La firma usata è un tono di prova: il controllo 12
deve dire `integrita: false` (è il motore che si rifiuta di dichiarare integro un
file che non è quello approvato).

## 5. Che cosa NON dichiarare

Finché i punti del §4 non sono stati eseguiti sul Mac, il collaudo **non** è
concluso. Questo pacchetto dichiara: codice corretto, prove automatiche verdi in
sandbox, collaudo reale da fare.
