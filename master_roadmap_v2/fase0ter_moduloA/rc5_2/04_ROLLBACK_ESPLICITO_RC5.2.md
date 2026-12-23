# RC5.2 · Rollback esplicito

Regola unica, e vale per tutto: **un rollback si fa verso un backup che si sceglie**. Non esiste un backup implicito, non esiste «l'ultimo» scelto dal programma, e nessun backup viene cancellato — né da questi comandi, né dal collaudo.

## 1 · Dentro la copia isolata (macrofase 5)

```bash
bash "$PACCHETTO/collaudo/collaudo_isolamento_3753.sh" --macro 5 --sessione "$SESSA"
```

Senza `--backup`, la macrofase **non fa nulla**: elenca i backup disponibili nella sessione e si ferma con `NOT_TESTED`. Scegli il backup e rilancia:

```bash
bash "$PACCHETTO/collaudo/collaudo_isolamento_3753.sh" --macro 5 \
  --sessione "$SESSA" \
  --backup "$SESSA/backups/<nome del backup scelto>"
```

Esiti possibili:

| esito | significato |
|---|---|
| `PASS Rollback applicato` | la copia è tornata allo stato del backup, con l'impronta verificata |
| `FAIL Rollback` | il ripristino non ha prodotto lo stato atteso: il backup e le evidenze restano, non si ritenta a mano |
| `NOT_TESTED Backup scelto` | manca `--backup`: la macrofase ha elencato e si è fermata |

## 2 · Sull'installazione vera (solo se il collaudo è stato approvato e solo su ordine esplicito)

Il rollback dell'installazione si fa con l'installer, **con backup esplicito e cartella esplicita**:

```bash
bash "$HOME/Documents/Kora Studio Light/aggiorna_kora_3.7.5.3.sh" \
  --rollback --backup "/percorso/del/backup/scelto" \
  --cartella "$HOME/Documents/Kora Studio Light"
```

Senza `--backup` l'installer esce con codice **64** e non tocca nulla: il ripiego «prendi il più recente» è stato rimosso nella RC5.1 e non è tornato.

## 3 · Cosa non si tocca, in nessun caso

- l'asset della firma istituzionale (SHA-256 `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`, 2,586 s): **nessun rollback lo rigenera**, si ripristina solo copiandolo da un backup verificato;
- i progetti `prj_5a32d5e07a`, `prj_4775e0f274`, `prj_0614530f2c`;
- `kora_studio/core/firma_resolver.py`;
- i backup preesistenti nella HOME del PO.

## 4 · Prima di qualunque rollback

1. conserva `evidenze/` della sessione: contiene già i rapporti, anche quelli di FAIL;
2. annota l'impronta dell'installazione attuale (`shasum -a 256` sul database e sui file di stato);
3. verifica che il backup scelto **esista** e sia leggibile;
4. esegui il rollback **una volta**; se l'esito è FAIL, fermati e riporta — non ripetere comandi a mano.

## 5 · Dopo il rollback

```bash
bash "$PACCHETTO/collaudo/collaudo_isolamento_3753.sh" --macro 6 --sessione "$SESSA"
```

La macrofase 6 verifica che l'installazione originale non sia cambiata e riscrive l'indice delle evidenze: è la prova che il rollback non ha lasciato conseguenze fuori dalla copia.
