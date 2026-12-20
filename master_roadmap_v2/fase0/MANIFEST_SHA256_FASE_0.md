# FASE 0 — Manifest SHA-256

> **Nota della Fase 0-bis (20 dicembre 2026).** Le impronte di questo file si riferiscono
> alla **versione depositata su Drive** della Fase 0. Nella Fase 0-bis i documenti di questa
> cartella sono stati corretti su due punti (data `20 dicembre 2026`, piano Mac senza switch
> Git e senza comandi distruttivi) e il codice dei contratti è stato corretto per V01–V10:
> per questo le impronte qui sotto possono non coincidere con i file attuali del repository.
> Le impronte aggiornate di **entrambe** le cartelle sono in
> `master_roadmap_v2/fase0bis/MANIFEST_SHA256_FASE_0_BIS.md`. Il deposito su Drive della
> Fase 0 non viene riscritto: la correzione si dichiara qui e nella consegna 0-bis.


**Documento**: verifica · **Versione**: 1.0 · **Data**: 20 dicembre 2026
**Commit di riferimento**: `3aea0c5` (codice e test) · `f014702` (documenti) · branch `arena/36db4987-openmontage`

Verifica, dalla radice del repository:

```bash
grep -E '^[0-9a-f]{64}  \./' MANIFEST_SHA256_FASE_0.md | shasum -a 256 -c
```

I percorsi sono relativi alla radice del repository e iniziano con `./`.
Questo file non può contenere il proprio hash: la sua integrità si verifica ricreando
l'elenco con i comandi indicati in fondo.

## Codice dei contratti — `kora_studio/core/`

```
bd02100d08ca44748acb41b901299887721dcf7b2f75c9bde8c0649c4eb2ebbc  ./kora_studio/core/__init__.py
```

```
d7cedbd8b74d8e5b181be5cb4e7beae668f711818722773ea5450a7a80a21526  ./kora_studio/core/impronte.py
```

```
bd098894befb33e731bb433ce47e34773205031013d7383d7b76eb0d2682cfe9  ./kora_studio/core/manifest_export.py
```

```
c8e696f1e1bde362a6aef3e12adb19c33914f340afe911f660f9b6348f7bdd60  ./kora_studio/core/firma_resolver.py
```

```
f696c90c11c347eeaec96138558b01791f79daf063e46e6acf5ee858d65ed92b  ./kora_studio/core/timeline.py
```

```
02570e7b2b13175e2c265c404da083e0f588c55ce03eda0cc090cdf70e23770b  ./kora_studio/core/elemento_testo.py
```

## Collaudi — `tests/kora_studio/`

```
2838983c4c563ee62d7e7e5d73a993a886a9618df867375bb0cae03ae31d4210  ./tests/kora_studio/test_fase0_impronte.py
```

```
0a3246b5b576fe6976cc41ea9e67969d475807d84399a4ba90d1749a5c290914  ./tests/kora_studio/test_fase0_manifest.py
```

```
3923dda679e697632ad696193adf875897ed99d02d0394f449b2b7de8c31f95a  ./tests/kora_studio/test_fase0_firma_resolver.py
```

```
f35e0fb3225556b84b418451dca690321b6f77943e873a7e8eca38db50f06350  ./tests/kora_studio/test_fase0_timeline.py
```

```
cd0835ae36db3db3a007b6c50df0cd43704fc559de22b7f5a7e1efa03051436c  ./tests/kora_studio/test_fase0_elemento_testo.py
```

```
56f54d37dd781e7ac1a2d3f8429c03eb5f1f7ca25e81fb236dbeeabba0b78bc3  ./tests/kora_studio/test_fase0_integrazione.py
```

## Documenti — `master_roadmap_v2/fase0/`

```
4c38e182f6e4c412a387bd9e449bd05f6195141895478667f19c6236ea897b89  ./master_roadmap_v2/fase0/00_RAPPORTO_TECNICO_FASE_0.md
```

```
684e6e1ff2bc4b0db4dc82a9eeb8e88b37372d0017cd534717162a3a6299bf00  ./master_roadmap_v2/fase0/01_ELENCO_MODIFICHE.md
```

```
dda621dbaa50e51d94bfea6ccad0eff6bbee8db7f889d156e95f4534badb6917  ./master_roadmap_v2/fase0/02_SPECIFICA_CONTRATTI.md
```

```
5d5bb90ebc6a04d3dcc9eab331518b14dc7d3342fffb5cb01fd3c71a1b24e6e3  ./master_roadmap_v2/fase0/03_MATRICE_REQUISITI_TEST.md
```

```
f8e31a4fd0f02135df561374066f24a063631a27aa64b141cd2bdaabe3903880  ./master_roadmap_v2/fase0/04_RISULTATI_COMPARATIVI.md
```

```
81dd2385564b75c3f12210d1350e5b4f1b647b11fc6e3df8242447ccacc3b165  ./master_roadmap_v2/fase0/05_REGISTRO_ANOMALIE_RESIDUE.md
```

```
92f9309970165ccbb7f633325d5d02478eb5a6695420cb9bae7d7c16f18ffaed  ./master_roadmap_v2/fase0/06_PIANO_COLLAUDO_MAC_INTEL.md
```

```
148e85b15104ca6605f584fc9c3f61d800957aa09804a481005fa764623ebe22  ./master_roadmap_v2/fase0/07_ROLLBACK.md
```

```
032680c0cdf438fa1fb6e640b77769063c3379a253be67c7ebc6c71c6c0ddb24  ./master_roadmap_v2/fase0/LINK_DRIVE_FASE_0.md
```

## Ricreare l'elenco

```bash
shasum -a 256 kora_studio/core/*.py tests/kora_studio/test_fase0_*.py master_roadmap_v2/fase0/*.md
```

## Riferimenti invariati (non ricalcolati qui)

| Voce | Valore |
|---|---|
| Commit della baseline | `c84ee02424f214dd9df017ed6978bbf955545ee7` |
| Tag stabile | `v3.7.5.2-mac-intel-baseline` |
| SHA-256 della firma sonora istituzionale | `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` |
