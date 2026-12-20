# Materiali dell'addendum correttivo RC — KORA Studio 3.7.5.3

Cartella ufficiale: `1eFLI_WOkdm7lKhW2llsBxxPKZ_G_i6E2`
<https://drive.google.com/drive/folders/1eFLI_WOkdm7lKhW2llsBxxPKZ_G_i6E2>

Data: 20 dicembre 2026 · base `a68ac49` · commit del motore dell'addendum `374123c` · ramo
`arena/36db4987-openmontage`.

**I quattordici file della consegna originale non sono stati toccati**: stessi nomi, stessi ID,
stesse impronte. I documenti `00`–`06` sono immutati, quindi `MANIFEST_SHA256.md` della consegna
(9 impronte verificate) resta valido. Questo addendum **aggiunge** file; dove dice qualcosa di
diverso da `06 §2`, vale `07`.

## Da scaricare per il collaudo sulla copia isolata

| File | ID Drive | Cos'è |
|---|---|---|
| `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc2.zip` | `1m0oFKDzfsHzZrbN3TcdNftodXUpXlvns` | pacchetto correttivo (3 826 298 byte, 1123 voci) — SHA-256 `d12e28ebe64d9bdb76d45e5b1d99e8074633469a7fc77a58ba98c17ae36650ab` |
| `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc2.zip.sha256` | `1_WXIJNn8Uy3lV3XJ7tM62rC8ygu5Y5-t` | la stessa impronta, verificabile con `shasum -a 256 -c` |
| `aggiorna_kora_3.7.5.3_rc2.sh` | `1laONGGmjS1k7aAqIP7q5MSafvql2iSWI` | l'installer corretto da solo (identico a quello dentro l'rc2) |
| `07_ADDENDUM_CORRETTIVO_RC.md` | `1xPjIdJ1DThqsrth-FkILFshlv7l_o09n` | il documento: dieci correzioni, evidenze, integrazione canonica, R8 e proposta P1 |

Lo zip **originale** (`e2b1d9e5…98c9`, ID `1MZ_5WvELeTYU130E9Bas2EOGp_RqHYUs`) resta al suo
posto e resta valido come consegna del 20 dicembre: l'rc2 serve solo a portare le correzioni di
procedura. L'rc2 contiene gli stessi 997 file di codice identici al commit più i due strumenti
nuovi di collaudo e il documento 07.

## Evidenze — sottocartella «Evidenze addendum RC» `1E9lRzzm-ahTvEIBrLlIKc9m02fK2WEOK`

| File | ID Drive | Contenuto |
|---|---|---|
| `MANIFEST_SHA256_ADDENDUM_RC.md` | `1r1POFsH6ho5SWhZQIea4UHMNICYgeR4-` | le 12 impronte dei file dell'addendum, verificate |
| `pre_a68ac49_finale.xml` | `1k0Z2aSoiiUJbIAd4_yttrGOUfODDZz2G` | suite PRE sul codice definitivo: 2962 test · 2494 PASS · 226 FAIL · 52 ERROR · 190 SKIP |
| `head_definitivo_finale.xml` | `1ulG5Alh0gVG_Msg-3v4WHQaX3EFNiNbd` | suite HEAD: 3022 test · 2587 PASS · 194 FAIL · 52 ERROR · 189 SKIP |
| `confronto_finale.md` | `1K7jiBvizIOlhsMUCawJlsoWr72uCb6jS` | confronto per identità: 60 nuovi tutti PASS · 0 spariti · 33 migliorati · 1 peggiorato |
| `isolamento_test_stato.md` | `1q8Pu0aPh8y8-ke3n2xZPa1quZHm5RJKi` | i due scarti spiegati con prove isolate: `tests/tools` identico nei due alberi (52F · 987P · 143S · 1E); il test «peggiorato» passa 10/10 da solo su entrambi |
| `verifica_pacchetto_originale.json` | `1rrRytAVw0yo0awdT3M0AUT1FGajaiIzk` | originale: manifest 1015/1015 · somme 1014/1014 · `app/` 995/995 identici a `bf808cd` |
| `verifica_pacchetto_rc2.json` | `128vCOAWZAqHyG-6lWZrStxFYi8k1dlwR` | rc2: manifest 1020/1020 · somme 1019/1019 · `app/` 997/997 identici a `374123c` |
| `prova_copia_isolata.json` | `10nJmXOLQI4VavWtOb8PIlO0FIlHOXPRT` | 19 controlli · 19 PASS · 0 FAIL |
| `prova_copia_isolata.log` | `1r9iXKHE7KDW79QnJE5t_Upn_f7HSRAkX` | i 19 controlli in ordine |
| `prova_copia_isolata_applica_senza_porta.log` | `1pVt26NSyFTrG6vj_PNaSNCNCpuElwxAT` | applicazione **senza** `--porta` con un processo estraneo su 8020: lo script si ferma, nessun segnale inviato, codice intatto |
| `prova_copia_isolata_applica.log` | `1GqaYtvb0qAtUmcvx5yQEJei5Ov6510iH` | applicazione con `--porta 8021 --no-avvio`: nessuna dipendenza toccata, test arrivati, dati intatti |
| `prova_copia_isolata_rollback.log` | `1EV3RFb2HkyZXT68lGll2F6A6n2arKYRo` | rollback: `VERSIONE` torna a 3.7.5.2, albero del codice identico byte per byte |

## Come si riproduce

```
shasum -a 256 -c KORA_3.7.5.3_aggiornamento_macOS_Intel_rc2.zip.sha256      # OK
unzip -q KORA_3.7.5.3_aggiornamento_macOS_Intel_rc2.zip
cd KORA_3.7.5.3_aggiornamento_macOS_Intel_rc2

# integrità interna e corrispondenza al commit (da un checkout del repository)
python3 collaudo/verifica_pacchetto.py --zip ../KORA_3.7.5.3_aggiornamento_macOS_Intel_rc2.zip

# prova della copia isolata: nessuna installazione reale coinvolta
bash collaudo/prova_copia_isolata_3753.sh --zip ../KORA_3.7.5.3_aggiornamento_macOS_Intel_rc2.zip

# manifest dell'addendum
grep -E '^[0-9a-f]{64}  \./' MANIFEST_SHA256_ADDENDUM_RC.md | shasum -a 256 -c
```

## Nota di stato

Nessun modulo B, C o D è stato avviato; nulla è stato installato sul Mac operativo; nessuna
chiamata TTS o Cartesia; l'asset della firma (`kora_sonic_signature.mp3`, SHA-256
`d7d6ebae…52b2`) non è stato toccato. La procedura corretta è pronta: **si ferma qui**, in attesa
dell'autorizzazione del PO per il collaudo sulla copia isolata del Mac. La proposta P1 su R8
(verifica preventiva della timeline canonica, sola lettura, spenta di default) è **non
implementata**, come richiesto.
