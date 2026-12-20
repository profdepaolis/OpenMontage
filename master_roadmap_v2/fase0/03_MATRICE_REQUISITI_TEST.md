# FASE 0 — Matrice requisito / collaudo / esito

**Documento**: 03 di 09 · **Versione**: 1.0 · **Data**: 20 dicembre 2026
**Comando di riferimento**: `pytest tests/kora_studio/test_fase0_*.py -q`
**Risultato**: **94 test, 94 PASS, 0 FAIL, 0 ERROR, 0 SKIP**

Ambiente di esecuzione: sandbox Linux, Python 3.11.2, `pytest 9.2.0`, dipendenze di
`requirements.txt` installate. Nessun test tocca dati reali: ogni fixture costruisce un
brand sintetico in `tmp_path` e aggancia `DATA_DIR`/`BRAND_DIR` dei moduli della baseline.

---

## 1. Gli otto collaudi obbligatori del mandato

| # | Collaudo richiesto | Test che lo dimostrano | Esito |
|---|---|---|---|
| 1 | Invalidazione selettiva corretta, **inclusi i dipendenti**; nessuna nuova revisione per operazioni senza modifiche | `test_fase0_impronte::test_cambio_di_un_testo_non_tocca_il_mix`<br>`::test_cambio_audio_propaga_a_mix_render_export`<br>`::test_cambio_video_non_tocca_il_mix_ma_tocca_l_anteprima`<br>`::test_nessuna_revisione_quando_non_cambia_nulla`<br>`::test_revisione_necessaria_quando_cambia_un_testo`<br>`::test_prodotti_da_rifare_in_ordine_canonico`<br>`::test_impronta_progetto_cambia_se_cambia_qualsiasi_nodo`<br>`test_fase0_integrazione::test_un_testo_cambiato_non_rifa_il_mix`<br>`::test_firma_diversa_rifa_solo_audio_e_dipendenti` | **PASS** |
| 2 | Persistenza e **stabilità degli identificativi** | `test_fase0_timeline::test_identificativi_stabili_tra_due_costruzioni`<br>`::test_identificativi_derivati_quando_mancano`<br>`::test_confronta_rileva_identificativi_diversi`<br>`test_fase0_elemento_testo::test_identificativo_mancante_usa_lo_schema_della_baseline`<br>`::test_identificativo_fornito_non_cambia_mai` | **PASS** |
| 3 | Compatibilità con i **contratti JSON legacy** | `test_fase0_elemento_testo::test_elemento_legacy_piatto_viene_letto`<br>`::test_conflitto_piatto_annidato_viene_dichiarato`<br>`::test_chiavi_ignorate_vengono_elencate`<br>`::test_roundtrip_legacy_senza_perdite`<br>`::test_il_formato_legacy_riletto_dalla_baseline`<br>`::test_import_di_una_lista_con_conteggio`<br>`::test_formato_non_riconosciuto_non_esplode`<br>`test_fase0_integrazione::test_progetto_legacy_senza_campi_fase0`<br>`test_fase0_impronte::test_nodi_da_progetto_non_modifica_l_ingresso` | **PASS** |
| 4 | **Assenza di doppio rendering** | `test_fase0_elemento_testo::test_un_solo_disegnatore_per_elemento`<br>`::test_fallback_di_motore_esplicito`<br>`::test_engine_sconosciuto_torna_al_nativo_e_lo_dichiara`<br>`::test_schema_dichiarato_e_completo`<br>`test_fase0_integrazione::test_pipeline_completa` (4 elementi, 0 doppioni) | **PASS** |
| 5 | Risoluzione effettiva delle firme **per ID, versione e hash** | `test_fase0_firma_resolver::test_risolve_una_firma_di_libreria_per_id`<br>`::test_risolve_la_versione_richiesta_di_una_firma`<br>`::test_istituzionale_risolto_quando_l_hash_e_quello_approvato`<br>`::test_non_specificata_usa_lo_snapshot_del_progetto`<br>`::test_legacy_senza_scelta_usa_l_istituzionale_integro`<br>`::test_impronta_della_firma_cambia_con_l_asset`<br>`::test_normalizza_decisione_distingue_mancante_da_spenta` | **PASS** |
| 6 | **Blocco** delle firme mancanti o alterate | `test_fase0_firma_resolver::test_id_scelto_ma_assente_blocca_senza_ripiego`<br>`::test_versione_inesistente_blocca_con_le_disponibili`<br>`::test_asset_alterato_blocca`<br>`::test_firma_non_approvata_blocca`<br>`::test_istituzionale_con_hash_diverso_blocca`<br>`::test_legacy_senza_scelta_e_istituzionale_alterato_blocca`<br>`::test_firma_spenta_non_monta_nulla` | **PASS** |
| 7 | **Immutabilità dell'asset istituzionale** | `test_fase0_firma_resolver::test_asset_istituzionale_non_viene_mai_scritto`<br>`::test_promozione_ad_ufficiale_vietata`<br>`::test_guardia_sull_approvazione_legacy`<br>`::test_approva_in_libreria_non_tocca_l_istituzionale`<br>`::test_approva_in_libreria_rifiuta_il_file_ufficiale`<br>`::test_approva_in_libreria_rifiuta_una_variante_inesistente`<br>`::test_resolver_non_chiama_mai_la_sintesi`<br>`::test_capacita_dichiara_la_sintesi_spenta`<br>`::test_hash_atteso_coerente_con_la_baseline`<br>`test_fase0_integrazione::test_le_costanti_istituzionali_restano_una_sola_verita` | **PASS** |
| 8 | **Zero regressioni**, con confronto dei **singoli** test falliti (mai SKIP/ERROR come PASS) | Suite completa `tests/` eseguita due volte nello stesso ambiente (baseline `c84ee02` e HEAD): **0 peggioramenti**, 94 nuovi test tutti PASS, FAIL 166 → 165. Dettaglio integrale in `04_RISULTATI_COMPARATIVI.md`. Test di guardia nel codice: `test_fase0_integrazione::test_nessuna_chiamata_di_rete_nei_contratti`, `test_fase0_timeline::test_la_timeline_non_modifica_il_progetto` | **PASS** |

