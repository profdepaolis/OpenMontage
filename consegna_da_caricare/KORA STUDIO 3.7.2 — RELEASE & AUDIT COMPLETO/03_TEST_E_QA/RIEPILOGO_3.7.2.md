# Consegna KORA Studio 3.7.2 — tipografia unica e contrasto misurato sul video

**Data:** 19 novembre 2026 · **Versione:** 3.7.2 · **Base:** 3.7.1 hotfix.1 (`ff71430`)

Questa cartella contiene la prova eseguibile del ciclo: un Reel prodotto dal
motore JSON, il video esportato, il QA misurato **su quel video** e i fotogrammi
da guardare.

| File | Cosa è |
|---|---|
| `KORA_Teaser_372_Il_Vento.json` | il file Reel (protocollo `kora-reel/2`) da cui nasce tutto |
| `prj_a9b30ccbb4_reel.mp4` | il Reel esportato: 1080×1920, 25 fps, 25,0 s, H.264 + AAC |
| `collaudo_372_report.json` | le 30 verifiche con esito, dettaglio e tempi |
| `qa_finale_file.json` | il QA sul MP4: ogni controllo con il numero misurato |
| `collaudo_372_manifest.json` | il manifest del render: testi, sagome, strategie, contrasti |
| `fotogrammi_372.json` | i 7 fotogrammi di evidenza con il contrasto misurato |
| `evidenze/*.jpg` | i fotogrammi (540×960) estratti dal video + l'anteprima del pannello |

## Esito del collaudo

```
COLLAUDO 3.7.2 · 30 PASS · 0 FAIL · 0 WARNING · 0 non collaudati
```

### Il QA sul file esportato (12 verifiche)

| Verifica | Esito | Misura |
|---|---|---|
| Integrità video | PASS | H.264, 11,58 MB |
| Risoluzione | PASS | 1080×1920 |
| Frame rate | PASS | 25,0 fps |
| Durata | PASS | 25,0 s (dichiarati 25,0 s, scarto +0,00) |
| Traccia audio | PASS | AAC |
| **Leggibilità testi** | **PASS** | 7 testi misurati sul video, peggiore **4,64:1** (soglia 4,5), ≤1,3% delle lettere sotto soglia |
| Safe area testi | PASS | tutti dentro i margini 9:16 |
| Testi duplicati | PASS | 7 testi distinti |
| Payoff una sola volta | PASS | compare 1 volta |
| Logo originale | PASS | sagoma oro nel fotogramma finale, forma 0,92 |
| Firma sonora | PASS | non richiesta da questo progetto |
| Livelli audio | PASS | −14,48 LUFS (obiettivo −14,0 ± 1), true peak −1,3 dBTP (limite −1,0) |

### Contrasto per testo, misurato sul MP4

| Scena | Secondo | Testo | Rapporto | Lettere sotto soglia |
|---|---|---|---|---|
| 1 | 2,10 s | Qualcosa sta cambiando. | **5,22** | 0,0% |
| 2 | 5,50 s | La luce cambia il tempo. | **5,15** | 0,6% |
| 3 | 9,00 s | KORA BEACH CLUB | **5,51** | 0,0% |
| 4 | 12,95 s | Solo il vento, il mare, il tempo giusto. | **4,64** | 1,3% |
| 5 | 17,05 s | 29 · 30 DICEMBRE 2026 | **5,51** | 0,8% |
| 6 | 20,55 s | The Art of Being | **4,82** | 1,0% |
| 7 | 23,55 s | POLICORO · MAR IONIO | **6,13** | 0,0% |

Strategie usate dal motore su questo Reel: `scrim_localizzato`,
`sfondo_semitrasparente` (le due più invasive, perché i fondi sono
effettivamente difficili: ombrelloni in controluce, tavoli chiari, tramonto).

## Il punto del ciclo, in numeri

| | prima (3.7.1) | dopo (3.7.2) |
|---|---|---|
| motori tipografici | 2 (pannello ≠ render) | **1** |
| cosa si misura | media dell'area del riquadro | **distribuzione sotto le lettere**, 5 fotogrammi |
| caso peggiore | p98 per tutti i colori | **p98 e p5**, il peggiore dei due |
| margine di compressione | scavalcabile | **6,08 su 4,5 dichiarato**, non aggirabile |
| file del QA | il piano | **il MP4 esportato** |
| esiti possibili | PASS/FAIL/WARNING | + **NOT_TESTED** (e «pronto» lo richiede) |
| contrasto peggiore sul video | 3,28:1 (dichiarato «garantito») | **4,64:1** (misurato, PASS) |

## Come si ripete

```bash
python tools/collaudo_372.py                 # collaudo completo (~4 minuti)
python tools/collaudo_372.py --senza-render  # solo API e tipografia (~15 secondi)
```

Il collaudo lavora in una cartella isolata: non tocca il Vault né i progetti
dell'installazione.

## Cosa **non** è collaudato (dichiarato)

* macOS reale: finestra, font di sistema, «Apri nel Finder».
* Sintesi vocale Cartesia reale: in sandbox non c'è chiave, la firma sonora qui
  è dichiaratamente non richiesta.
* Il pannello Typography Studio **cliccato in un browser**: è verificato con
  `tsc --noEmit` e `next build` puliti e con i suoi endpoint esercitati dal
  collaudo, ma nessuno ha premuto i pulsanti in una finestra.
* Le varianti di esportazione (con sottotitoli, senza musica) non sono state
  rigenerate in questo ciclo.
