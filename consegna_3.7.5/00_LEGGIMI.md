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
| `08_COLLAUDO_REALE_MAC_INTEL.md` | **l'esito del collaudo sulla tua macchina**: approvato per l'utilizzo operativo, punto per punto, e l'anomalia residua dell'anteprima (firma assente) con la sua causa nel codice |
| `09_BASELINE_3.7.5_MAC_INTEL.md` | la **baseline**: tag, pacchetto, punto di ripristino, comandi di rollback, regole per lo sviluppo successivo |
| `10_AUDIT_IMPORTAZIONE_TIPOGRAFIA.md` | **audit del progetto nuovo**: dove si perdono davvero le impostazioni tipografiche del JSON (riprodotto, non ipotizzato), precedenze misurate, riquadro scuro, transizioni inerti e proposta di correzione non applicata |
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

## Stato dopo il collaudo reale

**3.7.5 è la baseline stabile verificata sul Mac Intel** (19 novembre 2026):
installazione e migrazione riuscite, tipografia persistente, doppie scritte
eliminate, testi posizionati, logo e payoff corretti, dissolvenza finale presente,
MP4 1080×1920 · 25 fps · 25 s, firma vocale udibile nell'MP4. Anomalia residua
dichiarata: firma vocale assente nell'anteprima cinematografica
(`08_COLLAUDO_REALE_MAC_INTEL.md`). Motore non modificato dopo il collaudo:
`kora_studio/` è il commit `96ab6d5`; tag `v3.7.5-mac-intel-baseline`.

## Audit aperto (sola lettura, nessuna patch)

Il collaudo di un progetto nuovo (Teaser 02) ha mostrato che gli stili espliciti
del JSON arrivano al protocollo e si perdono nella costruzione dell'elemento:
l'elemento nasce con `stile: {}` e si applicano i default di ruolo (60 px,
`center`). Riprodotto in sandbox, anche con il file `Teaser_01` già nel
repository. Diagnosi e proposta in `10_AUDIT_IMPORTAZIONE_TIPOGRAFIA.md`;
strumento di sola lettura: `tools/audit_375/diagnosi_import_tipografia.py`.
Motore non modificato.

## Stato dello sviluppo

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
