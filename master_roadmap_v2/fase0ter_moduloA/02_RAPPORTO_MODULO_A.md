# 02 — RAPPORTO TECNICO · CHECKPOINT 2 (Modulo A)

Modulo A non aggiunge funzioni: rende **leggibile e affidabile** ciò che c'è, e prepara le
impronte di cui B, C e D hanno bisogno. Ogni voce ha una prova che **fallisce** su `a68ac49`
e **passa** dopo. Le voci A.1–A.8 sono quelle del documento `04_MODULO_A_MANUTENZIONE.md`;
in coda ci sono i due punti del mandato che il documento non elencava (revisioni da
salvataggi senza modifiche, feedback dei salvataggi) e la ricompilazione dell'interfaccia.

---

## A.1 — La diagnosi «prima» usa il codice del pacchetto nuovo

**Prima**: `aggiorna_kora_3.7.5.2.sh` eseguiva la diagnosi «prima» con lo strumento
**installato** (versione precedente), quindi il rapporto descriveva uno stato letto da un
codice diverso da quello che avrebbe scritto dopo.

**Adesso**: `tools/collaudo_3753/diagnosi_progetti_tipografia.py` è cercato **per primo**
nella cartella del pacchetto nuovo (`$SORGENTE`), e il rapporto dichiara sé stesso:

```
"versione_diagnosi": "3.7.5.3"
"strumento_file" / "strumento_sha256"
"interprete" / "pythonpath_primo" / "cartella_codice"
"modalita": "sola lettura (mode=ro)"
```

