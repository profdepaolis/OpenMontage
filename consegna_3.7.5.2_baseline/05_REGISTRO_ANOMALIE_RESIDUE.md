# REGISTRO DELLE ANOMALIE RESIDUE

**Baseline 3.7.5.2 · Mac Intel · 19 dicembre 2026**

Anomalie **registrate e non corrette** in questa fase. Nessuna blocca l'uso
operativo: la baseline è accettata con queste riserve dichiarate. Ogni voce
riporta che cosa si vede, perché accade, che impatto ha e in quale versione si
propone di correggerla.

Legenda impatto: **B** = blocca il lavoro · **S** = serve un giro a mano ·
**C** = cosmetico o informativo. Nessuna voce è di classe B.

| # | Anomalia | Impatto | Correzione proposta |
|---|---|---|---|
| A.1 | Diagnostica preventiva della firma eseguita sul codice precedente | S | 3.7.5.3 |
| A.2 | Confronto diagnostico prima/dopo incompleto | C | 3.7.5.3 |
| A.3 | Reimportazione tipografica segnalata con zero testi privi di stile | S | 3.7.6 |
| A.4 | Revisione del video disallineata rispetto a «Esportazioni conservate» | S | 3.7.6 |
| A.5 | Interprete Python del backend da approfondire | C | 3.7.5.3 |
| A.6 | Velocità brand 0,95 contro asset approvato 0,88 | C | 3.8.0 |
| A.7 | Pulsante di attivazione disabilitato con firma già attiva per ereditarietà | S | 3.7.5.3 |
| A.8 | Comando di verifica errato dentro `MANIFEST_SHA256.md` | C | corretta qui |

---

## A.1 — Diagnostica preventiva della firma eseguita sul codice precedente

**Che cosa si vede.** Nei log dell'aggiornamento, la fotografia «prima» della
firma sui progetti è prodotta mentre è ancora in esecuzione il codice della
versione precedente.

**Perché accade.** L'installer è costruito per fotografare i dati **prima** di
sostituire il codice (sezione 9b: impronta dei dati e diagnosi) e solo dopo
esegue la sostituzione (sezione 12). È la sequenza giusta per i dati — nessuno
strumento nuovo tocca il database prima del backup — ma ha una conseguenza: la
fotografia iniziale è scattata da strumenti che non conoscono i campi introdotti
dalla 3.7.5.2 (`stato`, `origine`).

**Impatto.** Nessuno sui dati. Il confronto «prima/dopo» perde i campi nuovi, e
questo genera A.2. La diagnosi eseguita **dopo** l'aggiornamento è corretta e
completa.

**Cosa non fare.** Non rilanciare l'installer per «rifare la diagnosi prima»: la
sostituzione del codice è già avvenuta e il punto di partenza non è più
riproducibile.

**Correzione proposta (3.7.5.3).** Eseguire la diagnosi «prima» con il codice
**del pacchetto** (estrarlo in una cartella temporanea ed eseguirlo con la
`.venv` esistente, in sola lettura sul database), lasciando invariata la
sequenza backup → sostituzione.

---

## A.2 — Confronto diagnostico prima/dopo incompleto

**Che cosa si vede.** Il confronto fra le due fotografie elenca solo i campi
presenti in entrambe: la parte relativa a stato e origine della firma risulta
assente o non confrontabile.

**Perché accade.** Dipende da A.1: il confronto non può essere più ricco della
fotografia più povera.

**Impatto.** Informativo: il confronto non è la prova di conservazione (quella
la danno l'impronta di `kora_data`, il database byte per byte e gli SHA dei
progetti). Serve però a leggere **cosa è cambiato** nei progetti, e questo
manca.

**Correzione proposta (3.7.5.3).** Insieme ad A.1; in più, il confronto dichiara
esplicitamente i campi non confrontabili invece di ometterli.

---

## A.3 — Reimportazione tipografica segnalata con zero testi privi di stile

**Che cosa si vede.** L'installazione segnala la necessità di una reimportazione
tipografica anche quando il conteggio dei testi privi di stile è **zero**.

