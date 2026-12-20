# 09 — PIANO DI COLLAUDO E REQUISITI DI CONSEGNA

---

## 1. Criteri di collaudo (dal §9 del documento ufficiale)

| Gruppo | Cosa verifica | Strumento | Soglia |
|---|---|---|---|
| **Integrità** | firma, DB, asset, backup, pacchetto | SHA-256, `shasum -c`, confronto impronte | nessuna differenza ammessa |
| **A** | diagnostica, manifest, health, pulsanti, dichiarato/effettivo | prove A-T1…A-T8 | tutti PASS, nessuno saltato |
| **B** | editor, un solo disegno, timing, template, equivalenza anteprima/master | prove B-T1…B-T12 | tolleranze numeriche di `05` §4 |
| **C** | adattamento, trim, velocità, transizioni, qualità, provenienza, timeline | prove C-T1…C-T9 | transizioni misurate sui frame di giunzione |
| **D** | protezione, percorso, libreria, snapshot, archivio, mixer | prove D-T1…D-T11 | hash dell'ufficiale invariato |
| **Master** | render 1080×1920 25 fps, H.264/AAC, loudness | `ffprobe` + misura loudness | durata/frame coerenti; −14,5 LUFS, −1,4 dBTP (riferimento accettato) |
| **Regressioni** | tre Reel, firma, import, revisioni | suite + prove mirate | nessuna regressione nuova |
| **Mac Intel** | installazione, avvio, rollback | installer + GUI | 69 PASS / 0 FAIL / 7 WARN come riferimento 3.7.5.2 |

**Regola non negoziabile**: un test **saltato** non è un test superato. Il rapporto di
collaudo distingue sempre `PASS`, `FAIL`, `ERROR`, `SKIP`.

## 2. Stato di riferimento della suite (baseline 3.7.5.2, sandbox)

```
PASS 628 · FAIL 92 · ERROR 8 · SKIP 33
```
I 92 FAIL e gli 8 ERROR sono **preesistenti** alla baseline: gli 8 ERROR derivano da
`test_qc_logo_payoff.py` e dall'assenza di `ffprobe` nella sandbox, non da regressioni.
La differenza rispetto ai 35 PASS / 0 FAIL del collaudo del PO è **ambientale**
(macchina con ffprobe, senza la suite completa). Un nuovo modulo non può aumentare
il numero di FAIL: quello è il criterio.

## 3. Fixture minime per collaudare B, C, D senza toccare i progetti reali

| Fixture | Contenuto | Uso |
|---|---|---|
| `fx_vuoto` | progetto senza testi, firma in eredità | B-T1, D-T6 |
| `fx_tre_testi` | tre elementi, ruoli diversi, timing misto | B-T2…B-T9 |
| `fx_clip_eterogenee` | 544×544, 448×672, 720×1280 | C-T1, C-T7 |
| `fx_clip_corta` | sorgente 4,0 s con out richiesto 6,0 s | C-T3 |
| `fx_transizioni` | due scene con dissolvenza 0,4 s | C-T5 |
| `fx_firma_assente` | `firma_id` non presente in libreria | D-T4 |
| `fx_firma_alterata` | file con hash diverso dal registrato | D-T5 |
| `fx_import_piatto` / `fx_import_annidato` | stesso contenuto, due forme | B-T12 |

Le fixture sono **sintetiche**: nessun asset reale, nessun dato privato, nessuna firma
istituzionale copiata (si usa un file di prova con hash noto e diverso).

## 4. Requisiti per ogni consegna futura

Tratti dal §10 del documento ufficiale; qui resi operativi.

| # | Requisito | Verifica |
|---|---|---|
| 1 | Branch creato **dal tag** della baseline | `git merge-base --is-ancestor <tag> HEAD` |
| 2 | Build del frontend inclusa nel pacchetto | presenza di `dist/` e impronta dichiarata |
| 3 | `SHA256SUMS` + manifest con conteggio atteso | `shasum -a 256 -c` e conteggio = atteso |
| 4 | Preflight **non distruttivo** | eseguito su copia, nessuna scrittura sul DB reale |
| 5 | Backup **bloccante** prima di ogni scrittura | lo script esce se il backup fallisce |
| 6 | `.venv`, asset e dati **preservati** | impronte prima/dopo; nessuna rimozione |
| 7 | Nessun rinnovo automatico delle dipendenze | diff dei requisiti vuoto salvo autorizzazione |
| 8 | Rollback sicuro | `--rollback` provato in sandbox, ripristino dati solo con backup verificato |
| 9 | Dry-run delle migrazioni per progetto | report per progetto, nessuna scrittura |
| 10 | Nuova baseline **solo** dopo collaudo Mac e accettazione del PO | nessun tag creato in questa fase |

## 5. Formato del rapporto di collaudo (per ogni consegna)

```
1. Identità: versione, commit, tag di partenza, impronte del pacchetto
2. Cosa è cambiato: requisiti toccati (ID) e file
3. Prove: tabella ID · comando · esito · durata · artefatto
4. Regressioni: numero FAIL rispetto alla baseline, elenco dei nuovi
5. Integrità: hash firma, DB, asset, tre Reel
6. Anomalie residue: elenco con gravità e stato
7. Dichiarazioni: cosa NON è stato provato e perché
```

Il punto 7 è obbligatorio: un rapporto che non dichiara i propri limiti non è accettabile.

## 6. Piano per l'installer (progetto, non esecuzione)

* **Preflight**: rileva macOS e versione, architettura, interprete, spazio, esistenza di
  `ffmpeg`/`ffprobe`, presenza di `.venv`, versione del DB, hash della firma. Nessuna scrittura.
* **Backup bloccante**: DB + firma + asset minimi in archivio con hash; se fallisce, stop.
* **Applicazione**: file nuovi, file sostituiti con copia di sicurezza, build frontend.
* **Diagnostica**: eseguita dal **codice nuovo** (A.1) in sola lettura.
* **Verifica**: manifest, health, prova di apertura GUI, hash firma.
* **Rollback**: ripristino del codice; dati solo su richiesta esplicita e con backup verificato.
* **Report**: file di esito con PASS/FAIL/WARN/SKIP e i limiti dichiarati.

Nessuno di questi passi è stato eseguito in questa fase.
