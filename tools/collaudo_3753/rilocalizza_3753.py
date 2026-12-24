#!/usr/bin/env python3
"""Riallocazione completa della copia isolata (RC5.2, A-RC51-02/03/11).

La copia isolata della RC5.1 è stata dichiarata «riallocata» mentre i metadati
citavano ancora il percorso dell'installazione originale: la firma cercava il
suo asset in `/Users/<po>/KORA_prova…`, il collaudo della firma PRE non era
compatibile, e nella HOME restava una `FREELLMAPI_API_KEY` ereditata.

Questo strumento fa tre cose, in ordine, e non una di più:

1. **trova** i riferimenti al percorso di origine (file di testo e database);
2. **riscrive** quelli trovati sul nuovo percorso, con `--applica`, lasciando
   una copia di ogni file toccato in `.rilocalizza_backup/` (i backup non si
   cancellano);
3. **elenca** le credenziali presenti nell'ambiente della copia **senza mai
   mostrarne il valore**: solo nome, file e riga; con `--escludi-credenziali`
   le azzera nei file di ambiente della copia (backup conservato), perché il
   collaudo deve girare in un ambiente a credenziali escluse.

Uso:
    python3 rilocalizza_3753.py --installazione NUOVA --da VECCHIA \\
        [--db COPIA] [--applica] [--out FILE] [--json]

Codici: 0 pulito · 1 riferimenti o credenziali ancora presenti · 2 uso errato.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import sys
from pathlib import Path

PROTOCOLLO = "kora-rilocalizza/1"
CARTELLA_BACKUP = ".rilocalizza_backup"
ESTENSIONI_TESTO = {".json", ".yaml", ".yml", ".env", ".txt", ".ini", ".cfg", ".conf", ".toml", ".sh"}
NOMI_CREDENZIALE = re.compile(
    r"(API[_-]?KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|ACCESS[_-]?KEY|"
    r"MASTER[_-]?KEY|PRIVATE[_-]?KEY|SESSION[_-]?KEY|SIGNING[_-]?KEY|ENCRYPTION[_-]?KEY)",
    re.I,
)
# Il fine riga si àncora a [^\S\n]* e non a \s*: con MULTILINE `\s` includerebbe
# il ritorno a capo e l'azzeramento si mangerebbe la riga successiva. Il valore
# può contenere spazi, virgolette e un commento inline.
RIGA_CREDENZIALE = re.compile(
    r"^(?P<prefix>[^\S\n]*(?:export[ \t]+)?)(?P<nome>[A-Za-z_][A-Za-z0-9_]*)"
    r"[ \t]*=[ \t]*(?P<valore>.*?)[ \t]*$",
    re.MULTILINE,
)
SEGNI_ASSOLUTI = ("/Users/", "/Volumes/", "/home/")


def _testo_di(percorso: Path) -> str | None:
    try:
        return percorso.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _file_candidati(base: Path) -> list[Path]:
    candidati: list[Path] = []
    for percorso in base.rglob("*"):
        if CARTELLA_BACKUP in percorso.parts or ".git" in percorso.parts:
            continue
        if not percorso.is_file():
            continue
        if percorso.suffix.lower() in ESTENSIONI_TESTO or percorso.name in (".env", "env", ".profile", ".zshrc", ".bashrc"):
            candidati.append(percorso)
    return candidati


def trova_riferimenti(base: Path, origine: str) -> list[dict]:
    trovati: list[dict] = []
    for percorso in _file_candidati(base):
        testo = _testo_di(percorso)
        if testo is None or origine not in testo:
            continue
        trovati.append(
            {
                "file": str(percorso.relative_to(base)),
                "occorrenze": testo.count(origine),
                "modificabile": True,
            }
        )
    return trovati


def trova_riferimenti_db(db: Path, origine: str) -> dict:
    """Quante righe, in quante tabelle, citano il percorso di origine.

    Si leggono solo le colonne di testo: il database può contenere preferenze,
    metriche e stato del prodotto, e la rialocazione deve vederle tutte.
    """
    if not db.is_file():
        return {"file": str(db), "presente": False, "tabelle": {}}
    connessione = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=20)
    tabelle: dict[str, int] = {}
    try:
        elenco = connessione.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        for (nome,) in elenco:
            colonne = connessione.execute(f'PRAGMA table_info("{nome}")').fetchall()
            di_testo = [colonna[1] for colonna in colonne if str(colonna[2]).upper() in ("TEXT", "VARCHAR", "CLOB", "")]
            if not di_testo:
                continue
            condizione = " OR ".join(f'"{colonna}" LIKE ?' for colonna in di_testo)
            parametri = tuple(f"%{origine}%" for _ in di_testo)
            righe = connessione.execute(
                f'SELECT COUNT(*) FROM "{nome}" WHERE {condizione}', parametri
            ).fetchone()[0]
            if righe:
                tabelle[nome] = righe
    finally:
        connessione.close()
    return {"file": str(db), "presente": True, "tabelle": tabelle}


def riscrivi_db(db: Path, origine: str, destinazione: str) -> dict:
    """Sostituisce il percorso di origine nelle colonne di testo, con backup."""
    copia = db.with_suffix(db.suffix + ".prima_rilocalizzazione")
    if not copia.exists():
        shutil.copy2(db, copia)
    connessione = sqlite3.connect(str(db), timeout=20)
    modificate: dict[str, int] = {}
    try:
        elenco = connessione.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        for (nome,) in elenco:
            colonne = connessione.execute(f'PRAGMA table_info("{nome}")').fetchall()
            di_testo = [colonna[1] for colonna in colonne if str(colonna[2]).upper() in ("TEXT", "VARCHAR", "CLOB", "")]
            if not di_testo:
                continue
            condizione = " OR ".join(f'"{colonna}" LIKE ?' for colonna in di_testo)
            parametri = tuple(f"%{origine}%" for _ in di_testo)
            righe = connessione.execute(f'SELECT COUNT(*) FROM "{nome}" WHERE {condizione}', parametri).fetchone()[0]
            if not righe:
                continue
            for colonna in di_testo:
                connessione.execute(
                    f'UPDATE "{nome}" SET "{colonna}" = REPLACE("{colonna}", ?, ?) WHERE "{colonna}" LIKE ?',
                    (origine, destinazione, f"%{origine}%"),
                )
            modificate[nome] = righe
        connessione.commit()
        integrita = connessione.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        connessione.close()
    return {"modificate": modificate, "integrita": integrita, "backup": str(copia)}


def _commento_esterno(valore: str) -> str:
    """Restituisce un eventuale # fuori dalle virgolette, senza leggere il segreto."""
    virgolette = ""
    escapato = False
    for indice, carattere in enumerate(valore):
        if escapato:
            escapato = False
            continue
        if carattere == "\\" and virgolette == '"':
            escapato = True
            continue
        if carattere in ("'", '"'):
            if not virgolette:
                virgolette = carattere
            elif virgolette == carattere:
                virgolette = ""
        elif carattere == "#" and not virgolette and (
            indice == 0 or valore[indice - 1].isspace()
        ):
            return valore[indice:].rstrip()
    return ""


