# Simulazione dell'installer 3.7.4 (eseguita nella sandbox)

Per non far scoprire gli errori dell'installer sul Mac, il percorso completo è stato
eseguito qui su un'**installazione finta** con il codice 3.7.3 già dentro
(`/tmp/fakekora`, `start.sh` che avvia `python -m kora_studio serve --port 8111`),
usando il pacchetto vero e il suo `MANIFEST.sha256`.

| # | Passo | Comando | Esito |
|---|---|---|---|
| 1 | Integrità del pacchetto | `aggiorna_kora_3.7.4.sh --verifica` | ✓ «MANIFEST.sha256 verificato: ogni file è quello distribuito» |
| 2 | Riconoscimento dell'installazione | stesso comando | ✓ trovata `kora_studio/`, `start.sh`, `kora_data` |
| 3 | Stop del backend e backup | `--applica` | ✓ backend fermato (PID), codice salvato in `~/KORA_backup_3.7.4_<data>` |
| 4 | Sostituzione del codice | `--applica` | ✓ `kora_studio/` 3.7.4 installato, interfaccia compilata già presente |
| 5 | Riavvio e verifica dei moduli | `--applica` | ✓ versione **3.7.4**; `text_overlay`, `render_state`, **`mixer`**, **`voce_diretta`**, `text_contrast`: «il processo usa il file su disco»; schema 5, colonna `deleted_at` presente |
| 6 | Rollback | `--rollback ~/KORA_backup_3.7.4_<data>` | ✓ codice 3.7.3 ripristinato, backend riavviato, `/api/versione` torna **3.7.3** |

## Perché contano i passi 5 e 6

* il passo 5 risponde alla domanda che si fa sempre dopo un aggiornamento: *«il processo
  che sta girando usa il codice nuovo o quello vecchio?»*. Le impronte sono calcolate sui
  file importati, quindi non possono mentire;
* il passo 6 dimostra che l'aggiornamento è **reversibile**: se qualcosa non convince, si
  torna al codice di prima senza toccare progetti, materiali, database o firma sonora.

## Cosa la simulazione **non** dimostra

* il comportamento su macOS con `.venv` reale e `pip install` (qui `.venv` non c'era e
  l'installer ha dichiarato «uso python3 di sistema»);
* il collaudo funzionale completo (`--salta-collaudo` in questa prova: i collaudi
  pannelli e A/B sono stati eseguiti a parte, con i risultati in `collaudo_pannelli.json`
  e `collaudo_ab.json`);
* il montaggio della **firma ufficiale** nel MP4, che richiede l'asset vero e il Mac.
