#!/usr/bin/env python3
"""Rigenera `consegna_3.7.5/MANIFEST_SHA256.md` con le impronte dei file presenti.

Il manifest non elenca sé stesso (cambierebbe a ogni riscrittura) e cita il
commit del **motore**, non quello dei documenti: un manifest che nomina il
proprio commit non è verificabile.

Uso:

    python tools/audit_375/aggiorna_manifest_consegna.py consegna_3.7.5 [commit-motore]
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ESCLUSI = {"MANIFEST_SHA256.md"}


def main(argv: list[str]) -> int:
    radice = Path(argv[1] if len(argv) > 1 else "consegna_3.7.5").resolve()
    motore = argv[2] if len(argv) > 2 else "96ab6d5"
    if not radice.is_dir():
        print(f"cartella non trovata: {radice}", file=sys.stderr)
        return 2

    righe: list[str] = []
    for file in sorted(radice.rglob("*")):
        if not file.is_file():
            continue
        rel = "./" + file.relative_to(radice).as_posix()
        if rel[2:] in ESCLUSI:
            continue
        righe.append(f"{hashlib.sha256(file.read_bytes()).hexdigest()}  {rel}")

    testo = f"""# MANIFEST SHA-256 — consegna 3.7.5

Baseline **3.7.5 verificata su Mac Intel** · tag `v3.7.5-mac-intel-baseline` ·
motore (codice `kora_studio/`): commit `{motore}` · ramo
`arena/36db4987-openmontage`.

Le impronte qui sotto sono quelle dei file **di questa cartella**. Il commit del
motore è fisso di proposito: un manifest che cita il proprio commit cambierebbe
ogni volta che lo si rigenera, e non sarebbe più verificabile.

Per verificare, dalla cartella `consegna_3.7.5`:

    sha256sum -c <(sed -n '/^```$/,/^```$/p' MANIFEST_SHA256.md | grep -v '^```')     # Linux
    shasum -a 256 -c <(sed -n '/^```$/,/^```$/p' MANIFEST_SHA256.md | grep -v '^```')  # macOS

(il primo blocco recintato del documento **sono** le impronte: è per questo che
qui sopra non ci sono altri blocchi).

(righe: hash, due spazi, percorso. Il manifest non elenca sé stesso: cambierebbe
ogni volta che lo si riscrive.)

```
{chr(10).join(righe)}
```
"""

    (radice / "MANIFEST_SHA256.md").write_text(testo, encoding="utf-8")
    print(f"{len(righe)} file · motore {motore} · {radice.name}/MANIFEST_SHA256.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
