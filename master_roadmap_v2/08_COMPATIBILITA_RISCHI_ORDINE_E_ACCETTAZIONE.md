# 08 — COMPATIBILITÀ, RISCHI, ORDINE DI SVILUPPO, CRITERI DI ACCETTAZIONE

---

## 1. Matrice di compatibilità

| Componente esistente | Modulo A | Modulo B | Modulo C | Modulo D | Vincolo |
|---|---|---|---|---|---|
| Tre Reel (`prj_5a32d5e07a` rev.100, `prj_4775e0f274` rev.6, `prj_0614530f2c`) | invariati | si aprono senza reimportazione | si aprono senza reimportazione | eredità, nessuna migrazione | **nessuna scrittura** sui progetti esistenti |
| DB (schema 3.7.5.2) | nessuna migrazione | solo campi opzionali | solo campi opzionali | solo campi opzionali | additivi, popolati alla prima scrittura |
| Contratto import attuale | invariato | esteso, nessun campo rimosso | esteso | esteso | `kora-composizione/2` retrocompatibile |
| Firma istituzionale `d7d6ebae…52b2` | sola lettura | — | sola lettura | **mai destinazione di scrittura** | hash verificato a ogni uso |
| `SINTESI_ABILITATA=False` | resta | resta | resta | resta | nessuna chiamata a servizi a consumo |
| Pacchetto e baseline 3.7.5.2 | intatti | intatti | intatti | intatti | il pacchetto collaudato non si modifica |
| Mac Intel 10.15 / installer | nessuna nuova dipendenza | nessuna nuova dipendenza obbligatoria | idem | idem | HyperFrames opzionale e spento |
| `composizione.py` (due percorsi testo) | — | **da unificare** | — | — | prerequisito di B8 |
| `piano_composizione.py` (transizioni dichiarate) | — | — | **da applicare** | — | prerequisito di C5 |
| `sonic_signature.approva_variante` | — | — | — | **da affiancare**, non modificare ora | prerequisito di D1 |

## 2. Rischi trasversali (con probabilità, impatto, mitigazione, segnale d'allarme)

| # | Rischio | Prob. | Impatto | Mitigazione | Segnale d'allarme |
|---|---|---|---|---|---|
| R1 | **Doppio rendering del testo** persiste e anteprima ≠ master | alta | alto | `engine` per elemento + test B-T6 | nel comando FFmpeg due layer per lo stesso elemento |
| R2 | **Firma ufficiale sovrascritta** da una variante | media | altissimo | via separata, promozione disattivata, D-T1/T2 | compare un nuovo file ufficiale, hash cambia |
| R3 | **Transizioni** restano etichetta senza effetto | alta | medio | catena unica anteprima/master | nessun `xfade` nel comando |
| R4 | **Upscale** delle clip a bassa risoluzione giudicato «difetto» | alta | medio | scheda qualità prima del render | l'utente segnala immagini morbide |
| R5 | L'editor diventa un quarto modello del testo | media | alto | riuso dei normalizzatori esistenti | due funzioni di normalizzazione |
| R6 | HyperFrames entra come dipendenza obbligatoria | media | alto | gate G1–G6, default nativo | il progetto non si apre senza il componente |
| R7 | Il render incrementale si rompe per impronte incomplete | media | medio | impronta per nodo (A.4) | ogni modifica rigenera tutto |
| R8 | Il manifest verifica meno file di quanti ne contiene il pacchetto | media | alto | conteggio atteso + blocco | differenza fra conteggio e atteso |
| R9 | Il rollback ripristina dati non coerenti con il codice | bassa | alto | rollback già esistente, provato in sandbox | `--ripristina-dati` senza backup verificato |
| R10 | Costi di sintesi non prevedibili | media | medio | costo mostrato prima, nessun addebito automatico | generazioni senza conferma |

## 3. Ordine di sviluppo (dipendenze, non calendario)

```
FASE 0  Fondamenta condivise (bloccante per tutto)
        ├─ impronta per nodo + manifest di export (A.4)
        ├─ risolutore unico della firma (D10) — sola lettura, nessuna scrittura sull'ufficiale
        └─ timeline unica come modello (B/C/D)

FASE 1  Modulo A (qualità operativa)
        A.5 health · A.3 falso positivo · A.7 pulsante · A.8 manifest · A.6 dichiarato/effettivo
        A.1/A.2 diagnostica con codice del pacchetto

FASE 2  Modulo B (testo)
        B0/B2 editor → B7 timing → B5 template → B8 contratto/engine unico
        → B9 equivalenza anteprima/master → B1 gate HyperFrames (solo se i gate passano)

FASE 3  Modulo C (video)
        C1 adattamento → C2/C3/C4 trasformazioni e trim → C5 transizioni (anteprima+master)
        → C6 scheda qualità → C7 provenienza → C8 timeline visibile

FASE 4  Modulo D (firma)
        D2 percorso guidato → D5 libreria/versioni → D6 snapshot → D9 mixer
        → D4 bozze/costi → D7 archivio → D8 duplicazione → D1 separazione della promozione
```

**Perché quest'ordine**: la Fase 0 toglie i tre conflitti strutturali (impronta, firma,
timeline) senza i quali ogni modulo successivo costruirebbe sopra un doppio stato.
Il modulo A è breve e rende affidabili le prove. B precede C perché la timeline di C
serve a B solo come modello, mentre l'editor di B è il difetto più sentito dall'utente.
D viene per ultimo: è il modulo con il rischio più alto (R2) e beneficia dello snapshot.

**Ordine interno alternativo ammesso**: C prima di B **solo** se la timeline viene
consegnata nella Fase 0 e collaudata. Non è ammesso anticipare D prima di A.4.

## 4. Criteri di accettazione (globali)

Un modulo si considera accettato **solo** se valgono tutti:

1. **Nessuna regressione**: le prove dei tre Reel, della firma e dell'installer passano; impronte dell'asset istituzionale invariate.
2. **Nessuna nuova dipendenza obbligatoria**; eventuali componenti opzionali si disattivano e il progetto resta usabile.
3. **Un solo percorso di disegno per elemento** e un solo punto che risolve la firma.
4. **Fallback esplicito**: ogni degrado è scritto nell'interfaccia e nel piano con il motivo.
5. **Prove misurabili**: ogni requisito ha un test che fallisce prima e passa dopo; le tolleranze sono numeriche (v. `05` §4).
6. **Manifest e pacchetto**: SHA256SUMS + manifest con conteggio atteso, verifica con `shasum -c`, preflight non distruttivo, backup bloccante, `.venv`/asset/dati preservati, rollback provato, dry-run delle migrazioni.
7. **Nessun test saltato chiamato PASS** (regola della §9 del documento ufficiale).
8. **Documentazione consegnata** con l'ID di ogni requisito, la fonte, lo stato, il confronto, la proposta, le dipendenze, la stima relativa e la prova.

## 5. Cosa **non** è stato deciso qui

* le etichette definitive delle versioni (3.7.5.3 / 3.7.6 / 3.7.7 / 3.8.0 restano **indicative**);
* l'accensione dell'adattatore HyperFrames, che dipende dai gate G1–G6 non ancora eseguibili;
* la promozione di una firma ad asset ufficiale: la via resta **disattivata** in questa fase;
* il calendario: nessun impegno temporale è stato inventato, solo impegni relativi (bassa/media/alta) e dipendenze.
