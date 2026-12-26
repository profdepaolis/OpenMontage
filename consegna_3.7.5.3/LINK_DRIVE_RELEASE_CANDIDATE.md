# Materiali depositati — KORA Studio 3.7.5.3 **Release Candidate** (2026-12-26)

Cartella Drive ufficiale: `1eFLI_WOkdm7lKhW2llsBxxPKZ_G_i6E2` → cartella di consegna
`RC5.2 — 3.7.5.3 (2026-12-26)`: `1QUHwbQgf6Drfkpx8EAbzNOTVxFuRycpo`
<https://drive.google.com/drive/folders/1QUHwbQgf6Drfkpx8EAbzNOTVxFuRycpo>

**Questa consegna autorizza il collaudo Mac Intel — NON la promozione in produzione.**
Nessun PASS audiovisivo è dichiarato qui. Il Mac Intel non era disponibile in
questa sessione: nessun collaudo reale, nessun render, nessuna approvazione
audiovisiva può essere dichiarati. Quello che segue sono **verifiche statiche/fixture
su Linux** e l'ispezione dei file depositati.

## Release Candidate — pacchetto di consegna

| File | ID Drive | Dettagli |
|---|---|---|
| `KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate.zip` | `1t3lvP0mCJLHav39ExV9RDkEk_6sAZf8K` · <https://drive.google.com/file/d/1t3lvP0mCJLHav39ExV9RDkEk_6sAZf8K/view?usp=drivesdk> | SHA-256 `abb81dddd4ff74dfbad2336bfbaab013f1d80363d68cf96bc48a60209214dd0a` · **4 313 893 byte** · manifesto cita commit di build `fe57edd` · motore P1–P8 **invariato** · **scaricato di nuovo dal Drive e riverificato: hash identico** |
| `KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate.zip.sha256` | `1jpCJqUsfrjPgRvjC-_7zeOqRi-JsU2Sj` · <https://drive.google.com/file/d/1jpCJqUsfrjPgRvjC-_7zeOqRi-JsU2Sj/view?usp=drivesdk> | companion SHA256 esterno |
| `verifica_pacchetto_RC.json` | `1uM7Q9L1Ij294_AbWmT-EHU-AQMwv4UC_` · <https://drive.google.com/file/d/1uM7Q9L1Ij294_AbWmT-EHU-AQMwv4UC_/view?usp=drivesdk> | verifica dal pacchetto estratto fuori dal repository: ok:true · manifest ok · SHA256SUMS 1129/1129 · commit NON_APPLICABILE dichiarato |
| `verifica_pacchetto_RC_in_repo.json` | `1YqhkWsqgMk-9SHbPtEJo4_Tv13woHNRp` · <https://drive.google.com/file/d/1YqhkWsqgMk-9SHbPtEJo4_Tv13woHNRp/view?usp=drivesdk> | verifica da dentro il repository: ok:true · commit `fe57edd` · `app/` **1045/1045 identici** |
| `aggiorna_kora_3.7.5.3.sh` | `1fU51YDiL77PWmaaSXQ_uJlh0FM7vgI_F` · <https://drive.google.com/file/d/1fU51YDiL77PWmaaSXQ_uJlh0FM7vgI_F/view?usp=drivesdk> | installer invariato dall'hotfix |

Commit di build: **`fe57edd`** · ramo `arena/36db4987-openmontage`
(commit di consegna successivi nel ramo: solo la nota Drive).

## Cosa cambia rispetto a HOTFIX1 (solo strumenti e consegna; motore invariato)

1. **`verifica_pacchetto.py` non va più in traceback fuori da un repository**
   (la causa dimostrata del blocco alla Fase 1b del collaudo HOTFIX1 sul Mac):
   il controllo «corrispondenza col commit» ora è `PASS` dentro un repository
   (`--repo` / `KORA_REPO` / risalita da cwd), altrimenti è dichiarato
   **NON_APPLICABILE** — i controlli manifest+SHA256SUMS restano vincolanti;
   ogni eccezione → rapporto JSON con `ok:false` e exit 1, mai un traceback.
   Le verifiche fixture (`collaudo_tests/test_verifica_pacchetto.py`, Linux):
   **8/8 scenari superati**.
2. **Launcher per il Product Owner** (doppio clic): `launcher/KORA Studio.command`
   — Avvio / Arresto / Stato / Apri nel browser / Log di avvio / Backup del
   database (in `~/Documents/KORA Studio Backups/`, mai sovrascrive).
   Non installa, non aggiorna, non promuove; non chiama provider AI.
