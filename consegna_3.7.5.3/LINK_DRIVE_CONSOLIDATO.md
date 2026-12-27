# Materiali depositati — KORA Studio 3.7.5.3 **Consolidated Release Candidate** (2026-12-26)

Cartella Drive ufficiale: `1eFLI_WOkdm7lKhW2llsBxxPKZ_G_i6E2`
Cartella di questa consegna: `RC5.2 — 3.7.5.3 (2026-12-26)` — `1QUHwbQgf6Drfkpx8EAbzNOTVxFuRycpo`
<https://drive.google.com/drive/folders/1QUHwbQgf6Drfkpx8EAbzNOTVxFuRycpo>

**Questa consegna autorizza il collaudo Mac Intel del pacchetto consolidato — NON la
promozione in produzione.** Nessun PASS audiovisivo è dichiarato qui. Quello che segue
sono verifiche statiche/fixture su Linux e le evidenze del collaudo tecnico reale sul
Mac Intel del 2026-12-26; il collaudo con **questo** pacchetto su Mac Intel **non è stato
eseguito e resta obbligatorio** per qualunque uso operativo.

## Consolidated RC — pacchetto di consegna

| File | ID Drive | Dettagli |
|---|---|---|
| `KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato.zip` | `1D0nUzFiAgqvOCbRq2F5sC7kPowQoo0ik` | SHA-256 `3ce6b55acb4b832b6fb97e706f32220b2ba955e46a5a825f73d5646360757d3e` · **4 378 008 byte** · manifesto cita commit di build `0a3be2a` · motore invariato (0 file di codice toccati dal commit di consegna; manifesto verificato) |
| `KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato.zip.sha256` | `1K8V2673K0YsN1tUT0ccX-SWd7rubiU-f` | companion SHA256 esterno |
| `verifica_pacchetto_CONSOLIDATO.json` | `1M6Z3G0bV6VJ5-naohfst3T-z-Uy9wgO4` | ok:true · manifest ok (1136) · SHA256SUMS 1135/1135 · `app/` **1047/1047 identici a HEAD** (`commit PASS` in repo) |
| `aggiorna_kora_3.7.5.3.sh` | `1on_k-Zby1NdBsVR1QHgeRSyQE-82gGyp` | installer invariato dall'hotfix |

Commit di build: **`0a3be2a`** · ramo `arena/36db4987-openmontage`.

## Perché esiste

Nasce dalle evidenze reali del collaudo tecnico sul Mac Intel del 2026-12-26
(sessione `KORA_COLLAUDO_20261226T213106Z_9af926`, depositata in precedenza come
evidenze RC: ZIP `KORA_EVIDENZE_REALI_3.7.5.3.zip`, ID `129C8I1_K0d5EwT0db8XmLtpMEhRL-Yog`):

- Installazione sulla copia con **installer exit 1** (macrofase 2) — causa specifica non
  ricostruibile dal log mancante; da questo candidato il rapporto **acquisisce** le righe
  FAIL invece di perdere il dettaglio.
- Suite di release sulla copia **mai eseguita** (macrofase 3) — da questo candidato lo
  JUnit viene conservato nelle evidenze.
- Render reale **625/625 fotogrammi** (PASS tecnico) ma **«Testi attivi — 0/5»** FAIL
  per errore di schema dello strumento; firma e rete **NOT_TESTED**.
- Fase 5b/7: firma misurata sul **progetto originale**, non sul duplicato; 3 NOT_TESTED
  senza dichiarazione.
- Duplicazione: i creativi puntavano a `subtitles/…` del sorgente (sottotitoli derivati,
  non copiati) — l'operatore li ha copiati a mano; da questo candidato la copia li
  materializza da sé con verifica byte per byte.
- `preview/…` non era una classe riconosciuta; `render_state.json` non è un manufatto del
  motore; evidenze di sessione in `/tmp` volatile.

Elenco completo delle 10 correzioni: `documenti/rc53_01_RAPPORTO_CONSOLIDAMENTO_RC_3.7.5.3.md`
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
printf '%s  %s\n' "3ce6b55acb4b832b6fb97e706f32220b2ba955e46a5a825f73d5646360757d3e" "$ZIP" > "$ZIP.sha256" && \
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

## Cosa aspettarsi di nuovo rispetto a HOTFIX1/RC

- Il collaudo esegue le **sonde di rete** (`rete_chiusa_3753.py --sonde`, sandbox-exec, solo macOS) prima di installare sulla copia; fuori macOS l'esito è NOT_TESTED, mai PASS.
- Ogni macrofase **mai raggiunta** lascia `macrofase_N.json` **NOT_TESTED** (non sparisce); `processo.json` registra pid, exit e fasi eseguite.
- Il rollback in macrofase 5 accetta exit 2 solo se **tutti** gli avvisi sono classificati attesi/informativi; altrimenti NOT_TESTED.
- La macrofase 7 dichiara **NOT_TESTED** invece di PASS quando ci sono voci non provate; il mix della firma preferisce il **duplicato**.
- L'indice finale (Fase 7) fallisce se mancano artefatti attesi, invece di elencarli senza accorgersene.
- La duplicazione del progetto copia i **creativi realmente referenziati** (verifica byte per byte) e riclassifica `preview/` come creativo (non derivato).

## Riferimenti

`consegna_3.7.5.3/LINK_DRIVE_RELEASE_CANDIDATE.md` (RC precedente, registro storico) ·
documenti `rc53_*` nel pacchetto (rapporto, matrice, unico comando) · commit `0a3be2a`
per il codice di build. Le evidenze del 2026-12-26 sono depositate
(`KORA_EVIDENZE_REALI_3.7.5.3.zip`, invariate); `evidenze_collaudo_20261226T213106Z_9af926/`
nel repository di lavoro resta locale/non committata.