---

## 2. Copertura per componente

### F0.1 — Impronte (`test_fase0_impronte.py`, 13 test + 12 di manifest)

| Requisito | Test |
|---|---|
| Impronta deterministica e indipendente dall'ordine delle chiavi | `test_calcolo_deterministico`, `test_impronta_stabile_rispetto_all_ordine_delle_chiavi` |
| Ogni nodo ha payload, impronta e dipendenze dichiarate | `test_ogni_nodo_ha_payload_e_dipendenze`, `test_panoramica_copre_tutti_i_nodi` |
| Invalidazione diretta, propagata e invariati | `test_cambio_di_un_testo_non_tocca_il_mix`, `test_cambio_audio_propaga_a_mix_render_export`, `test_cambio_video_non_tocca_il_mix_ma_tocca_l_anteprima` |
| Revisione solo se cambia qualcosa | `test_nessuna_revisione_quando_non_cambia_nulla`, `test_revisione_al_primo_stato`, `test_revisione_necessaria_quando_cambia_un_testo` |
| Ordine canonico dei prodotti | `test_prodotti_da_rifare_in_ordine_canonico` |
| Nessuna modifica al progetto | `test_nodi_da_progetto_non_modifica_l_ingresso` |

### F0.1 — Manifest (`test_fase0_manifest.py`, 12 test)

| Requisito | Test |
|---|---|
| Tre revisioni distinte (A.4) | `test_manifest_ha_tre_revisioni_distinte`, `test_riepilogo_mostra_tre_revisioni_e_asset_mancanti` |
| Hash effettivi di export e asset | `test_manifest_calcola_hash_di_export_e_asset`, `test_manifest_scritto_e_json_valido` |
| Verifica bloccante | `test_verifica_ok_su_manifest_coerente`, `test_verifica_blocca_asset_cambiato_dopo_l_export`, `test_verifica_blocca_export_mancante`, `test_manifest_incompleto_non_passa` |
| Fresco / obsoleto / sconosciuto | `test_stato_fresco_obsoleto_sconosciuto` |
| Nessuna misura inventata | `test_senza_misure_il_manifest_lo_dichiara` |
| Rilettura robusta | `test_scrittura_e_rilettura_conservano_il_contenuto`, `test_manifest_illeggibile_restituisce_il_motivo` |

### F0.2 — Resolver (`test_fase0_firma_resolver.py`, 23 test)

