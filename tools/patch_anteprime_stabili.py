#!/usr/bin/env python3
"""KORA Studio 3.7.2-hotfix.3 — stabilità delle anteprime del Typography Studio.

Corregge UNA cosa sola: il fotogramma di fondo dell'anteprima.

Difetto: ogni richiesta scriveva nello stesso file

    kora_data/cache/tipografia/frame_<progetto>_<scena>.png

e lo rileggeva subito con `Image.open(...)`. Due anteprime sovrapposte (o un
cambio rapido di scena) potevano leggere il PNG **mentre FFmpeg lo stava ancora
scrivendo**: `SyntaxError: broken PNG file`, `OSError: image file is truncated`.

La correzione, in tre punti, non tocca il motore tipografico:

1. ogni richiesta estrae su un file **proprio** (nome univoco nella stessa
   cartella, per restare sullo stesso filesystem);
2. il PNG viene **validato** (`Image.verify`, dimensione minima) prima di essere
   pubblicato con `os.replace`, che è atomico: chi legge vede il file vecchio o
   quello nuovo, mai uno a metà;
3. la lettura del fondo è **protetta**: se il fotogramma non è leggibile si usa
   un fondo neutro e l'anteprima risponde comunque, senza eccezioni non gestite.
   Mai `LOAD_TRUNCATED_IMAGES`: un'immagine tagliata disegnata a metà è peggio di
   nessuna immagine.

Uso (sul Mac):

    python3 patch_anteprime_stabili.py --verifica --cartella "/Users/rapace/Documents/Kora Studio Light"
    python3 patch_anteprime_stabili.py --applica  --cartella "/Users/rapace/Documents/Kora Studio Light"
    python3 patch_anteprime_stabili.py --rollback "<cartella_backup>" --cartella "…"

`--verifica` non scrive nulla: dice se i tre punti sono individuabili una volta
sola. Se il file non è quello atteso si ferma senza modificare niente.
La ricerca è strutturale (indentazione e spazi non contano), così regge anche se
il sorgente cambia di una virgola.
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

# --------------------------------------------------------------------------- #
# 1. helper nuovo, inserito prima di _fotogramma_scena
HELPER = '''def _attendi_file_stabile(percorso: Path, attesa: float = 10.0) -> bool:
    """Vero quando il file esiste e non sta più crescendo.

    3.7.2-hotfix.3 — copre anche il caso in cui l'estrazione sia stata lanciata
    senza attenderne la fine: si leggono due volte la dimensione a 100 ms di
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


def _fotogramma_atomico(
    asset: dict[str, Any], secondo: float, condiviso: Path
) -> Optional[Path]:
    """Estrae un fotogramma isolato per richiesta e lo pubblica in modo atomico.

    3.7.2-hotfix.3 — prima ogni anteprima scriveva lo stesso
    `frame_<progetto>_<scena>.png` e lo rileggeva subito: due richieste sovrapposte
    potevano leggere il file mentre FFmpeg lo stava ancora scrivendo
    (`broken PNG file`, `image file is truncated`). Ora ogni richiesta lavora su
    un file suo, il PNG viene validato e solo allora pubblicato con `os.replace`,
    che è atomico perché resta nella stessa cartella.
    """
    condiviso = Path(condiviso)
    condiviso.parent.mkdir(parents=True, exist_ok=True)
    provvisorio = condiviso.with_name(f".tmp_{uuid.uuid4().hex}_{condiviso.name}")
    try:
        esito = _fotogramma_scena(asset, secondo, provvisorio)
        percorso = Path(esito) if esito is not None else provvisorio
        # se FFmpeg fosse stato lanciato senza attenderlo, il file crescerebbe
        # ancora: si aspetta che la dimensione resti ferma due letture di fila
        if not _attendi_file_stabile(percorso):
            return None
        if percorso.stat().st_size < 1024:
            return None
        from PIL import Image

        with Image.open(percorso) as prova:
            prova.verify()  # un PNG troncato non passa di qui
            if prova.size[0] < 2 or prova.size[1] < 2:
                return None
        os.replace(percorso, condiviso)
        return condiviso
    except (OSError, ValueError, SyntaxError):
        return None
    finally:
        try:
            if provvisorio.exists():
                provvisorio.unlink()
        except OSError:
            pass


