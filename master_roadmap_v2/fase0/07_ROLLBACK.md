# FASE 0 — Rollback

**Documento**: 07 di 09 · **Versione**: 1.0 · **Data**: 19 novembre 2026
**Principio**: la Fase 0 non modifica nulla di esistente, quindi il rollback è
l'eliminazione di ciò che è stato **aggiunto**. Nessun dato da ripristinare, nessuna
migrazione da invertire, nessun backup da rilanciare.

---

## 1. Perché il rollback è semplice

| Cosa è stato aggiunto | Dove | Effetto se rimosso |
|---|---|---|
| `kora_studio/core/` (5 moduli) | nuovo pacchetto | nessuno: nessun modulo esistente lo importa |
| `tests/kora_studio/test_fase0_*.py` (6 file, 94 test) | nuova cartella di test | nessuno: sono test isolati |
| `master_roadmap_v2/fase0/` (questi documenti) | documentazione | nessuno |

Non sono stati toccati: `kora_studio/agents/*`, `kora_studio/api/*`, `kora_studio/db/*`,
`kora_data/*`, i tre Reel, l'asset istituzionale, il tag
`v3.7.5.2-mac-intel-baseline`, i backup, la cartella di consolidamento.

---

## 2. Rollback del codice (Git)

### 2.1 Sul Mac operativo, se la Fase 0 è solo in prova

```bash
cd <cartella KORA>/openmontage
git switch --detach c84ee02        # si torna esattamente alla baseline
git status --short                 # atteso: nessuna modifica
```

Se la prova era su un branch locale e non c'è nulla da conservare:

```bash
git branch -D <branch-di-prova>
git clean -nd                      # elenca ciò che sarebbe rimosso, senza rimuovere
```

`git clean -fd` va usato **solo** dopo aver letto l'elenco: rimuove i file non tracciati,
compresi eventuali file dell'utente.

### 2.2 Sul repository (se la Fase 0 va ritirata)

```bash
git revert <commit-fase-0>          # annulla il commit aggiungendo un commit inverso
# oppure, se il branch non è mai stato unito alla baseline:
git branch -D arena/36db4987-openmontage   # solo dopo aver esportato il necessario
```

Il `revert` è preferibile: conserva la storia e non richiede di riscrivere nulla.

---

## 3. Rollback dell'installazione (se il Mac è stato aggiornato)

Il mandato **non** prevede aggiornamento del Mac operativo. Se comunque fosse stato fatto:

1. chiudere KORA;
2. ripristinare la cartella dell'applicazione dallo zip della 3.7.5.2 conservato nel
   consolidamento (`1Y45rIGxF8aomYlb9j8wBu3td5VtphNaz`) o dal backup locale;
3. ricreare l'ambiente Python con `requirements.txt` della 3.7.5.2;
4. riavviare e verificare: 3 Reel presenti, revisioni invariate, firma con hash
   `d7d6ebae…52b2`;
5. **non** rilanciare `tools/baseline_3752/consolida_backup_3752.sh` (strumento già
   eseguito, non idempotente).

---

## 4. Rollback parziale (il caso più probabile)

Si vuole tenere parte del lavoro. Ogni componente è indipendente:

| Si vuole tenere | Si può rimuovere |
|---|---|
| solo impronte e manifest | `firma_resolver.py`, `timeline.py`, `elemento_testo.py` + i rispettivi test |
| solo il resolver delle firme | `impronte.py`, `manifest_export.py`, `timeline.py`, `elemento_testo.py` + test |
| niente timeline | `timeline.py` + `test_fase0_timeline.py` (nessun altro modulo lo importa, tranne i test di integrazione) |

L'unico legame interno è `timeline.impronta_timeline()` → `impronte.impronta()` e
`test_fase0_integrazione.py`, che usa tutti e cinque. Rimuovendo un modulo vanno rimossi i
test di integrazione o adattati.

---

## 5. Verifica dopo il rollback

```bash
git log --oneline -1                              # HEAD deve essere c84ee02 o il revert
git diff --stat c84ee02 HEAD                      # atteso: vuoto
python3 -m pytest tests/ -q --continue-on-collection-errors | tail -3
```

Il numero di PASS/FAIL deve tornare **esattamente** a quello della baseline misurata nello
stesso ambiente (in sandbox: 3015 PASS / 166 FAIL / 20 ERROR / 195 SKIP).

---

## 6. Cosa non è reversibile (e quindi non è stato fatto)

* nessuna migrazione di progetti o del database;
* nessuna riscrittura dell'asset istituzionale (sarebbe irreversibile senza backup);
* nessun tag spostato o cancellato;
* nessun backup sovrascritto.
