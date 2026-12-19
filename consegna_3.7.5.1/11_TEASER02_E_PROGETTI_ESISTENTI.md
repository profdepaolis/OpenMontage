# 11 — Il Teaser 02 già importato: viene toccato? e per riavere gli stili che si fa?

Due domande, due risposte nette.

**Domanda 1 — l'aggiornamento alla 3.7.5.1 modifica il Teaser 02 che ho già
importato?**
**No.** Non lo riscrive, non lo migra, non lo cancella. La correzione della
3.7.5.1 agisce **al momento dell'importazione**; i progetti che sono già nel
database restano esattamente quelli che sono.

**Domanda 2 — per riavere gli stili persi devo reimportare il JSON?**
**Sì.** Quelli stili non sono più dentro il progetto: il JSON serve di nuovo.
La reimportazione crea un **progetto nuovo**, che affianca il vecchio; il
vecchio resta e può essere confrontato o cancellato da te, non da uno script.

Sotto, il perché e le prove.

---

## 1. Perché l'aggiornamento non può toccare il progetto

Tre fatti verificabili nel codice della 3.7.5.1 (e già nella 3.7.5):

1. **l'installer non scrive in `kora_data`**. Le uniche scritture sono
   `kora_data/logs/aggiornamento_3.7.5.1/` (rapporti e giornali). Lo script lo
   dimostra due volte, alla fine di `--applica`:
   - impronta SHA-256 di tutta `kora_data` (log esclusi) prima e dopo:
     deve essere identica;
   - SHA-256 del file `kora_studio.db` prima e dopo: deve essere identico;
2. **il dry-run della migrazione non scrive**: restituisce `"scrive": false` e
   non apre transazioni;
3. **la migrazione dei testi (`manutenzione migra`) non legge il JSON**: porta le
   scene legacy alla forma a elementi (`title_text` → `elementi`). Non conosce
   gli stili del file, quindi non può «recuperarli» — e infatti non ci prova.

Che cosa è cambiato con la 3.7.5.1, allora? **L'importazione**:
`kora_studio/agents/testi.py::stile_da_import` legge anche i campi piatti
(`posizione`, `dimensione`, `font`, `colore`, …) e traduce le famiglie
(`kora_sans` → `space_grotesk`). Vale per ogni importazione **da adesso in poi**.

---

## 2. Perché gli stili del Teaser 02 non possono tornare da soli

Il difetto D1 (vedi `consegna_3.7.5/10_AUDIT_IMPORTAZIONE_TIPOGRAFIA.md`)
lasciava nel progetto un elemento canonico **vuoto**:

```json
{ "id": "el:68344cf7:0", "testo": "Il mare si impara.", "ruolo": "titolo",
  "stile": {}, "stile_origine": "import" }
```

Il valore dichiarato nel file (`posizione: bottom`, `dimensione: 73`) **non è mai
stato scritto** nell'elemento. E dal 3.7.5 il progetto è autosufficiente:

> «i valori del JSON passano **ora** nello stato persistente: dopo
> l'importazione nessun percorso rilegge il `reel_spec` per decidere»
> — `kora_studio/api/app.py`, `importa_reel`

Le preferenze del progetto conservano `reel_spec` con obiettivo, pubblico, CTA,
musica, ambienti, voce, testi di contrasto — **non** gli stili dei singoli testi.
Quindi il dato non esiste più in nessun posto del progetto: non c'è niente da
«rimaterializzare». Un progetto importato prima della correzione ha i testi con
i **default del ruolo**, e continuerà ad averli.

Prova misurata sull'audit (stesso file, tre letture):

| dove | scena 2 | scena 4 |
| --- | --- | --- |
| dichiarato nel file | `bottom` · 73 | `top` · 80 |
| nel protocollo normalizzato | `bottom` · 73 | `top` · 80 |
| nell'elemento canonico del progetto importato | `{}` | `{}` |
| nel piano effettivo | `center` · 60 | `center` · 60 |

---

## 3. Che cosa dice la diagnosi, progetto per progetto

Nel pacchetto c'è uno strumento di sola lettura —
`collaudo/diagnosi_progetti_tipografia.py`, dentro l'installazione anche in
`collaudo_3.7.5.1/` e in `tools/collaudo_3751/` — che apre il database in
`mode=ro` e classifica i testi:

```bash
"$HOME/Documents/Kora Studio Light/.venv/bin/python" \
  "$HOME/Documents/Kora Studio Light/collaudo_3.7.5.1/diagnosi_progetti_tipografia.py" \
  --db "$HOME/Documents/Kora Studio Light/kora_data/kora_studio.db" \
  --out ~/KORA_tipografia_progetti.json
```

Esce un elenco come questo (dalla prova su installazione finta, §5):

```
   · prj_5a32d5e07a · KORA — Teaser 01 — Il vento · rev 61 · testi 4 (con stile 0, importati senza stile 0) · da reimportare
   · prj_teaser02pre · KORA — Teaser 02 — Il mare si impara · rev 3 · testi 2 (con stile 0, importati senza stile 2) · da reimportare
```

