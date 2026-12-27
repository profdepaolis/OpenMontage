# C09 — Confronto omogeneo 0a3be2a → 6aa711c (master `arena/36db4987-openmontage`)

- **protocollo**: kora-confronto-regressioni/1
- **data**: 2026-12-27
- **scope**: dimostrare l'assenza di regressioni tra il pacchetto Consolidato precedente
  (build `0a3be2a`) e il commit di build del mandato correttivo (`6aa711c`, depositato a
  `105d2ff` con il registro Drive).

## Metodo

Stesso host (Linux x86_64), stesso interprete (`.venv` Python 3.11.2 di questo ambiente),
stesso `pytest` (9.x), stessa selezione di test (`tests/kora_studio`, esecuzione completa,
`-p no:cacheprovider`, nessun filtro), stesso `PATH` (nessuno strumento multimediale nel
`PATH`; il codice applicativo risolve ffmpeg via fallback interno `imageio-ffmpeg`), stessa
`.venv` ricostruita da zero con gli extra dichiarati (`python-multipart`, `httpx2`,
`imageio-ffmpeg`, `PyAV 18.1.1`). Ogni run è stato salvato:

- base `0a3be2a` → `/tmp/suite_base_real.txt`
- HEAD `6aa711c` (repo a `105d2ff`) → `/tmp/suite_head_real.txt`

Il confronto dei soli ID falliti è `diff` vuoto: **identici**.

## Risultato

| Build | PASS | FAIL | ERROR | SKIP |
|---|---|---|---|---|
| `0a3be2a` (2026-12-26) | 1099 | 7 | 0 | 33 |
| `6aa711c` (2026-12-27) | **1105** | 7 | 0 | 33 |

- Δ PASS = **+6** = esattamente i 6 test di `tests/kora_studio/test_c01_mandato_correttivo.py`
  (mandato C01). Nessun test preesistente cambiato di stato.
- Δ FAIL = 0, Δ ERROR = 0, Δ SKIP = 0 ⇒ **zero regressioni dimostrate**, con ambiente e
  selezione identici.

## Perché la consegna precedente riportava «1011 PASS · 99 FAIL · 8 ERROR»

Quella misurazione era stata eseguita in un ambiente con dipendenze mancanti
(`httpx2`, `python-multipart`, `imageio-ffmpeg`, `PyAV` assenti) e con
`ffmpeg`/`ffprobe` **finti** sul `PATH` (stub che rispondevano solo a `-version`).
In quelle condizioni falliscono in cascata i test che dipendono da Media Vault
(probe dei media reali in `assets/kora/videos/mare policoro.mp4`): la seed non importava
gli asset, i fixture non avevano il logo/voci canoniche, e i test `Form`/`TestClient`
non partivano nemmeno (collection). Lo stesso identico insuccesso si riproduce sul base
`0a3be2a` (99 failed · 1011 passed · 8 errors in quell'ambiente): la differenza non è
causata dal mandato correttivo.

Ripetizione con `PATH` che espone un ffmpeg reale (imageio-ffmpeg, `n9.0.2`):

| Build | PASS | FAIL | ERROR | SKIP |
|---|---|---|---|---|
| `6aa711c` (HEAD) | 1105 | **5** | 0 | 33 |

(2 test in più superati: `test_upgrade_2_acceptance…manual_elevenlabs_voiceover_roundtrip`
e `test_v28_cinematic_intelligence::test_editor_really_consumes_the_shot_plan`.)

## Classificazione dei 7 FAIL (identici nelle due build)

| # | Test | Causa radice | Classe |
|---|---|---|---|
| 1 | `test_pipeline_and_api.py::test_api_endpoints_and_full_e2e_reel_production` | `health["ffprobe"] is None` — nessun ffprobe reale su questo host | ambiente (manca ffprobe) |
| 2 | `test_providers_and_cost.py::test_provider_manager_registry_and_zero_spend_selection` | provider locale con `operational_status = non_disponibile` (atteso `operativo`) | ambiente (provider/voci locali non installati) |
| 3 | `test_upgrade_2_acceptance.py::test_scenario_12_manual_elevenlabs_voiceover_roundtrip` | `FileNotFoundError: 'ffmpeg'` nel `PATH` | ambiente (ffmpeg non nel PATH) |
| 4 | `test_v28_cinematic_intelligence.py::test_editor_really_consumes_the_shot_plan` | `FileNotFoundError: 'ffmpeg'` nel `PATH` (passa con ffmpeg reale nel PATH) | ambiente |
| 5 | `test_v28_cinematic_intelligence.py::test_preview_manifest_has_all_card_elements_and_cache` | `FileNotFoundError: 'ffprobe'` | ambiente |
| 6 | `test_v3742_tipografia_manuale.py::test_anteprima_manuale_su_fondo_chiaro_senza_velo` | «lo scrim è stato imposto al colore manuale» — difetto deterministico pre-esistente (3.7.4.1) | pre-esistente, entrambe le build |
| 7 | `test_v3742_tipografia_manuale.py::test_l_anteprima_e_il_render_decidono_la_stessa_cosa` | «il render ha aggiunto uno scrim che l'anteprima non mostrava» | pre-esistente, entrambe le build |

Gli 8 ERROR del report precedente erano tutti `test_qc_logo_payoff.py` (setup): la seed
del Media Vault falliva per ffmpeg finto ⇒ fixture logo vuota ⇒
`JSONDecodeError` in setup. Con ffmpeg/PyAV reali: **0 ERROR**.

## Regole rispettate

- Nessuna asserzione è stata modificata per ottenere il risultato.
- Nessun test fallito o saltato è stato nascosto; gli skip (33) sono dichiarati dal
  codice di test.
- Nessun PASS è stato dichiarato per l'ambiente Mac Intel: questa tabella è Linux
  (fixture). L'accettazione definitiva resta al collaudo reale sul Mac Intel (C07)
  e all'accettazione audiovisiva del Product Owner (C09/C10).
- Un exit code 0 della suite non equivale ad accettazione: la suite Linux non copre
  rendering reale, baseline 3.7.5.2, backup reali e firma misurata in mix su Mac.
