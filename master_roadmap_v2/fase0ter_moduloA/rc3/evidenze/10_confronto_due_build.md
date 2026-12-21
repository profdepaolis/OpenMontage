# Confronto analitico delle due build 3.7.5.3 RC3

Questo documento risponde al punto §3 dell'audit sulle evidenze distributive: due pacchetti
`.zip` della stessa release sono stati prodotti e caricati in momenti diversi, con impronte
SHA-256 diverse, e occorre stabilire **se il contenuto è diverso** o se la differenza riguarda
solo i metadati dell'archivio.

Strumento: `tools/collaudo_3753/confronta_pacchetti.py` (nuovo, protocollo
`kora-confronto-pacchetti/1`). Il confronto è fatto sui **byte decompressi** di ogni voce
(SHA-256 per singolo file), non sui byte dell'archivio: gli orari di compressione, l'ordine
delle voci e i metadati del filesystem non producono differenze.

Comando:

```
.venv/bin/python tools/collaudo_3753/confronta_pacchetti.py PRIMO.zip SECONDO.zip --out <file.json>
```

## 1. Le due build

| build | commit citato nel `MANIFEST_SHA256.md` | byte | SHA-256 dell'archivio |
|---|---|---|---|
| D (prima) | `bfdb9a1` | 3 876 774 | `97d50172610021eb2b88be9afebb1adda21663765c302cd181cf040dcf2314f5` |
| E (seconda) | `fdf3a4e` | 3 876 775 | `2370e3be8367dbfb1214d903300b0778a2ef73932625285deb4b6e3c442712b1` |

Le due build sono state ricostruite dai rispettivi worktree (`git worktree` su `bfdb9a1` e su
`fdf3a4e`, cartella nuova, stessa procedura `costruisci_pacchetto_3753.sh`), perché i file
originali non sono più presenti su disco.

## 2. Esito del confronto (evidenza `10_confronto_due_build.json`)

| voce | valore |
|---|---|
| voci comuni | 1032 |
| identiche (stesso SHA-256) | **1031** |
| differenti | **1** |
| solo nella prima / solo nella seconda | 0 / 0 |
| verdetto | **`solo_manifest`** |

L'unica voce differente:

| file | byte prima | byte seconda | SHA-256 prima | SHA-256 seconda |
|---|---|---|---|---|
| `MANIFEST_SHA256.md` | 114 577 | 114 577 | `d94e03d8…657265ea` | `50cba884…12bc2ac9` |

La differenza è di **una sola riga**: quella che dichiara il commit del motore
(``commit `bfdb9a1` `` / ``commit `fdf3a4e` ``). Stessa dimensione, 1031 impronte identiche,
zero file aggiunti o rimossi: **il contenuto applicativo delle due build è lo stesso**.

## 3. Perché le impronte dell'archivio differiscono (prova)

Ricostruendo la build E dal commit `fdf3a4e` si ottiene un archivio da **3 876 775 byte**,
cioè **esattamente la stessa dimensione** della build E originale, con SHA-256
`d5b8e312…` ≠ `2370e3be…`. Confrontando la ricostruzione con l'archivio ufficiale
(`10bis_ricostruzione_vs_ufficiale.json`):

| voce | valore |
|---|---|
| voci comuni | 1032 |
| identiche | **1032** |
| differenti | 0 |
| verdetto | **`identici`** |

Conclusione: `costruisci_pacchetto_3753.sh` produce archivi **non deterministici a livello di
byte** (gli orari di compressione entrano nell'archivio), mentre il **contenuto è
riproducibile**. La SHA-256 di un `.zip` KORA non è quindi un'identità del contenuto: per
verificare che due pacchetti siano lo stesso pacchetto si confrontano le impronte delle voci
(questo strumento), e per verificare che un pacchetto corrisponda a un commit si usa
`verifica_pacchetto.py --commit <sha>`.

## 4. Conseguenza operativa (artefatto ufficiale unico)

1. La cifra `97d50172…` della build D **non** è un pacchetto diverso: è la stessa release con
   il manifest che cita `bfdb9a1`.
2. Il manifest della build E cita `fdf3a4e`, che **non è raggiungibile sul ramo pubblico**
   (è un commit abbandonato: il ramo `arena/36db4987-openmontage` passa da `491e36c` a
   `389a6c7`). Da qui il 404 segnalato dall'audit: non è perdita di dati, è un riferimento a
   un commit non più sul ramo.
3. L'artefatto ufficiale unico viene quindi **ricostruito** da un commit che sia antenato del
   ramo pubblicato, verificato con `verifica_pacchetto.py` e depositato con il proprio
   `.sha256`; le cifre ufficiali sono quelle in `consegna_3.7.5.3/LINK_DRIVE_RC3.md` e nel
   file `.sha256` accanto al pacchetto. Un archivio non contiene mai la propria impronta
   (autoreferenzialità).
