# FASE 0-bis — Prova di integrità: firma, asset, progetti

**Documento**: 06 di 07 · **Data**: 20 dicembre 2026
**Scopo**: dimostrare, con prove riproducibili, che la Fase 0-bis **non** ha toccato la firma
istituzionale, gli asset, i progetti esistenti, il database, la baseline e i tag.

---

## 1. La firma istituzionale non è stata rigenerata

| Prova | Comando / fatto | Esito |
|---|---|---|
| Costante invariata | `grep SHA256_UFFICIALE kora_studio/agents/sonic_signature.py` | `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` |
| Nessuna chiamata TTS | i collaudi decorano la firma con fixture WAV sintetiche; il contatore `chiamate_api` resta `0` nelle risoluzioni | 0 chiamate |
| Nessuna scrittura sul percorso ufficiale | in Fase 0-bis l'unica funzione che scrive su `brand/sonic_signature/kora_sonic_signature.*` è `carica_esterno`, che ora **rifiuta** quando l'asset è l'istituzionale | bloccata |
| `approva_variante` | adattatore del contratto unico: scrive solo in `brand/signature/…` | nessuna scrittura sull'ufficiale |
| Diff | `git diff 19e57fc -- kora_data` | vuoto |

**Perché le fixture sono sintetiche.** Il mandato chiede di provare i percorsi che possono
scrivere l'ufficiale usando un asset istituzionale **sintetico**. Nei collaudi
`test_fase0bis_v01.py` e `test_fase0bis_v07.py` l'asset «istituzionale» è un WAV generato
(8 kHz, 2,586 s) e la costante attesa viene sostituita, **per il solo test**, con l'hash di
quel file. Così si esercita il percorso vero (incluso l'invariante «l'ufficiale non cambia»)
senza leggere, copiare o rigenerare la firma reale.

**Controprova dell'invariante.** In `test_approva_variante_non_modifica_l_asset_ufficiale`
si verifica che, dopo l'approvazione:

* lo SHA-256 del file ufficiale è identico a quello di partenza;
* `firma_resolver.verifica_istituzionale()["integro"]` è `True` prima **e** dopo;
* non esistono file `ufficiale_precedente_*`;
* la voce di libreria punta al file della variante, non all'ufficiale.

---

## 2. Asset, progetti, database

| Oggetto | Prova | Esito |
|---|---|---|
| `prj_5a32d5e07a`, `prj_4775e0f274`, `prj_0614530f2c` | nessuna funzione di Fase 0-bis apre progetti in scrittura; i collaudi usano `tmp_path`; `git diff` non tocca `kora_data` | intatti |
| Database | nessuna migrazione, nessuna query di scrittura aggiunta | intatto |
| Asset audio/video | nessun file sotto `kora_data` modificato; il diff è vuoto | intatti |
| Baseline `c84ee02` e tag `v3.7.5.2-mac-intel-baseline` | non spostati; `c84ee02` resta antenata di HEAD | intatti |
| Credenziali | nessun file di credenziali letto o scritto | intatte |

---

## 3. Cosa la Fase 0-bis **può** scrivere

| Percorso | Cosa scrive | Quando |
|---|---|---|
| `brand/signature/libreria.json` + `brand/signature/<id>/` | una voce di libreria e la copia della variante | solo con `approva_variante` / `approva_in_libreria`, su richiesta esplicita |
| nessun altro | — | — |

`carica_esterno` continua a scrivere `brand/sonic_signature/kora_sonic_signature.*`, ma solo
quando l'asset attuale **non** è l'istituzionale approvato. Sull'asset istituzionale la
scrittura è rifiutata con `bloccato_da: "fase0bis/Q3"` e l'indicazione dell'alternativa.

---

## 4. Correzioni documentali della Fase 0

La consegna Fase 0 riportava due dati sbagliati. Sono corretti nei documenti della Fase 0 e
dichiarati qui, perché i file già depositati su Drive restano come sono (non si riscrive un
deposito firmato: si dichiara la correzione nella consegna successiva).

| Documento | Prima | Dopo |
|---|---|---|
| `master_roadmap_v2/fase0/00_RAPPORTO_TECNICO_FASE_0.md` e gli altri file della consegna | «Data: 19 novembre 2026» | «Data: 20 dicembre 2026» |
| `master_roadmap_v2/fase0/06_PIANO_COLLAUDO_MAC_INTEL.md` | macOS 10.15, piano con switch Git | macOS **15.8.1**, copia isolata, nessuno switch Git, nessun comando distruttivo |

Il dettaglio del piano corretto è nel documento `05_PIANO_COLLAUDO_MAC_SENZA_SWITCH.md` di
questa consegna; la correzione nei file della Fase 0 è tracciata nel commit di questa fase.

---

## 5. Limite noto e dichiarato

L'integrità della firma reale **sul Mac del PO** non è verificabile da qui: questo ambiente
non contiene l'asset. La verifica va fatta con il comando di sola lettura del documento 05
(§4), prima e dopo il collaudo. Fino a quella prova, la dichiarazione corretta è: «nessun
percorso della Fase 0-bis scrive l'asset istituzionale, e la costante attesa è invariata» —
non «la firma sul Mac è stata verificata».
