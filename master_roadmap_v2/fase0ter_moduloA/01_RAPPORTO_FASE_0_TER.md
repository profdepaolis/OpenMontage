# 01 — RAPPORTO TECNICO · CHECKPOINT 1 (Fase 0-ter)

**Obiettivo del checkpoint**: nessun consumatore operativo deve risolvere la firma per
conto proprio; nessun fallback silenzioso; protezione integrale dell'asset istituzionale;
compatibilità con i progetti esistenti; strumento Teaser su firma di libreria; contratti
tipografici, temporali e delle impronte **effettivamente** usati nei percorsi operativi.

---

## 1. Il difetto di partenza (misurato su `a68ac49`)

| # | Difetto | Prova |
|---|---|---|
| R1 | `firma_resolver` era importato **solo** da `sonic_signature.py`: Mixer, Director e render risolvevano con `sonic_signature.risolvi_per_reel(config)` passando **solo il config**, perdendo stato, origine e motivo | `grep -rn "risolvi_per_reel" kora_studio` su PRE: 3 chiamanti, nessuno con il resolver canonico |
| R1b | `mixer._piano_progetto` racchiudeva la risoluzione in `try/except` e lasciava `firma["montabile"]` dal ramo precedente: un resolver rotto non si vedeva | `mixer.py` PRE, blocco 262-278 |
| R1c | `director.firma_per_piano` e `production_json` rifacevano `verifica_integrita`: **due verdetti** sullo stesso hash | PRE `director.py:1669`, `production_json.py:703` |
| R3 | `tools/collaudo_teaser_originale.py` copiava l'asset ufficiale nella cartella di collaudo con `carica_esterno` + `approva` | PRE righe 200-230 |
| R5 | timeline, impronte ed elementi testuali erano moduli del core **senza consumatori**: nessun percorso operativo li calcolava | `grep -rn "core import timeline\|core import impronte" kora_studio/agents` su PRE: nessun risultato |

---

## 2. Che cosa è cambiato

### 2.1 Un contratto solo: `firma_resolver.risolvi_per_reel()`

```python
risolvi_per_reel(decisione_o_config, *, base=None, client=None) -> dict
```

* accetta la **decisione** di `agents.firma.decisione()` oppure il suo `config` (forma
  storica): i consumatori non cambiano i nomi dei campi che leggono;
* restituisce la forma storica (`file`, `durata_sec`, `montabile`, `riuso`, `testo`,
  `motivo`, `config`, `chiamate_api`) **riempita dal resolver canonico** `risolvi()`;
* aggiunge ciò che serve a chi monta: `sha256`, `sha256_atteso`, `sha256_verificato`,
  `bloccato`, `blocco`, `posizione`, `punto_sec`, `ingresso_sec`, parametri di mix,
  `coerenza_brand` (dichiarato · effettivo · nota), `parametri_confrontabili`;
* **non sintetizza mai**: `client` è accettato e ignorato, e l'ignoranza è dichiarata
  (`sintesi: False`, `client_ignorato: true`, `chiamate_api: 0`).

### 2.2 Consumatori ricablati

| Consumatore | Prima | Adesso |
|---|---|---|
| `mixer._piano_progetto` | `sonic_signature.risolvi_per_reel(firma_cfg)` in `try/except` muto | `firma_resolver.risolvi_per_reel(traccia_firma)`; l'errore è **dichiarato** (`bloccato`, `errore`, `motivo`) |
| `director.firma_per_piano` | `sonic_signature` + `verifica_integrita` separata | `firma_resolver.risolvi_per_reel(decisione)`; `sha256` e `integrita` vengono dal resolver |
| `production_json.produci_da_json` | idem, più secondo controllo d'integrità | risoluzione canonica; il manifest prende `sha256`/`sha256_verificato` dal resolver |
| `render_state._nodo_audio` | solo la decisione | decisione **+ risoluzione** (`file`, `sha256`, `sha256_verificato`, `codice_blocco`): cambiare l'asset invalida il render |
| `sonic_signature.risolvi_per_reel` | risolveva e poteva chiamare `genera` | facciata deprecata che **delega**; `deprecato: True`, `chiamate_api: 0` sempre |
| QC (`reel_qc`) e QA (`qa_finale`) | leggevano il dict prodotto dal render | invariati: leggono lo stesso dict, ora canonico (nessun secondo verdetto) |

**Base path**: la facciata storica riceve la **cartella della firma**, il resolver la
**brand dir**. La normalizzazione è una sola, in `_cartella_firma()` / `_base_brand()`, e
accetta entrambe le forme dichiarando il caso.

### 2.3 Protezione dell'asset istituzionale

* l'istituzionale si risolve **dal meta e dall'hash**, non da `libreria.json`: una voce di
  libreria vecchia senza `sha256` non può bloccare la firma ufficiale;
* se il file non corrisponde all'impronta approvata: `bloccato: true`,
  `blocco.codice = "istituzionale_alterato"`, `montabile: false` — **non si monta**;
* la risoluzione è in sola lettura: nessuna scrittura sull'asset (verificato da V12);
* l'id `istituzionale` resta riservato: `registra_importazione` lo rifiuta (V13);
* `carica_esterno` continua a non sostituire l'asset ufficiale (Fase 0-bis, V01).

