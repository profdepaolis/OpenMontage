# LIMITI DICHIARATI — l'installazione macOS non è stata collaudata

L'audit della 3.7.2 si è svolto **interamente su Linux**, dentro una sandbox senza display e senza
accesso a un Mac. Per questo il capitolo 14 della matrice è **PARTIAL** e queste righe esistono.

## Non eseguito

| Cosa | Perché | Cosa vuol dire |
|---|---|---|
| `aggiorna_kora_3.7.2.sh` su un Mac | non c'è un Mac raggiungibile | collaudato su installazione simulata Linux (positivo, tre negativi, rollback); su macOS non eseguito |
| `npm ci` + `npm run build` | nessun `node_modules` in questa sessione | non sappiamo se il pannello compila sull'ambiente dell'utente |
| `brew install` dei prerequisiti | nessun Homebrew qui | le istruzioni non sono state provate |
| Gatekeeper sul file `.command` | nessun macOS | è possibile il blocco «sviluppatore non identificato» |
| `lsof` sulla porta 8020 | comando macOS/Linux, non provato nel contesto utente | la verifica può dare esito diverso |
| Rollback 3.7.2 → 3.7.1 | nessuna installazione 3.7.1 su cui tornare | la procedura è scritta, non provata |

## Rischio residuo

Il rischio principale **non** è la perdita di dati: la 3.7.2 non migra nulla e l'installazione fa un
backup datato delle preferenze. Il rischio è **un'installazione che si ferma a metà** per un
prerequisito mancante. Per questo lo script controlla tutto **prima** di modificare qualcosa e si ferma
con un messaggio che indica il comando da eseguire.

## Cosa fare se fallisce

1. Non forzare: leggere la riga `[X]` dell'output, che dice **quale** controllo è fallito.
2. Se è un prerequisito, installarlo (`brew install …`) e rilanciare.
3. Se è un import Python, copiare il traceback: indica il modulo e la dipendenza mancante.
4. Se è il frontend, cancellare `kora_studio/frontend/node_modules` e rilanciare.

## La sola cosa che serve per chiudere il capitolo 14

Eseguire lo script su un Mac (anche dell'utente, **dopo** la chiusura dell'audit) e riportare l'output
completo della verifica finale. Con quell'output il capitolo passa a PASS o torna con un difetto
concreto da correggere.
