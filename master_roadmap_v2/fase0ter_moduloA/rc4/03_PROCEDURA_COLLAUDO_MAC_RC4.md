# Procedura di collaudo su Mac Intel — pacchetto RC4 (3.7.5.3)

Questa procedura sostituisce, per la sola parte «installer», quella della RC3. Non cambia nulla del
prodotto: serve a verificare che l'installer esegua **gli strumenti 3.7.5.3** e non i vecchi.

**Pacchetto**: `KORA_3.7.5.3_aggiornamento_macOS_Intel_rc4.zip`
**Byte**: 3 898 008
**SHA-256**: `bd7d3c141c33b43d5c94ae8dee32c55ca25b86fb15c652a29f2863edf0893d8c`
**Commit di build**: `fd47b20`

> Si lavora **sulla copia RC2 isolata**. L'installazione 3.7.5.2 originale non va toccata e non va
> fermata; la copia ascolta su una porta diversa (8021) e non avvia il backend (`--no-avvio`).

---

## 0. Integrità, prima di tutto

```bash
cd ~/Downloads
shasum -a 256 KORA_3.7.5.3_aggiornamento_macOS_Intel_rc4.zip
# atteso: bd7d3c141c33b43d5c94ae8dee32c55ca25b86fb15c652a29f2863edf0893d8c

rm -rf /tmp/kora_rc4 && mkdir -p /tmp/kora_rc4
unzip -q KORA_3.7.5.3_aggiornamento_macOS_Intel_rc4.zip -d /tmp/kora_rc4
cd /tmp/kora_rc4/KORA_3.7.5.3_aggiornamento_macOS_Intel_rc4

# impronte interne: devono passare tutte (SHA256SUMS) e il manifest deve essere coerente
shasum -a 256 -c SHA256SUMS | tail -3
```

Atteso dalla RC3 (misure comparabili): `SHA256SUMS` 1034/1034 · manifest 1035 righe. Un solo FAIL qui
significa pacchetto corrotto: fermarsi e rifare il download.

## 1. Verifica preventiva sulla copia isolata

```bash
bash aggiorna_kora_3.7.5.3.sh --verifica \
  --cartella "$HOME/Documents/Kora Studio Light (copia RC2)" \
  --da-zip "$PWD"/*_rc4.zip \
  --evidenze "$HOME/KORA_evidenze_RC4/verifica"
```

**Che cosa deve comparire nel log** (è il cuore della RC4). Tre righe «strumento · …», con questi
nomi di file e queste versioni:

| riga | file atteso | versione |
|---|---|---|
| diagnosi tipografica (verifica) | `…/app/tools/collaudo_3753/diagnosi_progetti_tipografia.py` | **3.7.5.3** |
| collaudo firma (livello A) | `…/app/tools/collaudo_3753/collaudo_firma_3753.py` | **3.7.5.3** |
| diagnosi firma (verifica) | `…/app/tools/collaudo_3752/diagnosi_firma_3752.py` | 3.7.5.2 *(unico non aggiornato, dichiarato)* |

In nessun punto deve comparire `collaudo_firma_3752.py`.
Il collaudo della firma deve riportare **protocollo `kora-collaudo-firma/3`, 19 PASS · 0 FAIL**
(nella RC3 erano 16 PASS e 3 FAIL, ed erano quelli del vecchio strumento).

Sulla tipografia deve comparire `Tipografia: tipografia a posto (nessuna perdita effettiva di stile)`
e **nessuna riga** «Da reimportare (stili persi prima della 3.7.5.2)». Se i tre progetti storici
ricompaiono, la diagnosi eseguita non è quella del 3.7.5.3: annotare percorso e versione dalla riga
«strumento ·» prima di ogni altra cosa.

Esiti attesi: **0 FAIL**; i WARN ammessi sono quelli d'ambiente elencati in
`02_MATRICE_PRE_POST_RC4.md` §3. Uscita attesa: **2** se ci sono WARN, **0** se non ce ne sono.
Uscita 1 = fermarsi: è un FAIL, non un avviso.

### Controllo delle evidenze (non basta lo schermo)

```bash
cd "$HOME/KORA_evidenze_RC4/verifica"
cat strumenti_eseguiti.tsv          # ruolo · percorso assoluto · versione · sha256
python3 - <<'PY'
import json
r = json.load(open("rapporto_installer.json", encoding="utf-8"))
for v in r["strumenti_eseguiti"]:
    print(v["versione"], v["percorso"][-55:], v["sha256"][:16] + "…")
PY
```

Atteso: le impronte `bcf19aa0ae451066…` (collaudo firma 3753) e `70b37da243b65713…` (diagnosi
tipografica 3753), identiche a quelle del pacchetto.

## 2. Applicazione sulla copia (porta 8021, nessun avvio)

