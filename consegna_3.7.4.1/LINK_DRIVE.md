# Materiali depositati — KORA Studio 3.7.4.1 (audit macOS Intel)

Cartella Drive: `1UGouN_MqZrrIvlEj_SBnqnUu9PHjHe76`
Data: 19 novembre 2026 · commit `7446dd8` · tag `v3.7.4.1`

## Da scaricare per aggiornare il Mac

| File | ID Drive | Cos'è |
|---|---|---|
| `KORA_Studio_3.7.4.1.zip` | `1OFrX5q8_e3mc2Wh_1z1Mvv_qXDIJL2s4` | pacchetto (1.383.681 byte) — SHA-256 `9ef0ec41ad1267e3d6bb9a55b9c021da9de88705e1fec6008ec9c2d9d16081d2` |

Dentro lo zip: `aggiorna_kora_3.7.4.1.sh`, `kora_studio/` (con `agents/fonts.py`),
`assets/kora/*.ttf` (i tre font del Marchio), `collaudo_ab.py` + `misure.py` +
`teaser01_originale.json`, i due test di collaudo, `requirements.txt`, relazioni.

## Lettura

| File | ID Drive | Cos'è |
|---|---|---|
| `KORA_3.7.4.1_DIAGNOSI_AUDIT_MAC.md` | `1dp_ZgGV451HG49FaiunhleIHfLXIBL3M` | le tre cause dimostrate, con i numeri |
| `KORA_3.7.4.1_RELAZIONE.md` | `1ZS4_sMZUKRn6c8qmCzoL0cjSxXlVkiTc` | cosa cambia e come verificarlo |
| `KORA_3.7.4.1_MATRICE_ACCETTAZIONE.md` | `1Mmc3wjjNceRqK0ho1wtgB2Vf_Y6SJNCQ` | corretto / verificato / saltato / non verificato |
| `KORA_3.7.4.1_SIMULAZIONE_INSTALLER.md` | `10r9S8dpvdYLaHw_9shgK6x2dRqKsdVeI` | `--verifica`, `--applica`, `--rollback` su copia isolata |

## Evidenze del collaudo 3.7.4.1

| File | ID Drive | Contenuto |
|---|---|---|
| `KORA_3.7.4.1_collaudo_ab.json` | `1BODfbigw1sdXlIAHDKgWXcCRloC8QK8I` | 20/22 superate · 0 fallite · 2 saltate (ffprobe assente), SHA-256 di render e fixture |
| `KORA_3.7.4.1_collaudo_pannelli.json` | `1yftapqaz97MkddIeiyM5hD6OKBXlWIev` | 33/33 |
| `KORA_3.7.4.1_render_A_scena3.png` | `1rzOUzZ6hKhsrUTwl9imeEHpWKVTVixCT` | fotogramma A a 6 s: avorio in basso, blocco 187 px, ink 15.581 |
| `KORA_3.7.4.1_render_B_scena3.png` | `1xoB6sBPYnXpmRHFb9_2-AZh7Nwm6lFGF` | fotogramma B a 6 s: oro `#FFC400` (4.863 px) in alto, blocco 51 px |
| `KORA_3.7.4.1_render_A.mp4` | `12WnrDokK-wkLBnSt63wMXlJOf1WLN-BU` | render A (25 s) |
| `KORA_3.7.4.1_render_B.mp4` | `1U7TQHiZFGnuLYr-WuZL5LQ6K2ttQ3TIo` | render B (26 s) |

## Materiali dell'audit (già esaminati, non serve richiederli)

* evidenze Mac 3.7.4: `1os2jqhCEUbOnkb_5qhflwhYGoSQ_5Gk_`
* pacchetto 3.7.4: `1wkAyHw-QWEWw63CFpCkdpdPbhDb9FZ2c`
* relazione 3.7.4: `1sVGlN8qJj9y8VrxoLTDtxPdToOX5AG8c`
* matrice 3.7.4: `1tYCrkeBOqJX4O9Nzn3Wxy-SL_cIiGlTV`
* collaudo A/B 3.7.4: `1itTTZXfkKChwieVZnJ9gnK1s8ekkYz1p`

## Ordine di esecuzione consigliato sul Mac

```bash
cd ~/Downloads/KORA_Studio_3.7.4.1        # cartella dello zip scompattato
bash aggiorna_kora_3.7.4.1.sh --verifica  # non modifica nulla
bash aggiorna_kora_3.7.4.1.sh --applica   # backup in ~/KORA_backup_3.7.4.1_<data>
```

Nella fase `Font del Marchio: la dimensione arriva ai pixel?` compaiono le altezze a
70 e 90 px: attese ≈ 51 e ≈ 65–82 px, non 8. Poi, per il collaudo completo senza
spese:

```bash
cd "$HOME/Documents/Kora Studio Light"
.venv/bin/python ~/Downloads/KORA_Studio_3.7.4.1/collaudo_ab.py
```