def _valore_vuoto(valore: str) -> bool:
    commento = _commento_esterno(valore)
    if commento:
        valore = valore[: valore.find(commento)]
    return valore.strip().strip("\"'").strip() in ("",)


def credenziali(base: Path) -> list[dict]:
    """Nomi e posizioni delle credenziali — mai i valori (A-RC51-11)."""
    trovate: list[dict] = []
    for percorso in _file_candidati(base):
        if NOMI_CREDENZIALE.search(percorso.name) and percorso.name not in (".env", "env"):
            trovate.append({"file": str(percorso.relative_to(base)), "riga": 0, "nome": percorso.name})
        testo = _testo_di(percorso)
        if testo is None:
            continue
        for riscontro in RIGA_CREDENZIALE.finditer(testo):
            nome, valore = riscontro.group("nome"), riscontro.group("valore")
            if not NOMI_CREDENZIALE.search(nome):
                continue
            riga = testo[: riscontro.start()].count("\n") + 1
            trovate.append(
                {
                    "file": str(percorso.relative_to(base)),
                    "riga": riga,
                    "nome": nome,
                    "vuota": _valore_vuoto(valore),
                }
            )
    return trovate


def riscrivi_file(base: Path, origine: str, destinazione: str) -> list[str]:
    toccati: list[str] = []
    backup = base / CARTELLA_BACKUP
    for voce in trova_riferimenti(base, origine):
        percorso = base / voce["file"]
        copia = backup / voce["file"]
        copia.parent.mkdir(parents=True, exist_ok=True)
        if not copia.exists():
            shutil.copy2(percorso, copia)
        percorso.write_text(percorso.read_text(encoding="utf-8").replace(origine, destinazione), encoding="utf-8")
        toccati.append(voce["file"])
    return toccati


