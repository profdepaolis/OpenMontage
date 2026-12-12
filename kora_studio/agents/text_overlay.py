"""3.7.0 — testi editoriali temporizzati davvero disegnati sul Reel.

Prima del 3.7.0 il protocollo `kora-reel/2` accettava `testi_schermo` (testo,
inizio, fine, posizione, font, dimensione, colore, allineamento, spaziatura,
opacità, animazioni) e il validatore li conservava… ma il montaggio non li
disegnava. Qui si chiude il cerchio: ogni testo diventa un PNG RGBA e viene
sovrapposto alla scena nei tempi dichiarati, anche senza voiceover.

Scelte:
- i tempi sono **relativi all'inizio della scena** (come nel protocollo) e qui
  diventano assoluti;
- il font di marca è quello originale in `assets/kora` (Playfair Display /
  Space Grotesk): nessun font di sistema se il file di marca esiste;
- `scale_in` è reso come dissolvenza con micro-slide: il PNG di overlay non può
  essere scalato per-frame da FFmpeg, e fingere una scalata a scatti sarebbe peggio.
"""

from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Any, Optional

from kora_studio.config import ASSETS_KORA_DIR

WIDTH, HEIGHT = 1080, 1920

#: posizione → (ancora verticale in frazione di altezza, margine in px)
POSIZIONI: dict[str, float] = {
    "top": 0.18,
    "center": 0.50,
    "bottom": 0.82,
    "top_left": 0.18,
    "top_right": 0.18,
    "bottom_left": 0.82,
    "bottom_right": 0.82,
}

#: palette di marca: si accettano nomi leggibili oppure #RRGGBB
PALETTE = {
    "ivory": (247, 243, 234),
    "avorio": (247, 243, 234),
    "white": (255, 255, 255),
    "bianco": (255, 255, 255),
    "gold": (214, 195, 155),
    "oro": (214, 195, 155),
    "sand": (198, 176, 138),
    "sabbia": (198, 176, 138),
    "deep": (14, 14, 13),
    "nero": (14, 14, 13),
    "black": (14, 14, 13),
    "sea": (58, 92, 96),
    "mare": (58, 92, 96),
}

#: durata delle dissolvenze (secondi)
DISSOLVENZA = 0.45


def _font(size: int, nome: str = "brand_default"):
    from kora_studio.agents.hyperframes_captions import load_kora_font

    chiave = (nome or "brand_default").strip().lower()
    if chiave in ("kora_sans", "sans", "space_grotesk", "space grotesk"):
        return load_kora_font(size, sans=True)
    if chiave in ("kora_serif_italic", "serif_italic", "playfair_italic"):
        return load_kora_font(size, italic=True)
    return load_kora_font(size)


def colore_rgba(valore: Any, opacita: Optional[float] = None) -> tuple[int, int, int, int]:
    """`#RRGGBB`, `#RGB`, nome della palette o `(r,g,b)` → RGBA con opacità."""
    alfa = 255
    if opacita is not None:
        try:
            alfa = max(0, min(255, int(round(float(opacita) * 255))))
        except (TypeError, ValueError):
            alfa = 255
    if isinstance(valore, (list, tuple)) and len(valore) >= 3:
        r, g, b = (max(0, min(255, int(c))) for c in valore[:3])
        return (r, g, b, alfa)
    testo = str(valore or "ivory").strip().lower()
    if testo in PALETTE:
        return (*PALETTE[testo], alfa)
    if testo.startswith("#"):
        esa = testo[1:]
        if len(esa) == 3:
            esa = "".join(c * 2 for c in esa)
        if len(esa) == 6:
            try:
                return (int(esa[0:2], 16), int(esa[2:4], 16), int(esa[4:6], 16), alfa)
            except ValueError:
                pass
    return (*PALETTE["ivory"], alfa)


def _allineamento(posizione: str, dichiarato: Optional[str]) -> str:
    if dichiarato in ("left", "center", "right", "sinistra", "centro", "destra"):
        return {"sinistra": "left", "centro": "center", "destra": "right"}.get(dichiarato, dichiarato)
    if posizione.endswith("_left"):
        return "left"
    if posizione.endswith("_right"):
        return "right"
    return "center"


def _margine_orizzontale(align: str) -> int:
    return 96


