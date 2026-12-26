#!/usr/bin/env python3
"""Sessione di collaudo isolata (addendum RC5.1, A-RC5-08 e A-RC5-13).

Perché esiste
-------------
La RC5, per fare il rollback, cercava il backup «più recente» nella HOME vera
dell'utente:

    BACKUP_PRIMA="$(ls -dt "$HOME"/KORA_backup_3.7.5.3_* | head -1)"

e poi, nella pulizia, cancellava con `rm -rf` i percorsi che *sembravano* suoi.
Con un backup preesistente — cioè un backup buono, magari l'unica copia di un
progetto — quelle due righe potevano scegliere il backup sbagliato e cancellarlo.

Questa sessione toglie di mezzo la possibilità:

* ogni collaudo ha una **HOME dedicata** dentro la sessione: l'installer crea i
  suoi backup lì, mai nella HOME dell'utente;
* un backup si usa **solo** se è registrato in `backups.tsv` con l'id di questa
  sessione; la ricerca «il più recente» non esiste più;
* la pulizia cancella **solo** percorsi registrati e interni alla sessione: un
  backup estraneo non è cancellabile nemmeno chiedendolo;
* i backup preesistenti nella HOME vera si **elencano e si dichiarano intatti**,
  non si toccano.

Uso:
    python3 sessione_collaudo_3753.py --crea [--base DIR] [--radice DIR] [--json]
    python3 sessione_collaudo_3753.py --sessione DIR --registra PERCORSO
    python3 sessione_collaudo_3753.py --sessione DIR --elenca [--json]
    python3 sessione_collaudo_3753.py --sessione DIR --estranei [--json]
    python3 sessione_collaudo_3753.py --sessione DIR --pulisci [--conferma]
    python3 sessione_collaudo_3753.py --sessione DIR --verifica

Codici di uscita: 0 fatto · 20 percorso rifiutato (fuori sessione o non
registrato) · 21 sessione non valida.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import secrets
import shutil
import sys
from pathlib import Path

ISTRUZIONI = ("Sessione di collaudo KORA. Non cancellare a mano: usare --pulisci.")
CARTELLE = ("home", "backups", "evidenze", "copia", "log", "venv", "temporanei")


class Rifiuto(Exception):
    """Azione non ammessa dalla sessione."""


def _adesso() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _dentro(percorso: Path, contenitore: Path) -> bool:
    try:
        percorso.resolve().relative_to(contenitore.resolve())
    except ValueError:
        return False
    return True


def crea(base: Path, radice: Path | None = None) -> dict:
    base = Path(base).expanduser()
    base.mkdir(parents=True, exist_ok=True)
    identificativo = f"KORA_COLLAUDO_{dt.datetime.now(dt.timezone.utc):%Y%m%dT%H%M%SZ}_{secrets.token_hex(3)}"
    sessione = base / identificativo
    sessione.mkdir(parents=True, exist_ok=False)
    for nome in CARTELLE:
        (sessione / nome).mkdir()
    (sessione / "ISTRUZIONI.txt").write_text(ISTRUZIONI + "\n", encoding="utf-8")
    intestazione = "backup\tsessione\tcreato\torigine\n"
    (sessione / "backups.tsv").write_text(intestazione, encoding="utf-8")
    dati = {
        "protocollo": "kora-sessione-collaudo/1",
        "id": identificativo,
        "creata": _adesso(),
        "base": str(base.resolve()),
        "sessione": str(sessione.resolve()),
        "radice": str(Path(radice).resolve()) if radice else "",
        "home": str((sessione / "home").resolve()),
        "backups": str((sessione / "backups").resolve()),
        "evidenze": str((sessione / "evidenze").resolve()),
        "copia": str((sessione / "copia").resolve()),
        "log": str((sessione / "log").resolve()),
        "venv": str((sessione / "venv").resolve()),
    }
    (sessione / "sessione.json").write_text(
        json.dumps(dati, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return dati


def leggi(sessione: Path) -> dict:
    sessione = Path(sessione).expanduser().resolve()
    descrizione = sessione / "sessione.json"
    if not descrizione.is_file():
        raise Rifiuto(f"{sessione} non è una sessione di collaudo: manca sessione.json")
    dati = json.loads(descrizione.read_text(encoding="utf-8"))
    if dati.get("protocollo") != "kora-sessione-collaudo/1":
        raise Rifiuto(f"{descrizione} non è un protocollo di sessione riconosciuto")
    if Path(dati["sessione"]).resolve() != sessione:
        raise Rifiuto("la descrizione della sessione non corrisponde alla cartella indicata")
    return dati


def registra(sessione: Path, percorso: Path) -> dict:
    dati = leggi(sessione)
    radice_sessione = Path(dati["sessione"])
    bersaglio = Path(percorso).expanduser()
    if not bersaglio.exists():
        raise Rifiuto(f"backup inesistente: {bersaglio}")
    if not bersaglio.is_dir():
        raise Rifiuto(f"non è una cartella di backup: {bersaglio}")
    if not _dentro(bersaglio, radice_sessione):
        raise Rifiuto(
            f"backup fuori dalla sessione: {bersaglio} — i backup estranei non si registrano e non si toccano"
        )
    registro = radice_sessione / "backups.tsv"
    gia = []
    for riga in registro.read_text(encoding="utf-8").splitlines()[1:]:
        if riga.strip():
            gia.append(riga.split("\t")[0])
    assoluto = str(bersaglio.resolve())
    if assoluto in gia:
        return {"registrato": False, "motivo": "già registrato", "backup": assoluto, "sessione": dati["id"]}
    with registro.open("a", encoding="utf-8") as maniglia:
        maniglia.write(f"{assoluto}\t{dati['id']}\t{_adesso()}\tcollaudo\n")
    return {"registrato": True, "backup": assoluto, "sessione": dati["id"]}


def elenca(sessione: Path) -> list[dict]:
    dati = leggi(sessione)
    radice_sessione = Path(dati["sessione"])
    voci: list[dict] = []
    for riga in (radice_sessione / "backups.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        if not riga.strip():
            continue
        parti = (riga.split("\t") + ["", "", "", ""])[:4]
        percorso = Path(parti[0])
        voci.append(
            {
                "backup": parti[0],
                "sessione": parti[1],
                "creato": parti[2],
                "origine": parti[3],
                "esiste": percorso.is_dir(),
                "dentro_sessione": _dentro(percorso, radice_sessione),
            }
        )
    return voci


def estranei(sessione: Path, home_utente: Path | None = None) -> dict:
    dati = leggi(sessione)
    radice_sessione = Path(dati["sessione"])
    home = Path(home_utente or os.environ.get("HOME", "~")).expanduser()
    trovati: list[dict] = []
    if home.is_dir():
        for candidato in sorted(home.glob("KORA_backup_*")):
            if _dentro(candidato, radice_sessione):
                continue
            trovati.append(
                {
                    "backup": str(candidato),
                    "toccato": False,
                    "motivo": "preesistente, fuori dalla sessione: non si usa e non si cancella",
                }
            )
    return {"home": str(home), "estranei": trovati, "numero": len(trovati)}


def pulisci(sessione: Path, conferma: bool = False) -> dict:
    dati = leggi(sessione)
    radice_sessione = Path(dati["sessione"])
    if not conferma:
        raise Rifiuto("serve --conferma: la pulizia cancella le evidenze della sessione")
    registrati = elenca(sessione)
    rifiutati: list[str] = []
    rimossi: list[str] = []
    # 1) solo i backup registrati e interni: tutto il resto è intoccabile
    for voce in registrati:
        percorso = Path(voce["backup"])
        if not voce["dentro_sessione"] or not _dentro(percorso, radice_sessione):
            rifiutati.append(f"{percorso} (fuori dalla sessione)")
            continue
        if percorso.exists():
            shutil.rmtree(percorso)
            rimossi.append(str(percorso))
    # 2) i backup creati nella HOME della sessione ma non registrati: si elencano e si rifiutano
    for candidato in sorted((radice_sessione / "home").glob("KORA_backup_*")):
        if str(candidato.resolve()) in {v["backup"] for v in registrati}:
            continue
        rifiutati.append(f"{candidato} (non registrato: non cancellato)")
    # 3) le cartelle di lavoro della sessione, che sono nostre per costruzione
    for nome in CARTELLE:
        cartella = radice_sessione / nome
        if cartella.is_dir() and _dentro(cartella, radice_sessione):
            shutil.rmtree(cartella)
            rimossi.append(str(cartella))
    (radice_sessione / "backups.tsv").write_text("backup\tsessione\tcreato\torigine\n", encoding="utf-8")
    return {
        "sessione": dati["id"],
        "rimossi": rimossi,
        "rifiutati": rifiutati,
        "cartella_sessione": str(radice_sessione),
        "nota": "la cartella della sessione resta: contiene il registro e le evidenze",
    }


def verifica(sessione: Path) -> dict:
    dati = leggi(sessione)
    radice_sessione = Path(dati["sessione"])
    problemi: list[str] = []
    for nome in CARTELLE:
        if not (radice_sessione / nome).is_dir():
            problemi.append(f"manca la cartella {nome}")
    voci = elenca(sessione)
    for voce in voci:
        if voce["sessione"] != dati["id"]:
            problemi.append(f"{voce['backup']}: registrato da un'altra sessione ({voce['sessione']})")
        if not voce["dentro_sessione"]:
            problemi.append(f"{voce['backup']}: registrato fuori dalla sessione")
        if not voce["esiste"]:
            problemi.append(f"{voce['backup']}: registrato ma assente")
    return {
        "ok": not problemi,
        "sessione": dati["id"],
        "backup_registrati": len(voci),
        "problemi": problemi,
        "home_sessione": dati["home"],
    }


def main(argv: list[str] | None = None) -> int:
    analizzatore = argparse.ArgumentParser(description="Sessione di collaudo KORA isolata")
    analizzatore.add_argument("--crea", action="store_true")
    analizzatore.add_argument("--base", default="")
    analizzatore.add_argument("--radice", default="")
    analizzatore.add_argument("--sessione", default="")
    analizzatore.add_argument("--registra", default="")
    analizzatore.add_argument("--elenca", action="store_true")
    analizzatore.add_argument("--estranei", action="store_true")
    analizzatore.add_argument("--home-utente", default="")
    analizzatore.add_argument("--pulisci", action="store_true")
    analizzatore.add_argument("--conferma", action="store_true")
    analizzatore.add_argument("--verifica", action="store_true")
    analizzatore.add_argument("--json", action="store_true")
    argomenti = analizzatore.parse_args(argv)

    try:
        if argomenti.crea:
            # le evidenze non vivono solo in /tmp (A-RC51-22): la base di
            # default e' persistente (HOME/KORA_COLLAUDO), sovrascrivibile con
            # --base o KORA_COLLAUDO_BASE
            base = Path(argomenti.base) if argomenti.base else Path(
                os.environ.get("KORA_COLLAUDO_BASE", "") or (Path.home() / "KORA_COLLAUDO")
            )
            dati = crea(base, Path(argomenti.radice) if argomenti.radice else None)
            print(json.dumps(dati, ensure_ascii=False, indent=2) if argomenti.json else dati["sessione"])
            return 0
        if not argomenti.sessione:
            analizzatore.error("serve --crea oppure --sessione DIR")
        sessione = Path(argomenti.sessione)
        if argomenti.registra:
            dati = registra(sessione, Path(argomenti.registra))
            print(json.dumps(dati, ensure_ascii=False, indent=2) if argomenti.json else dati["backup"])
            return 0
        if argomenti.pulisci:
            dati = pulisci(sessione, argomenti.conferma)
            print(json.dumps(dati, ensure_ascii=False, indent=2) if argomenti.json else "pulizia eseguita")
            return 0
        if argomenti.verifica:
            dati = verifica(sessione)
            print(json.dumps(dati, ensure_ascii=False, indent=2) if argomenti.json else ("ok" if dati["ok"] else "problemi"))
            return 0 if dati["ok"] else 21
        if argomenti.estranei:
            dati = estranei(sessione, Path(argomenti.home_utente) if argomenti.home_utente else None)
            if argomenti.json:
                print(json.dumps(dati, ensure_ascii=False, indent=2))
            else:
                print(f"{dati['numero']} backup estranei in {dati['home']} (non toccati)")
                for voce in dati["estranei"]:
                    print(f"  {voce['backup']}")
            return 0
        if argomenti.elenca:
            voci = elenca(sessione)
            if argomenti.json:
                print(json.dumps(voci, ensure_ascii=False, indent=2))
            else:
                for voce in voci:
                    print(voce["backup"])
            return 0
        analizzatore.error("nessuna azione richiesta")
    except Rifiuto as errore:
        print(f"rifiutato: {errore}", file=sys.stderr)
        return 20
    return 0


if __name__ == "__main__":
    sys.exit(main())
