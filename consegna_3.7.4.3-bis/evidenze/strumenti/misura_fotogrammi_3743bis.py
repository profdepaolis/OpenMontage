#!/usr/bin/env python3
"""3.7.4.3-bis — conta le scritte nei fotogrammi, non le promesse del manifest.

Per ogni istante richiesto estrae un fotogramma dal video indicato e misura
quanti «gruppi di righe» contengono lettere del colore atteso. Serve a
distinguere **una** scritta da **due** senza guardare il video a occhio:

* `(226, 208, 168)` è la tinta fissa del vecchio titolo dell'anteprima
  (`cinematic_editor._render_subtitle_overlay_png`, riga 275): nessuno stile
  tipografico la produce, quindi ogni pixel di quella tinta è un titolo legacy;
* `(247, 243, 234)` è l'avorio `#F7F3EA` dello Studio.

Uso:
    /tmp/venvA/bin/python misura_fotogrammi_3743bis.py --video anteprima.mp4 \
        --istante 6.0 --istante 12.0 [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

RADICE = Path(__file__).resolve().parents[3]
if str(RADICE) not in sys.path:
    sys.path.insert(0, str(RADICE))

TINTE = {
    "titolo_legacy": (226, 208, 168),
    "testo_studio": (247, 243, 234),
    # la scena finale del progetto reale scrive in oro (override di scena #B59A62)
    "testo_oro": (181, 154, 98),
}


def _bande(maschera, minimo_px: int = 8, salto: int = 6) -> list[tuple[int, int]]:
    righe = [r for r in range(maschera.shape[0]) if maschera[r].sum() >= minimo_px]
    if not righe:
        return []
    bande: list[tuple[int, int]] = []
    inizio = precedente = righe[0]
    for riga in righe[1:]:
        if riga - precedente > salto:
            bande.append((inizio, precedente))
            inizio = riga
        precedente = riga
    bande.append((inizio, precedente))
    return bande


def misura(video: Path, istanti: list[float], tolleranza: int = 22) -> dict:
    import numpy as np
    from PIL import Image

    from kora_studio.media_tools import find_ffmpeg

    ffmpeg = find_ffmpeg() or "ffmpeg"
    esiti = []
    with tempfile.TemporaryDirectory(prefix="misura3743bis_") as tmp:
        for istante in istanti:
            png = Path(tmp) / f"f_{istante:.2f}.png"
            subprocess.run(
                [ffmpeg, "-y", "-loglevel", "error", "-ss", f"{istante}", "-i", str(video),
                 "-frames:v", "1", str(png)],
                check=True,
            )
            immagine = np.asarray(Image.open(png).convert("RGB")).astype(int)
            altezza = immagine.shape[0]
            voce = {"istante_sec": istante, "altezza_px": int(altezza), "tinte": {}}
            for nome, (r, g, b) in TINTE.items():
                maschera = (
                    (abs(immagine[:, :, 0] - r) <= tolleranza)
                    & (abs(immagine[:, :, 1] - g) <= tolleranza)
                    & (abs(immagine[:, :, 2] - b) <= tolleranza)
                )
                bande = _bande(maschera)
                voce["tinte"][nome] = {
                    "pixel": int(maschera.sum()),
                    "bande": len(bande),
                    "estensioni_y": [
                        [round(a / altezza, 3), round(b_ / altezza, 3)] for a, b_ in bande
                    ],
                }
            esiti.append(voce)
    return {"video": str(video), "fotogrammi": esiti}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--istante", action="append", type=float, default=[])
    ap.add_argument("--json")
    args = ap.parse_args()
    risultato = misura(Path(args.video), args.istante or [1.0])
    testo = json.dumps(risultato, ensure_ascii=False, indent=2)
    if args.json:
        Path(args.json).write_text(testo, encoding="utf-8")
    print(testo)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
