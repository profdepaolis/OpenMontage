#!/usr/bin/env python3
"""Rigenera `consegna_3.7.5.2/MANIFEST_SHA256.md` con le impronte dei file presenti.

Non elenca sé stesso (cambierebbe a ogni riscrittura) e cita il commit del **motore**,
non quello dei documenti: un manifest che nomina il proprio commit non è verificabile.

Uso:

    python tools/collaudo_3751/aggiorna_manifest.py consegna_3.7.5.2 <commit-motore>
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ESCLUSI = {"MANIFEST_SHA256.md"}


def main(argv: list[str]) -> int:
    radice = Path(argv[1] if len(argv) > 1 else "consegna_3.7.5.2").resolve()
    motore = argv[2] if len(argv) > 2 else "n/d"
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

    elenco = "\n".join(righe)
    testo = f"""# MANIFEST SHA-256 — consegna 3.7.5.2

Correzione della firma sonora (decisione canonica a tre stati, comando per progetto,
libreria predisposta) sulla baseline **3.7.5 verificata su Mac Intel**
(tag `v3.7.5-mac-intel-baseline`, motore `96ab6d5`) · motore di questa consegna: commit
`{motore}` · ramo `arena/36db4987-openmontage`.

Le impronte qui sotto sono quelle dei file **di questa cartella**. Il commit del motore è
fisso di proposito: un manifest che cita il proprio commit cambierebbe ogni volta che lo si
rigenera, e non sarebbe più verificabile.

Per verificare, dalla cartella `consegna_3.7.5.2`:

```
shasum -a 256 -c <(grep -v '^#' MANIFEST_SHA256.md | grep -v '^$' | grep -v '^```')
```

I file elencati: {len(righe)}.

```
{elenco}
```
"""
    (radice / "MANIFEST_SHA256.md").write_text(testo, encoding="utf-8")
    print(f"manifest aggiornato: {len(righe)} file in {radice}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
