# Matrice PRE / POST — quale strumento esegue l'installer, e con quale esito

Due esecuzioni reali dell'installer RC4 (`4e59a52`) su una **destinazione RC2 ricostruita**: database
con i tre progetti storici del Mac, `tools/collaudo_3752/` presente, `tools/collaudo_3753/`
**assente**. È la condizione in cui il difetto si manifestava.

* PRE = `--verifica --cartella … --da-zip …_rc4.zip` → `PASS 25 · FAIL 0 · WARN 7` · uscita **2**
* POST = `--applica --no-avvio --sì --porta 8021 --cartella … --da-zip …_rc4.zip` → `PASS 56 · FAIL 1 · WARN 14` · uscita **1**

Evidenze: `evidenze/05_strumenti_eseguiti_verifica.tsv`, `evidenze/06_strumenti_eseguiti_applica.tsv`,
`evidenze/07_esiti_verifica.txt`, `evidenze/08_esiti_applica.txt`, `evidenze/14_log_verifica.txt`,
`evidenze/15_log_applica.txt`.

## 1. Strumento eseguito, per ruolo

«origine» = dove l'installer è andato a prenderlo: **P** = pacchetto estratto (`$SORGENTE`),
**I** = installazione (`$CARTELLA`), **C** = cartella di collaudo (`$COLLAUDO_DIR`).

| fase | ruolo nel log | origine | percorso (relativo alla radice indicata) | versione | SHA-256 | esito |
|---|---|---|---|---|---|---|
| PRE | diagnosi tipografica (verifica) | **P** | `app/tools/collaudo_3753/diagnosi_progetti_tipografia.py` | 3.7.5.3 | `70b37da243b6571325e4698ee9863d72d45a4ed95f9c912b293c10585f0fb1bd` | PASS |
| PRE | diagnosi firma (verifica) | **P** | `app/tools/collaudo_3752/diagnosi_firma_3752.py` | 3.7.5.2 | `062fc6031245365f17f3dc88cb9a9dfaa83cd67d2a549edc3d614b6e1a16bfbe` | WARN *ambiente* |
| PRE | collaudo firma (livello A) | **P** | `app/tools/collaudo_3753/collaudo_firma_3753.py` | 3.7.5.3 | `bcf19aa0ae4510661c8f863a73e61b92ed45b4a3acdf7588f3136d4dbda15ba6` | PASS (19/19) |
| POST | diagnosi tipografica (verifica) | **P** | `app/tools/collaudo_3753/diagnosi_progetti_tipografia.py` | 3.7.5.3 | `70b37da2…b1bd` | PASS |
| POST | diagnosi firma (verifica) | **P** | `app/tools/collaudo_3752/diagnosi_firma_3752.py` | 3.7.5.2 | `062fc603…bfbe` | WARN *ambiente* |
| POST | collaudo firma (livello A) | **P** | `app/tools/collaudo_3753/collaudo_firma_3753.py` | 3.7.5.3 | `bcf19aa0…5ba6` | PASS |
| POST | diagnosi tipografica (prima) | **P** | `app/tools/collaudo_3753/diagnosi_progetti_tipografia.py` | 3.7.5.3 | `70b37da2…b1bd` | PASS |
| POST | diagnosi firma (prima) | **P** | `app/tools/collaudo_3752/diagnosi_firma_3752.py` | 3.7.5.2 | `062fc603…bfbe` | WARN *ambiente* |
| POST | diagnosi tipografica (dopo) | **I** | `tools/collaudo_3753/diagnosi_progetti_tipografia.py` | 3.7.5.3 | `70b37da2…b1bd` | PASS |
| POST | confronto progetti prima/dopo | **P** | `app/tools/collaudo_3753/confronta_rapporti.py` | 3.7.5.3 | `85e1eda9fc07e9eb…` | PASS |
| POST | diagnosi firma (dopo) | **I** | `tools/collaudo_3752/diagnosi_firma_3752.py` | 3.7.5.2 | `062fc603…bfbe` | WARN *ambiente* |
| POST | collaudo firma (livello A) | **I** | `tools/collaudo_3753/collaudo_firma_3753.py` | 3.7.5.3 | `bcf19aa0…5ba6` | PASS |
| POST | collaudo dell'installazione | **P** | `app/tools/collaudo_3753/collaudo_installazione_3753.py` | 3.7.5.3 | `f5236a302abdca31…` | FAIL *ambiente* (33 PASS · 1 FAIL · 2 NOT_TESTED) |

Nessuna riga rimanda a `collaudo_firma_3752.py`: il vecchio collaudo **non viene più eseguito**.
L'unico 3.7.5.2 ammesso è `diagnosi_firma_3752.py`, che è dichiarato e non aggiornato.

## 2. Confronto con la RC3 (prima) sullo stesso scenario

