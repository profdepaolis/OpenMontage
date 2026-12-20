# FASE 0-bis — Relazione tecnica

**Documento**: 00 di 07 · **Data**: 20 dicembre 2026
**Per**: ChatGPT (supervisione) e PO
**Commit**: `434fac8`, branch `arena/36db4987-openmontage`, base `19e57fc`, baseline `c84ee02`
**Mandato**: correttivo della validazione indipendente del 20 dicembre 2026, sezioni V01–V10
**Esito**: 10 voci su 10 corrette con collaudo di accettazione; **165 PASS** nei contratti
(94 della Fase 0 + 71 nuovi); **zero regressioni**; **un residuo funzionale aperto** (R1,
ricablaggio dei consumatori) dichiarato e non mascherato.

---

## 1. Cosa chiedeva il mandato e cosa è stato fatto

| Voce | Richiesta | Fatto |
|---|---|---|
| **V01** | l'approvazione non deve sostituire l'ufficiale; nessuna porta alternativa | `approva_variante` è ora adattatore del contratto unico; `carica_esterno` rifiuta sull'istituzionale; endpoint invariato nella forma con `promozione: false` |
| **V02** | precedenza per campo con provenienza | `manuale > piatto > annidato > preset > default`, provenienza per campo |
| **V03** | piatto su annidato, conflitto dichiarato | vince il piatto; conflitto in `origine.conflitti` e in `conflitti` (sempre presente) |
| **V04** | nessuna mutazione dell'ingresso | copie profonde su ogni strato |
| **V05** | ID univoci, un solo livello | deduplica delle copie identiche, `doppioni` per le copie diverse |
| **V06** | `0`/`false` sono valori, stato esplicito, parametri completi | riscritta `normalizza_decisione` |
| **V07** | hash sempre verificato, nessun ripiego, nessun retrofit | `hash_mancante`, `bypass_rifiutato`, `legacy_da_verificare`, `firma_non_disponibile` |
| **V08** | timeline con i parametri effettivi, tracce, 625 frame | firma a `punto_sec`, tracce audio con secondi e frame, `dichiarate`/`conteggi` |
| **V09** | durata e tempi nelle impronte, grafo coerente | `durata_reel_sec`, normalizzazione, hash asset, `verifica_grafo()` |
| **V10** | manifest verificabile | revisioni obbligatorie, SHA dell'export, asset severi, `impronta_snapshot` |

Il dettaglio per voce, con la prova su PRE, è nel documento 02; le modifiche file per file
nel documento 01.

---

## 2. Risultati misurati

| Misura | Valore |
|---|---|
| Collaudi di accettazione nuovi | **71** (V01–V10) |
| Di cui **discriminanti** (falliscono sulla Fase 0 consegnata) | **51** |
| Di cui guardie di regressione (già corretti, restano a protezione) | **20** |
| Collaudi dei contratti a HEAD (Fase 0 + 0-bis) | **165 PASS**, 0 FAIL, 0 ERROR, 0 SKIP |
| Collaudi della Fase 0 originali | 94, **tutti PASS**, 1 solo test modificato (dichiarato) |
| Suite completa, ambiente di questo sandbox | **3 181 PASS / 165 FAIL / 20 ERROR / 195 SKIP** (`/tmp/fase0bis_head.xml`) |
| Suite completa sulla Fase 0 consegnata, stesso ambiente | 3 109 PASS / 166 FAIL / 20 ERROR / 195 SKIP |
| Collaudi peggiorati (confronto per identità) | **0** |
| Collaudi comuni / nuovi / spariti | 3 490 / 71 / 0 |
| Dipendenze nuove | **0** |
| Chiamate TTS / di rete | **0** |
| File di asset, progetti, database toccati | **0** |

---

## 3. Metodo (e perché è verificabile)

1. La Fase 0 consegnata è stata ricostruita **letteralmente** con
   `git archive 19e57fc | tar -x -C /tmp/fase0_pre`.
2. Sono stati scritti i collaudi di accettazione **prima** delle correzioni, e su PRE sono
   stati eseguiti: 51 falliscono. Il JUnit XML di PRE è la prova, non una dichiarazione.
3. Solo dopo sono state applicate le correzioni, una per voce.
4. I collaudi sono stati rieseguiti su HEAD: 71 PASS.
5. La suite completa è stata eseguita due volte (PRE e HEAD) nello stesso ambiente, e il
   confronto è fatto **per identità di collaudo** (`classname::name`), non per conteggio.

---

## 4. Cosa raccomando a ChatGPT e al PO

1. **Accettare le 10 voci come chiuse** (con il test modificato dichiarato al documento 01 §4).
2. **Non considerare chiusa la risoluzione condivisa**: il contratto c'è, i consumatori no
   (R1). Serve un modulo successivo e un collaudo differenziale sui tre Reel.
3. **Decidere su R3** (strumento di collaudo teaser) prima del collaudo sulla copia isolata.
4. **Eseguire il piano Mac** del documento 05: copia isolata, nessuno switch Git, nessun
   comando distruttivo, firma verificata in sola lettura prima e dopo.

Fino a queste decisioni la Fase 0-bis **non** viene presentata come «sistema chiuso»: viene
presentata come ciò che è — il nucleo corretto, con i collegamenti perimetrali dichiarati.
