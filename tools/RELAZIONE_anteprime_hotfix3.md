# KORA Studio 3.7.2-hotfix.3 — stabilità delle anteprime

**Stato: correzione scritta e verificata su riproduzione fedele. Non ancora applicata
al tuo albero** (vedi «Cosa manca» in fondo: serve il sorgente, perché la sandbox è
stata azzerata e `kora_studio/` non è più qui dentro).

---

## 1. Causa

`kora_studio/agents/typography_studio.py`, riga ~435:

```python
if estratto and Path(estratto).is_file():
    base = Image.open(estratto).convert("RGBA")
```

`estratto` è **un solo file condiviso per progetto e scena**:

```
kora_data/cache/tipografia/frame_<progetto>_<scena>.png
```

FFmpeg lo scrive; nello stesso istante la richiesta lo rilegge. Se due anteprime si
accavallano — o se cambi scena mentre la precedente sta ancora estraendo — la
seconda richiesta apre il PNG **mentre FFmpeg ci sta ancora scrivendo**. Pillow legge
l'intestazione, poi i dati finiscono prima del previsto ed esce:

* `SyntaxError: broken PNG file (chunk b'…')`
* `OSError: image file is truncated`

È per questo che 4 POST di fila tornano 200 e l'errore è intermittente: dipende da
chi arriva secondo.

## 2. Riproduzione (nuova, ripetibile, senza il tuo codice)

`tools/prova_anteprime_riproduzione.py` ricostruisce un modulo con la **stessa forma**
del punto incriminato, simula FFmpeg con uno scrittore lento a blocchi, e martella con
10 thread. Tre esecuzioni consecutive:

| | letture | errori |
|---|---|---|
| PRIMA (3.7.2) | 355 | **5** (`broken PNG file`, `image file is truncated`) |
| DOPO (hotfix.3) | 360 | **0** |

I messaggi d'errore sono esattamente i tuoi. File temporanei rimasti nella cache: **0**.

## 3. Correzione (tre punti, solo il fotogramma di fondo)

Il motore tipografico, i progetti, il DB, i materiali e le impostazioni artistiche
**non vengono toccati**: non cambiano né un pixel né un parametro.

1. **File per richiesta.** Ogni richiesta estrae su `.tmp_<uuid>_frame_….png`, nella
   stessa cartella (stesso filesystem, quindi pubblicazione atomica possibile).
2. **Validazione + `os.replace`.** Prima di pubblicare si controlla che il file esista,
   superi 1 KB, passi `Image.verify()` e abbia dimensioni sensate. Solo allora
   `os.replace` lo rende visibile come `frame_<progetto>_<scena>.png`: chi legge vede il
   file vecchio **o** quello nuovo, mai uno a metà. In più `_attendi_file_stabile()`
   aspetta che la dimensione resti ferma due letture di fila, nel caso in cui FFmpeg
   fosse stato lanciato senza attenderlo.
3. **Lettura protetta.** `_base_sicura()` apre il fondo e, se non è leggibile, riprova
   una volta e poi usa il fondo neutro `(12, 12, 12)`: l'anteprima risponde comunque,
   zero eccezioni non gestite. **Nessun `LOAD_TRUNCATED_IMAGES`** — disegnare
   un'immagine tagliata sarebbe peggio di dichiarare il fondo non disponibile.

I file temporanei vengono rimossi in `finally`, anche in caso di errore.

## 4. Interfaccia (`tools/frontend_anteprime_stabili.ts`, `tsc --strict` pulito)

Modulo puro, senza JSX: debounce 180 ms, numero progressivo per richiesta (le risposte
obsolete vengono **scartate**, non sovrascrivono l'anteprima buona), e su errore
transitorio resta a schermo l'ultima immagine valida con un avviso. Prova eseguita su
Node, 5 controlli su 5 superati:

```
PASS · debounce: 10 modifiche → 1 richiesta
PASS · nessuna sovrascrittura da risposta obsoleta
PASS · errore transitorio conserva l'ultima anteprima valida
PASS · errore transitorio avvisa senza svuotare
PASS · annulla() blocca la richiesta in attesa
```

## 5. Come si usa (prima si guarda, poi si scrive)

```
python3 tools/patch_anteprime_stabili.py --verifica --cartella "$HOME/Documents/Kora Studio Light"
```

Non scrive nulla: dice se i tre punti sono individuabili nel tuo file. Se il sorgente
è diverso da quello atteso si ferma e non modifica niente (è già successo con una
prova fatta su un file con indentazione differente: uscita 3, file intatto).

Se la verifica passa:

```
python3 tools/patch_anteprime_stabili.py --applica --cartella "$HOME/Documents/Kora Studio Light"
```

Fa il backup in `~/KORA_backup_anteprime_<data>/`, controlla la sintassi **prima** di
sostituire, scrive in modo atomico e stampa l'impronta SHA-256 nuova. Ripristino:

```
python3 tools/patch_anteprime_stabili.py --rollback "$HOME/KORA_backup_anteprime_<data>" --cartella "$HOME/Documents/Kora Studio Light"
```

## 6. Cosa manca (bloccato dal reset della sandbox)

La sandbox in cui lavoro è stata azzerata: `kora_studio/`, i pacchetti e i commit
dell'hotfix.2 non ci sono più, quindi **non posso** applicare la patch al tuo file
reale, integrare il modulo nell'interfaccia esistente (`TypographyStudio.tsx`),
confezionare lo zip con `aggiorna_kora_…sh` e verificare il riavvio reale del backend.

Resta da fare, appena mi dai il codice (lo zip dell'hotfix.2 o i due file):

* applicare la patch sul file vero e leggere il diff;
* integrare il debounce/anticipo nell'`TypographyStudio.tsx` reale e ricompilare;
* collaudo sul backend reale: ≥ 100 richieste con 2, 5, 10 concorrenti, stesse scene
  simultanee, cambi rapidi di scena e parametri, materiali fotografici e video
  (`tools/collaudo_anteprime_concorrenza.py`), zero PNG corrotti;
* pacchetto + backup + script di aggiornamento + verifica che il **processo** usi i
  moduli nuovi (via `/api/versione`: `hotfix`, `moduli`, `pid`);
* firma sonora, motori vocali, Voice ID e Cartesia: non sfiorati, zero chiamate.
