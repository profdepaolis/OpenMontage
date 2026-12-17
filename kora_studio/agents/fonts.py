"""Risoluzione dei font per i fotogrammi: un solo posto, nessun ripiego muto.

3.7.4.1 — il difetto che questo modulo chiude è nato dal silenzio: se il font di
marca non c'era (installazione senza `assets/kora/`, oppure macOS dove i percorsi
`/usr/share/fonts/truetype/dejavu` non esistono), `ImageFont.load_default()`
restituiva il font bitmap di Pillow — **10 px, non scalabile**. Il testo richiesto
a 70 px finiva alto 8 px: leggibile a stento, e nessun errore da nessuna parte.

Qui invece:

1. si cerca il font di marca in `assets/kora/`;
2. si cercano i font di sistema, **compresi quelli di macOS** (Supplemental,
   `/Library/Fonts`, `~/Library/Fonts`) e quelli di Linux;
3. come ultima risorsa si usa il font scalabile incorporato in Pillow
   (`load_default(size=…)`, disponibile da Pillow 10.1), che rispetta la dimensione;
4. se non c'è niente di tutto questo si solleva un errore **con l'elenco dei
   percorsi provati**: meglio un render che si ferma che un video illeggibile.

`diagnostica()` racconta quale file è stato scelto, così collaudo e diagnosi non
devono indovinare.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Optional

from kora_studio.config import ASSETS_KORA_DIR

#: Font di marca attesi, per stile.
FONT_BRAND = {
    "serif": "PlayfairDisplay.ttf",
    "italic": "PlayfairDisplay-Italic.ttf",
    "sans": "SpaceGrotesk.ttf",
}

#: Percorsi di sistema: macOS prima (Intel e Apple Silicon), poi Linux.
SISTEMA_MAC = (
    "/System/Library/Fonts/Supplemental/Georgia.ttf",
    "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
    "/System/Library/Fonts/Supplemental/Didot.ttc",
    "/System/Library/Fonts/Supplemental/Helvetica.ttc",
    "/System/Library/Fonts/Helvetica.ttc",
    "/System/Library/Fonts/Geneva.ttf",
    "/Library/Fonts/Arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
)
SISTEMA_LINUX = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
)


def _utente_font() -> list[str]:
    """`~/Library/Fonts` su macOS, `~/.fonts` su Linux."""
    casa = Path.home()
    candidati = []
    for cartella in (casa / "Library" / "Fonts", casa / ".fonts", casa / ".local/share/fonts"):
        if cartella.is_dir():
            for file in sorted(cartella.glob("*.tt[fc]")) + sorted(cartella.glob("*.otf")):
                candidati.append(str(file))
    return candidati


def candidati(size: int, *, italic: bool = False, sans: bool = False) -> list[str]:
    """I percorsi da provare, **in ordine di preferenza**, per uno stile."""
    if sans:
        brand = [FONT_BRAND["sans"]]
    elif italic:
        brand = [FONT_BRAND["italic"], FONT_BRAND["serif"]]
    else:
        brand = [FONT_BRAND["serif"]]

    cartella_marca = Path(ASSETS_KORA_DIR)
    lista: list[str] = [str(cartella_marca / nome) for nome in brand]
    lista.extend(SISTEMA_MAC)
    # su macOS i nomi sono "Supplemental/…"; se il serif non c'è, un sans è meglio
    # del bitmap: l'ordine è per stile richiesto, non per famiglia.
    lista.extend(SISTEMA_LINUX)
    lista.extend(_utente_font())
    return lista


def carica_font(size: int, *, italic: bool = False, sans: bool = False) -> Any:
    """Il font alla dimensione richiesta, **sempre scalabile**.

    Restituisce un `FreeTypeFont`. Solleva `RuntimeError` se nessun font
    scalabile è disponibile: non esiste più il caso «dimensione ignorata».
    """
    from PIL import ImageFont

    dimensione = max(6, int(size))
    provati: list[str] = []
    for percorso in candidati(dimensione, italic=italic, sans=sans):
        file = Path(percorso)
        if not file.is_file():
            provati.append(f"{percorso} (assente)")
            continue
        try:
            return ImageFont.truetype(str(file), size=dimensione)
        except Exception as errore:  # file corrotto o formato non supportato
            provati.append(f"{percorso} ({errore})")

    # Ultima risorsa: il font scalabile incorporato in Pillow (>= 10.1).
    try:
        return ImageFont.load_default(size=dimensione)
    except TypeError:  # Pillow vecchio: `load_default()` non accetta la dimensione
        pass

    raise RuntimeError(
        "nessun font scalabile disponibile: il testo non può essere disegnato alla "
        f"dimensione richiesta ({dimensione} px).\n"
        "Percorsi provati:\n  " + "\n  ".join(provati[:20]) + "\n"
        f"Installa il font di marca in {ASSETS_KORA_DIR} "
        "(PlayfairDisplay.ttf, PlayfairDisplay-Italic.ttf, SpaceGrotesk.ttf)."
    )


def _fonte_scelta(size: int = 64, *, italic: bool = False, sans: bool = False) -> dict[str, Any]:
    """Quale file verrebbe usato, senza disegnare — per collaudo e diagnosi."""
    from PIL import ImageFont

    for percorso in candidati(size, italic=italic, sans=sans):
        if Path(percorso).is_file():
            try:
                font = ImageFont.truetype(str(percorso), size=size)
                altezza = getattr(font, "getbbox", lambda *_: (0, 0, 0, 0))("Ag")
                return {
                    "file": percorso,
                    "marca": Path(percorso).parent == Path(ASSETS_KORA_DIR),
                    "altezza_glifo_px": int(altezza[3] - altezza[1]),
                }
            except Exception:
                continue
    return {"file": None, "marca": False, "altezza_glifo_px": None, "ripiego": "load_default scalabile"}


def diagnostica() -> dict[str, Any]:
    """Lo stato dei font, per il collaudo e per chi deve capire un render strano."""
    brand_dir = Path(ASSETS_KORA_DIR)
    return {
        "cartella_marca": str(brand_dir),
        "cartella_marca_esiste": brand_dir.is_dir(),
        "font_di_marca": {
            nome: (brand_dir / nome).is_file() for nome in FONT_BRAND.values()
        },
        "scelte": {
            "serif": _fonte_scelta(64),
            "italic": _fonte_scelta(64, italic=True),
            "sans": _fonte_scelta(64, sans=True),
        },
        "piattaforma": sys.platform,
        "nota": "se `file` è None il testo usa il font scalabile incorporato in Pillow: si vede, ma non è il Marchio",
    }
