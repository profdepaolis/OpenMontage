# KORA STUDIO 3.6.22 — Report: importazione e riconoscimento automatico dei materiali

Data: 12 dicembre 2026. Ambito: blocco `materiali` nel protocollo `kora-reel/2`, ricerca ordinata, riconoscimento dei nomi, anteprima e verifica, ricollegamento dei mancanti.
Ambiente dei test: sandbox Linux **senza FFmpeg, senza FFprobe**. Il Mac dell'utente li ha: le prove che dipendono dalla lettura dei video vanno rifatte lì con `verifica.sh`.

---

## 1. Cosa è stato implementato

**Protocollo (`kora_studio/reel_spec.py`)**
- Blocco facoltativo `materiali` a livello principale: `cartella`, `ricerca_automatica`, `ricerca_ricorsiva`, `associazione_automatica`.
- Accetta anche una stringa (`"materiali": "~/Desktop/…"`) come scorciatoia; `file://` viene ripulito con un avviso; chiavi sconosciute producono un avviso, non un errore; valori non booleani in quelle chiavi sono un errore bloccante.
- Il blocco viene restituito in `normalizza()` e documentato in `GET /api/reel/spec` → `materiali_blocco` (chiavi, default, ordine di ricerca, livelli di corrispondenza).
- File senza blocco: identici a prima.

**Motore di ricerca (`kora_studio/materiali_import.py`, nuovo)**
- `espandi_percorso()`: `~` → home reale, variabili d'ambiente espanse, percorsi relativi risolti rispetto alla cartella del JSON (o alla cartella di lavoro).
- `slug()`: confronto tollerante su accenti, maiuscole, spazi, underscore, trattini.
- Tre livelli di corrispondenza: **esatto → senza_maiuscole → normalizzato**, più **media_vault** come ultimo tentativo.
- Ricerca ricorsiva con profondità massima 6, tetto di 20 000 file, cartelle nascoste e di sistema saltate (`node_modules`, `Library`, `kora_data`, …).
- Ambiguità: due file ugualmente plausibili → **nessuna associazione**, i candidati vengono elencati.
- Duplicati: stesso nome di file in più cartelle → elencati; le varianti di nome non sono copie.
- Report con richiesti, individuati, mancanti, ambigui, duplicati, cartella usata, cartelle consultate, scene associabili, durata.

**API (`kora_studio/api/app.py`)**
- `POST /api/reel/materiali/verifica` — anteprima completa, non crea progetti e non copia file.
- `POST /api/reel/importa` — risoluzione nell'ordine del protocollo, copia nel Vault solo dei file trovati, associazione alle scene, report allegato alla risposta.
- `POST /api/projects/{id}/materiali/ricollega` — riabbina i mancanti di un progetto esistente, senza ricrearlo.
- `GET /api/fs/cartelle` — elenco reale delle cartelle (per «Sfoglia cartella»), con errore esplicito se macOS nega l'accesso.
- `GET` / `PUT /api/impostazioni/importazione` — cartella principale di lavoro, salvata in `kora_data/settings/importazione.json`.

**Interfaccia (`kora_studio/frontend/static/importa.html`)**
- Pulsanti: Seleziona JSON · Sfoglia cartella · Rileva automaticamente · Verifica materiali · Importa progetto · Ricollega materiali mancanti.
- Campi: percorso materiali, percorso del file JSON sul computer, progetto da ricollegare, cartella di lavoro.
- Anteprima tabellare dei materiali (stato, nome, tipo, percorso, scene) con i conteggi prima di importare.

**Montaggio / modello**
- `KoraDirector.collega_materiali()` assegna gli asset alle scene e conta solo le modifiche reali.
- Il progetto ricorda `materiali`, `materiali_scene` e il report dell'importazione: è ciò che rende possibile il ricollegamento.

---

## 2. Test eseguiti — PASS / FAIL

### Automatizzati (eseguiti qui)

| Gruppo | Esito |
|---|---|
| `tests/kora_studio/test_materiali_import.py` (32 test nuovi) | **PASS** |
| `test_reel_protocol_v2.py` (25) + `test_reel_import.py` (19) | **PASS** |
| Resto della suite `tests/kora_studio` (414 passati) | **PASS**, tranne i punti elencati sotto |

