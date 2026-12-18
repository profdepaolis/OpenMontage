# Manifest della release — KORA Studio 3.7.4.3

## Identità

| Campo | Valore |
|---|---|
| Versione | `3.7.4.3` (`kora_studio.__version__`, `app.version`, `versione_motore` nelle schede) |
| Base | 3.7.4.2 · commit `861a494` · tag `v3.7.4.2` |
| Branch | `arena/36db4987-openmontage` |
| Tag | `v3.7.4.3` |
| Data | 2026-12-17/18 (UTC) |
| Firma sonora attesa | `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` |
| Chiamate Cartesia | 0 |

## Confezione

| Campo | Valore |
|---|---|
| File | `KORA_Studio_3.7.4.3.zip` |
| Byte | 1.455.404 |
| SHA-256 | `88ed415276b72be9bb0bc0d75c1ff69db4aec215741f40104dd7dc9d7e911b63` |
| ID Drive | `1hCnM-CHLTuOqI5PTZmb7HTTTPt6Iq3nK` |
| Cartella Drive | `1UGouN_MqZrrIvlEj_SBnqnUu9PHjHe76` |
| File nel pacchetto | 246 (245 nell'inventario + `MANIFEST.sha256`) |
| Codice | `kora_studio/` 167 file · test 54 file · font del Marchio 3 |

## Contenuto verificabile

* `MANIFEST.sha256` — impronta SHA-256 di **ogni** file del pacchetto:
  `aggiorna_kora_3.7.4.3.sh --applica` rifiuta di installare se un solo byte non
  corrisponde.
* `kora_studio/agents/preferenze.py` — nuovo, il cuore della correzione.
* `kora_studio/frontend/out/` — interfaccia compilata (nessuna build sul Mac).
* `assets/kora/*.ttf` — font del Marchio (senza, i testi tornano a 8 px).
* `collaudo_3743.py` — il collaudo end-to-end dagli endpoint, rilanciabile sul Mac.
* `tests/kora_studio/test_v3743_pipeline.py` + fixture
  `fixtures/prj_5a32d5e07a_estratto.json` — 11 prove sul progetto reale.
* Documenti: relazione, diagnosi, matrice, collaudo, simulazione installer,
  rollback, rapporto per ChatGPT.

## Non contiene

Database, progetti, materiali del Vault, chiavi, `.env`, cache, `node_modules`,
backup, dati dell'utente. Il pacchetto non modifica `kora_data/`.

## Riproducibile

```bash
python tools/pack_374.py --versione 3.7.4.3     # rigenera pacchetto + zip
shasum -a 256 consegna_3.7.4.3/KORA_Studio_3.7.4.3.zip
```

Lo SHA-256 dello zip dipende dagli orari dei file: rigenerandolo cambia (il
contenuto no). L'impronta che conta per l'installazione è `MANIFEST.sha256`, che
riguarda i singoli file, non lo zip.
