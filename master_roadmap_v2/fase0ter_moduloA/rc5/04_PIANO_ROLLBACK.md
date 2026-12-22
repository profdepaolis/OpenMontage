# RC5 (3.7.5.3) — piano di rollback

Il rollback non è un'ipotesi: è una fase del collaudo (`--fase 2`) e una procedura
scritta. Le regole sono quelle dell'installer, che non negozia:

* **nessun backup verificato = nessuna modifica**. Se il backup non si apre, o non
  supera `integrity_check`, l'aggiornamento si ferma prima di toccare il codice;
* **i dati non si toccano**: `kora_data`, `assets`, `.env`, `config.yaml`,
  `.kora_master.key` e la firma sonora restano dove sono; il rollback del codice
  non ripristina i dati perché i dati non sono stati sostituiti;
* **ogni passo lascia un'impronta**: SHA-256 del backup, dell'archivio dei dati,
  del database prima e dopo, e il registro delle evidenze.

## 1. Prima dell'aggiornamento (automatico)

`aggiorna_kora_3.7.5.3.sh` crea un backup in `~/KORA_backups_3.7.5.3/<data-ora>/`
e lo verifica. Il percorso esatto compare in `riepilogo.txt` e in
`rapporto_installer.json` (`"backup"`), insieme alla riga di rollback pronta:

```
bash aggiorna_kora_3.7.5.3.sh --rollback <cartella-backup> --ripristina-dati
```

## 2. Rollback del codice (senza toccare i dati)

```bash
bash aggiorna_kora_3.7.5.3.sh --rollback "$HOME/KORA_backups_3.7.5.3/<data-ora>"
```

Riporta il codice alla versione precedente. `kora_data`, `assets`, `.env` e le
chiavi restano com'erano: è il rollback che serve quando il problema è il codice.

## 3. Rollback completo (codice + dati)

```bash
bash aggiorna_kora_3.7.5.3.sh --rollback "$HOME/KORA_backups_3.7.5.3/<data-ora>" --ripristina-dati
```

Usa `--ripristina-dati` **solo** se i dati sono stati danneggiati: riporta anche
`kora_data` alla copia di prima, quindi tutto ciò che è stato prodotto dopo
l'aggiornamento (progetti nuovi, export nuovi) va perso. La scelta è del PO e va
fatta con il backup verificato davanti.

## 4. Che cosa il rollback **non** riporta indietro

* le **clip già rigenerate** dalla 3.7.5.3 (hanno un contrassegno nuovo): tornando
  alla versione precedente la cache viene riusata con la vecchia regola «basta che
  il file esista». È il motivo per cui la 3.7.5.3 esiste: dopo un rollback, il
  difetto 624/625 torna possibile;
* i **contrassegni** `.meta.json` restano sul disco: la versione precedente li
  ignora, la 3.7.5.3 li usa. Non sono un problema, sono la traccia;
* i **manifest di export** già scritti con il blocco `eseguibili`: la versione
  precedente li legge come campi in più (nessuna riscrittura, nessun errore).

## 5. Come si prova, prima di averne bisogno

```bash
bash collaudo_cumulativo_3753.sh --fase 2 --cartella "<copia isolata dell'installazione>"
```

La fase 2 esegue il rollback **sulla copia** e verifica che l'installazione
originale non sia stata toccata. Se la copia non c'è, la fase dichiara
`NOT_TESTED` ed esce con 2: nessun PASS per cortesia.

## 6. Dopo il rollback: che cosa controllare

1. `bash collaudo_cumulativo_3753.sh --fase 3 --cartella "<installazione>"` —
   struttura, database integro, `.venv` riusabile.
2. `bash verifica.sh` (se presente nell'installazione) — controllo locale rapido.
3. Guardare il pannello Revisioni: se mostra un export come `storico`, è la
   verità; nessun file è stato riscritto.