**Prova**: `test_moduloA_v22::test_la_diagnosi_prima_usa_il_codice_del_pacchetto_nuovo`
(l'ordine di ricerca è verificato sul sorgente dello script) e
`test_moduloA_v21::test_la_diagnosi_dichiara_lo_strumento_e_la_regola` (rapporto reale su un
database SQLite costruito nel test, con `versione_diagnosi`, `strumento_sha256`,
`interprete`).

## A.2 — Confronto esplicito, campo per campo

**Prima**: `confronta_tipografia()` riduceva tutto a `prima == dopo` → «identici»/
«diversi». Nessuno sapeva **quale** campo fosse cambiato, né quali campi non fossero
confrontabili.

**Adesso**: `tools/collaudo_3753/confronta_rapporti.py` produce, per ogni progetto e per
ogni campo, un esito dichiarato:

```
identico | cambiato (con prima/dopo) | non_confrontabile (con motivo)
```

I campi non confrontabili sono elencati con la ragione (impronta del database, integrità
eseguita in un altro momento, impronta dello strumento, interprete, ordine dei progetti).
L'updater chiama lo strumento e riporta PASS/FAIL con il percorso del rapporto di confronto.

**Prova**: `test_moduloA_v21::test_il_confronto_dichiara_i_campi_non_confrontabili`
(identici → `verdetto: identici`; un campo cambiato → `verdetto: diversi` con l'elenco dei
campi) e `test_moduloA_v22::test_il_confronto_e_per_campo_non_booleano`.

## A.3 — «Da reimportare» solo se ci sono testi senza stile

**Prima**: la regola era implicita e il riepilogo poteva dire «nessuno da reimportare»
oppure allarmare senza elenco.

**Adesso**: la regola è **scritta** nel rapporto e nell'interfaccia:

```
"regola_da_reimportare": "testi_senza_stile > 0"
"verdetto": "da reimportare" | "tipografia a posto (nessun testo da importare)"
```

e il riepilogo dell'updater stampa il verdetto, non un'avviso vuoto.

**Prova**: `test_moduloA_v21::test_la_diagnosi_dichiara_lo_strumento_e_la_regola` con un
progetto a **zero testi**: `verdetto == "tipografia a posto (nessun testo da importare)"`,
`da_reimportare == []`.

## A.4 — Tre revisioni distinte e stato dell'export

**Prima**: la GUI mostrava la revisione del progetto e quella del video; il file esportato
non dichiarava in modo leggibile **quale** revisione contenesse, e non esisteva uno stato
`fresco/obsoleto` del manifest.

**Adesso**:

* il render scrive `exports/<id>/manifest_core.json` con `revisioni = {corrente,
  generazione, export}`, `revisioni_distinte`, `impronta_render`, `impronta_snapshot`;
* `GET /api/projects/{id}/revisioni` aggiunge il blocco `revisioni_export` con le tre
  revisioni, lo stato (`fresco`/`obsoleto`/`sconosciuto`), l'integrità del manifest e il
  motivo; se il manifest non c'è lo **dichiara** (`verificato: false`, `stato:
  sconosciuto`, `nota`);
* `RevisioniPanel.tsx` mostra «revisione dell'export», «manifesto: fresco/obsoleto» e, quando
  le revisioni divergono, una riga esplicita: «il file esportato contiene la revisione N, il
  progetto è alla M».

**Prova**: `test_moduloA_v21::test_le_tre_revisioni_dell_export_sono_separate` (manifest
reale + endpoint), `test_senza_export_il_blocco_dichiara_di_non_sapere`,
`test_moduloA_v14::test_lo_stato_del_manifest_dice_fresco_o_obsoleto`.

**Limite dichiarato**: lo stato `fresco` richiede l'impronta del render corrente; se il video
non è mai stato prodotto, il manifest dichiara `sconosciuto` invece di indovinare.

## A.5 — L'interprete del backend è verificabile

**Prima**: `/api/health` esponeva ffmpeg, ffprobe, remotion, schema, preset, caption_styles —
**non** l'interprete. «Il modulo manca» non si poteva dimostrare.

**Adesso**: `/api/health` aggiunge `python`:

```
executable · prefix · base_prefix · version · version_completa · venv_attivo
cwd · piattaforma · macchina · moduli {fastapi, uvicorn, PIL, numpy, requests, pytest}
```

Campi **additivi**: un client vecchio continua a leggere la risposta.

**Prova**: `test_moduloA_v21::test_api_health_dichiara_l_interprete`.

## A.6 — «Dichiarato · effettivo · causa», senza ricampionare

**Prima**: il brand dichiarava una velocità e l'asset ne suonava un'altra; l'utente pensava a
un difetto del motore.

**Adesso**: `sonic_signature.coerenza_velocita()` (esposta in `stato()["coerenza_asset"]`)
confronta la velocità dichiarata con quella stimata dalla durata dell'asset rispetto al
riferimento approvato, e dichiara:

```
dichiarata · effettiva_stimata · diversa · causa: "sorgente" · ricampionamento: false · nota
```

**Prova**: `test_moduloA_v21::test_coerenza_velocita_dichiara_la_differenza_e_la_causa` e
`test_lo_stato_della_firma_pubblica_la_coerenza_dell_asset`. L'asset non viene mai
ricampionato: nessuna scrittura, nessuna sintesi.

## A.7 — Il pulsante della firma quando la decisione è ereditata

**Prima**: `MixerPanel.tsx` disabilitava «accendi la firma» appena lo stato era `attiva`,
anche se l'accensione veniva dall'eredità: l'utente non poteva decidere per il progetto.

**Adesso**: il pulsante è disabilitato **solo** se `stato === "attiva" && origine ===
"progetto"`; negli altri casi è attivo, con `title` che spiega perché, e sotto compare la
riga «accesa per eredità (<origine>): il progetto non ha ancora una decisione propria».

**Prova**: `test_moduloA_v22::test_i_sorgenti_dichiarano_le_correzioni` +
`test_il_bundle_e_ricompilato_con_le_correzioni` (la stringa «accesa per eredità» è nel
bundle **servito**, non solo nei sorgenti).

## A.8 — Il manifest si scrive e si verifica con la stessa regola

**Prima**: il generatore elencava i file ma il comando di verifica suggerito filtrava con
`grep -v '^#'`; un manifest vuoto o con un conteggio sbagliato passava.

**Adesso**: `tools/collaudo_3753/aggiorna_manifest.py`

* produce righe nella forma `^[0-9a-f]{64}  \./` e **verifica** con la stessa regex;
* rifiuta di scrivere se le righe sono 0 o diverse dal conteggio atteso (`--attesi N`);
* `--verifica` confronta ogni impronta e il conteggio dichiarato, ed esce in errore al primo
  scarto;
* il comando suggerito nel manifest è
  `grep -E '^[0-9a-f]{64}  \./' MANIFEST_SHA256.md | shasum -a 256 -c`.

**Prova**: `test_moduloA_v21::test_il_manifest_rifiuta_un_conteggio_inatteso` (nessun file
scritto) e `test_il_manifest_si_verifica_con_la_stessa_regola` (2/2 verificati);
`test_moduloA_v22::test_nessun_manifest_con_il_filtro_sbagliato`; il pacchetto 3.7.5.3
scrive il proprio manifest con questo strumento (`costruisci_pacchetto_3753.sh`).

---

## Punti del mandato non elencati nel documento 04

### Revisioni solo quando cambia qualcosa

**Prima**: `save_project_snapshot()` inseriva una riga a ogni chiamata; due salvataggi
identici producevano due revisioni indistinguibili e «torna alla revisione precedente» non
tornava da nessuna parte.

**Adesso**:

* `director._impronta_contenuto()` calcola l'impronta canonica del progetto **senza** i campi
  volatili (`updated_at`, `current_version`);
* se l'impronta coincide con l'ultima revisione, **non** si scrive nulla e si restituisce la
  revisione corrente, con `ultimo_salvataggio() = {creata: false, motivo: ...}`;
* `forza=True` resta per i casi espliciti (una produzione completata è un fatto, non un
  contenuto);
* `mixer.salva()` non scrive e non sposta l'undo quando i valori sono identici.

**Prova**: `test_moduloA_v20.py` (6 test: identico → nessuna revisione; modifica → revisione
nuova; forzatura esplicita; campi volatili ignorati; feedback del Mixer; doppio salvataggio
del Mixer senza duplicati).

### Feedback dei salvataggi

`mixer.salva()` restituisce `revisione: {revisione, creata, motivo}` (e
`impronta_contenuto` quando c'è). L'interfaccia non deve più dire «salvato» quando
l'archivio non ha ricevuto nulla.

### Interfaccia ricompilata, con verifica sorgente↔bundle

* `npm ci` + `npm run build` nella sandbox (Next.js 16.4.6, TypeScript incluso: la build
  **fallisce** se i tipi non tornano);
* il bundle `kora_studio/frontend/out` è stato rigenerato: i chunk con hash nuovo
  contengono le stringhe delle correzioni;
* la verifica è un test, non una dichiarazione: `test_moduloA_v22` cerca le stringhe dentro
  `out/**/*.js`.

---

## Esito

**CHECKPOINT 2 superato.** Ogni voce ha una prova che fallisce su `a68ac49` e passa su
HEAD; nessuna migrazione del database; nessuna dipendenza di prodotto aggiunta (le librerie
installate nella sandbox — Pillow, numpy, requests, python-multipart — sono già in
`requirements.txt` e servono solo all'ambiente di collaudo).
