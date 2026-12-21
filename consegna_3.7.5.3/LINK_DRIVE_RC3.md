# Deposito RC3 — KORA Studio Light 3.7.5.3

Cartella Drive ufficiale: `1eFLI_WOkdm7lKhW2llsBxxPKZ_G_i6E2`
Sottocartella **dedicata** (nuova, nessun file sovrascritto):
[`RC3 — 3.7.5.3 (2026-11-19)`](https://drive.google.com/drive/folders/1Rdp_JxkEB7utokv8SaWXSULyMGmlnjmj)

## Pacchetto

| voce | valore |
|---|---|
| file | `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc3.zip` |
| **build depositata su Drive** | 3 876 774 byte · SHA-256 `97d50172610021eb2b88be9afebb1adda21663765c302cd181cf040dcf2314f5` |
| Drive file id | `12Ctc4WwyIGHexxfXEKqxRoyohB2wwxwZ` |
| **build nel repository** | 3 876 775 byte · SHA-256 `2370e3be8367dbfb1214d903300b0778a2ef73932625285deb4b6e3c442712b1` |
| ramo | `arena/36db4987-openmontage`, base `491e36c`; il commit del pacchetto è quello che contiene questo file (`git log -1 -- consegna_3.7.5.3/LINK_DRIVE_RC3.md`) |
| riga «commit» nel manifest | riferimento del **commit di build**, non più raggiungibile perché gli amend successivi hanno riscritto il ramo. La corrispondenza va letta sui file, non su quella riga: `verifica_pacchetto.py` dà `ok: true` con 1002 file identici all'albero del tip, 0 diversi, 0 assenti. |

> **Perché due impronte.** Il pacchetto è stato ricostruito dopo il commit
> finale, per far coincidere la riga del commit nel manifest con l'albero
> pubblicato. Il codice, l'installer, gli strumenti di collaudo e i documenti
> dentro i due archivi sono gli stessi; cambia la sola intestazione del
> manifest (`MANIFEST_SHA256.md`: commit e data di scrittura). Entrambe le
> build passano `verifica_pacchetto.py` (`ok: true`, 1002 file identici al
> commit) e `prova_copia_isolata_3753.sh` (19/19). Il servizio Drive ha
> rifiutato il nuovo trasferimento per limite di quota di questa sessione: la
> build depositata resta quella con SHA-256 `97d5017…`, coerente con il file
> `.sha256` accanto e con `LEGGIMI_RC3.txt`. Chi preferisce la ricostruzione
> esatta al commit `fdf3a4e` la prende dal repository e verifica il proprio
> `.sha256`; nessuna delle due è più «corretta» dell'altra quanto al contenuto
> funzionale, e questo è dichiarato invece di essere nascosto.

## Contenuto della sottocartella

| file | Drive id | nota |
|---|---|---|
| `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc3.zip` | `12Ctc4WwyIGHexxfXEKqxRoyohB2wwxwZ` | pacchetto completo |
| `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc3.zip.sha256` | `1W1f6-5Mtng_QgsAPH2Yo01hGMtpFS-_R` | impronta |
| `08_RAPPORTO_TECNICO_RC3.md` | `1YoAEm41hory8AFC5quJcvXKChVeIz13K` | rapporto consolidato |
| `09_MATRICE_RC3.md` | `1rLx2ndBhnujiHciubjUZNcqmOqswTNSy` | matrice anomalie/cause/correzioni/prove |
| `10_PROCEDURE_RC3.md` | `1kFzdYHEbxD8C5B7yYJlAo2dk8q-DtECW` | copia isolata, collaudo Mac, rollback |
| `11_EVIDENZE_RC3.md` | `1tiCmo582g8Rpo6Spz7UDeNRI0c2Mh5sJ` | indice delle evidenze con SHA-256 |
| `07_pytest_rc3.xml` | `1yNlMwpSZOGVbTc3W_gVxXpsNd7ZcobOc` | JUnit delle 16 prove |
| `LEGGIMI_RC3.txt` | `1GdgSUcB9XscEHPeKbMfhe8WTuWovRM0b` | indice rapido |

## Che cosa non è stato caricato come file separato

* `aggiorna_kora_3.7.5.3.sh` da solo: il servizio ha rifiutato ulteriori
  trasferimenti di file in questa sessione (*rate limit*), dopo il pacchetto e
  la sua impronta. Lo script è **dentro** il pacchetto (radice
  `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc3/aggiorna_kora_3.7.5.3.sh`) e nel
  repository al commit `fdf3a4e`; è identico byte per byte (verificato da
  `verifica_pacchetto.py`: 1002 file identici al commit).
* i file di evidenza grezzi (JSON e log) restano nel repository sotto
  `master_roadmap_v2/fase0ter_moduloA/rc3/evidenze/`: `11_EVIDENZE_RC3.md` ne
  riporta contenuto e SHA-256, così restano verificabili. Se serve la copia
  integrale sulla cartella Drive, si può ripetere il caricamento in una
  sessione successiva senza toccare nulla di quanto già depositato.

## Release precedenti

Intatte: la cartella `1eFLI_WOkdm7lKhW2llsBxxPKZ_G_i6E2` conserva i 14 file
della consegna RC2 e la cartella `1E9lRzzm-ahTvEIBrLlIKc9m02fK2WEOK` dell'addendum
RC non è stata toccata. Il deposito RC3 è una sottocartella nuova.