def escludi_credenziali(base: Path, voci: list[dict]) -> list[str]:
    """Azzera i valori: le variabili restano, i segreti no.

    Si toccano soltanto i file in cui una credenziale è stata dichiarata, e prima
    di toccarli se ne conserva una copia in `.rilocalizza_backup/`. Il valore
    letto non viene mai scritto nel rapporto né stampato.
    """
    toccati: list[str] = []
    for voce in voci:
        percorso = base / voce["file"]
        testo = _testo_di(percorso)
        if testo is None:
            continue
        def azzera(riscontro: re.Match) -> str:
            nome = riscontro.group("nome")
            if not NOMI_CREDENZIALE.search(nome):
                return riscontro.group(0)
            commento = _commento_esterno(riscontro.group("valore"))
            # Conserva export e commento, ma non il valore. Il backup prima
            # della scrittura contiene il file originale.
            return f"{riscontro.group('prefix')}{nome}=" + (f" {commento}" if commento else "")

        nuovo_testo = RIGA_CREDENZIALE.sub(azzera, testo)
        if nuovo_testo == testo:
            continue
        copia = base / CARTELLA_BACKUP / voce["file"]
        copia.parent.mkdir(parents=True, exist_ok=True)
        if not copia.exists():
            shutil.copy2(percorso, copia)
        percorso.write_text(nuovo_testo, encoding="utf-8")
        if voce["file"] not in toccati:
            toccati.append(voce["file"])
    return toccati


