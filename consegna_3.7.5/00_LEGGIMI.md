# 3.7.5 — Piano Effettivo di Composizione (PEC)

Consegna di **sviluppo**. Nessuna installazione sul Mac, nessuna rigenerazione
della firma sonora, nessuna chiamata a Cartesia.

## In una riga

Prima della 3.7.5 lo stesso testo viveva in tre campi della stessa scena
(`title_text`, `subtitle_text`, `screen_texts[]`) e ogni percorso ne disegnava un
sottoinsieme diverso: l'anteprima il titolo con un motore parallelo, la
produzione i testi editoriali. Da qui le doppie scritte del progetto reale e la
banda grigia a 6/12/17 s. Ora esiste **un solo oggetto** che dice che cosa si
vede — il Piano Effettivo di Composizione — e anteprima, MP4, esportazioni,
varianti, pannello Tipografia e Mixer leggono quello.

## Documenti

| file | contenuto |
| --- | --- |
| `01_esito.md` | che cosa è cambiato, causa per causa, e che cosa **non** è stato fatto |
| `02_piano.md` | il PEC: schema, precedenze, unica fonte, chi lo legge |
| `03_migrazione.md` | migrazione non distruttiva: dry-run, backup, transazione, giornale, ripristino |
| `04_collaudo_32_prove.md` | le 32 prove (T1–T18, P1–P6, S1–S4, R1–R4), esito su 3.7.5 e su 3.7.4.3 |
| `05_misure.md` | fotogrammi, dissolvenza, confronto con le misure della 3.7.4.3-bis |
| `06_suite_e_limiti.md` | suite completa, regressioni, limiti dichiarati |
| `07_AGGIORNAMENTO_MAC_INTEL.md` | l'aggiornamento della tua installazione (`~/Documents/Kora Studio Light`) con `aggiorna_kora_3.7.5.sh`: verifica, backup, sostituzione sul posto, dry-run, migrazione approvata, rollback |
| `pacchetto_3.7.5.zip` | il pacchetto installabile: applicazione, `VERSIONE`, i 6 comandi `.command`, il collaudo, i documenti, `SHA256SUMS` e `verifica_pacchetto.sh` |

## Evidenze

`evidenze/json/` — i rapporti prodotti dagli strumenti (JSON, nessuna sintesi),
il log della suite completa (`suite_375.log`) e la trascrizione della prova di
migrazione da riga di comando (`rehearsal_cli_375.txt`).
`evidenze/fotogrammi/` — tre fotogrammi dell'anteprima e della produzione.
`evidenze/strumenti/` — i tre strumenti eseguibili:

```
python tools/audit_375/collaudo_375.py --out evidenze/json/collaudo_375_su_375.json
python tools/audit_375/collaudo_375.py --radice <checkout 3.7.4.3> --out …/su_3743.json
python tools/audit_375/misura_fotogrammi_375.py --preview <anteprima.mp4> --secondi 6 12 17 --ultimo 24.5
python tools/audit_375/misura_dissolvenza_375.py --progetto prj_… --out …/dissolvenza.json
```

Nessuno degli strumenti tocca la rete, il database del Mac o la firma ufficiale:
lavorano su file temporanei e su un progetto di collaudo.

## Stato

- sviluppo: **completo** su questo ramo (`arena/36db4987-openmontage`);
- collaudo: **32/32** sul motore 3.7.5, **0/32** sulla 3.7.4.3 (le prove nuove
  vedono il difetto: non è una suite compiacente);
- criteri originali della 3.7.4.3-bis rimisurati: **31 PASS / 0 FAIL /
  1 NOT_TESTED** (solo S1, la firma ufficiale che non è nel repository);
- suite del repository: **706 passati, 5 falliti d'ambiente, 5 saltati** — gli
  stessi 5 del punto di partenza, uno per uno;
- pacchetto: costruito, `SHA256SUMS` verificato («pacchetto integro»), 14 MB,
  zip da 5,9 MB;
- aggiornamento della tua installazione: **script pronto e provato su un'installazione finta** (verifica · applica · migra · rollback, trascrizione in `evidenze/json/rehearsal_aggiornamento_375.txt`); sul tuo Mac non è stato eseguito nulla.
