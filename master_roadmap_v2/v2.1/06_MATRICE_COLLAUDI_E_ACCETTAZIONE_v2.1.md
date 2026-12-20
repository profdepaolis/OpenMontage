# 06 — MATRICE DEI COLLAUDI E CRITERI DI ACCETTAZIONE v2.1

**Formato obbligatorio**: requisito → test → evidenza → soglia → ambiente → esito.
**Esiti ammessi**: `PASS` · `FAIL` · `ERROR` · `SKIP` · `NOT_TESTED`. **Un test saltato non è un PASS.**
**Ambienti**: `S` sandbox Linux · `M` Mac Intel macOS **15.8.1** x86_64 · `F` fixture sintetiche.

---

## 1. Stato di riferimento (non un risultato di oggi)

| Voce | Valore | Nota |
|---|---|---|
| Suite sandbox 3.7.5.2 | **628 PASS · 92 FAIL · 8 ERROR · 33 SKIP** | FAIL/ERROR **preesistenti**; 8 ERROR da `test_qc_logo_payoff.py` e `ffprobe` assente |
| Collaudo reale PO (3.7.5.2) | aggiornamento **69 PASS / 0 FAIL / 7 WARN**; installazione **35 PASS / 0 FAIL** | macchina reale, con `ffprobe` |
| Regola di non regressione | i nuovi FAIL devono essere **zero**; il conteggio dei FAIL non può crescere | criterio duro |

## 2. Test per area (con soglie)

### 2.1 Integrità (§9, area Integrità)

| Test | Evidenza | Soglia | Amb. |
|---|---|---|---|
| I-T1 hash asset istituzionale | `shasum -a 256` del file | `d7d6ebae…52b2` **identico** | S,M |
| I-T2 DB, progetti, revisioni | impronte prima/dopo; `PRAGMA integrity_check` | nessuna differenza; `ok` | M |
| I-T3 tre Reel | impronte di `prj_5a32d5e07a` (rev.100), `prj_4775e0f274` (rev.6), `prj_0614530f2c` | invariate | M |
| I-T4 backup e rollback | archivio verificato + ripristino su copia | 0 FAIL; rollback dimostrato senza perdita di dati correnti | M |
| I-T5 nessun TTS imprevisto | log di rete e registro chiamate | **zero** chiamate senza conferma | S,M |
| I-T6 pacchetto e manifest | `shasum -a 256 -c`, conteggio righe | verifica completa; righe = file attesi | S |

### 2.2 Modulo A

| Test | Evidenza | Soglia |
|---|---|---|
| A-T1 diagnostica con codice nuovo | log con `versione_diagnosi` | versione = pacchetto in prova |
| A-T2 schema prima/dopo | report delle tre fixture | ogni campo `identico/cambiato/non_confrontabile(motivo)` |
| A-T3 falso reimport | fixture 0 testi | nessun avviso; con 3 testi senza stile → avviso con elenco |
| A-T4 manifest vuoto | manifest senza righe | **errore bloccante** |
| A-T5 interprete | `/api/health` da `.venv` e da sistema | `sys.executable/prefix/base_prefix` distinti e corretti |
| A-T6 revisioni distinte | export, modifica, riapertura | export «fresco», corrente ≠ generazione mostrati |
| A-T7 salvataggi identici | doppio salvataggio senza modifiche | **nessuna** nuova revisione |
| A-T8 provider | GUI + log | etichetta coerente con `ai_engine/adapters_cli.py`; nessuna chiamata |
| A-T9 pulsante firma in eredità | progetto nuovo | pulsante attivo, nessuna doppia revisione |
| A-T10 funzioni non implementate | schermata transizioni | voci **disabilitate** con «Non ancora disponibile» (Q4) |

### 2.3 Modulo B