### 2.4 Compatibilità con i progetti esistenti

* zero migrazioni, zero rewrite di `kora_data`;
* un progetto che dichiara `firma_id: "istituzionale"` monta l'asset verificato anche se
  la libreria non ha una voce (caso reale dell'installazione);
* i progetti senza decisione seguono la regola della Fase 0-bis (nessun retrofit
  silenzioso: `legacy_da_verificare`).

### 2.5 Strumento di collaudo Teaser

`tools/collaudo_teaser_originale.py`:

1. prende il file della firma (`--firma` oppure dall'installazione, **copia**);
2. `signature_library.registra_importazione(..., approvata=True)` → voce di libreria con
   `sha256` calcolato dal file;
3. `signature_library.imposta_predefinita(id)`;
4. riscrive **solo** il blocco `audio.firma_vocale` del JSON importato con
   `firma_id` della voce, `stato: "attiva"`, `usa_asset_approvato: true`;
5. dichiara nel rapporto «Firma sonora in libreria» e «Asset istituzionale: non toccato»;
6. nessun percorso è aggirato: il render risolve l'entry come per qualunque progetto.

### 2.6 Contratti del core nei percorsi operativi

Nuovo `kora_studio/agents/integrazione_core.py` (sola lettura):

* `elementi_del_progetto()` → `elemento_testo.normalizza` su ogni testo di scena, con
  `ignorati` (motivo) e `duplicati` dichiarati;
* `stato()` → timeline canonica (`timeline.costruisci`), impronte per nodo
  (`impronte.nodi_da_progetto` + `calcola`), e un blocco `coerenza` con:
  durata dichiarata vs timeline, **tolleranza di quantizzazione al frame** dichiarata,
  firma presente nella timeline, validazione della timeline, grafo delle impronte;
* `manifest_di_export()` → `manifest_export.costruisci` con le tre revisioni;
* `stato_manifest()` → `fresco` / `obsoleto` / `sconosciuto`.

Nel render (`production_json.produci_da_json`) il blocco è calcolato **dopo** aver scritto
il manifest storico e produce:

* `exports/<id>/manifest_core.json` (protocollo `kora-export-manifest/1`, con
  `impronta_progetto`, `impronta_render`, `impronta_snapshot`, tre revisioni, misure);
* `risultato["contratti_core"]`, `risultato["manifest_core"]`, `risultato["revisioni_export"]`.

---

## 3. Prove (Fase 0-ter)

| Test | Che cosa dimostra |
|---|---|
| `test_fase0ter_v11.py` (14) | nessun consumatore risolve da solo; il Mixer e il Director ricevono la **decisione**; un resolver rotto è dichiarato; la facciata delega; nessuna `verifica_integrita` parallela |
| `test_fase0ter_v12.py` (7) | istituzionale integro montato e **mai riscritto**; alterato → `istituzionale_alterato`; firma di libreria montata con hash; senza hash → `hash_mancante`; zero sintesi anche con client pronto |
| `test_fase0ter_v13.py` (4) | il Teaser non chiama `carica_esterno`; il flusso libreria→predefinita→montaggio funziona; l'istituzionale resta intatto; l'id riservato è rifiutato |
| `test_fase0ter_v14.py` (11) | timeline, elementi e impronte prodotti dal ponte; i testi cambiano **solo** il nodo `testi`; la firma entra nell'impronta audio e nella timeline; manifest con tre revisioni e stato `fresco`/`obsoleto`; il render registra i contratti; l'asset della firma invalida il render |

Totale **36 test** nuovi per il Checkpoint 1, tutti discriminanti: su `a68ac49` il modulo
`integrazione_core` non esiste, il resolver canonico non è chiamato dai consumatori e il
Teaser usa `carica_esterno` (vedi `04`).

---

## 4. Test esistenti toccati (dichiarati)

Cinque test della 3.7.5.2 codificavano il **vecchio** comportamento permissivo. Sono stati
aggiornati, non indeboliti:

| File | Modifica | Perché |
|---|---|---|
| `test_v3752_firma.py` | la fixture del brand di prova dichiara il **proprio** asset come ufficiale (`SHA_ISTITUZIONALE` + `SHA256_UFFICIALE`) | un brand finto deve dichiarare la propria impronta: la protezione non si allenta, un file alterato resta non montabile |
| `test_v3743_pipeline.py` | idem + `integrita` ora `True` (asset dichiarato ufficiale) + **nuovo** controllo: asset alterato → `montabile: False`, `blocco.codice = "istituzionale_alterato"` | il test pretendeva che un asset alterato venisse montato dichiarando `integrita: False`: la 3.7.5.3 non monta più un asset alterato |
| `test_v373_cache_revisione.py` | parametro `monkeypatch` e dichiarazione dell'asset approvato come ufficiale | stessa ragione |

Nessun altro test è stato modificato.

---

## 5. Esito

**CHECKPOINT 1 superato**: tutti i consumatori operativi passano dal resolver canonico,
nessun fallback silenzioso residuo, asset istituzionale protetto e verificato, progetti
esistenti compatibili, Teaser su firma di libreria, contratti del core eseguiti nel render.
