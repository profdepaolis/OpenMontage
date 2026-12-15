# KORA Studio 3.7.2-hotfix.3 · anteprime stabili

Correzione circoscritta alle anteprime del Typography Studio. Non tocca il motore
tipografico, i progetti, il database, i materiali, le impostazioni artistiche, i
motori vocali, la firma sonora, i Voice ID né Cartesia (zero chiamate).

## Cosa c'era che non andava

`typography_studio.py` scriveva il fotogramma di fondo dell'anteprima in **un solo
file per progetto e scena** (`cache/tipografia/frame_<progetto>_<scena>.png`) e lo
rileggeva subito. Con due anteprime sovrapposte succedevano due cose:

* si leggeva il PNG **mentre FFmpeg di un'altra richiesta lo stava scrivendo**:
  `SyntaxError: broken PNG file`, `OSError: image file is truncated`,
  `OSError: broken data stream when reading image file`;
* si leggeva il file condiviso **dopo** che un'altra richiesta lo aveva sostituito
  con un istante diverso: anteprima con il fotogramma sbagliato, visibile sui video.

## Cosa cambia

Motore:

1. ogni richiesta estrae su un file **proprio** e legge quello;
2. si aspetta che il file sia stabile e lo si **valida** (`Image.verify`) prima di usarlo;
3. la cache condivisa si aggiorna per copia + `os.replace`, che è atomico;
4. lettura protetta: se il fotogramma non è leggibile si usa il fondo neutro e
   l'anteprima risponde lo stesso. **Nessun** `LOAD_TRUNCATED_IMAGES`.

Interfaccia (richiede ricompilazione, vedi sotto):

* numero progressivo per richiesta: la risposta che arriva dopo una più recente
  viene scartata e non sovrascrive il pannello;
* su errore transitorio resta a schermo l'ultima anteprima valida, con un avviso.

## Come si usa

Prima si guarda, poi si scrive. Nessuna installazione automatica: decidi tu.

```
bash aggiorna_kora_hotfix3.sh --verifica
```

Legge l'installazione e dice se i punti da correggere ci sono; non modifica niente.
Se il file non è quello atteso si ferma.

```
bash aggiorna_kora_hotfix3.sh --applica
```

Ferma il backend, fa il backup, corregge i due file, ricompila l'interfaccia se
trova `npm` e `node_modules`, riavvia il backend e verifica che risponda.

```
bash aggiorna_kora_hotfix3.sh --applica --progetto prj_0302128027 --scene 3,5
```

Come sopra, e alla fine esegue il collaudo di concorrenza: 100 richieste con 1, 2,
5 e 10 contemporanee sullo stesso fotogramma. L'esito è superato solo con zero
errori, zero PNG corrotti e nessuna immagine diversa a parità di richiesta.

Se l'installazione non è in `~/Documents/Kora Studio Light`, aggiungi
`--cartella "/percorso/giusto"`.

## Tornare indietro

Lo script stampa la cartella di backup. Per ripristinare:

```
bash aggiorna_kora_hotfix3.sh --rollback "$HOME/KORA_backup_hotfix3_<data>"
```

Rimette i due file e la build dell'interfaccia, riavvia il backend e verifica.

## Cosa resta da sapere

* `/api/versione` elenca i moduli caricati solo dall'hotfix.2 in poi. Se non li
  elenca (installazione ferma all'hotfix.1), lo script te lo dice: la correzione è
  applicata e il processo riavviato, ma l'impronta del modulo non è confrontabile
  da lì.
* Se `npm` non c'è, il backend viene corretto comunque; il pannello resta quello di
  prima finché non ricompili (`npm ci && npm run build` in
  `kora_studio/frontend`). Il difetto delle anteprime è nel backend: si risolve
  anche senza ricompilare.
* Il collaudo richiede `Pillow`; se manca, verifica la struttura del JPEG invece
  dei pixel e lo dichiara.
