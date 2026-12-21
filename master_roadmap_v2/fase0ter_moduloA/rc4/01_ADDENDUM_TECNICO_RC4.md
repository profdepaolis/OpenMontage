# Addendum tecnico RC4 — correzione della selezione degli strumenti diagnostici

**Release**: KORA Studio Light **3.7.5.3** (stessa release; RC4 è un correttivo dell'installer)
**Commit**: `4e59a52` — ramo `arena/36db4987-openmontage` (le correzioni sono in `fd47b20`, l'aspettativa di una prova RC3 in `4e59a52`)
**Pacchetto ufficiale**: `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc4.zip`
**Byte**: 3 898 206 · **SHA-256**: `710a468cd6ffcb74b0d8fdb0ea0fa01706bda97c5a356efd0c825b8f4a085906`
**Data**: 2026-11-19 · **Ambito**: circoscritto all'installer e alle prove; nessuna funzione nuova.

---

## 1. Il difetto, come si è manifestato

Il collaudo reale su Mac Intel (macOS 15.8.1, x86_64, Python 3.12.10) della RC3 ha prodotto,
nella verifica preventiva, **29 PASS · 1 FAIL · 2 WARN**, con tre FAIL dentro il collaudo della firma:

```
FAIL  firma attiva + voce spenta
FAIL  ascolto isolato della firma
FAIL  durata della firma nell'outro
protocollo kora-collaudo-firma/1 · versione 3.7.5.2 → 16 PASS · 3 FAIL
```

Quei tre FAIL non erano un difetto del motore: era **il vecchio strumento** a essere stato eseguito.
L'installer chiamava

```bash
collaudo_firma "$CARTELLA/tools/collaudo_3752/collaudo_firma_3752.py"
```

e la funzione `collaudo_firma` cercava `collaudo_firma_3753.py` **nella stessa directory del
percorso ricevuto** (`$CARTELLA/tools/collaudo_3752/`), dove il nuovo strumento non c'è. Il 3753 sta in
`app/tools/collaudo_3753/` dentro il pacchetto e in `$CARTELLA/tools/collaudo_3753/` dopo
l'applicazione. Il vecchio esisteva, quindi la ricerca «riusciva» — e il collaudo sbagliato passava
inosservato: nessun errore, solo tre FAIL attribuiti al prodotto.

Lo stesso schema colpiva la diagnosi tipografica: eseguita la versione **3.7.5.2**, non applicava la
classificazione MAC-06 e continuava a segnalare *tre progetti da reimportare* con zero testi senza
stile.

---

## 2. Le correzioni (tutte nell'installer, più la versione dichiarata negli strumenti)

### C1 — Una sola risoluzione: `risolvi_strumento`

```bash
risolvi_strumento() { # relativo [nome-piatto] [preferenza: pacchetto|installazione]
```

Ordine dichiarato, mai casuale:

| preferenza | ordine dei candidati |
|---|---|
| `pacchetto` (verifica preventiva, diagnosi «prima») | `$SORGENTE/app/tools/<rel>` → `$SORGENTE/tools/<rel>` → `$SORGENTE/collaudo/<piatto>` → `$COLLAUDO_DIR/...` → installazione → cartella dello script |
| `installazione` (controlli «dopo») | `$CARTELLA/tools/<rel>` → `$CARTELLA/collaudo/<piatto>` → `$CARTELLA/collaudo_3.7.5.2/<piatto>` → `$COLLAUDO_DIR/...` → pacchetto → cartella dello script |

Ogni percorso restituito è **assoluto** (`cd` + `pwd`), non una stringa costruita a mano.

### C2 — La verifica preventiva estrae il pacchetto

`--verifica` chiama `assicura_sorgente || true` prima della sezione 9: se è stato dato `--da-zip`
(o c'è lo ZIP accanto allo script) il pacchetto viene estratto e gli strumenti 3.7.5.3 si eseguono
**dal pacchetto**, anche su un'installazione che non li contiene ancora. `prepara_sorgente` è
diventata idempotente e silenziabile (`SILENZIOSO=1` + `esito_se_verbose`), così l'estrazione di
servizio non aggiunge righe al rapporto.

### C3 — Dopo l'applicazione si usano gli strumenti installati

I controlli «dopo» chiedono `preferenza="installazione"`: la diagnosi tipografica, la diagnosi della
firma e il collaudo della firma (che passa `installazione` come secondo argomento) girano sul codice
appena sostituito, con lo strumento che sta **in quella installazione**.

### C4 — Niente ripiego silenzioso

`richiedi_strumento` non restituisce più il percorso su stdout: lo scrive in una variabile indicata
dal chiamante.

```bash
richiedi_strumento() { # variabile relativo piatto descrizione [preferenza]
  ...
  esito FAIL "Strumento di collaudo richiesto e non trovato: $descrizione" \
        "cercato «$rel» nel pacchetto, nell'installazione e accanto allo script · nessun ripiego al 3.7.5.2"
```

Il motivo è concreto ed è stato misurato: chiamata dentro `$( … )`, la funzione girava in una
**subshell**; la riga FAIL finiva negli esiti ma il contatore `FAIL` del processo principale no, e
l'installer usciva con **2** («PASS con avvisi») invece di **1**. La prova
`test_strumento_mancante_e_un_errore_esplicito` misura esattamente questo (`returncode == 1`).

Resta un solo strumento legittimamente 3.7.5.2 — `diagnosi_firma_3752.py` — perché è l'unico non
aggiornato, e lo dichiara (`VERSIONE_STRUMENTO = "3.7.5.2"`).

### C5 — MAC-06 applicata davvero

La diagnosi tipografica eseguita in verifica preventiva è ora `diagnosi_progetti_tipografia.py`
versione **3.7.5.3**: regola `perdita_effettiva > 0`, quattro categorie, `da_reimportare` vuoto sui
tre progetti storici. Prova A/B sullo stesso database, in `evidenze/16_ab_regola_tipografia.json`:

| strumento | regola | `da_reimportare` |
|---|---|---|
| 3.7.5.2 | qualunque testo senza stile | `prj_4775e0f274` |
| 3.7.5.3 | `perdita_effettiva > 0` | *(nessuno)* — `prj_4775e0f274` = `stile_ereditato`, `prj_0614530f2c` = `assenza_intenzionale` |

### C6 — Percorso, versione, SHA-256 di ciò che è stato eseguito

`registra_strumento` scrive una riga in `strumenti_eseguiti.tsv`
(`ruolo ⇥ percorso assoluto ⇥ versione ⇥ sha256`), la stampa nel log e la riporta nel riepilogo. Il
file viene conservato nelle evidenze e il rapporto JSON contiene l'array `strumenti_eseguiti`. La
versione è quella **dichiarata** dallo strumento (`VERSIONE_STRUMENTO`), non quella del pacchetto:

| strumento | versione dichiarata |
|---|---|
| `tools/collaudo_3753/collaudo_firma_3753.py` | 3.7.5.3 |
| `tools/collaudo_3753/diagnosi_progetti_tipografia.py` | 3.7.5.3 |
| `tools/collaudo_3753/confronta_rapporti.py` | 3.7.5.3 |
| `tools/collaudo_3752/diagnosi_firma_3752.py` | 3.7.5.2 (unico non aggiornato) |

### C7 — La cartella dello script non «presta» strumenti

`QUI_SCRIPT` conta come sorgente solo se **è** un pacchetto (`VERSIONE` + `app/`). Senza questa
condizione un repository accanto allo script avrebbe potuto coprire l'assenza dello strumento: è la
stessa sostituzione silenziosa della C4, solo con un'altra forma. La prova sul pacchetto senza
strumenti lo ha verificato (lo faceva davvero, prima di questa correzione).

---

## 3. Che cosa **non** è cambiato

* nessuna funzione nuova: le modalità (`--verifica`, `--applica`, `--migra`, `--collaudo`,
  `--rollback`) e le opzioni restano quelle della RC3;
* nessun file del motore applicativo toccato (`kora_studio/core/firma_resolver.py`,
  `kora_studio/agents/{director,mixer,sonic_signature}.py` intatti);
* firma sonora, `.env`, `config.yaml`, `kora_data` mai scritti; backup stabile 3.7.5 mai toccato;
* codici di uscita invariati (0/1/2/3) e contratto del riepilogo invariato — ora rispettato anche nel
  caso «strumento mancante»;
* evidenze persistenti, `trap EXIT`, rollback: identici alla RC3. Si aggiunge solo
  `strumenti_eseguiti.tsv`.

---

## 4. Prove eseguite (questa macchina: Linux, nessun macOS)

| prova | comando | esito |
|---|---|---|
| sei prove d'integrazione sull'installer vero | `pytest tests/kora_studio/test_rc4_installer_strumenti.py` | **6 PASS** |
| 16 prove RC3 (nessuna regressione) | `pytest tests/kora_studio/test_rc3_mac.py test_rc3_tipografia.py` | **16 PASS** |
| pacchetto contro il commit | `verifica_pacchetto.py --commit 4e59a52` | `ok: true` · 1006/1006 file identici · 0 file estranei · manifest 1035 · somme 1034 |
| intera suite, confronto per identità | `pytest tests -q` su `eab4786` e su `340d5f9` | RC3 **188 F · 3234 P · 195 S · 20 E** / RC4 **189 F · 3239 P · 195 S · 20 E**: l'unica differenza era una prova dell'installer, spiegata in §6 |
| copia isolata (RC3) | `prova_copia_isolata_3753.sh --zip …_rc4.zip` | **19 PASS · 0 FAIL** |
| verifica preventiva su destinazione RC2 senza il 3753 | `--verifica --da-zip` | PASS 25 · FAIL 0 · WARN 7 · uscita **2** |
| applicazione su copia della stessa destinazione | `--applica --no-avvio --sì --porta 8021` | PASS 56 · FAIL 1 · WARN 14 · uscita **1** |

Il FAIL dell'applicazione è **d'ambiente e dichiarato**: il database finto della prova non ha la
colonna `preferences_json`, quindi la prova «ciclo migrazione su copia» del collaudo
dell'installazione fallisce (`no such column: preferences_json`). Non è una regressione: la stessa
riga fallisce identica con la RC3, ed è la ragione per cui la diagnosi della firma 3.7.5.2 emette i
suoi WARN in questo ambiente. Sul Mac, dove il database è quello reale, la colonna c'è.

**Nessun collaudo Mac Intel è stato eseguito qui** e nessun esito Mac è dichiarato.

---

## 5. Una prova della RC3 ha cambiato aspettativa (e perché)

L'intera suite è stata eseguita due volte, sugli stessi interpreti e dipendenze: su `eab4786` (RC3) e
sulla RC4. Il confronto per identità ha trovato **una sola** differenza oltre alle sei prove nuove:

```
tests/kora_studio/test_moduloA_v22.py::test_la_diagnosi_prima_usa_il_codice_del_pacchetto_nuovo
```

Quella prova verificava l'*ordine* di ricerca: `tools/collaudo_3753/diagnosi_progetti_tipografia.py`
doveva comparire **prima** di `tools/collaudo_3752/diagnosi_progetti_tipografia.py`. Era un modo
indiretto di dire «non ripiegare sul vecchio» — ma il vecchio percorso adesso non compare affatto,
perché il ripiego è stato rimosso: la prova falliva cercando una stringa che non deve più esistere.

L'aspettativa è stata aggiornata (commit `4e59a52`) a un invariante **più forte**, non più debole:

```python
assert "tools/collaudo_3752/diagnosi_progetti_tipografia.py" not in testo
```

Nessuna prova è stata disattivata, saltata o resa vuota: se qualcuno reintroducesse il ripiego, quella
riga fallisce. Il file `test_moduloA_v22.py` passa intero (9 prove). Conteggi attesi dopo la
correzione: **188 FAIL · 3240 PASS** (3234 + 6 prove RC4 nuove + la prova tornata verde), cioè gli
stessi FAIL della RC3.

## 6. Limiti e ciò che resta da fare (al PO)

1. `collaudo_firma_3753.py` livello A resta una prova *di motore*: il livello B (asset autentico)
   resta `NOT_TESTED` con uscita 2 ed è dichiarato tale.
2. Le sei prove d'integrazione girano su Linux: riproducono la **struttura** dello ZIP e dell'RC2,
   non il sistema operativo. La conferma su macOS 15.8.1 spetta al collaudo del PO
   (`03_PROCEDURA_COLLAUDO_MAC_RC4.md`).
3. Nessuna dichiarazione di superamento: il giudizio sul collaudo Mac è del Product Owner.
