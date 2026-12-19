# PROPOSTA PROGETTUALE — KORA Sonic Signature Studio (versione 3.8.0)

**Stato: proposta. Nessuna riga di codice scritta in questa fase.**
Baseline di partenza: 3.7.5.2 (`v3.7.5.2-mac-intel-baseline`, commit `c84ee02`).
Data: 19 dicembre 2026.

---

## 1. Obiettivo

Creare una firma sonora nuova **scrivendo un testo**, con la stessa naturalezza
con cui oggi si genera il voiceover narrativo: si sceglie la voce, si regolano
velocità e interpretazione, si **ascolta prima**, si approva, e la firma entra
in una libreria da cui si sceglie quella di ogni singolo Reel.

La firma istituzionale approvata
(`d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`) resta
**fuori dal flusso di produzione**: non si rigenera, non si sostituisce, non si
duplica. Le nuove firme nascono accanto a lei, con identificativi propri.

## 2. Punto di partenza reale (che cosa esiste già in 3.7.5.2)

La proposta non parte da zero: metà delle fondamenta è già in produzione.

| Pezzo | Stato in 3.7.5.2 | Dove |
|---|---|---|
| Decisione unica della firma (attiva / disattivata / non specificata), con origine e motivo | **esiste** | `agents/firma.py` |
| Trascinamento dell'identificativo della firma scelta (`firma_id`) | **esiste**, ma non viene usato per scegliere l'asset | `agents/firma.py:272` |
| Libreria delle firme: id stabili, SHA-256, versioni, importazione esterna, `istituzionale` riservato | **esiste** | `agents/signature_library.py` |
| Sintesi della firma | **spenta di proposito** (`SINTESI_ABILITATA = False`); `pianifica_sintesi` calcola durata e chiamate senza chiamare nessuno, `sintetizza` rifiuta | `agents/signature_library.py:39` |
| Sintesi effettiva con testo, voce, velocità, emozione | **esiste** ma è quella del voiceover/brand, non dello Studio | `agents/sonic_signature.py`, `cartesia_tts.py` |
| Varianti: generazione con **conferma esplicita** e stima del costo, ascolto, approvazione | **esiste** | `api/app.py` — `/api/brand/firma/variante`, `/variante/{id}/audio`, `/variante/{id}/approva` |
| Importazione di un audio esterno | **esiste** | `/api/brand/firma/carica` |
| Posizione della firma: apertura, chiusura, secondo dichiarato | **esiste** | `firma.posizione_secondi` |
| Predefinita del brand (accesa/spenta, firma predefinita) | **esiste** | `firma.impostazioni` |
| Comando per progetto dal Mixer | **esiste** | `PATCH /api/projects/{id}/firma` + pannello Mixer |

## 3. Il buco da colmare (e un rischio da correggere prima)

### 3.1 Lacuna principale: si monta sempre la firma istituzionale

`firma.decisione()` legge e trasporta `firma_id`, ma l'asset da montare è sempre
quello ufficiale (`sonic_signature.asset_attuale()`). Finché è così, **scegliere
una firma diversa per un Reel non ha effetto**: la decisione la nomina, il mixer
monta l'altra. È la prima cosa da fare nella 3.8.0.

