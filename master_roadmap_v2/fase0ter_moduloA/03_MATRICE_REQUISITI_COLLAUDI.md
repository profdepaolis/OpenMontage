# 03 — MATRICE REQUISITI / COLLAUDI

Legenda: **PASS** = prova eseguita e superata in questa sandbox · **PASS (PRE-FAIL)** = il
test fallisce su `a68ac49` e passa su HEAD (è la prova che il difetto era reale) ·
**AMBIENTE** = non eseguibile qui (`ffmpeg` assente), identico prima e dopo.

Comando delle prove di accettazione:

```
.venv/bin/python -m pytest tests/kora_studio/test_fase0_*.py \
    tests/kora_studio/test_fase0bis_v*.py tests/kora_studio/test_fase0ter_v*.py \
    tests/kora_studio/test_moduloA_v*.py -q -p no:cacheprovider
```

---

## CHECKPOINT 1 — Fase 0-ter

| # | Requisito del mandato | Prova | Esito |
|---|---|---|---|
| 1 | Tutti i consumatori operativi collegati al resolver canonico (Mixer) | `test_fase0ter_v11::test_i_consumatori_usano_il_resolver_canonico[mixer]`, `test_il_mixer_passa_al_resolver_la_decisione_non_solo_il_config` | PASS (PRE-FAIL) |
| 2 | … Director | `…[director]`, `test_il_director_passa_al_resolver_la_decisione` | PASS (PRE-FAIL) |
| 3 | … piano di composizione / anteprima (piano audio del progetto) | `test_fase0ter_v11` (mixer `_piano_progetto` è lo stesso percorso del pannello), `test_fase0ter_v14::test_la_firma_entra_nell_impronta_dell_audio` | PASS (PRE-FAIL) |
| 4 | … render | `test_fase0ter_v14::test_il_render_registra_i_contratti_e_il_manifest_canonico`, `test_fase0ter_v11::test_i_consumatori_usano_il_resolver_canonico[production_json]` | PASS (PRE-FAIL) |
| 5 | … QC | `tests/kora_studio/test_v370_preflight_qc.py`, `test_v371_contrast_signature.py` (leggono il dict del render) | AMBIENTE / PASS |
| 6 | … manifest | `test_fase0ter_v14::test_il_manifest_di_export_congela_tre_revisioni` | PASS (PRE-FAIL) |
| 7 | Eliminazione delle risoluzioni parallele | `test_fase0ter_v11::test_nessun_consumatore_risolve_da_solo[*]`, `test_la_facciata_storica_delega_e_lo_dichiara` | PASS (PRE-FAIL) |
| 8 | Eliminazione dei fallback silenziosi | `test_il_mixer_dichiara_un_resolver_rotto_invece_di_tacere` | PASS (PRE-FAIL) |
| 9 | Nessun secondo verdetto sull'hash | `test_i_consumatori_non_chiamano_la_verifica_di_integrita_per_conto_proprio` | PASS (PRE-FAIL) |
| 10 | Protezione integrale dell'asset istituzionale | `test_fase0ter_v12::test_l_istituzionale_integro_si_monta_senza_riscriverlo`, `test_l_istituzionale_alterato_non_si_monta`, `test_fase0ter_v13::test_la_firma_di_libreria_del_collaudo_non_si_promuove_a_istituzionale` | PASS |
| 11 | Firma senza hash non montabile | `test_fase0ter_v12::test_una_firma_di_libreria_senza_hash_non_si_monta` | PASS |
| 12 | Zero sintesi nella risoluzione | `test_fase0ter_v12::test_la_risoluzione_non_sintetizza_mai` | PASS |
| 13 | Compatibilità con i progetti esistenti (istituzionale scelto, libreria senza voce) | `tests/kora_studio/test_v3743_pipeline.py::test_firma_montata_anche_senza_voce`, `test_v3752_firma.py` (13 collaudi) | PASS |
| 14 | Strumento Teaser su firma di libreria, senza sovrascrivere l'istituzionale | `test_fase0ter_v13::test_lo_strumento_non_usa_piu_carica_esterno`, `test_il_collaudo_monta_la_firma_di_libreria_e_lascia_l_istituzionale` | PASS (PRE-FAIL) |
| 15 | Contratti tipografici nei percorsi operativi | `test_fase0ter_v14::test_il_ponte_produce_timeline_elementi_e_impronte`, `test_un_testo_illeggibile_si_dichiara_e_non_sparisce`, `test_identificativi_duplicati_sono_dichiarati` | PASS (PRE-FAIL) |
| 16 | Contratti temporali (timeline) nei percorsi operativi | `test_la_timeline_canonica_racconta_la_durata_del_progetto`, `test_la_firma_montata_finisce_nella_timeline_canonica` | PASS (PRE-FAIL) |
| 17 | Impronte nei percorsi operativi | `test_cambiare_un_testo_cambia_solo_il_nodo_testi`, `test_la_firma_entra_nell_impronta_dell_audio`, `test_l_impronta_del_render_dipende_dall_asset_della_firma` | PASS (PRE-FAIL) |
| 18 | V01–V10 rieseguite senza regressioni | `test_fase0bis_v01.py`…`v10.py` (71 test) | PASS |
| 19 | Collaudi differenziali | `04_CONFRONTO_PER_IDENTITA.md` (PRE `a68ac49` vs HEAD, per identità): 2962 test comuni, **0 peggiorati**, 60 nuovi tutti PASS, 0 spariti; XML in `evidenze/` | PASS |

