# CARTELLA 07 — DOCUMENTAZIONE

## Contenuto

| File | Cosa contiene |
|---|---|
| `KORA_3.7.2_CHANGELOG.md` | Cosa è cambiato in 3.7.2, compresi i **9 difetti trovati misurando** |
| `KORA_3.7.2_CAUSE_ACCERTATE.md` | Per ogni difetto: causa accertata, prova, correzione |
| `KORA_3.7.1_CHANGELOG.md` | Il ciclo precedente (contrasto + firma sonora) |
| `SPEC_REEL_KORA.md` | Specifica del protocollo `kora-reel` |
| `KORA-Studio-ChatGPT-Reel-Spec-v2.md` | Specifica in formato v2 |
| `LIMITI_PROTOCOLLO_kora-reel-2.json` | Limiti estratti **dal codice**, non trascritti a mano |
| `ESEMPI_JSON/` | 3 esempi reali di progetto (vedi sotto) |

## Gli esempi JSON

Sono file **reali**, non costruiti per l'esempio:

- `KORA_Teaser_372_Il_Vento.json` — il progetto del teaser 3.7.2 (protocollo `kora-reel/2`, 7 scene,
  7 testi con ruolo, firma dichiarata assente).
- `KORA_Teaser_01_Il_Vento_v2_FINAL.json` — il progetto definitivo 3.7.1 (verificato: 0 problemi).
- `KORA_Teaser_01_Il_Vento_v2_FINAL_25s.json` — variante 25 s dello stesso progetto (verificata: 0 problemi).

Mancano i due esempi con **sottotitoli** e **senza musica**, e non esiste ancora un **JSON Schema
formale**: il capitolo 11 della matrice è **PARTIAL** e i due esempi non sono stati inventati.

## Cosa manca e perché

| Assente | Motivo | Conseguenza |
|---|---|---|
| Guida utente del pannello | non scritta nel ciclo | cap. 11 PARTIAL; c'è solo la descrizione tecnica in `06_INTERFACCIA` |
| JSON Schema formale | non prodotto | la validazione resta nei test |
| Tutorial passo-passo | non prodotto | — |

## Da dove vengono le specifiche

`SPEC_REEL_KORA.md` e la spec v2 sono documenti **preesistenti** del repository, non riscritti in questo
ciclo. `LIMITI_PROTOCOLLO_kora-reel-2.json` è generato interrogando il codice reale: se il codice cambia,
il file va rigenerato.