def disegna_png(
    testo: dict[str, Any],
    out_png: Path,
    *,
    larghezza: int = WIDTH,
    altezza: int = HEIGHT,
) -> Path:
    """Disegna UN testo su PNG trasparente. Non decide i tempi: solo l'aspetto."""
    from PIL import Image, ImageDraw

    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    contenuto = str(testo.get("testo") or "").strip()
    if not contenuto:
        raise ValueError("testo vuoto")

    size = int(testo.get("dimensione") or 58)
    size = max(18, min(220, size))
    font = _font(size, str(testo.get("font") or "brand_default"))
    riempimento = colore_rgba(testo.get("colore"), testo.get("opacita"))
    spaziatura = float(testo.get("spaziatura") or 0.0)  # px fra le lettere
    spaziatura = max(-6.0, min(30.0, spaziatura))
    posizione = str(testo.get("posizione") or "center").lower()
    align = _allineamento(posizione, testo.get("allineamento"))

    # larghezza utile: quella del riquadro sicuro
    margine = _margine_orizzontale(align)
    utile = larghezza - 2 * margine
    caratteri_riga = max(8, int(utile / max(1.0, size * 0.52)))
    righe = textwrap.wrap(contenuto, width=caratteri_riga)[:4] or [contenuto]

    tela = Image.new("RGBA", (larghezza, altezza), (0, 0, 0, 0))
    disegno = ImageDraw.Draw(tela)

    def _larghezza_riga(riga: str) -> float:
        box = disegno.textbbox((0, 0), riga, font=font)
        return (box[2] - box[0]) + spaziatura * max(0, len(riga) - 1)

    interlinea = int(size * 1.32)
    altezza_blocco = interlinea * len(righe)
    centro_y = int(altezza * POSIZIONI.get(posizione, 0.5))
    inizio_y = max(40, min(altezza - altezza_blocco - 40, centro_y - altezza_blocco // 2))

    for indice, riga in enumerate(righe):
        larghezza_riga = _larghezza_riga(riga)
        if align == "left":
            x = margine
        elif align == "right":
            x = larghezza - margine - larghezza_riga
        else:
            x = (larghezza - larghezza_riga) / 2
        y = inizio_y + indice * interlinea
        if spaziatura:
            for carattere in riga:
                disegno.text((x, y), carattere, font=font, fill=riempimento)
                x += disegno.textlength(carattere, font=font) + spaziatura
        else:
            disegno.text((x, y), riga, font=font, fill=riempimento)

    tela.save(out_png, "PNG")
    return out_png


def segmenti_testo(
    scene: list[Any],
    out_dir: Path,
    *,
    larghezza: int = WIDTH,
    altezza: int = HEIGHT,
    fps: int = 25,
) -> list[dict[str, Any]]:
    """Un segmento per ogni testo di ogni scena, con tempi **assoluti**."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    segmenti: list[dict[str, Any]] = []
    for scena in scene:
        testi = getattr(scena, "screen_texts", None) or []
        for indice, testo in enumerate(testi):
            if not isinstance(testo, dict) or not str(testo.get("testo") or "").strip():
                continue
            inizio = float(testo.get("inizio") or 0.0)
            fine = float(testo.get("fine") or scena.duration_sec)
            if fine <= inizio:
                continue
            assoluto_inizio = round(float(scena.start_sec) + inizio, 3)
            assoluto_fine = round(float(scena.start_sec) + fine, 3)
            png = out_dir / f"text_s{scena.scene_number}_{indice}.png"
            try:
                disegna_png(testo, png, larghezza=larghezza, altezza=altezza)
            except Exception:
                continue
            segmenti.append(
                {
                    "png": png,
                    "start_sec": assoluto_inizio,
                    "end_sec": assoluto_fine,
                    "durata_sec": round(assoluto_fine - assoluto_inizio, 3),
                    "animazione_ingresso": str(testo.get("animazione_ingresso") or "fade_in"),
                    "animazione_uscita": str(testo.get("animazione_uscita") or "fade_out"),
                    "posizione": str(testo.get("posizione") or "center"),
                    "testo": str(testo.get("testo")),
                    "scene_number": scena.scene_number,
                }
            )
    return segmenti


def filtri_overlay(segmento: dict[str, Any], indice_input: int, indice_segmento: int) -> dict[str, Any]:
    """Filtri FFmpeg per un testo: dissolvenza/slide come dichiarato nel JSON."""
    durata = max(0.2, float(segmento["durata_sec"]))
    ingresso = str(segmento.get("animazione_ingresso") or "fade_in").lower()
    uscita = str(segmento.get("animazione_uscita") or "fade_out").lower()
    parti = [f"[{indice_input}:v]format=rgba"]

    anima_in = ingresso not in ("nessuna", "fade_out", "")
    anima_out = uscita not in ("nessuna", "fade_in", "")
    dissolvenza_in = min(DISSOLVENZA, durata / 2) if anima_in else 0.0
    dissolvenza_out = min(DISSOLVENZA, durata / 2) if anima_out else 0.0
    if dissolvenza_in > 0:
        parti.append(f"fade=t=in:st=0:d={dissolvenza_in:.3f}:alpha=1")
    if dissolvenza_out > 0:
        parti.append(
            f"fade=t=out:st={max(0.0, durata - dissolvenza_out):.3f}:d={dissolvenza_out:.3f}:alpha=1"
        )
    parti.append(f"setpts=PTS+{float(segmento['start_sec']):.4f}/TB")
    sorgente = ",".join(parti) + f"[vtextsrc{indice_segmento}]"

    # slide_up/slide_down: il testo entra scivolando di 60 px e si ferma subito
    scostamento = 60 if ingresso == "slide_up" else (-60 if ingresso == "slide_down" else 0)
    y = "0"
    if scostamento:
        t0 = float(segmento["start_sec"])
        durata_slide = max(0.25, dissolvenza_in or DISSOLVENZA)
        y = f"{scostamento}*max(0\\,1-(t-{t0:.4f})/{durata_slide:.3f})"
    return {
        "sorgente": sorgente,
        "y": y,
        "etichetta": f"[vtextsrc{indice_segmento}]",
        "segmento": segmento,
    }
