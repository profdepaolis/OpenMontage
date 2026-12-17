# Materiali depositati — KORA Studio 3.7.4.2 (tipografia manuale)

Cartella Drive: `1UGouN_MqZrrIvlEj_SBnqnUu9PHjHe76`
Data: 19 novembre 2026 · tag `v3.7.4.2`

## Da scaricare per aggiornare il Mac

| File | ID Drive | Cos'è |
|---|---|---|
| `KORA_Studio_3.7.4.2.zip` | `1tcmbnaGblTmQwZw1vrql-FU8JFQX9YCi` | pacchetto (1.446.925 byte) — SHA-256 `6b8c4598c8a906ec47b0a453052a53aec04d972661c0b817f91976a9560f8936` |

Dentro lo zip: `aggiorna_kora_3.7.4.2.sh`, `kora_studio/` (con `agents/typography.py`,
`text_contrast.py`, `text_overlay.py`, `typography_studio.py` corretti),
`frontend/out/` già ricompilato, i due collaudi (`collaudo_ab.py`, `collaudo_pannelli.py`),
i test di collaudo, `requirements.txt` e i quattro documenti qui sotto.

## Lettura

| File | ID Drive | Cos'è |
|---|---|---|
| `KORA_3.7.4.2_RELAZIONE.md` | `1vctRJBSZ918O7qkkP5dpZ1d0g0bhJRno` | cosa cambia, come si verifica, come si installa |
| `KORA_3.7.4.2_MATRICE_ACCETTAZIONE.md` | `1nsYRQOKj4cWeeUAwNHXSkQ48PTpBm1Kn` | A1–A8, B1–B7, C1–C9 e i limiti aperti |
| `KORA_3.7.4.2_DIAGNOSI_TIPOGRAFIA.md` | `1KiC8ojdHHd2BXauzXiKhCOETuMrz8EVf` | i cinque difetti riprodotti, con le misure prima/dopo |
| `KORA_3.7.4.2_SIMULAZIONE_INSTALLER.md` | `1h-K1sXGiHYHmbGnrgogafjyI_BTUGL2c` | `--verifica`, `--applica`, `--rollback` su copia isolata |
| `KORA_3.7.4.2_SIMULAZIONE_INSTALLER.log` | `18qrM-aj9ddz8DNTNpN-d9HEnel2jOnF6` | il log integrale della simulazione |

## Evidenze del collaudo 3.7.4.2

