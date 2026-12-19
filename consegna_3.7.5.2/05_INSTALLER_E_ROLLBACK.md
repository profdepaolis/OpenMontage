# 05 — Pacchetto di aggiornamento 3.7.5.2, installer conservativo, rollback

## 1. Cosa contiene il pacchetto

`KORA_3.7.5.2_aggiornamento_macOS_Intel.zip`, con prefisso
`KORA_3.7.5.2_aggiornamento_macOS_Intel/`:

```
app/            codice (kora_studio con l'interfaccia compilata, lib, tools,
                pipeline_defs, schemas, skills, styles, tests)
collaudo/       collaudo_installazione_3752.py · collaudo_firma_3752.py ·
                diagnosi_firma_3752.py · attiva_firma_progetto.py ·
                diagnosi_progetti_tipografia.py · fixtures/ · LEGGIMI.txt
documenti/      00-05 di questa consegna + SPEC_JSON_3.7.5.2.md
VERSIONE        3.7.5.2
SHA256SUMS      impronta di ogni file del pacchetto
aggiorna_kora_3.7.5.2.sh
```

Accanto allo zip: `KORA_3.7.5.2_aggiornamento_macOS_Intel.zip.sha256` (nome e
impronta, verificabile con `shasum -a 256 -c`).

## 2. Come si usa (e cosa NON fa)

```bash
cd ~/Downloads
shasum -a 256 -c KORA_3.7.5.2_aggiornamento_macOS_Intel.zip.sha256
bash aggiorna_kora_3.7.5.2.sh            # verifica: non scrive niente
bash aggiorna_kora_3.7.5.2.sh --applica  # aggiorna, dopo la verifica
```

L'installer **non** installa niente da solo: senza `--applica` fa solo la
verifica, e nessuno lo esegue al posto tuo.

Ordine delle operazioni con `--applica`:

1. verifica preliminare (interprete, versione, marcatori, interfaccia, moduli,
   database, asset della firma, credenziali);
2. **diagnosi tipografica e diagnosi della firma, prima** (sola lettura);
3. impronta di `kora_data` e del database, poi **backup completo bloccante**;
4. chiusura controllata del backend (se è in ascolto);
5. copia del codice nuovo e dei collaudi;
6. **diagnosi tipografica e della firma, dopo**, e confronto:
   * gli stili dei progetti non devono cambiare;
   * lo **stato della firma di ogni progetto non deve cambiare**: l'installer
     non decide la firma, la decide l'utente (A.12);
7. collaudo della firma in ambiente isolato (13 prove + protezione asset);
8. confronto dell'impronta di `kora_data` e del database: devono essere
   **identici byte per byte**;
9. protezione del backup stabile `~/KORA_backup_3.7.5_20261218-222156`:
   impronta registrata all'inizio e confrontata alla fine, e il divieto di
   scriverci dentro resta quello della 3.7.5.1;
10. riepilogo con esito per ogni prova e percorso dei rapporti.

## 3. Le protezioni che vengono dalla 3.7.5.1 (e restano)

* SHA-256 dell'asset della firma registrato **prima** e confrontato dopo ogni
  fase critica, rollback compreso: se cambia, l'installer si ferma;
* nessun glob può pescare il backup stabile della 3.7.5;
* `kora_data` identico prima e dopo (log esclusi);
* rollback disponibile: l'archivio `KORA_backup_3.7.5.2_<data>` è completo e
  ripristinabile dallo stesso script;
* i test che richiedono servizi esterni non vengono eseguiti: nessuna rete.

## 4. Le prove fatte qui (e quelle che restano a te)

Fatte in questo ambiente (Linux, senza macOS e senza ffmpeg):

* costruzione del pacchetto e verifica di `SHA256SUMS` file per file;
* verifica della sintassi dell'installer (`bash -n`) e delle sue chiamate;
* collaudo isolato della firma: 19 PASS, 0 FAIL;
* suite Python completa e suite dedicata (27 test) sul motore 3.7.5.2;
* `npm run build` dell'interfaccia e `tsc --noEmit` senza errori;
* dry-run e `--applica` dello strumento `attiva_firma_progetto.py` su
  un'installazione finta, con controllo «altri progetti modificati: nessuno».

Restano a te, perché richiedono il Mac reale:

* esecuzione dell'installer in verifica e poi con `--applica`;
* apertura dell'interfaccia e uso del comando nel Mixer;
* resa del Reel con la firma e ascolto del risultato;
* conferma che i testi del Teaser 02 siano identici a prima.

## 5. Rollback

Se qualcosa non convince:

```bash
bash aggiorna_kora_3.7.5.2.sh --rollback
```

Riporta il codice alla versione precedente e ripristina il database dal backup
creato prima dell'aggiornamento, ricontrollando:
* database identico a quello salvato;
* asset della firma identico (`SHA256_UFFICIALE` invariato);
* versione dichiarata tornata a quella di partenza.

Se preferisci farlo a mano: chiudi l'app e ricopia `kora_data/kora_studio.db`
dal backup; il codice vecchio è nello zip della 3.7.5.1 (o nel backup).
