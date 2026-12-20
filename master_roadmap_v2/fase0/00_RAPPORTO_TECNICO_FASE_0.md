# FASE 0 — Core Architecture · Relazione tecnica

**Documento**: 00 di 09 · **Versione**: 1.0 · **Data**: 20 dicembre 2026
**Per**: ChatGPT (supervisione) e PO
**Commit**: `3aea0c5a51c9fa08b0b9956fb64fd84dc5bf3573`, branch `arena/36db4987-openmontage`, derivato da `c84ee02`
**Esito**: quattro componenti sviluppate, **94 collaudi superati**, **zero regressioni**

---

## 1. Cosa è stato chiesto e cosa è stato consegnato

| Componente | Richiesta | Consegna |
|---|---|---|
| **F0.1** | impronte, cache, manifest | `impronte.py` (8 nodi, invalidazione selettiva con propagazione) + `manifest_export.py` (tre revisioni, hash effettivi) |
| **F0.2** | resolver unico, protezione delle firme | `firma_resolver.py` (risoluzione per ID/versione/hash, blocco esplicito, nessuna promozione dell'ufficiale) |
| **F0.3** | timeline canonica | `timeline.py` (25 fps, frame interi, identificativi stabili, relazioni media/testi/audio/firma) |
| **F0.4** | contratto canonico dei testi | `elemento_testo.py` (`kora-elemento-testo/1`, precedenze per campo e presenza, compatibilità legacy, un solo motore di rendering) |

Non è stato scritto un altro piano: il mandato chiedeva sviluppo. Tutto il codice è nuovo,
additivo, in un pacchetto separato (`kora_studio/core/`), senza toccare una riga
dell'esistente.

---

## 2. Risultati effettivi

| Misura | Valore |
|---|---|
| Test dei contratti | **94 eseguiti, 94 PASS**, 0 FAIL, 0 ERROR, 0 SKIP |
| Suite completa, baseline `c84ee02` (stesso ambiente) | 3 015 PASS / **166 FAIL** / **20 ERROR** / 195 SKIP |
| Suite completa, HEAD Fase 0 (stesso ambiente) | 3 110 PASS / **165 FAIL** / **20 ERROR** / 195 SKIP |
| Collaudi peggiorati | **0** |
| Collaudi nuovi | **94**, tutti PASS |
| Collaudi falliti solo in HEAD | **0** |
| File esistenti modificati | **0** |
| Dipendenze nuove | **0** |
| Chiamate di rete o TTS | **0** |

Il confronto è fatto **per singolo collaudo** (`classname::name`), nello stesso ambiente,
nello stesso interprete: l'elenco integrale dei 165 FAIL e dei 20 ERROR è in
`04_RISULTATI_COMPARATIVI.md`, e i loro nomi coincidono con quelli della baseline. Sono
lacune d'ambiente della sandbox (Node assente, FFmpeg assente, fixture multimediali
assenti, fontconfig assente), non difetti introdotti qui — e la Fase 0 non le doveva
risolvere, perché non tocca né Node né FFmpeg.

Un solo test cambia stato: `test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare`
da FAIL a PASS. Da solo passa su **entrambe** le versioni (16,07 s e 15,86 s): è un test
instabile preesistente, registrato come R9 e **non** mascherato.

---

## 3. Le tre anomalie che la Fase 0 chiude sul piano del contratto

1. **`firma.decisione` trasporta `firma_id`, ma il mix usa sempre `asset_attuale()`.**
   Con `firma_resolver.risolvi` la firma montata è **quella scelta**, verificata per ID,
   versione e SHA-256; se manca o è alterata, il montaggio si blocca con tre rimedi
   espliciti invece di ripiegare in silenzio.
2. **La promozione di una variante sostituisce l'asset ufficiale.**
   `puo_promuovere()` risponde sempre no, `promuovi_ad_ufficiale()` rifiuta, e
   `approva_in_libreria()` aggiunge una voce senza toccare l'ufficiale, verificandolo
   prima e dopo (`istituzionale_invariato: true`).
3. **Un solo hash per progetto.** `impronte` identifica otto nodi separatamente:
   correggere un testo invalida testi → piano → anteprima → render → export, **non** il
   mix. `manifest_export` registra tre revisioni distinte (corrente, generazione, export)
   e l'hash effettivo di ogni asset: se un asset cambia dopo l'export, `verifica()` dice
   quale e perché.

Queste tre sono chiuse **nel contratto**, non ancora nel percorso utente: i consumatori
esistenti non sono stati ricablati (scelta dichiarata). Il registro
`05_REGISTRO_ANOMALIE_RESIDUE.md` elenca per ciascuna il modulo che farà il collegamento.
Dire «chiusa» senza questa precisazione sarebbe falso.

