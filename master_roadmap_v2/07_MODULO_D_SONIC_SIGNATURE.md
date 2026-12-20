# 07 — MODULO D · SONIC SIGNATURE STUDIO (ipotesi 3.8.0)

**Fase**: progettazione · **Baseline**: `c84ee02` · **Nessuna sintesi, nessuna chiamata a servizi a consumo**

`SINTESI_ABILITATA = False` resta tale: `signature_library.sintetizza` (r.338) **rifiuta
sempre** con un motivo esplicito. Ogni proposta qui sotto è compatibile con questo stato.

---

## 1. Le cinque decisioni già approvate (vincoli, non opzioni)

| # | Decisione | Conseguenza progettuale |
|---|---|---|
| 1/5 | Tutte le voci disponibili, comprese Brando e Tiziana | il catalogo non filtra per voce; le voci sono metadati della firma |
| 2/5 | Nessun limite rigido; avviso a 3 bozze + costi visibili | contatore e avviso, nessun blocco; costo mostrato **prima** di ogni generazione |
| 3/5 | Il cambio di predefinita vale **solo per i nuovi Reel** | snapshot della firma nel progetto al momento della creazione; pinning esplicito |
| 4/5 | Archiviazione **solo manuale e reversibile**, segnalazione dopo 30 giorni | nessuna cancellazione automatica; avviso informativo, non azione |
| 5/5 | Duplicazione con time-stretch locale **oppure** nuova sintesi | due vie dichiarate nel dialogo, mai scelte silenziosamente |

## 2. Requisito per requisito

| ID | Requisito | Stato verificato | Proposta |
|---|---|---|---|
| D1 | Protezione istituzionale assoluta: l'asset ufficiale non è sostituibile; `approva_variante()` **non deve** sostituire l'ufficiale | **RISCHIO REALE**: `sonic_signature.approva_variante` (r.204) copia l'ufficiale in `ufficiale_precedente_<data>.mp3` e **promuove** la variante ad asset ufficiale | separare **approva in libreria** (nuova versione, ufficiale intatto) da **promuovi ad ufficiale** (atto distinto, per ora **disattivato** con motivo); l'asset `d7d6ebae…52b2` non è mai destinazione di scrittura |
| D2 | Percorso Prepara → Genera → Ascolta → Approva | **PARZIALE**: esistono generazione (spenta), libreria, mixer; manca il percorso guidato | procedura a quattro passi con stato in ciascun passo e impossibilità di saltare «Ascolta» |
| D3 | Tutte le voci disponibili (1/5) | **DA VERIFICARE** nel catalogo voci | nessun filtro; voci come dato |
| D4 | Nessun limite rigido, avviso a 3 bozze, costi visibili (2/5) | **ASSENTE** | contatore per firma; dialogo con costo stimato e durata; nessun blocco |
| D5 | Libreria/versioni/SHA-256/import esterno | `signature_library` **PARZIALE** | schema `firma{id, nome, voce, versione[], hash[], origine, stato, predefinita}`; import esterno con hash e provenienza dichiarata |
| D6 | Il default vale solo per i nuovi Reel, con snapshot/pinning (3/5) | **OPERATIVO ma implicito**: `firma.decisione` risolve a runtime; nessuno snapshot | al momento della creazione del Reel si scrive `firma_snapshot = {firma_id, versione, sha256}`; il progetto esistente **non** cambia se cambia la predefinita; pinning manuale disponibile |
| D7 | Archiviazione solo manuale e reversibile (4/5) | **ASSENTE** | `archiviata: true/false` reversibile; segnalazione dopo 30 giorni «firma non usata da 30 giorni», nessuna azione |
| D8 | Duplicazione con time-stretch locale **o** nuova sintesi (5/5) | **ASSENTE** | dialogo a due vie; time-stretch locale dichiara il fattore e il degrado; nuova sintesi richiede conferma e mostra il costo |
| D9 | Selezione firma nel Mixer con durata/coda, nessun taglio silenzioso | **PARZIALE**: `firma.posizione_secondi` (r.348) calcola la posizione; il taglio è possibile | se la firma non entra, **chiedere**: accorciare la dissolvenza, spostare, accettare il taglio (mai automatico); mostrare durata firma, durata coda, spazio disponibile |
| D10 | `firma_id` trasportato ma asset sempre istituzionale; **blocco esplicito** se l'ID scelto è assente | **NOMINALE**: `firma.py:272` trasporta l'id; l'asset resta `asset_attuale()` | risolutore unico (§3): id+versione → hash verificato → file; se assente: blocco con messaggio, **nessun** ripiego silenzioso all'ufficiale |

