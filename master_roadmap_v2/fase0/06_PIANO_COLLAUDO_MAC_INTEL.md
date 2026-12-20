# FASE 0 — Piano di collaudo sul Mac Intel operativo

**Documento**: 06 di 09 · **Versione**: 1.0 · **Data**: 20 dicembre 2026
**Ambiente di destinazione**: Mac Intel, **macOS 15.8.1** (x86_64), Python 3.12.10,
FFmpeg 8.0.1-tessus, installazione KORA 3.7.5.2 già in uso
**Durata stimata**: 45–60 minuti
**Aggiornato in Fase 0-bis**: piano senza switch Git e senza comandi distruttivi.
**Regola**: il collaudo **non** installa nulla, **non** chiama servizi a consumo, **non**
rigenera firme e **non** tocca i tre Reel. Se un passo fallisce, ci si ferma e si annota.

---

## 0. Prima di iniziare

| Voce | Come verificarla |
|---|---|
| Baseline intatta | `git rev-parse c84ee02` → `c84ee02`; `git tag -l 'v3.7.5.2*'` → il tag c'è |
| Nessuna modifica ai dati | l'hash dell'asset istituzionale è `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` |
| Copia di sicurezza | la cartella di backup 3.7.5.2 già consolidata resta la via di ritorno |
| Rete | serve solo per `git fetch`; il collaudo funzionale è offline |
| Credenziali | nessuna: nessun passo richiede chiavi API |

Segnare l'ora di inizio: `date -u +"%Y-%m-%dT%H:%M:%SZ"`.

---

## 1. Preparare una copia isolata sul Mac (10 min)

**Correzione Fase 0-bis (vincolo del PO).** L'installazione in uso **non** si tocca: nessun
`git switch`, `git checkout`, `git reset` o `git clean` al suo interno. Il collaudo si fa su
una copia separata, e il codice della Fase 0-bis si estrae **nella copia** con `git archive`.

```bash
# 1. copia separata (ditto conserva permessi e metadati; non cancella nulla)
ditto "<cartella KORA>" "$HOME/KORA_collaudo_0bis"

# 2. nella copia: si preleva il codice senza cambiare branch né toccare l'installazione
cd "$HOME/KORA_collaudo_0bis/openmontage"
git fetch origin
git log --oneline -3                          # deve comparire il commit della Fase 0-bis
git archive <commit-fase-0-bis> | tar -x -C "$HOME/KORA_collaudo_0bis/openmontage"
```

Nell'installazione in uso **non** si esegue alcun comando `git`: resta com'è, sul branch e
sul commit che sta usando adesso.

Verifica che **non** sia cambiato nulla di ciò che l'app usa:

```bash
git diff --stat c84ee02 HEAD -- kora_studio/agents kora_studio/api kora_studio/db kora_data
```

Atteso: **solo** file nuovi sotto `kora_studio/core/` e `tests/kora_studio/test_fase0_*`
(oltre ai documenti). Se compaiono modifiche in `kora_studio/agents`, `api`, `db` o
`kora_data`, **fermarsi**.

---

## 2. I 94 collaudi dei contratti (5 min)

```bash
python3 -m pytest tests/kora_studio/test_fase0_*.py tests/kora_studio/test_fase0bis_v*.py -q
```

Atteso: `165 passed` (94 della Fase 0 + 71 della Fase 0-bis). Nessun test richiede FFmpeg, Node o rete: se manca qualcosa
nell'ambiente, il test lo dice invece di saltare.

---

## 3. Comparativa con la baseline, sullo stesso Mac (25–35 min)

Due esecuzioni della suite completa, stesso interprete, stesso `pip freeze`:

```bash
# A — baseline, in una cartella nuova creata da mktemp (nessuna cancellazione)
BASE=$(mktemp -d "${TMPDIR:-/tmp}/kora_base.XXXXXX")
git archive c84ee02 | tar -x -C "$BASE"
(cd "$BASE" && python3 -m pytest tests/ -q --continue-on-collection-errors --junitxml="$BASE/base_mac.xml")

# B — Fase 0-bis, nella copia isolata (non nell'installazione in uso)
cd "$HOME/KORA_collaudo_0bis/openmontage"
python3 -m pytest tests/ -q --continue-on-collection-errors --junitxml="$HOME/KORA_collaudo_0bis/head_mac.xml"
```

Confronto **per singolo collaudo**:

```bash
python3 - <<'PY'
import xml.etree.ElementTree as ET
def carica(p):
    d = {}
    for c in ET.parse(p).iter("testcase"):
        stato = "PASS"
        for f in c:
            if f.tag == "failure": stato = "FAIL"
            elif f.tag == "error": stato = "ERROR"
            elif f.tag == "skipped": stato = "SKIP"
        d[f"{c.get('classname')}::{c.get('name')}"] = stato
    return d
a, b = carica("/tmp/base_mac.xml"), carica("/tmp/head_mac.xml")
comuni = set(a) & set(b)
peggiorati = [(k, a[k], b[k]) for k in comuni if a[k] in ("PASS","SKIP") and b[k] in ("FAIL","ERROR")]
nuovi = set(b) - set(a)
print("peggiorati:", len(peggiorati))
for p in peggiorati: print("  ", p)
print("nuovi:", len(nuovi), "non PASS:", [k for k in nuovi if b[k] != "PASS"])
PY
```