| Test | Evidenza | Soglia |
|---|---|---|
| B-T1 «Nuovo testo» | screenshot + impronta | editor aperto, cursore nel contenuto, nessun segnaposto fuori dall'editor |
| B-T2 contenuto editabile | pixel render + JSON | testo scritto compare **nei pixel** |
| B-T3 salva/chiudi | elenco elementi | una sola voce, ID stabile |
| B-T4 annulla | impronta | identica all'apertura |
| B-T5 ripristino eredità | provenienza per campo | `origine: preset`, nessun default inventato |
| B-T6 un elemento = un layer | comando FFmpeg | **un** disegno per elemento |
| B-T7 contrasto negato | render | nessun velo/gradiente/spostamento imposto; segnalazione presente |
| B-T8 motion | sequenza di frame | l'effetto esiste; nessun preset «solo nome» |
| B-T9 template | applica/disapplica | override conservati; logo originale; versione immutata |
| B-T10 timing relativo | cambio durata scena | testo a 1,2 s dall'inizio |
| B-T11 timing assoluto | cambio durata scena | testo non si sposta |
| B-T12 import piatto/annidato | due file equivalenti | stesso piano; conflitti elencati; `false/0/""` preservati |
| B-T13 legacy `SPEC_JSON_3.7.5.2` | import su fixture | nessuna reimportazione forzata |
| B-T14 equivalenza anteprima/master | confronto misurato | posizione ≤ 1 px a 1080; font identico; timing ≤ 1 frame; ΔE ≤ 1,5 |
| B-T15 fallback esplicito | interruttore adattatore | motivo dichiarato in GUI e nel piano; `engine_effettivo = nativo` |

### 2.4 Modulo C

| Test | Evidenza | Soglia |
|---|---|---|
| C-T1 Fill/Fit/Blur | frame + scheda | fill/blur senza barre nere; fit con barre **dichiarate** |
| C-T2 trasformazioni | hash asset + render | asset invariato, render aggiornato |
| C-T3 OUT oltre sorgente | tentativo | **blocco** con opzioni (trim, durata, freeze, loop) |
| C-T4 velocità | durata misurata | coerente con la formula; audio secondo la scelta (Q5) |
| C-T5 freeze | durata dichiarata | nessun allungamento implicito |
| C-T6 transizioni | comando + frame di giunzione | `xfade` presente; anteprima = master; fade = 0 → nessuna dissolvenza |
| C-T7 scheda tecnica | `ffprobe` | risoluzioni, fps, durata, upscale corretti |
| C-T8 provenienza | Vault + manifest | ogni clip ha classe e strumento; nessuna classificazione automatica |
| C-T9 timeline | GUI + piano | una sola base temporale; conflitti segnalati |

### 2.5 Modulo D

| Test | Evidenza | Soglia |
|---|---|---|
| D-T1 hash istituzionale prima/dopo ogni prova | `shasum` | invariato |
| D-T2 approvazione variante | libreria | nuova versione, **ufficiale intatto** |
| D-T3 promozione | tentativo | funzione **disattivata** con motivo (Q3) |
| D-T4 percorso Prepara→Genera | log | 0 chiamate in preparazione; conferma esplicita prima della sintesi |
| D-T5 voci disponibili | catalogo | solo voci realmente configurate; profili risolti |
| D-T6 avviso 3 bozze | dialogo | avviso + costi, **nessun blocco** |
| D-T7 libreria/versioni/import | GUI | ID stabile, versione immutabile, hash verificato |
| D-T8 snapshot e default | due Reel (uno vecchio, uno nuovo) | vecchio invariato; nuovo con la nuova predefinita (Q6) |
| D-T9 archivio | GUI + file | manuale, reversibile, nessuna cancellazione; avviso solo in progetti aperti e libreria (Q7) |
| D-T10 duplicazione | dialogo | due vie; time-stretch solo su conferma (Q5); originale conservato |
| D-T11 Mixer | GUI + mix | ID/versione/hash, stato, origine, posizione, volume, fade, ducking, ascolto isolato |
| D-T12 durata/coda | tentativo di firma troppo lunga | **scelta esplicita**, nessun taglio silenzioso |
| D-T13 `firma_id` assente | piano + render | **blocco** con tre rimedi; nessun ripiego all'istituzionale |
| D-T14 `firma_id` con hash diverso | piano | blocco «asset alterato» |
| D-T15 ascolto e finale coerenti | confronto audio + manifest | il file scelto è udibile e dichiarato nel manifest |

