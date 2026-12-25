# RC5.2 · Rollback verificabile del pacchetto 3.7.5.3+rc52-fix-processo

**Un rollback si fa una volta.** Nessun secondo tentativo manuale: se l'esito è FAIL si ferma tutto e si decide con il PO. Nessun backup viene cancellato. La firma istituzionale `d7d6ebae…` non viene mai rigenerata. `~/Documents/Kora Studio Light` (installazione operativa) non viene mai toccato da questa procedura.

## 1. Quando si applica

- un test di Fase 2 del `13_…` fallisce sulla copia isolata;
- A1–A13 non sono tutti superati;
- il PO ordina l'interruzione;
- si rileva una differenza rispetto alla baseline che non è spiegata dal pacchetto.

## 2. Precondizioni (checklist prima di toccare qualunque cosa)

1. Il backup di ripristino scelto **esiste ed è leggibile** (`ls -la "$SESSA/backups/"`); la copia isolata è l'unico oggetto che verrà modificato.
2. SHA dei tre sorgenti di **base** annotati (fb7b710): `a978689c…`, `4ad61a37…`, `284af719…`.
3. SHA delle 9+ protezioni annotati (`$SESSA/SHA_INIZIALI.txt` dalla Fase 1).
4. `evidenze/` della sessione conservate: nessun rollback le elimina.
5. L'installazione operativa è **dichiarata non modificata**: `shasum -a 256` sul DB reale resta quello del Fase 1 (nessun processo KORA attivo al momento del controllo).

## 3. Procedura sulla COPIA ISOLATA (l'unico luogo autorizzato)

### 3.a Ripristino del codice dallo stato base
```bash
cd "$SESSA/installazione"
git status --porcelain                       # deve elencare solo i file del pacchetto
git checkout fb7b710 -- kora_studio/media_tools.py \
                         kora_studio/agents/cinematic_editor.py \
                         kora_studio/agents/director.py
# il test del pacchetto viene rimosso, NON lasciato in suite:
git checkout fb7b710 -- tests/kora_studio/test_rc52_processo_render.py 2>/dev/null || \
  rm "$SESSA/installazione/tests/kora_studio/test_rc52_processo_render.py"
```
### 3.b Verifica del ripristino (è "verificabile" o non è un rollback)
```bash
shasum -a 256 kora_studio/agents/cinematic_editor.py \
              kora_studio/agents/composizione.py \
              kora_studio/agents/text_overlay.py
# atteso: identici a fb7b710 (a978689c… / 4ad61a37… / 284af719…)
python -m pytest tests/kora_studio -q
# atteso: i test di base verdi come identità di test rispetto alla baseline JUnit fb7b710
```
### 3.c Ripristino dei dati della sessione di collaudo
```bash
bash "$SESSA/collaudo/collaudo_isolamento_3753.sh" --macro 5 --sessione "$SESSA" \
  --backup "$SESSA/backups/<backup scelto>"
```
(Se il pacchetto è stato applicato a una copia che non contiene dati di produzione, il progetto duplicato di collaudo si **butta** con tutta la sessione: nessun progetto reale esiste solo dentro `$SESSA`.)

## 4. Verifica finale (obbligatoria, con esiti attesi scritti)

| verifica | comando | atteso |
|---|---|---|
| Sorgenti di base | `shasum -a 256 …/cinematic_editor.py …/composizione.py …/text_overlay.py` | `a978689c…` / `4ad61a37…` / `284af719…` |
| DB copia ripristinato | `shasum -a 256 "$SESSA/installazione/kora_data/kora_studio.db"` | uguale a SHA_INIZIALI.txt (macro 6 verifica l'originale) |
| Firma | `shasum -a 256 …/kora_sonic_signature.mp3` | `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` |
| Progetti protetti | `shasum`/`ls` su `prj_5a32d5e07a`, `prj_4775e0f274`, `prj_0614530f2c` | tipo, dimensione e mtime invariati |
| Installazione operativa | `shasum -a 256 "$HOME/Documents/Kora Studio Light/kora_data/kora_studio.db"` | identico a Fase 1 (non è mai stata toccata) |
| Suite di base | `pytest tests/kora_studio -q` | verde come identità vs baseline fb7b710 |

Se **una** verifica non torna: **FAIL Rollback** — nessun ulteriore comando; conservare tutto; riportare al PO.

## 5. Cosa il rollback non fa (mai)

- non rigenera la firma, non la ripara, non la sostituisce;
- non tocca i progetti sorgente (`prj_0614530f2c`, `prj_5a32d5e07a`, `prj_4775e0f274`);
- non cancella evidenze, backup, sessioni;
- non modifica la baseline 3.7.5.2;
- non ripristina nulla nell'installazione operativa (non ne ha bisogno: non è stata modificata).

## 6. Registro

L'esito del rollback (PASS/FAIL) va annotato in `evidenze/ROLLBACK_<ts>.txt` della sessione, con gli output dei §3–4. La decisione successiva spetta al Product Owner.
