# Consegna RC4 — dove sta tutto (Drive)

Cartella Drive della consegna RC3 (la stessa, come richiesto):
**`1Rdp_JxkEB7utokv8SaWXSULyMGmlnjmj`**

## Pacchetto ufficiale RC4

| voce | valore |
|---|---|
| nome | `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc4.zip` |
| byte | **3 898 008** |
| SHA-256 | **`bd7d3c141c33b43d5c94ae8dee32c55ca25b86fb15c652a29f2863edf0893d8c`** |
| MD5 (controllo di trasferimento) | `4b387fe1ef980743928299f3a36f0e4b` |
| commit di build | `fd47b20` |
| id Drive | `1r00ilchtfssdQHD8BLXTuo2mf5rBJrfF` |
| `.sha256` | id `1Gs2Xfa77axb0Qza0eMVzkwGFATXvQf0S` (113 B) |

Nella cartella restano il pacchetto RC3 (`8971a30d…`, id `1fdZWqCYwfr7W1LDaN8NSN3BKfUN01TU8`) e le
due build marcate `SUPERATO_…`: servono come storia, **non** vanno installate.

## Documenti RC4

| file | contenuto | id Drive | byte |
|---|---|---|---|
| `LEGGIMI_RC4.txt` | che cos'è, cifre, difetto corretto, che cosa cambia e che cosa no, prove | `1aBy5YavzyX8uVCH_m2MgM-UH8ZrXWXk8` | 3 016 |
| `01_ADDENDUM_TECNICO_RC4.md` | il difetto e le sette correzioni (C1–C7), ciò che non cambia, prove, limiti | `1y2gLm1_dUwS3m1Ci16-SwQqtAex6exH2` | 8 892 |
| `02_MATRICE_PRE_POST_RC4.md` | matrice PRE/POST: percorso · versione · SHA-256 per ogni ruolo; confronto con la RC3; FAIL/WARN spiegati; codici di uscita | `19LO3hDp1EYzLeHspgXfw9G9bK7Hw9gRv` | 8 232 |
| `03_PROCEDURA_COLLAUDO_MAC_RC4.md` | procedura aggiornata per il collaudo Mac Intel sulla copia RC2 isolata | `1umoNd8ZlwsGe3N5ouzJqyR1M9b0V9Ub3` | 7 490 |
| `04_EVIDENZE_RC4.md` | indice delle evidenze, prove riproducibili, cifre del pacchetto | `1nCnCqtJTmBaPNdJz4VI086uW2yl2tJ-0` | 5 201 |
| `01_pytest_rc4_rc3.xml` | JUnit delle 22 prove (6 RC4 + 16 RC3) | `1uY0oz4EyKkB_ZkSGVAdp_kRuu0GMJT4T` | 3 208 |

Commit e diff integrali sono nel repository, in
`master_roadmap_v2/fase0ter_moduloA/rc4/evidenze/` (`04_commit_RC4.txt`, `04_diff_RC4.patch`), insieme
alle evidenze delle due esecuzioni reali dell'installer (strumenti eseguiti, esiti, rapporti, log).

## Come si verifica il trasferimento

```bash
shasum -a 256 KORA_3.7.5.3_aggiornamento_macOS_Intel_rc4.zip
# bd7d3c141c33b43d5c94ae8dee32c55ca25b86fb15c652a29f2863edf0893d8c
```

Un'impronta diversa = download da rifare. Il collaudo su Mac Intel resta da eseguire e il suo esito
è del Product Owner: qui non si dichiara alcun superamento.