Il segno che conta è **`importati senza stile > 0`**: sono elementi con
`stile_origine: "import"` e `stile: {}`, cioè i testi che hanno perso il file.
Per il Teaser 02 sono 2 (scena 1 e scena 2 nella prova; nel tuo progetto il
numero dipende da quanti testi aveva il JSON).

Lo stesso strumento, con `--json <file>`, elenca anche quanti testi del file
dichiarano campi di stile: serve a sapere **quanto** si recupera reimportando.

Lo script dell'aggiornamento esegue la diagnosi da solo: in `--verifica`, prima e
dopo in `--applica`, e ne stampa il verdetto nel riepilogo.

---

## 4. Reimportare: come, e cosa cambia

La strada corretta, con la 3.7.5.1 in funzione:

1. apri l'interfaccia → **Importa Reel da JSON** → scegli lo stesso file del
   Teaser 02 (quello scritto per ChatGPT, con i campi piatti: `posizione`,
   `dimensione`, `font`, `colore`);
2. l'importazione crea un **progetto nuovo** (`prj_…` diverso), con i materiali
   riassociati per nome; il progetto vecchio **resta**;
3. nel rapporto dell'importazione controlla:
   ```json
   "tipografia": { "testi": 6, "con_stile_esplicito": 6, "senza_stile": 0,
                   "campi_conservati": ["colore_hex","dimensione","famiglia","posizione"] }
   ```
   `senza_stile: 0` è la prova che non si è perso niente;
4. apri il progetto nuovo e confronta con il vecchio: posizione, dimensione,
   colore e famiglia devono essere quelli del file;
5. quando sei convinto, il progetto vecchio lo cancelli **tu** (Cestino
   dell'interfaccia). Nessuno script lo fa per te.

**Alternativa senza reimportare**: rimettere a mano i valori nel pannello, campo
per campo (posizione, dimensione, famiglia, colore). Non c'è nulla di automatico
che possa farlo al posto tuo: il progetto non contiene più quei valori.

**Cosa NON serve**: cancellare il progetto prima di reimportare. Non serve e non
è richiesto: la reimportazione non tocca i progetti esistenti, e la
reimportazione con lo stesso titolo crea comunque un id nuovo.

---

## 5. La prova: cosa è stato eseguito qui

Prova completa su un'installazione **finta** con la stessa struttura della tua
(`kora_studio`, `kora_data`, `assets`, `.venv`, `start.sh`, `.env`,
`config.yaml`), codice di partenza **3.7.5** (tag
`v3.7.5-mac-intel-baseline`), due progetti nel database:

- `prj_5a32d5e07a` — Teaser 01, ricostruito dalla fixture (revisione 61);
- `prj_teaser02pre` — **«Teaser 02 importato prima della correzione»**: due testi
  canonici con `stile: {}` e `stile_origine: "import"`, cioè il difetto D1;
- `~/KORA_backup_3.7.5_20261218-222156` presente, con dentro file e impronta.

Comandi eseguiti (script `tools/collaudo_3751/prova_installazione_finta.sh`):
`--verifica`, `--applica --no-avvio` con il pacchetto vero, `--rollback`.

| verifica | esito |
| --- | --- |
| `--verifica` | exit `2` (PASS con avvisi: non è macOS, niente ffmpeg, backend spento) |
| `--applica --no-avvio` | exit `0` · **PASS 53 · FAIL 0 · WARN 8** · collaudo interno 23/23 |
| `kora_data` dopo `--applica` | **identica** (impronta SHA-256, log esclusi) |
| database dopo `--applica` | **identico byte per byte** (SHA-256) |
| Teaser 02 nel database | **invariato**: 2 testi, ancora `stile: {}` — nessuna riscrittura |
| backup stabile 3.7.5 | **impronta identica** prima/dopo; mai scelto come destinazione |
| `--rollback` | codice di nuovo `3.7.5`, dati intatti |

Trascrizioni: `evidenze/pacchetto/verifica_finta.log`,
`evidenze/pacchetto/applica_finta.log`, `evidenze/pacchetto/rollback_finta.log`,
`evidenze/pacchetto/prova_finta_completa.txt`.

Nota di metodo: la diagnosi apre il database in sola lettura; SQLite può creare
i file temporanei `kora_studio.db-wal` e `kora_studio.db-shm`. Non sono dati, non
contengono progetti e sono esclusi dal confronto delle impronte (il confronto
sul **file del database** è separato e più severo: SHA-256 identico).

---

## 6. Che cosa non è stato fatto, e perché

- **Nessuno strumento che riscriva gli stili di un progetto esistente a partire
  dal JSON.** Tecnicamente è possibile (rileggere il file, applicare gli stili
  come nuova revisione, con dry-run e backup), ma è una modifica ai dati di un
  progetto che l'utente ha già in mano: non si fa senza una tua richiesta
  esplicita. Se la vuoi, si progetta come operazione separata, con il suo
  dry-run e il suo rollback.
- **Nessuna reimportazione automatica**: la reimportazione la scegli tu, e crea
  un progetto nuovo.
- **Nessuna cancellazione**: né di progetti, né di revisioni, né di backup.
- Il Teaser 02 vero non è stato aperto: qui non c'è il tuo database. La diagnosi
  è lo strumento che risponde sul tuo, e il primo `--verifica` la esegue.
