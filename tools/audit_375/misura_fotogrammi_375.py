#!/usr/bin/env python3
"""3.7.5 — le stesse misure sui fotogrammi della 3.7.4.3-bis, rifatte sul motore nuovo.

La 3.7.4.3-bis aveva misurato, nell'anteprima del progetto reale, una banda di
testo legacy: colore (226, 208, 168), righe fra y 0,611 e 0,631, larga
364 / 286 / 169 px a 6 / 12 / 17 s. Era il ramo `_render_subtitle_overlay_png`
che disegnava `title_text` con un motore parallelo.

Questo strumento ripete **la stessa misura** su un'anteprima prodotta dal
motore in esame:

    python tools/audit_375/misura_fotogrammi_375.py --preview <anteprima.mp4> \
        --secondi 6 12 17 --out evidenze/misure_anteprima_375.json

Misure per fotogramma:

* `banda_legacy_px` — larghezza massima (in pixel) della banda con la tinta
  legacy (±12 per canale), e le righe in cui compare, in frazione dell'altezza;
* `avorio_px` — pixel del testo tipografico (#F7F3EA ± 10) nelle zone dei testi;
* `scritte_residue` — banda legacy presente nell'ultimo fotogramma.

Nessuna interpretazione: solo conteggi, con la tolleranza dichiarata.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

TINTA_LEGACY = (226, 208, 168)
AVORIO = (247, 243, 234)
TOLLERANZA = 12


def estrai(preview: Path, secondo: float, destinazione: Path) -> Path:
    destinazione.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-ss", f"{secondo:.3f}", "-i", str(preview),
            "-frames:v", "1", str(destinazione),
        ],
        check=True,
        capture_output=True,
    )
    return destinazione


def misura(immagine: Path, tinta: tuple[int, int, int] = TINTA_LEGACY) -> dict[str, Any]:
    from PIL import Image

    with Image.open(immagine) as img:
        rgb = img.convert("RGB")
        larghezza, altezza = rgb.size
        pixel = rgb.load()
        righe: dict[int, int] = {}
        for y in range(altezza):
            conta = 0
            for x in range(larghezza):
                r, g, b = pixel[x, y]
                if (
                    abs(r - tinta[0]) <= TOLLERANZA
                    and abs(g - tinta[1]) <= TOLLERANZA
                    and abs(b - tinta[2]) <= TOLLERANZA
                ):
                    conta += 1
            if conta >= 20:  # una banda, non pixel sparsi
                righe[y] = conta
        if not righe:
            return {
                "banda_px": 0,
                "righe": [],
                "y_da": None,
                "y_a": None,
                "pixel": 0,
                "larghezza": larghezza,
                "altezza": altezza,
            }
        return {
            "banda_px": max(righe.values()),
            "righe": [round(y / altezza, 4) for y in sorted(righe)],
            "y_da": round(min(righe) / altezza, 4),
            "y_a": round(max(righe) / altezza, 4),
            "pixel": sum(righe.values()),
            "larghezza": larghezza,
            "altezza": altezza,
        }


def avorio(immagine: Path, tolleranza: int = 10) -> int:
    from PIL import Image

    with Image.open(immagine) as img:
        rgb = img.convert("RGB")
        return sum(
            1
            for r, g, b in rgb.getdata()
            if abs(r - AVORIO[0]) <= tolleranza
            and abs(g - AVORIO[1]) <= tolleranza
            and abs(b - AVORIO[2]) <= tolleranza
        )


def chiaro(immagine: Path, soglia: int = 180) -> int:
    """Pixel di testo comunque chiari: regge anche la compressione dell'anteprima."""
    from PIL import Image

    with Image.open(immagine) as img:
        rgb = img.convert("RGB")
        return sum(1 for r, g, b in rgb.getdata() if min(r, g, b) > soglia)


def esegui(preview: Path, secondi: list[float], ultimo: float | None = None) -> dict[str, Any]:
    tmp = Path(tempfile.mkdtemp(prefix="misura375_"))
    fotogrammi = []
    for secondo in secondi:
        png = estrai(preview, secondo, tmp / f"f_{secondo:05.2f}.png")
        fotogrammi.append(
            {
                "secondo": secondo,
                **misura(png),
                "avorio_px": avorio(png),
                "chiaro_px": chiaro(png),
                "file": png.name,
            }
        )
    residuo = None
    if ultimo is not None:
        png = estrai(preview, ultimo, tmp / "f_ultimo.png")
        residuo = {"secondo": ultimo, **misura(png), "file": png.name}
    return {
        "preview": str(preview),
        "tinta_legacy": list(TINTA_LEGACY),
        "tolleranza": TOLLERANZA,
        "fotogrammi": fotogrammi,
        "ultimo_fotogramma": residuo,
        "scritte_residue": bool(residuo and residuo["banda_px"] > 0),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Misure sui fotogrammi dell'anteprima 3.7.5")
    parser.add_argument("--preview", required=True)
    parser.add_argument("--secondi", nargs="+", type=float, default=[6.0, 12.0, 17.0])
    parser.add_argument("--ultimo", type=float, default=None)
    parser.add_argument("--tolleranza-avorio", type=int, default=10)
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    esito = esegui(Path(args.preview), args.secondi, args.ultimo)
    testo = json.dumps(esito, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(testo, encoding="utf-8")
    print(testo)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
