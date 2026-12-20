# FASE 0-bis — Elenco delle modifiche

**Documento**: 01 di 07 · **Data**: 20 dicembre 2026
**Base**: `19e57fc` (Fase 0 consegnata) · **Baseline**: `c84ee02`
**Criterio**: per ogni voce V01–V10, prima il collaudo che fallisce sulla Fase 0, poi la
correzione **minima**. Nessuna dipendenza nuova, nessuna migrazione implicita, nessuna
scrittura su progetti, database, asset o credenziali.

---

## 1. Riepilogo per file

| File | Righe cambiate | Voci | Cosa cambia |
|---|---|---|---|
| `kora_studio/core/elemento_testo.py` | +614 / −110 | V02, V03, V04, V05 | precedenza per campo con provenienza, piatto > annidato con conflitto dichiarato, copia profonda, un solo livello per ID |
| `kora_studio/core/firma_resolver.py` | +206 / −48 | V06, V07, V08 | `0`/`false` conservati, `stato` esplicito, parametri di montaggio, hash sempre verificato, nessun retrofit |
| `kora_studio/core/timeline.py` | +134 / −32 | V08 | firma con parametri canonici, tracce audio con tempi e frame, tracce dichiarate |
| `kora_studio/core/impronte.py` | +113 / −14 | V09 | durata del Reel e normalizzazione nel nodo audio, hash dell'asset video, grafo allineato e verificabile |
| `kora_studio/core/manifest_export.py` | +143 / −26 | V10 | tre revisioni obbligatorie, SHA dell'export, verifica severa degli asset, impronta dello snapshot |
| `kora_studio/agents/sonic_signature.py` | +138 / −57 | V01 | `approva_variante` non promuove più: adattatore del contratto unico; `carica_esterno` non sovrascrive l'istituzionale |
| `kora_studio/api/app.py` | +7 / −3 | V01 | l'endpoint conserva percorso e forma, dichiara `promozione: false` |
| `kora_studio/frontend/src/components/VoiceDirectorPanel.tsx` | +6 / −6 | V01 | il testo non promette più la sostituzione dell'ufficiale (sorgente; il bundle compilato è residuo dichiarato) |
| `tests/kora_studio/test_fase0_elemento_testo.py` | +5 / −5 | V03 | **unica** modifica a un test esistente: l'aspettativa piatto-su-annidato imposta dalla SPEC (dettaglio al §4) |
| `tests/kora_studio/test_fase0bis_v01.py` … `v10.py` | +1 282 (nuovi) | V01–V10 | 71 collaudi di accettazione |

Nessun altro file del repository è stato toccato. `git diff --stat 19e57fc -- kora_studio`
riporta 8 file sorgente, `+1 115 / −246`.

---

## 2. V01 — approvazione ≠ sostituzione

**Difetto (Fase 0).** `sonic_signature.approva_variante` copiava il file della variante sul
percorso ufficiale `brand/sonic_signature/kora_sonic_signature.*` e salvava l'ufficiale in
`ufficiale_precedente_<timbro>`. L'endpoint `POST /api/brand/firma/variante/{ident}/approva`
(`api/app.py:1690`) era il percorso utente reale. `firma_resolver.approva_in_libreria`
esisteva ma non era la strada percorsa.

**Correzione.**

