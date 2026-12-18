# 03 — Migrazione dei testi: non distruttiva, reversibile, verificata

`kora_studio/agents/migrazione_testi.py` — protocollo `kora-migrazione-testi/1`.

## Le regole, una per una

| requisito | come è rispettato | prova |
| --- | --- | --- |
| dry-run in sola lettura **predefinito** | `migra(..., applica=False)` analizza e riferisce senza scrivere: nessun evento, nessuna modifica al progetto in ingresso | S1 |
| backup verificato prima di scrivere | `backup_verificato()` scrive il progetto (e gli `extra`) e li **rilegge**: se il contenuto riletto differisce, solleva. Senza backup `migra(applica=True)` rifiuta con `PermissionError` | S2 |
| nessuna migrazione automatica irreversibile all'installazione | non esiste alcun hook di avvio: la migrazione è una chiamata esplicita, con backup obbligatorio | S2, `01_esito.md` |
| transazione atomica e gestione interruzioni | `applica_al_db()` apre `BEGIN IMMEDIATE`, inserisce lo snapshot in `project_versions`, aggiorna `projects`, e fa `commit` solo alla fine; su qualunque errore `rollback` | codice + suite |
| id univoci mai riutilizzati | `testi.nuovo_id` (`el:<uid8>:<n>`) con scarto degli id già presenti; la migrazione ricontrolla contro il giornale | T4 |
| revisioni conservate | ogni applicazione crea una riga in `project_versions` (versione `current_version + 1`, `summary = "3.7.5 migrazione testi"`) | codice |
| giornale conservato anche dopo il rollback | gli eventi si scrivono **prima** del commit, con `flush` e `fsync` (`scrivi_giornale_jsonl`) | S3, S5 |
| ripristino selettivo | `ripristina(progetto, giornale, scene=[…])` o `elementi=[…]`: rimuove solo gli elementi creati e ripristina solo i `title_text` archiviati indicati | S4 |
| idempotenza reale | una scena migrata porta il marcatore `testi_legacy["_migrazione"]` (anche se non ha testi): la seconda passata produce **zero** eventi | S3 |
| nessuna eliminazione di contenuti intenzionali | i titoli si archiviano in `testi_legacy`, gli elementi si marcano `attivo: False`, nulla viene cancellato | T3, T7 |
| la verifica conta elementi **editoriali distinti** | `verifica_idoneita()` confronta il numero di scritture distinte per scena (normalizzate: spazi e maiuscole non contano) prima e dopo | S6 |

## Che cosa fa, in pratica

Per ogni scena **non ancora migrata**:

1. deriva gli elementi dai campi di ieri (`screen_texts`, poi `title_text`);
2. un titolo identico (uguaglianza normalizzata) a un testo editoriale **non**
   crea un secondo elemento: si annota sulla provenienza del primo
   (`import_unificato`, nota «il titolo legacy coincideva con questo testo»);
3. un titolo **diverso** resta un elemento autonomo, ruolo `titolo`,
   `stato: "da_verificare"`: è modificabile dallo Studio e non si perde;
4. scrive gli elementi e lo specchio `screen_texts` (con `elemento_id`),
   archivia il `title_text` coperto in `testi_legacy`, mette il marcatore.

I tempi non si inventano: `inizio`/`fine` vengono dai campi, e `fine` viene
limitato alla durata della scena.

## Numeri sul progetto reale (estratto, revisione 61)

| misura | valore |
| --- | --- |
| scene da migrare | 7 (nessuna già migrata) |
| elementi creati | 4 (s3, s5, s6, s7) + 4 eventi `titolo_archiviato` |
| elementi editoriali distinti prima → dopo | **4 → 4** (nessuna scrittura persa) |
| doppie scritture rimosse | scene **3, 5, 6, 7** |
| seconda passata | 0 eventi, `idempotente: true` |
| titoli ambigui (`da_verificare`) | 0 nell'estratto: i titoli coincidevano tutti con un testo esistente |

## Che cosa **non** fa

- non tocca il `reel_spec` (lo legge solo come valore iniziale, già trasferito
  nelle preferenze all'importazione);
- non cancella scenari né revisioni;
- non cancella testi: marca;
- non parte da sola all'avvio dell'applicazione.