| Requisito | Test |
|---|---|
| Risoluzione per ID / versione / hash | `test_risolve_una_firma_di_libreria_per_id`, `test_risolve_la_versione_richiesta_di_una_firma` |
| Blocchi espliciti con rimedi | `test_id_scelto_ma_assente_blocca_senza_ripiego`, `test_versione_inesistente_blocca_con_le_disponibili`, `test_asset_alterato_blocca`, `test_firma_non_approvata_blocca` |
| Stati della decisione | `test_firma_spenta_non_monta_nulla`, `test_non_specificata_usa_lo_snapshot_del_progetto`, `test_normalizza_decisione_distingue_mancante_da_spenta` |
| Istituzionale protetto | `test_istituzionale_con_hash_diverso_blocca`, `test_asset_istituzionale_non_viene_mai_scritto`, `test_approva_in_libreria_non_tocca_l_istituzionale` |
| Nessuna promozione (Q3) | `test_promozione_ad_ufficiale_vietata`, `test_guardia_sull_approvazione_legacy` |
| Nessun consumo | `test_resolver_non_chiama_mai_la_sintesi`, `test_capacita_dichiara_la_sintesi_spenta` |
| Coerenza con la baseline | `test_hash_atteso_coerente_con_la_baseline`, `test_capacita_dichiara_la_sintesi_spenta` |

### F0.3 — Timeline (`test_fase0_timeline.py`, 20 test)

| Requisito | Test |
|---|---|
| Base temporale unica a 25 fps | `test_durate_in_frame_e_contiguita`, `test_625_frame_di_riferimento`, `test_arrotondamento_dei_frame` |
| Identificativi stabili | `test_identificativi_stabili_tra_due_costruzioni`, `test_identificativi_derivati_quando_mancano` |
| Timecode coerenti | `test_valida_segnala_scene_non_contigue`, `test_valida_segnala_totale_incoerente` |
| Relazioni testi/media | `test_testi_relativi_alla_scena`, `test_testi_assoluti_non_scorrono_con_la_scena`, `test_testo_che_esce_dalla_scena_viene_segnalato` |
| Transizioni non applicate (Q4) | `test_transizioni_registrate_ma_non_applicate`, `test_taglio_di_transizione_ignorato` |
| Firma posizionata, conflitti dichiarati | `test_firma_posizionata_dall_outro`, `test_firma_piu_lunga_del_reel_dichiara_il_conflitto`, `test_firma_bloccata_riporta_il_codice_nella_timeline` |
| Nessuna migrazione, nessuna scrittura | `test_la_timeline_non_modifica_il_progetto`, `test_storyboard_vuoto_non_esplode` |

### F0.4 — Elementi testuali (`test_fase0_elemento_testo.py`, 20 test)

| Requisito | Test |
|---|---|
| Schema versionato e completo | `test_schema_dichiarato_e_completo`, `test_default_dichiarati_e_provenienza` |
| Precedenze per campo | `test_precedenza_manuale_su_json_su_preset_su_default` |
| Presenza (`0`, `false`, `""`) | `test_presenza_zero_false_e_stringa_vuota_sono_valori` |
| Compatibilità legacy e conflitti | `test_elemento_legacy_piatto_viene_letto`, `test_conflitto_piatto_annidato_viene_dichiarato`, `test_chiavi_ignorate_vengono_elencate`, `test_il_formato_legacy_riletto_dalla_baseline` |
| Un solo disegnatore | `test_un_solo_disegnatore_per_elemento`, `test_fallback_di_motore_esplicito` |
| Validazione | `test_validazione_segnala_ruolo_non_ammesso`, `test_validazione_segnala_contenuto_vuoto_senza_bloccare`, `test_timing_oltre_la_durata_della_scena_viene_limitato`, `test_timing_invertito_diventa_un_intervallo_valido` |

### Integrazione (`test_fase0_integrazione.py`, 6 test)

| Requisito | Test |
|---|---|
| I quattro contratti si parlano | `test_pipeline_completa` (F0.4 → F0.3 → F0.1 → manifest) |
| Invalidazione selettiva end-to-end | `test_un_testo_cambiato_non_rifa_il_mix`, `test_firma_diversa_rifa_solo_audio_e_dipendenti` |
| Progetti esistenti leggibili | `test_progetto_legacy_senza_campi_fase0` |
| Nessuna rete, nessuna sintesi | `test_nessuna_chiamata_di_rete_nei_contratti` |
| Costanti istituzionali coerenti | `test_le_costanti_istituzionali_restano_una_sola_verita` |

---

## 3. Riproduzione

```bash
# solo Fase 0 (94 test)
pytest tests/kora_studio/test_fase0_*.py -q

# suite completa, con i dati comparativi
pytest tests/ -q --continue-on-collection-errors --junitxml=esito.xml
```

Nel repository i test nuovi sono i sei file `tests/kora_studio/test_fase0_*.py`. Nessun
test esistente è stato modificato, saltato o reso condizionale.