**Criterio di superamento**: `peggiorati == 0`, `nuovi` tutti `PASS`, e i FAIL/ERROR
residui coincidono con quelli della baseline **per nome**, non solo per numero.

---

## 4. Prova d'uso reale, in sola lettura (10 min)

Sul Reel Teaser 02 (`prj_4775e0f274`, revisione 6, 625 frame) e su `prj_5a32d5e07a`
(revisione 100), con l'app **avviata come sempre**:

| Passo | Cosa si fa | Cosa si deve vedere |
|---|---|---|
| 4.1 | aprire il progetto e la sua anteprima | nulla di diverso da prima: la Fase 0 non ricabla l'app |
| 4.2 | aprire Brand Profile → firma sonora | l'asset istituzionale è lo stesso file, stesso hash |
| 4.3 | ascoltare la firma | stessa durata dichiarata (2,586 s) |
| 4.4 | creare un render breve dell'anteprima | identico alla baseline per durata e frame |
| 4.5 | misurare il mix finale | target −14 LUFS, ≤ −1 dBTP come prima |
| 4.6 | controllare che i tre Reel siano intatti | revisioni invariate, nessun progetto cestinato o duplicato |

Nessuna di queste operazioni passa dai contratti nuovi: servono a dimostrare che la Fase 0
**non disturba** ciò che funziona.

---

## 5. Verifica dei contratti sui dati veri (5 min)

Sola lettura, dalla cartella del progetto, con un progetto copiato in `/tmp` (mai
l'originale):

```bash
python3 - <<'PY'
import json, shutil, pathlib, tempfile
from kora_studio.core import timeline, impronte, elemento_testo as et

sorgente = pathlib.Path.home() / "KORA" / "kora_data" / "projects" / "prj_4775e0f274.json"  # adattare al percorso reale
progetto = json.loads(sorgente.read_text(encoding="utf-8"))

tl = timeline.costruisci(progetto)
print("frame:", tl["totale_frame"], "atteso 625")
print("scene:", [s["uid"] for s in tl["scene"]])
print("validazione:", timeline.valida(tl)["ok"], timeline.valida(tl)["avvisi"])

elementi = [e for s in progetto.get("storyboard", []) for e in et.importa(s.get("screen_texts") or [], scena=s.get("scene_number"), durata_scena=s.get("duration_sec"))["elementi"]]
print("elementi:", len(elementi), "un solo disegnatore:", et.verifica_unico_disegnatore(elementi)["ok"])

nodi = {"testi": impronte.nodo_testi(elementi),
        "video": impronte.nodo_video(timeline.scene_da_timeline(tl)),
        "audio": impronte.nodo_audio({"firma_id": "istituzionale"})}
stato = impronte.calcola(nodi)
print("impronta progetto:", stato["impronta_progetto"][:16], "…")
PY
```

Atteso: nessuna eccezione, `625` frame, validazione `True`, elenco avvisi eventualmente non
vuoto (è il suo mestiere), elementi tutti con un solo motore. **Il comando non scrive
nulla**: se il progetto viene modificato, è un difetto da segnalare subito.

---

## 6. Scheda di esito

| # | Passo | Esito (PASS/FAIL) | Note |
|---|---|---|---|
| 1 | codice sul Mac, nessuna modifica a `agents/api/db/kora_data` | | |
| 2 | 94 collaudi dei contratti | | |
| 3 | comparativa suite completa, `peggiorati == 0` | | |
| 4 | prova d'uso reale sui tre Reel | | |
| 5 | contratti sui dati veri, in sola lettura | | |
| 6 | asset istituzionale invariato (`d7d6ebae…52b2`) | | |
| 7 | nessuna chiamata a servizi a consumo durante il collaudo | | |

Firma del collaudo: data/ora di inizio e fine, macchina, versione di KORA, commit
verificato, `python3 -V`, `ffmpeg -version`, esito dei sette passi. Va allegato al rapporto
per ChatGPT insieme ai due file `base_mac.xml` e `head_mac.xml`.

---

## 7. Cosa **non** deve accadere

* nessun `git checkout` di branch che sposti la baseline;
* nessuna modifica a `kora_data`, database, revisioni o Media Vault;
* nessuna rigenerazione o sostituzione della firma;
* nessuna installazione (Node, Chromium, HyperFrames, pacchetti);
* nessuna chiamata TTS o ad altri servizi a consumo;
* nessun `git push` di tag.
