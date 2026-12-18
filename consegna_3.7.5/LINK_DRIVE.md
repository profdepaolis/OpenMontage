# Link Google Drive — consegna 3.7.5

Cartella ufficiale: `1UGouN_MqZrrIvlEj_SBnqnUu9PHjHe76`
(«KORA — AUDIT SORGENTE 3.6.23») — <https://drive.google.com/drive/folders/1UGouN_MqZrrIvlEj_SBnqnUu9PHjHe76>

> Correzione del 19 dicembre: nelle versioni precedenti di questo file l'ID era
> scritto con la **m** minuscola (`1UGouN_mqZrr…`). Gli ID di Drive sono
> sensibili alle maiuscole: con la minuscola l'API risponde `404 not_found`,
> ed è esattamente l'errore che si vedeva. L'ID corretto è
> **`1UGouN_MqZrrIvlEj_SBnqnUu9PHjHe76`**.

| file | id Drive |
| --- | --- |
| `00_LEGGIMI.md` | `1l8S4dSbq79QKI55oW4a2ROsXMBia_2G8` |
| `01_esito.md` | `17F5x6Il4XLO4SeZPbm5ULUVPltorqWu2` |
| `02_piano.md` | `1OT7dskCJYJXiAc76F5zJ8L-0G52RerTh` |
| `03_migrazione.md` | `1T4RV62pq-kIq59kvd3JbT75vYuX2WFT1` |
| `04_collaudo_32_prove.md` | `1ADF3wMuSS-qdEV7B9Jo2VGbtcZ2N4jwC` |
| `05_misure.md` | `10YAmkYtbAKIqWTDQNpeUcgDL6GkKJVj6` |
| `06_suite_e_limiti.md` | `1xHYNyci6_VSjYyXE5aJdiA0PFtWa3vo9` |
| `07_AGGIORNAMENTO_MAC_INTEL.md` | `1w5zVrrz39ma_Zn8LFV97u--1XA_v_t-I` |
| `08_COLLAUDO_REALE_MAC_INTEL.md` | `1GRYIHoU1aSl2AQmOuObwAsGJ1LJemlLy` |
| `09_BASELINE_3.7.5_MAC_INTEL.md` | `1Pq70rnFm9gOmIMOFvf5QY0w5jR-DwFFO` |
| `10_AUDIT_IMPORTAZIONE_TIPOGRAFIA.md` | `1QcZb1qUjvPXkciKzvIFUuL5eKR6aWhuC` |
| `MANIFEST_SHA256.md` | `1DtywSyarn3fh_EHm4ZTlVI8iuuY4G35p` |
| `pacchetto_3.7.5.zip` | `1fuW8_Rxi2Sx-lMHwTgIgejygRuR6sNTV` |
| `evidenze_375.zip` | `1_bzzZGCm74xMDHzdtboou8TFNi-Prh3l` |

## Baseline 3.7.5

Il collaudo reale sul Mac Intel è **approvato** (19 novembre 2026):

| documento | link |
| --- | --- |
| esito e anomalia residua | <https://drive.google.com/file/d/1GRYIHoU1aSl2AQmOuObwAsGJ1LJemlLy/view> |
| baseline e punto di ripristino | <https://drive.google.com/file/d/1Pq70rnFm9gOmIMOFvf5QY0w5jR-DwFFO/view> |

Tag git: `v3.7.5-mac-intel-baseline` (annotato) — motore al commit `96ab6d5`.

## Audit dell'importazione (19 novembre 2026)

Diagnosi di sola lettura sull'importazione tipografica di un progetto nuovo:
`10_AUDIT_IMPORTAZIONE_TIPOGRAFIA.md` —
<https://drive.google.com/file/d/1QcZb1qUjvPXkciKzvIFUuL5eKR6aWhuC/view>.
Motore non modificato; baseline `v3.7.5-mac-intel-baseline` intatta.

## Aggiornamento per il Mac Intel

| file | id Drive | contenuto |
| --- | --- | --- |
| `KORA_3.7.5_aggiornamento_macOS_Intel.zip` | `1uvjqLfFFoDtAFyckaTspe_L9xZeQ-cSb` | il pacchetto: codice + interfaccia compilata + collaudo con fixture + documenti + `SHA256SUMS` |
| `aggiorna_kora_3.7.5.sh` | `1Y2x7dHnq9jUUZyhu9V_VPZ7bsWfa9rK3` | lo script di aggiornamento, da solo |
| `KORA_3.7.5_aggiornamento_macOS_Intel.zip.sha256` | `1x84jorDFCvJw3v3R4y0nqvh7_QfCUeL3` | l'impronta dell'archivio |
| `07_AGGIORNAMENTO_MAC_INTEL.md` | `1w5zVrrz39ma_Zn8LFV97u--1XA_v_t-I` |
| `08_COLLAUDO_REALE_MAC_INTEL.md` | `1GRYIHoU1aSl2AQmOuObwAsGJ1LJemlLy` |
| `09_BASELINE_3.7.5_MAC_INTEL.md` | `1Pq70rnFm9gOmIMOFvf5QY0w5jR-DwFFO` |
| `10_AUDIT_IMPORTAZIONE_TIPOGRAFIA.md` | `1QcZb1qUjvPXkciKzvIFUuL5eKR6aWhuC` |
| `MANIFEST_SHA256.md` | `1DtywSyarn3fh_EHm4ZTlVI8iuuY4G35p` | come si aggiorna il tuo Mac |
| `LINK_DRIVE.md` | `15vbvrFigPLoCjj9zcJg3Z9hNd3rQb3fA` | questo indice |

Le impronte SHA-256 sono in fondo a questo file, insieme ai comandi per
verificarle.

## Come verificare un pacchetto scaricato

```bash
shasum -a 256 ~/Downloads/KORA_3.7.5_aggiornamento_macOS_Intel.zip
unzip -q ~/Downloads/KORA_3.7.5_aggiornamento_macOS_Intel.zip -d ~/Downloads
cd ~/Downloads/KORA_3.7.5_aggiornamento_macOS_Intel
shasum -a 256 -c SHA256SUMS          # deve dire OK su ogni riga
```

## Impronte

| file | sha256 | byte |
| --- | --- | --- |
| `KORA_3.7.5_aggiornamento_macOS_Intel.zip` | `5b149ecac4127364397f2160462861f523d3262ec4edd8665447d2721803480d` | 2.766.432 |
| `pacchetto_3.7.5.zip` | `339e1887ca49d31cd86f9df1730dc8c746684a36c0c2524e1d8bd20b62408124` | 6.134.071 |
| `evidenze_375.zip` | `b0847b5784704ba7de958637fd698af945a160f9fefdd0a68175ae708886bac9` | 269.448 |

Il repository resta la fonte di verità: Drive è la copia leggibile.