| File | ID Drive | Contenuto |
|---|---|---|
| `KORA_3.7.4.2_collaudo_ab.json` | `1S5WWgWwzNgrHpWVgnMbHIMlOht5eqTY5` | 20/22 superate · 0 fallite · 2 saltate (`ffprobe` assente) |
| `KORA_3.7.4.2_collaudo_pannelli.json` | `1k3h_B97n0ZtW2S1S4Bs8wIeRkg5bi1PK` | 38/38 (Voice Director, Mixer, Revisioni, Cestino, Tipografia) |
| `KORA_3.7.4.2_collaudo_pannello_dom.json` | `1OelKC9WSOhJ8iXlC5v-3-vAnjVh6Dy_n` | pannello vero montato in DOM: 32/32 prove, 46 controlli |
| `KORA_3.7.4.2_riproduzione.txt` | `1w2aBMhte_1dzUFma7Mvhy6wqH8yPZHyC` | i difetti riprodotti prima e dopo: 8/8 |
| `KORA_3.7.4.2_pytest_tipografia.txt` | `1WsfEwpG69GSxC4Ya8ASpvbDUG6TRHIej` | `pytest`: 38 passed |
| `KORA_3.7.4.2_pannello.html` | `1lusLy3OwBGsQ3WpNMs3hEKrL33su3MK1` | il pannello Tipografia renderizzato con i dati veri (si apre nel browser) |
| `KORA_3.7.4.2_confronto_anteprima_mp4.json` | `1W0N5K582NKF2kGt4yurwbw2ikfFGwR9e` | anteprima ↔ MP4: oro 16,09% vs 17,22%, 0 pixel scuri nella fascia |
| `KORA_3.7.4.2_confronto_anteprima_MP4.png` | `1_49HTyv-HIqoSlPi_LXUU9E8MnzF6B8f` | le tre immagini a confronto: anteprima, fotogramma, «prima» 3.7.4.1 |
| `KORA_3.7.4.2_anteprima_manuale.jpg` | `1qvMV9RWXVMHS6c2epyWFQxNGzTQvpZXD` | anteprima del motore: `#FFC400`, nessuno scrim |
| `KORA_3.7.4.2_prima_velo_imposto.jpg` | `1DAL8x550TxdQoVD8Oi3vcx0qzMSPzi23` | com'era la 3.7.4.1: stesso colore, velo nero imposto |
| `KORA_3.7.4.2_scena3_manuale.mp4` | `1C9jv_biA06vSHJCzmXSuhrmsRwiqRQrW` | il livello di testo del motore in movimento |
| `KORA_3.7.4.2_render_A_scena3.png` | `1cW0DQq5f--OCB8-oYRaC7Ag25Jn4wvN2` | fotogramma A a 6 s: avorio in basso, cortesia del velo |
| `KORA_3.7.4.2_render_B_scena3.png` | `1vXcN3PVX1tnzhp3ebugSyIUHtR1CYoHG` | fotogramma B a 6 s: oro `#FFC400`, nessuno scrim |
| `KORA_3.7.4.2_render_A.mp4` | `1f4QRkkZCHITB2TksBfzWI-eLBqAj_-hl` | render A (25 s) |
| `KORA_3.7.4.2_render_B.mp4` | `1vAUdxKQ-o8OeCjQXlYppqpP5zRGWMlW2` | render B (26 s) |

## Materiali della versione precedente (già esaminati)

Cartella 3.7.4.1 — zip `1OFrX5q8_e3mc2Wh_1z1Mvv_qXDIJL2s4`, diagnosi `1dp_ZgGV451HG49FaiunhleIHfLXIBL3M`,
relazione `1ZS4_sMZUKRn6c8qmCzoL0cjSxXlVkiTc`, matrice `1Mmc3wjjNceRqK0ho1wtgB2Vf_Y6SJNCQ`,
simulazione `10r9S8dpvdYLaHw_9shgK6x2dRqKsdVeI`, `collaudo_ab.json` `1BODfbigw1sdXlIAHDKgWXcCRloC8QK8I`,
`collaudo_pannelli.json` `1yftapqaz97MkddIeiyM5hD6OKBXlWIev`, render A `12WnrDokK-wkLBnSt63wMXlJOf1WLN-BU`,
render B `1U7TQHiZFGnuLYr-WuZL5LQ6K2ttQ3TIo`.

## Ordine di esecuzione consigliato sul Mac

```bash
cd ~/Downloads/KORA_Studio_3.7.4.2        # cartella dello zip scompattato
bash aggiorna_kora_3.7.4.2.sh --verifica  # non modifica nulla
bash aggiorna_kora_3.7.4.2.sh --applica   # backup in ~/KORA_backup_3.7.4.2_<data>
```

Nella fase `Font del Marchio: la dimensione arriva ai pixel?` compaiono le altezze a
70 e 90 px: attese ≈ 51 e ≈ 65–82 px, non 8.

Poi, per vedere coi propri occhi il difetto corretto: aprire
`KORA_3.7.4.2_prima_velo_imposto.jpg` e `KORA_3.7.4.2_anteprima_manuale.jpg` — stesso
testo, stesso colore manuale; nella prima il motore ci metteva sotto un velo nero, nella
seconda no.

Se dopo `--applica` qualcosa non torna:

```bash
bash aggiorna_kora_3.7.4.2.sh --rollback  # riporta la 3.7.4.1 e la riavvia
```