## 3. Risolutore unico della firma

```
risolvi(decisione) ->
  stato == "spenta"                 -> nessun asset
  stato == "attiva":
      id, versione = decisione.firma_id, decisione.versione
      voce = libreria[id].versioni[versione]
      se voce assente o archiviata            -> BLOCCO {motivo: "firma scelta non disponibile"}
      se sha256(file) != voce.sha256          -> BLOCCO {motivo: "asset alterato"}
      altrimenti                              -> {file, hash, durata, voce, versione}
  stato == "predefinita" (eredità)  -> snapshot del progetto, altrimenti predefinita corrente
                                        (e in questo caso la GUI scrive «eredità»)
```

Regola d'oro: **un solo punto** decide quale file suona. Mixer, export e diagnosi lo usano;
nessuno lo ricalcola. Questo chiude sia D10 sia il rischio di divergenza fra mix e render.

## 4. Compatibilità con l'esistente

* I tre Reel usano l'eredità: restano con l'asset istituzionale, nessuna migrazione.
* Lo snapshot non introduce modifiche ai progetti esistenti: si popola solo alla prima
  scrittura successiva (o resta «eredità»).
* `approva_variante` resta **com'è** finché non esiste la via separata: non lo si
  modifica in questa fase e non si esegue.
* La protezione B.1 (eredità del brand) **non** viene corretta retroattivamente: si
  documenta che i progetti esistenti ereditano, e che i futuri cambi di default valgono
  solo per i nuovi Reel (D6). La GUI mostra l'origine.

## 5. Prove del modulo D

| # | Prova | Atteso |
|---|---|---|
| D-T1 | Hash dell'asset istituzionale prima/dopo ogni operazione | invariato `d7d6ebae…52b2` |
| D-T2 | Approvazione di una variante | nuova versione in libreria, **ufficiale intatto** |
| D-T3 | Tentativo di promozione | funzione disattivata con motivo esplicito |
| D-T4 | `firma_id` inesistente | blocco, nessun ripiego |
| D-T5 | `firma_id` con hash diverso | blocco «asset alterato» |
| D-T6 | Cambio predefinita | Reel esistenti invariati (impronta), nuovi Reel con la nuova |
| D-T7 | Archivio | reversibile, nessuna cancellazione |
| D-T8 | Firma più lunga dello spazio | scelta esplicita, nessun taglio silenzioso |
| D-T9 | Duplicazione | due vie; il time-stretch dichiara fattore e degrado |
| D-T10 | Avviso a 3 bozze e costi | mostrati, nessun blocco |
| D-T11 | Sintesi spenta | rifiuto con motivo; nessuna chiamata a Cartesia |

## 6. Rischi del modulo D

| Rischio | Prob. | Impatto | Mitigazione |
|---|---|---|---|
| `approva_variante` viene usata «come prima» e sovrascrive l'ufficiale | media | **altissimo** | via separata prima di toccare la UI; test D-T1/T2 come guardiani |
| Copia `ufficiale_precedente_<data>` accumula file | alta | basso | inventario e regola di conservazione dichiarata |
| Lo snapshot rende invisibile un cambio voluto | media | medio | pinning visibile + «allinea alla predefinita» come atto esplicito |
| Costo delle sintesi non prevedibile | media | medio | costo mostrato prima, mai addebito automatico |
