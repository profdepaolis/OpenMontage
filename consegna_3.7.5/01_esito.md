# 01 — Che cosa è cambiato

## Il difetto, in una frase

Nella 3.7.4.3 la stessa frase era scritta due volte nella stessa scena
(`title_text` e `screen_texts[0]`, scene 3, 5, 6, 7 del progetto reale) e i due
rami del motore ne disegnavano uno per volta, con **stili e geometrie diversi**:
l'anteprima con `_render_subtitle_overlay_png` (5,2% della larghezza, `y = 60%`,
tinta `(226, 208, 168)`, nessuna dissolvenza, nessuna safe area), la produzione
con `text_overlay.segmenti_testo` e la tipografia dello Studio. La 3.7.4.3-bis
aveva misurato la conseguenza: banda legacy di **364 / 286 / 169 px** a 6 / 12 /
17 s nell'anteprima, **0 px** nel video finale.

## Che cosa è stato fatto

| causa | intervento | dove |
| --- | --- | --- |
| C1 doppia scrittura all'import (`reel_spec.py:848` + `853`) | i testi del JSON diventano **elementi** con id stabile; `title_text` non si riscrive più | `reel_spec.py`, `agents/testi.py` |
| C2 anteprima con motore parallelo (`cinematic_editor.py:250-321`) | l'anteprima non ha più un ramo proprio: disegna il piano con `composizione.segmenti_piano` | `cinematic_editor.py`, `agents/composizione.py` |
| C3 produzione che leggeva solo `subtitle_text` | produzione e anteprima passano dallo **stesso** compositore | `agents/composizione.py` |
| C4 stile effettivo diverso fra pannello e video | precedenze dichiarate: ruolo → import → progetto → scena → elemento; override per **id** di elemento | `typography.risolvi`, `piano_composizione` |
| C5 `impronta_testi` insensibile a `title_text`/`subtitle_text` | l'impronta è quella del piano: cambia se cambia un pixel, non se cambia un campo inerte | `preferenze.impronta_testi` |
| C6 dissolvenza `0` → `0,5` | lo `0` è una scelta: `render_state` e il piano lo conservano | `render_state.opzioni_outro`, `piano_composizione` |
| C7 firma: render `true` vs Mixer `null` | il Mixer legge la firma dal piano audio del progetto (chiave sbagliata: `reel_spec.firma`) | `mixer._piano_progetto` |
| C8 payoff inciso nel fotogramma dell'outro | payoff e footer sono **elementi** della scena finale, con posizione, dimensione, colore, tempi, ingresso e uscita propri; la clip dell'outro incide solo il logo | `cinematic_editor`, `piano_composizione`, `typography` (ruoli `payoff`, `nota`) |
| C9 eliminazione distruttiva dei testi dal pannello | `elimina()` marca `attivo: False`; il pannello mostra `testi_eliminati` | `agents/testi.py`, `typography_studio` |
| C10 migrazione inesistente | migrazione non distruttiva, dry-run, backup verificato, transazione, giornale, ripristino selettivo | `agents/migrazione_testi.py` |

## Che cosa **non** è stato fatto (e non è un caso)

- **Nessuna installazione sul Mac.** Lo sviluppo è autorizzato, l'installazione no:
  il pacchetto è pronto, l'esecuzione resta da approvare.
- **Nessuna rigenerazione della firma.** SHA-256 atteso
  `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`,
  2,586 s, impronta `e55e558908a6f07250d065ee52a24dba`: il collaudo riusa
  l'asset approvato e dichiara `chiamate_api: 0`.
- **Nessuna chiamata a Cartesia** in nessuno strumento di collaudo.
- **Nessuna cancellazione.** Gli elementi eliminati restano nel progetto con
  `attivo: False`; il `title_text` coperto si archivia in `testi_legacy`; le
  revisioni restano in `project_versions`.
- **Nessun valore inventato.** `false`, `0` e `""` sono scelte valide e vengono
  conservate; se un blocco non c'è, resta spento.

## File toccati

Nuovi: `kora_studio/agents/testi.py`, `agents/piano_composizione.py`,
`agents/composizione.py`, `agents/migrazione_testi.py`,
`tests/kora_studio/test_v375_pec.py`, `tools/audit_375/*`.

