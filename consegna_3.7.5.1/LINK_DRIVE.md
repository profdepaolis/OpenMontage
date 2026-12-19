# 3.7.5.1 — dove sono i documenti

Cartella Drive: `1UGouN_MqZrrIvlEj_SBnqnUu9PHjHe76` (la stessa delle consegne
precedenti). Tutti i documenti sono depositati come **file** (`.md`, nessuna
conversione in Google Doc).

## Il pacchetto di aggiornamento (da scaricare)

| file | id Drive | byte | sha256 |
| --- | --- | --- | --- |
| `KORA_3.7.5.1_aggiornamento_macOS_Intel.zip` | `1eS9tJ8jzejyFO8hWCXTD-bE_DZz3Bddp` | 3556103 | `35ddfe393e633a5d027dacefb14bb8f718672277d07a42752dd43c2e8f83de18` |
| `KORA_3.7.5.1_aggiornamento_macOS_Intel.zip.sha256` | `1UF3vjbhWj0uhdBBfasVmwmHJY44OthoD` | 109 | — |
| `aggiorna_kora_3.7.5.1.sh` (installer, da solo) | `1V1yWXqg2lWVJDZGd_qojGEupFXi6WwsB` | 61699 | — |

## Documenti

| documento | id Drive |
| --- | --- |
| 00 LEGGIMI | `1FByc680irfOpRS3Ftpnn_9N_N6n9DS6o` |
| 01 esito | `1dvzrEBU66hCYmN9_V0jQhICFxgoWF4dn` |
| 02 importazione e precedenze | `1HK5THqn_jfgWGjlRnh9f4A0L9kYfsx8M` |
| 03 contrasto e trasparenza | `1kRRqfNqE5By1ELCZAyEmTCBrcSJskz7h` |
| 04 collaudo, 32 prove | `1L_5u2hBvm-sSY1PBmEP10fLjPsTRmPBd` |
| 05 evidenze e misure | `1q7hzylhGK-uNjSP45eSYkD_ZhsGY2jO_` |
| 06 suite e limiti | `1BhZjgKAbzGzyyHv2zwLnGx1HWOeRzVvZ` |
| 07 scheda per ChatGPT | `1WHvzTtUEJUIMVio_rrNAlzsBUEfHA8eo` |
| 08 collaudo sul Mac (prima checklist) | `1a3CsAuJuEwTL0mXO7ABmrSIMSbJDi0dE` |
| **09 pacchetto di aggiornamento** | `1NoL0aYFk5lXK1nlg_dV8I3-3JShIWXQ3` |
| **10 protocollo del collaudo reale** | `1RMQ_G5T65iXTUkJAtw28QE4xm4dZWbHv` |
| **11 Teaser 02 e progetti esistenti** | `1ljpd6N41HbAhtoMt-zVeIA87c-8hoyXH` |
| **SPEC_JSON_3.7.5.1 — specifica autonoma** | `1bSlPlrNpYpEivdU8ZLQHeBpgcxCXw89m` |
| specifica ChatGPT v2 aggiornata (§5.2) | `19uX5reTdajF1BELRmP--p_1eQiwipr3K` |
| MANIFEST SHA-256 della consegna | aggiornato a ogni consegna |

Nel repository, la stessa cartella è `consegna_3.7.5.1/`, con `evidenze/`
completa (JSON del collaudo, log delle due suite, `diff` degli elenchi di test
falliti, PNG) e `evidenze/pacchetto/` con la prova completa dell'aggiornamento
su installazione finta.

## Comandi di verifica dell'archivio

```bash
shasum -a 256 KORA_3.7.5.1_aggiornamento_macOS_Intel.zip
wc -c < KORA_3.7.5.1_aggiornamento_macOS_Intel.zip
unzip -tq KORA_3.7.5.1_aggiornamento_macOS_Intel.zip | tail -1
unzip -q KORA_3.7.5.1_aggiornamento_macOS_Intel.zip
cd KORA_3.7.5.1_aggiornamento_macOS_Intel && shasum -a 256 -c SHA256SUMS | grep -v ': OK$'
```

Il codice di questa versione è sul ramo `arena/36db4987-openmontage`; il commit
di riferimento è indicato in fondo a `MANIFEST_SHA256.md`.