**Correzione**: la risoluzione dell'asset passa dalla libreria —
`signature_library.leggi(firma_id)` → file, durata, SHA-256 — con ricaduta
dichiarata sull'istituzionale solo se l'id non esiste, e con il motivo scritto
nella decisione («firma richiesta: X; in libreria non c'è, si usa
l'istituzionale»). Mai una sostituzione silenziosa.

### 3.2 Rischio da correggere: «approva variante» oggi sostituisce l'ufficiale

`sonic_signature.approva_variante()` promuove una variante ad **asset
ufficiale** — è, per definizione attuale, l'unico modo per sostituirlo. In uno
Studio con più firme questo è il contrario di ciò che serve: approvare una
firma nuova non deve toccare l'istituzionale.

**Correzione**: due atti distinti e non confondibili.

| Atto | Effetto | Tocca l'istituzionale? |
|---|---|---|
| **approva** una firma dello Studio | la firma diventa approvata e disponibile in libreria, con id proprio | **no** |
| **promuovi a ufficiale** (atto separato, rinominato e protetto) | cambia l'asset ufficiale del brand | **sì** — richiede conferma in due passaggi e lascia una traccia; nella 3.8.0 resta **disattivato** per la firma istituzionale |

La firma istituzionale diventa quindi **non promuovibile**: può essere
sostituita solo da un futuro atto straordinario, mai dal flusso ordinario.

## 4. Requisiti funzionali

Numerati come nel mandato del Product Owner.

| # | Requisito | Come si realizza | Dove |
|---|---|---|---|
| R1 | Inserimento libero del testo | campo testo con conteggio caratteri e durata stimata (`pianifica_sintesi`) | pannello Studio |
| R2 | Scelta della voce: Brando, Tiziana, altre disponibili | elenco dei profili con Voice ID risolto (`cartesia_tts.voice_per_profilo`) | pannello Studio |
| R3 | Regolazione di velocità e interpretazione | `velocita` 0,6–1,5 e `emozione`, già accettati dal motore | pannello Studio |
| R4 | Generazione **esplicita** e ascolto preventivo | due passi: «prepara» (stima, 0 chiamate) → «genera» (con `conferma: true`); l'audio si ascolta dal browser prima di approvare | `/api/brand/firma/variante` |
| R5 | Approvazione e salvataggio delle varianti | approvazione → firma con id proprio nella libreria, con SHA-256, testo, voce, velocità, emozione | `signature_library.registra_*` |
| R6 | Libreria delle firme sonore | elenco con anteprima, durata, data, stato (approvata/bozza), predefinita | `/api/brand/firma/libreria` |
| R7 | Selezione della firma per singolo Reel | selettore nel Mixer → `PATCH /api/projects/{id}/firma` con `firma_id` | §3.1 |
| R8 | Firma predefinita del brand | `firma_predefinita` nelle impostazioni, usata quando il progetto non sceglie | §3.1 + `impostazioni` |
| R9 | Posizionamento: apertura, chiusura, punto personalizzato | già esistente (`intro` / `outro` / `fine` / `secondi`) | `firma.posizione_secondi` |
| R10 | Importazione di firme audio esterne | già esistente; da collegare allo Studio e all'approvazione | `/api/brand/firma/carica` |
| R11 | **Protezione assoluta delle firme** | id riservato `istituzionale` non sovrascrivibile; nessuna scrittura sull'asset approvato; SHA-256 verificato a ogni lettura e a ogni montaggio; versioni mai sovrascritte | §3.2, §5 |

## 5. Modello dei dati

```jsonc
// kora_data/brand/signature/libreria.json
{
  "protocollo": "kora-signature-library/1",
  "predefinita": "istituzionale",
  "firme": {
    "istituzionale": {
      "riservata": true,                // non promuovibile, non sovrascrivibile
      "file": "../../brand/sonic_signature/<asset>",  // citato, non copiato
      "sha256": "d7d6ebae…52b2",
      "durata_sec": 2.586,
      "profilo": "brando", "velocita": 0.88, "emozione": "…",
      "approvata": true
    },
    "teaser-mare-1": {
      "riservata": false,
      "file": "signature/teaser-mare-1/firma.mp3",
      "sha256": "…",
      "testo": "KORA. Il mare si impara.",
      "profilo": "tiziana", "velocita": 0.92, "emozione": "calmo",
      "approvata": true,
      "versioni": ["versioni/1", "versioni/2"]
    }
  }
}
```

Per progetto, nello stato della firma:

```jsonc
"firma_vocale": { "stato": "attiva", "firma_id": "teaser-mare-1",
                  "posizione": "outro", "volume": 0.9 }
```

Regola di compatibilità: un progetto che indica un `firma_id` inesistente **non
si rompe** — monta l'istituzionale e lo dichiara nel motivo.

## 6. Flusso d'uso (una firma nuova, dall'inizio alla fine)

1. **Studio** → si scrive il testo («KORA. Il mare si impara.») → compare durata
   stimata e costo stimato, **zero chiamate**.
2. Si sceglie la voce (Brando, Tiziana…), la velocità, l'interpretazione.
3. **Prepara**: il sistema dichiara cosa farebbe (1 chiamata, quanti caratteri,
   quale Voice ID).
4. **Genera**: solo ora parte la sintesi. Il risultato è una **bozza** con id
   provvisorio, ascoltabile nel browser.
5. Se non convince: si cambia velocità o testo e si genera un'altra bozza. Le
   bozze non approvate si possono scartare senza lasciare residui.
6. **Approva**: la bozza diventa firma della libreria, con id stabile e SHA-256.
7. **Mixer del Reel**: si sceglie la firma dall'elenco, la posizione (apertura,
   chiusura, secondo), il volume → il progetto registra la decisione e crea una
   revisione; mix e video risultano da rifare.
