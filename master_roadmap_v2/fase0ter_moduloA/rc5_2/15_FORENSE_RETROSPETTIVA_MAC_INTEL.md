# RC5.2 · Forense retrospettiva Mac Intel — acquisizione unica del 23 dicembre 2026

**Stato:** strumento pronto · **non eseguito** · nessuna installazione richiesta · esito consegnato al PO.
**File:** `forense/raccolta_forense_rc52.sh` (Bash 3.2, macOS Intel, sola lettura, autonomo).
**Mandato:** «un unico script cumulativo di acquisizione forense retrospettiva sul Mac, compatibile con Bash 3.2» (validazione condizionata, punto 7).

## Cosa raccoglie (una sola esecuzione)

| § dello script | contenuto | fonte |
|---|---|---|
| 0 | ambiente odierno (uname, macOS, disco) | comandi di sistema |
| 1 | identità dell'eseguibile FFmpeg dichiarato (sha, versione, path, `which -a`, ffprobe) | filesystem |
| 2 | scene_cache: `stat` completo (size/mtime/ctime/birth) + SHA256 delle clip e dei `.meta.json`; meta della preview difettosa (senza decodificare) | filesystem |
| 3 | correlazione temporale mtimes (clip → contrassegni → subtitles PNG → preview) per H-B; presenza di lock/tmp residui | filesystem |
| 4 | log applicativi del job `job_6f0ec873a9` (ricerca bounded in `~/Library/Logs`, `Application Support`, sessione di collaudo, `KORA_AUDIT_RC52`, `Kora Studio Light/kora_data`) | `grep -F` con tetto 100 MB/file |
| 5 | Unified Log macOS del 2026-12-23 (finestra 15:00–23:59 locale; il job è delle 19:41 locali): eventi `job_...`, vista ampia kora/ffmpeg, finestre per jetsam/memorystatus/ENOSPC/killed/timeout/cancell/signal | `log show` |
| 6 | crash report e segnalazioni di terminazione (DiagnosticReports: `.crash`/`.ips`/`.spin` riferibili a ffmpeg/KORA/montaggio) + estratto segnali | filesystem |
| 7 | pattern di timeout/cancellazione/esaurimento risorse nei log acquisiti | grep sulle sorgenti raccolte |
| 8 | stato dei processi **odierni** (non storico) e lock presenti nel progetto di collaudo | `ps` |
| 9 | DB in **sola lettura** (`mode=ro`): riga progetto duplicato/sorgente, elenco tabelle, schema delle tabelle job/render se presenti | `sqlite3` (guardato) |

## Cosa NON fa, per costruzione

nessuna installazione/aggiornamento · nessun render/codifica · nessun rollback/ripristino · nessuna rete · nessuna chiamata AI · nessun `sudo` · nessuna scrittura fuori dalla cartella di output `$OUT` · nessuna modifica a progetti, DB (mode=ro), asset o firma.

## Come si esegue (sul Mac Intel)

```bash
bash raccolta_forense_rc52.sh
# opzionale:  OUT=/percorso/di/output  SESSA=/Users/rapace/KORA_AUDIT_RC52  bash raccolta_forense_rc52.sh
```

Tempo atteso: 1–5 minuti (dipende da dimensione dei log del Mac). Output: `$OUT/SUMMARY.txt` + `meta/`, `raw/`, `logs/`. **Consegnare l'intera cartella nel Drive RC5.2** (o al PO). Non inviare via canali pubblici: i log possono contenere percorsi locali dell'utente.

## Sintassi di esito e disciplina (NOT_TESTED non è un difetto)

- `[OK]` = dato acquisito e salvato.
- `[NOT_TESTED]` = la fonte non esiste/non è accessibile (permessi TCC, log non presenti, `log` non disponibile). La sezione resta **NOT_TESTED per sempre**: non è richiesta, non è attesa, non attiva ulteriori cicli di richieste al Product Owner. Se `log show` manca di permessi, rilanciare il terminale **una sola volta** con accesso completo al disco; altrimenti accettare il NOT_TESTED.
- `[ERRORE]` = anomalia dello strumento: riportare la riga al PO con lo SUMMARY; nessuna azione implicita.
- Codice di uscita: `0` = script completato (anche con tutte sezioni NOT_TESTED). `2`/`3` = errore di uso/permessi.

## Cosa potrà (e cosa non potrà) dire l'esito

- se il job è stato fermato da un segnale/jetsam/timeout ⇒ evidenza in §5/§6/§7 → H-A;
- se le clip risultano modificate durante/dopo il mux ⇒ §2/§3 → H-B;
- se esistono montaggi multipli concorrenti ⇒ §4/§6/§8 (indizi) → H-D;
- se tutto risulta NOT_TESTED ⇒ **nessuna discriminazione**: la decisione sul pacchetto spetta al PO sulle evidenze sperimentali già raccolte (`11_RAPPORTO_COMPARATIVO_RC5.2.md` §1bis); nessun rinvio infinito.

Il 23 dicembre 2026 è passato: questa è un'acquisizione **retrospettiva** delle fonti che ancora esistono; non può risuscitare log già ruotati/eliminati, e non deve prometterlo.