---

## CHECKPOINT 2 — Modulo A

| # | Requisito | Prova | Esito |
|---|---|---|---|
| A.1 | diagnosi «prima» con il codice del pacchetto nuovo, che dichiara sé stessa | `test_moduloA_v21::test_la_diagnosi_dichiara_lo_strumento_e_la_regola`, `test_moduloA_v22::test_la_diagnosi_prima_usa_il_codice_del_pacchetto_nuovo` | PASS |
| A.2 | confronto esplicito per campo, con i non confrontabili dichiarati | `test_moduloA_v21::test_il_confronto_dichiara_i_campi_non_confrontabili`, `test_moduloA_v22::test_il_confronto_e_per_campo_non_booleano` | PASS |
| A.3 | `da_reimportare` solo se `testi_senza_stile > 0` | `test_moduloA_v21::test_la_diagnosi_dichiara_lo_strumento_e_la_regola`, `test_moduloA_v22::test_il_riepilogo_usa_il_verdetto_della_regola` | PASS |
| A.4 | tre revisioni distinte + stato `fresco/obsoleto`, visibili | `test_moduloA_v21::test_le_tre_revisioni_dell_export_sono_separate`, `test_senza_export_il_blocco_dichiara_di_non_sapere`, `test_fase0ter_v14::test_lo_stato_del_manifest_dice_fresco_o_obsoleto` | PASS |
| A.5 | `/api/health` espone l'interprete | `test_moduloA_v21::test_api_health_dichiara_l_interprete` | PASS |
| A.6 | «dichiarato · effettivo · causa: sorgente», nessun ricampionamento | `test_moduloA_v21::test_coerenza_velocita_dichiara_la_differenza_e_la_causa`, `test_lo_stato_della_firma_pubblica_la_coerenza_dell_asset` | PASS |
| A.7 | pulsante della firma attivo sull'eredità, con motivo | `test_moduloA_v22::test_i_sorgenti_dichiarano_le_correzioni`, `test_il_bundle_e_ricompilato_con_le_correzioni` | PASS |
| A.8 | manifest scritto e verificato con la stessa regex, conteggio bloccante | `test_moduloA_v21::test_il_manifest_rifiuta_un_conteggio_inatteso`, `test_il_manifest_si_verifica_con_la_stessa_regola`, `test_moduloA_v22::test_nessun_manifest_con_il_filtro_sbagliato` | PASS |
| M1 | revisioni da salvataggi senza modifiche eliminate | `test_moduloA_v20.py` (6 test) | PASS |
| M2 | il salvataggio dichiara cosa ha prodotto | `test_moduloA_v20::test_il_salvataggio_del_mixer_riporta_la_revisione`, `test_il_salvataggio_ripetuto_del_mixer_non_duplica_la_revisione` | PASS |
| M3 | interfaccia ricompilata e verificata sorgente↔bundle | `test_moduloA_v22::test_il_bundle_e_ricompilato_con_le_correzioni` | PASS |
| M4 | versione del prodotto unica e coerente | `test_moduloA_v22::test_la_versione_del_prodotto_e_3_7_5_3_ovunque`, `test_v375_consolidamento.py::test_la_versione_e_una_sola_in_tutto_il_progetto` | PASS |
| M5 | installer 3.7.5.3 sintatticamente valido e coerente | `test_moduloA_v22::test_lo_script_di_aggiornamento_e_sintatticamente_valido`, `test_lo_script_dichiara_la_versione_e_il_pacchetto` | PASS |

---

## Vincoli non negoziabili

| Vincolo | Come è rispettato | Prova |
|---|---|---|
| Nessuna rigenerazione/sostituzione della firma istituzionale | la risoluzione è in sola lettura; l'id è riservato; `carica_esterno` non sostituisce l'ufficiale | `test_fase0ter_v12`, `test_fase0ter_v13` |
| Nessuna chiamata Cartesia/TTS | `chiamate_api: 0` sempre; i collaudi girano con `env -u CARTESIA_API_KEY` | `test_fase0ter_v12::test_la_risoluzione_non_sintetizza_mai`, `aggiorna_kora_3.7.5.3.sh` |
| Nessuna installazione sul Mac operativo | il lavoro produce un pacchetto **candidato** e una procedura su copia isolata | `06_ADDENDUM_E_PROCEDURE.md` |
| Nessun `git switch`, nessun `rm -rf` sull'installazione | nessun comando di quel tipo eseguito; il rollback sposta, non elimina | `06` §3 |
| Moduli B/C/D non avviati, HyperFrames non installato | nessuna modifica, nessuna dipendenza | `git diff --stat` nei documenti di consegna |
| Nessuna nuova dipendenza di prodotto | le librerie installate nella sandbox sono già in `requirements.txt` | `05_ANOMALIE_RESIDUE.md` §3 |
| Non contare SKIP/ERROR come PASS | il confronto è per identità dei test, non per conteggio | `04_CONFRONTO_PER_IDENTITA.md` |
| Confronti solo per identità | nodi dei test confrontati uno per uno (PRE vs HEAD) | `04` |
