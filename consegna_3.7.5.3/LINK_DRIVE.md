# Materiali depositati — KORA Studio 3.7.5.3 (Fase 0-ter + Modulo A)

Cartella Drive: `1eFLI_WOkdm7lKhW2llsBxxPKZ_G_i6E2`
<https://drive.google.com/drive/folders/1eFLI_WOkdm7lKhW2llsBxxPKZ_G_i6E2>

Data: 20 dicembre 2026 · base `a68ac49` (Fase 0-bis) · commit del motore `bf808cd`

## Da scaricare per aggiornare il Mac

| File | ID Drive | Cos'è |
|---|---|---|
| `KORA_3.7.5.3_aggiornamento_macOS_Intel.zip` | `1MZ_5WvELeTYU130E9Bas2EOGp_RqHYUs` | pacchetto (3 788 531 byte, 1117 voci) — SHA-256 `e2b1d9e539b1688555670b6909967ccdb402bb92c052525fbcdf54c147ed98c9` |
| `KORA_3.7.5.3_aggiornamento_macOS_Intel.zip.sha256` | `1p4YckxYPgFJ6v16ETQ5R-MEA49HWARQh` | la stessa impronta, in forma verificabile (`shasum -a 256 -c`) |
| `aggiorna_kora_3.7.5.3.sh` | `14vz05esQGNufaooPJzYNnb8mU20F5T7s` | lo script da solo, identico a quello dentro lo zip (`bash -n` valido, **mai eseguito end-to-end**) |

Dentro lo zip (prefisso `KORA_3.7.5.3_aggiornamento_macOS_Intel/`): `app/` con il
codice da mettere al posto del vecchio (interfaccia **già compilata** in
`app/frontend/out`, test `app/tests/kora_studio`, strumenti di collaudo),
`collaudo/` con gli strumenti 3752 (storici) e 3753 (`diagnosi_progetti_tipografia.py`,
`confronta_rapporti.py`, `aggiorna_manifest.py`) più le fixture, `documenti/` con i
sette documenti qui sotto, `VERSIONE` = 3.7.5.3, `SHA256SUMS` (1014 righe) e
`MANIFEST_SHA256.md` (1015 righe, verificate con la stessa regex con cui sono state
scritte).

## Lettura

| File | ID Drive | Cos'è |
|---|---|---|
| `00_LEGGIMI.md` | `1oQJSM64Yixv0h9FrI__Ff9_2AeHKBYLX` | che cosa contiene la consegna, che cosa **non** è stato fatto, come si verifica |
| `01_RAPPORTO_FASE_0_TER.md` | `1G03Tew0FjNPcJyMYHagAEb-zsfj0d3Z9` | Checkpoint 1: resolver unico, protezione dell'asset, contratti del core nel render |
| `02_RAPPORTO_MODULO_A.md` | `1X7vAlyC9PZW1h8sRWtZ5fNbDl9FhlQmq` | Checkpoint 2: A.1–A.8 e le correzioni di manutenzione, voce per voce |
| `03_MATRICE_REQUISITI_COLLAUDI.md` | `1LIZa6kaQZBfdu8nog_VXVi046rzYsDN9` | requisito → test → esito (nessun SKIP/ERROR contato come PASS) |
| `04_CONFRONTO_PER_IDENTITA.md` | `1Y7hl3zrws7mER6pGhFat2yKSmlWYU2IB` | PRE `a68ac49` vs HEAD: 2962 test comuni, 0 peggiorati, 60 nuovi, 0 spariti |
| `05_ANOMALIE_RESIDUE.md` | `1n65-2OhA2ssPbfxev2HhUKhcg-v4xEiq` | R1–R8, limiti dichiarati, residui d'ambiente |
| `06_ADDENDUM_E_PROCEDURE.md` | `1Yk0KPJpxavkiMjiBc1yEWOxIEgi03Hge` | addendum alle consegne precedenti, procedura su copia isolata, rollback |
| `MANIFEST_SHA256.md` | `1UH1-JVHYAlZ3mav0NEbReJcaLT_vmI8n` | impronte dei documenti depositati (9 righe, verificate) |

## Evidenze

| File | ID Drive | Contenuto |
|---|---|---|
| `pre_a68ac49.xml` | `1xiwWlBEY2iOmDU3bK3BNE3zTgniUk8fM` | JUnit della suite sull'albero PRE: 2962 test · 2493 PASS · 227 FAIL · 52 ERROR · 190 SKIP |
| `head_3.7.5.3.xml` | `1WtFgGM-fBa7BkBWX_7k9-vbshh1h7xbj` | JUnit della suite sulla 3.7.5.3: 3022 test · 2554 PASS · 226 FAIL · 52 ERROR · 190 SKIP |

I FAIL/ERROR residui sono gli stessi test nei due alberi (colonna «peggiorati» a **0** in
`04`): `ffmpeg` assente nella sandbox, fixture non disponibili, errori di raccolta
preesistenti in `tests/contracts`, `tests/qa`, `tests/tools`.

## Nota di stato

La release è **candidata**: nessuna installazione sul Mac, nessun `git switch`, nessuna
chiamata TTS, asset istituzionale non toccato (SHA-256 `d7d6ebae…52b2`). Il passo
successivo è la validazione indipendente di ChatGPT e, solo dopo, l'autorizzazione del PO
per il collaudo sulla copia isolata del Mac (`06_ADDENDUM_E_PROCEDURE.md` §3).
