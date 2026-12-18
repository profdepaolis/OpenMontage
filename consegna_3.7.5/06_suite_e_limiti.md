# 06 — Suite completa, regressioni, limiti

## Suite del repository

Comando: `pytest tests/kora_studio -q -p no:cacheprovider`, eseguito il
18 dicembre 2026 sul ramo di consegna (commit `721f9fd`), log integrale in
`evidenze/json/suite_375.log`.

| motore | esito | nota |
| --- | --- | --- |
| **3.7.4.3** (`b6a78b1`, checkout pulito) | **665 passati, 5 falliti, 5 saltati** | base di partenza, misurata nella fase precedente; i 5 fallimenti sono d'ambiente |
| **3.7.5** (questo ramo) | **706 passati, 5 falliti, 5 saltati** in 18 m 26 s | gli **stessi 5** fallimenti, uno per uno: nessuna regressione |

I cinque fallimenti, per nome, sono quelli già noti in questo sandbox:

- `test_ai_engine_v27::test_qc_counts_exact_frames_and_never_estimates`
- `test_pipeline_and_api::test_api_endpoints_and_full_e2e_reel_production`
- `test_providers_and_cost::test_provider_manager_registry_and_zero_spend_selection`
- `test_upgrade_2_acceptance::test_scenario_10_export_and_real_video_verification`
- `test_v28_cinematic_intelligence::test_preview_manifest_has_all_card_elements_and_cache`

Tutti dipendono da `ffprobe`/PyAV (verifica esatta dei fotogrammi e durate dei
file prodotti) e dal registro dei provider esterni: strumenti assenti in questa
sandbox, non funzioni del motore.

Conto della differenza, verificabile: `pytest ... test_v375_consolidamento.py
test_v375_pec.py --collect-only` → **41 test**. I 41 casi nuovi sono esattamente
la differenza fra 706 e 665: nessun test è stato perso e nessuno è stato
disattivato.

Nota onesta sulla stabilità: in una delle prime esecuzioni complete la prova
`test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare`
è fallita (una volta su tre). Isolata passa (10/10) e non si riproduce nemmeno
in coppia con la produzione e2e: dipende dai job in background, non dalle
modifiche della 3.7.5. In questa esecuzione finale **non** è fallita, ma resta
annotata.

Prove riscritte perché il loro presupposto è cambiato con la 3.7.5:

- `test_il_montaggio_da_interfaccia_riceve_gli_argomenti_dello_studio` (3.7.4.3)
  verificava che al disegnatore arrivasse **una copia** dei dizionari; ora arriva
  **il** piano, quindi la prova verifica la catena: il piano ricevuto è lo
  stesso (impronta) e la scena 3 esce a 70 px con provenienza `scena`;
- `test_la_chiave_della_scena_finale_dipende_dal_payoff` (3.7.3) verificava che
  il payoff invalidasse la clip dell'outro. In 3.7.5 la clip incide **solo il
  logo** e il payoff è un elemento del piano: la prova ora verifica che la clip
  **non** si rigeneri e che sia il piano a cambiare.

`test_reel_import` è stata aggiornata su un solo punto: il testo importato nasce
come elemento, `title_text` non si riscrive. Nessun'altra prova è stata toccata.

## Collaudo formale

- **Criteri originali 3.7.4.3-bis, rimisurati** (`collaudo_originale_375.py`):
  **31 PASS / 0 FAIL / 1 NOT_TESTED** (matrice in
  `evidenze/json/matrice_originale_375.json`). L'unico non provato è **S1**:
  la firma sonora ufficiale non è nel repository, quindi si collauda con un tono
  **dichiarato fittizio** e non si può attestare l'impronta.
  **R4** è chiusa dal log della suite sopra (`--suite-log`).
- `collaudo_375.py`: **32/32** su 3.7.5, **0/32** su 3.7.4.3
  (`04_collaudo_32_prove.md`).
- Collaudo precedente rieseguito sul motore nuovo per escludere regressioni:
  `tools/audit_3743/collaudo_3743.py` → **13/13 OK**
  (`evidenze/json/collaudo_3743_su_375.json`), comprese «anteprima: i testi
  editoriali sono disegnati con gli override» e «video finale: l'oro dell'outro è
  nei pixel, non solo nel manifest».

## Limiti dichiarati

1. **Nessuna installazione sul Mac.** Il pacchetto è pronto e verificato in
   sandbox (`verifica_pacchetto.sh` → «pacchetto integro»); l'installazione
   richiede l'autorizzazione esplicita.
2. **Firma sonora**: mai rigenerata, mai sostituita. SHA-256 atteso
   `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`;
   il collaudo monta un tono locale e lo dichiara non integro (S1 non provata).
3. **Nessuna chiamata Cartesia**, in nessun passaggio: `chiamate_api: 0` nel
   piano audio e nell'esito del collaudo.
4. **Interfaccia**: il pannello Tipografia ora legge e scrive elementi (id,
   `testi_eliminati`, override per id). `npx tsc --noEmit` esce pulito e
   `npm run build` è riuscito in sandbox; `out/` è dentro il pacchetto. Resta da
   guardare a schermo sul Mac.
5. **Misure**: fatte su progetti di collaudo con materiali e logo di prova, non
   sul progetto reale dell'utente (che non è stato toccato).
6. **Migrazione**: provata dalla riga di comando su un database e un progetto
   temporanei (dry-run, backup verificato, applicazione, rollback, rifiuto della
   migrazione stantia — `03_migrazione.md`). Non è stata applicata a nessun
   database reale.

## Cosa serve per chiudere la fase sul Mac

1. autorizzazione esplicita all'installazione;
2. backup verificato (`migrazione_testi.backup_verificato`) del database, delle
   configurazioni e dei progetti;
3. dry-run sul progetto reale (`analizza`) e lettura del rapporto: scene da
   migrare, elementi da creare, titoli da verificare;
4. applicazione con giornale su file, e verifica che gli **elementi editoriali
   distinti** per scena siano gli stessi;
5. anteprima di una scena e confronto con il video: nessuna banda a 60%, testi
   nella stessa posizione del montaggio.
