# RC5.2 · Matrice requisito → correzione → prova → esito

I requisiti sono quelli del mandato RC5.2, che conserva integralmente RC5 e l'addendum RC5.1. Per ogni riga: cosa il mandato pretende, cosa è stato fatto, quale prova lo dimostra, e **dove siamo** — sapendo che il collaudo reale su Mac Intel non è stato eseguito in questa sede.

## A · Requisiti di accettazione del render

| requisito | correzione in RC5.2 | prova | esito |
|---|---|---|---|
| 7 scene originali | nessuna modifica alla timeline; l'analisi legge le scene dallo storyboard in archivio e le dichiara | `test_frame_mancanti_attribuiti_al_render` (7 scene · 623 fotogrammi) | **NOT_TESTED** sul render reale |
| 625 fotogrammi decodificabili | `analisi_stadi_3753.py` misura l'MP4 con PyAV e confronta con `sum(duration_frames)` | `test_frame_mancanti…` (298/623 → FAIL nominato) | **NOT_TESTED** |
| 25 fps | confronto fps MP4 vs fps progetto; scarto > 0,01 = FAIL | idem | **NOT_TESTED** |
| video e audio 25 s con criteri di misura espliciti | durata video da PTS+durata dei pacchetti; durata audio dal flusso; tolleranze 0,10 s e 0,15 s dichiarate nel rapporto | idem | **NOT_TESTED** |
| 1080×1920 | larghezza/altezza lette dal flusso video | idem | **NOT_TESTED** |
| cinque testi originali con stile e timing | conteggio sul campo letto dal renderer, con i campi usati elencati | `test_cinque_testi_originali_conservati` | **NOT_TESTED** (stile/timing sul render) |
| logo e payoff originali | nessuna modifica; payoff cercato nelle preferenze, coda del mix misurata | `test_rc52_firma_diagnostica` (coda) | **NOT_TESTED** |
| firma udibile | asset (SHA-256 + durata), collocazione (manifest), ρ e SNR nella finestra allineata | 6 prove firma | **NOT_TESTED** sul mix reale |
| musica e sound design coerenti | durata audio confrontata con la timeline | `test_rc52_analisi_stadi` | **NOT_TESTED** |
| QC effettivo conforme | numero di voci, progetto di provenienza, fonte dichiarata | `test_rc52_analisi_stadi` | **NOT_TESTED** |
| manifest eseguibili / render / export | ricerca multi-posizione con provenienza dichiarata | `test_rc52_analisi_stadi` | **NOT_TESTED** |
| revisioni tracciabili | lettura di `project_versions` con ultima revisione | `test_rc52_analisi_stadi` | **NOT_TESTED** |
| zero chiamate esterne | l'ambiente delle macrofasi azzera le chiavi e chiude i proxy; nessuno strumento nuovo chiama la rete | `test_credenziali_*`, `test_sessione` | **verificato negli strumenti**; sul Mac da confermare con il blocco rete |
| zero credenziali reali nell'ambiente | `--escludi-credenziali` con backup e solo nomi | `test_credenziali_nominate_mai_mostrate` | **corretto** |

## B · Requisiti di metodo

| requisito | correzione | prova | esito |
|---|---|---|---|
| niente padding, congelamento o duplicazione fotogrammi | nessuno strumento nuovo scrive nel video: l'analisi apre i file in sola lettura; le prove costruiscono video **di prova** in cartelle temporanee | revisione del codice + `analisi_stadi` sola lettura | **rispettato** |
| timeline non modificata | nessun intervento su storyboard, scene o preferenze del progetto analizzato | idem | **rispettato** |
| risorse protette intatte | nessuna scrittura su asset, firma o progetti protetti; la diagnostica firma legge soltanto | `test_rc52_firma_diagnostica` (asset mai riscritto) | **rispettato** |
| un comando per macrofase, Bash 3.2 | 7 macrofasi; `verifica_bash32` su 24 script | `test_rc52_macrofasi` (4), `test_rc52_bash32` (3) | **verificato** |
| nessuna installazione di dipendenze durante il collaudo | nessuno strumento installa nulla; le prove usano `av`, `jsonschema`, `pytest` già previsti | revisione + requisiti del progetto | **rispettato** |
| WARN/SKIP/NOT_TESTED non sono PASS | ogni strumento ha un codice di uscita distinto; NOT_TESTED esce 2 e non conta come PASS | `test_progetto_assente_non_diventa_pass`, `test_macrofase_7_senza_progetto_dichiara_not_tested` | **verificato** |
| evidenze conservate anche in caso di FAIL | l'analisi scrive il rapporto prima di uscire, qualunque sia l'esito | `_scrivi` chiamato su ogni ramo | **verificato** |
| regressioni per identità di test | `confronta_junit.py` confronta per nome del test, non per totale | RC5: baseline `c774661` 3758/195/24/4, RC5 3798/195/20/4, comuni 3981, peggiorati 0 | **metodo confermato** |
| niente fixture fabbricate | nessuna fixture nuova per Teaser 01/02 | assenza dichiarata nel registro (06) | **rispettato** |