8. **Impostazioni del brand**: si decide quale firma è la predefinita per i nuovi
   Reel.
9. **Render**: il mixer monta la firma dell'id scelto, con ducking e verifica
   dell'impronta.

## 7. Interfaccia

Un pannello solo, tre zone:

```
┌─ KORA Sonic Signature Studio ───────────────────────────────┐
│ TESTO      [ KORA. Il mare si impara.            ] 24 car.  │
│            durata stimata 1,6 s · 1 chiamata                │
│ VOCE       (•) Brando  ( ) Tiziana  ( ) altre…              │
│ REGIA      velocità [0,92] · interpretazione [calmo ▾]      │
│            [ prepara ]            ← non spende              │
│            [ genera la firma ]    ← spende, chiede conferma │
├─ ASCOLTO ────────────────────────────────────────────────────┤
│ ▶ bozza 1 · 1,8 s · tiziana 0,92 · [ approva ] [ scarta ]    │
│ ▶ bozza 2 · 1,7 s · tiziana 0,96 · [ approva ] [ scarta ]    │
├─ LIBRERIA ──────────────────────────────────────────────────┤
│ ★ istituzionale  2,586 s  approvata  riservata  ▶           │
│   teaser-mare-1  1,8 s    approvata  [predefinita] ▶        │
└─────────────────────────────────────────────────────────────┘
```

Nel **Mixer del Reel** si aggiunge una riga sola: «firma di questo Reel: [elenco
▾] · posizione [▾]», sopra i tre comandi già esistenti.

## 8. Regole non negoziabili

1. **Nessuna sintesi implicita.** Ogni chiamata parte da un atto esplicito
   (`conferma: true`) dopo che la stima è stata mostrata.
2. **La stima precede la spesa.** Caratteri, durata, Voice ID e costo stimato
   prima di ogni chiamata; log di ogni sintesi con data, id e caratteri.
3. **L'istituzionale è intoccabile.** `riservata: true`, id non riassegnabile,
   SHA-256 verificato prima e dopo ogni operazione che lo legge.
4. **Nessuna scrittura distruttiva.** Versioni conservate; bozze scartate
   spostate, non cancellate.
5. **Un id, un file.** Nessuna firma punta a un file di un'altra.
6. **Compatibilità.** Un progetto vecchio senza `firma_id` continua a funzionare
   esattamente come in 3.7.5.2.
7. **Zero regressioni** sulla suite `tests/kora_studio` (riferimento: 628 P ·
   92 F preesistenti · 0 nuovi).

## 9. Lavoro previsto per la 3.8.0

