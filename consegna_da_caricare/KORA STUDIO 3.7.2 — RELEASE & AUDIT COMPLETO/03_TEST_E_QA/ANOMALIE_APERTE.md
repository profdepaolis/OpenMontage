# ANOMALIE APERTE DOPO LE CORREZIONI

Tre cose, in ordine di gravità. Nessuna è nascosta e nessuna è «risolta» per
dichiarazione.

---

## A1 — Il test v3.0 falliva in modo intermittente: **CAUSA ACCERTATA E CORRETTA**

**Sintomo.** `test_api_bootstrap_and_project_reel` falliva con
`assert payload["design"]["calls"] == 1` → `assert 0 == 1` (ripiego
deterministico), in modo **non riproducibile**: 3 esecuzioni identiche davano
`failed, passed, failed`.

**Causa, misurata.** `create_app()` avvia un thread daemon `kora-engine-snapshot`
(`manager.start_snapshot_refresher`, chiamato in `api/app.py`). Quel thread chiama
`refresh_snapshot()`, che interroga i provider e — dentro `AIEngineManager.adapter()`
(riga 377) — **mette in cache l'adapter reale**. Il test iniettava un `FakeAdapter`
prima del bootstrap e poi impostava `_snapshot` a mano: quando il thread era ancora
in volo, la sua scrittura **sovrascriveva** l'adapter iniettato e lo snapshot del
test. Risultato: `adapter("opencode")` tornava l'`OpenCodeAdapter` vero (CLI non
installato) → `creative_entry()` restituiva `None` → ripiego deterministico.

Prova: strumentazione delle chiamate `adapter()` e delle scritture su `_adapters`,
6 cicli nello stesso processo → 6 fallimenti su 6 quando il thread non veniva
atteso; traccia `set 'opencode' FakeAdapter` seguita da
`set 'opencode' OpenCodeAdapter` dal frame `probe:953 → _probe_uncached:969 → adapter:377`.

**Correzione (nel test, non nel prodotto).** Prima di manipolare lo stato interno:
`thread.join()` sul thread di snapshot e **re-iniezione** dell'adapter a giochi
fermi. Il test ora è deterministico: **6 esecuzioni consecutive, 6 PASS**.

**Conseguenza dichiarata.** Il fallimento della suite 3.7.2 (run 3) **non era un
difetto del prodotto** ma una corsa del test con un thread di background. Non
dichiaro «suite verde» sulla base di questo: lo dichiaro con il log della nuova
esecuzione (run 4) allegato.

---

## A2 — QA sul JSON originale: due controlli `NOT_TESTED` **da verificare**

Eseguendo `tools/collaudo_teaser_originale.py` con **materiali sostitutivi**
(colori piani al posto dei master) il QA finale riporta:

```
NOT_TESTED | nessun testo dichiarato dal render
NOT_TESTED | nessun logo di riferimento
```

mentre il manifest del render **contiene 4 testi** (`screen_texts`) con strategia,
colore e rapporto a `null`, e il logo è stato applicato
(`logo.originale_usato = …_LOGO_KORA.PNG`).

**Due ipotesi, non ancora discriminate:**
1. il QA legge una chiave diversa da quella scritta dal montaggio (difetto di
   contratto interno fra `production_json` e `qa_finale`);
2. l'evidenza del contrasto si popola solo quando i testi arrivano dal percorso
   «studio/3.7.2» e non dal percorso «reel_spec importato» (i testi del JSON
   originale usano la chiave storica `testi_schermo`).

**Perché non l'ho corretto ora:** correggerlo senza il Teaser originale
significherebbe tarare il QA su materiali finti. Va rifatto **con i materiali
reali** sul Mac dell'utente, dove il collaudo gira per intero.

**Effetto sulla matrice:** capitolo 11 (QA) resta **PARTIAL**.

---

## A3 — Un requisito non può diventare PASS perché è spento

Il QA assegnava `PASS` alla voce «firma sonora» con dettaglio *«non richiesta da
questo progetto»*, perché il JSON consegnato ha `firma_vocale.abilitata: false`.

Il mandato chiede la firma **attiva**: disattivarla non è una scorciatoia
accettabile. La voce è ora trattata come **BLOCKED/FAIL** nel capitolo 5 e 10 della
matrice; il video è dichiarato **provvisorio**
(`04_TEASER_01_VALIDAZIONE/NOTA_PROVVISORIETA.md`).

La correzione del **codice** del QA (distinguere «non richiesta perché il progetto
non la prevede» da «richiesta dal mandato e assente») richiede una decisione di
prodotto: è registrata qui come lavoro da fare, non come fatto.

---

## A4 — Il controllo SHA dello script si auto-annullava (trovato e corretto il 19/11)

**Come si è visto.** Montando lo SHA reale del pacchetto nello script, il collaudo
positivo ha stampato:

```
WARN SHA-256 non configurato in questo script
     integrità ZIP verificata, impronta non confrontata
```

Non era un caso: la condizione di «non configurato» era scritta come
`[ "$SHA256_ATTESO" = "<hash del pacchetto>" ]`. Iniettando il valore vero, il
confronto diventava sempre vero e il controllo dell'impronta si trasformava in un
avviso, cioè **il controllo più importante spariva proprio quando serviva**.

**Correzione.** La condizione ora confronta con il segnaposto letterale
`__SHA256_PACCHETTO__`, che non può coincidere con un'impronta. Riverificato:
`PASS SHA-256 conforme al pacchetto ufficiale · 969af76ae36a5b51…` e, con un archivio
valido ma diverso, `FAIL SHA-256 diverso dal pacchetto ufficiale` (exit 1, codice
dell'installazione identico prima e dopo).

**Perché il collaudo positivo non bastava.** Un controllo che si auto-annulla è verde
in ogni prova positiva: l'unico modo per accorgersene è eseguire il caso negativo, che
infatti ora esiste (`collaudo_negativo_sha256_finale.log`). Il controllo del commit, per
completezza, non ha lo stesso difetto: confronta due variabili (`COMMIT_RELEASE` con il
`RELEASE.json` del pacchetto), non una costante con se stessa.

## A5 — Il log del run 4 è stato troncato da un'operazione git (dichiarato)

Il run 4 della suite stava scrivendo il proprio log dentro la cartella di consegna
quando, per allineare il repository al remoto, è stato necessario un
`git checkout` che ha **sostituito il file** con la versione committata. Il processo
pytest ha continuato a scrivere sull'inode vecchio: il log sul disco si è fermato al
15 % e il resto è andato perso.

Non l'ho ricostruito. Ho fermato quel run e ne ho avviato uno nuovo scrivendo prima in
`/tmp` e copiando il file nella consegna **a run concluso**: è il log
`suite_pytest_finale_ffprobe_reale.txt`. Il run 4 non esiste più come evidenza.

---

## Cosa invece è chiuso

| Anomalia | Stato |
|---|---|
| `ffprobe` assente → shim PyAV con bug | **chiuso**: `ffprobe` reale 4.0.2 (npm `ffprobe-static`), suite rieseguita senza shim |
| `test_api_bootstrap_and_project_reel` intermittente | **chiuso** (A1) |
| colore scelto fra due soli valori di marca | **chiuso**: modalità manuale HEX con persistenza e 10 test |
| script macOS con git/`exec bash` | **chiuso**: riscritto, collaudato positivo/negativo/rollback |
| riferimenti a un commit inesistente | **chiuso**: un solo commit di release, SHA completo in `RELEASE.json` |
| controllo SHA che si auto-annullava | **chiuso** (A4), con prova negativa |
