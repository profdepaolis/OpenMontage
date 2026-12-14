# ESITO DELLA SUITE — run finale, con **ffprobe reale**

Questa pagina sostituisce la nota precedente («shim PyAV») e il run 4: lo shim **non è
più necessario**, quindi non esiste più nessun test eseguito con un finto ffprobe.

## L'esito, in una riga

```
606 passed, 3 skipped, 5 warnings in 1221.51s (0:20:21)
```

**0 fallimenti.** Log integrale, non filtrato, non ritoccato:
`03_TEST_E_QA/suite_pytest_finale_ffprobe_reale.txt` (36 righe: l'avvio di pytest, i
punti di avanzamento, i 5 avvisi e il riepilogo).

## Comando

```bash
cd /home/user/OpenMontage
python3 -m pytest tests/kora_studio -q -p no:cacheprovider
```

## Gli strumenti usati davvero

| Strumento | Origine | Versione |
|---|---|---|
| `ffprobe` | npm `ffprobe-static` 3.1.0 (binario statico ufficiale, `bin/linux/x64/ffprobe`) | **4.0.2** |
| `ffmpeg` | `imageio-ffmpeg` (binario ufficiale) | **9.0.2** |

Nella sandbox l'`ffprobe` ufficiale non è scaricabile dagli host consentiti: il pacchetto
npm contiene il binario statico vero, non un surrogato Python. **Nessun test di questo
run usa uno shim.**

## Perché questo run e non il precedente

Il run 4 della suite stava scrivendo il proprio log dentro la cartella di consegna
quando un `git checkout` necessario per allineare il repository al remoto ha sostituito
il file: il processo ha continuato a scrivere su un inode non più raggiungibile e il
log si è fermato al 15 %. Non l'ho ricostruito. Ho fermato quel run, ne ho avviato uno
nuovo scrivendo in `/tmp`, e ho copiato il file nella consegna **a run concluso**
(anomalia **A5** in `ANOMALIE_APERTE.md`).

## Esiti storici (per confronto)

| Run | Strumento | Esito | Durata |
|---|---|---|---|
| 1 | shim PyAV (prima versione, difettosa) | 1 failed, 595 passed, 3 skipped | ~18 min |
| 2 | shim PyAV (corretto) | 596 passed, 3 skipped, 0 failed | 17 min 15 s |
| 3 | shim PyAV (corretto) | 595 passed, 3 skipped, **1 failed** | 19 min 26 s |
| 4 | ffprobe 4.0.2 reale | interrotto: log troncato (A5) | ~19 min (perso) |
| **finale** | **ffprobe 4.0.2 reale** | **606 passed, 3 skipped, 0 failed** | **20 min 21 s** |

I 3 test saltati sono gli stessi in tutti i run: dipendono da materiali che nella
sandbox non esistono (definiti con `skip`, non nascosti).

Il fallimento del run 3 (`test_api_bootstrap_and_project_reel`) è stato **spiegato e
corretto**: era una corsa del test con il thread `kora-engine-snapshot`, non un difetto
del prodotto. Ricostruzione con la prova strumentale in `ANOMALIE_APERTE.md` § A1;
dopo la correzione quel test è stato eseguito 6 volte di seguito, 6 PASS.

## I 5 avvisi, uno per uno (dal log)

| # | Avviso | Dove | Riguarda |
|---|---|---|---|
| 1 | `StarletteDeprecationWarning`: `httpx` con `starlette.testclient` | `fastapi/testclient.py` | la libreria di test, non il prodotto |
| 2–5 | `DeprecationWarning`: `Image.getdata` | 4 test (`test_v370_screen_texts.py` × 2, `test_v371_contrast_signature.py` × 2) | Pillow lo rimuove nel **2027**; il codice funziona ancora |

In testa al log compare anche un avviso di `pytest-asyncio` sulla configurazione
`asyncio_default_fixture_loop_scope`: è una nota di configurazione, non uno dei 5 del
riepilogo.

Nessuno di questi cambia un esito. Non li ho zittiti con `-W ignore`: si sarebbero
nascosti insieme agli altri.

## Cosa questo run **non** dice

1. Nulla su macOS: gira su Linux. Nessun test prova Homebrew, Gatekeeper o `afplay`.
2. Nulla sulla firma sonora (assente) né sulla pronuncia (procedura pronta, non eseguita).
3. Nulla sull'accettazione del Teaser originale: materiali assenti, capitolo 13 `BLOCKED`.