3. **Documenti della RC**: `documenti/rc52_23_RAPPORTO_VERIFICHE_RELEASE_CANDIDATE.md`
   (causa Fase 1b, correzione, audit dell'installer) · `rc52_24_INDICE_BONIFICA_SSD.md`
   (solo lettura; nessun file eliminato) · `rc52_25_SPEC_JSON_3.7.5.3_RELEASE_CANDIDATE.md`
   (protocollo `kora-reel/2` invariato).
4. **Fixture di test incluse** nel pacchetto: `collaudo/fixture_tests/` (verificatore
   pacchetto + validatore FFmpeg; ambiente Linux, dichiarato come tale).

`app/` del pacchetto RC vs HOTFIX1: differiscono solo per `tools/collaudo_3753/verifica_pacchetto.py`
(la correzione) — `kora_studio/`, `lib/`, `pipeline_defs/`, `schemas/`, `skills/`,
`styles/`, `tests/` e i file di radice del pacchetto sono **byte-identici**
(verificato per il confronto col commit in modalità repository).

## UNICO comando iniziale di collaudo (da incollare in Terminal sul Mac Intel)

Prima di incollare: scaricare nella cartella `Downloads`
`KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate.zip` (link diretto sotto).
Il comando (1) crea il companion `.sha256` **generandolo dallo ZIP** e lo verifica
contro l'impronta ufficiale pubblicata qui, (2) estrae in una **directory nuova**,
(3) esegue la procedura completa su **copia isolata** (porta 8021; operativo
3.7.5.2/8020 **intoccato**):

```bash
cd "$HOME/Downloads" && \
ZIP="KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate.zip" && \
printf '%s  %s\n' "abb81dddd4ff74dfbad2336bfbaab013f1d80363d68cf96bc48a60209214dd0a" "$ZIP" > "$ZIP.sha256" && \
shasum -a 256 -c "$ZIP.sha256" && \
RC_DIR="$HOME/Downloads/KORA_RC_$(date +%Y%m%d-%H%M%S)" && mkdir -p "$RC_DIR" && \
unzip -oq "$HOME/Downloads/$ZIP" -d "$RC_DIR" && \
bash "$RC_DIR/KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate/collaudo/collaudo_mac_intel_rc52.sh" \
  --zip "$HOME/Downloads/$ZIP"
```

Se il companion ufficiale è già presente accanto allo ZIP, `shasum -a 256 -c`
verifica quello; il comando lo rigenera comunque in forma identica. Se la verifica
fallisce, **nessun file viene estratto**: fermarsi e segnalare.

Ambiente atteso: **Mac Intel x86_64** · Terminal (Bash 3.2) · **Python 3.12.10**
(python.org; Homebrew `python@3.12` accettata se riporta esattamente 3.12.10) ·
**FFmpeg/FFprobe 8.0.1-tessus x86_64** (tipicamente in
`~/Documents/Kora Studio Light/.venv/bin/`) · ≥ 10 Gi liberi · nessun processo
KORA/ffmpeg attivo.

Il collaudo lavora su una copia isolata (HOME dedicata, porta 8021, rete chiusa,
credenziali escluse) e a fine esecuzione **riapre il Reel** (`prj_0614530f2c`,
duplicato) per l'approvazione audiovisiva: è il **Product Owner** a dichiararla.
Attese: 1080×1920 · 9:16 · 25 fps · 625 fotogrammi · 25,00 s · audio coerente ·
7 scene · 5 testi · musica · firma istituzionale approvata · logo · payoff.

## Vietato (invariato)

- Installazione sulla baseline 3.7.5.2 — richiede collaudo Mac Intel superato
  **e** ordine scritto del PO.
- Qualunque PASS audiovisivo dichiarato da questo deposito; qualunque riavvio
  della diagnosi del renderer; moduli B/C/D; qualunque rigenerazione della firma
  istituzionale `d7d6ebae…52b2`.
- Da questo elenco: **nessuna bonifica SSD** è stata eseguita; il documento
  `rc52_24_INDICE_BONIFICA_SSD.md` è un elenco **valutativo**, solo lettura.

## Riferimenti

`consegna_3.7.5.3/LINK_DRIVE_RC5_2.md` (consegna RC5.2/HOTFIX1, invariata come
registro storico) · `documenti/rc52_21_UNICO_COMANDO…` e `rc52_22_HOTFIX1…` nel
pacchetto (fasi di collaudo) · commit `fe57edd` per il codice di build.
