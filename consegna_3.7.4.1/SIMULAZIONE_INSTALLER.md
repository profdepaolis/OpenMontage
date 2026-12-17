# Simulazione dell'installazione 3.7.4.1

La simulazione è stata eseguita **su una copia**, in ambiente isolato: nessun
intervento sull'installazione reale del Mac e nessun intervento sul database
dell'utente.

## Prepazione della copia

```
mkdir -p /tmp/instB
git archive e9fc0d7 kora_studio | tar -x -C /tmp/instB   # codice 3.7.4, esattamente com'è installato
mkdir -p /tmp/instB/kora_data
```

La copia parte **senza** `assets/`: è la condizione vera del Mac, dove il pacchetto
3.7.4 non conteneva i font.

## `--verifica` (non modifica nulla)

```
KORA Studio 3.7.4.1 · correzione audit macOS Intel
        installazione: /tmp/instB
        pacchetto:     /tmp/pkg3741/KORA_Studio_3.7.4.1

0/6 · integrità del pacchetto
  ✓ MANIFEST.sha256 verificato: ogni file è quello distribuito

Verifica (non modifica nulla)
        installazione: /tmp/instB
        ✓ trovata
        ✓ kora_data
        · font del Marchio nel pacchetto: 3

Pacchetto integro e installazione individuata. Per aggiornare:
  bash aggiorna_kora_3.7.4.1.sh --applica
```

## `--applica`

```
1/6 · stop del backend
  ✓ nessun backend attivo
2/6 · backup del codice attuale
  ✓ 3 font del Marchio nel pacchetto
  ✓ codice salvato in /home/user/KORA_backup_3.7.4.1_20261217-163927
3/6 · installazione del codice 3.7.4.1 e dei font
  ✓ codice sostituito
  ✓ font del Marchio in /tmp/instB/assets/kora
4/6 · dipendenze e interfaccia
        .venv assente: uso python3 di sistema
  ✓ interfaccia compilata inclusa nel pacchetto
6/6 · riavvio e verifica
  ✓ backend attivo

Font del Marchio: la dimensione arriva ai pixel?
        font di marca: /tmp/instB/assets/kora (presente: True)
        · serif: /tmp/instB/assets/kora/PlayfairDisplay.ttf
        · italic: /tmp/instB/assets/kora/PlayfairDisplay-Italic.ttf
        · sans: /tmp/instB/assets/kora/SpaceGrotesk.ttf
        ✓ a 70 px il testo è alto 51 px (soglia 28)
        ✓ a 90 px il testo è alto 65 px (soglia 36)
  ✓ testi alla dimensione richiesta a 70 e 90 px
        versione dichiarata: 3.7.4.1
        ✓ kora_studio.agents.text_overlay: il processo usa il file su disco
        ✓ kora_studio.agents.render_state: il processo usa il file su disco
        ✓ kora_studio.agents.mixer: il processo usa il file su disco
        ✓ kora_studio.agents.voce_diretta: il processo usa il file su disco
        ✓ kora_studio.agents.text_contrast: il processo usa il file su disco
        ✓ kora_studio.agents.fonts: il processo usa il file su disco
        schema 5 · progetti 0 (nel cestino 0)
        ✓ colonne del cestino presenti
  ✓ collaudo di avvio superato

KORA Studio 3.7.4.1 installato.
  · progetti, materiali, database: intatti
  · firma sonora, Voice ID, Cartesia: non toccati
  · font del Marchio: /tmp/instB/assets/kora (senza, i testi tornano di 8 px)
```

Nel macchina di prova `progetti 0` perché la copia ha un `kora_data` vuoto; sul Mac
compaiono i progetti reali, **senza modifiche** (lo script non tocca il database).

## `--rollback`

```
Ripristino del codice precedente
  ✓ backend fermato
  ✓ codice ripristinato da /home/user/KORA_backup_3.7.4.1_20261217-163927

Riavvio
  ✓ backend riavviato · {"ok":true,"versione":"3.7.4","etichetta":"Arena 3.7.4", ...}
```

Il ritorno alla 3.7.4 è verificato dalla versione dichiarata dal processo
(`3.7.4`), non dal contenuto del backup. I font restano in `assets/kora`: sono
file in più, innocui per il codice vecchio, che li ignora.

## Cosa la simulazione **non** prova

* l'aspetto dei fotogrammi sul Mac: la sonda dell'installer misura il **font**
  (51 px a 70, 65 px a 90), non il video. Il video si verifica con
  `collaudo_ab.py` dopo l'aggiornamento;
* la presenza di `ffprobe` sul Mac (c'è: 8.0.1). In questa sandbox manca, ed è per
  questo che le due verifiche su `ok` dei render risultano **saltate** e non
  fallite;
* il comportamento con una `.venv` vera: qui `.venv` è assente e lo script usa il
  `python3` di sistema, sul Mac userà `.venv/bin/python` come previsto.
