# Materiali depositati — KORA Studio 3.7.5.3 **Consolidated Release Candidate** (2026-12-27)

Cartella Drive ufficiale: `1eFLI_WOkdm7lKhW2llsBxxPKZ_G_i6E2`
Cartella di questa consegna: `RC5.2 — 3.7.5.3 (2026-12-26)` — `1QUHwbQgf6Drfkpx8EAbzNOTVxFuRycpo`
<https://drive.google.com/drive/folders/1QUHwbQgf6Drfkpx8EAbzNOTVxFuRycpo>

**Questa consegna autorizza il collaudo Mac Intel del pacchetto consolidato — NON la
promozione in produzione.** Nessun PASS audiovisivo è dichiarato qui. Quello che segue
sono verifiche statiche/fixture su Linux; il collaudo con **questo** pacchetto su Mac
Intel **non è stato eseguito e resta obbligatorio** per qualunque uso operativo.

> **Ricostruzione 2026-12-27** — il pacchetto Consolidato del 2026-12-26 (build `0a3be2a`,
> sha256 `3ce6b55a…`) è **SUPERATO** ed è stato rinominato con suffisso `_SUPERATO_0a3be2a`
> nella stessa cartella. Il nuovo pacchetto è ricompilato dal commit `6aa711c`
> (mandato correttivo C01–C06). I file del deposito precedente sono conservati, non cancellati.

## Consolidated RC — pacchetto di consegna (ricostruito 2026-12-27)

| File | ID Drive | Dettagli |
|---|---|---|
| `KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato.zip` | `1TlGwV6FaEkImWSwoY9FcE5N-5ix-lmDW` | SHA-256 `9dada5ed37610033862097787fd15ef9e101dcee031964e3138d87a9607a5ca4` · **4 394 625 byte** · manifesto cita commit di build `6aa711c` (motore = mandato correttivo C01–C06) |
| `KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato.zip.sha256` | `1eOs2z3k4vTIlNRybQORZunm7VTErQBIh` | companion SHA256 esterno |
| `verifica_pacchetto_CONSOLIDATO.json` | `1gka5hXN9pjs8IWO6XLdCk5ViAZ3PKok7` | ok:true · manifest ok (1137) · SHA256SUMS 1136 · `app/` **1048 file identici a HEAD** (verifica statica in sandbox; controllo git "NON_APPLICABILE" fuori repo) |
| `aggiorna_kora_3.7.5.3.sh` | `1_bzhKT7oCOx124C6HtZhOb38wwT64vgO` | installer/verificatore come da commit `6aa711c` |

Commit di build: **`6aa711c`** · ramo `arena/36db4987-openmontage`.

Verifiche eseguite sulla ricostruzione (Linux, 2026-12-27):
- build verde · 1136 file nel pacchetto · manifesto 1137 righe · SHA256SUMS coerenti;
- file `app/tools/collaudo_3753/*` e `app/kora_studio/media_tools.py` **identici** al repo a `6aa711c` (sha256);
- prova di installazione **in sola verifica** su copia fittizia (`--verifica --da-zip`):
  `PASS 24 · FAIL 0 · WARN 6 · NOT_TESTED 1` —
  `Collaudo della firma (livello A) rinviato` atteso (la baseline fittizia non contiene `kora_studio.core`; si esegue dopo `--applica`); FFmpeg 8.0.1-tessus (finto, solo prova del wiring) rilevato; evidenze conservate.
- suite Linux con C01–C06: **1011 passed · 99 failed · 8 errors — identici al base** (0 regressioni; i 99+8 sono preesistenti) · test C01: 6/6.

## Perché esiste (aggiornato)

La ricostruzione nasce dal mandato correttivo dopo il collaudo reale fallito del 2026-12-27
(sessione `KORA_COLLAUDO_20261227T024030Z_10562b`, exit 1 macrofase 2) e include le correzioni
C01–C06 committate in `6aa711c`: il pacchetto del 2026-12-26 non le conteneva.

Correzioni C01–C06 (dettaglio nel mandato correttivo):
- **C01** — il duplicato nativo del progetto copia i creativi realmente referenziati, con verifica byte per byte, e riclassifica `preview/` come creativo.
- **C02** — la macrofase 5 accetta exit 2 solo se tutti gli avvisi sono classificati attesi/informativi; altrimenti NOT_TESTED.
- **C03** — sonde di rete via `sandbox-exec` sulla copia (solo macOS) prima dell'installazione; fuori macOS l'esito è NOT_TESTED, mai PASS.
- **C04** — ogni macrofase mai raggiunta lascia `macrofase_N.json` **NOT_TESTED**; `processo.json` registra pid, exit e fasi eseguite.
- **C05** — nomi variabili ZIP coerenti in tutti i documenti/script del collaudo.
- **C06** — `media_tools.py` env-aware (rispetta `KORA_FFMPEG`/`KORA_FFPROBE`).

