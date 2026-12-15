#!/usr/bin/env python3
"""KORA Studio 3.7.2-hotfix.3 — stabilità delle anteprime del Typography Studio.

Corregge una cosa sola: il fotogramma di fondo dell'anteprima, più il pannello che
lo mostra. Il motore tipografico non viene toccato.

Difetto. Ogni richiesta scriveva nello stesso file

    kora_data/cache/tipografia/frame_<progetto>_<scena>.png

e lo rileggeva subito con `Image.open(...)`. Sotto concorrenza due cose andavano
storte, tutte e due viste sul codice vero:

* leggere il PNG mentre FFmpeg (di un'altra richiesta) lo sta ancora scrivendo →
  `SyntaxError: broken PNG file`, `OSError: image file is truncated`,
  `OSError: broken data stream when reading image file`;
* leggere il file condiviso dopo averlo scritto, mentre un'altra richiesta lo
  sostituisce con un istante diverso → anteprima con il fotogramma sbagliato
  (visibile sui video, dove ogni istante è un fotogramma diverso).

Correzione, quattro punti, tutti circoscritti:

1. ogni richiesta estrae su un file **proprio** e legge quello;
2. il PNG viene atteso stabile e **validato** (`Image.verify`) prima di essere usato;
3. la cache condivisa si aggiorna solo per copia + `os.replace`, atomico;
4. la lettura è **protetta**: se il fotogramma non è leggibile si usa il fondo
   neutro e l'anteprima risponde comunque. Mai `LOAD_TRUNCATED_IMAGES`.

Nell'interfaccia: numero progressivo per richiesta (le risposte obsolete vengono
scartate) e anteprima valida conservata in caso di errore transitorio.

Uso (sul Mac):

    python3 patch_anteprime_stabili.py --verifica --cartella "$HOME/Documents/Kora Studio Light"
    python3 patch_anteprime_stabili.py --applica  --cartella "$HOME/Documents/Kora Studio Light"
    python3 patch_anteprime_stabili.py --rollback "$HOME/KORA_backup_anteprime_<data>" --cartella "…"

`--verifica` non scrive nulla: dice se i punti da correggere sono individuabili una
volta sola in ciascun file. Se un file non è quello atteso si ferma senza toccare
niente. La ricerca è strutturale (spazi e indentazione non contano), così regge
anche se il sorgente installato è una revisione leggermente diversa.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

FILE = "kora_studio/agents/typography_studio.py"
FILE_TSX = "kora_studio/frontend/src/components/TypographyStudio.tsx"

IMPORT_DA_AGGIUNGERE = ("import os", "import shutil", "import time", "import uuid")

# --------------------------------------------------------------------------- #
# codice inserito nel motore (prima di _fotogramma_scena)
HELPER = '''def _attendi_file_stabile(percorso: Path, attesa: float = 10.0) -> bool:
    """Vero quando il file esiste e non sta più crescendo.

    3.7.2-hotfix.3 — copre anche il caso in cui l'estrazione sia stata lanciata
    senza attenderne la fine: si legge due volte la dimensione a 100 ms di
    distanza e la si considera definitiva solo se non cambia.
    """
    scadenza = time.monotonic() + attesa
    precedente = -1
    while time.monotonic() < scadenza:
        try:
            attuale = percorso.stat().st_size
        except OSError:
            time.sleep(0.05)
            continue
        if attuale > 0 and attuale == precedente:
            return True
        precedente = attuale
        time.sleep(0.1)
    return False


def _scarta(percorso: Any) -> None:
    """Rimuove i file di lavoro di questa richiesta (mai la cache condivisa)."""
    try:
        nome = Path(percorso).name
        if nome.startswith(".tmp_") or nome.startswith(".pub_"):
            Path(percorso).unlink()
    except (OSError, TypeError):
        pass


def _fotogramma_atomico(
    asset: dict[str, Any], secondo: float, condiviso: Path
) -> Optional[Path]:
    """Estrae un fotogramma isolato per richiesta; la cache condivisa si aggiorna a parte.

    3.7.2-hotfix.3 — prima ogni anteprima scriveva lo stesso
    `frame_<progetto>_<scena>.png` e lo rileggeva subito. Due difetti, entrambi
    visti sotto concorrenza:

    * leggere mentre FFmpeg scrive → `broken PNG file`, `image file is truncated`;
    * leggere il file condiviso dopo averlo scritto → un'altra richiesta poteva
      sostituirlo con un istante diverso (per i video: immagine sbagliata).

    Perciò ogni richiesta lavora su un file **proprio**, che valida e restituisce
    (è quello che verrà disegnato); il file condiviso di cache viene aggiornato
    solo per copia + `os.replace`, atomico sullo stesso filesystem.
    """
    condiviso = Path(condiviso)
    condiviso.parent.mkdir(parents=True, exist_ok=True)
    provvisorio = condiviso.with_name(f".tmp_{uuid.uuid4().hex}_{condiviso.name}")
    tenuto = False
    try:
        esito = _fotogramma_scena(asset, secondo, provvisorio)
        percorso = Path(esito) if esito is not None else provvisorio
        if not _attendi_file_stabile(percorso):
            return None
        if percorso.stat().st_size < 1024:
            return None
        from PIL import Image

        with Image.open(percorso) as prova:
            prova.verify()  # un PNG troncato non passa di qui
            if prova.size[0] < 2 or prova.size[1] < 2:
                return None

        # la cache condivisa non è indispensabile: se non si riesce ad aggiornarla
        # l'anteprima si disegna lo stesso con il fotogramma di questa richiesta
        pubblicazione = condiviso.with_name(f".pub_{uuid.uuid4().hex}_{condiviso.name}")
        try:
            shutil.copyfile(percorso, pubblicazione)
            os.replace(pubblicazione, condiviso)
        except OSError:
            try:
                pubblicazione.unlink()
            except OSError:
                pass
        tenuto = True
        return percorso
    except (OSError, ValueError, SyntaxError):
        return None
    finally:
        if not tenuto:
            try:
                provvisorio.unlink()
            except OSError:
                pass


def _base_sicura(percorso: Any) -> Any:
    """Fondo dell'anteprima, o fondo neutro se il fotogramma non è leggibile.

    3.7.2-hotfix.3 — un fotogramma corrotto non deve far fallire l'anteprima: si
    riprova una volta, poi si usa il fondo neutro. Il file di lavoro di questa
    richiesta viene rimosso appena letto. Nessun `LOAD_TRUNCATED_IMAGES`:
    disegnare un'immagine tagliata è peggio che dire «fondo non disponibile».
    """
    from PIL import Image

    if percorso:
        for _ in range(2):
            try:
                with Image.open(percorso) as immagine:
                    immagine.load()
                    pronto = immagine.convert("RGBA")
                _scarta(percorso)
                return pronto
            except (OSError, ValueError, SyntaxError):
                time.sleep(0.05)
        _scarta(percorso)
    return Image.new("RGBA", (LARGHEZZA, ALTEZZA), (12, 12, 12, 255))


'''

# --------------------------------------------------------------------------- #
# punti individuati nel motore
RE_CACHE = re.compile(
    r'^(?P<ind>[ \t]*)(?P<var>[A-Za-z_]\w*)\s*=\s*cache\s*/\s*f["\']frame_(?P<chiave>[^"\']*)["\']\s*$',
    re.MULTILINE,
)
RE_ESTRATTO = re.compile(
    r"^(?P<ind>[ \t]*)(?P<dest>[A-Za-z_]\w*)\s*=\s*_fotogramma_scena\(\s*asset\s*,\s*"
    r"(?P<quando>[^,\n]+?)\s*,\s*(?P<file>[A-Za-z_]\w*)\s*\)\s*if\s+asset\s+else\s+None\s*$",
    re.MULTILINE,
)
RE_LETTURA = re.compile(
    r'^(?P<ind>[ \t]*)if\s+(?P<cond>[A-Za-z_]\w*)\s+and\s+Path\(\s*(?P=cond)\s*\)\.is_file\(\)\s*:\s*\n'
    r'(?P=ind)[ \t]+(?P<base>[A-Za-z_]\w*)\s*=\s*Image\.open\(\s*(?P=cond)\s*\)\.convert\(\s*["\']RGBA["\']\s*\)\s*\n'
    r"(?P=ind)else\s*:\s*\n"
    r'(?P=ind)[ \t]+(?P=base)\s*=\s*Image\.new\(\s*["\']RGBA["\']\s*,\s*'
    r"\(\s*LARGHEZZA\s*,\s*ALTEZZA\s*\)\s*,\s*\([^)]*\)\s*\)\s*\n",
    re.MULTILINE,
)

# --------------------------------------------------------------------------- #
# punti individuati nell'interfaccia
RE_TSX_IMPORT = re.compile(r'import React, \{([^}]*)\} from "react";')
RE_TSX_STATO = re.compile(
    r"^(?P<ind>[ \t]*)const \[anteprima, setAnteprima\] = useState<TipografiaAnteprima \| null>\(null\);\s*$",
    re.MULTILINE,
)
RE_TSX_AVVIO = re.compile(
    r'^(?P<ind>[ \t]*)if \(!testoAttivo\) return;\s*\n(?P=ind)setAttesa\("anteprima"\);',
    re.MULTILINE,
)
RE_TSX_ESITO = re.compile(
    r'^(?P<ind>[ \t]*)setAnteprima\(esito\);\s*\n'
    r"(?P=ind)if \(!esito\.ok\) \{\s*\n"
    r'(?P=ind)[ \t]+setMessaggio\(\{ tipo: "info", testo: esito\.motivo \|\| "Anteprima non disponibile\." \}\);\s*\n'
    r"(?P=ind)\}",
    re.MULTILINE,
)
RE_TSX_CATCH = re.compile(
    r"^(?P<ind>[ \t]*)\} catch \(errore\) \{\s*\n(?P=ind)[ \t]+setMessaggio\(\{",
    re.MULTILINE,
)
RE_TSX_FINALLY = re.compile(
    r'^(?P<ind>[ \t]*)\} finally \{\s*\n(?P=ind)[ \t]+setAttesa\(""\);',
    re.MULTILINE,
)


def sha256(percorso: Path) -> str:
    return hashlib.sha256(percorso.read_bytes()).hexdigest()


# --------------------------------------------------------------------------- #
# motore
def analizza(testo: str) -> dict[str, object]:
    return {
        "cache": len(RE_CACHE.findall(testo)),
        "estratto": len(RE_ESTRATTO.findall(testo)),
        "lettura": len(RE_LETTURA.findall(testo)),
        "estratto_file": {voce[3] for voce in RE_ESTRATTO.findall(testo)},
        "cache_var": {voce[1] for voce in RE_CACHE.findall(testo)},
        "gia_patchato": "_fotogramma_atomico" in testo and "_base_sicura" in testo,
        "import_mancanti": [v for v in IMPORT_DA_AGGIUNGERE if testo.count(v + "\n") == 0],
    }


def applica(testo: str, rapporto: dict[str, object]) -> str:
    if rapporto["gia_patchato"]:
        return testo
    nuovo = testo

    def _lettura(match: re.Match[str]) -> str:
        return f"{match.group('ind')}{match.group('base')} = _base_sicura({match.group('cond')})\n"

    def _estrazione(match: re.Match[str]) -> str:
        ind = match.group("ind")
        return (
            f"{ind}{match.group('dest')} = _fotogramma_atomico(\n"
            f"{ind}    asset, {match.group('quando')}, {match.group('file')}\n"
            f"{ind}) if asset else None"
        )

    nuovo, letture = RE_LETTURA.subn(_lettura, nuovo)
    nuovo, estrazioni = RE_ESTRATTO.subn(_estrazione, nuovo)
    if letture != 1 or estrazioni != 1:  # pragma: no cover
        raise SystemExit(f"sostituzioni inattese: letture {letture}, estrazioni {estrazioni}")

    ancora = "def _fotogramma_scena("
    if ancora in nuovo:
        nuovo = nuovo.replace(ancora, HELPER + ancora, 1)

    mancanti = sorted(rapporto["import_mancanti"])  # type: ignore[arg-type]
    if mancanti:
        blocco = "\n" + "".join(f"{voce}\n" for voce in mancanti)
        posizione = nuovo.find("\nfrom __future__")
        if posizione >= 0:
            fine_riga = nuovo.find("\n", posizione + 1)
            nuovo = nuovo[: fine_riga + 1] + blocco + nuovo[fine_riga + 1:]
        else:
            nuovo = blocco.lstrip("\n") + nuovo
    return nuovo


# --------------------------------------------------------------------------- #
# interfaccia
def analizza_tsx(testo: str) -> dict[str, object]:
    regione = ""
    avvio = RE_TSX_AVVIO.search(testo)
    if avvio is not None:
        fine = testo.find("}, [projectId", avvio.start())
        regione = testo[avvio.start(): fine if fine > 0 else len(testo)]
    return {
        "import": len(RE_TSX_IMPORT.findall(testo)),
        "stato": len(RE_TSX_STATO.findall(testo)),
        "avvio": len(RE_TSX_AVVIO.findall(testo)),
        "esito": len(RE_TSX_ESITO.findall(regione)),
        "catch": len(RE_TSX_CATCH.findall(regione)),
        "finally": len(RE_TSX_FINALLY.findall(regione)),
        "gia_patchato": "anteprimaRichiesta" in testo,
    }


def applica_tsx(testo: str) -> str:
    if "anteprimaRichiesta" in testo:
        return testo

    def _import(match: re.Match[str]) -> str:
        voci = sorted({voce.strip() for voce in match.group(1).split(",") if voce.strip()})
        if "useRef" not in voci:
            voci.append("useRef")
            voci.sort()
        return "import React, { " + ", ".join(voci) + ' } from "react";'

    def _stato(match: re.Match[str]) -> str:
        ind = match.group("ind")
        return (
            f"{match.group(0)}\n"
            f"{ind}// 3.7.2-hotfix.3 — numero dell'ultima richiesta di anteprima: le risposte che\n"
            f"{ind}// arrivano dopo una più recente vengono scartate, non sovrascrivono il pannello\n"
            f"{ind}const anteprimaRichiesta = useRef(0);"
        )

    def _avvio(match: re.Match[str]) -> str:
        ind = match.group("ind")
        return (
            f"{ind}if (!testoAttivo) return;\n"
            f"{ind}const mia = ++anteprimaRichiesta.current;\n"
            f'{ind}setAttesa("anteprima");'
        )

    def _esito(match: re.Match[str]) -> str:
        ind = match.group("ind")
        return (
            f"{ind}// una risposta che arriva dopo una richiesta più recente non tocca lo schermo\n"
            f"{ind}if (mia !== anteprimaRichiesta.current) return;\n"
            f"{ind}if (esito.ok) {{\n"
            f"{ind}  setAnteprima(esito);\n"
            f"{ind}}} else {{\n"
            f"{ind}  // errore transitorio (fotogramma non ancora pronto, rete): resta\n"
            f"{ind}  // l'ultima anteprima valida, si avvisa soltanto\n"
            f'{ind}  setMessaggio({{ tipo: "info", testo: esito.motivo || "Anteprima non disponibile." }});\n'
            f"{ind}}}"
        )

    def _catch(match: re.Match[str]) -> str:
        ind = match.group("ind")
        return (
            f"{ind}}} catch (errore) {{\n"
            f"{ind}  if (mia !== anteprimaRichiesta.current) return;\n"
            f"{ind}  setMessaggio({{"
        )

    def _finally(match: re.Match[str]) -> str:
        ind = match.group("ind")
        return (
            f"{ind}}} finally {{\n"
            f'{ind}  if (mia === anteprimaRichiesta.current) setAttesa("");'
        )

    nuovo = RE_TSX_IMPORT.sub(_import, testo, count=1)
    nuovo = RE_TSX_STATO.sub(_stato, nuovo, count=1)

    # le correzioni di catch/finally valgono **solo** dentro mostraAnteprima:
    # il file ha altre funzioni con la stessa forma, e non vanno toccate
    avvio = RE_TSX_AVVIO.search(nuovo)
    if avvio is None:
        return nuovo
    inizio = avvio.start()
    fine = nuovo.find("}, [projectId", inizio)
    if fine < 0:
        return nuovo
    regione = nuovo[inizio:fine]
    regione = RE_TSX_AVVIO.sub(_avvio, regione, count=1)
    regione = RE_TSX_ESITO.sub(_esito, regione, count=1)
    regione = RE_TSX_CATCH.sub(_catch, regione, count=1)
    regione = RE_TSX_FINALLY.sub(_finally, regione, count=1)
    return nuovo[:inizio] + regione + nuovo[fine:]


# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Anteprime stabili (3.7.2-hotfix.3)")
    parser.add_argument("--cartella", default="/Users/rapace/Documents/Kora Studio Light")
    parser.add_argument("--verifica", action="store_true", help="non scrive nulla (default)")
    parser.add_argument("--applica", action="store_true")
    parser.add_argument("--solo-motore", action="store_true", help="non toccare l'interfaccia")
    parser.add_argument("--rollback", default="")
    args = parser.parse_args(argv)

    cartella = Path(args.cartella).expanduser().resolve()

    if args.rollback:
        origine = Path(args.rollback).expanduser().resolve()
        ripristinati = 0
        for relativo in (FILE, FILE_TSX):
            sorgente = origine / relativo
            bersaglio = cartella / relativo
            if not sorgente.is_file() or not bersaglio.parent.is_dir():
                continue
            shutil.copy2(bersaglio, bersaglio.with_name(bersaglio.name + ".primadelrollback"))
            shutil.copy2(sorgente, bersaglio)
            print(f"ripristinato {relativo}")
            ripristinati += 1
        if not ripristinati:
            print(f"ERRORE: il backup {origine} non contiene i file attesi")
            return 2
        print("Riavvia il backend per riprendere il modulo precedente.")
        return 0

    motore = cartella / FILE
    if not motore.is_file():
        print(f"ERRORE: {motore} non esiste")
        return 2

    testo = motore.read_text(encoding="utf-8")
    rapporto = analizza(testo)
    print(f"motore: {motore}")
    print(f"  sha256 attuale: {sha256(motore)}")
    print(f"  punti trovati: cache={rapporto['cache']} · estrazione={rapporto['estratto']} "
          f"· lettura={rapporto['lettura']}")
    print(f"  variabili: file condiviso {rapporto['estratto_file']} · cache {rapporto['cache_var']}")
    print(f"  già corretto: {rapporto['gia_patchato']} · import da aggiungere: {rapporto['import_mancanti'] or 'nessuno'}")

    if not rapporto["gia_patchato"] and (
        rapporto["lettura"] != 1 or rapporto["estratto"] != 1
    ):
        print("\nPunti non individuati una volta sola: non applico nulla.")
        print("Il file non è quello atteso: serve il sorgente dell'installazione.")
        return 3

    interfaccia = cartella / FILE_TSX
    tappa_tsx: dict[str, object] = {}
    if interfaccia.is_file() and not args.solo_motore:
        tsx = interfaccia.read_text(encoding="utf-8")
        tappa_tsx = analizza_tsx(tsx)
        print(f"interfaccia: {interfaccia}")
        print(f"  sha256 attuale: {sha256(interfaccia)}")
        print(f"  punti trovati: avvio={tappa_tsx['avvio']} · esito={tappa_tsx['esito']} "
              f"· catch={tappa_tsx['catch']} · finally={tappa_tsx['finally']}")
        print(f"  già corretta: {tappa_tsx['gia_patchato']}")
        if not tappa_tsx["gia_patchato"] and any(
            tappa_tsx[nome] != 1 for nome in ("import", "stato", "avvio", "esito", "catch", "finally")
        ):
            print("\nInterfaccia non riconosciuta: correggo solo il motore e te lo dico.")
            tappa_tsx = {}
    else:
        print("interfaccia: non presente o esclusa (--solo-motore)")

    if not args.applica:
        print("\nVERIFICA OK: con --applica verrebbero corretti motore e interfaccia.")
        print("Nessuna scrittura eseguita.")
        return 0

    correzioni: list[tuple[Path, str]] = []
    if not rapporto["gia_patchato"]:
        correzioni.append((motore, applica(testo, rapporto)))
    if tappa_tsx and not tappa_tsx["gia_patchato"]:
        correzioni.append((interfaccia, applica_tsx(interfaccia.read_text(encoding="utf-8"))))
    if not correzioni:
        print("\nNiente da fare: la correzione è già presente.")
        return 0

    for percorso, nuovo in correzioni:
        if percorso.suffix == ".py":
            try:
                ast.parse(nuovo)
            except SyntaxError as errore:
                print(f"\nERRORE: sintassi non valida in {percorso.name} ({errore}); non scrivo.")
                return 4
        if re.search(r"LOAD_TRUNCATED_IMAGES\s*=\s*True", nuovo):
            print("\nERRORE: la correzione non deve attivare LOAD_TRUNCATED_IMAGES; non scrivo.")
            return 4

    timbro = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = Path.home() / f"KORA_backup_anteprime_{timbro}"
    for percorso, nuovo in correzioni:
        relativo = percorso.relative_to(cartella)
        copia = backup / relativo
        copia.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(percorso, copia)
        provvisorio = percorso.with_name(percorso.name + ".nuovo")
        provvisorio.write_text(nuovo, encoding="utf-8")
        if percorso.suffix == ".py":
            ast.parse(provvisorio.read_text(encoding="utf-8"))
        shutil.copymode(percorso, provvisorio)
        os.replace(provvisorio, percorso)
        print(f"corretto {relativo} · sha256 {sha256(percorso)}")

    print(f"\nbackup in {backup}")
    print("Riavvia il backend: il processo in memoria usa ancora il file vecchio.")
    if any(percorso.suffix == ".tsx" for percorso, _ in correzioni):
        print("L'interfaccia va ricompilata (npm run build): il pannello continua a")
        print("funzionare anche senza, ma senza la protezione dalle risposte obsolete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
