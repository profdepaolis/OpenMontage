#!/usr/bin/env python3
"""3.7.5.2 — diagnosi della firma sonora, progetto per progetto (sola lettura).

Dice, per ogni Reel presente nel database:

* **stato** dichiarato (`non_specificata`, `attiva`, `disattivata`);
* **origine** della decisione (`progetto`, `reel_spec`, `predefinita_brand`);
* se l'asset approvato esiste ed è **montabile** (con il suo SHA-256);
* il **motivo** in chiaro, cioè perché la firma si monta o non si monta;
* le eventuali **incoerenze** fra le preferenze del brand e l'asset approvato.

Non scrive niente: apre SQLite in `mode=ro`, non importa moduli che salvano,
non tocca la libreria delle firme. Alla fine ricontrolla l'impronta dell'asset
istituzionale e dichiara se è rimasta identica.

Uso:

    .venv/bin/python diagnosi_firma_3752.py \
        --db kora_data/kora_studio.db --cartella . --out ~/KORA_firma_progetti.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

#: versione dello strumento, dichiarata nel log dell'installer (RC4)
VERSIONE_STRUMENTO = "3.7.5.2"


def sha_file(percorso: Path | None) -> str | None:
    if not percorso or not Path(percorso).is_file():
        return None
    lettore = hashlib.sha256()
    with open(percorso, "rb") as manico:
        for blocco in iter(lambda: manico.read(1 << 20), b""):
            lettore.update(blocco)
    return lettore.hexdigest()


def apri_lettura(percorso: Path) -> sqlite3.Connection:
    if not percorso.is_file():
        raise SystemExit(f"database non trovato: {percorso}")
    # mode=ro: se il file non è scrivibile la lettura funziona lo stesso, e
    # nessuna query può cambiare lo stato dei progetti
    connessione = sqlite3.connect(f"file:{percorso}?mode=ro", uri=True, timeout=10)
    connessione.row_factory = sqlite3.Row
    return connessione


def preferenze_di(riga: sqlite3.Row) -> dict:
    try:
        letto = json.loads(riga["preferences_json"] or "{}")
    except (TypeError, json.JSONDecodeError):
        return {}
    return letto if isinstance(letto, dict) else {}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Diagnosi della firma sonora (sola lettura)")
    parser.add_argument("--db", required=True, type=Path, help="kora_data/kora_studio.db")
    parser.add_argument("--cartella", default=".", type=Path, help="radice dell'installazione")
    parser.add_argument("--out", type=Path, default=None, help="rapporto JSON")
    parser.add_argument("--progetto", default="", help="limita a un solo progetto")
    args = parser.parse_args(argv)

    sys.path.insert(0, str(args.cartella.resolve()))
    from kora_studio.agents import firma as modulo_firma  # noqa: PLC0415
    from kora_studio.agents import signature_library, sonic_signature  # noqa: PLC0415

    asset_prima = sonic_signature.asset_attuale()
    sha_prima = sha_file(Path(str((asset_prima or {}).get("file") or "")))

    connessione = apri_lettura(args.db)
    query = "SELECT id, title, preferences_json, updated_at, current_version FROM projects"
    parametri: tuple[str, ...] = ()
    if args.progetto:
        query += " WHERE id = ?"
        parametri = (args.progetto,)
    righe = connessione.execute(query + " ORDER BY updated_at DESC", parametri).fetchall()
    connessione.close()

    progetti: list[dict] = []
    for riga in righe:
        prefs = preferenze_di(riga)
        decisione = modulo_firma.decisione({"preferences": prefs})
        firma = decisione.get("firma") or {}
        progetti.append(
            {
                "id": riga["id"],
                "titolo": riga["title"],
                "aggiornato": riga["updated_at"],
                "versione_progetto": riga["current_version"],
                "stato": decisione.get("stato"),
                "origine": decisione.get("origine"),
                "abilitata": decisione.get("abilitata"),
                "montabile": decisione.get("montabile"),
                "motivo": decisione.get("motivo"),
                "dichiarazione_progetto": prefs.get("firma_vocale") or None,
                "dichiarazione_reel_spec": (prefs.get("reel_spec") or {}).get("firma_vocale") or None,
                "firma_id": firma.get("id"),
                "durata_sec": firma.get("durata_sec"),
                "sha256_asset": firma.get("sha256"),
                "coerenza_ok": (decisione.get("coerenza") or {}).get("ok"),
                "coerenza_note": (decisione.get("coerenza") or {}).get("note") or [],
                "impronta_decisione": decisione.get("impronta"),
            }
        )

    asset_dopo = sonic_signature.asset_attuale()
    sha_dopo = sha_file(Path(str((asset_dopo or {}).get("file") or "")))

    print()
    print("Firma sonora — diagnosi dei progetti (sola lettura)")
    print("=" * 78)
    for voce in progetti:
        montata = "SÌ" if voce["montabile"] else "no"
        print(f"{voce['id']}  {str(voce['titolo'])[:38]:<38} firma: {montata}")
        print(
            f"    stato {voce['stato']} · origine {voce['origine']} · "
            f"durata {voce['durata_sec']} s"
        )
        print(f"    perché: {voce['motivo']}")
        for nota in voce["coerenza_note"]:
            print(f"    incoerenza: {nota}")
    if not progetti:
        print("nessun progetto nel database indicato")
    print()
    print(f"asset approvato: {sha_prima or 'assente'}")
    print(f"dopo la diagnosi: {sha_dopo or 'assente'}")
    if sha_prima != sha_dopo:
        print("ATTENZIONE: l'asset è cambiato durante la diagnosi (non dovrebbe accadere)")
    else:
        print("asset invariato: la diagnosi non ha scritto niente")

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        rapporto = {
            "protocollo": "kora-diagnosi-firma/1",
            "versione": "3.7.5.2",
            "quando": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "database": str(args.db),
            "installazione": str(args.cartella.resolve()),
            "asset": {
                "file": (asset_prima or {}).get("file"),
                "sha256_prima": sha_prima,
                "sha256_dopo": sha_dopo,
                "invariato": sha_prima == sha_dopo,
                "durata_sec": (asset_prima or {}).get("durata_sec"),
            },
            "impostazioni": modulo_firma.impostazioni(),
            "libreria": signature_library.elenca(),
            "progetti": progetti,
        }
        args.out.write_text(json.dumps(rapporto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"rapporto: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
