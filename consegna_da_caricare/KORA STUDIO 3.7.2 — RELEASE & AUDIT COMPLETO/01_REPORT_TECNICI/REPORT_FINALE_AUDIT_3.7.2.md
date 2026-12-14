# REPORT FINALE — KORA Studio 3.7.2

**Revisione del 19/11/2026, dopo l'audit indipendente.**
Commit di release: **`d49ab68cbc7f64398c405551fd80d9254d7609b1`** · branch `arena/36db4987-openmontage`
· pacchetto sorgente `KORA_Studio_Light_3.7.2_installer.zip` con SHA-256
`1b4ca8d103150966cfe4fce5231e0e2613eaf4f6e1ec25de56dd8b4f0ad267e9`.

> Questo report **non** dichiara la release installabile sul Mac dell'utente:
> due requisiti del mandato restano aperti e dipendono da materiali che solo
> l'utente ha (materiali del Teaser originale, asset della firma sonora). Il
> capitolo 13 della matrice è **BLOCKED**.

## 1. Cosa ha detto l'audit, e cosa è stato fatto

| Non conformità rilevata | Intervento | Stato |
|---|---|---|
| 00_README e 03_TEST_E_QA vuote su Drive | pacchetto ricomposto e caricato | **fatto** |
| il JSON del teaser usava materiali diversi e testi nuovi | ripristinato il JSON di riferimento come test di accettazione; il video dimostrativo resta collaudo del motore | **fatto** |
| firma sonora disattivata nel JSON, QA che dava PASS «non richiesta» | requisito riportato a FAIL/BLOCKED, video dichiarato provvisorio | **fatto** |
| matrice con 14 capitoli inventati | nuova matrice sui **14 capitoli del mandato** | **fatto** |
| colore non modificabile liberamente | **modalità manuale HEX** con persistenza e 10 test | **fatto** |
| suite da rieseguire, log in cartella persistente, fallimento da chiarire | run 4 con **ffprobe reale**, log allegato, causa del fallimento accertata e corretta | **fatto** |
| script macOS non autorizzato (git, `git pull`, `exec bash`, backup non bloccante) | script **riscritto** e collaudato positivo/negativo/rollback | **fatto** |
| release con tre commit e riferimenti a un commit inesistente | un solo commit di release, SHA completo in `RELEASE.json` | **fatto** |

## 2. Il codice: cosa è cambiato in questa revisione

1. **Contrasto manuale (HEX)** — `typography.normalizza_contrasto`, `PALETTE_MANUALE`,
   `MODALITA_COLORE`, limiti WCAG 1–21. Il pannello espone `contrasto`,
   `contrasto_limiti`, `palette_manuale`; `PUT /api/tipografia/<id>` accetta
   `contrasto`; l'anteprima legge il contrasto **dello stile risolto** (prima un HEX
   salvato nel progetto era invisibile all'anteprima, mentre il render lo usava).
2. **Pannello** — nuovo riquadro «Colore del testo»: automatico/manuale, campionatore,
   campo HEX, cinque colori di marca, rapporto minimo. Compilato: `tsc --noEmit`
   exit 0, `next build` riuscito (`03_TEST_E_QA/build_pannello_3.7.2.log`).
3. **Test** — `test_v372_contrasto_manuale.py` (10 test). Il test v3.0 è stato reso
   deterministico (corsa con il thread `kora-engine-snapshot`).
4. **Collaudo di accettazione** — `tools/collaudo_teaser_originale.py`: verifica 7
   scene / 25 s / outro 5 s / firma attiva / voiceover spento, cerca i 5 materiali
   originali, importa, fa preflight, rende, esegue il QA e scrive un report. Senza
   materiali si ferma con **BLOCKED e codice 2**.
5. **Installer macOS** — `aggiorna_kora_3.7.2.sh` riscritto da zero (vedi §6).

## 3. I numeri veri

| Misura | Valore | Dove |
|---|---|---|
| Collaudo end-to-end (3.7.2) | **30 PASS · 0 FAIL · 0 WARNING** | `03_TEST_E_QA/collaudo_372_report.json` |
| QA sul video dimostrativo | **12 controlli, 12 PASS**, `pronto: true` | `04_TEASER_01_VALIDAZIONE/qa_finale_file.json` |
| Contrasto misurato sul video | 5,22 · 5,15 · 5,51 · **4,64** · 5,51 · 4,82 · 6,13 (soglia 4,5) | idem |
| Test del ciclo | 14 + 31 + 13 + **10** = **68** | `03_TEST_E_QA/TEST_DI_REGESSIONE.md` |
| Suite completa (ffprobe reale) | **606 passed · 3 skipped · 0 failed** in 20 min 21 s | `03_TEST_E_QA/suite_pytest_finale_ffprobe_reale.txt` |
| Pannello compilato | `tsc` exit 0 · `next build` OK | `build_pannello_3.7.2.log` |
| Installer: collaudo positivo | **21 PASS · 0 FAIL · 1 WARN**, SHA e commit verificati, backend staccato e HTTP 200 | `08_.../evidenze_collaudo/collaudo_positivo_finale.log` |
| Installer: collaudo negativo SHA (archivio valido, contenuto diverso) | **exit 1** al passo 7, installazione intatta (hash identico prima e dopo) | `…/collaudo_negativo_sha256_finale.log` |
| Installer: collaudo negativo backup (HOME in sola lettura) | **exit 1**, nessun file toccato | `…/collaudo_negativo_backup_finale.log` |
| Installer: rollback | 3.7.2 → 3.7.1, `.env`, `kora_data` e firma intatti | `…/collaudo_rollback_finale.log` |