| fase | RC3 (`eab4786`) | RC4 (`4e59a52`) |
|---|---|---|
| PRE · collaudo della firma | `$CARTELLA/tools/collaudo_3752/collaudo_firma_3752.py` → **16 PASS · 3 FAIL** (protocollo `kora-collaudo-firma/1`, versione 3.7.5.2) | `…/app/tools/collaudo_3753/collaudo_firma_3753.py` → **19 PASS · 0 FAIL** (protocollo `kora-collaudo-firma/3`, versione 3.7.5.3) |
| PRE · diagnosi tipografica | vecchio strumento, regola binaria → progetti «da reimportare» | `…/app/tools/collaudo_3753/diagnosi_progetti_tipografia.py`, MAC-06 → `da_reimportare: []` |
| POST · controlli «dopo» | strumenti cercati in `$CARTELLA/collaudo_3.7.5.2/`, vecchio collaudo possibile | strumenti cercati **prima** in `$CARTELLA/tools/collaudo_3753/` (installazione) |
| strumento assente | nessun FAIL: si eseguiva ciò che si trovava | **FAIL esplicito**, `exit 1` (prova `test_strumento_mancante_e_un_errore_esplicito`) |
| tracciamento | rapporto dello strumento, nessun elenco degli eseguiti | `strumenti_eseguiti.tsv` + campo `strumenti_eseguiti` nel rapporto delle evidenze |

## 3. Inventario degli esiti non-PASS (e perché non sono del prodotto)

### PRE — 7 WARN, 0 FAIL

| WARN | causa | del prodotto? |
|---|---|---|
| Sistema non macOS | questa macchina è Linux: l'installer lo dichiara | no, ambiente |
| ffmpeg assente · ffprobe assente | non installati in questa sandbox | no, ambiente |
| Firma ufficiale non trovata in questa cartella | la destinazione di prova non ha l'asset istituzionale | no, dati di prova |
| Nessun processo sulla porta 8020 | backend non avviato | no, atteso |
| Backup stabile 3.7.5 non trovato | non esiste in questa sandbox | no, ambiente |
| Diagnosi della firma (verifica) non riuscita | database finto senza colonna `preferences_json` | no, dati di prova |

Sette righe: `ffmpeg` e `ffprobe` occupano una riga della tabella ma sono **due** voci distinte.

### POST — 14 WARN, 1 FAIL

Alle precedenti si aggiungono: `Backend non avviato · richiesto --no-avvio` (**comportamento
richiesto**, non un difetto), `Firma ufficiale non presente in questa installazione`,
`Confronto della firma prima/dopo · rapporti di diagnosi mancanti` (conseguenza dei database finti).
L'unico FAIL è `Collaudo dell'installazione`, con dettaglio nel suo rapporto:
`progetto reale: ciclo migrazione su copia · no such column: preferences_json` — **ambiente**, non
prodotto: la stessa prova fallisce identica con il pacchetto RC3 sullo stesso database finto.

## 4. Contratto dei codici di uscita (verificato)

| esecuzione | conteggi | uscita attesa | uscita misurata |
|---|---|---|---|
| PRE | 25 PASS · 0 FAIL · 7 WARN | 2 | **2** |
| POST | 56 PASS · 1 FAIL · 14 WARN | 1 | **1** |
| pacchetto senza strumenti 3753 | FAIL «Strumento di collaudo richiesto e non trovato» | 1 | **1** (prima della correzione C4: 2) |

La regola misurata dai test è quella del riepilogo: `FAIL>0 → 1`, altrimenti `WARN>0 → 2`, altrimenti
`0`; `3` resta riservato alla migrazione rifiutata. Il test
`test_applicazione_usa_gli_strumenti_dell_installazione` confronta il codice del processo con quello
scritto in `codice_uscita.txt` e con i conteggi del rapporto.

## 5. Opzioni verificate una per una

| opzione | dove è provata | che cosa si è visto |
|---|---|---|
| `--verifica` | 3 test (`verifica_preventiva`), matrice §1 | strumenti dal pacchetto; nessuna scrittura in `kora_data` |
| `--applica` | `test_applicazione_…` | `VERSIONE` → 3.7.5.3; strumenti «dopo» dall'installazione |
| `--no-avvio` | stesso test | `WARN Backend non avviato · richiesto --no-avvio`, `Avvio saltato (--no-avvio)` |
| `--da-zip` | tutti | pacchetto estratto, `SORGENTE` usata per PRE |
| `--evidenze` | tutti | `strumenti_eseguiti.tsv`, `esiti.txt`, `rapporto_installer.json`, `codice_uscita.txt` |
| `--porta 8021` | POST | nessun contatto con la porta operativa 8020 |
| `--sì` | POST | nessuna domanda interattiva |
| `--collaudo` | `prova_copia_isolata_3753.sh` (19/19) | percorso `COLLAUDO_DIR` invariato |
| `--rollback` | `prova_copia_isolata_3753.sh` | VERSIONE torna 3.7.5.2, albero identico byte per byte |
| `--verifica` **senza** pacchetto | prova manuale (script copiato in una cartella vuota) | `FAIL Pacchetto non trovato` e due `FAIL Strumento di collaudo richiesto e non trovato` · uscita **1**: la verifica preventiva senza pacchetto non finge di funzionare |

Ultima riga in dettaglio: la verifica preventiva **richiede** il pacchetto, perché è dal pacchetto che
devono venire gli strumenti 3.7.5.3. Se nessuno ZIP è disponibile (`--da-zip` assente e nessun
`*_rc4.zip` accanto allo script), l'installer non ripiega sull'installazione: lo dichiara e si ferma.
Nell'uso reale il pacchetto c'è sempre — lo script sta dentro lo ZIP estratto.
