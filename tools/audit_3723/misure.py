"""Misure sui fotogrammi dei render — condivise da collaudo e test.

Stanno qui, e non dentro lo script di collaudo, perché **devono poter essere
provate**. Le maschere sbagliate della 3.7.4 («blu» che in realtà era giallo)
sono passate inosservate proprio perché nessun test poteva chiamarle.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

# Colori dichiarati dal collaudo, e la loro maschera.
AVORIO_RGB = (247, 243, 234)  # #F7F3EA — colore di marca, scena A
ORO_RGB = (255, 196, 0)  # #FFC400 — colore manuale, scena B


def misura(percorso: Path) -> dict[str, Any]:
    """Testo nel fotogramma: pixel, posizione, colore **e altezza del blocco**.

    Maschere separate e dichiarate:

    * `avorio`: il colore di marca #F7F3EA (A);
    * `oro`:    il colore manuale #FFC400 (B, quello che lo script imposta);
    * `blu`:    blu vero (`b > r+50` e `b > g+40`). Prima era `r>200, g>150,
      b<80`, cioè **giallo**: contava l'oro e lo chiamava blu;
    * `ink`:    inchiostro, qualunque colore che spicchi sul fondo scuro.

    `altezza_glifo` è la distanza fra il primo e l'ultimo pixel di testo: è la
    misura che smaschera un font ripiegato sul bitmap di Pillow (8 px invece dei
    51 attesi a dimensione 70).
    """
    from PIL import Image

    with Image.open(percorso) as immagine:
        rgb = immagine.convert("RGB")
        larghezza, altezza = rgb.size
        dati = rgb.load()
        avorio = oro = blu = rossi = ink = 0
        somma = 0
        minimo_y, massimo_y = altezza, -1
        for y in range(altezza):
            for x in range(larghezza):
                r, g, b = dati[x, y]
                if (r + g + b) > 380:
                    ink += 1
                    somma += y
                    minimo_y = min(minimo_y, y)
                    massimo_y = max(massimo_y, y)
                if r > 210 and g > 200 and b > 175 and abs(r - b) < 60:
                    avorio += 1
                if r > 200 and 140 < g < 215 and b < 110 and (r - b) > 110:
                    oro += 1
                if b > 140 and b > r + 50 and b > g + 40:
                    blu += 1
                if r > 140 and g < 80 and b < 80:
                    rossi += 1
        return {
            "chiari": ink,
            "ink": ink,
            "avorio": avorio,
            "oro": oro,
            "blu": blu,
            "rossi": rossi,
            "y_medio": int(somma / ink) if ink else -1,
            "y_min": minimo_y if ink else -1,
            "y_max": massimo_y if ink else -1,
            "altezza_glifo": (massimo_y - minimo_y + 1) if ink else 0,
            "larghezza": larghezza,
            "altezza": altezza,
        }


def scheda_video(percorso: Path) -> dict[str, Any]:
    """Percorso, dimensione e SHA-256 di un file: la prova che è lo stesso video."""
    import hashlib

    percorso = Path(percorso)
    if not percorso.is_file():
        return {"esiste": False, "percorso": str(percorso), "bytes": 0, "sha256": None}
    return {
        "esiste": True,
        "percorso": str(percorso),
        "bytes": percorso.stat().st_size,
        "sha256": hashlib.sha256(percorso.read_bytes()).hexdigest(),
    }
