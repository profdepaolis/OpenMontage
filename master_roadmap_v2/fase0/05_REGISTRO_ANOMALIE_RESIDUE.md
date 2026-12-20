# FASE 0 — Registro delle anomalie residue

**Documento**: 05 di 09 · **Versione**: 1.0 · **Data**: 20 dicembre 2026
**Regola**: un'anomalia si chiude quando è chiusa nel **percorso che l'utente esegue**, non
quando esiste la funzione che la chiuderebbe. Per questo nessuna voce qui è «risolta» per
il solo fatto di avere un contratto pronto.

---

## 1. Quadro

La Fase 0 costruisce i quattro contratti e li collauda **in isolamento**. Non ricabla i
consumatori esistenti: è una scelta dichiarata nel mandato («i consumatori esistenti non
sono ancora stati ricablati — nessun effetto sui progetti esistenti»). Di conseguenza:

* il comportamento dell'applicazione **non cambia** (ed è la ragione per cui le
  regressioni sono zero);
* le anomalie che il contratto chiude **restano aperte nel percorso utente** finché il
  collegamento non viene fatto, e vengono elencate qui sotto con il modulo che le chiuderà.

| # | Anomalia | Stato nel contratto | Stato nell'app | Chi la chiude |
|---|---|---|---|---|
| R1 | `firma.decisione` trasporta `firma_id` ma il mix monta sempre `asset_attuale()` | chiusa da `firma_resolver.risolvi` | **aperta** | Modulo A (collegamento al mixer) |
| R2 | `approva_variante` promuove la variante sostituendo l'ufficiale (`api/app.py:1695`) | vietata + `approva_in_libreria` | **aperta**: l'endpoint chiama ancora la funzione vecchia | Modulo A (endpoint) |
| R3 | un solo hash per progetto: invalidazione non selettiva | chiusa da `impronte` | **aperta**: `render_state` usa ancora `impronta_progetto` | Modulo A |
| R4 | export registrato con la revisione «corrente» invece di quella del file (A.4) | chiusa da `manifest_export` | **aperta**: nessun chiamante scrive il manifest | Modulo B (export) |
| R5 | testi senza base temporale unica | chiusa da `timeline` | **aperta**: l'interfaccia calcola ancora i tempi per conto suo | Modulo C |
| R6 | tre letture dell'elemento testuale (piatto / annidato / preset) | chiusa da `elemento_testo` | **aperta**: `typography` e `piano_composizione` leggono i campi vecchi | Modulo C |
| R7 | transizioni visive non applicate | dichiarata non applicata (Q4) | **aperta per decisione**: il prodotto le registra e non le rende | Modulo C, su autorizzazione |

Nessuna di queste voci è una scoperta nuova: sono le anomalie già documentate nell'audit
v2.0 e nella v2.1, riportate qui con lo stato reale.

---

## 2. Anomalie **preesistenti** nella baseline, non toccate dalla Fase 0

### R8 — Identificativi dei testi che collidono fra scene senza `scene_uid`

`kora_studio.agents.testi.nuovo_id(None, usati)` restituisce `el:scena000:0`: due scene
prive di `scene_uid` producono **lo stesso identificativo** per il primo elemento.

* Verifica: `nuovo_id(None, set()) == nuovo_id(None, set())` → `True`.
* Effetto: `impronte.nodo_testi` conserva entrambi gli elementi (l'elenco non è indicizzato
  per id), quindi il conteggio non mente, ma l'identità è ambigua per la GUI e per un
  eventuale salvataggio per id.
* Mitigazione nella Fase 0: `timeline` deriva `txt_NN_II` quando l'id manca, e
  `elemento_testo.normalizza` usa `scena<NNNN>` come riferimento quando `scene_uid` è
  assente — quindi gli id generati **dai contratti** non collidono.
* Da chiudere: Modulo C, quando l'id diventa chiave di salvataggio.

### R9 — Test instabile nella suite (`test_v374_revisioni_cestino`)

`test_un_progetto_in_produzione_non_si_puo_cestinare` fallisce nella suite completa sulla
baseline e passa su HEAD; da solo passa su entrambe (16,07 s / 15,86 s). Dipende dallo
stato lasciato da altri test, non dal codice. **Non è stato toccato**: segnalarlo è più
utile che nasconderlo con un `xfail`.

### R10 — La costante dell'asset ufficiale esiste in due moduli

`sonic_signature.SHA256_UFFICIALE` e `firma_resolver.SHA_ISTITUZIONALE` hanno lo stesso
valore (`d7d6ebae…52b2`). La duplicazione è ammessa solo perché è **controllata**:
`firma_resolver.coerenza_costanti()` la confronta e un test fallisce se divergono.
Da chiudere: quando `sonic_signature` verrà ricablato, la costante resterà una sola.

### R11 — «Eliminazione del doppio rendering» è una condizione, non un risultato

Il contratto garantisce che **gli elementi canonici** abbiano un solo motore. Finché i
renderer leggono i campi vecchi, la garanzia vale per i dati, non per i pixel. Il collaudo
n. 4 è quindi superato sul piano del contratto (un solo `engine` per elemento, fallback
dichiarato, nessun id con due motori) e **resta da verificare sul piano visivo** quando il
Modulo C collegherà il renderer.

### R12 — Il manifest non misura il file

`manifest_export` registra dimensioni e hash, e accetta `misure` dal chiamante; non estrae
durata, risoluzione o loudness con `ffprobe`. Se il chiamante non le passa, il manifest lo
dichiara in `limiti` invece di inventare valori. Da chiudere: Modulo B, dove `ffprobe` è
già usato.

### R13 — Loudness fuori dalle impronte

`impronte.nodo_audio` identifica *quale* audio è montato (firma, versione, hash, durata),
non *come suona*: i parametri −14 LUFS / ≤ −1 dBTP non entrano nell'impronta. Un cambiamento
di normalizzazione che non cambia gli asset non invaliderebbe il mix. Va affrontato quando
le misure entreranno nel flusso (Modulo B).

### R14 — Nessuna migrazione dei progetti esistenti

Nessun progetto è stato convertito alla timeline o al contratto testuale. I tre Reel di
riferimento (`prj_5a32d5e07a` rev. 100, `prj_4775e0f274` rev. 6, `prj_0614530f2c`) e il
database non sono stati toccati. La migrazione, se mai servirà, sarà una decisione
separata e reversibile.

---

## 3. Rischi noti del collegamento futuro

| Rischio | Perché | Come si previene |
|---|---|---|
| doppio rendering reale | se il Modulo C disegna i testi dal renderer nuovo **e** da quello vecchio | `verifica_unico_disegnatore` va chiamata nel percorso di render, non solo nei test |
| revisioni «fantasma» | se qualcuno continua a chiamare `render_state.impronta_progetto` accanto a `impronte.calcola` | un solo punto di calcolo; l'altro va deprecato con avviso |
| firma montata ma non dichiarata | se il mixer continua a usare `asset_attuale()` | `firma_resolver.risolvi` deve essere l'unica porta; l'export deve registrare `sha256` nel manifest |
| regressione sull'istituzionale | se un endpoint richiama `approva_variante` | l'endpoint `app.py:1695` va cambiato in `approva_in_libreria` nel Modulo A, con test di non regressione sull'hash |
