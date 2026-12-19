#!/usr/bin/env python3
"""3.7.5.2 — accende (o spegne) la firma su **un** progetto, senza reimportare il JSON.

Nasce dal punto A.6 del mandato: il Teaser 02 chiedeva la firma nel `reel_spec`,
nessuno l'aveva mai materializzata, e il Reel usciva muto. Qui c'è il comando
esplicito che cambia **solo** `preferences.firma_vocale` di quel progetto.

Regole che lo strumento rispetta per costruzione:

* **prima il dry-run**: senza `--applica` non scrive niente, mostra il prima e il
  dopo e i byte che cambierebbero;
* con `--applica` fa un **backup verificato** del database e delle preferenze del
  progetto, e ne confronta l'impronta prima di procedere;
* scrive **un solo progetto** e lo dimostra: alla fine confronta l'impronta delle
  preferenze di tutti gli altri e si ferma se una è cambiata;
* non tocca l'asset della firma (impronta prima/dopo) e **non chiama Cartesia**:
  si riusa l'asset approvato, `chiamate_api` è 0;
* lascia una revisione del progetto, come ogni altra scelta, e dichiara obsoleto
  il mix audio precedente.

Uso (sul Mac, dalla cartella dell'installazione):

    .venv/bin/python attiva_firma_progetto.py --progetto prj_4775e0f274
    .venv/bin/python attiva_firma_progetto.py --progetto prj_4775e0f274 --applica

`--stato disattivata` spegne, `--stato non_specificata` toglie la decisione e
lascia valere la predefinita del brand.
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


def sha_file(percorso: Path | None) -> str | None:
    if not percorso or not Path(percorso).is_file():
        return None
    lettore = hashlib.sha256()
    with open(percorso, "rb") as manico:
        for blocco in iter(lambda: manico.read(1 << 20), b""):
            lettore.update(blocco)
    return lettore.hexdigest()


def impronte_preferenze(db: Path) -> dict[str, str]:
    """Impronta delle preferenze di **ogni** progetto: serve a dimostrare il resto intatto."""
    connessione = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=10)
    connessione.row_factory = sqlite3.Row
    try:
        righe = connessione.execute("SELECT id, preferences_json FROM projects").fetchall()
    finally:
        connessione.close()
    return {
        riga["id"]: hashlib.sha256((riga["preferences_json"] or "").encode("utf-8")).hexdigest()
        for riga in righe
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Accende o spegne la firma su un progetto (3.7.5.2)")
    parser.add_argument("--cartella", default=".", type=Path, help="radice dell'installazione")
    parser.add_argument("--db", default=None, type=Path, help="default: <cartella>/kora_data/kora_studio.db")
    parser.add_argument("--progetto", required=True, help="es. prj_4775e0f274")
    parser.add_argument(
        "--stato",
        default="attiva",
        choices=("attiva", "disattivata", "non_specificata"),
        help="default: attiva",
    )
    parser.add_argument("--motivo", default="3.7.5.2: comando esplicito dal Mixer")
    parser.add_argument("--applica", action="store_true", help="scrive davvero (senza: solo dry-run)")
    parser.add_argument("--backup-dir", default=None, type=Path, help="default: ~/KORA_backup_firma_<data>")
    args = parser.parse_args(argv)

    radice = args.cartella.resolve()
    db = (args.db or (radice / "kora_data" / "kora_studio.db")).resolve()
    if not db.is_file():
        print(f"database non trovato: {db}", file=sys.stderr)
        return 2

    sys.path.insert(0, str(radice))
    from kora_studio.agents import firma as modulo_firma  # noqa: PLC0415
    from kora_studio.agents import mixer, sonic_signature  # noqa: PLC0415
    from kora_studio.agents.director import KoraDirector  # noqa: PLC0415
    from kora_studio.db.database import Database  # noqa: PLC0415

    asset = sonic_signature.asset_attuale()
    sha_asset_prima = sha_file(Path(str((asset or {}).get("file") or "")))
    if not asset or not asset.get("approvato"):
        print("nessun asset approvato in libreria: la firma non sarebbe montabile", file=sys.stderr)
        return 3

    direttore = KoraDirector(db=Database(db))
    progetto = direttore.get_project(args.progetto)
    if not progetto:
        print(f"progetto non trovato: {args.progetto}", file=sys.stderr)
        return 2

    prima = modulo_firma.decisione(progetto)
    prefs = dict(progetto.get("preferences") or {})
    dopo_prefs = dict(prefs)
    if args.stato == "non_specificata":
        dopo_prefs.pop("firma_vocale", None)
    else:
        esistente = prefs.get("firma_vocale") if isinstance(prefs.get("firma_vocale"), dict) else {}
        base = dict(esistente) if esistente else {}
        if not base:
            archiviato = (prefs.get("reel_spec") or {}).get("firma_vocale")
            base = dict(archiviato) if isinstance(archiviato, dict) else {}
        if not base:
            base = modulo_firma._config_da_brand()  # parametri dell'asset approvato
        base["stato"] = args.stato
        base["abilitata"] = args.stato == "attiva"
        base.setdefault("firma_id", modulo_firma.ID_ISTITUZIONALE)
        dopo_prefs["firma_vocale"] = base
    dopo = modulo_firma.decisione({"preferences": dopo_prefs})

    print()
    print(f"progetto: {args.progetto} — {progetto.get('title')}")
    print(f"database: {db}")
    print(f"asset approvato: {sha_asset_prima} · {asset.get('durata_sec')} s")
    print()
    print("PRIMA")
    print(f"  stato {prima['stato']} · origine {prima['origine']} · abilitata {prima['abilitata']}")
    print(f"  motivo: {prima['motivo']}")
    print("DOPO")
    print(f"  stato {dopo['stato']} · origine {dopo['origine']} · abilitata {dopo['abilitata']}")
    print(f"  motivo: {dopo['motivo']}")
    cambiamento = prima["impronta"] != dopo["impronta"]
    print(f"impronta della decisione: {prima['impronta'][:16]}… → {dopo['impronta'][:16]}…")
    print("chiamate previste a Cartesia: 0 (si riusa l'asset approvato)")
    if not cambiamento:
        print("\nNessun cambiamento: il progetto è già in questo stato. Non scrivo niente.")
        return 0

    if not args.applica:
        print("\nDRY-RUN: non ho scritto niente. Per applicare aggiungi --applica.")
        return 0

    # ---- backup verificato ------------------------------------------------- #
    quando = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    destinazione = (args.backup_dir or Path.home() / f"KORA_backup_firma_{quando}").expanduser()
    destinazione.mkdir(parents=True, exist_ok=True)
    copia_db = destinazione / db.name
    shutil.copy2(db, copia_db)
    if sha_file(copia_db) != sha_file(db):
        print(f"backup non verificato in {copia_db}: mi fermo", file=sys.stderr)
        return 4
    (destinazione / f"preferenze_{args.progetto}.json").write_text(
        json.dumps(prefs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"\nbackup verificato: {copia_db}")

    altre_prima = impronte_preferenze(db)

    esito = mixer.imposta_firma(direttore, args.progetto, stato=args.stato, motivo=args.motivo)
    if not esito.get("ok"):
        print(f"comando rifiutato: {esito.get('motivo')}", file=sys.stderr)
        return 5

    altre_dopo = impronte_preferenze(db)
    cambiate = sorted(
        identificativo
        for identificativo, impronta in altre_dopo.items()
        if identificativo != args.progetto and altre_prima.get(identificativo) != impronta
    )
    sha_asset_dopo = sha_file(Path(str((sonic_signature.asset_attuale() or {}).get("file") or "")))
    progetto_dopo = direttore.get_project(args.progetto) or {}
    stato_finale = modulo_firma.decisione(progetto_dopo)
    stato_mix = direttore.audio_state(args.progetto)

    print()
    print("APPLICATO")
    print(f"  stato {stato_finale['stato']} · origine {stato_finale['origine']} · montabile {stato_finale['montabile']}")
    print(f"  revisione creata: sì ({len(direttore.get_project_versions(args.progetto))} versioni in archivio)")
    print(f"  mix audio: {stato_mix.get('state')} (obsoleto = sarà rifatto al prossimo render)")
    print(f"  asset della firma: {'invariato' if sha_asset_prima == sha_asset_dopo else 'CAMBIATO'}")
    print(f"  altri progetti modificati: {cambiate or 'nessuno'}")
    print(f"  chiamate a Cartesia: {esito.get('chiamate_api', 0)}")
    if cambiate:
        print("ATTENZIONE: qualcosa ha toccato altri progetti: usa il backup e segnalalo", file=sys.stderr)
        return 6
    if sha_asset_prima != sha_asset_dopo:
        print("ATTENZIONE: l'asset della firma è cambiato: non doveva accadere", file=sys.stderr)
        return 7
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
