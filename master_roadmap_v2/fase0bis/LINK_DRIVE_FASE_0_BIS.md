# FASE 0-bis — Collegamento al deposito su Drive

**Documento**: collegamento · **Data**: 20 dicembre 2026
**Cartella ufficiale della Master Roadmap**: `1Bn61prMskPnwi012g9R5EqvhHo5k2UGV`
**Cartella della consegna**: **«FASE 0-bis»** — `15HvActXUwTrzcNYVssAEPjj2_WqBhlx9`
<https://drive.google.com/drive/folders/15HvActXUwTrzcNYVssAEPjj2_WqBhlx9>
**Cartella della consegna precedente**: «FASE 0» — `1P0ulgntX3pfD668z3h473HhTkNWe73Bv` (non toccata)

La Fase 0-bis è depositata in una **sottocartella separata**: la consegna della Fase 0 resta
com'è, comprese le impronte del suo manifest.

---

## Documenti depositati

| # | Documento | ID Drive |
|---|---|---|
| 00 | `00_RAPPORTO_TECNICO_FASE_0_BIS.md` | `1MW8aZhddgG1IYcJ9f4zmALziYjyszfRJ` |
| 01 | `01_ELENCO_MODIFICHE.md` | `1VtAUB2WQFK3tVrHLj-4klAtOWt_Zw4SZ` |
| 02 | `02_MATRICE_V01_V10.md` | `1rdJeNdcDFWiGNe_VrbTOKdcgIhBBAIdc` |
| 03 | `03_RISULTATI_E_CONFRONTI.md` | `1XM3MM3nWpllgA3lxa4vVMXZ3rIwRDd12` |
| 04 | `04_REGISTRO_RESIDUI_E_RICHIESTE.md` | `11QXfuKoH-mWX1byCS5KJBfpXiaqW3qK3` |
| 05 | `05_PIANO_COLLAUDO_MAC_SENZA_SWITCH.md` | `1Q_k-lxT1Tda4x1iKkzLfBw6lVLS_pmih` |
| 06 | `06_INTEGRITA_FIRMA_E_ASSET.md` | `1ynzqoo_3yMvwk--m0rs-4RN_4EXfxbKH` |

## Evidenze depositate (JUnit XML e confronto)

| File | Contenuto | ID Drive |
|---|---|---|
| `junit_pre_accettazione.xml` | i 71 collaudi V01–V10 sulla **Fase 0 consegnata** (51 FAIL) | `1b52ZQ9g3V6FvX2yB8CT7fcSbAttE5uyG` |
| `junit_head_accettazione.xml` | 165 collaudi dei contratti a HEAD (tutti PASS) | `1-geEzYfMnXbR8GJYg4aAZbgR2c11Kx7S` |
| `junit_pre_suite.xml` | suite completa sulla Fase 0 (3 109 PASS / 166 FAIL / 20 ERROR / 195 SKIP) | `1JETikOtr3cqMItC8hXUeVidZFD-8dS5C` |
| `junit_head_suite.xml` | suite completa sulla Fase 0-bis (3 181 PASS / 165 FAIL / 20 ERROR / 195 SKIP) | `1i1udIqlts2IroovZJqwV4TIr1sAljsO6` |
| `confronto_per_identita.md` | confronto generato dai due XML | `12GHdhk3cgB6Wi8Fv2r74EGW1i_1mNL-4` |

Sono nella stessa cartella, senza sottocartelle: il Drive non consente di annidare oltre senza
creare una struttura che il PO non ha chiesto.

---

## Come si verifica il deposito

1. Aprire la cartella `15HvActXUwTrzcNYVssAEPjj2_WqBhlx9`: devono comparire i 7 documenti, le 5
   evidenze, questo collegamento e il manifest.
2. Scaricare il manifest e verificare le impronte con il comando indicato al suo interno.
3. Gli XML sono la prova, non un riassunto: ogni collaudo è identificato da `classname::name`.

## Cosa **non** è stato depositato, e perché

* log integrali della suite (molti MB, non utili oltre gli XML: gli XML contengono gli stessi
  esiti per singolo collaudo);
* il codice: vive nel repository, al commit `434fac8`, e il manifest ne riporta le impronte;
* nulla della cartella «FASE 0» è stato modificato o rimosso.
