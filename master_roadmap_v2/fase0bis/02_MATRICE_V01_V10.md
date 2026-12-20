# FASE 0-bis — Matrice V01–V10: difetto, prova, correzione

**Documento**: 02 di 07 · **Data**: 20 dicembre 2026
**Metodo imposto dal mandato**: per ogni voce, **prima** un collaudo di accettazione che
fallisce sulla Fase 0 consegnata (`/tmp/fase0_pre`, estratto da `git archive 19e57fc`),
**poi** la correzione minima. La colonna «prova su PRE» è misurata: 51 dei 71 collaudi nuovi
falliscono davvero sulla Fase 0; i 20 che passano sono invarianti già rispettati e sono
dichiarati come **guardie di regressione**, non come prove del difetto.

| Voce | Collaudi | Discriminanti su PRE | Guardie |
|---|---|---|---|
| V01 | 6 | 5 | 1 |
| V02 | 6 | 6 | 0 |
| V03 | 5 | 5 | 0 |
| V04 | 5 | 5 | 0 |
| V05 | 5 | 4 | 1 |
| V06 | 6 | 5 | 1 |
| V07 | 9 | 4 | 5 |
| V08 | 9 | 6 | 3 |
| V09 | 10 | 4 | 6 |
| V10 | 10 | 7 | 3 |
| **Totale** | **71** | **51** | **20** |

---

## V01 — l'approvazione non sostituisce l'ufficiale

| | |
|---|---|
| **Difetto** | `sonic_signature.approva_variante` copiava la variante sopra l'asset ufficiale; l'endpoint `POST /api/brand/firma/variante/{ident}/approva` era la porta reale |
| **Prova su PRE** | `test_approva_variante_non_modifica_l_asset_ufficiale` fallisce: il file ufficiale cambia SHA-256. `test_endpoint_approva_variante_risponde_senza_promuovere` fallisce: la risposta non dichiara `promozione`. `test_approva_variante_non_lascia_copie_ufficiale_precedente` fallisce: compare `ufficiale_precedente_*`. `test_carica_esterno_non_sovrascrive_l_istituzionale` fallisce: l'import sostituisce l'istituzionale |
| **Correzione** | adattatore minimo su `firma_resolver.approva_in_libreria`; libreria non distruttiva; `carica_esterno` bloccata sull'istituzionale |
| **Guardia** | `test_il_contratto_rifiuta_la_promozione` (il contratto `promuovi_ad_ufficiale` rifiutava già in Fase 0: resta come guardia) |
| **Asset di prova** | WAV **sintetico** (8 kHz, 2,586 s) con hash preso come costante «istituzionale» per il test: la firma vera non viene mai letta né rigenerata |
| **Esito** | 6/6 PASS |

## V02 — precedenza per campo

| | |
|---|---|
| **Difetto** | stile come blocco unico; preset e manuale non entravano campo per campo; `provenienza` per blocco |
| **Prova su PRE** | 6/6 falliscono: `dimensione` piatta assente da `stile`, `provenienza["stile.dimensione"]` assente, `opacita: 0` non conservata come provenienza di campo |
| **Correzione** | `_fonti_stile` con ordine `manuale > piatto > annidato > preset > default` e provenienza per campo; `_conflitti_sinonimi` |
| **Esito** | 6/6 PASS |

## V03 — piatto su annidato, conflitto dichiarato

| | |
|---|---|
| **Difetto** | vinceva l'annidato (regola della baseline) e il conflitto non era dichiarato |
| **Prova su PRE** | 5/5 falliscono: `stile.colore` restava quello annidato e `conflitti` era assente |
| **Correzione** | piatto vince, conflitto in `origine.conflitti` **e** in `conflitti` (chiave sempre presente, anche `[]`); sinonimi con valori diversi dichiarati, vince la scrittura canonica |
| **Esito** | 5/5 PASS |

## V04 — l'ingresso non si modifica

| | |
|---|---|
| **Difetto** | copia superficiale: la scrittura di `timing.out` finiva nel dizionario del chiamante |
| **Prova su PRE** | 5/5 falliscono: dopo `normalizza`, l'oggetto ricevuto conteneva `timing.out` |
| **Correzione** | `_piatto_semplice` + `_copia` su ogni strato (piatto, annidato, extra, preset, manuale); nessun riferimento condiviso |
| **Esito** | 5/5 PASS |

## V05 — un ID, un livello