### 2.6 Master, regressioni, Mac Intel

| Test | Evidenza | Soglia |
|---|---|---|
| M-T1 identità e safe area | frame campionati | payoff esatto «The Art of Being»; logo originale; nessun testo fuori safe area |
| M-T2 parametri del master | `ffprobe` | 1080×1920, **25,000 s**, 625 frame, 25 fps, H.264/AAC |
| M-T3 audio | misura loudness | **target** −14 LUFS, true peak ≤ −1 dBTP; confronto con l'evidenza del Teaser 02 (−14,5 LUFS, −1,4 dBTP) **senza** assumerla come target |
| M-T4 nessun frame nero involontario | scansione frame | zero eccezioni non dichiarate |
| R-T1…R-T3 tre Reel | apertura in sola lettura + impronte | nessuna modifica, nessuna reimportazione |
| R-T4 suite completa | esito pytest | FAIL ≤ 92 (baseline sandbox), nessun nuovo FAIL |
| R-T5 installer su copia isolata | esito script | 0 FAIL; rollback provato; `.venv`/asset intatti |
| R-T6 prestazioni Mac | tempi, RAM, spazio | misurati e registrati; nessuna soglia inventata, solo confronto con la baseline |

## 3. Criteri di accettazione globali (una fase è accettata solo se tutti valgono)

1. **Zero regressioni**: R-T1…R-T5 verdi; impronte di firma, DB, progetti invariate.
2. **Nessuna dipendenza obbligatoria nuova**; componenti opzionali disattivabili.
3. **Un solo percorso di disegno per elemento**; **un solo resolver** per la firma.
4. **Fallback esplicito**: ogni degrado è scritto in GUI e nel piano con il motivo.
5. **Prove misurabili**: ogni requisito ha un test che fallisce prima e passa dopo.
6. **Consegna conforme** ai 13 requisiti di `v2.1/05` §5.
7. **Nessun test saltato chiamato PASS**; i limiti dichiarati.
8. **Documentazione con tracciabilità** (`v2.1/02`) aggiornata.

## 4. Verifica della consegna (checklist per ogni pacchetto)

| # | Controllo | Comando / prova | Esito |
|---|---|---|---|
| 1 | branch dal tag | `git merge-base --is-ancestor <tag> HEAD` | |
| 2 | build frontend inclusa | presenza `dist/` e impronta | |
| 3 | pacchetto = commit | confronto file per file | |
| 4 | `SHA256SUMS` + manifest | `shasum -a 256 -c`; conteggio = atteso | |
| 5 | prova sull'archivio esatto | estrazione in cartella vergine | |
| 6 | preflight non distruttivo | su copia, nessuna scrittura reale | |
| 7 | backup bloccante | script esce se il backup fallisce | |
| 8 | `.venv`/asset/dati/credenziali | impronte prima/dopo | |
| 9 | nessun rinnovo dipendenze | diff dei requisiti vuoto | |
| 10 | rollback | prova su copia | |
| 11 | dry-run migrazioni | report per progetto, nessuna scrittura | |
| 12 | rapporto con limiti dichiarati | §5 di `09` v2.0 | |

## 5. Limiti dichiarati di questa matrice

* **Nessun test è stato eseguito** in questa fase: la matrice è un progetto, non un esito.
* I test `M-*` e la parte `R-T5/R-T6` richiedono il **Mac Intel con 15.8.1** e un'autorizzazione separata.
* Le fixture sono sintetiche; nessun asset reale, nessuna firma copiata, nessun dato privato.
* Le tolleranze di `05` §4 v2.0 sono proposte motivate, da confermare dopo le prime misure reali.
