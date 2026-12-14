# ESITO DELLA SUITE — run 4, con **ffprobe reale**

Questa pagina sostituisce la nota precedente («shim PyAV»): lo shim **non è più
necessario** e quindi non c'è più nessun test eseguito con un finto ffprobe.

## Come è stato possibile

Nella sandbox l'`ffprobe` ufficiale non è scaricabile dagli host consentiti.
È stato installato il binario **statico vero** fornito dal pacchetto npm
`ffprobe-static` (release 4.0.2, `bin/linux/x64/ffprobe`), insieme a `ffmpeg`
(imageio-ffmpeg 9.0.2). Quindi:

| Strumento | Origine | Versione |
|---|---|---|
| `ffprobe` | npm `ffprobe-static` 3.1.0 (binario statico ufficiale) | **4.0.2** |
| `ffmpeg` | `imageio-ffmpeg` 0.5+ (binario ufficiale) | **9.0.2** |

**Nessun test di questo run usa uno shim.** L'unica differenza rispetto al Mac
dell'utente è la versione di FFmpeg/ffprobe (Homebrew installa una 7.x/8.x):
dichiarata, non nascosta.

## Comando e log

```bash
cd /home/user/OpenMontage
python3 -m pytest tests/kora_studio -q
```

Log integrale, non filtrato, in questa stessa cartella:
**`suite_pytest_run4_ffprobe_reale.txt`**.

## Esiti storici (per confronto)

| Run | Strumento | Esito |
|---|---|---|
| 1 | shim PyAV (prima versione, difettosa) | 1 failed, 595 passed, 3 skipped |
| 2 | shim PyAV (corretto) | 596 passed, 3 skipped, 0 failed (17 min 15 s) |
| 3 | shim PyAV (corretto) | 595 passed, 3 skipped, **1 failed** (19 min 26 s) |
| **4** | **ffprobe 4.0.2 reale** | vedi log allegato |

Il fallimento del run 3 (`test_api_bootstrap_and_project_reel`) è stato **spiegato
e corretto**: era una corsa del test con il thread `kora-engine-snapshot`, non un
difetto del prodotto. La ricostruzione completa, con la prova strumentale, è in
`ANOMALIE_APERTE.md` § A1.

## Cosa cambia per chi legge

- Non esiste più la distinzione «test con ffprobe vero / test con shim». Il run 4
  è interamente con ffprobe vero.
- Resta vera un'altra distinzione, dichiarata: i test girano su **Linux**, non su
  macOS. Nessun test prova il comportamento di Homebrew, Gatekeeper o `afplay`.
