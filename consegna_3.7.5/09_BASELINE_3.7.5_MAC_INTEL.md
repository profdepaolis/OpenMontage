# Baseline 3.7.5 — punto di ripristino stabile (Mac Intel)

Da qui in poi **3.7.5 è la baseline**. Non è «l'ultima versione provata»: è la
versione che ha prodotto un MP4 corretto sulla tua macchina con i tuoi dati. Ogni
sviluppo successivo parte da qui, e può essere confrontato con qui.

| che cosa | valore |
| --- | --- |
| prodotto | KORA Studio Light **3.7.5** |
| collaudo reale | **APPROVATO per l'utilizzo operativo**, 19 novembre 2026 |
| installazione | `~/Documents/Kora Studio Light` (aggiornata sul posto dalla 3.7.4.3-bis) |
| codice del motore | commit `96ab6d5` del ramo `arena/36db4987-openmontage` |
| tag della baseline | **`v3.7.5-mac-intel-baseline`** (tag annotato) |
| pacchetto installato | `KORA_3.7.5_aggiornamento_macOS_Intel.zip`, 2.766.432 byte |
| SHA-256 del pacchetto | `5b149ecac4127364397f2160462861f523d3262ec4edd8665447d2721803480d` |
| database | migrato e approvato (revisione del progetto `prj_5a32d5e07a` portata dalla migrazione) |
| firma sonora | `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` — **intatta** |
| anomalia nota | firma vocale assente nell'anteprima cinematografica (presente nell'MP4) — vedi `08_COLLAUDO_REALE_MAC_INTEL.md` |

## Il punto di ripristino, in tre pezzi

Un punto di ripristino è tale solo se si sa dov'è e come si usa. Sono questi tre.

### 1. Su Git — il tag

`v3.7.5-mac-intel-baseline` è un tag **annotato**: porta con sé il messaggio con
l'esito del collaudo e l'impronta del pacchetto. Il codice del motore è quello del
commit `96ab6d5`; nessuna riga è cambiata dopo il collaudo.

```bash
git fetch --tags origin
git tag -n99 -l v3.7.5-mac-intel-baseline          # il messaggio del tag
git switch -c lavoro-dopo-3.7.5 v3.7.5-mac-intel-baseline
```

### 2. Sul Mac — il backup verificato dell'installazione che funziona

L'aggiornamento ha già lasciato il backup **pre-aggiornamento** (3.7.4.3) in
`~/KORA_backup_3.7.5_<data-ora>`. Quello riporta indietro l'installazione.

Adesso serve anche la fotografia dello stato **buono**, cioè la 3.7.5 con il
database migrato: si fa con lo stesso script, in sola lettura sul progetto.

```bash
cd "$HOME/Downloads/KORA_3.7.5_aggiornamento_macOS_Intel"   # dove hai estratto il pacchetto
bash aggiorna_kora_3.7.5.sh --backup
```

Produce una cartella nuova `~/KORA_backup_3.7.5_<data-ora>` con:

```
codice.tar.gz          il codice così com'è ora (3.7.5)
dati.tar.gz            kora_data/ completo (progetti, revisioni, cestino, log)
kora_studio.db         copia calda del database (sqlite3.backup) + integrity_check + sha256
.env  .env.local  .kora_master.key  config.yaml    copie con permessi 600
MANIFEST.txt           impronte di tutto e i comandi per tornare indietro
```

Va tenuta: è il punto di ripristino vero della baseline. Copiala su un disco
esterno o su Drive, e non lasciarla come unica copia sul Mac.

### 3. Il pacchetto — per rimettere in piedi una macchina

`KORA_3.7.5_aggiornamento_macOS_Intel.zip` (SHA-256 sopra) resta nella cartella
Drive ufficiale. Serve se il Mac va reinstallato: contiene applicazione,
interfaccia compilata, `VERSIONE`, il collaudo con le fixture, i documenti,
`SHA256SUMS`.

## Come si torna indietro

```bash
cd "$HOME/Downloads/KORA_3.7.5_aggiornamento_macOS_Intel"

# solo il codice (i dati restano quelli di adesso)
bash aggiorna_kora_3.7.5.sh --rollback "$HOME/KORA_backup_3.7.5_<data-ora>"

# codice e dati: i dati attuali vengono messi da parte, non cancellati
bash aggiorna_kora_3.7.5.sh --rollback "$HOME/KORA_backup_3.7.5_<data-ora>" --ripristina-dati
```

`--ripristina-dati` sposta `kora_data` in `kora_data.prima_del_ripristino_<data-ora>`
e rimette quello del backup: niente si perde, si può tornare avanti ripristinando
l'altra cartella. Il riepilogo dichiara sempre se i dati sono stati toccati.

## Regole per lo sviluppo successivo

1. Si parte **dal tag**, non dall'ultimo stato del ramo: `git switch -c <lavoro> v3.7.5-mac-intel-baseline`.
2. Il motore 3.7.5 non si modifica «per aggiustare una cosa durante il lavoro»:
   ogni modifica è una versione nuova, con il suo collaudo e il suo aggiornamento.
3. La firma sonora non si rigenera. La sua impronta si verifica, e se cambia è un
   errore, non un aggiornamento.
4. Nessuna chiamata a Cartesia nei collaudi: le prove usano i file già presenti e
   le fixture; `CARTESIA_API_KEY` viene rimossa dall'ambiente di ogni comando
   (`py_inst` la toglie esplicitamente).
5. Le migrazioni si fanno solo dopo aver letto il rapporto: dry-run, approvazione,
   poi applicazione. Un rapporto stantio viene rifiutato (exit `3`) — è il
   comportamento corretto, non un difetto.
6. Ogni versione nuova rifà **per intero** i 32 collaudi del motore, i 13 della
   3.7.4.3 e la suite del repository, e li confronta con i numeri della baseline:
   **31 PASS / 0 FAIL / 1 NOT_TESTED (S1)**, 32/32, 13/13, suite
   **706 passati / 5 falliti d'ambiente / 5 saltati**.
7. L'anomalia dell'anteprima (firma assente) è **dichiarata**: non va «risolta in
   silenzio» dentro un lavoro su altro. Se la si affronta, è una versione dedicata,
   con il suo collaudo sull'anteprima.

## Prima di toccare qualcosa, si rilegge

| documento | perché |
| --- | --- |
| `01_esito.md` | che cosa la 3.7.5 ha cambiato, causa per causa |
| `04_collaudo_32_prove.md` | le 32 prove e il loro esito |
| `06_suite_e_limiti.md` | i limiti dichiarati, compresi i 5 falliti d'ambiente |
| `07_AGGIORNAMENTO_MAC_INTEL.md` | come si aggiorna il Mac, con le modalità dello script |
| `08_COLLAUDO_REALE_MAC_INTEL.md` | l'esito reale e l'anomalia dell'anteprima |
