# RC5.2 · Unico comando di collaudo Mac Intel — KORA Studio 3.7.5.3

> **HOTFIX1 (2026-12-26):** il blocco alla Fase 0 segnalato dal Product Owner (rapporto `RAPPORTO_FASE0.txt`) — falso FAIL con FFmpeg/FFprobe `8.0.1-tessus` — è stato corretto. Vedere **`22_HOTFIX1_VALIDATORE_FFMPEG_RC5.2.md`** e usare il pacchetto `KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2_HOTFIX1.zip`. Questo documento resta valido per struttura e fasi; per il validatore FFmpeg/FFprobe e per il nome del pacchetto/ZIP comanda il documento 22.

**Mandato:** MANDATO ESECUTIVO FINALE (2026-12-26) §6. Questo documento **sostituisce la
procedura manuale a macrofasi** (`13_PROCEDURA_COLLAUDO_MAC_INTEL_RC5.2.md`, superseded come
ipotesi operativa; resta come storia). L'unica via supportata oggi è l'unico comando qui sotto.

**Ambiente atteso:** Mac Intel (x86_64) · macOS con Terminal (Bash 3.2) · **Python 3.12.10**
(python.org; Homebrew `python@3.12` accettata se riporta esattamente 3.12.10) ·
**FFmpeg/FFprobe 8.0.1** (tessus x86_64) · ≥ 10 Gi liberi · sessione con il Mac sbloccato
e nessun processo KORA/ffmpeg attivo (`pgrep -fl ffmpeg` vuoto).
**Installazione operativa:** `~/Documents/Kora Studio Light` — baseline **3.7.5.2**,
**porta 8020**. Non viene toccata: il collaudo lavora su una copia isolata in una
sessione nuova, con **porta 8021**.
**Progetto di riferimento:** `prj_0614530f2c` (duplicato senza alterare l'originale).
**Firma istituzionale:** SHA-256 `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`.

---

## 1. Unico comando (copia e incolla in Terminal)

Dopo aver scaricato `KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2.zip` nella cartella
`Downloads` dal link diretto del Drive:

```bash
cd "$HOME/Downloads" && rm -rf KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2 && unzip -oq KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2.zip && bash "KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2/collaudo/collaudo_mac_intel_rc52.sh" --zip "$HOME/Downloads/KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2.zip"
```

Parametri (facoltativi, per eccezioni controllate):

| flag | default | significato |
|---|---|---|
| `--zip FILE` | `~/Downloads/KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2.zip` | pacchetto da collaudare |
| `--cartella DIR` | `~/Documents/Kora Studio Light` | installazione operativa (letta, mai scritta) |
| `--porta N` | `8021` | porta della copia isolata (mai 8020) |
| `--progetto ID` | `prj_0614530f2c` | progetto da duplicare |
| `--logo PNG` | fixture nel pacchetto | logo per l'analisi indipendente |
| `--base DIR` | `${TMPDIR:-/tmp}` | dove creare la sessione di collaudo |
| `--solo-prerequisiti` | — | verifica solo Fase 0 (nessuna azione) |
| `--consenti-python` / `--consenti-ffmpeg` | — | accetta versioni diverse da 3.12.10 / 8.0.1 (WARN, non consigliato) |

## 2. Cosa fa, in ordine (e dove si ferma)

| fase | azione | blocca se fallisce |
|---|---|---|
| 0 | prerequisiti: macOS Intel, Python 3.12.10, FFmpeg/FFprobe 8.0.1, disco | sì |
| 1 | sessione nuova isolata (`KORA_COLLAUDO_…` in `$TMPDIR`) | sì |
| 1b | ZIP: SHA-256 interno (`verifica_pacchetto.py`), `.sha256` companion se presente, manifesto interno | sì |
| 1c | installazione operativa: presenza, VERSIONE 3.7.5.2, **sigillo SHA-256 completo dell'albero** (esclusi logs/cache/backups/venv), firma sonora istituzionale verificata | sì |
| 2 | copia isolata: HOME dedicata, DB coerente, percorsi riallocati e **riverificati**, credenziali escluse (solo nomi), rete chiusa, porta libera | sì |
| 3 | installazione SOLO sulla copia (`--applica --no-avvio --sì`, porta 8021) — mai sull'originale | sì |
| 4 | suite completa `tests/kora_studio` sulla copia (JUnit conservato; il pacchetto non contiene fixture fabbricate) | sì |
| 5 | render **reale** del duplicato: pipeline di produzione normale dell'app, senza credenziali in ambiente | sì |
| 5b | analisi indipendente per stadi (PyAV decode) + firma: asset, collocazione, ρ/SNR nella finestra allineata | sì |
| 5c | export del pacchetto Reel dalla copia (`export_project_bundle`), `manifest_core.json`, revisioni (`project_versions`) del duplicato, esito in `export_bundle.json` / `revisions.json` | sì |
| 6 | rollback nell'ambiente isolato (un backup della sessione, una sola volta) | sì |
| 6b | evidenze + **riverifica del sigillo** dell'installazione operativa (identica a prima) e firma ancora `d7d6ebae…` | sì |
| 7 | `INDICE.md` con tutte le evidenze; **apertura del Reel** al PO (`open` su macOS) | — |

Ogni fase stampa PASS/FAIL/WARN/NOT_TESTED; il comando **non** dichiara PASS
audiovisivo: lo dichiara solo il Product Owner dopo la visione del Reel.

## 3. Attese misurate (accettazione)

625 fotogrammi decodificabili · 25 fps · 25,00 s audio e video · 1080×1920 · 7 scene ·
5 testi originali · logo e payoff originali · musica originale · firma istituzionale
udibile · job completato · QC superato · manifest coerenti · revisioni tracciabili ·
origine operativa intatta (sigillo identico prima/dopo) · firma `d7d6ebae…52b2` identica.
Se anche **una** manca: FAIL, il collaudo si ferma, le evidenze restano nella sessione.

## 4. Se qualcosa fallisce

1. **Non** modificare codice, database o configurazione a mano; **non** rieseguire il
   collaudo «intervenendo» sul risultato.
2. Conservare la sessione stampata (è l'evidenza): contiene log, JUnit, JSON.
3. Rollback: già eseguito una volta dalla Fase 6 **solo se le fasi precedenti sono PASS**;
   se il FAIL è avvenuto prima, ripristino con `14_ROLLBACK_VERIFICABILE_RC5.2.md` una volta sola.
4. Riportare al PO: fase, log, JSON coinvolti, elenco anomalie residue (`19_…`).
5. Nessun secondo tentativo manuale sull'installazione operativa.

## 5. Dopo un collaudo superato

- Il PO guarda il Reel aperto a fine comando e dichiara (o meno) l'approvazione audiovisiva.
- **Solo allora** si prepara l'aggiornamento operativo: un comando unico che
  (backup verificato dell'operativo → `aggiorna_kora_3.7.5.3.sh --applica` su
  `~/Documents/Kora Studio Light` con porta 8020 → collaudo post-installazione →
  rollback immediato se FAIL). Non viene eseguito né preparato come eseguibile prima
  dell'approvazione.
- Promozione in produzione senza collaudo + approvazione: esclusa.

## 6. Aggiornamento operativo (preparato, NON eseguibile ora)

Comando di riferimento — da attivare **solo** dopo l'approvazione del PO:

```bash
bash "$HOME/Documents/Kora Studio Light/aggiorna_kora_3.7.5.3.sh" --applica --sì
```

(il `--applica` esegue: verifica pacchetto → backup verificato → sostituzione atomica
per cartelle → verifiche post → rollback automatico se fallisce · `~/Documents/Kora
Studio Light` mai in uno stato intermedio). Conferma richiesta: `--sì`.

## 7. Evidenze prodotte (nella sessione)

`evidenze/ZIP_SHA256.txt` · `ZIP_VERIFICA_ESTERNA.txt` · `verifica_pacchetto.json` ·
`ORIGINE_SHA256_TREE.txt` / `_FINALE.txt` · `macrofase_1…7.json` · `render_reale.json` ·
`analisi_stadi.json` · `firma_diagnostica.json` · `export_bundle.json` · `revisions.json` ·
`INDICE.md` · `MANIFEST_SHA256.txt` · `log/*.log` · `backup della sessione` (registrati).

## 8. Commit e riferimenti

- Motore: `2fe1f6c` · Distribuzione: commit che contiene `18_RELEASE_NOTES_RC5.2.md` → vedi `MANIFEST_SHA256.md` nel pacchetto e `consegna_3.7.5.3/LINK_DRIVE_RC5_2.md`.
- Firma: `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` · Baseline 3.7.5.2 · Porta operativa 8020 · Porta collaudo 8021
- Documenti correlati: `18_RELEASE_NOTES_RC5.2.md` · `19_REGISTRO_ANOMALIE_RESIDUE_RC5.2.md` · `20_SPEC_JSON_3.7.5.3.md` · `17_IMPLEMENTAZIONE_APPLICATA_RC5.2.md` · `02_MATRICE_REQUISITO_TEST_ESITO.md` · `14_ROLLBACK_VERIFICABILE_RC5.2.md`
