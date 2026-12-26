# KORA Studio 3.7.5.3 — Indice minimo per bonifica SSD (solo lettura, 2026-12-26)

**Regole:** nulla viene cancellato automaticamente da questo elenco.
Ogni riga è una proposta; le eliminazioni le decide il PO, dopo il collaudo
Mac Intel superato. «Superabile» ≠ «eliminabile ora».

## A. Da conservare (indispensabile)

1. `~/Documents/Kora Studio Light/` — baseline 3.7.5.2 operativa (porta 8020).
   NON rimuovere né modificare: è la produzione di riferimento e il termine di
   paragone del rollback. Include la firma vocale approvata
   (SHA-256 d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2).
2. Backup del database della baseline (e copie create dai launcher
   `~/Documents/KORA Studio Backups/`) — tenerne almeno le ultime due.
3. Brand kit, asset di firma, progetti in lavorazione
   (`prj_0614530f2c` e i suoi derivati duplicati) e export storici.
4. Questo repository (sorgente di verità + strumenti di collaudo) e gli ZIP
   RC5.2, HOTFIX1 e Release Candidate con i rispettivi companion `.sha256`
   custoditi in Drive (record in `consegna_3.7.5.3/LINK_DRIVE_RC5_2.md`).
5. Ambienti che servono ancora: `.venv` della baseline (se operativo) e qualsiasi
   ambiente necessario alla normale produzione; Python 3.12.10; FFmpeg 8.0.1-tessus.

## B. Candidati a bonifica dopo il collaudo superato (valutare la dimensione)

6. Chiavi, cache media ed estratti intermedi dei render dei progetti conclusi
   (ad es. `temp_render/`, `cache/`, `.cache/`) una volta che gli export finali
   sono verificati e archiviati.
7. Release precedenti già sostituite (0.0.1/alpha, varianti RC3/RC4) se i loro
   deliverable sono già depositati su Drive e verificati.
8. Pacchetti estratti duplicati in `~/Downloads` / `/tmp` usati per i collaudi.
9. Companion `.sha256` e rapporti di verifica relativi ai soli deliverable
   superset dai nuovi: tenerli solo se servono a tracciare la promozione.
10. Log ruotati più vecchi dei 30 giorni in `~/Library/Logs/KORA Studio/` e
    `kora_data/logs/`, mantenendo l'ultimo log buono e le evidenze collegate a
    ogni collaudo superato.

## C. Mai eliminare in automatico

- Database della baseline; firma vocale; brand kit; progetti non conclusi;
  export unici (Reel, filmati, presentazioni);
  backup; evidenze di collaudo dichiarate valide; qualunque file con SHA-256
  registrato in un MANIFEST/SHA256SUMS che si intende riusare come termine di
  paragone di rollback.

## D. Come fare la bonifica (procedura proposta)

1. Collaudo Mac Intel superato → 2. Approvazione scritta del PO →
3. Archiviare (non cancellare) in un volume freddo i deliverable obsoleti →
4. 7 giorni dopo, se tutto è verde, cancellare copia locale.
5. Aggiornare `consegna_3.7.5.3/` e questo documento con l'elenco effettivo.

## E. Stato al 2026-12-26

Elenco solo *valutativo*: **nessun file è stato eliminato, spostato o
alterato** per redigere questo documento; lo spazio su disco del PO non è stato
ispezionato. La dimensione reale dei candidati in B va misurata sul Mac con
`du -sh` prima di qualunque azione.