def _base_sicura(percorso: Any) -> Any:
    """Fondo dell'anteprima, o fondo neutro se il fotogramma non è leggibile.

    3.7.2-hotfix.3 — un fotogramma corrotto non deve far fallire l'anteprima:
    si riprova una volta, poi si usa il fondo neutro. Nessun
    `LOAD_TRUNCATED_IMAGES`: disegnare un'immagine tagliata è peggio che dire
    «fondo non disponibile».
    """
    from PIL import Image

    if percorso:
        for _ in range(2):
            try:
                with Image.open(percorso) as immagine:
                    immagine.load()
                    return immagine.convert("RGBA")
            except (OSError, ValueError, SyntaxError):
                time.sleep(0.05)
    return Image.new("RGBA", (LARGHEZZA, ALTEZZA), (12, 12, 12, 255))


'''

IMPORT_DA_AGGIUNGERE = ("import os", "import time", "import uuid")

# regex: nome del file condiviso e riga che lo usa per l'estrazione
RE_CACHE = re.compile(
    r"^(?P<ind>[ \t]*)(?P<var>[A-Za-z_]\w*)\s*=\s*cache\s*/\s*f[\"']frame_(?P<chiave>[^\"']*)[\"']\s*$",
    re.MULTILINE,
)
RE_ESTRATTO = re.compile(
    r"^(?P<ind>[ \t]*)(?P<dest>[A-Za-z_]\w*)\s*=\s*_fotogramma_scena\(\s*asset\s*,\s*"
    r"(?P<quando>[^,\n]+?)\s*,\s*(?P<file>[A-Za-z_]\w*)\s*\)\s*if\s+asset\s+else\s+None\s*$",
    re.MULTILINE,
)
RE_LETTURA = re.compile(
    r"^(?P<ind>[ \t]*)if\s+(?P<cond>[A-Za-z_]\w*)\s+and\s+Path\(\s*(?P=cond)\s*\)\.is_file\(\)\s*:\s*\n"
    r"(?P=ind)[ \t]+(?P<base>[A-Za-z_]\w*)\s*=\s*Image\.open\(\s*(?P=cond)\s*\)\.convert\(\s*[\"']RGBA[\"']\s*\)\s*\n"
    r"(?P=ind)else\s*:\s*\n"
    r"(?P=ind)[ \t]+(?P=base)\s*=\s*Image\.new\(\s*[\"']RGBA[\"']\s*,\s*"
    r"\(\s*LARGHEZZA\s*,\s*ALTEZZA\s*\)\s*,\s*\([^)]*\)\s*\)\s*\n",
    re.MULTILINE,
)


def sha256(percorso: Path) -> str:
    return hashlib.sha256(percorso.read_bytes()).hexdigest()


def analizza(testo: str) -> dict[str, object]:
    cache = RE_CACHE.findall(testo)
    estratto = RE_ESTRATTO.findall(testo)
    lettura = RE_LETTURA.findall(testo)
    return {
        "helper_ancora": testo.count("def _fotogramma_scena("),
        "cache": len(cache),
        "estratto": len(estratto),
        "lettura": len(lettura),
        "cache_var": {voce[1] for voce in cache},
        "estratto_file": {voce[3] for voce in estratto},
        "gia_patchato": "_fotogramma_atomico" in testo and "_base_sicura" in testo,
        "import_mancanti": [voce for voce in IMPORT_DA_AGGIUNGERE if testo.count(voce + "\n") == 0],
    }


def applica(testo: str, rapporto: dict[str, object]) -> str:
    if rapporto["gia_patchato"]:
        return testo
    nuovo = testo

    # 3. il fondo diventa protetto
    def _lettura(match: re.Match[str]) -> str:
        return f"{match.group('ind')}{match.group('base')} = _base_sicura({match.group('cond')})\n"

    nuovo, quante_letture = RE_LETTURA.subn(_lettura, nuovo)

    # 2. ogni richiesta estrae su un file suo e pubblica il condiviso in modo atomico
    def _estrazione(match: re.Match[str]) -> str:
        ind = match.group("ind")
        return (
            f"{ind}{match.group('dest')} = _fotogramma_atomico(\n"
            f"{ind}    asset, {match.group('quando')}, {match.group('file')}\n"
            f"{ind}) if asset else None"
        )

    nuovo, quante_estrazioni = RE_ESTRATTO.subn(_estrazione, nuovo)

    # 1. helper, subito prima della funzione che estrae
    ancora = "def _fotogramma_scena("
    if ancora in nuovo:
        nuovo = nuovo.replace(ancora, HELPER + ancora, 1)

    for voce in rapporto["import_mancanti"]:  # type: ignore[union-attr]
        riga = f"{voce}\n"
        posizione = nuovo.find("\nfrom __future__")
        if posizione >= 0:
            fine_riga = nuovo.find("\n", posizione + 1)
            nuovo = nuovo[: fine_riga + 1] + riga + nuovo[fine_riga + 1:]
        else:
            nuovo = riga + nuovo

    if quante_letture != 1 or quante_estrazioni != 1:  # pragma: no cover
        raise SystemExit(f"sostituzioni inattese: letture {quante_letture}, estrazioni {quante_estrazioni}")
    return nuovo


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Anteprime stabili (3.7.2-hotfix.3)")
    parser.add_argument("--cartella", default="/Users/rapace/Documents/Kora Studio Light")
    parser.add_argument("--verifica", action="store_true", help="non scrive nulla (default)")
    parser.add_argument("--applica", action="store_true")
    parser.add_argument("--rollback", default="")
    args = parser.parse_args(argv)

    cartella = Path(args.cartella).expanduser().resolve()
    bersaglio = cartella / FILE
    if not bersaglio.is_file():
        print(f"ERRORE: {bersaglio} non esiste")
        return 2

    if args.rollback:
        origine = Path(args.rollback).expanduser().resolve()
        if (origine / FILE).is_file():
            origine = origine / FILE
        if not origine.is_file():
            print(f"ERRORE: il backup non contiene {FILE}")
            return 2
        salvato = bersaglio.with_suffix(".py.primadelrollback")
        shutil.copy2(bersaglio, salvato)
        shutil.copy2(origine, bersaglio)
        print(f"ripristinato {FILE} (stato precedente in {salvato.name})")
        return 0

    testo = bersaglio.read_text(encoding="utf-8")
    rapporto = analizza(testo)
    print(f"file: {bersaglio}")
    print(f"sha256 attuale: {sha256(bersaglio)}")
    print(f"punti trovati: cache={rapporto['cache']} · estrazione={rapporto['estratto']} "
          f"· lettura={rapporto['lettura']}")
    print(f"variabili coinvolte: {rapporto['estratto_file']} (file condiviso), "
          f"{rapporto['cache_var']} (cache)")
    print(f"già patchato: {rapporto['gia_patchato']}")
    print(f"import da aggiungere: {rapporto['import_mancanti'] or 'nessuno'}")

    if rapporto["gia_patchato"]:
        print("\nNiente da fare: la correzione è già presente.")
        return 0

    if rapporto["lettura"] != 1 or rapporto["estratto"] != 1:
        print("\nPunti non individuati una volta sola: non applico nulla.")
        print("Il file non è quello atteso: serve il sorgente dell'installazione")
        print("(kora_studio/agents/typography_studio.py) per procedere.")
        return 3

    if not args.applica:
        print("\nVERIFICA OK: con --applica il file verrebbe corretto nei tre punti.")
        print("Nessuna scrittura eseguita.")
        return 0

    nuovo = applica(testo, rapporto)
    if re.search(r"LOAD_TRUNCATED_IMAGES\s*=\s*True", nuovo) and not re.search(
        r"LOAD_TRUNCATED_IMAGES\s*=\s*True", testo
    ):
        print("\nERRORE: la patch non può introdurre LOAD_TRUNCATED_IMAGES=True; non scrivo.")
        return 4
    try:
        ast.parse(nuovo)
    except SyntaxError as errore:
        print(f"\nERRORE: la patch produrrebbe sintassi non valida ({errore}); non scrivo.")
        return 4

    timbro = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = Path.home() / f"KORA_backup_anteprime_{timbro}" / FILE
    backup.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(bersaglio, backup)
    provvisorio = bersaglio.with_name(bersaglio.name + ".nuovo")
    provvisorio.write_text(nuovo, encoding="utf-8")
    ast.parse(provvisorio.read_text(encoding="utf-8"))
    shutil.copymode(bersaglio, provvisorio)
    os.replace(provvisorio, bersaglio)
    print(f"\napplicato · backup in {backup.parent}")
    print(f"sha256 nuovo: {sha256(bersaglio)}")
    print("Riavvia il backend: il processo in memoria usa ancora il file vecchio.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