La validità di queste correzioni è stata verificata solo su Linux con fixture. **Il collaudo
Mac Intel con questo pacchetto non è stato eseguito e resta obbligatorio.**

Elenco completo delle 10 correzioni del consolidamento originale: `documenti/rc53_01_RAPPORTO_CONSOLIDAMENTO_RC_3.7.5.3.md`
nel pacchetto; matrice di accettazione con esiti e restati NOT_TESTED:
`documenti/rc53_02_MATRICE_ACCETTAZIONE_3.7.5.3.md`; **UNICO comando** di collaudo:
`documenti/rc53_03_UNICO_COMANDO_COLLAUDO_MAC_INTEL_RC_CONSOLIDATO.md`.

## UNICO comando di collaudo (da incollare in Terminal sul Mac Intel)

Scaricare in `~/Downloads` lo ZIP e il suo `.sha256`. Il comando verifica l'impronta
**prima** dell'estrazione, estrae in una directory nuova ed esegue la procedura completa
su **copia isolata** (porta libera del momento; operativo 3.7.5.2/8020 **intoccato**;
sonde di rete `sandbox-exec` sulla copia):

```bash
set -e
cd "$HOME/Downloads" && \
ZIP="KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato.zip" && \
printf '%s  %s\n' "9dada5ed37610033862097787fd15ef9e101dcee031964e3138d87a9607a5ca4" "$ZIP" > "$ZIP.sha256" && \
shasum -a 256 -c "$ZIP.sha256" && \
RC_DIR="$HOME/Downloads/KORA_CONSOLIDATED_$(date +%Y%m%d-%H%M%S)" && mkdir -p "$RC_DIR" && \
unzip -oq "$HOME/Downloads/$ZIP" -d "$RC_DIR" && \
bash "$RC_DIR/KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato/collaudo/collaudo_mac_intel_rc52.sh" \
  --zip "$HOME/Downloads/$ZIP"
```

Se la verifica dell'impronta fallisce, **nessun file viene estratto**: fermarsi e segnalare.

Ambiente atteso: **Mac Intel x86_64** · Terminal (Bash 3.2) · **Python 3.12.10**
· **FFmpeg/FFprobe 8.0.1-tessus x86_64** · ≥ 10 Gi liberi · nessun processo KORA/ffmpeg attivo.

Il collaudo lavora su copia isolata e a fine esecuzione **apre il Reel duplicato** per
l'approvazione audiovisiva: è il **Product Owner** a dichiararla. Attese: 1080×1920 · 25 fps ·
625 fotogrammi · 25.0 s · audio coerente · 7 scene · 5 testi · firma istituzionale approvata ·
payoff · logo. Baseline installata: **3.7.5.2 intatta**, nessuna promozione in produzione.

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
| `KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato_SUPERATO_0a3be2a.zip` | `1D0nUzFiAgqvOCbRq2F5sC7kPowQoo0ik` | build 0a3be2a, privo di C01–C06 |
| `…_SUPERATO_0a3be2a.zip.sha256` | `1K8V2673K0YsN1tUT0ccX-SWd7rubiU-f` | companion del precedente |
| `verifica_pacchetto_CONSOLIDATO_SUPERATO_0a3be2a.json` | `1M6Z3G0bV6VJ5-naohfst3T-z-Uy9wgO4` | verifica del precedente |
| `aggiorna_kora_3.7.5.3_SUPERATO_0a3be2a.sh` | `1on_k-Zby1NdBsVR1QHgeRSyQE-82gGyp` | installer del precedente |

## Riferimenti

`consegna_3.7.5.3/LINK_DRIVE_RELEASE_CANDIDATE.md` (RC precedente, registro storico) ·
documenti `rc53_*` nel pacchetto (rapporto, matrice, unico comando) · commit `6aa711c`
per il codice di build. Le evidenze del 2026-12-26 sono depositate
(`KORA_EVIDENZE_REALI_3.7.5.3.zip`, invariate); `evidenze_collaudo_20261226T213106Z_9af926/`
nel repository di lavoro resta locale/non committata. Le evidenze del collaudo fallito del
2026-12-27 restano effimere e non committate.
