# UNICO comando — Collaudo Mac Intel del **Consolidated RC** (3.7.5.3)

- **protocollo**: kora-unico-comando/1
- **data**: 2026-12-26
- **cosa fa**: verifica l'integrità del pacchetto, sigilla l'installazione operativa
  3.7.5.2 (SHA-256 dell'albero + firma) e la riverifica a fine corsa, crea la copia
  isolata (HOME dedicata, porta dedicata scelta libera, rete chiusa), installa
  **solo sulla copia**, esegue la suite di release, il render reale del duplicato,
  il rollback nell'ambiente isolato, le sonde di rete (`sandbox-exec`, solo macOS),
  la suite XML come evidenza, l'analisi per stadi e infine apre il Reel per la
  dichiarazione audiovisiva **del Product Owner**.
- **cosa NON fa** (mai): non installa sulla baseline 3.7.5.2; non promuove in
  produzione; non approva alcuna migrazione; non rigenera la firma; non dichiara
  alcun PASS audiovisivo (lo dichiara solo il PO).

## Prima di incollare

1. Scaricare nella cartella `Downloads` dello stesso Mac Intel:
   `KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato.zip`
   e il suo companion `.sha256` (Link diretti in `consegna_3.7.5.3/LINK_DRIVE_CONSOLIDATO.md`,
   pubblicato nel deposito insieme a questo pacchetto; la nota in chat del deposito
   riporta **l'impronta ufficiale SHA-256**: usarla per `shasum -a 256 -c`).
2. Ambiente atteso: **Mac Intel x86_64** · Terminal (Bash 3.2) · **Python 3.12.10**
   (python.org) · **FFmpeg/FFprobe 8.0.1-tessus** (indicati in `.venv`
   dell'installazione o dal PATH, selezionati dal validatore incluso nel pacchetto) ·
   ≥ 10 Gi liberi · nessun processo KORA attivo sulla porta di collaudo.

## Comando (incollare in Terminal sul Mac Intel)

```bash
set -e
cd "$HOME/Downloads" && \
ZIP="KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato.zip" && \
printf '%s  %s\n' "INCOLLARE_QUI_IL_SHA256_DEL_DEPOSITO" "$ZIP" > "$ZIP.sha256" && \
shasum -a 256 -c "$ZIP.sha256" && \
RC_DIR="$HOME/Downloads/KORA_CONSOLIDATED_$(date +%Y%m%d-%H%M%S)" && mkdir -p "$RC_DIR" && \
unzip -oq "$HOME/Downloads/$ZIP" -d "$RC_DIR" && \
bash "$RC_DIR/KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato/collaudo/collaudo_mac_intel_rc52.sh" \
  --zip "$HOME/Downloads/$ZIP"
```

**Come usarlo**: sostituire `INCOLLARE_QUI_IL_SHA256_DEL_DEPOSITO` con l'impronta
riportata in `LINK_DRIVE_CONSOLIDATO.md` (o nella nota di deposito). Se il companion
`.sha256` ufficiale è già presente accanto allo ZIP, il comando lo verifica comunque
(somma ricalcolata). Se la verifica fallisce, **nessun file viene estratto**:
fermarsi e segnalare.

## Cosa aspettarsi

- Installazione operativa **non** toccata (sigillo iniziale/finale confrontati a fine corsa).
- Evidenze in `…/KORA_COLLAUDO_<timestamp>_…/evidenze/`: `processo.json` (pid/exit/fasi),
  `macrofase_1..7.json`, `render_reale.json`, `analisi_stadi.json`, `firma_diagnostica.json`,
  `rete_chiusa.json`, `junit_macrofase3.xml`, `ORIGINE_SHA256_TREE*.txt`, `INDICE.md`.
- Una fase che non può essere provata si registra come **NOT_TESTED** con il motivo,
  **mai come PASS**. Le fasi **mai raggiunte** producono `macrofase_N.json` NOT_TESTED.
- L'esecuzione finisce con: Reel duplicato `prj_4feebe32da`-like aperto per la
  dichiarazione audiovisiva del PO; nessun PASS audiovisivo dichiarato dal comando.

## In caso di FAIL

`chiudi 1` ferma la corsa **fail-closed**; l'installazione operativa resta intatta
(sigillo verificato anche nel fallimento se Fase 6b non è stata raggiunta: la copia resta
isolda e il suo stato d'uso è registrato nelle evidenze). Ripetere **solo** dopo aver
letto in `evidenze/macrofase_*.json` la causa completa (le righe FAIL
dell'installer sono acquisite in questo RC).

## Divieti costanti

- Nessun trasferimento/copia della dedup `subtitles/` manuale: è gestita dal motore di
  duplicazione (creativi verificati byte per byte).
- Nessuna installazione sulla baseline 3.7.5.2; nessuna migrazione del progetto operativo;
  nessun riavvio della diagnosi del renderer; moduli B/C/D non in questo comando.
