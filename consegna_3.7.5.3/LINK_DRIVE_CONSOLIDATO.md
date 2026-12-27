# Materiali depositati — KORA Studio 3.7.5.3 **Consolidado definitivo (C10)** (2026-12-27)

Cartella Drive ufficiale: `1eFLI_WOkdm7lKhW2llsBxxPKZ_G_i6E2`
Cartella di questa consegna: `RC5.2 — 3.7.5.3 (2026-12-26)` — `1QUHwbQgf6Drfkpx8EAbzNOTVxFuRycpo`
<https://drive.google.com/drive/folders/1QUHwbQgf6Drfkpx8EAbzNOTVxFuRycpo>

**Questa consegna autorizza il collaudo Mac Intel del pacchetto consolidato — NON la
promozione in produzione.** Nessun PASS audiovisivo è dichiarato qui. Il collaudo con
**questo** pacchetto su Mac Intel **non è stato eseguito e resta obbligatorio** per
qualunque uso operativo; l'accettazione definitiva richiede il collaudo reale sul Mac
Intel e la verifica audiovisiva del Product Owner.

> **Build definitivo 2026-12-27 (C07–C10)** — il pacchetto del mattino (build `6aa711c`,
> sha256 `9dada5ed…`, C01–C06) è **SUPERATO**: contiene ora anche C08 (collaudo definitivo
> con BACKUP-INTERNO), C09 (confronto regressioni omogeneo) e C10 (consegna completa),
> più `KORA_Collaudo_3753.command` e i documenti rc53_04..06. I file del build `6aa711c`
> sono rinominati `_SUPERATO_6aa711c` nella stessa cartella; quelli del build `0a3be2a`
> restano `_SUPERATO_0a3be2a`. Nessun file del deposito è stato cancellato.

## Consolidato definitivo — pacchetto di consegna (build 2026-12-27, commit `8b2f50b`)

| File | ID Drive | Dettagli |
|---|---|---|
| `KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato.zip` | `1t4qWUrDbPKJ-V7ass2pUQAkb0uxDmF5G` | SHA-256 `6e3fa8d8d77ddce1e23c5f06199cf237c658194a75ef9b352d2b433834f5d85c` · **4 412 623 byte** · verifica interna ok:true · manifest 1143 righe · SHA256SUMS 1142 · **1049/1049 file identici a HEAD** (`commit PASS`, non `NON_APPLICABILE` come nelle build precedenti) |
| `KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato.zip.sha256` | `1fR95DaN-MozwXEh5-iQJ9XvhQ9tQ-mZN` | companion SHA256 esterno |
| `verifica_pacchetto_CONSOLIDATO.json` | `1YzblD4fW2KmQi_qmGYQi3CEgWg-Xaxrw` | ok:true · `commit PASS` · `identici: 1049` |
| `aggiorna_kora_3.7.5.3.sh` | `1yXsOy4mnXSMp4vC-OnCxuULVt96dWt5I` | installer/verificatore come da commit `8b2f50b` |

Commit di build: **`8b2f50b`** · ramo `arena/36db4987-openmontage`.

Contenuto nuovo rispetto al build precedente: `KORA_Collaudo_3753.command` (doppio click
PO), `collaudo/collaudo_definitivo_3753.sh` (11 macrofasi, BACKUP-INTERNO),
documenti `documenti/rc53_04_*` (confronto C09), `rc53_05_*` (rapporto consegna C07–C10),
`rc53_06_*` (unico comando definitivo).

## Verifiche eseguite sulla ricostruzione (Linux, 2026-12-27)

- build verde · 1142 file nel pacchetto · manifesto 1143 righe · SHA256SUMS coerenti ·
  `verifica_pacchetto.py`: **ok:true** con `commit PASS` (1049/1049 identici a HEAD);
- `KORA_Collaudo_3753.command` nel pacchetto: su host non-macOS / senza BACKUP-INTERNO
  **esce fail-closed (3)** senza scrivere nulla; su Linux non dichiara PASS;
- C09 (confronto omogeneo, ambiente identico): base `0a3be2a` = **1099 PASS · 7 FAIL ·
  33 SKIP**; build C01–C06 = **1105 PASS · 7 FAIL · 33 SKIP** (+6 = test C01); zero
  regressioni dimostrate; il report precedente «1011/99/8» era un artefatto di ambiente
  (ffmpeg finto, dipendenze mancanti) e lo stesso insuccesso si riproduce sul base.
  Classificazione completa: `documenti/rc53_04_CONFRONTO_REGRESSIONI_C09_3.7.5.3.md`;
- **C07 reale NON eseguito**: nessun render end-to-end di `prj_0614530f2c` è stato
  prodotto in questa sessione (ambiente Linux, niente progetto reale, niente Mac Intel).
  Il collaudo definitivo esegue duplicazione nativa + render reale sul Mac Intel.
  In questa sessione esiste solo la verifica a livello fixture;
- backup-interno: destinazione autorizzata del collaudo sul Mac Intel (non un backup
  fisicamente indipendente).

## Comando unico di collaudo (da incollare in Terminal sul Mac Intel)