```bash
bash aggiorna_kora_3.7.5.3.sh --applica --no-avvio --sì --porta 8021 \
  --cartella "$HOME/Documents/Kora Studio Light (copia RC2)" \
  --da-zip "$PWD"/*_rc4.zip \
  --evidenze "$HOME/KORA_evidenze_RC4/applica"
```

**Che cosa deve cambiare rispetto alla verifica preventiva.** Nelle righe «strumento ·» i controlli
**dopo** devono puntare **dentro la copia**, non nel pacchetto:

| riga | percorso atteso | versione |
|---|---|---|
| diagnosi tipografica (dopo) | `<copia>/tools/collaudo_3753/diagnosi_progetti_tipografia.py` | 3.7.5.3 |
| collaudo firma (livello A) — seconda occorrenza | `<copia>/tools/collaudo_3753/collaudo_firma_3753.py` | 3.7.5.3 |

e la riga `VERSIONE` della copia deve dire `3.7.5.3`.

Da verificare, in ordine:

1. `WARN Backend non avviato · richiesto --no-avvio` presente; nessun processo sulla 8021 e nessun
   contatto con la 8020 (il backend operativo resta com'era);
2. i due collaudi della firma (prima e dopo) sono **entrambi** 19 PASS · 0 FAIL;
3. il confronto prima/dopo dichiara `identico` (o l'elenco dei campi cambiati, se il database reale
   ne ha);
4. firma sonora e `kora_data` intatte: la sezione «Dati» del riepilogo dice
   `kora_data non è mai stata sostituita` e il confronto dell'asset non segnala differenze;
5. uscita: **0** se non ci sono FAIL né WARN, **2** se ci sono solo avvisi. Un FAIL obbligatorio
   (per esempio `Collaudo dell'installazione`) porta **1**: annotare quale prova e il suo dettaglio.

> Differenza attesa rispetto alla mia prova su Linux: qui il database è quello reale, quindi la prova
> «ciclo migrazione su copia» del collaudo dell'installazione **non** deve fallire con
> `no such column: preferences_json` — quel FAIL è dell'ambiente finto, non del prodotto.

## 3. Rollback di sicurezza (dimostrazione, poi ritorno alla copia aggiornata)

```bash
bash aggiorna_kora_3.7.5.3.sh --rollback --cartella "$HOME/Documents/Kora Studio Light (copia RC2)" \
  --evidenze "$HOME/KORA_evidenze_RC4/rollback"
```

Atteso: `VERSIONE` torna `3.7.5.2`; albero del codice identico a prima dell'applicazione; firma
sonora e `kora_data` intatte. La prova automatica RC3 `prova_copia_isolata_3753.sh --zip` lo misura
già su Linux (19 PASS · 0 FAIL) e resta valida.

## 4. Che cosa riportare (per il giudizio del PO)

Raccogliere e allegare, senza riassunti interpretativi:

* `shasum -a 256` dello ZIP scaricato e l'esito di `SHASUMS`/manifest;
* `strumenti_eseguiti.tsv` di **entrambe** le esecuzioni (verifica e applica);
* `rapporto_installer.json` di entrambe, `esiti.txt`, `codice_uscita.txt`;
* `collaudo_firma_verifica.json` e `collaudo_firma_<data>.json`: protocollo e conteggi;
* `tipografia_verifica.json`: `riepilogo.da_reimportare` e le quattro categorie;
* l'elenco integrale dei FAIL e dei WARN con la loro causa.

**Il superamento del collaudo non è dichiarato da questo documento**: il giudizio è del Product
Owner. La RC4 si limita a mettere l'installer nella condizione di eseguire gli strumenti giusti e di
dichiarare, con percorso/versione/SHA-256, che cosa ha eseguito.

---

## Appendice — se qualcosa non torna

| sintomo | che cosa significa | che cosa fare |
|---|---|---|
| compare `collaudo_firma_3752.py` | è stato eseguito un installer diverso da RC4 | `grep -c 'risolvi_strumento' aggiorna_kora_3.7.5.3.sh` deve dare ≥ 1; verificare lo SHA-256 del pacchetto |
| `FAIL Strumento di collaudo richiesto e non trovato` | il pacchetto non contiene `app/tools/collaudo_3753/` | pacchetto incompleto: rifare il download e ricontrollare `SHA256SUMS` |
| collaudo firma con `protocollo …-firma/1` | è il rapporto del vecchio strumento | fermarsi e riportare; non è un difetto del motore |
| «Da reimportare» sui tre progetti storici | diagnosi 3.7.5.2 in esecuzione | idem: annotare la riga «strumento ·» e fermarsi |
| uscita 1 con soli WARN | non deve accadere: il codice segue il riepilogo | conservare `esiti.txt` e `codice_uscita.txt` e riportare |
