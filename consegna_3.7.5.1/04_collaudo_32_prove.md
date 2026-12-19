# Le 32 prove del collaudo

Un comando, due motori. Il collaudo è `tools/collaudo_3751/collaudo_3751.py`;
gli output integrali sono in `evidenze/collaudo_3751.json` (3.7.5.1) e
`evidenze/collaudo_baseline_375.json` (baseline 3.7.5).

```
# 3.7.5.1
KORA_DATA_DIR=/tmp/kdata PYTHONPATH=. python tools/collaudo_3751/collaudo_3751.py --out /tmp/collaudo_3751

# baseline (tag v3.7.5-mac-intel-baseline)
git worktree add /tmp/base375 v3.7.5-mac-intel-baseline
cd /tmp/base375 && KORA_DATA_DIR=/tmp/kdata_base PYTHONPATH=/tmp/base375 \
  python tools/collaudo_3751/collaudo_3751.py --out /tmp/collaudo_3751_base
```

## Perché queste prove

Sono scritte perché **falliscano** sul motore 3.7.5. Ogni riga corrisponde a un difetto
descritto in `consegna_3.7.5/10_AUDIT_IMPORTAZIONE_TIPOGRAFIA.md`: se una prova passa
anche sulla baseline, non sta misurando nulla di nuovo.

## Che cosa coprono

| gruppo | prove | che cosa guardano |
| --- | --- | --- |
| importazione | 13 | geometria, tempi, animazioni, colore, famiglia, sinonimi, doppie scritte, avvisi |
| pannello | 1 | la provenienza per campo che il pannello mostra davvero |
| precedenze | 6 | solo JSON, preset che non scavalca, manuale di progetto e di scena, persistenza, campi non toccati |
| contrasto | 6 | autorizzazione negata/esplicita, nessun intervento, ombra dichiarata, misura e colore |
| evidenze | 2 | il PNG della scena 4, e la dimensione che arriva ai pixel |
| piano | 4 | scene, contrasto dichiarato, transizioni registrate e non applicate, fonti |

## Esito, prova per prova

| prova | baseline 3.7.5 | 3.7.5.1 |
| --- | --- | --- |
| `import.avvisi` | FAIL | PASS |
| `import.scena2.geometria` | FAIL | PASS |
| `import.scena2.tempi` | PASS | PASS |
| `import.scena2.animazioni` | FAIL | PASS |
| `import.scena4.geometria` | FAIL | PASS |
| `import.scena4.tempi` | PASS | PASS |
| `import.scena4.animazioni` | FAIL | PASS |
| `import.scena1.colore_font` | FAIL | PASS |
| `import.scena2.colore_font` | FAIL | PASS |
| `import.scena3.colore_font` | FAIL | PASS |
| `import.scena4.colore_font` | FAIL | PASS |
| `import.scena3.sinonimi` | FAIL | PASS |
| `import.doppie_scritte` | PASS | PASS |
| `pannello.provenienza` | FAIL | PASS |
| `precedenze.solo_json` | FAIL | PASS |
| `precedenze.preset_non_scavalca_import` | FAIL | PASS |
| `precedenze.manuale_progetto` | FAIL | PASS |
| `precedenze.manuale_scena` | PASS | PASS |
| `precedenze.persistenza` | PASS | PASS |
| `precedenze.campi_non_toccati` | FAIL | PASS |
| `contrasto.autorizzazione_negata` | FAIL | PASS |
| `contrasto.nessun_intervento` | FAIL | PASS |
| `contrasto.ombra_dichiarata` | PASS | PASS |
| `contrasto.misura_presente` | PASS | PASS |
| `contrasto.colore_non_cambiato` | PASS | PASS |
| `contrasto.autorizzazione_esplicita` | FAIL | PASS |
| `evidenza.scena4_png` | PASS | PASS |
| `piano.scene` | PASS | PASS |
| `piano.contrasto_dichiarato` | FAIL | PASS |
| `piano.transizioni_non_applicate` | FAIL | PASS |
| `piano.fonti` | FAIL | PASS |
| `evidenza.il_carattere_arriva_ai_pixel` | FAIL | PASS |

**Totale:** baseline **10 PASS / 22 FAIL** · 3.7.5.1 **32 PASS / 0 FAIL**.

## Le tre prove che passano anche prima (e perché restano)

* `import.scena2.tempi`, `import.scena4.tempi` — i tempi dei testi erano già corretti nella
  3.7.5: servono a **non** romperli (regressione).
* `import.doppie_scritte` — il conteggio è giusto in entrambe le versioni su questo file (le
  doppie scritte nascevano dai campi legacy, che qui non ci sono): la prova resta perché è
  il controllo che il collaudo reale deve ripetere.
* `precedenze.manuale_scena`, `precedenze.persistenza`, `contrasto.ombra_dichiarata`,
  `contrasto.misura_presente`, `contrasto.colore_non_cambiato`, `piano.scene`,
  `evidenza.scena4_png` — comportamenti già corretti nella 3.7.5 (o controlli di sanità), e
  verificano che le correzioni non li abbiano rotti.

## Che cosa **non** è in queste 32 prove

* il render MP4 e i fotogrammi del video: `ffmpeg` non c'è in questo ambiente;
* la firma sonora in riproduzione: l'asset vive sul Mac. Il confronto qui è sul **piano**
  (`fotografia.firma`), identico alla baseline;
* il comportamento dell'interfaccia a schermo: il pannello è stato compilato
  (`tsc --noEmit` pulito, `next build` riuscito) e i suoi dati sono verificati dal lato
  server (`pannello.provenienza`), ma nessun browser è stato aperto qui. Il punto 4 di
  `08_COLLAUDO_SUL_MAC.md` è proprio questo.
