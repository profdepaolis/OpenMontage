# UNICO comando — Collaudo **definitivo** (C08) con BACKUP-INTERNO

- **protocollo**: kora-unico-comando-definitivo/1
- **data**: 2026-12-27
- **cosa fa**: macrofasi 1–11 del mandato C07–C10 in una corsa sola, senza alcun
  intervento manuale tra le fasi:
  1. verifica pacchetto, prerequisiti, architettura x86_64, toolchain e spazio sul
     **volume BACKUP-INTERNO** (≥ 10 Gi);
  2. sigillo della baseline 3.7.5.2 (mani festo SHA-256 + firma `d7d6ebae…52b2`);
  3. selezione automatica di una porta locale libera;
  4. ambiente isolato creato **sotto BACKUP-INTERNO** (nessuna cartella esistente
     sovrascritta; niente sul volume principale);
  5. installazione e migrazione **solo sulla copia** (`--no-avvio`);
  6. suite di regressione `tests/kora_studio` sulla copia;
  7. duplicazione **nativa** di `prj_0614530f2c` e render **reale**
     (1080×1920 · 25 fps · 625 fotogrammi · 25.0 s · 7 scene · 5 testi · musica ·
     firma istituzionale · logo · payoff · **nuovo project ID e job ID**);
  8. validazione tecnica completa (render graph, manifest, QC effettivo, export
     bundle, revisioni conservate, nessuna chiamata a provider AI);
  9. conservazione permanente su BACKUP-INTERNO di MP4, rapporti, log e checksum
     (`SHA256SUMS_SESSIONE.txt` per l'intera sessione);
  10. rollback isolato e verifica finale della baseline (confronto byte per byte
      con il sigillo iniziale);
  11. apertura del nuovo Reel per l'**accettazione audiovisiva del Product Owner**.

- **cosa NON fa (mai)**: non tocca la baseline 3.7.5.2 / 8020; non promuove in
  produzione; non approva la migrazione; non rigenera, sostituisce o modifica la firma
  istituzionale; non chiama provider AI; non esegue bonifiche; non cancella nulla.

## Prima di lanciare

1. Montare il volume **BACKUP-INTERNO**. Se non è montato su
   `/Volumes/BACKUP-INTERNO`, esportare `KORA_BACKUP_INTERNO=/percorso/del/volume`.
   BACKUP-INTERNO **non è un backup fisicamente indipendente**: è solo la destinazione
   autorizzata di collaudo, backup di sessione, rendering ed evidenze.
2. Scaricare in `~/Downloads` (o `~/Desktop`):
   `KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato.zip`
   e il companion `.sha256` (impronta in `consegna_3.7.5.3/LINK_DRIVE_CONSOLIDATO.md`).
3. Ambiente: Mac Intel x86_64 · Bash 3.2 · Python 3.12.10 · FFmpeg/FFprobe
   8.0.1-tessus Mach-O x86_64 · ≥ 10 Gi liberi su BACKUP-INTERNO · nessun processo
   KORA attivo.

## Comando (incollare in Terminal, una riga)

```bash
set -e
cd "$HOME/Downloads" && \
ZIP="KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato.zip" && \
shasum -a 256 -c "$ZIP.sha256" && \
RC_DIR="$HOME/Downloads/KORA_DEFINITIVO_$(date +%Y%m%d-%H%M%S)" && mkdir -p "$RC_DIR" && \
unzip -oq "$HOME/Downloads/$ZIP" -d "$RC_DIR" && \
bash "$RC_DIR/KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato/KORA_Collaudo_3753.command"
```

Oppure il doppio click su `KORA_Collaudo_3753.command` nella radice del pacchetto
estratto. Il file `.command` trova lo strumento in `collaudo/collaudo_definitivo_3753.sh`.

Se l'impronta non torna, **nulla viene estratto né avviato**: fermarsi e segnalare.

## Output e persistenza

- log completo: `BACKUP-INTERNO/KORA_COLLAUDO_3753_LOG/collaudo_<data>_<pid>.log`
- PID: `BACKUP-INTERNO/KORA_COLLAUDO_3753_LOG/ultimo_pid.txt`
- exit code reale: `BACKUP-INTERNO/KORA_COLLAUDO_3753_LOG/ULTIMO_EXIT_CODE.txt`
- evidenze della sessione (MP4, rapporti JSON, `SHA256SUMS_SESSIONE.txt`, junit,
  `render_reale.json`, `analisi_stadi.json`, `INDICE.md`):
  `BACKUP-INTERNO/KORA_COLLAUDO_3753/KORA_COLLAUDO_<timestamp>_*/evidenze/`
- il collaudo **non cancella nulla**; la pulizia eventuale è una scelta esplicita del PO
  (`sessione_collaudo_3753.py --pulisci`).

## Exit code

- `0` → tutte le fasi PASS (l'accettazione audiovisiva resta al PO);
- `1` → FAIL: la corsa si ferma fail-closed, baseline intatta, evidenze conservate;
- `3` → prerequisito mancante o BACKUP-INTERNO assente/troppo pieno;
- `64` → argomenti errati.

Un exit code `0` **non** equivale ad accettazione: accettazione = collaudo reale Mac
Intel superato **e** dichiarazione audiovisiva del Product Owner.

## Divieti costanti

- Nessun `--consenti-python` / `--consenti-ffmpeg` come scorciatoia; gli avvisi restano FAIL/WARN/NOT_TESTED come da progettazione, mai reinterpretati.
- Nessuna migrazione del progetto operativo `prj_0614530f2c` sulla baseline: si duplica nativamente sulla copia e lì si lavora.
- Moduli B, C, D non in questo comando.