**Perché accade.** La verifica eredita la logica della 3.7.5.1, dove la
reimportazione era la via maestra per rimettere a posto la tipografia; il
controllo scatta sulla presenza di progetti con caratteristiche vecchie, non sul
numero di testi effettivamente da sistemare.

**Impatto.** Nessuno sui dati: è una segnalazione. Rischio reale: che una
segnalazione inutile venga ignorata anche quando è vera. Va corretta per non
insegnare a ignorare gli avvisi.

**Correzione proposta (3.7.6).** La segnalazione compare solo se
`testi_senza_stile > 0`; altrimenti si dichiara «tipografia a posto, 0 testi da
migrare».

---

## A.4 — Revisione del video disallineata rispetto a «Esportazioni conservate»

**Che cosa si vede.** La revisione del video mostrata in un punto dell'interfaccia
non coincide con la revisione indicata nella sezione delle esportazioni
conservate.

**Perché accade.** (Ricostruzione da verificare con i log del Mac, che in questa
fase non sono disponibili.) Le due viste leggono la revisione da punti diversi:
una dalla revisione corrente del progetto, l'altra dalla revisione
**congelata al momento dell'esportazione**. Dopo l'attivazione della firma il
progetto è passato da 4 a 5 e poi a 6, mentre le esportazioni precedenti
restano legate alla revisione in cui furono prodotte — che è il comportamento
corretto per un archivio.

**Impatto.** Confonde nella lettura: sembra un errore di allineamento, mentre
l'archivio è coerente. Serve un giro a mano per capire quale revisione si sta
guardando.

**Correzione proposta (3.7.6).** Etichettare le esportazioni come «prodotte alla
revisione N» e mostrare accanto la revisione corrente, dichiarando che possono
differire.

---

## A.5 — Interprete Python del backend da approfondire

**Che cosa si vede.** L'installazione e le verifiche segnalano l'interprete
Python con cui gira il backend, senza stabilire con certezza se sia la `.venv`
dell'installazione o un interprete di sistema.

**Perché accade.** Dipende da come è stato avviato il processo (da `start.sh`,
dalla `.command`, o a mano) e non da una scelta esplicita dell'applicazione.

**Impatto.** Se il backend girasse con l'interprete di sistema, userebbe moduli
diversi da quelli installati nella `.venv`: sintomo tipico è un errore di modulo
mancante all'avvio, che qui **non** si è presentato. Per questo la voce è
informativa e non bloccante.

**Correzione proposta (3.7.5.3).** Il backend espone in `/api/health` il proprio
`sys.executable` e la versione; l'installer verifica che coincida con
`<cartella>/.venv/bin/python` e lo dichiara PASS o FAIL.

---

## A.6 — Velocità dichiarata nel brand (0,95) contro asset approvato (0,88)

**Che cosa si vede.** Le preferenze del brand dichiarano una velocità di 0,95;
l'asset della firma approvata è stato generato a 0,88. La coerenza viene
segnalata e **non** corretta.

**Perché accade.** Il valore nelle preferenze descrive l'intenzione, l'asset è
un fatto: è stato prodotto a 0,88 ed è quello approvato. Non esiste modo di
«portare» l'asset a 0,95 senza rigenerarlo o ricampionarlo, entrambe cose
vietate dalla protezione della firma.

**Impatto.** Il Reel monta l'asset reale (0,88). La differenza non si sente come
errore, ma la scheda del brand dice una cosa e il file ne suona un'altra.

**Correzione proposta (3.8.0).** Allineare la preferenza al valore dell'asset
**dichiarando** l'allineamento, oppure — meglio — mostrare entrambi i valori con
la dicitura «dichiarato / effettivo». La correzione non deve mai toccare
l'asset.

---

## A.7 — Pulsante di attivazione disabilitato con firma già attiva per ereditarietà

**Che cosa si vede.** Nel Mixer, quando la firma risulta già `attiva` perché
ereditata (dalla dichiarazione del `reel_spec` o dalla predefinita del brand),
il pulsante **«accendi la firma»** è spento.

