# Materiali depositati — KORA Studio 3.7.5.3 RC5.2 + HOTFIX1 (consegna consolidata)

Cartella Drive ufficiale: `1eFLI_WOkdm7lKhW2llsBxxPKZ_G_i6E2`
Cartella di questa consegna: `RC5.2 — 3.7.5.3 (2026-12-26)` — `1QUHwbQgf6Drfkpx8EAbzNOTVxFuRycpo`
<https://drive.google.com/drive/folders/1QUHwbQgf6Drfkpx8EAbzNOTVxFuRycpo>

**Questa consegna autorizza il collaudo Mac Intel — NON la promozione in produzione.**
Nessun PASS audiovisivo è dichiarato qui.

## A. HOTFIX1 (16:59 UTC, 2026-12-26) — pacchetto ufficiale corrente

La consegna RC5.2 (sotto) resta depositata; per il collaudo si usa **HOTFIX1**, che
corregge esclusivamente il validatore FFmpeg/FFprobe (vedi
`documenti/rc52_22_HOTFIX1_VALIDATORE_FFMPEG_RC5.2.md`). Motore P1–P8 invariato.

| File | ID Drive | Dettagli |
|---|---|---|
| `KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2_HOTFIX1.zip` | `1scEhZbizkcApwkTEe32nnoMIkzWzHMqI` | <https://drive.google.com/file/d/1scEhZbizkcApwkTEe32nnoMIkzWzHMqI/view?usp=drivesdk> · SHA-256 `e7f746a1aaf98cb0c38d6e0731a4adb81d0d52b15e44a1bdaa14be1914b4610d` · 4 298 015 byte · commit motore **`0f7b3c0`** |
| `KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2_HOTFIX1.zip.sha256` | `1Rs6Nw5kCGbaEbmZ-tOwxm3KqTp2pvXyy` | companion `.sha256` |
| `verifica_pacchetto_HOTFIX1.json` | `1rQg5IgmHgd-UprNWDr869YH8e5h8RSuQ` | manifesto ok · SHA256SUMS 1122/1122 · `app/` **1045/1045 identici a HEAD** (2641 esclusi per progetto) |
| `aggiorna_kora_3.7.5.3.sh` | `1ZZz10R1ithlD5uM9QMJ-kZDrjCL4UGDt` | installer invariato dall'hotfix (identico alla copia nello ZIP) |

Verifica: estrazione fresca → SHA256SUMS **0 errori** ·
`verifica_pacchetto.py --zip` → **ok:true** · MANIFEST cita `0f7b3c0` · Bash 3.2
**23 script nel pacchetto, nessuna violazione** (58 nell'intero albero di lavoro).

`app/` vs pacchetto RC5.2: differiscono SOLO in `tools/collaudo_3753/`
(`risolvi_binari_3753.sh` aggiunto; `collaudo_mac_intel_rc52.sh`,
`collaudo_isolamento_3753.sh`, `costruisci_pacchetto_3753.sh`,
`verifica_bash32_3753.py` modificati). `kora_studio/`, `lib/`, `pipeline_defs/`,
`schemas/`, `skills/`, `styles/`, `tests/` e i file di radice del pacchetto:
**byte-identici** (git diff `00117a2..HEAD`, verificato).

## B. Pacchetto RC5.2 originale (depositato in precedenza, superseded dal collaudo)

| File | ID Drive | Dettagli |
|---|---|---|
| `KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2.zip` | `1QVUQ6wKVwAttXf9vho1YfRNc94UdesT_` | SHA-256 `81fc4cfa6622a8012fd9741b0ef58f2c81f9e2e2de61194eec2c46ac51823854` · 4 266 877 byte · motore distribuzione `00117a2` |
| `KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2.zip.sha256` | `1aBpMgMhTVxL-l50Pqwitpb6OJ-pgW6O6` | companion `.sha256` |
| `verifica_pacchetto_RC5_2.json` | `1TImcNk2fe0kPcrJVUJ1W98heaRYcYulr` | manifesto ok · `app/` 1044/1044 identici a HEAD |

Nota storica: la Fase 0 del collaudo RC5.2 si è fermata per un difetto del validatore
(falso FAIL con `8.0.1-tessus`). HOTFIX1 ne è la correzione. **Per il collaudo usare
HOTFIX1.**

## C. Unico comando di collaudo (HOTFIX1) — da incollare in Terminal sul Mac Intel

Lo ZIP va scaricato in `~/Downloads`. Il comando verifica la SHA-256 **prima**
dell'estrazione, estrae in una directory nuova e lascia al collaudo la selezione
automatica dei binari FFmpeg/FFprobe conformi (nessun intervento manuale):

```bash
cd "$HOME/Downloads" && \
printf '%s  %s\n' "e7f746a1aaf98cb0c38d6e0731a4adb81d0d52b15e44a1bdaa14be1914b4610d" "KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2_HOTFIX1.zip" > KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2_HOTFIX1.zip.sha256 && \
shasum -a 256 -c KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2_HOTFIX1.zip.sha256 && \
HOTFIX1_DIR="$HOME/Downloads/KORA_HOTFIX1_$(date +%Y%m%d-%H%M%S)" && mkdir -p "$HOTFIX1_DIR" && \
unzip -oq "$HOME/Downloads/KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2_HOTFIX1.zip" -d "$HOTFIX1_DIR" && \
bash "$HOTFIX1_DIR/KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2_HOTFIX1/collaudo/collaudo_mac_intel_rc52.sh" \
  --zip "$HOME/Downloads/KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2_HOTFIX1.zip"
```

Ambiente atteso: **Mac Intel x86_64** · Terminal (Bash 3.2) · **Python 3.12.10**
(python.org) · **FFmpeg/FFprobe 8.0.1-tessus x86_64** — tipicamente già presenti in
`~/Documents/Kora Studio Light/.venv/bin/` (collegamenti verso
`~/Library/Python/3.9/bin/`); il validatore li risolve da solo. ≥ 10 Gi liberi ·
nessun processo KORA/ffmpeg attivo.

Il collaudo lavora su una **copia isolata** (porta 8021); l'installazione operativa
(`~/Documents/Kora Studio Light`, 3.7.5.2, porta 8020) non viene toccata e il suo
sigillo SHA-256 viene riverificato alla fine. A fine collaudo viene aperto il Reel
duplicato (`prj_0614530f2c`) per l'approvazione audiovisiva del Product Owner.

## D. Ancora vietato (come prima)

- Installazione operativa sulla baseline 3.7.5.2 — richiede: collaudo Mac Intel
  superato **e** approvazione scritta del PO.
- Qualunque PASS audiovisivo dichiarato da questo deposito; qualunque modifica al
  motore; qualunque riavvio della diagnosi del renderer; moduli B/C/D.
- Firma istituzionale `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`: intatta.
