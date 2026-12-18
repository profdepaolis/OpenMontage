"""Comandi di manutenzione: backup, verifica, dry-run, migrazione, rollback.

Perché un modulo e non uno script: l'operatore e gli strumenti di collaudo
devono eseguire **la stessa** procedura, e la procedura deve poter essere
provata senza aprire il terminale (`manutenzione.backup_completo(...)`).

Regole che il modulo rispetta, perché sono state chieste:

* **una copia JSON non è un backup completo**: si copiano database, progetti,
  revisioni, esportazioni, configurazioni, firma sonora, più un manifest di
  impronte SHA-256;
* il backup del database si fa con l'API di SQLite (copia a caldo consistente) e
  si verifica con `PRAGMA integrity_check` — non con una `cp` a caso;
* la migrazione **rifiuta** di applicarsi se il progetto è cambiato dopo il
  dry-run (revisione o impronta diverse): niente scritture, esito leggibile;
* il rollback rimette il progetto com'era **conservando le revisioni**: il
  ripristino è una nuova revisione, non una cancellazione della storia;
* nessun comando cancella dati.

Uso da riga di comando::

    python -m kora_studio.manutenzione versione
    python -m kora_studio.manutenzione backup   --destinazione ~/KORA\\ Backup
    python -m kora_studio.manutenzione verifica --backup ~/KORA\\ Backup
    python -m kora_studio.manutenzione dry-run  --progetto prj_… [--out piano.json]
    python -m kora_studio.manutenzione migra    --progetto prj_… --revisione 61 \\
        --impronta <sha> --backup ~/KORA\\ Backup --giornale migrazione.jsonl
    python -m kora_studio.manutenzione rollback --progetto prj_… --backup ~/KORA\\ Backup
    python -m kora_studio.manutenzione revisioni --progetto prj_…
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from kora_studio.agents import migrazione_testi
from kora_studio.versione import PROTOCOLLO_MANUTENZIONE as PROTOCOLLO
from kora_studio.versione import VERSIONE

MANIFEST = "manifest_backup.json"

#: cartelle dei dati che fanno parte del backup (se esistono)
CARTELLE_BACKUP: tuple[str, ...] = ("projects", "exports", "vault", "sound_library", "brand")


# --------------------------------------------------------------------------- #
# percorsi
# --------------------------------------------------------------------------- #
def _percorsi_predefiniti() -> tuple[Path, dict[str, Path], dict[str, Path]]:
    """Il database, le cartelle e i file singoli che compongono i dati."""
    from kora_studio.config import ASSETS_KORA_DIR, DATA_DIR, DB_PATH, EXPORTS_DIR, PROJECTS_DIR

    cartelle = {
        "projects": Path(PROJECTS_DIR),
        "exports": Path(EXPORTS_DIR),
        "vault": Path(DATA_DIR) / "vault",
        "sound_library": Path(DATA_DIR) / "sound_library",
        "brand": Path(DATA_DIR) / "brand",
    }
    file = {
        "configurazione": Path("config.yaml"),
        "assets_brand": Path(ASSETS_KORA_DIR),
    }
    return Path(DB_PATH), cartelle, file


def _sha_file(percorso: Path) -> str:
    digest = hashlib.sha256()
    with Path(percorso).open("rb") as fp:
        for blocco in iter(lambda: fp.read(1 << 20), b""):
            digest.update(blocco)
    return digest.hexdigest()


def _adesso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# --------------------------------------------------------------------------- #
# backup
# --------------------------------------------------------------------------- #
def backup_database(percorso_db: Path, destinazione: Path) -> dict[str, Any]:
    """Copia **consistente** del database SQLite, verificata.

    Una `cp` mentre l'applicazione scrive può produrre un file che sembra valido
    e non lo è: qui si usa l'API di backup di SQLite (copia a caldo) e poi si
    rilegge la copia con `PRAGMA integrity_check`.
    """
    percorso_db = Path(percorso_db)
    destinazione = Path(destinazione)
    destinazione.parent.mkdir(parents=True, exist_ok=True)
    if not percorso_db.is_file():
        raise FileNotFoundError(f"database assente: {percorso_db}")
    sorgente = sqlite3.connect(f"file:{percorso_db}?mode=ro", uri=True, timeout=30)
    try:
        copia = sqlite3.connect(str(destinazione))
        try:
            sorgente.backup(copia)
        finally:
            copia.close()
    finally:
        sorgente.close()
    verifica = sqlite3.connect(str(destinazione))
    try:
        esito = verifica.execute("PRAGMA integrity_check").fetchone()[0]
        tabelle = [
            riga[0]
            for riga in verifica.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
        ]
    finally:
        verifica.close()
    if esito != "ok":
        raise RuntimeError(f"backup del database non integro: {esito}")
    return {
        "file": destinazione.name,
        "byte": destinazione.stat().st_size,
        "sha256": _sha_file(destinazione),
        "integrity_check": esito,
        "tabelle": len(tabelle),
    }


def backup_completo(
    *,
    percorso_db: Optional[Path] = None,
    directory: Path,
    cartelle: Optional[dict[str, Path]] = None,
    file: Optional[dict[str, Path]] = None,
) -> dict[str, Any]:
    """Backup completo: database, cartelle dei dati, configurazione e firma."""
    db_predefinito, cartelle_predefinite, file_predefiniti = _percorsi_predefiniti()
    percorso_db = Path(percorso_db or db_predefinito)
    cartelle = cartelle if cartelle is not None else cartelle_predefinite
    file = file if file is not None else file_predefiniti
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)

    db = backup_database(percorso_db, directory / "kora_studio.db")

    cartelle_copia: dict[str, Any] = {}
    for nome, origine in cartelle.items():
        origine = Path(origine)
        voce = {"presente": origine.is_dir(), "file": 0, "byte": 0, "impronte": {}}
        if origine.is_dir():
            destinazione = directory / nome
            for elemento in sorted(origine.rglob("*")):
                if not elemento.is_file():
                    continue
                relativo = elemento.relative_to(origine)
                copia = destinazione / relativo
                copia.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(elemento, copia)
                voce["file"] += 1
                voce["byte"] += elemento.stat().st_size
                voce["impronte"][relativo.as_posix()] = _sha_file(copia)
        cartelle_copia[nome] = voce

    file_copia: dict[str, Any] = {}
    for nome, origine in file.items():
        origine = Path(origine)
        if origine.is_file():
            destinazione = directory / "file" / origine.name
            destinazione.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origine, destinazione)
            file_copia[nome] = {
                "file": destinazione.name,
                "sha256": _sha_file(destinazione),
                "byte": destinazione.stat().st_size,
            }
        elif origine.is_dir():
            destinazione = directory / "file" / origine.name
            if destinazione.is_dir():
                shutil.rmtree(destinazione)
            shutil.copytree(origine, destinazione)
            impronte = {
                p.relative_to(destinazione).as_posix(): _sha_file(p)
                for p in sorted(destinazione.rglob("*"))
                if p.is_file()
            }
            file_copia[nome] = {
                "cartella": destinazione.name,
                "file": len(impronte),
                "sha256": impronte,
            }
        else:
            file_copia[nome] = {"presente": False}

    manifest: dict[str, Any] = {
        "protocollo": PROTOCOLLO,
        "versione": VERSIONE,
        "creato": _adesso(),
        "database": db,
        "cartelle": cartelle_copia,
        "file": file_copia,
    }
    manifest["impronta"] = hashlib.sha256(
        json.dumps(manifest, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()
    (directory / MANIFEST).write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    verifica = verifica_backup(directory)
    return {"directory": str(directory), "manifest": manifest, "verifica": verifica, "verificato": verifica["ok"]}


def verifica_backup(directory: Path) -> dict[str, Any]:
    """Rilegge il backup e ricalcola le impronte: un backup non verificato non vale."""
    directory = Path(directory)
    percorso = directory / MANIFEST
    if not percorso.is_file():
        return {"directory": str(directory), "ok": False, "problemi": ["manifest assente"]}
    try:
        manifest = json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, ValueError) as errore:
        return {"directory": str(directory), "ok": False, "problemi": [f"manifest illeggibile: {errore}"]}

    problemi: list[str] = []
    dichiarata = str(manifest.get("impronta") or "")
    copia = {k: v for k, v in manifest.items() if k != "impronta"}
    ricalcolata = hashlib.sha256(
        json.dumps(copia, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()
    if dichiarata != ricalcolata:
        problemi.append("manifest manomesso: l'impronta non corrisponde al contenuto")

    db = directory / str((manifest.get("database") or {}).get("file") or "kora_studio.db")
    if not db.is_file():
        problemi.append("database assente nella copia")
    else:
        atteso = (manifest.get("database") or {}).get("sha256")
        if atteso and _sha_file(db) != atteso:
            problemi.append("database diverso da quello del manifest")
        conn = sqlite3.connect(str(db))
        try:
            esito = conn.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            conn.close()
        if esito != "ok":
            problemi.append(f"database non integro: {esito}")

    for nome, voce in (manifest.get("cartelle") or {}).items():
        for relativo, impronta in (voce.get("impronte") or {}).items():
            copia_file = directory / nome / relativo
            if not copia_file.is_file():
                problemi.append(f"{nome}/{relativo}: mancante")
            elif _sha_file(copia_file) != impronta:
                problemi.append(f"{nome}/{relativo}: impronta diversa")

    return {
        "directory": str(directory),
        "ok": not problemi,
        "problemi": problemi,
        "creato": manifest.get("creato"),
        "versione": manifest.get("versione"),
    }


# --------------------------------------------------------------------------- #
# lettura progetto e impronta
# --------------------------------------------------------------------------- #
def leggi_progetto(percorso_db: Path, project_id: str) -> dict[str, Any]:
    """Il progetto come lo vede il motore: riga del database + scene."""
    conn = sqlite3.connect(str(percorso_db), timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        riga = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if riga is None:
            raise KeyError(f"progetto inesistente: {project_id}")
        progetto = dict(riga)
    finally:
        conn.close()
    for chiave in ("storyboard_json", "preferences_json"):
        valore = progetto.pop(chiave, None)
        if valore:
            progetto["storyboard" if chiave.startswith("storyboard") else "preferences"] = json.loads(valore)
    progetto.setdefault("storyboard", [])
    progetto.setdefault("preferences", {})
    return progetto


def impronta_progetto(progetto: dict[str, Any]) -> str:
    """L'impronta di **ciò che il progetto è**: usata per il patto del dry-run."""
    dati = {
        "revisione": int(progetto.get("current_version") or 0),
        "storyboard": progetto.get("storyboard") or [],
        "preferences": progetto.get("preferences") or {},
        "titolo": progetto.get("title"),
        "durata": progetto.get("target_duration_sec"),
        "fps": progetto.get("fps"),
    }
    return hashlib.sha256(
        json.dumps(dati, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


# --------------------------------------------------------------------------- #
# migrazione con le guardie
# --------------------------------------------------------------------------- #
def piano_migrazione(percorso_db: Path, project_id: str) -> dict[str, Any]:
    """Dry-run: che cosa cambierebbe, con revisione e impronta da citare."""
    progetto = leggi_progetto(percorso_db, project_id)
    piano = migrazione_testi.analizza(progetto, revisione=int(progetto.get("current_version") or 0))
    return {
        "protocollo": PROTOCOLLO,
        "progetto": project_id,
        "titolo": progetto.get("title"),
        "revisione": int(progetto.get("current_version") or 0),
        "impronta": impronta_progetto(progetto),
        "scrive": False,
        "piano": piano,
    }


def applica_migrazione(
    *,
    percorso_db: Path,
    project_id: str,
    giornale: Path,
    backup: dict[str, Any],
    revisione_attesa: Optional[int] = None,
    impronta_attesa: Optional[str] = None,
) -> dict[str, Any]:
    """Applica la migrazione **solo** se il progetto è quello del dry-run."""
    if not backup.get("verificato"):
        raise PermissionError("migrazione rifiutata: serve un backup verificato")
    progetto = leggi_progetto(percorso_db, project_id)
    revisione = int(progetto.get("current_version") or 0)
    if revisione_attesa is not None and revisione != int(revisione_attesa):
        raise migrazione_testi.ConflittoRevisione(
            f"revisione {revisione} ≠ attesa {revisione_attesa}: rifare il dry-run"
        )
    attuale = impronta_progetto(progetto)
    if impronta_attesa and attuale != impronta_attesa:
        raise migrazione_testi.ConflittoRevisione(
            "impronta del progetto diversa da quella del dry-run: rifare il dry-run"
        )

    percorso_giornale = Path(giornale)

    def scrittore(evento: dict[str, Any]) -> dict[str, Any]:
        return migrazione_testi.scrivi_giornale_jsonl(percorso_giornale, evento)

    esito = migrazione_testi.migra(
        progetto,
        applica=True,
        giornale=scrittore,
        revisione=revisione,
        quando=_adesso(),
        backup=backup,
    )
    scritto = migrazione_testi.applica_al_db(
        Path(percorso_db), project_id, esito, riepilogo="3.7.5 migrazione testi"
    )
    return {
        "protocollo": PROTOCOLLO,
        "applicato": True,
        "progetto": project_id,
        "revisione_partenza": revisione,
        "revisione_nuova": scritto.get("versione"),
        "eventi": len(esito.get("eventi") or []),
        "verifica": esito.get("verifica"),
        "stato_iniziale": esito.get("stato_iniziale"),
        "scrive": bool(scritto.get("scritto")),
        "giornale": str(giornale),
    }


# --------------------------------------------------------------------------- #
# rollback
# --------------------------------------------------------------------------- #
def revisioni(percorso_db: Path, project_id: str) -> dict[str, Any]:
    conn = sqlite3.connect(str(percorso_db), timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        righe = conn.execute(
            "SELECT version, summary, created_at FROM project_versions WHERE project_id = ?"
            " ORDER BY version DESC",
            (project_id,),
        ).fetchall()
    finally:
        conn.close()
    return {"progetto": project_id, "revisioni": [dict(r) for r in righe]}


def rollback(
    *,
    percorso_db: Path,
    project_id: str,
    backup: Path,
    giornale: Optional[Path] = None,
) -> dict[str, Any]:
    """Rimette il progetto com'era nel backup, **senza perdere le revisioni**.

    Il ripristino non cancella: scrive una **nuova** revisione con il contenuto
    del backup. La storia resta quella che l'utente ha costruito.
    """
    backup = Path(backup)
    verifica = verifica_backup(backup)
    if not verifica["ok"]:
        raise PermissionError(f"rollback rifiutato: backup non verificato ({verifica['problemi'][:3]})")
    copia_db = backup / "kora_studio.db"
    vecchio = leggi_progetto(copia_db, project_id)
    attuale = leggi_progetto(percorso_db, project_id)
    revisione_prima = int(attuale.get("current_version") or 0)
    revisioni_prima = {r["version"] for r in revisioni(percorso_db, project_id)["revisioni"]}

    contenuto = {
        "id": project_id,
        "title": vecchio.get("title"),
        "storyboard": vecchio.get("storyboard") or [],
        "preferences": vecchio.get("preferences") or {},
    }
    conn = sqlite3.connect(str(percorso_db), timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("BEGIN IMMEDIATE")
        nuova = revisione_prima + 1
        conn.execute(
            "INSERT INTO project_versions (project_id, version, summary, agent_name, snapshot_json, created_at)"
            " VALUES (?, ?, ?, ?, ?, datetime('now'))",
            (
                project_id,
                nuova,
                f"rollback a {int(vecchio.get('current_version') or 0)} (backup {backup.name})",
                "manutenzione",
                json.dumps(contenuto, ensure_ascii=False, sort_keys=True, default=str),
            ),
        )
        conn.execute(
            "UPDATE projects SET storyboard_json = ?, preferences_json = ?, current_version = ?,"
            " updated_at = datetime('now') WHERE id = ?",
            (
                json.dumps(contenuto["storyboard"], ensure_ascii=False, default=str),
                json.dumps(contenuto["preferences"], ensure_ascii=False, default=str),
                nuova,
                project_id,
            ),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    revisioni_dopo = {r["version"] for r in revisioni(percorso_db, project_id)["revisioni"]}
    conservate = revisioni_prima.issubset(revisioni_dopo)
    esito = {
        "protocollo": PROTOCOLLO,
        "progetto": project_id,
        "backup": str(backup),
        "revisione_prima": revisione_prima,
        "revisione_dopo": nuova,
        "revisioni_conservate": conservate,
        "ripristinato": True,
    }
    if giornale:
        migrazione_testi.scrivi_giornale_jsonl(
            Path(giornale),
            {
                "azione": "rollback",
                "revisione": nuova,
                "da_backup": str(backup),
                "quando": _adesso(),
                "protocollo": PROTOCOLLO,
            },
        )
    return esito


# --------------------------------------------------------------------------- #
# riga di comando
# --------------------------------------------------------------------------- #
def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="kora_studio.manutenzione", description=__doc__.splitlines()[0])
    parser.add_argument("comando", choices=("backup", "verifica", "dry-run", "migra", "rollback", "revisioni", "versione"))
    parser.add_argument("--destinazione", type=Path, help="cartella del backup")
    parser.add_argument("--progetto", help="id del progetto (prj_…)")
    parser.add_argument("--db", type=Path, help="database (default: kora_data/kora_studio.db)")
    parser.add_argument("--backup", type=Path, help="cartella di un backup esistente")
    parser.add_argument("--giornale", type=Path, default=Path("migrazione_3.7.5.jsonl"))
    parser.add_argument("--revisione", type=int, help="revisione attesa dal dry-run")
    parser.add_argument("--impronta", help="impronta attesa dal dry-run")
    parser.add_argument("--out", type=Path, help="scrive l'esito in JSON")
    args = parser.parse_args(argv)

    def _fine(dati: dict[str, Any], codice: int = 0) -> int:
        testo = json.dumps(dati, ensure_ascii=False, indent=2, default=str)
        print(testo)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(testo, encoding="utf-8")
        return codice

    if args.comando == "versione":
        return _fine({"versione": VERSIONE, "protocollo": PROTOCOLLO})

    db, cartelle, file = _percorsi_predefiniti()
    db = args.db or db

    if args.comando == "backup":
        if not args.destinazione:
            parser.error("--destinazione obbligatoria")
        return _fine(backup_completo(percorso_db=db, directory=args.destinazione, cartelle=cartelle, file=file))

    if args.comando == "verifica":
        cartella = args.destinazione or args.backup
        if not cartella:
            parser.error("--destinazione obbligatoria")
        esito = verifica_backup(cartella)
        return _fine(esito, 0 if esito["ok"] else 2)

    if args.comando == "dry-run":
        if not args.progetto:
            parser.error("--progetto obbligatorio")
        return _fine(piano_migrazione(db, args.progetto))

    if args.comando == "revisioni":
        if not args.progetto:
            parser.error("--progetto obbligatorio")
        return _fine(revisioni(db, args.progetto))

    if args.comando == "migra":
        if not (args.progetto and args.backup):
            parser.error("--progetto e --backup obbligatori")
        verifica = verifica_backup(args.backup)
        if not verifica["ok"]:
            return _fine(
                {"applicato": False, "motivo": "backup non verificato", "problemi": verifica["problemi"]}, 2
            )
        try:
            esito = applica_migrazione(
                percorso_db=db,
                project_id=args.progetto,
                giornale=args.giornale,
                backup={"percorso": str(args.backup), "verificato": True},
                revisione_attesa=args.revisione,
                impronta_attesa=args.impronta,
            )
        except migrazione_testi.ConflittoRevisione as errore:
            return _fine(
                {
                    "applicato": False,
                    "progetto": args.progetto,
                    "motivo": "il progetto è cambiato dopo il dry-run: rifare il dry-run",
                    "dettaglio": str(errore),
                },
                3,
            )
        return _fine(esito)

    if args.comando == "rollback":
        if not (args.progetto and args.backup):
            parser.error("--progetto e --backup obbligatori")
        return _fine(
            rollback(
                percorso_db=db,
                project_id=args.progetto,
                backup=args.backup,
                giornale=args.giornale,
            )
        )

    parser.error("comando sconosciuto")
    return 2


if __name__ == "__main__":
    sys.exit(main())
