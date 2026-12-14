#!/usr/bin/env python3
"""Genera MANIFEST_DELIVERABLE.json e CHECKSUMS_SHA256.txt per la consegna 3.7.2.

Il manifest elenca ogni file della cartella di consegna con dimensione e SHA-256,
più il pacchetto applicativo (che vive fuori dalla cartella). Non contiene l'impronta
del pacchetto documentale che lo racchiude: sarebbe impossibile, perché cambierebbe
il contenuto dell'archivio stesso.

Uso:
    python3 tools/manifest_consegna_372.py --commit <sha> --installer <file.zip>
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
from pathlib import Path

RADICE = Path(__file__).resolve().parents[1]
CONSEGNA = RADICE / "consegna_da_caricare" / "KORA STUDIO 3.7.2 — RELEASE & AUDIT COMPLETO"


def sha256(percorso: Path) -> str:
    h = hashlib.sha256()
    with percorso.open("rb") as fh:
        for blocco in iter(lambda: fh.read(1 << 20), b""):
            h.update(blocco)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", required=True)
    ap.add_argument("--installer", required=True)
    args = ap.parse_args()

    installer = Path(args.installer)
    voci = []
    derivati = {"CHECKSUMS_SHA256.txt", "MANIFEST_DELIVERABLE.json"}
    for percorso in sorted(CONSEGNA.rglob("*")):
        if not percorso.is_file():
            continue
        # i due file che stiamo generando non possono contenere la propria impronta
        if percorso.name in derivati and percorso.parent == CONSEGNA:
            continue
        voci.append(
            {
                "percorso": percorso.relative_to(CONSEGNA).as_posix(),
                "byte": percorso.stat().st_size,
                "sha256": sha256(percorso),
            }
        )

    manifest = {
        "prodotto": "KORA Studio Light",
        "versione": "3.7.2",
        "revisione": "post-audit",
        "commit": args.commit,
        "generato": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pacchetto_applicativo": {
            "nome": installer.name,
            "byte": installer.stat().st_size,
            "sha256": sha256(installer),
            "file_interni": 521,
        },
        "pacchetto_documentale": {
            "nome": "KORA_3.7.2_pacchetto_completo.zip",
            "nota": "l'impronta è pubblicata fuori dall'archivio (messaggio di consegna e "
            "consegna_da_caricare/SHA256_PACCHETTO_DOCUMENTALE.txt): un archivio non può "
            "contenere la propria impronta",
        },
        "documenti": voci,
        "documenti_totali": len(voci),
        "assenti_dichiarati": [
            "asset della firma sonora (nessun asset approvato)",
            "materiali del Teaser 01 originale (non presenti nella sandbox di audit)",
            "video del Teaser 01 originale (conseguenza del punto precedente)",
            "screenshot del pannello (nessun display nella sandbox)",
        ],
    }

    (CONSEGNA / "MANIFEST_DELIVERABLE.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    righe = [
        "# CHECKSUMS SHA-256 — KORA Studio 3.7.2 (revisione post-audit)",
        f"# commit: {args.commit}",
        "# verifica: shasum -a 256 -c CHECKSUMS_SHA256.txt   (dalla cartella del pacchetto)",
        "",
        f"{manifest['pacchetto_applicativo']['sha256']}  {installer.name}",
    ]
    for voce in voci:
        if voce["percorso"] in {"CHECKSUMS_SHA256.txt", "MANIFEST_DELIVERABLE.json"}:
            continue
        righe.append(f"{voce['sha256']}  {voce['percorso']}")
    (CONSEGNA / "CHECKSUMS_SHA256.txt").write_text("\n".join(righe) + "\n", encoding="utf-8")

    release = {
        "prodotto": "KORA Studio Light",
        "versione": "3.7.2",
        "revisione": "post-audit",
        "commit": args.commit,
        "branch": "arena/36db4987-openmontage",
        "remoto": "https://github.com/profdepaolis/OpenMontage.git",
        "pacchetto_applicativo": {
            "nome": installer.name,
            "sha256": manifest["pacchetto_applicativo"]["sha256"],
            "byte": manifest["pacchetto_applicativo"]["byte"],
            "drive_id": "1UUwMeOHxukaP6RY2C8W7KmAFtspuDI_u",
        },
        "documentazione": {
            "nome": "KORA_3.7.2_pacchetto_completo.zip",
            "documenti": len(voci),
            "impronta_in": "MANIFEST_DELIVERABLE.json (per file) · SHA-256 dell'archivio nel messaggio di consegna",
        },
        "esito": {
            "matrice": "5 PASS · 6 PARTIAL · 1 FAIL · 1 NOT TESTED · 1 BLOCKED",
            "suite": "vedi 03_TEST_E_QA/suite_pytest_finale_ffprobe_reale.txt",
            "installer_simulato": "21 PASS · 0 FAIL · 1 WARN",
        },
        "installazione_eseguita_sul_mac": False,
    }
    (CONSEGNA / "RELEASE.json").write_text(
        json.dumps(release, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"documenti: {len(voci)}")
    print(f"installer: {manifest['pacchetto_applicativo']['sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