---

## 4. Come si usa (esempio reale, dalle fixture dei test)

```python
from kora_studio.core import elemento_testo, timeline, impronte, manifest_export, firma_resolver

# F0.4 — elementi canonici, con la provenienza di ogni campo
elementi = elemento_testo.importa(scena["screen_texts"], scena=1, durata_scena=10.0)["elementi"]

# F0.2 — quale firma si monta, e con quale diritto
firma = firma_resolver.risolvi({"stato": "attiva", "firma_id": "istituzionale"})

# F0.3 — una sola base temporale
tl = timeline.costruisci(progetto, firma=firma)
assert tl["totale_frame"] == 625

# F0.1 — impronte per nodo, poi le revisioni
stato = impronte.calcola({
    "testi": impronte.nodo_testi(elementi),
    "video": impronte.nodo_video(timeline.scene_da_timeline(tl)),
    "audio": impronte.nodo_audio(firma),
})
print(impronte.revisione_necessaria(stato_precedente, stato))

# F0.1 — manifest dell'export
manifest = manifest_export.costruisci(
    export_file=percorso_export, revisioni={"corrente": 7, "generazione": 6, "export": 6},
    impronte=stato, asset=[{"file": firma["file"], "ruolo": "firma"}],
    misure={"w": 1080, "h": 1920, "fps": 25, "frame": 625, "durata_sec": 25.0},
)
assert manifest_export.verifica(manifest)["ok"]
```

Nessuna di queste chiamate scrive su disco, apre connessioni o avvia processi.

---

## 5. Limiti dichiarati (nessuno nascosto)

1. **Nessun collegamento ai consumatori.** L'app si comporta come prima: i contratti sono
   disponibili, non ancora usati dai percorsi esistenti. È il motivo per cui le regressioni
   sono zero — e il motivo per cui i benefici non sono ancora visibili all'utente.
2. **Nessun motore grafico.** `timeline` fornisce i numeri, non i pixel: la timeline
   visuale è del Modulo C. Le transizioni sono **registrate e non applicate** (Q4).
3. **Nessuna misura del file.** Il manifest accetta `misure` dal chiamante e, se mancano,
   lo dichiara in `limiti`; non estrae durata né loudness con `ffprobe` (R12).
4. **Loudness fuori dalle impronte** (R13): l'impronta audio identifica *quale* audio, non
   *come suona*.
5. **Nessuna migrazione dei progetti**: i tre Reel e il database sono intatti (R14).
6. **Un test preesistente è instabile** (R9) e **gli identificativi dei testi possono
   collidere fra scene senza `scene_uid`** nella funzione della baseline (R8): entrambi
   documentati, nessuno mascherato.

---

## 6. Cosa serve per chiudere

| Passo | Chi | Cosa sblocca |
|---|---|---|
| Validazione dei contratti e del rapporto | ChatGPT | autorizza il collegamento |
| Autorizzazione del PO | PO | avvia il Modulo A |
| Collaudo sul Mac Intel (≥ 45 min, sola lettura) | PO | conferma i numeri nell'ambiente reale |
| Collegamento di `firma_resolver` al mixer e all'endpoint `app.py:1695` | Modulo A | chiude R1, R2 |
| Collegamento di `impronte` a `render_state` e `manifest_export` all'export | Modulo A/B | chiude R3, R4, R12 |
| Collegamento di `timeline` e `elemento_testo` a interfaccia e renderer | Modulo C | chiude R5, R6, R7, R11 |

**Mi fermo qui.** Nessun modulo successivo è stato avviato, HyperFrames non è stato
installato, nessuna chiamata TTS è stata fatta, il Mac operativo non è stato toccato.

---

## 7. Documenti collegati

| # | Documento | Contenuto |
|---|---|---|
| 01 | `01_ELENCO_MODIFICHE.md` | file, righe, commit, ciò che non è stato toccato |
| 02 | `02_SPECIFICA_CONTRATTI.md` | i cinque protocolli, schemi e API |
| 03 | `03_MATRICE_REQUISITI_TEST.md` | requisito → collaudo → test → esito |
| 04 | `04_RISULTATI_COMPARATIVI.md` | confronto integrale, elenco dei singoli FAIL |
| 05 | `05_REGISTRO_ANOMALIE_RESIDUE.md` | 14 anomalie con stato e proprietario |
| 06 | `06_PIANO_COLLAUDO_MAC_INTEL.md` | collaudo passo per passo, con scheda di esito |
| 07 | `07_ROLLBACK.md` | ritorno alla baseline in ogni scenario |
| — | `LINK_DRIVE_FASE_0.md` | identificativi dei file depositati |
| — | `MANIFEST_SHA256_FASE_0.md` | SHA-256 di ogni documento e file di codice |
