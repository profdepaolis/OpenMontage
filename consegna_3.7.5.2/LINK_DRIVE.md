# 3.7.5.2 — LINK DRIVE

Cartella Drive di destinazione (la stessa delle consegne precedenti):
`https://drive.google.com/drive/folders/1UGouN_MqZrrIvlEj_SBnqnUu9PHjHe76`

Deposito del **19/12/2026**. Nessun file della consegna 3.7.5.1 è stato
sostituito: la 3.7.5.1 resta sigillata e il suo archivio non è stato ricostruito.

## Pacchetto e installer

| File | ID Drive | Dimensione |
|---|---|---|
| `KORA_3.7.5.2_aggiornamento_macOS_Intel.zip` | `1REEMX-2tXQ9UDND4_nLBtz3PH16vvkg2` | 3 642 444 B · 978 file |
| `KORA_3.7.5.2_aggiornamento_macOS_Intel.zip.sha256` | `1LkbfaMrUHD05edVRzuUgT1WInSaf9svo` | 109 B |
| `aggiorna_kora_3.7.5.2.sh` | `1ZoAZ2oHPGOhCE4PzacUaB176JNJvrnXm` | 65 377 B |

Impronta dello zip:
`a7be0ea8f0fcb0175850fa0cd6026ad5d273692e9ecf3f29d572b5f719218d20`

Verifica, sul Mac, prima di qualsiasi altra cosa:

```bash
shasum -a 256 -c KORA_3.7.5.2_aggiornamento_macOS_Intel.zip.sha256
```

## Documenti

| File | ID Drive |
|---|---|
| `3.7.5.2 — 00 LEGGIMI.md` | `1TkWA4lanRtD5aDPmWC_r76isd7LNrLQY` |
| `3.7.5.2 — 01 Relazione tecnica.md` | `12v3YU5SZY7ioEQQypDRDmC-VZxO4lhil` |
| `3.7.5.2 — 02 Matrice dei collaudi.md` | `10K9M13-f4ncYDZBffzsycedNLT8WegpM` |
| `3.7.5.2 — 04 Guida Mac Teaser 02.md` | `1_PLg7nl0vRKkl7IqUwAD8XGTmuxnofeD` |
| `3.7.5.2 — 05 Installer e rollback.md` | `10cZ76GLe9K-4g34vFbpFzovltHQ34yk1` |
| `SPEC_JSON_3.7.5.2 — specifica autonoma per ChatGPT.md` | `14W-uQto76_JEiDqzXokGSPTCAnFUILTm` |
| `3.7.5.2 — MANIFEST SHA256.md` | `1gBaWnc2o3CusGac49zqQa9aP0H7vh4OD` |

## Evidenze

| File | ID Drive |
|---|---|
| `3.7.5.2 — collaudo firma (19 prove).json` | `1US49d5IcamKqd1JyFhn05h0bnZZ8fdX8` |
| `3.7.5.2 — suite tests kora_studio.txt` | `1YLbj2N5QeXTMcSQv4TvxnVkGdg38zQ14` |

Le altre evidenze sono nel workspace, in `consegna_3.7.5.2/evidenze/`:
`collaudo_firma.txt`, `suite_v3752_firma.txt`, `diagnosi_demo.json` e `.txt`,
`attiva_firma_dry_run.txt`, `git_3.7.5.2.txt`.

## Ordine consigliato

1. scarica lo zip e il file `.sha256`, verifica l'impronta;
2. `bash aggiorna_kora_3.7.5.2.sh` (verifica, non scrive);
3. `bash aggiorna_kora_3.7.5.2.sh --applica` solo dopo aver letto il rapporto;
4. la firma sul Teaser 02 si accende a mano, con
   `attiva_firma_progetto.py` — vedi il documento `04`.
