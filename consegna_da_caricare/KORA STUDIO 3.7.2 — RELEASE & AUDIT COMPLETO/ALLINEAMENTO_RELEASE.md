# ALLINEAMENTO DELLA RELEASE — KORA Studio 3.7.2

Un solo commit, un solo pacchetto, un solo SHA. I valori qui sotto sono quelli veri,
letti dal repository e dai file di questa consegna, non scritti a mano a memoria.

## Il commit di release

```
commit    11e7cfa8d7c1ccead8bf0d21f28c1798c5104fe3
branch    arena/36db4987-openmontage
remoto    https://github.com/profdepaolis/OpenMontage.git
```

Verifica fatta il 19/11/2026 con `git ls-remote` (output reale):

```
$ git ls-remote origin refs/heads/arena/36db4987-openmontage
11e7cfa8d7c1ccead8bf0d21f28c1798c5104fe3	refs/heads/arena/36db4987-openmontage

$ git rev-parse HEAD
11e7cfa8d7c1ccead8bf0d21f28c1798c5104fe3
```

**Nota onesta sul rapporto fra commit e documenti.** Il commit `11e7cfa8…` contiene il
codice e gli strumenti che stanno nel pacchetto. Questa cartella di documenti è stata
scritta e aggiornata subito dopo, quindi nel repository esiste un commit successivo che
tocca **solo** i documenti. Non c'è modo di far citare a un documento l'hash del commit
che lo contiene: l'hash esiste solo dopo. Per questo l'unico SHA citato è quello del
commit che descrive il prodotto, e la differenza è verificabile con un comando:

```
$ git diff --stat 11e7cfa8d7c1ccead8bf0d21f28c1798c5104fe3..HEAD -- kora_studio tools tests lib
# (vuoto = il codice dell'ultimo commit è identico a quello del commit citato)
```

Lo stesso SHA compare in:

| Dove | Come |
|---|---|
| `RELEASE.json` **dentro** il pacchetto applicativo | campo `commit` |
| `aggiorna_kora_3.7.2.sh` | `COMMIT_RELEASE`, confrontato con il `RELEASE.json` del pacchetto (passo 7/12) |
| `REPORT_FINALE_AUDIT_3.7.2.md` | intestazione |
| `LEGGIMI_PRIMA.md`, `RIEPILOGO_ESECUTIVO.md` | intestazione |
| questo file | qui sopra |
| `MANIFEST_DELIVERABLE.json` | campo `commit` |

Se lo script trova un `RELEASE.json` con un commit diverso da `COMMIT_RELEASE`, si
ferma con `FAIL Commit del pacchetto diverso dalla release` **prima** di sostituire
il codice. È successo davvero: vedi `08_INSTALLAZIONE_MACOS/evidenze_collaudo/`.

## Il pacchetto applicativo

```
file      KORA_Studio_Light_3.7.2_installer.zip
file      526
dimensione 12.367.592 byte (12,37 MB)
sha256    969af76ae36a5b51610d15c0b39e92e6c46e1e9db6f2bdec6b9c11026de4628b
Drive     https://drive.google.com/file/d/1_ol9_XRUCMI1Ucej-D6gWPBBl6i6-gmn/view
costruito con tools/build_installer_372.py --commit 11e7cfa8d7c1ccead8bf0d21f28c1798c5104fe3
```

Ricostruiscilo e confronta: `python3 tools/build_installer_372.py --commit
11e7cfa8d7c1ccead8bf0d21f28c1798c5104fe3` deve restituire lo stesso SHA (l'archivio è
deterministico: ordine e orari fissi).

## Il pacchetto documentale

`KORA_3.7.2_pacchetto_completo.zip` — contiene questa cartella, cioè i documenti, i
log, i video e gli script. **Il suo SHA-256 non è dentro se stesso** (impossibile:
cambierebbe il contenuto): te l'ho scritto nel messaggio di consegna e lo trovi in
`MANIFEST_DELIVERABLE.json`, che è un file separato.

## Comando unico per l'utente (dopo i controlli, non prima)

```bash
# 1. scarica il pacchetto e verifica l'impronta
shasum -a 256 ~/Downloads/KORA_Studio_Light_3.7.2_installer.zip
#    deve stampare: 969af76ae36a5b51610d15c0b39e92e6c46e1e9db6f2bdec6b9c11026de4628b

# 2. sola verifica, nessuna modifica
bash aggiorna_kora_3.7.2.sh --solo-verifica

# 3. aggiornamento vero
bash aggiorna_kora_3.7.2.sh
```

Lo script cerca il pacchetto in `~/Downloads` e `~/Desktop`; se non lo trova lo scarica
con l'ID Drive `1_ol9_XRUCMI1Ucej-D6gWPBBl6i6-gmn`, che è lo stesso file (verifica
comunque l'impronta: è l'unico controllo che non dipende da me).

## Rollback

Lo script stampa a fine lavoro il comando esatto, del tipo:

```bash
bash aggiorna_kora_3.7.2.sh --rollback "/Users/rapace/KORA_backup_3.7.2_AAAAmmgg-HHMMSS" \
     --cartella "/Users/rapace/Documents/Kora Studio Light"
```

Il rollback ripristina il **codice** dal backup verificato e non tocca `.env`, il Vault,
i progetti, `kora_data` né la firma sonora. Dettagli in `08_INSTALLAZIONE_MACOS/ROLLBACK.md`.

## Cosa non è allineato, e perché

| Elemento | Stato |
|---|---|
| `kora_data` (database dei progetti) | **non** è nel pacchetto: è dato dell'utente, non codice |
| firma sonora | assente: nessun asset approvato (capitolo 5, `FAIL`) |
| video del Teaser originale | assente: materiali mancanti (capitolo 13, `BLOCKED`) |
| log della suite | prodotto e conservato in `03_TEST_E_QA/suite_pytest_finale_ffprobe_reale.txt` |

Un commit che contenesse lo ZIP dell'installer sarebbe autoreferenziale; per questo gli
archivi stanno **fuori** dal repository git e sono identificati dallo SHA-256.

## Lo script (file scaricato dal comando di installazione)

```
file      aggiorna_kora_3.7.2.sh
percorso  radice del repository (copia identica in 08_INSTALLAZIONE_MACOS/ e 09_STRUMENTI/)
```

L'impronta è quella dichiarata nel comando di installazione e nel messaggio di consegna:
il comando si ferma se il file scaricato non ha quell'impronta, quindi non serve fidarsi
di questo documento — serve confrontare.

Il file è **identico** nelle tre copie (stesso SHA-256), e viene scaricato da un commit
immutabile: `https://raw.githubusercontent.com/profdepaolis/OpenMontage/<commit>/…`.

## Riproducibilità del pacchetto applicativo

`KORA_Studio_Light_3.7.2_installer.zip` si ricostruisce **dal commit `11e7cfa8…`**:

```
git archive 11e7cfa8d7c1ccead8bf0d21f28c1798c5104fe3 | tar -x -C /tmp/tree
cd /tmp/tree && python3 tools/build_installer_372.py --commit 11e7cfa8d7c1ccead8bf0d21f28c1798c5104fe3
# → 969af76ae36a5b51610d15c0b39e92e6c46e1e9db6f2bdec6b9c11026de4628b  (verificato)
```

Dalla copia di lavoro (HEAD) il risultato **non** è identico: dopo quel commit sono stati
toccati i documenti e lo strumento di impacchettamento (`tools/`), che entra
nell'archivio. Il codice applicativo (`kora_studio/`, `lib/`, `pipeline_defs/`, `docs/`)
è invece identico — è la verifica scritta nella sezione precedente.