**Perché accade.** L'interfaccia disabilita il pulsante in base allo **stato**
(`stato === "attiva"`) e non all'**origine**. Con origine `reel_spec` la
decisione è attiva ma **non materializzata** nello stato del progetto: il
pulsante che servirebbe a materializzarla è proprio quello spento.

**Impatto.** La firma è comunque attiva e si monta: sul piano funzionale non si
perde nulla. Si perdono due cose: la materializzazione nello stato del progetto
(con la revisione che la registra) e la chiarezza per chi guarda. Aggirabile
dall'interfaccia con **«spegni la firma»** e poi **«accendi la firma»**: due
comandi, due revisioni, nessuna modifica manuale al database.

**Correzione proposta (3.7.5.3).** Una riga: abilitare il pulsante quando
`origine !== "progetto"`, anche se lo stato è `attiva`. Non è stata applicata
qui perché il pacchetto 3.7.5.2 è congelato e il Product Owner ha chiesto di non
modificarlo.

---

## A.8 — Comando di verifica errato dentro `MANIFEST_SHA256.md`

**Che cosa si vede.** Il documento `consegna_3.7.5.2/MANIFEST_SHA256.md` stampa:

```
shasum -a 256 -c <(grep -E '^[0-9a-f]64  ' MANIFEST_SHA256.md)
```

La classe `[0-9a-f]64` significa «un carattere esadecimale seguito da `64`», non
«64 caratteri esadecimali»: il comando non trova **nessuna** riga.

**Perché accade.** Errore di battitura nella stringa generata dallo strumento
che compila il manifest (`{64}` perso nella scrittura). Le **impronte** elencate
nel documento sono corrette: è sbagliato solo il comando che le seleziona.

**Impatto.** Chi verifica con quel comando non ottiene riscontri e può credere
che il manifest sia vuoto o che i file non corrispondano.

**Correzione (qui, non nel pacchetto).** Comando corretto:

```bash
grep -E '^[0-9a-f]{64}  ' MANIFEST_SHA256.md | shasum -a 256 -c
```

Il file è stato verificato con questo comando: 18/18 conformi. Il pacchetto non
è stato toccato; nella 3.7.5.3 lo strumento genererà la riga corretta.

---

## B.1 — Comportamento dei progetti preesistenti senza scelta esplicita

**Non è un'anomalia: è il comportamento voluto, registrato perché ha effetti.**
I progetti creati prima della 3.7.5.2, che non hanno una scelta esplicita sulla
firma, **ereditano la predefinita del brand** — che dopo questa versione è
accesa (`PREDEFINITA_NUOVI_PROGETTI = True`). La dichiarazione del `reel_spec`,
quando presente, ha la precedenza su tutto.

Conseguenze da tenere presenti:

1. Aprendo un progetto vecchio, il Mixer può mostrare la firma `attiva` con
   origine `predefinita_brand`: non è una modifica subita dal progetto, è
   un'eredità.
2. La firma entra nel mix al primo render successivo. Se un progetto non deve
   averla, va spenta **esplicitamente** dal Mixer, così la decisione resta
   scritta nel progetto.
3. I nuovi progetti nascono con la firma accesa: è la scelta del Product Owner
   (punto A.4 del mandato 3.7.5.2) e si cambia solo a mano, non da un import.

**Cosa si propone (3.8.0, non prima).** Una vista «progetti che ereditano la
firma» per vedere in un colpo solo quali Reel la riceveranno senza averla
scelta, e decidere caso per caso.

---

## Riepilogo delle correzioni proposte

| Versione | Voci |
|---|---|
| 3.7.5.3 (manutenzione breve) | A.1, A.2, A.5, A.7, A.8 |
| 3.7.6 (qualità dell'interfaccia e dei segnali) | A.3, A.4 |
| 3.8.0 (Sonic Signature Studio) | A.6, B.1 (vista dei progetti che ereditano) |

Nessuna di queste correzioni è necessaria per usare la baseline 3.7.5.2 così
com'è accettata.
