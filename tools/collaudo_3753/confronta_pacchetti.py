#!/usr/bin/env python3
"""Confronto analitico fra due pacchetti KORA (zip) — file per file, non a occhio.

Nasce dall'audit RC3: «i due ZIP differiscono solo nel manifest?». Il confronto
si fa sui **contenuti**: per ogni voce si calcola lo SHA-256 dei byte
decompressi, così le differenze di orario di compressione non contano e un file
riscritto identico non risulta «diverso».

Restituisce quattro elenchi — identici · differenti · solo nel primo · solo nel
secondo — e un verdetto esplicito: `solo_manifest` quando l'unica differenza è
`MANIFEST_SHA256.md`.

Uso::

    python confronta_pacchetti.py A.zip B.zip [--out confronto.json] [--cartella-prefisso P]

Codici di uscita: 0 = confronto eseguito · 2 = uno dei due archivi non è
leggibile (il confronto non è stato fatto).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def impronte(percorso: Path) -> dict[str, tuple[str, int]]:
    """nome della voce → (sha256 dei byte, dimensione), senza le cartelle."""

    risultato: dict[str, tuple[str, int]] = {}
    with zipfile.ZipFile(percorso) as archivio:
        voci = [voce for voce in archivio.infolist() if not voce.is_dir()]
        # la cartella radice (KORA_…/) è la stessa per tutte le voci: si toglie
        radice = ""
        if voci:
            prima = voci[0].filename.split("/", 1)
            if len(prima) == 2 and all(v.filename.startswith(prima[0] + "/") for v in voci):
                radice = prima[0] + "/"
        for voce in voci:
            dati = archivio.read(voce)
            nome = voce.filename[len(radice) :] if voce.filename.startswith(radice) else voce.filename
            risultato[nome] = (hashlib.sha256(dati).hexdigest(), len(dati))
    return risultato


def verdetto(differenti: list[str], solo_a: list[str], solo_b: list[str]) -> str:
    if not differenti and not solo_a and not solo_b:
        return "identici"
    if differenti == ["MANIFEST_SHA256.md"] and not solo_a and not solo_b:
        return "solo_manifest"
    return "differenze_oltre_il_manifest"


def main(argv: list[str] | None = None) -> int:
    opzioni = argparse.ArgumentParser(description="Confronto analitico fra due pacchetti KORA")
    opzioni.add_argument("primo", type=Path)
    opzioni.add_argument("secondo", type=Path)
    opzioni.add_argument("--out", type=Path, default=None)
    argomenti = opzioni.parse_args(argv)

    primo, secondo = argomenti.primo.expanduser(), argomenti.secondo.expanduser()
    for percorso in (primo, secondo):
        if not percorso.is_file() or not zipfile.is_zipfile(percorso):
            print(f"archivio non leggibile: {percorso}", file=sys.stderr)
            return 2

    a, b = impronte(primo), impronte(secondo)
    comuni = sorted(set(a) & set(b))
    identici = [nome for nome in comuni if a[nome] == b[nome]]
    differenti = [nome for nome in comuni if a[nome] != b[nome]]
    solo_a = sorted(set(a) - set(b))
    solo_b = sorted(set(b) - set(a))

    esito = verdetto(differenti, solo_a, solo_b)
    rapporto: dict[str, Any] = {
        "protocollo": "kora-confronto-pacchetti/1",
        "quando": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "primo": {"file": primo.name, "byte": primo.stat().st_size, "voci": len(a)},
        "secondo": {"file": secondo.name, "byte": secondo.stat().st_size, "voci": len(b)},
        "conteggi": {
            "comuni": len(comuni),
            "identici": len(identici),
            "differenti": len(differenti),
            "solo_nel_primo": len(solo_a),
            "solo_nel_secondo": len(solo_b),
        },
        "differenti": [
            {"file": nome, "sha256_primo": a[nome][0], "sha256_secondo": b[nome][0],
             "byte_primo": a[nome][1], "byte_secondo": b[nome][1]}
            for nome in differenti
        ],
        "solo_nel_primo": solo_a,
        "solo_nel_secondo": solo_b,
        "verdetto": esito,
        "nota": (
            "il confronto è sui contenuti (SHA-256 dei byte decompressi): gli orari "
            "di compressione non producono differenze"
        ),
    }
    testo = json.dumps(rapporto, ensure_ascii=False, indent=2) + "\n"
    if argomenti.out:
        argomenti.out.parent.mkdir(parents=True, exist_ok=True)
        argomenti.out.write_text(testo, encoding="utf-8")

    print(f"primo:  {primo.name} · {rapporto['primo']['byte']} byte · {len(a)} voci")
    print(f"secondo:{secondo.name} · {rapporto['secondo']['byte']} byte · {len(b)} voci")
    for nome in ("comuni", "identici", "differenti", "solo_nel_primo", "solo_nel_secondo"):
        print(f"  {nome:16} {rapporto['conteggi'][nome]}")
    if differenti:
        print("  differenti:")
        for voce in rapporto["differenti"]:
            print(f"    · {voce['file']} ({voce['byte_primo']} → {voce['byte_secondo']} byte)")
    for etichetta, elenco in (("solo nel primo", solo_a), ("solo nel secondo", solo_b)):
        for nome in elenco:
            print(f"  {etichetta}: {nome}")
    print(f"verdetto: {esito}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
