# 04 — MODULO A · MANUTENZIONE E QUALITÀ OPERATIVA (ipotesi 3.7.5.3)

**Fase**: progettazione · **Baseline**: `c84ee02` · nessuna patch applicata
**Etichetta di versione**: «3.7.5.3» è **indicativa**, come dichiarato dal documento ufficiale.

Il modulo A non aggiunge funzioni: rende **leggibile e affidabile** ciò che già c'è,
e prepara le impronte di cui B, C e D hanno bisogno per dire «fresco» o «da rifare».
Per questo va per primo.

| ID | Fonte | Stato oggi (verificato) | Proposta | Prova | Impegno |
|---|---|---|---|---|---|
| A.1 | §3 | La diagnosi «prima/dopo» dell'aggiornamento è eseguita dal codice **precedente** (o da una copia non coerente), quindi può descrivere uno stato diverso da quello reale | eseguire la fase «prima» con il **codice del pacchetto nuovo**, in una cartella temporanea, in **sola lettura**, dichiarando la versione dello strumento usato | log con `versione_diagnosi` e impronta del codice; differenza attesa nei due scenari di prova | media |
| A.2 | §3 | Il confronto prima/dopo elenca solo alcuni campi; i campi non confrontabili non sono dichiarati | schema di confronto esplicito: per ogni campo `confrontabile | non_confrontabile(motivo) | cambiato | identico` | fixture: DB con 0 testi, DB con testi, DB con stile parziale | bassa |
| A.3 | §3 | Con 0 testi privi di stile l'aggiornamento dichiara comunque «da reimportare» (falso positivo) | regola: `da_reimportare = testi_senza_stile > 0`, altrimenti «tipografia a posto (nessun testo da importare)» | caso 0 testi → nessun avviso; caso 3 testi senza stile → avviso con elenco | bassa |
| A.4 | §3 | La revisione mostrata in GUI non coincide con quella **congelata nell'export**: l'utente crede di guardare il file che ha esportato | manifest di export con tre campi distinti (`revisione_corrente`, `revisione_generazione`, `impronta_piano`) + stato `fresco/obsoleto`; la GUI li mostra separati | esportare, modificare, riaprire: il file esportato resta «fresco», la GUI dice «corrente 7, export 6» | media |
| A.5 | §3 | L'interprete Python del backend non è verificabile: `/api/health` (`api/app.py:698`) espone ffmpeg, ffprobe, remotion, schema, preset, caption_styles, **non** l'interprete | aggiungere `sys.executable`, `sys.prefix`, `sys.base_prefix`, `sys.version`, cwd, e `venv_attivo` calcolato | `/api/health` su backend avviato da `.venv` e da interprete di sistema mostra valori distinti | bassa |
| A.6 | §3 | Il brand dichiara 0,95 ma l'asset misurato dà 0,88 → l'utente pensa a un difetto | mostrare «dichiarato 0,95 · effettivo 0,88 · causa: sorgente», **senza** ricampionare l'asset istituzionale | confronto con l'asset sigillato: hash invariato | bassa |
| A.7 | §3 | Con firma attiva per **eredità**, il pulsante di accensione in `MixerPanel.tsx:191` è disabilitato: l'utente non può modificare l'eredità del progetto | abilitare se `origine ≠ "progetto"`; se `origine = "progetto"` mantenere disabilitato con motivo visibile | progetto nuovo (eredità) → pulsante attivo; progetto con firma propria → disabilitato + motivo | bassa |
| A.8 | §3 | Il generatore di manifest **nel pacchetto** filtra con `grep -v '^#'` invece della regex `^[0-9a-f]{64}  `; non verifica che il manifest contenga righe | generatore con regex corretta + rifiuto esplicito se il numero di righe è 0 o diverso dall'atteso; verifica con `shasum -a 256 -c` | pacchetto di prova: manifest corrotto → errore bloccante; corretto → 978 file verificati | bassa |

## 1. Criteri di accettazione del modulo A

* Nessuna delle correzioni cambia il comportamento dei tre Reel esistenti né della firma.
* Ogni correzione ha una prova che **fallisce** sul codice `c84ee02` e **passa** dopo.
* Il manifest prodotto verifica sé stesso per esclusione dichiarata (non si elenca), e il conteggio dei file è coerente.
* `/api/health` risponde con i nuovi campi anche su installazione «vecchia»: sono additivi.
* Nessuna migrazione del database; se un campo nuovo serve nel DB, è **opzionale** e si popola alla prima scrittura.

## 2. Rischi del modulo A

| Rischio | Probabilità | Impatto | Mitigazione |
|---|---|---|---|
| La diagnosi «prima» con il codice nuovo legge un DB che il codice nuovo non conosce ancora | media | medio | sola lettura, connessione `mode=ro`, nessuna scrittura |
| Il manifest con regex corretta esclude righe legittime | bassa | alto | conteggio atteso confrontato; differenza = blocco |
| A.4 richiede una tabella nuova | media | basso | chiave-valore esistente, nessuna migrazione distruttiva |

## 3. Perché A precede B, C e D

`render_state.py` e `revision_engine.py` oggi calcolano impronte su una parte dello
stato. B introduce gli elementi testuali versionati, C le trasformazioni delle clip,
D la firma con versione: senza un'impronta per nodo (v. `02` §7) ogni modulo
invaliderebbe l'intero progetto e l'utente perderebbe il vantaggio del render
incrementale. **A.4 è quindi prerequisito funzionale, non cosmetico.**
