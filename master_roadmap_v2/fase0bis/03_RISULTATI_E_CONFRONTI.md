# FASE 0-bis — Risultati e confronti

**Documento**: 03 di 07 · **Data**: 20 dicembre 2026
**Regola**: ogni numero qui riportato viene da un JUnit XML conservato in `evidenze/`.
Nessun conteggio è stimato; nessun SKIP o ERROR è contato come PASS.

---

## 1. I quattro XML della consegna

| File | Cosa contiene | Eseguito su |
|---|---|---|
| `evidenze/junit_pre_accettazione.xml` | i 71 collaudi V01–V10 | **Fase 0 consegnata** (`19e57fc`) → 51 FAIL, 20 PASS |
| `evidenze/junit_head_accettazione.xml` | 71 collaudi V01–V10 + 94 collaudi Fase 0 | HEAD Fase 0-bis → **165 PASS** |
| `evidenze/junit_pre_suite.xml` | suite completa | Fase 0 consegnata → 3 109 PASS / 166 FAIL / 20 ERROR / 195 SKIP |
| `evidenze/junit_head_suite.xml` | suite completa | Fase 0-bis → 3 181 PASS / 165 FAIL / 20 ERROR / 195 SKIP |

Il confronto leggibile è in `evidenze/confronto_per_identita.md`, generato dai due XML della
suite completa.

---

## 2. Confronto dei contratti (quello che conta)

| | Collaudi | PASS | FAIL | ERROR | SKIP |
|---|---|---|---|---|---|
| Fase 0 consegnata, collaudi dei contratti | 94 | 94 | 0 | 0 | 0 |
| Fase 0-bis, collaudi dei contratti | **165** | **165** | 0 | 0 | 0 |

I 94 collaudi della Fase 0 sono eseguiti **senza modifiche**, tranne uno
(`test_conflitto_piatto_annidato_viene_dichiarato`), allineato alla SPEC e dichiarato nel
documento 01 §4. Su PRE, il test nella **nuova** versione fallisce:

```
E  AssertionError: assert 'annidato' == 'piatto'
tests/kora_studio/test_fase0_elemento_testo.py:94
```

Questo è il punto: la Fase 0 aveva codificato nel test un'aspettativa contraria alla
specifica che il mandato cita. La Fase 0-bis non «aggiusta il test per far passare il
codice»: riporta il test alla specifica, e lo dichiara.

---

## 3. Confronto della suite completa, per identità

| | Collaudi | PASS | FAIL | ERROR | SKIP |
|---|---|---|---|---|---|
| Fase 0 (`19e57fc`) | 3 490 | 3 109 | 166 | 20 | 195 |
| Fase 0-bis (HEAD) | 3 561 | 3 181 | 165 | 20 | 195 |

* collaudi **comuni**: 3 490 · **nuovi**: 71 (tutti PASS) · **spariti**: 0
* collaudi **peggiorati**: **0**
* collaudi «migliorati»: 1 — `test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare`.
  Eseguito in isolamento passa su **entrambe** le versioni: è un esito dipendente
  dall'ordine, non un effetto della Fase 0-bis. **Non è conteggiato come miglioramento.**
* FAIL ed ERROR residui: identici per composizione a quelli misurati nella Fase 0 e dovuti
  all'ambiente di questo sandbox (assenza di `node`, FFmpeg incompleto, fixture
  `mare policoro.mp4`, `fc-list`, più 7 errori di raccolta preesistenti).

---

## 4. Confronto dei 71 collaudi di accettazione

| Voce | Collaudi | Discriminanti (FAIL su PRE) | Guardie (PASS su PRE) |
|---|---|---|---|
| V01 | 6 | 5 | 1 |
| V02 | 6 | 6 | 0 |
| V03 | 5 | 5 | 0 |
| V04 | 5 | 5 | 0 |
| V05 | 5 | 4 | 1 |
| V06 | 6 | 5 | 1 |
| V07 | 9 | 4 | 5 |
| V08 | 9 | 6 | 3 |
| V09 | 10 | 4 | 6 |
| V10 | 10 | 7 | 3 |
| **Totale** | **71** | **51** | **20** |

Le guardie non sono presentate come prove del difetto: sono invarianti che la Fase 0
rispettava già e che restano protette da qui in avanti. Il dettaglio per voce è nel
documento 02.

---

## 5. Cosa i numeri **non** dicono

* Non dicono che la Fase 0-bis sia «il sistema chiuso»: i consumatori backend non sono
  ricablabi (R1, documento 04).
* Non dicono che il Mac del PO sia stato verificato: qui non c'è l'asset reale né la sua
  installazione. Il piano di verifica in sola lettura è nel documento 05.
* Non dicono che i FAIL d'ambiente siano stati risolti: sono gli stessi di prima, e vanno
  risolti sull'installazione vera, non in questo sandbox.
