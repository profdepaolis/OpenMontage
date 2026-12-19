# IDENTIFICAZIONE ESATTA DEL COMMIT STABILE

**Baseline 3.7.5.2 · Mac Intel · 19 dicembre 2026**

---

## 1. Il tag

| Campo | Valore |
|---|---|
| Nome del tag | `v3.7.5.2-mac-intel-baseline` |
| Tipo | tag **annotato** (contiene un messaggio, non è un semplice puntatore) |
| Oggetto del tag | `672241d149c14d2560668a75cbd5ed152d35a785` |
| **Commit puntato** | **`c84ee02424f214dd9df017ed6978bbf955545ee7`** |
| Albero (tree) del commit | `5b263b62a0f71b194efeed8d0a85813afac60137` |
| Commit genitore | `4be83033aa7f562dfd350640995ad21591be4488` |
| Ramo | `arena/36db4987-openmontage` |
| Deposito | `git push origin v3.7.5.2-mac-intel-baseline` · verificato sul remoto |

Comandi per verificarlo su qualunque macchina:

```bash
git fetch origin tag v3.7.5.2-mac-intel-baseline
git rev-parse v3.7.5.2-mac-intel-baseline^{}      # → c84ee02424f214dd9df017ed6978bbf955545ee7
git rev-parse v3.7.5.2-mac-intel-baseline^{tree}  # → 5b263b62a0f71b194efeed8d0a85813afac60137
git cat-file -p v3.7.5.2-mac-intel-baseline       # → messaggio del tag
```

## 2. Perché il tag non punta al commit di consegna

Il commit `4be8303` è il commit di **deposito**: contiene il pacchetto zip, i
documenti e l'indice Drive. Conteneva però anche due file che, dopo la
costruzione del pacchetto, erano stati toccati nel repository:

| File | Scostamento trovato | Azione |
|---|---|---|
| `tools/collaudo_3752/aggiorna_manifest.py` | una riga di **documentazione** (il comando di verifica stampato dentro `MANIFEST_SHA256.md`) era stata corretta **dopo** il build del pacchetto | riportato alla versione contenuta nel pacchetto |
| `VERSIONE` | presente nel pacchetto (`3.7.5.2`) e **mai versionato** nel repository | aggiunto al repository |

Nessuno dei due tocca il comportamento dell'applicazione, ma la regola posta
dal Product Owner è esplicita: il tag non deve contenere modifiche successive
non validate. Per rispettarla alla lettera è stato creato il commit
**`c84ee02`** («riallineamento esatto al pacchetto collaudato»), che riporta il
repository **al** pacchetto — non il pacchetto al repository. Il pacchetto zip
non è stato toccato: la sua impronta è la stessa del collaudo.

## 3. Verifica byte per byte: pacchetto zip ↔ commit del tag

Metodo: ogni file del pacchetto è stato estratto e confrontato, come oggetto Git
(blob SHA-1 con intestazione `blob <dimensione>\0`, la stessa funzione usata da
Git), con il contenuto del medesimo percorso nel commit `c84ee02`. I file sotto
`app/` sono confrontati con il percorso senza il prefisso `app/`, che è la
convenzione del pacchetto.

| Esito | File |
|---|---|
| **Identici** | **962** |
| Fuori confronto — documenti e strumenti propri del pacchetto (`documenti/*`, `collaudo/*`, `SHA256SUMS`) | 16 |
| Diversi | **1** — `app/kora_studio/frontend/tsconfig.tsbuildinfo` |
| Totale file nel pacchetto | 979 |

### L'unica esclusione, dichiarata

`kora_studio/frontend/tsconfig.tsbuildinfo` (109 371 byte, SHA-256
`36533e357ee4646976fd1324c8da142eb7797342f331c1b597bd7b83d8cb0b3d`) è la
**cache incrementale di TypeScript**: contiene l'elenco dei file compilati e i
riferimenti alle dichiarazioni dei tipi, non codice eseguibile. È esclusa dal
repository per convenzione (`.gitignore`, riga 106) e si rigenera con
`npm run build`. Il **prodotto** della compilazione — `frontend/out/`, cioè
l'interfaccia che l'utente vede — è invece versionato e **coincide** tra
pacchetto e tag: 47 file su 47 identici.

Per completezza: il repository a `c84ee02` contiene 3 396 oggetti file, il
pacchetto ne spedisce 979. Il pacchetto è un **sottoinsieme** del repository,
mai un insieme diverso: nessun file del pacchetto è estraneo al commit.

## 4. Impronte di riferimento del codice accettato

SHA-256 del contenuto (calcolate sul contenuto del tag, non sul file di lavoro):

| File | SHA-256 |
|---|---|
| `kora_studio/agents/firma.py` | `331940d4a0723fb0fe9b4dabf628bcbdc3dfa4388829e13ba9bf9a2f22889fd3` |
| `kora_studio/agents/signature_library.py` | `91d77b1a29c51e33e01d3e6b74f99bfb6b0e0c3670df47aaa554120dd8db8332` |
| `kora_studio/agents/mixer.py` | `fe2b4098932af01f3f0d72948d948b76c21d0d41537a911a713e64a5fef547c7` |
| `kora_studio/api/app.py` | `500dc0eedf16946dbf2025be5a333a40d43bd487a25c2481f9cf2e839eaf7e61` |
| `kora_studio/frontend/src/components/MixerPanel.tsx` | `b89775e0b56aa04a740efc9eb7c55c5cc27718332c024ca29c78674bc8714b04` |
| `kora_studio/frontend/out/index.html` | `cfb279fc064fc958313f5d87761730c5bf4c1dec9a6931b79c6a447f4addbc8f` |
| `aggiorna_kora_3.7.5.2.sh` | `de78badc63d8c9363e9cf5f5b4f9ff3cfd9ec4b75d226603ee0c46204fb75e0d` |
| `VERSIONE` | `77bf4cf24b446e391754c87af31f07d7e12d8c2dadbce40cdf6836e01d01ebbb` |
| `tools/collaudo_3752/aggiorna_manifest.py` | `2431787fa8b62ba9edd2ebabd207bcef185b8ee57c31d5e88528fbe11278932f` |

Verifica rapida di un'installazione (dalla cartella dell'app):

```bash
git cat-file blob v3.7.5.2-mac-intel-baseline:kora_studio/agents/firma.py | shasum -a 256
shasum -a 256 kora_studio/agents/firma.py
```

## 5. Storia della linea delle baseline

| Baseline | Tag | Commit | Pacchetto | Stato |
|---|---|---|---|---|
| 3.7.5 | `v3.7.5-mac-intel-baseline` | `32b5aa3` | 2 766 432 byte · `5b149eca…80d` | conservata, non spostata |
| **3.7.5.2** | **`v3.7.5.2-mac-intel-baseline`** | **`c84ee02`** | 3 642 444 byte · `a7be0ea8…d20` | **baseline corrente** |

I due tag sono indipendenti. Nessuno dei due è stato riassegnato: un tag che si
sposta non è più una baseline.

## 6. Commit della linea 3.7.5.2

| Commit | Contenuto |
|---|---|
| `c423926` | motore: decisione unica della firma, tre stati, impronte |
| `7ada5a9` | interfaccia (Mixer), strumenti di collaudo, pacchetto, consegna |
| `4be8303` | deposito su Drive, indice dei link, manifest a 18 file |
| `c84ee02` | **riallineamento esatto al pacchetto** — commit del tag |
