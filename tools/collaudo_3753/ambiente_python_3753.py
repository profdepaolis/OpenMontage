#!/usr/bin/env python3
"""Interprete Python per il collaudo (addendum RC5.1, A-RC5-09).

La RC5 creava un collegamento `copia/.venv -> RADICE/.venv`. Dentro il pacchetto
estratto `RADICE` è `app/`, dove `.venv` non esiste: il collegamento restava
appeso, e sul Mac la fase 2 partiva con un interprete che non c'era.

Qui l'interprete si **trova**, non si presume, e se serve un ambiente autonomo si
crea con `venv --without-pip --system-site-packages`:

* `--without-pip` ⇒ non c'è nessun pip da eseguire, quindi nessuna dipendenza può
  essere installata o aggiornata, nemmeno per sbaglio;
* `--system-site-packages` ⇒ i pacchetti già presenti sul sistema restano
  visibili: l'ambiente è autonomo come cartella, non come contenuto inventato.

Se un modulo richiesto manca anche dopo la creazione, lo strumento lo **dichiara**
e restituisce 3: la fase che lo ha chiamato diventa `NOT_TESTED`, mai un PASS.

Uso:
    python3 ambiente_python_3753.py --radice DIR [--cartella DIR] [--sessione DIR] \\
        [--richiede sqlite3,av] [--json]
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROVA_MODULO = "import importlib, sys; importlib.import_module(sys.argv[1])"


def _eseguibile(percorso: str) -> bool:
    if not percorso:
        return False
    if os.sep in percorso:
        return os.path.isfile(percorso) and os.access(percorso, os.X_OK)
    return shutil.which(percorso) is not None


def _moduli_mancanti(python: str, moduli: list[str]) -> list[str]:
    mancanti: list[str] = []
    for modulo in moduli:
        esito = subprocess.run(
            [python, "-c", PROVA_MODULO, modulo],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if esito.returncode != 0:
            mancanti.append(modulo)
    return mancanti


def _versione(python: str) -> str:
    esito = subprocess.run([python, "-V"], capture_output=True, text=True, timeout=60)
    return (esito.stdout or esito.stderr).strip()


def _crea_ambiente(base: Path, python3: str) -> tuple[str, str]:
    """Crea un ambiente autonomo senza pip. Restituisce (python, errore)."""
    base = Path(base)
    base.mkdir(parents=True, exist_ok=True)
    destinazione = base / "venv"
    if not (destinazione / "bin" / "python").exists():
        esito = subprocess.run(
            [python3, "-m", "venv", "--without-pip", "--system-site-packages", str(destinazione)],
            capture_output=True,
            text=True,
            timeout=300,
        )
        if esito.returncode != 0:
            return "", (esito.stderr or esito.stdout).strip()[:400]
    candidato = destinazione / "bin" / "python"
    if not _eseguibile(str(candidato)):
        return "", f"ambiente creato in {destinazione} ma senza bin/python"
    return str(candidato), ""


def candidati(radice: Path, cartella: Path | None = None, sessione: Path | None = None) -> list[tuple[str, str]]:
    """[(percorso, origine)] nell'ordine in cui vanno provati.

    L'interprete dell'installazione viene **prima** di KORA_COLLAUDO_PYTHON:
    l'esportazione di HOTFIX1 (python3.12 di sistema) non conosce PyAV né i
    moduli dell'app, e sceglierlo per primo faceva fallire il render con
    «ModuleNotFoundError: av» (A-RC51-11). KORA_COLLAUDO_PYTHON resta come
    preferenza dichiarata solo per gli strumenti che non eseguono l'app.
    """
    voci: list[tuple[str, str]] = []
    if radice:
        voci.append((str(Path(radice) / ".venv" / "bin" / "python"), "radice/.venv"))
    if cartella:
        voci.append((str(Path(cartella) / ".venv" / "bin" / "python"), "cartella/.venv"))
    if sessione:
        voci.append((str(Path(sessione) / "venv" / "bin" / "python"), "sessione/venv"))
    esplicito = os.environ.get("KORA_COLLAUDO_PYTHON", "").strip()
    if esplicito:
        voci.append((esplicito, "KORA_COLLAUDO_PYTHON"))
    voci.append((sys.executable, "interprete corrente"))
    voci.append(("python3", "python3 nel PATH"))
    return voci


def risolvi(
    radice: Path,
    cartella: Path | None = None,
    sessione: Path | None = None,
    moduli: list[str] | None = None,
    crea: bool = True,
) -> dict:
    moduli = moduli or []
    provati: list[dict] = []
    for percorso, origine in candidati(radice, cartella, sessione):
        if not _eseguibile(percorso):
            provati.append({"python": percorso, "origine": origine, "stato": "assente"})
            continue
        mancanti = _moduli_mancanti(percorso, moduli)
        if not mancanti:
            return {
                "ok": True,
                "python": percorso,
                "origine": origine,
                "versione": _versione(percorso),
                "moduli": moduli,
                "mancanti": [],
                "ambiente_creato": False,
                "provati": provati,
            }
        provati.append(
            {"python": percorso, "origine": origine, "stato": "mancano", "mancanti": mancanti}
        )

    if crea and sessione:
        python3 = shutil.which("python3") or sys.executable
        nuovo, errore = _crea_ambiente(Path(sessione), python3)
        if nuovo:
            mancanti = _moduli_mancanti(nuovo, moduli)
            if not mancanti:
                return {
                    "ok": True,
                    "python": nuovo,
                    "origine": "sessione/venv (creato senza pip)",
                    "versione": _versione(nuovo),
                    "moduli": moduli,
                    "mancanti": [],
                    "ambiente_creato": True,
                    "provati": provati,
                }
            provati.append(
                {
                    "python": nuovo,
                    "origine": "sessione/venv (creato senza pip)",
                    "stato": "mancano",
                    "mancanti": mancanti,
                }
            )
        else:
            provati.append({"python": "", "origine": "sessione/venv", "stato": "errore", "errore": errore})

    return {
        "ok": False,
        "python": "",
        "origine": "",
        "versione": "",
        "moduli": moduli,
        "mancanti": sorted({m for voce in provati if voce.get("mancanti") for m in voce["mancanti"]}),
        "ambiente_creato": False,
        "provati": provati,
    }


def main(argv: list[str] | None = None) -> int:
    analizzatore = argparse.ArgumentParser(description="Interprete Python del collaudo KORA")
    analizzatore.add_argument("--radice", default=".")
    analizzatore.add_argument("--cartella", default="")
    analizzatore.add_argument("--sessione", default="")
    analizzatore.add_argument("--richiede", default="", help="moduli separati da virgola")
    analizzatore.add_argument("--niente-ambiente", action="store_true", help="non creare l'ambiente")
    analizzatore.add_argument("--json", action="store_true")
    argomenti = analizzatore.parse_args(argv)

    moduli = [m.strip() for m in argomenti.richiede.split(",") if m.strip()]
    dati = risolvi(
        radice=Path(argomenti.radice or "."),
        cartella=Path(argomenti.cartella) if argomenti.cartella else None,
        sessione=Path(argomenti.sessione) if argomenti.sessione else None,
        moduli=moduli,
        crea=not argomenti.niente_ambiente,
    )
    if argomenti.json:
        print(json.dumps(dati, ensure_ascii=False, indent=2))
    elif dati["ok"]:
        print(f"{dati['python']}\t{dati['origine']}\t{dati['versione']}")
    else:
        mancanti = ", ".join(dati["mancanti"]) or "nessun interprete utilizzabile"
        print(f"nessun interprete con i moduli richiesti: {mancanti}", file=sys.stderr)
    return 0 if dati["ok"] else 3


if __name__ == "__main__":
    sys.exit(main())
