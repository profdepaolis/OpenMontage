# Evidenze RC4 — elenco, che cosa prova ciascun file, come si rifà

Cartella: `master_roadmap_v2/fase0ter_moduloA/rc4/evidenze/`.
Tutti i file sono prodotti da esecuzioni reali su questa macchina (Linux), **non** da esecuzioni su
macOS: nessun esito Mac è dichiarato.

## 1. Contenuto

| # | file | che cosa prova |
|---|---|---|
| 01 | `01_pytest_rc4_rc3.xml` · `01_pytest_rc4_rc3.txt` | 22 prove: le 6 nuove d'integrazione + le 16 della RC3 (13 MAC + 3 tipografia). Nessuna regressione dai rename e dalla risoluzione unica |
| 02 | `02_verifica_pacchetto_rc4.json` | lo ZIP corrisponde al commit `4e59a52`: 1006 file identici, 0 diversi, 0 file estranei; manifest 1035 righe ok; `SHA256SUMS` 1034 righe ok |
| 03 | `03_prova_copia_isolata_RC4.json` | la prova della copia isolata sul pacchetto ufficiale: 19 controlli, 19 PASS, 0 FAIL |
| 04 | `04_commit_RC4.txt` · `04_diff_RC4.patch` | i due commit della RC4 e il diff integrale da `eab4786` a `4e59a52` (installer, quattro strumenti, una prova aggiornata, sei prove nuove) |
| 05 | `05_strumenti_eseguiti_verifica.tsv` | PRE: percorso assoluto, versione e SHA-256 dei 3 strumenti eseguiti dal **pacchetto** |
| 06 | `06_strumenti_eseguiti_applica.tsv` | POST: i 10 strumenti eseguiti, con i controlli «dopo» presi dall'**installazione** |
| 07 | `07_esiti_verifica.txt` | PRE: 25 PASS · 0 FAIL · 7 WARN, riga per riga |
| 08 | `08_esiti_applica.txt` | POST: 56 PASS · 1 FAIL · 14 WARN, riga per riga |
| 09 | `09_tipografia_verifica_RC4.json` | MAC-06 applicata: `regola_da_reimportare = "perdita_effettiva > 0"`, `da_reimportare: []`, tre progetti classificati `con_stile` / `stile_ereditato` / `assenza_intenzionale` |
| 10 | `10_collaudo_firma_verifica_RC4.json` | il collaudo della firma in verifica preventiva è il **3.7.5.3**: protocollo `kora-collaudo-firma/3`, 19 PASS · 0 FAIL, `strumento: collaudo_firma_3753.py`, `codice_uscita: 0` |
| 11 | `11_rapporto_verifica_RC4.json` | evidenze della verifica: conteggi, codice di uscita, array `strumenti_eseguiti` |
| 12 | `12_rapporto_applica_RC4.json` | evidenze dell'applicazione: conteggi, codice di uscita, array `strumenti_eseguiti` |
| 13 | `13_collaudo_installazione_applica.json` | collaudo dell'installazione dopo l'applicazione: 33 PASS · 1 FAIL · 2 NOT_TESTED, con il solo FAIL d'ambiente (`preferences_json`) |
| 14 | `14_log_verifica.txt` · `15_log_applica.txt` | transcript integrale delle due esecuzioni (righe «strumento ·» comprese) |
| 16 | `16_ab_regola_tipografia.json` | A/B sullo stesso database: il 3.7.5.2 segnala `prj_4775e0f274` da reimportare, il 3.7.5.3 lo classifica `stile_ereditato` e non chiede nulla |
| 17 | `17_suite_intera_RC4.txt` | l'intera suite `tests/` sulla RC4: conteggi finali e comando |
| 18 | `18_confronto_suite_intera.json` | confronto per identità dell'intera suite fra RC3 (`eab4786`) e RC4: un solo scarto — una prova dell'installer — e la correzione dell'aspettativa al commit `4e59a52` |

Le sei prove d'integrazione (file `tests/kora_studio/test_rc4_installer_strumenti.py`):

| prova | che cosa misura |
|---|---|
| `test_verifica_preventiva_esegue_il_collaudo_3753_del_pacchetto` | PRE: `collaudo_firma_3753.py` dal pacchetto, versione 3.7.5.3, SHA-256 a 64 caratteri, **nessun** `collaudo_firma_3752.py`; rapporto `…-firma/3` con 19 PASS |
| `test_verifica_preventiva_applica_la_classificazione_mac06` | PRE: diagnosi tipografica 3.7.5.3 dal pacchetto, `da_reimportare == []`, quattro categorie presenti per ogni progetto |
| `test_il_vecchio_strumento_vedrebbe_da_reimportare_e_il_nuovo_no` | A/B causale: la differenza è nella **regola**, non nei dati |
| `test_applicazione_usa_gli_strumenti_dell_installazione` | POST: «dopo» dall'installazione, ferita la seconda volta sull'installazione, `--no-avvio` rispettato, contratto dei codici di uscita |
| `test_strumento_mancante_e_un_errore_esplicito` | pacchetto senza `collaudo_3753/` ⇒ FAIL «Strumento di collaudo richiesto e non trovato» e uscita **1** |
| `test_installer_non_passa_piu_il_vecchio_collaudo` | guardia sul testo: il corpo di `collaudo_firma()` non cita più il 3.7.5.2 |

## 2. Le prove in una riga (riproducibili)

```bash
# 1. le prove d'integrazione (6) e le prove RC3 (16)
.venv/bin/python -m pytest tests/kora_studio/test_rc4_installer_strumenti.py \
    tests/kora_studio/test_rc3_mac.py tests/kora_studio/test_rc3_tipografia.py -v

# 2. il pacchetto corrisponde al commit
.venv/bin/python tools/collaudo_3753/verifica_pacchetto.py \
    --zip /tmp/build_rc4b/KORA_3.7.5.3_aggiornamento_macOS_Intel_rc4.zip --commit 4e59a52

# 3. copia isolata, con il pacchetto esplicito
bash tools/collaudo_3753/prova_copia_isolata_3753.sh \
    --zip /tmp/build_rc4b/KORA_3.7.5.3_aggiornamento_macOS_Intel_rc4.zip
```

Esiti misurati: **22 passed** · `ok: true` (1006/1006) · **19 PASS · 0 FAIL**.
In più, il confronto per identità dell'intera suite (`18`): gli stessi FAIL della RC3, meno quello
spiegato e corretto.

## 3. Che cosa *non* è provato qui

* macOS 15.8.1 / Mac Intel: nessuna esecuzione. La procedura per il PO è in
  `03_PROCEDURA_COLLAUDO_MAC_RC4.md`;
* la firma sonora **autentica** (livello B): resta `NOT_TESTED`, uscita 2, come nella RC3 — il
  collaudo di livello A prova il motore con la costante sostituita nel solo processo di prova;
* il backend in esecuzione e le chiamate ai provider: fuori mandato, nessuna chiamata eseguita.

## 4. Cifre del pacchetto ufficiale

| voce | valore |
|---|---|
| nome | `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc4.zip` |
| byte | 3 898 206 |
| SHA-256 | `710a468cd6ffcb74b0d8fdb0ea0fa01706bda97c5a356efd0c825b8f4a085906` |
| commit di build | `4e59a52` |
| file nel pacchetto | 1034 + manifest |
| voci dell'archivio | 1136 (cartella compresa) |
| verifica rifatta sul commit finale `fc779ba` | `ok: true`, 1006/1006 identici, 0 file estranei |
| verifica contro il commit | 1006 file identici, 0 diversi, 0 estranei |
