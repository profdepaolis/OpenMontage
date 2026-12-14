# TEST DI REGRESSIONE DEL CICLO 3.7.2

**58 test** nei tre file del ciclo, **senza alcun fallimento**.

## `test_v372_typography_studio.py` — 14 test

| Test | Cosa impedisce che torni |
|---|---|
| `test_stato_espone_ruoli_limiti_preset_e_testi` | campi senza limiti nel pannello |
| `test_salvataggio_globale_e_di_scena_con_ereditarieta_visibile` | perdita della provenienza |
| `test_i_limiti_si_applicano_alla_scrittura` | valori fuori range nel progetto |
| `test_annulla_riporta_l_impianto_precedente` | «Annulla» che non ripristina |
| `test_applica_a_tutte_vale_anche_dove_esiste_un_override` | «Applica a tutte» che salta gli override |
| `test_ripristina_toglie_solo_l_override_della_scena` | «Ripristina» che cancella l'impianto |
| `test_il_pannello_non_accetta_un_livello_vuoto` | `PUT` senza livello accettato |
| `test_eliminare_un_testo_inesistente_e_un_errore_404` | errore mascherato da 200 |
| `test_aggiunta_modifica_ed_eliminazione_testi` | testi ufficiali toccati per errore |
| `test_anteprima_disegna_il_testo_sul_materiale_e_dichiara_il_contrasto` | anteprima senza contrasto/safe area |
| `test_anteprima_usa_la_stessa_impaginazione_del_render` | **il difetto centrale del ciclo**: anteprima ≠ render |
| `test_endpoint_tipografia_stato_e_salvataggio` | rotte HTTP disallineate |
| `test_endpoint_preset_anteprima_applica_e_testi` | idem per le altre sei rotte |
| `test_la_scena_espone_i_testi_e_li_accetta_dal_pannello_scene` | vocabolari diversi fra scena e studio |

## `test_v371_contrast_signature.py` — 31 test

Colore deciso che finisce nel PNG, **margine non aggirabile**, fondo scuro per testo scuro, misura su
foto, clip in movimento, dichiarazione sotto soglia, divieti rispettati, firma sonora (6 test: riuso
dell'asset, rigenerazione solo al cambio parametri, nessuna voce inventata, disattivazione, montaggio
senza voiceover, firma come elemento distinto), ducking con rampe, clip senza audio segnalata e non
bloccante, intro/outro, voce che non ci sta (estensione, non accelerazione), preflight, protocollo JSON
con firma e contrasto, API palette e stato firma.

## `test_v370_screen_texts.py` — 13 test

Dimensioni e trasparenza del PNG, posizione/allineamento, colore e opacità al pixel, palette di marca,
testo vuoto, limiti, tempi assoluti, testi non validi saltati, scena senza testi, fade in/out, slide,
animazione «nessuna», **il testo finisce nel video renderizzato**.

## Difetti del ciclo e test che li tengono chiusi

| Difetto trovato misurando | Test |
|---|---|
| `colore_hex` scavalcava il colore deciso | `test_il_colore_deciso_finisce_davvero_nel_png` |
| margine scavalcato dalla richiesta | `test_il_margine_di_compressione_non_viene_scavalcato` |
| `_grigio_immagine` inesistente | `test_misura_del_contrasto_su_una_foto` |
| foto ritagliata senza geometria «cover» | idem |
| griglia di misura usata come larghezza (64×11 px) | `test_testo_su_fondo_chiaro_usa_blu_kora` |
| posizione fuori safe area | `test_anteprima_disegna_il_testo_…` |
| trim oltre la durata della clip | preflight del collaudo |
| coda scura inventata nel ripiego | `test_testo_su_fondo_chiaro_usa_blu_kora` |
| velo a campana (62 % ai bordi) | `test_il_fondo_scuro_conta_per_un_testo_scuro` |

## Cosa i test non coprono

macOS · il pannello cliccato in un browser · la sintesi reale di voce/firma · varianti con sottotitoli e
senza musica · progetti diversi da «Il Vento» con grading molto diverso.
