# MAC-03 — A/B sullo stesso scenario, stesso pacchetto

Scenario: `prova_copia_isolata_3753.sh` con il pacchetto rc3, installazione finta 3.7.5.2,
`--applica --no-avvio --sì --porta 8021`. Unica variabile: lo script dell'installer.

| script | RIEPILOGO | codice di uscita |
|---|---|---|
| `aggiorna_kora_3.7.5.3.sh` @ `491e36c` (RC2) | PASS 58 · FAIL 2 · WARN 14 — «Esito: FAIL» | **0** |
| `aggiorna_kora_3.7.5.3.sh` @ RC3 (corretto) | PASS 58 · FAIL 2 · WARN 14 — «Esito: FAIL» | **1** |

Le due corse hanno gli stessi conteggi: cambia solo il codice di uscita. La causa è la
cattura del codice di `riepilogo` prima degli `echo` finali: in RC2 `exit $?` leggeva
lo stato dell'ultimo `echo` (0).

## Righe originali

### RC2 (difetto)
```
$ grep -n "Codice sostituito" /tmp/prova_iso_OLD/prova.log   # da prova_copia_isolata
PASS Codice sostituito sulla copia · VERSIONE 3.7.5.3 · exit 0
$ tail -3 /tmp/prova_iso_OLD/applica.log
RIEPILOGO  KORA Studio Light 3.7.5.3 · ...
   PASS 58 · FAIL 2 · WARN 14
   Esito: FAIL — le righe FAIL qui sopra dicono cosa non è andato.
```

### RC3 (corretto)
```
$ grep -n "Codice sostituito" /tmp/prova_iso3/prova.log
PASS Codice sostituito sulla copia · VERSIONE 3.7.5.3 · exit 1
$ tail -3 /tmp/prova_iso3/applica.log
RIEPILOGO  KORA Studio Light 3.7.5.3 · ...
   PASS 58 · FAIL 2 · WARN 14
   Esito: FAIL — le righe FAIL qui sopra dicono cosa non è andato.
```

Entrambe le corse: 19 controlli · 19 PASS · 0 FAIL (nessuna regressione).
I due FAIL sono d'ambiente della copia finta (nessun `.venv` reale, nessun database vero):
sono dichiarati, non mascherati.