Montare il volume **BACKUP-INTERNO**. Scaricare in `~/Downloads` lo ZIP e il suo `.sha256`.
Se l'impronta non torna, **nulla viene estratto né avviato**: fermarsi e segnalare.

```bash
set -e
cd "$HOME/Downloads" && \
ZIP="KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato.zip" && \
shasum -a 256 -c "$ZIP.sha256" && \
RC_DIR="$HOME/Downloads/KORA_DEFINITIVO_$(date +%Y%m%d-%H%M%S)" && mkdir -p "$RC_DIR" && \
unzip -oq "$HOME/Downloads/$ZIP" -d "$RC_DIR" && \
bash "$RC_DIR/KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato/KORA_Collaudo_3753.command"
```

In alternativa: doppio click su `KORA_Collaudo_3753.command` nella radice del pacchetto
estratto. Il comando verifica pacchetto/prerequisiti/spazio su BACKUP-INTERNO, sigilla la
baseline 3.7.5.2, crea l'ambiente isolato sotto BACKUP-INTERNO, installa e migra SOLO sulla
copia, esegue la suite di regressione, duplica nativamente `prj_0614530f2c`, renderizza
(1080×1920 · 25 fps · 625 fotogrammi · 25.0 s), valida tecnicamente (render graph, manifest,
QC, export bundle, revisioni; nessuna chiamata a provider AI), conserva MP4/rapporti/log/
`SHA256SUMS_SESSIONE.txt`, esegue il rollback isolato e la riverifica finale della baseline,
e infine **apre il Reel** per l'accettazione audiovisiva del PO. Esecuzione persistente:
PID in `ultimo_pid.txt`, log completo e exit code reale in `KORA_COLLAUDO_3753_LOG/`.
Dettagli: `documenti/rc53_06_COMANDO_UNICO_DEFINITIVO_C08_3.7.5.3.md`.

Ambiente atteso: **Mac Intel x86_64** · Terminal (Bash 3.2) · **Python 3.12.10**
· **FFmpeg/FFprobe 8.0.1-tessus x86_64** · ≥ 10 Gi liberi su BACKUP-INTERNO ·
nessun processo KORA/ffmpeg attivo.

Il collaudo lavora su copia isolata e infine apre il Reel del duplicato per l'approvazione
audiovisiva: è il **Product Owner** a dichiararla. Baseline installata: **3.7.5.2 intatta**,
nessuna promozione in produzione, nessun contatto con le 8020/3.7.5.2.

## Vietato (invariato)

- Installazione sulla baseline 3.7.5.2 — richiede collaudo Mac Intel **superato** (questo
  pacchetto) **e** ordine scritto del PO.
- Qualunque PASS audiovisivo dichiarato da questo deposito; qualunque riavvio della
  diagnosi del renderer; moduli B/C/D; qualunque rigenerazione della firma
  istituzionale `d7d6ebae…52b2`; qualunque migrazione del progetto operativo
  fuori dall'ordine scritto del PO.
- Nessuna bonifica SSD eseguita né autorizzata.

## Registro SUPERATI (conservati, non cancellati)

| File (rinominato) | ID Drive | Motivo |
|---|---|---|
| `…_SUPERATO_6aa711c.zip` | `1TlGwV6FaEkImWSwoY9FcE5N-5ix-lmDW` | build 6aa711c (C01–C06), privo di C08–C10 |
| `…_SUPERATO_6aa711c.zip.sha256` | `1eOs2z3k4vTIlNRybQORZunm7VTErQBIh` | companion del precedente |
| `verifica_pacchetto_CONSOLIDATO_SUPERATO_6aa711c.json` | `1gka5hXN9pjs8IWO6XLdCk5ViAZ3PKok7` | verifica del precedente |
| `aggiorna_kora_3.7.5.3_SUPERATO_6aa711c.sh` | `1_bzhKT7oCOx124C6HtZhOb38wwT64vgO` | installer del precedente |
| `…_SUPERATO_0a3be2a.zip` | `1D0nUzFiAgqvOCbRq2F5sC7kPowQoo0ik` | primo Consolidato (C01–C06 mancanti) |
| `…_SUPERATO_0a3be2a.zip.sha256` | `1K8V2673K0YsN1tUT0ccX-SWd7rubiU-f` | companion del primo |
| `verifica_pacchetto_CONSOLIDATO_SUPERATO_0a3be2a.json` | `1M6Z3G0bV6VJ5-naohfst3T-z-Uy9wgO4` | verifica del primo |
| `aggiorna_kora_3.7.5.3_SUPERATO_0a3be2a.sh` | `1on_k-Zby1NdBsVR1QHgeRSyQE-82gGyp` | installer del primo |

## Riferimenti

`consegna_3.7.5.3/LINK_DRIVE_RELEASE_CANDIDATE.md` (RC precedente, registro storico) ·
documenti `rc53_01..06` nel pacchetto · commit `8b2f50b` per il codice di build. Le evidenze
del 2026-12-26 sono depositate (`KORA_EVIDENZE_REALI_3.7.5.3.zip`, invariate); le evidenze
dei collaudi del 2026-12-27 restano effimere e non committate.