1. `approva_variante` è ora un **adattatore minimo** del contratto unico
   `firma_resolver.approva_in_libreria`: la variante entra in libreria con il suo SHA-256,
   l'ufficiale non è destinazione di scrittura. L'invariante si misura due volte
   (impronta prima/dopo dentro il contratto, più un confronto diretto nell'adattatore), così
   anche il rifiuto per firma già presente resta verificabile.
2. La risposta conserva i campi storici (`ok`, `file`, `sha256`, `meta`) e aggiunge
   `promozione: false`, `sostituzione_ufficiale: false`, `istituzionale_invariato`,
   `istituzionale_prima/dopo`, `gia_in_libreria` (idempotenza).
3. `carica_esterno` (import di un file dell'utente) **non** sovrascrive più l'asset
   istituzionale: risponde `bloccato_da: "fase0bis/Q3"` e indica l'alternativa. La
   sostituzione richiede `consenti_sostituzione_ufficiale=True`, che nessun percorso
   dell'applicazione usa.
4. L'endpoint non cambia percorso né forma: cambia la docstring e aggiunge la dichiarazione.
   Nessuna migrazione, nessun alias rimosso.
5. Il pannello (sorgente TSX) non promette più «l'asset attuale resta come
   ufficiale_precedente_<data>».

**Residuo dichiarato (R2).** Il bundle compilato `frontend/out/_next/static/chunks/203vpwe29_j-u.js`
contiene ancora il testo vecchio: ricompilarlo richiede un giro di build/installazione, che
in questa fase è vietato. Va rifatto quando il PO autorizza l'aggiornamento dell'installazione.

---

## 3. V02–V05 — contratto dei testi

| Voce | Prima | Dopo |
|---|---|---|
| V02 precedenza | stile come blocco unico, `provenienza` per blocco | precedenza **per campo** (`manuale > piatto > annidato > preset > default`) con `provenienza` per campo |
| V02 valori falsi | `stile` copiato così com'era | `0`, `false`, `""` sono valori e restano; nessun default li sostituisce |
| V03 piatto/annidato | vinceva l'annidato | vince il **piatto** (SPEC §2.1), conflitto in `origine.conflitti` **e** in `conflitti` (sempre presente, anche vuoto) |
| V03 sinonimi | `size`/`famiglia` finivano in campi extra, due valori convivevano | un sinonimo è lo stesso campo: valore unico, vince la scrittura canonica, il disaccordo con valori diversi si dichiara |
| V04 immutabilità | copia superficiale: scrivere `timing.out` finiva nel dizionario del chiamante | `_piatto_semplice`/`_copia` su tutti gli strati; l'ingresso è identico prima e dopo |
| V05 unicità | il controllo guardava solo i **motori**: due copie dello stesso ID con lo stesso motore passavano | un ID = **un livello**: copie identiche deduplicate (`deduplicati`), copie diverse segnalate (`doppioni`), motore esterno assente = fallback dichiarato |

**Perché è una correzione e non un cambio di prodotto.** La SPEC_JSON 3.7.5.1 §2.1–§2.4
prescrive già questa precedenza; la Fase 0 l'aveva implementata per blocco invece che per
campo. Il comportamento cambia solo dove il file dichiara **due valori diversi per lo stesso
campo**: prima ne spariva uno in silenzio, ora vince il piatto e il fatto è scritto.

---

## 4. Il test esistente modificato (unico)

`tests/kora_studio/test_fase0_elemento_testo.py::test_conflitto_piatto_annidato_viene_dichiarato`

* prima: `vince == "annidato"`, contenuto atteso quello annidato;
* dopo: `vince == "piatto"`, contenuto atteso quello piatto (col commento «Fase 0-bis (V03)»).

Motivo: la Fase 0 aveva codificato nel test un comportamento contrario alla SPEC citata dal
mandato. Non è un test «aggiustato per far passare il codice»: è il test allineato alla
specifica, ed è l'unica riga di test preesistente toccata. Tutti gli altri 93 collaudi della
Fase 0 sono invariati e passano.

---

## 5. V06–V08 — firma e timeline

| Voce | Prima | Dopo |
|---|---|---|
| V06 `volume: 0` | `config.get("volume") or dati.get("volume")` → `None` | `0` è un valore; `ducking_musica: false` resta `False` |
| V06 `stato` | `abilitata` scavalcava uno `stato` esplicito | stato esplicito > `abilitata`, con `stato_origine` (`esplicito` / `abilitata` / `assente`) |
| V06 parametri | `punto_sec`, `ingresso_sec`, `livello_inferiore`, `fade_*`, `dissolvenza_finale_sec` persi | trasportati tutti; `secondo` resta come alias di `punto_sec` |
| V07 hash | `verifica_hash=False` spegneva il controllo; hash assente = montabile | hash **sempre** verificato, `bypass_rifiutato` + `nota_verifica` dichiarati; hash assente → `hash_mancante` |
| V07 legacy | la predefinita della libreria veniva applicata d'ufficio | progetto senza scelta e senza snapshot → `legacy_da_verificare`, bloccato, nessun retrofit |
| V07 ripieghi | assenza o file illeggibile potevano ripiegare | `firma_non_disponibile` esplicito, nessun ripiego silenzioso |
| V08 posizione | la timeline leggeva `firma["secondo"]` e ignorava `punto_sec` | parametri canonici: `posizione`, `punto_sec`, `ingresso_sec`, `volume`, `ducking`, `fade`, con tempi in secondi **e** frame |
| V08 tracce | nessuna traccia audio nella timeline | `tracce.audio` con voiceover/musica/ambienti, `dentro_il_reel`, `dichiarate`, `conteggi`, avvisi; accetta blocco singolo o lista, `inizio+durata` o `inizio+fine` |
| V08 progetto | — | la proiezione non modifica il progetto né le tracce (copia in ingresso) |

---

## 6. V09–V10 — impronte e manifest

**V09 (`impronte.py`).** Il nodo audio portava solo i nomi degli asset: portare una scena da
25 a 26 s **non** invalidava il mix, e un cambio di normalizzazione (LUFS/true peak) era
invisibile. Ora `nodo_audio` porta `durata_reel_sec`, `normalizzazione` (default dichiarato
−14 LUFS / −1 dBTP), tempi e hash di ogni traccia; `nodi_da_progetto` calcola la durata del
Reel dalle scene; `nodo_video` porta l'hash del contenuto quando è dichiarato. Il grafo è
stato allineato al documento (`render ← piano, anteprima, mix`, `anteprima` come artefatto
indipendente) e reso **verificabile** con `verifica_grafo()`, che i collaudi eseguono.

**V10 (`manifest_export.py`).** `verifica` rispondeva `ok: true` con revisioni `null`, hash
dell'export assente e hash dell'asset discorde. Ora:

* `revisioni` deve portare `corrente`, `generazione`, `export` identificati;
* l'export deve dichiarare uno SHA-256 **valido** (64 esadecimali) e coincidente col file;
* ogni asset deve dichiarare un hash valido e coincidente col file;
* protocollo e `versione_schema` devono essere riconosciuti;
* lo `snapshot` congelato ha `impronta_snapshot` e la verifica la ricalcola: modificare il
  manifest dopo la scrittura si vede;
* `stato()` distingue `fresco` / `obsoleto` / `sconosciuto` e, per un manifest obsoleto ma
  integro, risponde `storico_valido: true`: la storia non si riscrive.

---

## 7. Cosa **non** è cambiato

* `kora_studio/agents/firma.py`, `mixer.py`, `director.py`, `piano_composizione.py`,
  `production_json.py`, `render*.py`: **zero righe**. I consumatori backend della firma non
  sono stati ricablabi in questa fase (residuo R1, §8).
* Database, progetti (`prj_5a32d5e07a`, `prj_4775e0f274`, `prj_0614530f2c`), asset audio,
  credenziali, tag e baseline: intatti.
* Costante dell'asset istituzionale `d7d6ebae…52b2`: invariata, e nessuna chiamata TTS.

## 8. Residui dichiarati (non chiusi)

| Codice | Residuo | Perché non è chiuso qui | Cosa serve |
|---|---|---|---|
| **R1** | I consumatori backend (mixer/ascolto, preflight, piano, anteprima, render, QC/manifest) leggono ancora `firma.decisione()` + `sonic_signature.risolvi_per_reel`, non `firma_resolver.risolvi` | ricablarli tocca sei moduli di produzione e cambia il comportamento di Reel esistenti: è un modulo successivo, non una correzione chirurgica | autorizzazione esplicita del PO e un collaudo dedicato sui Reel reali in copia isolata |
| **R2** | Bundle frontend compilato con il testo vecchio | richiede build/installazione, vietate in questa fase | ricompilazione al prossimo aggiornamento autorizzato |
| **R3** | `tools/collaudo_teaser_originale.py` importa una firma sopra l'ufficiale senza `consenti_sostituzione_ufficiale=True`: sulla copia isolata verrà bloccato | lo strumento non si esegue in questa fase e non va modificato senza collaudo | decisione del PO: passare il flag nello strumento o cambiare lo strumento |
| **R4** | `posizione` testuale (`bottom`, `center`, …) resta un campo di stile (`stile.posizione`) e non viene proiettata in `geometria.x/y` | nessuna regressione: è la forma della SPEC; oggi nessun consumatore legge il contratto canonico, e `verso_legacy` riporta `posizione` in forma piatta, così l'adattatore per chi legge `testo["posizione"]` esiste già | nessuna azione in questa fase; quando i consumatori adotteranno il contratto dovranno leggere `stile.posizione` (o passare da `verso_legacy`) |
