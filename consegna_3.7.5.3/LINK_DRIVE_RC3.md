# Deposito RC3 — KORA Studio Light 3.7.5.3

Cartella Drive ufficiale: `1eFLI_WOkdm7lKhW2llsBxxPKZ_G_i6E2`
Sottocartella **dedicata**: [`RC3 — 3.7.5.3 (2026-11-19)`](https://drive.google.com/drive/folders/1Rdp_JxkEB7utokv8SaWXSULyMGmlnjmj)
· cartella precedente dell'addendum RC `1E9lRzzm-ahTvEIBrLlIKc9m02fK2WEOK`: intatta.

## Artefatto ufficiale — uno solo

| voce | valore |
|---|---|
| file | `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc3.zip` |
| byte | **3 888 582** |
| SHA-256 | `8971a30d18af27c91c072c399a40d439c7391616ed41b3df16b31cf2b877b2cd` |
| commit di build | `b71de0c` — **antenato** del ramo pubblicato `arena/36db4987-openmontage` |
| Drive file id | `1fdZWqCYwfr7W1LDaN8NSN3BKfUN01TU8` |
| `.sha256` (Drive) | `1m5K-oPoHDK1PZdmEvluhKWg0hn_1ct7w` |
| `verifica_pacchetto.py --commit b71de0c` | `ok: true` — 1005 file identici all'albero del commit, 0 diversi, 0 assenti |
| `prova_copia_isolata_3753.sh` | 19 controlli · 19 PASS · 0 FAIL |

Il pacchetto non contiene la propria impronta (autoreferenzialità): le cifre stanno
qui e nel file `.sha256` accanto, e sono le stesse del deposito.

### Perché questa cifra e non `97d5017…` o `2370e3be…`

Sono la **stessa release**: due build prodotte in momenti diversi, con la riga del
commit nel manifest diversa e nient'altro. Confronto sui byte decompressi
(`confronta_pacchetti.py`, evidenza `10_confronto_due_build.json`): 1032 voci comuni,
**1031 identiche**, 1 diversa (`MANIFEST_SHA256.md`, 114 577 byte da entrambe le parti),
nessun file aggiunto o rimosso — verdetto `solo_manifest`.

L'impronta di un `.zip` non è un'identità del contenuto: ricostruendo la build dal
commit si ottengono gli stessi byte di contenuto ma un archivio con SHA-256 diverso
(`10bis_ricostruzione_vs_ufficiale.json`: **1032 voci su 1032 identiche**). Per questo
la verifica si fa sui file (`verifica_pacchetto.py`) e il confronto fra pacchetti sulle
voci (`confronta_pacchetti.py`).

Le build precedenti **non sono cancellate**: quella da 3 876 774 byte
(`SUPERATO_97d5017_…`) e quella intermedia da 3 888 282 byte (`SUPERATO_3364130_…`,
identica all'ufficiale tranne un unico strumento di elenco delle evidenze) restano
nella stessa cartella, con descrizione che dice di non usarle per installare. Così la
storia resta leggibile e non c'è ambiguità su che cosa si installa.

## Contenuto della sottocartella

| file | Drive id | nota |
|---|---|---|
| `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc3.zip` | `1FTb6l5jwk8ZvCGptcHs30VBy63sTlQVa` | pacchetto ufficiale (3 888 582 byte) |
| `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc3.zip.sha256` | `1m5K-oPoHDK1PZdmEvluhKWg0hn_1ct7w` | impronta ufficiale |
| `LEGGIMI_RC3.txt` | `1GdgSUcB9XscEHPeKbMfhe8WTuWovRM0b` | indice rapido, cifre ufficiali, che cosa è cambiato |
| `08_RAPPORTO_TECNICO_RC3.md` | `1YoAEm41hory8AFC5quJcvXKChVeIz13K` | rapporto consolidato (§11: repliche sulle evidenze) |
| `09_MATRICE_RC3.md` | `1rLx2ndBhnujiHciubjUZNcqmOqswTNSy` | matrice anomalie/cause/correzioni/prove |
| `10_PROCEDURE_RC3.md` | `1kFzdYHEbxD8C5B7yYJlAo2dk8q-DtECW` | copia isolata, collaudo Mac, rollback |
| `11_EVIDENZE_RC3.md` | `1tiCmo582g8Rpo6Spz7UDeNRI0c2Mh5sJ` | indice delle 19 evidenze con SHA-256 |
| `07_pytest_rc3.xml` | `1yNlMwpSZOGVbTc3W_gVxXpsNd7ZcobOc` | JUnit delle 16 prove RC3 |
| `SUPERATO_97d5017_…_rc3.zip` | `12Ctc4WwyIGHexxfXEKqxRoyohB2wwxwZ` | build superata, conservata |
| `SUPERATO_97d5017_…_rc3.zip.sha256` | `1W1f6-5Mtng_QgsAPH2Yo01hGMtpFS-_R` | impronta della build superata |
| `SUPERATO_3364130_…_rc3.zip` | `1FTb6l5jwk8ZvCGptcHs30VBy63sTlQVa` | build superata (3 888 282 byte), conservata |
| `SUPERATO_3364130_…_rc3.zip.sha256` | `1fSQlzivGQu39sQuokBJ_ZtQZgOx4nutB` | impronta della build superata |

## Che cosa non è caricato come file separato

* i file di evidenza grezzi (JSON, log, JUnit) restano nel repository sotto
  `master_roadmap_v2/fase0ter_moduloA/rc3/evidenze/`: `11_EVIDENZE_RC3.md` ne riporta
  contenuto e SHA-256, e si rigenera con `tools/collaudo_3753/elenca_evidenze.py`;
* l'installer da solo non è più un file separato: è **dentro** il pacchetto
  (radice `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc3/aggiorna_kora_3.7.5.3.sh`) e nel
  repository; `verifica_pacchetto.py` garantisce che sia identico al commit.
  (Nel deposito precedente il caricamento separato era stato rifiutato per limite di
  quota della sessione: qui non serve ripeterlo.)

## Release precedenti

Intatte: la cartella `1eFLI_WOkdm7lKhW2llsBxxPKZ_G_i6E2` conserva i 14 file della
consegna RC2 e la cartella `1E9lRzzm-ahTvEIBrLlIKc9m02fK2WEOK` dell'addendum RC non è
stata toccata. Nessun file delle release precedenti è stato spostato o rinominato:
le uniche rinomine riguardano i due file superati di questa stessa cartella.
