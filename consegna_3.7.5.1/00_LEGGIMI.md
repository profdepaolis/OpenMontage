# 3.7.5.1 — Importazione tipografica senza perdite

Consegna di **sviluppo**. Nessuna installazione sul Mac, nessuna chiamata a
Cartesia, nessuna rigenerazione della firma sonora, nessun dato reale toccato.

## In una riga

Nella 3.7.5 un testo scritto nel JSON con `posizione: "bottom"` e `dimensione: 73`
arrivava al video come `center` e 60 px: l'importatore leggeva **solo** il blocco
`stile` annidato, la precedenza metteva il progetto sopra il file, il contrasto
automatico aggiungeva un riquadro che nessuno aveva autorizzato e le transizioni
dichiarate non avevano consumatore. La 3.7.5.1 corregge le quattro cause: i campi
dichiarati arrivano all'elemento, la decisione è **per singolo campo** con
provenienza dichiarata, il contrasto distingue la **misura** dall'autorizzazione a
modificare il visual, e ciò che non viene applicato viene **detto**.

## Documenti

| file | contenuto |
| --- | --- |
| `01_esito.md` | causa per causa: che cosa era rotto, che cosa è cambiato, dove nel codice |
| `02_importazione_e_precedenze.md` | vocabolario dei campi conservati, sinonimi, conflitti, livelli e ambiti, `false`/`0` |
| `03_contrasto_e_trasparenza.md` | `autorizzazione` (`negata`/`esplicita`/`ereditata`), cosa succede al fotogramma, transizioni registrate e non applicate |
| `04_collaudo_32_prove.md` | le 32 prove del collaudo isolato: esito sul motore 3.7.5.1 e sulla baseline 3.7.5 |
| `05_evidenze_e_misure.md` | i PNG prodotti, le misure sui pixel, come riprodurre ogni numero |
| `06_suite_e_limiti.md` | suite `tests/kora_studio`, confronto con la baseline, e ciò che **non** è stato possibile provare qui |
| `07_SPEC_CHATGPT_3.7.5.1.md` | la scheda per ChatGPT: cosa può scrivere nel JSON, cosa ottiene, cosa non deve aspettarsi |
| `08_COLLAUDO_SUL_MAC.md` | la checklist da eseguire sulla tua installazione, con i comandi e i valori attesi |
| `evidenze/` | `collaudo.json`, `fotografia.json`, i due PNG della tipografia, il log della suite |

## Cosa ho fatto e cosa **non** ho fatto

Fatto, e verificato: importazione, precedenze, provenienza, contrasto,
dichiarazioni nel piano di composizione, suite automatizzata, build del pannello
(`tsc --noEmit` pulito, `next build` riuscito), confronto con la baseline.

**Non** fatto, e dichiarato: il render MP4 e le misure sui fotogrammi del video
(qui non c'è `ffmpeg`), il collaudo sulla tua macchina, e qualunque installazione.
Il collaudo reale resta da eseguire con `08_COLLAUDO_SUL_MAC.md`: fino ad allora
la 3.7.5.1 è **pronta per il collaudo**, non «approvata per l'uso operativo».

## Riproducibile

```
KORA_DATA_DIR=/tmp/kdata PYTHONPATH=. python tools/collaudo_3751/collaudo_3751.py --out /tmp/collaudo_3751
KORA_DATA_DIR=/tmp/kdata PYTHONPATH=. python -m pytest tests/kora_studio -q
```

Lo stesso comando, puntato alla baseline (`git worktree add /tmp/base375 v3.7.5-mac-intel-baseline`),
produce 22 FAIL: le prove sanno fallire.