def main(argv: list[str] | None = None) -> int:
    analizzatore = argparse.ArgumentParser(description="Riallocazione completa della copia (RC5.2)")
    analizzatore.add_argument("--installazione", required=True, help="copia isolata")
    analizzatore.add_argument("--da", required=True, help="percorso dell'installazione di origine")
    analizzatore.add_argument("--db", default="", help="database della copia (opzionale)")
    analizzatore.add_argument("--applica", action="store_true", help="riscrive i riferimenti trovati")
    analizzatore.add_argument(
        "--escludi-credenziali",
        action="store_true",
        help="azzera i valori delle credenziali nei file di ambiente della copia (backup conservato)",
    )
    analizzatore.add_argument("--out", default="")
    analizzatore.add_argument("--json", action="store_true")
    argomenti = analizzatore.parse_args(argv)

    base = Path(argomenti.installazione).expanduser().resolve()
    origine = argomenti.da.rstrip("/")
    destinazione = str(base)
    if not base.is_dir():
        print(f"copia inesistente: {base}", file=sys.stderr)
        return 2
    if not origine.startswith(SEGNI_ASSOLUTI) or "/" not in origine.strip("/"):
        print(f"--da deve essere un percorso assoluto dell'installazione originale: {origine}", file=sys.stderr)
        return 2

    rapporto: dict = {"protocollo": PROTOCOLLO, "installazione": destinazione, "origine": origine}

    riferimenti = trova_riferimenti(base, origine)
    rapporto["riferimenti_file"] = riferimenti
    db = Path(argomenti.db).expanduser() if argomenti.db else base / "kora_data" / "kora.db"
    riferimenti_db = trova_riferimenti_db(db, origine) if db.is_file() else {"presente": False, "tabelle": {}}
    rapporto["riferimenti_db"] = riferimenti_db
    credenziali_trovate = credenziali(base)
    rapporto["credenziali"] = [
        {chiave: valore for chiave, valore in voce.items() if chiave != "valore"} for voce in credenziali_trovate
    ]

    print(f"  riferimenti al percorso di origine: {len(riferimenti)} file, "
          f"{sum(riferimenti_db.get('tabelle', {}).values())} righe nel database")
    for voce in riferimenti[:10]:
        print(f"    {voce['file']} · {voce['occorrenze']}")
    if riferimenti_db.get("tabelle"):
        print(f"    database: {riferimenti_db['tabelle']}")
    if credenziali_trovate:
        print(f"  credenziali presenti: {len(credenziali_trovate)} (valori non mostrati)")
        for voce in credenziali_trovate[:10]:
            print(f"    {voce['nome']} · {voce['file']}:{voce['riga']}")

    if argomenti.escludi_credenziali and credenziali_trovate:
        toccati_credenziali = escludi_credenziali(base, credenziali_trovate)
        rapporto["file_credenziali_escluse"] = toccati_credenziali
        print(f"  credenziali azzerate in {len(toccati_credenziali)} file (valori mai mostrati)")
        credenziali_trovate = [
            {**voce, "vuota": True} if voce["file"] in toccati_credenziali else voce
            for voce in credenziali_trovate
        ]
        rapporto["credenziali"] = [
            {chiave: valore for chiave, valore in voce.items() if chiave != "valore"} for voce in credenziali_trovate
        ]

    if argomenti.applica and (riferimenti or riferimenti_db.get("tabelle")):
        toccati = riscrivi_file(base, origine, destinazione)
        rapporto["file_riscritti"] = toccati
        if riferimenti_db.get("tabelle"):
            rapporto["db_riscritto"] = riscrivi_db(db, origine, destinazione)
        print(f"  riscritti {len(toccati)} file"
              + (" e il database" if riferimenti_db.get("tabelle") else ""))
        # verifica dopo la riscrittura: è qui che la RC5.1 si è fermata
        restanti = trova_riferimenti(base, origine)
        restanti_db = trova_riferimenti_db(db, origine) if db.is_file() else {"tabelle": {}}
        rapporto["restanti_file"] = restanti
        rapporto["restanti_db"] = restanti_db
        print(f"  dopo la riscrittura: {len(restanti)} file, "
              f"{sum(restanti_db.get('tabelle', {}).values())} righe residue")
    else:
        restanti = riferimenti
        restanti_db = riferimenti_db

    residui = len(restanti) + sum(restanti_db.get("tabelle", {}).values())
    credenziali_attive = [voce for voce in credenziali_trovate if not voce.get("vuota")]
    rapporto["residui"] = residui
    rapporto["esito"] = {
        "riferimenti_residui": "FAIL" if residui else "PASS",
        "credenziali": "FAIL" if credenziali_attive else "PASS",
    }
    print(f"\n  riferimenti: {'PASS' if not residui else 'FAIL (' + str(residui) + ' residui)'}")
    print(f"  credenziali: {'PASS (nessuna)' if not credenziali_attive else 'FAIL (' + str(len(credenziali_attive)) + ' presenti)'}")

    uscita = Path(argomenti.out).expanduser() if argomenti.out else Path("/tmp/kora_rilocalizza.json")
    uscita.parent.mkdir(parents=True, exist_ok=True)
    uscita.write_text(json.dumps(rapporto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if argomenti.json:
        print(json.dumps(rapporto, ensure_ascii=False, indent=2))
    print(f"  rapporto: {uscita}")
    return 0 if not residui and not credenziali_attive else 1


if __name__ == "__main__":
    sys.exit(main())