| Pacchetto | Contenuto | Dipende da |
|---|---|---|
| **P1 — Risoluzione per id** | asset della firma scelta dalla libreria; ricaduta dichiarata; impronte nel render | — |
| **P2 — Separazione degli atti** | approvazione in libreria ≠ promozione a ufficiale; istituzionale non promuovibile | P1 |
| **P3 — Motore di sintesi** | `SINTESI_ABILITATA` con attivazione esplicita, ponte verso `sonic_signature.genera` con testo/voce/velocità/emozione, bozze con id provvisorio | P2 |
| **P4 — Interfaccia Studio** | pannello testo/voce/regia, ascolto e confronto bozze, approvazione, libreria | P3 |
| **P5 — Scelta per Reel e predefinita** | selettore nel Mixer, `firma_predefinita` applicata dalla decisione | P4 |
| **P6 — Collaudo e consegna** | prove funzionali (una per requisito), protezione della firma, pacchetto e documenti | P1–P5 |

Tempi e crediti: da stimare quando P1 e P2 saranno chiusi, perché sono quelli
che possono cambiare il perimetro. Nessuna data è dichiarata qui.

## 10. Collaudo previsto (da approvare prima di iniziare)

| Prova | Atteso |
|---|---|
| Testo vuoto o solo spazi | nessuna chiamata, richiesta rifiutata con motivo |
| Testo valido, senza conferma | stima mostrata, **0 chiamate** |
| Testo valido con conferma | 1 chiamata, bozza ascoltabile, log scritto |
| Bozza approvata | id stabile, SHA-256, compare in libreria, non tocca l'istituzionale |
| Bozza scartata | spostata in archivio, non cancellata |
| Selettore per Reel | la decisione nomina l'id scelto; il mix monta **quel** file |
| `firma_id` inesistente | ricaduta sull'istituzionale, dichiarata nel motivo |
| Posizione apertura/chiusura/secondo | il manifest del render dichiara la posizione e la durata |
| Impronta dell'istituzionale prima/dopo ogni prova | invariata (`d7d6ebae…52b2`) |
| Importazione esterna | nuovo id, nessuna sovrascrittura, SHA-256 registrato |
| Tentativo di promuovere l'istituzionale | rifiutato con motivo |
| Suite completa | 0 nuove regressioni |

## 11. Rischi e mitigazioni

| Rischio | Mitigazione |
|---|---|
| Una sintesi parte per errore e consuma credito | atto esplicito + stima prima + log; `SINTESI_ABILITATA` attivabile solo a mano |
| Una firma nuova sovrascrive l'istituzionale | P2: promozione separata e vietata per gli id riservati |
| Proliferazione di firme simili e ingestibile | libreria con stato bozza/approvata e conteggio; scarto conservativo |
| Progetti vecchi cambiano suono senza volerlo | la ricaduta è dichiarata nel motivo e visibile nel Mixer; nessuna migrazione automatica |
| Costi non prevedibili | costo stimato prima di ogni chiamata; registro delle sintesi |

## 12. Decisioni che spettano al Product Owner

1. La sintesi della firma deve poter usare **anche** la voce narrativa dei Reel,
   o restare separata per non consumare lo stesso credito?
2. Quante bozze si possono tenere aperte prima di approvare (limite consigliato:
   3 per firma)?
3. La firma predefinita del brand, quando si cambia, vale **solo per i nuovi
   Reel** o anche per i progetti esistenti che non hanno scelto? (La 3.7.5.2
   eredita verso tutti: va confermato o ristretto.)
4. Le firme non approvate dopo 30 giorni si archiviano automaticamente?
5. Lo Studio deve poter **duplicare** una firma esistente cambiando solo la
   velocità (senza risintetizzare) o sempre con una nuova sintesi?

---

*Proposta redatta il 19 dicembre 2026. Nessuna implementazione è stata avviata:
il codice della 3.7.5.2 resta com'è, e `SINTESI_ABILITATA` resta `False`.*
