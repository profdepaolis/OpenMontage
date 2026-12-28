# M01 — Rapporto delle anomalie residue (2026-12-28)

- **protocollo**: kora-anomalie-residue/1
- **mandato**: M01 (2026-12-28), disposizione conclusiva §2 — 4 anomalie
  residue dopo FASE A/B, **più la fluttuazione** del test cestino (§6)
- **firma istituzionale**: `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` — **non toccata** (verificata nei test in cui presente)
- **vincolo**: pre-esistenza **non** autorizza a ignorare un difetto; nessuna
  asserzione indebolita; correzioni solo se riproducibili e circoscritte; la
  fluttuazione cestino è documentata, **non dichiarata risolta**.

---

## Anomalia 1 — Scrim imposto sopra il colore manuale (`test_v3742_tipografia_manuale` ×2) — **CORRETTA**

### Causa primaria (dimostrata, non presunta)

Il difetto 3.7.4.1 («il motore accende da sé lo scrim sopra il colore scelto
dall'utente») ricompariva **dopo un giro dal database**. Catena:

1. `testi.stile_da_import()` marca gli elementi importati con
   `stile_origine: "import"` (gradino 3 delle precedenze; **non** è una scelta
   manuale);
2. `testi.scrivi_elementi()` ricostruiva lo specchio `screen_texts` senza
   propagare `stile_origine`: alla rilettura dal DB la scelta importata perdeva
   la provenienza;
3. `typography.risolvi()` non vedendo `stile_origine` (default «utente» ⇒
   manuale) applicava lo stesso stile a livello **manuale elemento** — più
   forte del progetto manuale — e riaccedeva `automatico: true`
   (`contrasto` di ruolo/import) scavalcando `automatico: false` del pannello;
4. `text_contrast.decide()`, con `automatico: true`, poteva quindi imporre lo
   scrim (`scrim_localizzato`, e all'estremo `sfondo_semitrasparente`) sul
   colore scelto dall'utente.

### Evidenza di pre-esistenza

FASE A/B (26–28/12) registrano i due test come **pre-esistenti alla baseline
`2bd8dbc`** e invariati. Probabilisticamente presenti fin dalla 3.7.4.2/3.5.1
(quando lo specchio `screen_texts` è stato introdotto senza provenienza), ma
**non replicati individualmente prima di oggi**: la diagnosi è stata eseguita
in questa sessione con riproduzione ripetuta (fallimento deterministico su
`78bb031`/`a288240`; deterministico anche sul Mac 27/12, stesse due prove).

### Impatto reale

Anteprima (`POST /api/tipografia/{pid}/anteprima`) e render (`text_overlay` +
`segmenti_testo`) decidevano di conseguenza: lo scrim finiva **anche nel MP4
esportato**, non solo nel pannello. Il colore scelto dall'utente veniva
mostrato con un velo che il pannello non poteva spegnere.

### Impatto audiovisivo

Un rettangolo scuro localizzato sotto ogni testo con colore manuale su fondi
chiari: aspetto imprevisto rispetto alla scelta del PO; lezibilità «salvata»
da informazione falsa (il motore dichiarava lo scrim come scelta propria, non
dell'utente). Nessun impatto su asset/voce/firma.

### Correzione circoscritta (applicata)

Commit **`a31477f`** — un'unica riga strutturale: lo specchio `screen_texts`
conserva `stile_origine` (con i campi già esistenti invariati):

```python
**({"stile_origine": e["stile_origine"]} if e.get("stile_origine") else {}),
```

Nessuna asserzione alterata; nessun comportamento fuori dal caso difettoso
(la provenienza importata ora vince sul progetto, come già nel percorso
senza round-trip DB).

### Verifica

`test_v3742_tipografia_manuale` **14/14 PASS** (prima: 2 FAIL
deterministici); i 70 nodi del 27/12 rieseguiti: **68 PASS · 2 SKIP
dichiarati**; suite repository completa post-fix: 1107 PASS · 2 FAIL
(pre-esistenti ffmpeg-PATH) · 36 SKIP motivati; Clean Build C (vedi
documento 08 §7.1 e 12): 1106 PASS · 2 FAIL (stessi) · 37 SKIP.
Nessuna regressione tipografica/render/firma introdotta.

**Residuo**: la conferma percettiva (scrim/nessun velo sull'immagine reale)
spetta al PO sul Mac Intel (protocollo documento 11, verifica V15/V16).

---

## Anomalia 2 — `test_ai_engine_v27::test_qc_counts_exact_frames_and_never_estimates` (`nb_read_frames`) — **DIFFERITA CON MOTIVAZIONE**

### Causa primaria

`QualityController.count_frames()` usa **ffprobe** se disponibile e solo il
percorso esatto; senza ffprobe decodifica con **PyAV** e restituisce
`(conteggio_esatto, "PyAV decode count")`. Il test pretende
`detail == "nb_read_frames"`: con `imageio-ffmpeg` (che distribuisce solo
`ffmpeg`, **non** `ffprobe`) il conteggio è esatto ma l'etichetta di dettaglio
non è `nb_read_frames` ⇒ asserzione falsa **per assenza di ffprobe**, non per
un conteggio sbagliato. Il prodotto non può «stimare» mai per costruzione
(fail-closed).

### Evidenza di pre-esistenza

FASE A §9 e §10 (baseline `2bd8dbc`) e rapporto 08: pre-esistente, invariato
in A e B. In questa sessione (Linux senza ffmpeg sul PATH) il test **salta con
motivo dichiarato** («ffmpeg non disponibile in questo ambiente: conteggio
frame non eseguibile»).

### Impatto reale / audiovisivo

Nessuno sul prodotto: o c'è ffprobe (tipicamente tessus 8.0.1, che lo
distribuisce) ed esegue, oppure c'è PyAV (conteggio esatto), oppure il QC
fallisce chiuso. Mai un conteggio stimato; nessuna perdita audiovisiva.

### Correzione circoscritta possibile qui?

No, senza alterare l'asserzione (fatto che il mandato vieta) o senza introdurre
un `ffprobe` che in questo sandbox non è installabile tramite i requisiti
autorizzati (tessus 8.0.1 non è distribuibile in questo ambiente).

### Differimento (motivato)

La verifica è **assegnata al protocollo Mac Intel** (documento 11, verifica
V18-QC), dove tessus 8.0.1 fornisce `ffmpeg`/`ffprobe`: atteso PASS con
`detail == "nb_read_frames"`. Il deferimento è dichiarato, non nascosto.
**Nessuna accettazione dichiarata.**

---

## Anomalia 3 — `test_rc3_mac::test_mac01_livello_b_harness_con_fixture` — **DIFFERITA CON MOTIVAZIONE**

### Causa primaria

Sul Mac 27/12: `assert 1 == 0` (l'harness livello B esce 1 dove il test
attende 0 con B5 PASS). I soli allegati del 27/12 non documentano quale prova
(B0–B7) sia risultata FAIL sull'harness. Elementi accertati:

- pre-esistente alla baseline `2bd8dbc` (FASE A §9);
- **PASS in repository** (28/12: 27 passed su `test_rc3_mac.py`) e **PASS
  nel pacchetto estratto consolidato** e nel clean build Linux (quando eseguito);
- la corsa del 27/12 eseguiva la **copia stantia** (macro 3 sul sorgente
  pre-consolidamento, installer in crash): l'ambiente della copia (PATH,
  tessus, `.venv`, credenziali escluse) non era quello della Stable Candidate;
- il livello B integra montaggio/ascolto/durata e misura sull'asset fixture
  via `av`/strumenti esterni: l'esito dipende dall'ambiente, non da una
  differenza di codice nota.

### Impatto reale / audiovisivo

Nessuno sul prodotto (test, non codice di produzione). Impatto operativo:
il livello B è la prova che l'impianto harness (anti-bypass, ascolto, durata,
integrità prima/dopo) **funzioni**; un esito negativo indeterminato non può
essere letto come «asset audiovisivo non conforme».

### Correzione circoscritta possibile qui?

No. Il difetto non è riprodotto in Linux su `78bb031`/`a31477f`/`efcde74`
(due esecuzioni indipendenti); modificare l'harness o il test senza una
riproduzione sarebbe una modifica speculativa — vietata.

### Differimento (motivato)

Non ignorato: la verifica è **assegnata al protocollo Mac Intel** (documento
11, verifica V17-firma, che esegue proprio il livello B con tessus 8.0.1 e
assets copia byte-identici). Finché non superata lì, l'accettazione non è
dichiarabile.

---

## Anomalia 4 — `test_v3742_tipografia_manuale` come «anomalia pre-esistente» + verifica delle 4 residue — **RICONCILIATA**

Le quattro anomalie attese dal mandato (scrim v3742 ×2 · PyAV/nb_read_frames ·
rc3_mac) sono ripartite così:

| # | Anomalia | Esito |
|---|---|---|
| 1/2 | scrim v3742 (`test_anteprima_manuale_su_fondo_chiaro_senza_velo`, `test_l_anteprima_e_il_render_decidono_la_stessa_cosa`) | **CORRETTA** in `a31477f` (questo rapporto §1) |
| 3 | PyAV `nb_read_frames` | differita con motivazione (§2) |
| 4 | rc3_mac `livello_b_harness_con_fixture` | differita con motivazione (§3) |

Non è stata aggiunta alcuna «quarta correzione»: **le anomalie riproducibili
sono state corrette; le non riproducibili in Linux sono assegnate al Mac o
dichiarate** — esattamente il criterio del mandato (correzione solo se
riproducibile + circoscritta + verificabile).

---

## 5. Le altre anomalie del collaudo 27/12 collegate alla versione e agli script

La disposizione ha chiesto la verifica delle anomalie collegate alla versione
installata e al `$MODELLO` non graffato:

| Anomalia (27/12) | Diagnosi | Stato |
|---|---|---|
| `assert '3.7.5.2' == '3.7.5.3'` ×2 (test_applica_arriva…, test_applicazione_usa_gli_strumenti…) | aggiorna della copia (pre-FASE A) in `unbound variable` prima di scrivere VERSIONE | Corretta alla fonte (A02, `a288240`); PASS rieseguito |
| `$MODELLO` non braced, riga 127, `*_asr.sh` (P1) | copia con `installa_asr.sh` pre-064ea06; HEAD riga 127 = `«${MODELLO}»` | Corretta alla fonte; verificata; Bash 3.2 nel precheck Mac |
| «Installazione PASS» al posto di NOT_TESTED (test_verifica_su_baseline…) | stesso crash installer | PASS rieseguito |
| `test_rc51_percorsi` «installazione» ≠ «repository» | copia senza `.git` | skip dichiarato (FASE A); PASS nel repository |
| `test_rc5_preservati` doppio fps non dichiarato nella copia | documenti non distribuiti | skip dichiarato nel layout distribuito (`efcde74`); PASS nel repository |
| rc4 `test_applicazione_usa_gli_strumenti…` | cluster VER | PASS rieseguito |
| rc4 `test_verifica_preventiva_*` ×2 | strumenti non trovati dalla copia stantia (il consolidato li include) | PASS sul consolidato; Mac per tessus |

## 6. Fluttuazione del test cestino — **documentata, NON dichiarata risolta**

`test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare`

- FASE A (28/12 mattina): PASS 3/3 in isolamento; FAIL in 2 suite intere
  (repository + estratto);
- Clean Build B (Linux, 22:26): **PASS** (non manifestatasi);
- repository post-fix, run odierna: **PASS**;
- nessuna correzione applicata alla fluttuazione; nessuna asserzione alterata;
  causa probabile (non dimostrata): ordine/parallelismo delle suite intere con
  thread «kora-engine-snapshot» in ambienti carichi (vedi anche
  `test_v30_essential::test_snapshot_refresher_is_single_shot`, fallita con
  thread vivo nel 27/12 e PASS nella riesecuzione);
- lo stato rimane: **PASS qui, non dichiarata risolta**; da riverificare a ogni
  collaudo Mac Intel nella corsa sulla copia (dove la suite non viene
  rieseguita per intero — la fluttuazione non copre alcun controllo critico).

## 7. Conformità alle regole del mandato

- Nessuna asserzione indebolita; nessun skip dichiarato su verifiche critiche;
- nessuna modifica speculativa (le due non riproducibili non sono state
  toccate; quella documentata in §1 sì, con riproduzione verificata);
- la pre-esistenza non è stata usata come alibi: il difetto scrim è stato
  trovato e corretto oggi;
- ogni esclusione residua è assegnata al collaudo Mac Intel con motivo, non
  archiviata silenziosamente;
- firma istituzionale intoccata in ogni passo.
