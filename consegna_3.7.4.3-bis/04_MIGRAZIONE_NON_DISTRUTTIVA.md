# 04 · Strategia di migrazione dei progetti esistenti (non distruttiva)

Obiettivo: portare i progetti già importati (a partire da `prj_5a32d5e07a`, revisione 61 → 65) al nuovo schema dei testi **senza perdere nulla**, con backup verificabile, identificazione stabile degli elementi e prevenzione dei doppioni. Nessuna installazione è stata eseguita e nessun progetto reale è stato toccato: questa è la strategia, da validare prima di scrivere codice.

---

## 1. Regole non negoziabili

1. **Nessuna cancellazione.** Un testo «unificato» non viene eliminato: viene marcato e conservato (campo ombra), così è sempre possibile risalire.
2. **Nessuna interpretazione al posto dell'utente.** Due testi diversi restano due elementi, anche se sembrano ridondanti: il pannello li mostra e lascia decidere.
3. **Nessuna modifica ai materiali, alle durate, all'audio o alla firma sonora.** La migrazione tocca solo i testi e le relative identità.
4. **Una nuova revisione, non una riscrittura.** Le fotografie esistenti (`project_versions`) restano intatte; la migrazione aggiunge una revisione con `motivo: "Migrazione testi 3.7.5"`.
5. **Idempotenza.** Rieseguire la migrazione non cambia nulla (guardia sull'impronta del contenuto normalizzato).
6. **Reversibilità.** Rollback = ripristino della revisione precedente + rimozione dei campi ombra; niente è «irreversibile per costruzione».

---

## 2. Fasi

### Fase 0 — Congelamento e backup (prima di qualsiasi scrittura)

```
kora_backup_<data>/
  kora_studio.db                 (copia a caldo: VACUUM INTO, non cp)
  progetti/<id>/                 (scene, preview, sottotitoli, cache)
  brand/sonic_signature/         (asset della firma: intoccato, solo copiato)
  MANIFEST_SHA256.txt            (impronta di ogni file del backup)
```

* il backup viene **verificato** rileggendo i SHA-256 e riaprendo il DB in sola lettura;
* se il backup non è integro, la migrazione non parte;
* la firma sonora non viene rigenerata né riscritta: si copia e si confronta il suo SHA-256 con `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` (se diverso, la migrazione si ferma e lo dichiara).

### Fase 1 — Inventario (sola lettura)

Per ogni progetto, per ogni scena, si raccoglie:

```jsonc
{
  "scena": 3, "uid": "8ecfe606…", "is_outro": false,
  "title_text": "Qualcosa sta cambiando.",
  "subtitle_text": "",
  "screen_texts": [{"testo": "Qualcosa sta cambiando.", "inizio": 0, "fine": 4}],
  "spoken_text": "",
  "classificazione": "A",          // vedi §3
  "motivo": "testo identico (normalizzato) a screen_texts[0]",
  "stili": {"scena": "uid:8ecfe606…", "elemento": ["0"]},
  "rischio": "basso"
}
```

L'inventario è un file (`inventario_testi.json`) che l'utente può leggere **prima** di applicare: è il contratto della migrazione.

### Fase 2 — Classificazione (le sei classi)

| classe | condizione | azione |
|---|---|---|
| **A** | `title_text` **uguale** (normalizzato: spazi, maiuscole, punteggiatura leggera) a un elemento editoriale | un solo elemento; `origine.campo_originale = "title_text"`, `nota` di unificazione; il campo ombra conserva il valore |
| **B** | `title_text` **diverso** da tutti gli elementi editoriali | **due** elementi: il titolo diventa elemento con ruolo `titolo`, `origine.fonte = "titolo_legacy"`, `stato = "da_verificare"` (il pannello lo evidenzia) |
| **C** | solo `title_text`, nessun elemento editoriale | un elemento, ruolo `titolo`, provenienza `titolo_legacy` |
| **D** | `subtitle_text` **uguale** a `spoken_text` (o vuoto) | i sottotitoli restano un canale separato: nessun elemento editoriale creato; se vuoto resta vuoto (nessuna derivazione automatica) |
| **E** | `subtitle_text` **diverso** da `spoken_text` e non vuoto | sottotitolo editoriale conservato come tale (`ruolo: "sottotitolo"`, `origine.fonte = "sottotitolo_parlato"`), **non** convertito in testo editoriale |
| **F** | nessun testo | nulla |

Nel progetto reale (revisione 61) le sette scene cadono in: **A** per 3 e 5, **C** per 6 (il titolo è la CTA, testo editoriale identico → in realtà A), **A** per 7 (outro: il titolo coincide con l'elemento), **F** per 1, 2, 4. L'inventario lo dirà scena per scena.

### Fase 3 — Identità stabile

* `scene_uid` esiste già (`ensure_scene_uids`); si conserva.
* Ogni elemento riceve `id = "el:<uid8>:<progressivo>"`, assegnato **una volta** e mai riusato.
* Gli override di tipografia salvati per **indice** (`tipografia.scene[…].testi["0"]`) vengono riscritti sull'id **solo** quando la corrispondenza è univoca; se due elementi collassano in uno, l'override dell'indice 0 vince e l'altro viene conservato in `ombre.override_orfani`.
* Nessun elemento viene rinumerato in futuro: l'eliminazione è `attivo: false`.

### Fase 4 — Scrittura e giornale

```jsonc
// <progetto>_migrazione_testi.json  (accanto al progetto, non dentro il DB)
{
  "protocollo": "kora-migrazione-testi/1",
  "progetto": "prj_5a32d5e07a",
  "revisione_prima": 65, "revisione_dopo": 66,
  "regole": ["A: unificazione per uguaglianza normalizzata", "B: conservazione con stato da_verificare", "..."],
  "scene": [
    {"numero": 3, "prima": {"title_text": "…", "screen_texts": [...]},
     "dopo": {"elementi": [{"id": "el:8ecfe606:0", "ruolo": "editoriale", "attivo": true,
                            "origine": {"fonte": "titolo_legacy", "campo_originale": "title_text"}}]},
     "ombre": {"title_text": "…", "subtitle_text": ""}}
  ],
  "conteggi": {"unificati": 4, "conservati": 0, "da_verificare": 0, "creati": 0},
  "impronta": "sha256:…"
}
```

Campi ombra aggiunti alla scena (in sola lettura per il motore):

```jsonc
"testi_legacy": {"title_text": "…", "subtitle_text": "…", "migrato_il": "…", "revisione": 65}
```

Il motore **non li legge**; servono al rollback, alla diagnosi e all'utente che vuole rivedere com'era.

### Fase 5 — Verifica prima di dichiarare concluso

1. ogni scena ha almeno lo stesso numero di testi **visibili** di prima (nessuno scomparso);
2. ogni testo unificato ha un solo elemento disegnabile (nessun doppione);
3. i testi di classe B sono presenti e marcati `da_verificare`;
4. le durate, i materiali, l'audio e la firma sono bit-identici (confronto SHA-256 prima/dopo);
5. il numero di revisioni è cresciuto di uno e le precedenti sono intatte;
6. il collaudo del §05 passa.

### Fase 6 — Rollback

* ripristino della revisione precedente (meccanismo già esistente: `project_versions` + `director.ripristina_progetto`);
* ripristino di `storyboard_json` e `preferences_json` dal backup **per intero**;
* rimozione dei campi ombra e del giornale di migrazione;
* verifica SHA-256 contro `MANIFEST_SHA256.txt`;
* la migrazione rifiuta di partire se esiste già un giornale con esito `applicata` e impronta diversa (evita doppie applicazioni su stati diversi).

---

## 3. Pseudocodice

```python
def migra_progetto(project_id: str, *, applica: bool) -> dict:
    backup = crea_backup(project_id)                  # fase 0, verifica SHA
    if not backup["integro"]:
        return {"ok": False, "motivo": "backup non integro: nessuna scrittura"}

    inventario = inventaria(project_id)                # fase 1, sola lettura
    piano = classifica(inventario)                     # fase 2, classi A-F
    piano = assegna_identita(piano)                    # fase 3, id stabili una volta sola
    if piano["impronta"] in giornali_gia_applicati(project_id):
        return {"ok": True, "saltato": True, "motivo": "già applicata (impronta identica)"}
    if not applica:
        return {"ok": True, "anteprima": piano}        # dry-run: mostra e basta

    with transazione(project_id) as tx:
        scrivi_scene(tx, piano)                        # elementi + campi ombra
        riscrivi_override(tx, piano)                   # indice -> id, solo se univoco
        revisione = nuova_revisione(tx, motivo="Migrazione testi 3.7.5")
        scrivi_giornale(project_id, piano, revisione)
    verifica = verifica_migrazione(project_id, piano)   # fase 5
    return {"ok": verifica["ok"], "piano": piano, "verifica": verifica}
```

`dry-run` è il default: il pannello mostra classi, conteggi e l'elenco «da verificare» prima di applicare.

---

## 4. Casi limite e come si trattano

| caso | trattamento |
|---|---|
| `title_text` uguale **a uno solo** di più testi editoriali | unificazione con quell'elemento; gli altri restano |
| `title_text` con maiuscole/spazi diversi | uguaglianza normalizzata → classe A, con nota della differenza testuale conservata in ombra |
| `title_text` presente su una scena outro | classe A (l'outro non disegna titoli legacy); nessun elemento duplicato |
| due scene con lo stesso testo | restano due elementi: sono due momenti distinti |
| testi con `fine <= inizio` | non si correggono: si segnalano (`da_verificare`), perché la correzione è una scelta dell'utente |
| progetto con `tipografia.scene` per numero (non per uid) | migrazione a `uid:…` già esistente (`chiave_di_scena`); se ambigua, si conserva la chiave numerica come origine |
| progetto già migrato da una versione precedente | impronta identica → salto; impronta diversa → rifiuto e richiesta di revisione del piano |
| progetto con `locks.caption` | nessuna scrittura sui testi: si dichiara «bloccato» e si esclude dal lotto |

---

## 5. Che cosa la migrazione **non** fa

* non elimina titoli o sottotitoli considerati «sospetti»: li classifica;
* non tocca il `reel_spec` originale (resta in `preferences_json` come storia dell'importazione);
* non cambia il comportamento del render: quello è compito della release successiva, ed è separato;
* non rigenera PNG, clip, audio o firma;
* non riordina le scene né rinumera gli elementi.

---

## 6. Ordine consigliato nella release (dopo validazione)

1. schema e identità (lettura/scrittura dei nuovi campi, vecchi campi ancora accettati);
2. doppio binario: il render continua a usare i campi di oggi, ma **genera** il piano effettivo e lo confronta (nessun cambiamento visibile, solo diagnosi);
3. migrazione `dry-run` sui progetti reali + rapporto;
4. attivazione del piano effettivo come unico consumatore;
5. migrazione applicata con backup, una nuova revisione per progetto;
6. rimozione dei rami legacy (solo dopo un ciclo di collaudo verde).

Questo ordine permette di fermarsi in qualsiasi punto senza lasciare il progetto in uno stato che il motore dell'epoca non sa leggere.
