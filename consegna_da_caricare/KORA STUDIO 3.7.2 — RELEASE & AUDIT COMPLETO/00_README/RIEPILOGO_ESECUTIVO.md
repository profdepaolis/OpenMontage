# RIEPILOGO ESECUTIVO — KORA Studio 3.7.2 (revisione audit)

**19 novembre 2026 · commit `__COMMIT_RELEASE__` · branch `arena/36db4987-openmontage`**

## Cosa puoi fare oggi

| Puoi | Non puoi ancora |
|---|---|
| leggere la matrice sui **14 capitoli del mandato** | dichiarare il Teaser 01 **definitivo** |
| usare il **colore HEX manuale** nel Typography Studio (salvato e applicato nel render) | dichiarare la **firma sonora** conforme |
| eseguire il **collaudo di accettazione** con i materiali originali (script pronto) | installare la release sul tuo Mac (protocollo) |
| aggiornare con uno **script macOS riscritto e collaudato** | dire che la **pronuncia** è a posto (procedura pronta, non eseguita) |
| leggere il **log della suite** con ffprobe reale | dichiarare la suite verde **su macOS** |

## I numeri

- **Matrice (14 capitoli originali):** 5 PASS · 6 PARTIAL · 1 FAIL · 1 NOT TESTED · 1 BLOCKED.
- **Test del ciclo:** 68 (14 + 31 + 13 + 10), con il test v3.0 reso deterministico.
- **Suite completa:** **606 passed · 3 skipped · 0 failed** in 20 min 21 s, con **ffprobe 4.0.2 reale** — log in `03_TEST_E_QA/suite_pytest_finale_ffprobe_reale.txt`.
- **QA sul video dimostrativo:** 12 controlli su 12 PASS, contrasto peggiore **4,64:1** misurato sui fotogrammi del MP4.
- **Collaudo end-to-end:** 30 PASS · 0 FAIL · 0 WARNING.
- **Pannello:** `tsc --noEmit` exit 0, `next build` riuscito con il nuovo controllo colore.
- **Installer macOS, collaudo su installazione simulata:** positivo **21 PASS / 0 FAIL / 1 WARN**; negativo SHA **exit 1** con installazione intatta; negativo archivio corrotto **exit 1**; negativo backup **exit 1** senza toccare nulla; **rollback** con hash del codice identico all'originale e `kora_data` intatta.

## Le tre cose aperte, in chiaro

1. **Firma sonora assente** → capitoli 5 e 10 FAIL/PARTIAL, video **provvisorio**. Il QA che la dava «PASS perché non richiesta» è un errore: dichiarato, non ripetuto.
2. **Materiali del Teaser originale assenti nella sandbox** → capitolo 13 **BLOCKED**. Il comando per eseguirlo sul tuo Mac è dentro `LEGGIMI_PRIMA.md`.
3. **Pannello non cliccato in un browser** → capitolo 3 PARTIAL (la guida rapida è stata scritta).

## Cosa non troverai qui (e va bene così)

Nessun file di riempimento: niente screenshot finti, niente firma sonora inventata,
niente log ricostruito a mano, niente test «verde» ottenuto disattivando il requisito.
Le assenze sono scritte in `01_REPORT_TECNICI/REPORT_FINALE_AUDIT_3.7.2.md` § 5 e in
`03_TEST_E_QA/ANOMALIE_APERTE.md`.
