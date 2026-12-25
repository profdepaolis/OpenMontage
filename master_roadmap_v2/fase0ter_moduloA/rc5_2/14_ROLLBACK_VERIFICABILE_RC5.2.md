# RC5.2 · Rollback verificabile e AUTONOMO (macOS Intel, senza Git)

**Un rollback si fa una volta.** Nessun secondo tentativo manuale: se l'esito è FAIL si ferma tutto e si decide con il PO. Nessun backup viene cancellato. La firma istituzionale `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` non viene mai rigenerata. `~/Documents/Kora Studio Light` (installazione operativa) non viene mai toccato da questa procedura.
**Indipendenza:** la procedura usa solo `shasum`, `cp`, `mv`, `mkdir`, `python3` di sistema (tutti presenti su macOS Intel; `python3` è richiesto solo per la verifica finale opzionale della suite — può essere omesso senza bloccare il ripristino dei file). **Non richiede Git** né nell'installazione distribuita né nella copia di collaudo: i ripristini avvengono dai **backup copiati al momento dell'applicazione del pacchetto**, con manifest SHA256 incorporato in questo documento.

## 1. Quando si applica

- un test di Fase 2 del `13_…` fallisce sulla copia isolata;
- il collaudo applicativo non supera A1–A13;
- il PO ordina l'interruzione;
- si rileva una differenza rispetto alla baseline non spiegata dal pacchetto.

## 2. Precondizioni (prima di toccare qualunque cosa)

1. Il pacchetto è stato applicato alla **copia isolata** `$SESSA/installazione` (mai all'originale): la cartella deve contenere `RC52_BACKUP_MANIFEST.txt` (scritto dall'installer del pacchetto al momento dell'applicazione, con: percorso relativo, sha256 pre-applicazione, sha256 post-applicazione, timestamp). Se il manifest non esiste o non è completo → **FAIL Rollback**, nessun ripristino.
2. SHA256 di controllo della baseline (`fb7b710`), incorporati qui e verificabili senza Git:

```
cinematic_editor.py  a978689c8d82e5df8711d22e8dfbd526144297e8c943442189460f49434b301d
composizione.py      4ad61a37afe3ba4f0ce411ac075e8f4a120db7b1b6d8b6c1b259807cf7febac7
text_overlay.py      284af7190ed650cf58be0c6be80462e25af186e4ec3e7dac9cf73d2b32939828
kora_studio/media_tools.py  (valore atteso: quello registrato in RC52_BACKUP_MANIFEST.txt — non pubblicato nelle evidenze RC5.2)
```

> I primi tre hash sono i sorgenti citati in tutte le evidenze e riproducibili con `shasum`. Per gli altri file (`media_tools.py`, `director.py`) la verifica canonica è **contro `RC52_BACKUP_MANIFEST.txt`** registrato dall'installer del pacchetto: il manifest contiene `sha_pre` (baseline) per ogni file sostituito, e il §4 lo confronta uno a uno.

3. `$SESSA/SHA_INIZIALI.txt` (Fase 1 della procedura di collaudo) presente e leggibile.
4. `evidenze/` della sessione conservate: nessun rollback le elimina.
5. Nessun processo KORA attivo (`pgrep -fl 'KORA|ffmpeg|python'`) al momento del controllo.
6. Installazione operativa **dichiarata non toccala**: `shasum -a 256 "$HOME/Documents/Kora Studio Light/kora_data/kora_studio.db"` identico allo `SHA_INIZIALI` (o, se mai applicato lì per errore, STOP e segnalazione immediata al PO — nessun rollback autonomo sull'operativo).

## 3. Procedura sulla COPIA ISOLATA (l'unico luogo autorizzato), senza Git

### 3.a Verifica del manifest
```bash
test -f "$SESSA/installazione/RC52_BACKUP_MANIFEST.txt" || { echo "FAIL: manifest assente"; exit 2; }
wc -l "$SESSA/installazione/RC52_BACKUP_MANIFEST.txt"
```

### 3.b Ripristino dei file dal backup (copia esatta, non riscrittura manuale)
```bash
cd "$SESSA/installazione"
while IFS='|' read -r rel sha_pre sha_post ts; do
  case "$rel" in \#*|"") continue;; esac
  src="RC52_BACKUP/$rel"
  if [ -f "$src" ]; then
    cp -p "$src" "$rel" || { echo "FAIL ripristino $rel"; exit 2; }
    echo "ripristinato $rel"
  else
    echo "ASSENTE nel backup: $rel (non toccato)"
  fi
done < RC52_BACKUP_MANIFEST.txt
```

### 3.c Ripristino del test del pacchetto (se presente)
```bash
rm -f "$SESSA/installazione/tests/kora_studio/test_rc52_processo_render.py"
```
(il test è **parte del pacchetto**, non della baseline: il rollback lo rimuove, registrato nel manifest.)

### 3.d Se sono stati toccati dati di collaudo (DB/progetti della copia)
```bash
bash "$SESSA/collaudo/collaudo_isolamento_3753.sh" --macro 5 --sessione "$SESSA" \
  --backup "$SESSA/backups/<backup scelto>"
```
(I progetti dell'installazione reale non esistono mai in `$SESSA`: il duplicato di collaudo si butta con tutta la sessione.)

## 4. Verifica finale (obbligatoria — attesa dichiarata prima di eseguire)

| verifica | comando | atteso |
|---|---|---|
| Sorgenti di base | `shasum -a 256 kora_studio/agents/cinematic_editor.py kora_studio/agents/composizione.py kora_studio/agents/text_overlay.py` | `a978689c…` / `4ad61a37…` / `284af719…` |
| File da manifest | per ogni riga `sha_pre` del manifest: `shasum -a 256 <rel>` | uguale a `sha_pre` (baseline) |
| Test del pacchetto | `ls tests/kora_studio/test_rc52_processo_render.py` | assente |
| Firma | `shasum -a 256 .../kora_sonic_signature.mp3` | `d7d6ebae…` |
| DB copia | `shasum -a 256 "$SESSA/installazione/kora_data/kora_studio.db"` | secondo esito dichiarato dal collaudo precedente (o rollback macro 5 riuscito) |
| Installazione operativa | `shasum -a 256 "$HOME/Documents/Kora Studio Light/kora_data/kora_studio.db"` | invariata (Fase 1) |
| Suite di base (opzionale, solo se python3 presente) | `python3 -m pytest tests/kora_studio -q` | verde per identità di test vs baseline fb7b710 |

Se **una** verifica non torna: **FAIL Rollback** — nessun altro comando; conservare tutto; riportare al PO.

## 5. Cosa il rollback non fa (mai)

- non rigenera la firma; non tocca l'asset né la sua identità;
- non tocca i progetti reali (`prj_0614530f2c`, `prj_5a32d5e07a`, `prj_4775e0f274`) né la baseline 3.7.5.2;
- non cancella evidenze, backup, sessioni, `RC52_BACKUP/`;
- non usa Git, rete o provider AI;
- non modifica l'installazione operativa.

## 6. Registro

L'esito (PASS/FAIL) va annotato in `evidenze/ROLLBACK_<ts>.txt` della sessione con gli output del §3–§4. La decisione successiva spetta al Product Owner.