| | |
|---|---|
| **Difetto** | il controllo confrontava i **motori**: due copie dello stesso ID con lo stesso motore passavano |
| **Prova su PRE** | 4/5 falliscono: due copie con contenuto diverso davano `ok: True` |
| **Correzione** | raggruppamento per ID: copie identiche → `deduplicati`, copie diverse → `doppioni`, `strati` = livelli disegnati (1 per ID), fallback dichiarato |
| **Guardia** | motore nativo predefinito + fallback dichiarato (già corretto in Fase 0) |
| **Esito** | 5/5 PASS |

## V06 — la decisione non perde valori

| | |
|---|---|
| **Difetto** | `volume: 0` → `None`; `ducking` solo da `config`; `punto_sec`/`ingresso_sec` e i fade sparivano; `stato` esplicito scavalcato da `abilitata` |
| **Prova su PRE** | 5/6 falliscono con differenze precise (`None` invece di `0`, chiavi assenti) |
| **Correzione** | presenza esplicita (`_presente`) invece di `or`; `stato_origine`; trasporto di tutti i parametri canonici; `secondo` come alias |
| **Guardia** | decisione vuota = `non_specificata` (già corretto) |
| **Esito** | 6/6 PASS |

## V07 — nessun montaggio senza verifica

| | |
|---|---|
| **Difetto** | `verifica_hash=False` spegneva il controllo; hash assente non bloccava; la predefinita veniva applicata ai progetti legacy |
| **Prova su PRE** | 4/9 falliscono: `hash_mancante` assente, `bypass_rifiutato` assente, `legacy_da_verificare` assente, `sha256_verificato` assente |
| **Correzione** | hash sempre verificato con `bypass_rifiutato` dichiarato; `hash_mancante`, `asset_alterato`, `firma_non_approvata`, `firma_non_disponibile`; legacy bloccato salvo snapshot; `impronta_firma` con i parametri |
| **Guardie** | file alterato, snapshot, firma assente, firma disattivata, impronta dipendente dai parametri (comportamenti già corretti in Fase 0) |
| **Esito** | 9/9 PASS |

## V08 — timeline con i parametri effettivi

| | |
|---|---|
| **Difetto** | la firma si posizionava con `secondo` (ignorando `punto_sec`), `volume`/`ducking`/`fade` non arrivavano, le tracce audio non esistevano |
| **Prova su PRE** | 6/9 falliscono: la firma finiva sull'outro invece che a 7,0 s; `tracce.audio.voiceover` assente; `tracce.dichiarate` assente |
| **Correzione** | parametri canonici + tempi in secondi e frame; `_tracce_audio` (blocco singolo o lista, `inizio+durata` o `inizio+fine`, `dentro_il_reel`, avvisi); `dichiarate`/`conteggi`; proiezione senza modificare il progetto |
| **Guardie** | 625 frame a 25 s, stabilità dell'impronta, firma non montabile dichiarata |
| **Esito** | 9/9 PASS |

## V09 — impronte con tempi, durata e grafo coerente

| | |
|---|---|
| **Difetto** | durata del Reel fuori dal nodo audio (25→26 s non invalidava il mix); normalizzazione invisibile; grafo del documento diverso dal codice |
| **Prova su PRE** | 4/10 falliscono: `mix` non compare fra i nodi invalidati; `verifica_grafo` assente; i tempi della traccia non entrano nel nodo |
| **Correzione** | `durata_reel_sec` + `normalizzazione` (−14 LUFS / −1 dBTP dichiarati) + tempi e hash delle tracce; hash dell'asset video; `render ← piano, anteprima, mix`; `verifica_grafo()` eseguita dai collaudi |
| **Guardie** | cambio editoriale che non tocca l'audio, parametri della firma, hash video, impronta di progetto (già corretti) |
| **Esito** | 10/10 PASS |

## V10 — manifest verificabile

| | |
|---|---|
| **Difetto** | `verifica.ok: true` con revisioni `null`, SHA dell'export assente, asset senza hash, snapshot non verificabile |
| **Prova su PRE** | 7/10 falliscono: revisioni nulle, export senza hash, asset senza hash, snapshot manomesso, protocollo/schema, manifest completo, stato «obsoleto ma valido» |
| **Correzione** | revisioni obbligatorie, SHA dell'export valido e coincidente, verifica severa degli asset, protocollo e `versione_schema`, `impronta_snapshot` ricalcolata, `stato()` con `integro`/`storico_valido` |
| **Guardie** | hash dell'export discorde, asset alterato, round-trip su disco (già corretti) |
| **Esito** | 10/10 PASS |

---

## Regola di onestà applicata

* Un collaudo che passa anche su PRE **non** viene presentato come prova del difetto: è una
  guardia, e la tabella lo dice.
* Nessun SKIP o ERROR è contato come PASS.
* I confronti sono per identità di collaudo (`classname::name`), non per conteggio.