Modificati: `db/models.py` (`elementi`, `testi_legacy`), `reel_spec.py`,
`cinematic_editor.py`, `typography.py`, `typography_studio.py`, `scene_editor.py`,
`caption_designer.py`, `preferenze.py`, `mixer.py`, `production_json.py`,
`export_manager.py`, `render_state.py`, `api/app.py`,
`frontend/src/components/TypographyStudio.tsx`, `frontend/src/lib/api.ts`.

## Consolidamento 3.7.5 (prima dell'autorizzazione all'installazione)

Sette punti concordati, e a che punto sono.

| # | punto | stato | prova |
| --- | --- | --- | --- |
| 1 | **niente più dipendenza dal JSON originale** | fatto | otto gruppi di impostazioni materializzati nelle preferenze all'import (`CHIAVI_INIZIALI`, `valori_iniziali`, `materializza_stato_iniziale`, `stato_iniziale`): chiusura (payoff, footer, dissolvenza), firma, musica, ambienti, mixer, voce, contrasto, sottotitoli. `preferenze`, `mixer`, `render_state`, `production_json`, `piano_composizione` non leggono più `reel_spec` per decidere. Prove **P2, P3, P4** + `test_v375_consolidamento.py` |
| 2 | **versione: una sola fonte** | fatto | `kora_studio/versione.py` (`VERSIONE = "3.7.5"`, protocolli, `versione()`, `etichetta()`); `__version__`, `FastAPI(version=…)`, piano, export, `package.json` e `VERSIONE` dell'installer la seguono. `test_la_versione_e_una_sola_in_tutto_il_progetto` fallisce se un punto diverge |
| 3 | **migrazione e backup: procedura operativa provata** | fatto | `kora_studio/manutenzione.py` + i sei comandi del pacchetto. Trascrizione in `evidenze/json/rehearsal_cli_375.txt`: backup verificato (`integrity_check: ok`), dry-run in sola lettura, migrazione 61→62 con revisioni conservate, rollback 62→63 **senza perdere la storia**, rifiuto (codice `3`) se il progetto cambia dopo il dry-run |
| 4 | **collaudo: 32 prove + criteri originali** | fatto | `collaudo_375.py` **32/32**; `collaudo_3743.py` **13/13**; criteri originali della 3.7.4.3-bis **31 PASS / 0 FAIL / 1 NOT_TESTED** (resta solo S1, firma ufficiale non presente in questo repository; R4 è chiusa dal log della suite: 706 passati, 5 falliti d'ambiente, 5 saltati). Due difetti del motore trovati proprio da questa rimisura e corretti (margine del testo in pixel assoluti; musica letta ancora dal `reel_spec` nell'impronta) |
| 5 | **frontend compilato e servito** | fatto | `npx tsc --noEmit` pulito (`TipografiaTesto` esteso con `id`, `attivo`, `origine`) e `next build` riuscito; `out/` rigenerato e tracciato, servito dal backend. Nessuna build richiesta all'utente |
| 6 | **firma sonora ufficiale intatta** | invariata | SHA-256 `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`, 2,586 s, impronta `e55e558908a6f07250d065ee52a24dba`, `VOICE_ID_APPROVATO` invariato. Nessuna rigenerazione, nessuna chiamata a Cartesia. L'asset ufficiale non è in questo repository: nei collaudi si usa un tono **dichiarato fittizio**, e S1 resta NOT_TESTED invece di essere dichiarato PASS |
| 7 | **pacchetto di consegna** | fatto | `pacchetto_3.7.5/`: `app/` con interfaccia compilata, installer macOS Intel, comandi `verifica`/`backup`/`dry-run`/`migra`/`rollback`, collaudo autonomo con fixture e logo, documenti, `SHA256SUMS`, `verifica_pacchetto.sh` |

### Regola rispettata, e come si vede

Nessuna prova di comportamento è stata sostituita da un controllo di presenza.
Dove la misura non è possibile è dichiarato il motivo e **che cosa servirebbe**.
Tutte le altre prove leggono pixel, PNG dei livelli, righe del database o
impronte SHA-256.
