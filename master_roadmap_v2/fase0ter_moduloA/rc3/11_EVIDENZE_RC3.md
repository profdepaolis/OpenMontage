# 11 — Evidenze RC3, elenco verificabile

Generato da `tools/collaudo_3753/elenca_evidenze.py` il 2026-11-19 · cartella `rc3/evidenze/` · **19 file**.

Ogni riga si verifica con `shasum -a 256 <file>` dalla cartella `rc3/evidenze/`: l'impronta deve coincidere con quella in tabella.

| file | byte | SHA-256 | che cosa dimostra |
|---|---|---|---|
| `01_riproduzione_rc2.json` | 3.544 | `932e2e2c163b9c1267c41db14700c2ada29167b4f1b17d62a7ce4e32853ede18` | riproduzione dei FAIL della RC2 sull'installazione 3.7.5.3 corretta: 16 PASS · 3 FAIL · 0 WARN |
| `02_livelloA.json` | 4.621 | `83f0e2af84d901ca33bdd361eba3388586ca3aa508c39164b30204c34b13f859` | firma, livello A: 19/19 PASS, costante sostituita solo nel processo di prova |
| `02_livelloA.log` | 2.600 | `7cbbff409639188676b68bf73ccfebd1f55d1f2624ce7946e7f4620cb5a2cae5` | log integrale del livello A |
| `03_livelloB_not_tested.json` | 1.806 | `c27f2e18a108ceef767dce72756ce6b721326445926379372339c9af5ddbcadf` | firma, livello B senza l'asset autentico: NOT_TESTED, exit 2 (non è un PASS) |
| `03bis_livelloB_asset_diverso.json` | 941 | `6478b40bdce03a058169c150c0bd40286c2dbcc7aa113330836ddd22ec495edb` | firma, livello B con un asset diverso da quello approvato: FAIL B0, exit 1, nessun montaggio |
| `04_installazione_3753.json` | 5.571 | `afc55007e63ed8fee5fe71d7a22f3c7d18ba1c60f80e5abf397c2b327a32e5d5` | collaudo dell'installazione 3.7.5.3 con attesa di versione esplicita |
| `04_installazione_3753.log` | 3.775 | `c3b8677f8ba0aa10fa2f1b78612afd97a50a5742c0257c463de81f218fa4c021` | log del collaudo dell'installazione |
| `05_mac03_ab_applica.md` | 1.634 | `31186b369ce95620d39967033c98af3a21bd5da2d7b426ce0de0f6be417929dc` | MAC-03 A/B: `--applica` esce 0 prima della correzione, 1 dopo, con gli stessi conteggi |
| `06_tipografia_classificazione.json` | 3.810 | `5dc3a058ab8ad999167dcdce2802bae1c73e98c3323b8929bd02d0500fb9c804` | MAC-06: classificazione dei tre progetti storici su fixture sintetica, nessuno da reimportare |
| `07_pytest_rc3.xml` | 2.326 | `9a80444d37253e2b115001b1b01bae29ff378172bac120b163a894ca40e1953b` | JUnit delle 16 prove nuove della RC3 (13 MAC + 3 tipografia), tutte PASS |
| `08_prova_copia_isolata_rc3.json` | 2.917 | `64db15c2f2d9eea5d75eb03594e3101f56f7d88056e2ee0d22b5dca7a7f9a0f2` | installer e rollback su copia isolata: 19 controlli, 19 PASS |
| `08_prova_copia_isolata_rc3.log` | 1.602 | `5ce8726fccc6f70e35e5d037a8b80c47c7eaa239491b27272953e8a743312f15` | log della prova su copia isolata |
| `09_verifiche_pacchetto.json` | 707 | `59cc63604f4b1b051174094b8473e9d38989ff61b2ab39e5cd83f8e547c6c08b` | verifica del pacchetto contro l'albero del commit: manifest, SHA256SUMS, file identici/diversi/assenti |
| `10_confronto_due_build.json` | 980 | `525b04cd5448afc3b9d236ecf2d5856b29ea3740c54d074ba3f54555f845cda6` | confronto delle due build RC3 per SHA-256 delle voci: 1031 identiche, 1 diversa (il manifest), verdetto `solo_manifest` |
| `10_confronto_due_build.md` | 3.983 | `fa754ff1b08d6334e7f097043044424672d0c42c7ad50d441c3f97dedec033e7` | versione leggibile del confronto: perché le impronte degli archivi differiscono e che cosa si confronta al loro posto |
| `10bis_ricostruzione_vs_ufficiale.json` | 685 | `490538148be88011fb4cd919f74f0c7997326be1a3b970d7046d43fc6486bb05` | ricostruzione della build dal commit contro il pacchetto ufficiale: 1032 voci identiche (l'impronta dell'archivio non è deterministica, il contenuto sì) |
| `12_confronto_per_identita.json` | 2.400 | `ea364aa543b2da16e96372300728110138d1eb5aaba3aa05dc95db6eb99a968b` | confronto per identità PRE/POST: prove comuni, nuove, cambiate, sparite; una regressione trovata e corretta |
| `12_post_pytest_389a6c7.xml` | 389.199 | `22ed74aada4396f129a74f1445e22b73fc6c8355313ab34f40183ca6a8e6f1b9` | JUnit POST definitivo: `tests/kora_studio` sull'albero corretto (1002 prove) |
| `12_pre_pytest_389a6c7_antenato.xml` | 386.547 | `5b64920f4a45b0a04b098b6bed03e0f06c317c30c69163f87d30f6add1983a4d` | JUnit PRE: `tests/kora_studio` sull'albero di partenza (986 prove) |

Questo documento non elenca sé stesso: un file non può contenere la propria impronta.
Le cifre ufficiali del pacchetto (dimensione, SHA-256, commit) stanno in
`consegna_3.7.5.3/LINK_DRIVE_RC3.md` e nel file `.sha256` accanto al pacchetto.