## 4. La matrice, in una riga

**5 PASS · 6 PARTIAL · 1 FAIL · 1 NOT TESTED · 1 BLOCKED** sui 14 capitoli del
mandato → `MATRICE_CONFORMITA_14_CAPITOLI_ORIGINALI.md`.

## 5. Cosa NON è stato fatto, e perché

| Cosa | Perché | Conseguenza |
|---|---|---|
| Test di accettazione con il Teaser originale | i 5 materiali (`master_01_vela.mp4`, `master_02_mare.mp4`, `VELA 6.jpeg`, `VELA 10.jpeg`, `logo_kora.png`) **non esistono nella sandbox** | capitolo 13 **BLOCKED**; comando pronto per il Mac |
| Firma sonora attiva e montata | nessun asset approvato qui; nessuna autorizzazione alla spesa | capitoli 5 e 10 **FAIL/PARTIAL**, video **provvisorio** |
| Diagnosi della pronuncia | servono l'asset originale e il MP4 ascoltato dall'utente | procedura pronta, **non eseguita** |
| Screenshot del pannello | nessun display/browser nella sandbox | capitolo 3 **PARTIAL** |
| Installazione sul Mac | vietata dal protocollo prima della chiusura dell'audit | capitolo 14 **PARTIAL** |
| Trascrizione ASR | pesi non scaricabili qui, nessun voiceover nel teaser | capitolo 7 **NOT TESTED** |
| Guida utente del pannello | **scritta** in questa revisione | `06_INTERFACCIA/GUIDA_RAPIDA_PANNELLO.md` (resta `NOT TESTED` il clic reale) |
| Due controlli QA `NOT_TESTED` con materiali sostitutivi | da discriminare **con i materiali veri** | `03_TEST_E_QA/ANOMALIE_APERTE.md` § A2 |

## 6. Lo script macOS: cosa garantisce, come è stato provato

Non usa Git, non fa `git pull`, non fa `exec bash start.sh`.

| Requisito dell'audit | Come è realizzato |
|---|---|
| Rilevamento automatico dell'installazione | cerca in `~/Documents`, `~/Documenti`, Desktop, `/Applications`, poi una ricerca limitata; `--cartella` per imporla |
| Backup completo verificato | `tar` app + `kora_data` + `.env`/chiavi; **rilettura degli archivi** e controllo che contengano `kora_studio/api/app.py` |
| Interruzione se il backup fallisce | `exit 1` immediato, prima di toccare qualsiasi file (provato: `collaudo_negativo_backup_finale.log`) |
| Pacchetto ufficiale con SHA-256 | confronto con `SHA256_ATTESO` incorporato; **provato** con un archivio valido ma diverso (`collaudo_negativo_sha256_finale.log`) e con un archivio corrotto (`collaudo_negativo_zip_finale.log`) |
| Commit esatto e immutabile | `RELEASE.json` nel pacchetto deve dichiarare lo stesso commit dello script; nessun `pull`, nessun ramo |
| Conservazione integrale dei dati | `kora_data` non viene mai sostituita; controllo di conteggi prima/dopo |
| Preservazione delle credenziali | `.env`, `.env.local`, `.kora_master.key` mai copiati sopra; impronta `.env` confrontata prima/dopo |
| Verifica delle dipendenze | venv + `requirements_kora.txt` + import essenziali |
| Rollback automatico in caso di errore | qualunque FAIL dopo la sostituzione richiama `ripristina_app` con il backup appena fatto |
| Avvio del backend separato dall'aggiornatore | `nohup setsid bash start.sh &` + attesa di `/api/health` con timeout |
| Restituzione del prompt | nessun `exec`, il processo resta staccato |
| Verifiche HTTP con timeout | `curl --max-time` su `/api/health`, `/`, `/api/tipografia/preset` |
| Riepilogo PASS / FAIL / WARN | conteggi finali e codice di uscita 0/1/2 |
| Collaudo positivo, negativo, rollback | eseguiti su **installazione simulata** (Linux): 21 PASS / 0 FAIL / 1 WARN; exit 1 nei tre negativi; rollback con hash identico |

Limite dichiarato: **macOS non è stato usato**. Le parti specifiche di macOS
(`lsof`, `shasum`, `afplay`, Gatekeeper, `setsid`) sono scritte e, dove possibile,
provate su Linux; `bash -n` non è l'unica verifica, ma non sostituisce un test su Mac.

## 7. Allineamento della release

- Un solo commit di release; lo SHA **completo** è scritto in `RELEASE.json` —
  dentro il pacchetto installer — e in `ALLINEAMENTO_RELEASE.md`.
- Il commit è stato **pushato** sul branch `arena/36db4987-openmontage` e
  verificato con `git ls-remote`.
- `CHECKSUMS_SHA256.txt` e `MANIFEST_DELIVERABLE.json` sono rigenerati dopo
  l'ultima modifica e citano il pacchetto con il suo SHA.

## 8. Cosa serve per chiudere

1. **Firma sonora**: fornire/approvare un asset (o autorizzare la sintesi) → sblocca
   capitoli 5, 6, 10 e il definitivo del teaser.
2. **Materiali del Teaser originale**: metterli in una cartella ed eseguire
   `python3 tools/collaudo_teaser_originale.py --materiali …` → sblocca 13 e chiude 11.
3. **Un clic nel pannello** (la guida rapida ora c'è) → chiude il capitolo 3.
4. **Installazione su Mac** solo dopo i punti 1-2, con lo script consegnato.