Copertura dei 32 test nuovi: `~` e percorsi relativi, slug con accenti/spazi/underscore, spazi e accenti nei nomi, sottocartelle, ricorsiva sì/no, cartella inesistente ignorata, riuso dello stesso file in più scene, ordine delle cartelle, duplicati su più cartelle, ambiguità, Media Vault solo se univoco, blocco assente (v1), blocco non valido, chiavi sconosciute, contratto in `/api/reel/spec`, collaudo 5 materiali/7 scene/23 s, foto estranee escluse, endpoint di verifica che non crea progetti, importazione con tutte le scene associate, percorso relativo al JSON, materiali mancanti elencati, ambiguità che lascia la scena vuota, associazione automatica spenta, ricollegamento, sfoglio cartelle, impostazioni (salvataggio, rifiuto, ripiego).

### Dal vivo (server 3.6.22 su porta 8090, data dir isolata)

| Verifica | Esito | Dettaglio |
|---|---|---|
| Versione | **PASS** | badge `Arena 3.6.22` |
| Collaudo «Il vento» con i 5 nomi reali | **PASS** | 5 richiesti, **5 individuati**, 0 mancanti, **7/7 scene associabili**, **23,0 s** |
| Foto estranee nella cartella | **PASS** | `VELA 7`, `VELA 8` mai entrate nello storyboard |
| Importazione del collaudo | **PASS** | 5 materiali, 0 mancanti, 7 scene associate, 5 asset distinti, riuso 1=2 e 3=6 |
| Ambiguità (`VELA-6.jpeg` con due candidati) | **PASS** | segnalati 2 candidati, scena 4 senza asset |
| Percorso relativo `./materiali` con `percorso_json` | **PASS** | cartella risolta accanto al JSON |
| `~` non esistente | **PASS** | avviso, si continua con gli altri passi |
| Sfoglia cartelle | **PASS** | `materiali`, `vuota` |
| Impostazioni cartella di lavoro | **PASS** | salvata e riletta |
| Ricollegamento su progetto con scene vuote | **PASS** | **7 scene collegate**, 5 individuati, 0 mancanti, 5 asset distinti |
| I sette pulsanti in `/importa` | **PASS** | presenti tutti |

### Non eseguibili in questa sandbox

| Verifica | Esito | Motivo |
|---|---|---|
| Lettura reale di `master_01_vela.mp4` / `master_02_mare.mp4` | **FAIL (non eseguita)** | nessun FFmpeg/FFprobe: il Vault non può leggere un video. Sul Mac sì. |
| Permessi macOS (Desktop/Documenti) | **FAIL (non eseguita)** | qui non esiste TCC di macOS; il percorso di errore 403 è scritto ma non provato |
| Importazione di file audio `.wav/.mp3/.aac` | **FAIL (non eseguita)** | richiede FFprobe |

---

## 3. Limiti residui, dichiarati

1. **Video e audio richiedono FFmpeg/FFprobe**: i nomi si riconoscono comunque, ma se il file non è leggibile finisce fra i mancanti con il motivo.
2. **Ricerca ricorsiva fino a 6 livelli e 20 000 file**: oltre, la cartella non viene scandita. Il limite evita che una cartella enorme blocchi l'import.
3. **Nessun collegamento simbolico seguito** nella scansione: evita cicli e uscite dalla cartella autorizzata.
4. **L'ordine di ricerca è fisso** (dichiarato nel file → accanto al JSON → cartella del JSON → cartella di lavoro → Vault → cartella scelta). La cartella scelta a mano arriva per ultima: se una cartella precedente risponde, vince quella.
5. **Duplicati**: viene usata la prima copia secondo l'ordine; le altre sono elencate, non scelte.
6. **Sfoglia cartella** elenca fino a 500 sottocartelle per volta.
7. **I video restano senza audio di scena** e il render resta 25 fps / 9:16: sono i limiti della 3.6.21, invariati.
