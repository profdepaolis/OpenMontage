# Consegna RC4 — dove sta tutto (Drive)

Cartella Drive della consegna RC3 (la stessa, come richiesto):
**`1Rdp_JxkEB7utokv8SaWXSULyMGmlnjmj`**

## Pacchetto ufficiale RC4

| voce | valore |
|---|---|
| nome | `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc4.zip` |
| byte | **3 898 206** |
| SHA-256 | **`710a468cd6ffcb74b0d8fdb0ea0fa01706bda97c5a356efd0c825b8f4a085906`** |
| MD5 (controllo di trasferimento) | `2ffdd68730cbb74caa842128b7c9da73` |
| commit di build | `4e59a52` |
| id Drive | `1vm93D4hy1wi1b4OvIpsXfJsxwGZkX07q` |
| `.sha256` | id `1dBD8G98LAopbK-UzuAaL_ORA878XF9Xk` (113 B) |

**Build superate nella stessa cartella — NON installare:**

| file | byte | SHA-256 | id |
|---|---|---|---|
| `SUPERATO_fd47b20_KORA_3.7.5.3_aggiornamento_macOS_Intel_rc4.zip` | 3 898 008 | `bd7d3c141c33b43d5c94ae8dee32c55ca25b86fb15c652a29f2863edf0893d8c` | `1r00ilchtfssdQHD8BLXTuo2mf5rBJrfF` |
| `SUPERATO_fd47b20_KORA_3.7.5.3_aggiornamento_macOS_Intel_rc4.zip.sha256` | 113 | — | `1Gs2Xfa77axb0Qza0eMVzkwGFATXvQf0S` |

Perché è stata superata: conteneva un'aspettativa di prova poi aggiornata (una prova della RC3
verificava l'ordine di ricerca fra 3753 e 3752, cioè un ripiego che la RC4 elimina). Il contenuto
dell'installer non è cambiato tra le due build.

Resta nella cartella anche il pacchetto **RC3** (`8971a30d…`, id `1fdZWqCYwfr7W1LDaN8NSN3BKfUN01TU8`):
è la base della RC4, non va installato.

## Documenti RC4

| file | contenuto | id Drive | byte |
|---|---|---|---|
| `LEGGIMI_RC4.txt` | che cos'è, cifre, difetto corretto, che cosa cambia e che cosa no, prove, limiti | `1aBy5YavzyX8uVCH_m2MgM-UH8ZrXWXk8` | 3 252 |
| `01_ADDENDUM_TECNICO_RC4.md` | il difetto e le sette correzioni (C1–C7), la prova che ha cambiato aspettativa, ciò che non cambia, prove, limiti | `1y2gLm1_dUwS3m1Ci16-SwQqtAex6exH2` | 10 524 |
| `02_MATRICE_PRE_POST_RC4.md` | matrice PRE/POST: percorso · versione · SHA-256 per ogni ruolo; confronto con la RC3; FAIL/WARN spiegati; codici di uscita | `19LO3hDp1EYzLeHspgXfw9G9bK7Hw9gRv` | 8 232 |
| `03_PROCEDURA_COLLAUDO_MAC_RC4.md` | procedura aggiornata per il collaudo Mac Intel sulla copia RC2 isolata | `1umoNd8ZlwsGe3N5ouzJqyR1M9b0V9Ub3` | 7 490 |
| `04_EVIDENZE_RC4.md` | indice delle evidenze, prove riproducibili, confronto dell'intera suite, cifre del pacchetto | `1nCnCqtJTmBaPNdJz4VI086uW2yl2tJ-0` | 5 950 |
| `01_pytest_rc4_rc3.xml` | JUnit delle 22 prove (6 RC4 + 16 RC3) | `1uY0oz4EyKkB_ZkSGVAdp_kRuu0GMJT4T` | 3 208 |
| `LINK_DRIVE_RC4.md` | questo file | `1o_BCPRRG0TSQqDJxFSfl6EEByrn_z3vM` | 3 174 |

Commit e diff integrali, tabella degli strumenti eseguiti (verifica e applicazione), esiti, rapporti,
log delle due esecuzioni, A/B della regola tipografica e confronto dell'intera suite sono nel
repository, in `master_roadmap_v2/fase0ter_moduloA/rc4/evidenze/`.

## Come si verifica il trasferimento

```bash
shasum -a 256 KORA_3.7.5.3_aggiornamento_macOS_Intel_rc4.zip
# 710a468cd6ffcb74b0d8fdb0ea0fa01706bda97c5a356efd0c825b8f4a085906
```

Un'impronta diversa = download da rifare. Il collaudo su Mac Intel resta da eseguire e il suo esito
è del Product Owner: qui non si dichiara alcun superamento.
