# RC5.1 — rollback esplicito, senza fallback impliciti

## 1. La regola

Ogni comando di rollback dice **tre cose**, tutte per esteso:

1. **quale backup** (`--rollback DIR`), con il percorso completo;
2. **quale cartella** riceve il ripristino (`--cartella DIR`);
3. quali dati trattare (`--ripristina-dati` oppure niente: i dati non si toccano).

Se manca il backup, l'installer **si ferma** con codice 64 e stampa l'esempio
esatto e l'elenco dei backup presenti. Se manca la destinazione, si ferma allo
stesso modo. Non esiste più «l'ultimo backup»: quella scorciatoia è stata tolta
dallo script, non solo dalla documentazione.

```bash
bash aggiorna_kora_3.7.5.3.sh --rollback "/percorso/KORA_backup_3.7.5.3_AAAAMMGG-HHMMSS" \
     --cartella "/percorso/della/installazione"
```

Per ripristinare anche i dati:

```bash
bash aggiorna_kora_3.7.5.3.sh --rollback "/percorso/KORA_backup_3.7.5.3_AAAAMMGG-HHMMSS" \
     --cartella "/percorso/della/installazione" --ripristina-dati
```

## 2. Dove stanno le cose (percorsi effettivi dell'installer)

| che cosa | percorso reale |
|---|---|
| installazione in uso | `~/Documents/Kora Studio Light` (oppure quello passato a `--cartella`) |
| database dell'installazione | `<installazione>/kora_data/kora_studio.db` |
| backup creato dall'installer | `$HOME/KORA_backup_3.7.5.3_<AAAAMMGG-HHMMSS>/` |
| backup **del collaudo** | `<sessione>/home/KORA_backup_3.7.5.3_<AAAAMMGG-HHMMSS>/` |
| evidenze dell'installer | `$HOME/KORA_evidenze_3.7.5.3/<AAAAMMGG-HHMMSS>/` |
| evidenze del collaudo | `<sessione>/evidenze/` |
| registro dei backup della sessione | `<sessione>/backups.tsv` |

Nel collaudo la HOME è quella della sessione: i backup **non** finiscono nella
tua HOME. Questo è il punto: un rollback di collaudo non deve poter toccare i
backup veri.

## 3. Rollback dentro il collaudo (consigliato)

```bash
# 1) quali backup appartengono alla sessione (e sono quindi usabili)
python3 collaudo/sessione_collaudo_3753.py --sessione "<sessione>" --elenca

# 2) rollback su un backup scelto, per percorso
bash collaudo/collaudo_isolamento_3753.sh --macro 5 --sessione "<sessione>" \
  --backup "<sessione>/home/KORA_backup_3.7.5.3_AAAAMMGG-HHMMSS"
```

La macrofase 5 rifiuta un backup che non appartiene alla sessione, anche se il
percorso esiste. Non c'è modo di farle scegliere «il più recente».

## 4. Che cosa NON si fa

* non si esegue `--rollback` senza percorso, sperando che scelga bene;
* non si ripristina sopra una cartella diversa da quella dichiarata;
* non si usa un backup trovato cercando nella HOME: se non è registrato nella
  sessione, per il collaudo non esiste;
* non si cancella nessun backup a mano: la pulizia passa da
  `sessione_collaudo_3753.py --pulisci --conferma`, che tocca solo i percorsi
  registrati dentro la sessione.

## 5. Se il rollback non serve

Un backup che non viene usato **non va cancellato**: si lascia dov'è, con il suo
`MANIFEST.txt`. La sessione si chiude con la macrofase 6 (evidenze) e resta su
disco con l'indice; si cancella solo quando le evidenze sono state archiviate, e
solo con lo strumento della sessione.
