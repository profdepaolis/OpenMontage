# Evidenze del collaudo dello script

I log con suffisso **`_finale`** sono quelli validi: sono stati prodotti con lo script
nella versione consegnata e con il pacchetto `9b36ed4e…` (commit `d49ab68c…`).

**Come è stata costruita l'installazione simulata** (dichiarato, perché nessuno lo
indovinerebbe): il pacchetto 3.7.2 è stato estratto in `/tmp/sim_kora`, la sola riga
`version="3.7.2"` di `kora_studio/api/app.py` è stata riportata a `3.7.1` (lo script
legge la versione da lì), e sono stati creati dati finti: `.env`, `kora_data/vault`,
`kora_data/projects/demo_reel/`, `kora_data/brand/sonic_signature/firma_kora.wav`,
`kora_data/kora_studio.db`. Sono finzioni **dichiarate**: servono a provare che lo
script non li perda, non a dimostrare che il prodotto funziona.

| File | Cosa prova | Esito |
|---|---|---|
| `collaudo_positivo_finale.log` | aggiornamento 3.7.1 → 3.7.2 su installazione simulata | 21 PASS · 0 FAIL · 1 WARN, exit 2 |
| `collaudo_negativo_sha256_finale.log` | archivio **valido** ma con contenuto diverso | FAIL al passo 7, exit 1 |
| `collaudo_negativo_zip_finale.log` | archivio **corrotto** (un byte alterato) | FAIL `unzip -t`, exit 1 |
| `collaudo_negativo_backup_finale.log` | backup impossibile (`HOME` in sola lettura) | FAIL al passo 5, exit 1, nulla toccato |
| `collaudo_rollback_finale.log` | ripristino dal backup | PASS, codice 3.7.2 → 3.7.1 |

I log senza suffisso (`collaudo_negativo_sha256.log`, `collaudo_negativo_backup.log`)
sono le prove della **prima** versione dello script e riguardano un pacchetto con
impronta diversa: restano perché sono prove vere, ma non descrivono lo script
consegnato. Non citarli come evidenza della release.

Tutti i log sono stati ripuliti dai codici colore ANSI e non sono stati modificati nel
testo: `collaudo_positivo_finale.log`, per esempio, contiene anche la riga sui processi
e il pid del backend avviato.