## C · Copertura delle prove aggiunte

| file di prova | prove | cosa dimostra |
|---|---|---|
| `tests/kora_studio/test_rc52_bash32.py` | 3 | il controllo trova il difetto reale, rifiuta Bash 4, e **tutti** gli script del pacchetto sono puliti |
| `tests/kora_studio/test_rc52_analisi_stadi.py` | 6 | 298/623 attribuiti, cache incompleta visibile, conteggio testi smentito, cinque testi conservati, riferimenti assoluti, progetto assente ≠ PASS |
| `tests/kora_studio/test_rc52_firma_diagnostica.py` | 6 | asset non istituzionale, firma udibile, firma assente, diagnostica incompleta, riferimenti assoluti, asset mancante ≠ PASS |
| `tests/kora_studio/test_rc52_rilocalizza.py` | 6 | metadati e database trovati, riscrittura verificata, backup conservati, credenziali solo per nome, chiave vuota, origine non assoluta rifiutata |
| `tests/kora_studio/test_rc52_macrofasi.py` | 4 | sette macrofasi elencate, ottava rifiutata, sessione assente ≠ PASS, progetto assente = NOT_TESTED |

**Totale RC5.2: 25 prove.** Con le 23 della RC5.1: 48. Tutte verdi.

## D · Aggiornamento 2026-12-25 — evidenze Mac Intel (diagnostica `grafo_definitivo_20261225-140518`)

| requisito (mandato RC5.2) | esito misurato | prova |
|---|---|---|
| 11 elaborazioni refertate in "Risultati" | **11/11 a 625 fotogrammi** (01_concat…09/10/11_mux) | `evidenze/13_risultati_diagnostica_MAC.json`; `evidenze/12_RAPPORTO_GRAFO_MAC_20261225.log` §8–11 |
| 25 s video e audio; 1080×1920@25; PTS 0–24,96 | misurato su ogni stadio (PyAV) | idem |
| Firma istituzionale udibile | firma udibile; approvazione audiovisiva del PO (video `09_mux_originale.mp4` nel Drive RC5.2) | PO (2026-12-25); PO ha anche confermato testi e musica corretti, nessuna ulteriore osservazione |
| FFmpeg identico allo storico; sorgenti = fb7b710 | «SHA storico corrispondente: True»; 3 sha `match True` | `evidenze/12…log` §4–5 |
| Nessuna regressione delle protezioni | 9 impronte SHA verificate prima e dopo: tutte `OK` | `evidenze/12…log` §1 e §12 |
| Derivati del duplicato analizzati individualmente | 13+10+2+1 = 26 voci classificate; nessuna sostituzione indiscriminata | `11_RAPPORTO_COMPARATIVO_RC5.2.md` §6; `evidenze/14_derivati_invalidati_26.json` |
| Causa radice dimostrata | **NO — documentate le ipotesi residue** (H-A/H-B/H-D) con discriminatori; escluse H1/H3/H4 e il timeout | `11_…` §7–8; `10_…` §16 (addendum) |
| Correzione circoscritta e motivata | proposta `12_PROPOSTA_PACCHETTO_CORRETTIVO_RC5.2.md` (P1–P8), **non applicata**; include test di regressione (4) e nessuna modifica ai filtri | `12_…` |
| Procedura cumulativa di collaudo Mac Intel | `13_PROCEDURA_COLLAUDO_MAC_INTEL_RC5.2.md` (Fasi 0–5; A1–A13; isolamento; decisione; consegna) | `13_…` |
| Procedura di rollback verificabile | `14_ROLLBACK_VERIFICABILE_RC5.2.md` (una volta sola; verifiche obbligatorie con hash attesi; installazione operativa mai toccata) | `14_…` |
| Pacchetto validato e applicato | **NO** — in attesa della validazione tecnica e dell'autorizzazione esplicita del PO | — |
| Commit e push remoto | vedi registro di consegna e `git log` del branch `arena/36db4987-openmontage` | §Consegna |
