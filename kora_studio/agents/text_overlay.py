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
from kora_studio.agents.text_contrast import OSSIDIANA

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


def _impaginazione(
    testo: dict[str, Any], larghezza: int, altezza: int
) -> dict[str, Any]:
    """Righe, font, posizione: la geometria del testo, senza disegnare effetti."""
    contenuto = str(testo.get("testo") or "").strip()
    if not contenuto:
        raise ValueError("testo vuoto")
    size = int(testo.get("dimensione") or 58)
    size = max(18, min(220, size))
    font = _font(size, str(testo.get("font") or "brand_default"))
    spaziatura = max(-6.0, min(30.0, float(testo.get("spaziatura") or 0.0)))
    posizione = str(testo.get("posizione") or "center").lower()
    align = _allineamento(posizione, testo.get("allineamento"))
    margine = _margine_orizzontale(align)
    utile = larghezza - 2 * margine
    caratteri_riga = max(8, int(utile / max(1.0, size * 0.52)))
    righe = textwrap.wrap(contenuto, width=caratteri_riga)[:4] or [contenuto]
    interlinea = int(size * 1.32)
    altezza_blocco = interlinea * len(righe)
    centro_y = int(altezza * POSIZIONI.get(posizione, 0.5))
    inizio_y = max(40, min(altezza - altezza_blocco - 40, centro_y - altezza_blocco // 2))
    return {
        "contenuto": contenuto,
        "size": size,
        "font": font,
        "spaziatura": spaziatura,
        "align": align,
        "margine": margine,
        "righe": righe,
        "interlinea": interlinea,
        "inizio_y": inizio_y,
    }


def _posizioni_righe(layout: dict[str, Any], larghezza: int, disegno: Any) -> list[tuple[str, float, int]]:
    """Per ogni riga: testo, coordinata x, coordinata y."""
    risultato = []
    for indice, riga in enumerate(layout["righe"]):
        box = disegno.textbbox((0, 0), riga, font=layout["font"])
        larghezza_riga = (box[2] - box[0]) + layout["spaziatura"] * max(0, len(riga) - 1)
        if layout["align"] == "left":
            x = layout["margine"]
        elif layout["align"] == "right":
            x = larghezza - layout["margine"] - larghezza_riga
        else:
            x = (larghezza - larghezza_riga) / 2
        risultato.append((riga, x, layout["inizio_y"] + indice * layout["interlinea"]))
    return risultato


def _disegna_righe(disegno: Any, righe: list[tuple[str, float, int]], font: Any, spaziatura: float, **extra: Any) -> None:
    for riga, x, y in righe:
        if spaziatura:
            cursore = x
            for carattere in riga:
                disegno.text((cursore, y), carattere, font=font, **extra)
                cursore += disegno.textlength(carattere, font=font) + spaziatura
        else:
            disegno.text((x, y), riga, font=font, **extra)


def _gradiente_locale(tela: Any, box: tuple[int, int, int, int], opacita: float, colore: tuple[int, int, int]) -> None:
    """Velo cinematografico localizzato: ellisse morbida, solo dietro al testo."""
    from PIL import Image, ImageDraw, ImageFilter

    x0, y0, x1, y1 = box
    alone = Image.new("RGBA", tela.size, (0, 0, 0, 0))
    disegno = ImageDraw.Draw(alone)
    centro_y = (y0 + y1) / 2
    raggio_y = max(40, (y1 - y0) * 1.6)
    raggio_x = max(60, (x1 - x0) * 0.95)
    disegno.ellipse(
        [
            ((x0 + x1) / 2) - raggio_x,
            centro_y - raggio_y,
            ((x0 + x1) / 2) + raggio_x,
            centro_y + raggio_y,
        ],
        fill=(*colore, int(round(max(0.0, min(1.0, opacita)) * 255))),
    )
    alone = alone.filter(ImageFilter.GaussianBlur(radius=60))
    tela.alpha_composite(alone)


def _velo_sfondo(tela: Any, box: tuple[int, int, int, int], opacita: float, raggio: int, margine: int) -> None:
    """Sfondo semitrasparente arrotondato, opzionale: mai un rettangolo nero pieno."""
    from PIL import ImageDraw

    x0, y0, x1, y1 = box
    disegno = ImageDraw.Draw(tela)
    disegno.rounded_rectangle(
        [x0 - margine, y0 - margine, x1 + margine, y1 + margine],
        radius=max(4, int(raggio)),
        fill=(12, 14, 13, int(round(max(0.0, min(1.0, opacita)) * 255))),
    )


def disegna_png(
    testo: dict[str, Any],
    out_png: Path,
    *,
    larghezza: int = WIDTH,
    altezza: int = HEIGHT,
    stile: Optional[dict[str, Any]] = None,
) -> Path:
    """Disegna UN testo su PNG trasparente, con lo stile di contrasto deciso prima."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)

    layout = _impaginazione(testo, larghezza, altezza)
    stile = dict(stile or {})
    opacita = float(stile.get("opacita", testo.get("opacita", 1.0)) or 1.0)
    colore = colore_rgba(stile.get("colore_hex") or testo.get("colore") or "ivory", opacita)

    tela = Image.new("RGBA", (larghezza, altezza), (0, 0, 0, 0))
    disegno = ImageDraw.Draw(tela)
    righe = _posizioni_righe(layout, larghezza, disegno)

    # ingombro reale del blocco (per gradiente e velo, prima di disegnare)
    if righe:
        primo = disegno.textbbox((0, 0), righe[0][0], font=layout["font"])
        ultimo = disegno.textbbox((0, 0), righe[-1][0], font=layout["font"])
        x_min = min(x for _, x, _ in righe)
        x_max = max(
            x + disegno.textbbox((0, 0), riga, font=layout["font"])[2] for riga, x, _ in righe
        )
        box = (
            int(max(0, x_min - 10)),
            int(max(0, righe[0][2] + primo[1] - 10)),
            int(min(larghezza, x_max + 10)),
            int(min(altezza, righe[-1][2] + ultimo[3] + 10)),
        )
    else:  # pragma: no cover - impaginazione garantisce almeno una riga
        box = (0, 0, larghezza, altezza)

    grado = stile.get("gradiente") or {}
    if grado.get("attivo"):
        _gradiente_locale(tela, box, float(grado.get("opacita") or 0.3), OSSIDIANA)

    velo = stile.get("sfondo") or {}
    if velo.get("attivo"):
        _velo_sfondo(
            tela,
            box,
            float(velo.get("opacita") or 0.32),
            int(velo.get("raggio") or 26),
            int(velo.get("margine") or 26),
        )

    ombra = stile.get("ombra") or {}
    if ombra.get("attiva"):
        alone = Image.new("RGBA", (larghezza, altezza), (0, 0, 0, 0))
        alone_draw = ImageDraw.Draw(alone)
        offset = int(ombra.get("offset") or 3)
        spostate = [(riga, x + offset, y + offset) for riga, x, y in righe]
        _disegna_righe(
            alone_draw,
            spostate,
            layout["font"],
            layout["spaziatura"],
            fill=(0, 0, 0, int(round(float(ombra.get("opacita") or 0.45) * 255))),
        )
        alone = alone.filter(ImageFilter.GaussianBlur(radius=float(ombra.get("raggio") or 7)))
        tela.alpha_composite(alone)

    contorno = stile.get("contorno") or {}
    extra: dict[str, Any] = {}
    if contorno.get("attivo"):
        extra["stroke_width"] = max(1, int(contorno.get("spessore") or 2))
        extra["stroke_fill"] = (
            12,
            14,
            13,
            int(round(float(contorno.get("opacita") or 0.35) * 255)),
        )
    _disegna_righe(disegno, righe, layout["font"], layout["spaziatura"], fill=colore, **extra)

    tela.save(out_png, "PNG")
    return out_png


def riquadro_png(percorso: Path, larghezza: int = WIDTH, altezza: int = HEIGHT) -> dict[str, int]:
    """Ingombro esatto della parte disegnata (le lettere), letto dal canale alfa."""
    from PIL import Image

    with Image.open(percorso) as immagine:
        alfa = immagine.convert("RGBA").split()[-1]
        box = alfa.getbbox() or (0, 0, larghezza, altezza)
    x0, y0, x1, y1 = box
    return {"x": x0, "y": y0, "larghezza": max(2, x1 - x0), "altezza": max(2, y1 - y0)}


def segmenti_testo(
    scene: list[Any],
    out_dir: Path,
    *,
    larghezza: int = WIDTH,
    altezza: int = HEIGHT,
    fps: int = 25,
    sorgenti: Optional[dict[int, Any]] = None,
    contrasto_auto: bool = True,
    rapporto_minimo: float = 4.5,
    campioni: int = 5,
) -> list[dict[str, Any]]:
    """Un segmento per ogni testo, con tempi assoluti **e** contrasto verificato."""
    from kora_studio.agents import text_contrast

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    sorgenti = sorgenti or {}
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

            # 1. ingombro reale delle lettere (senza effetti, colore neutro)
            try:
                base = out_dir / f".base_s{scena.scene_number}_{indice}.png"
                disegna_png(testo, base, larghezza=larghezza, altezza=altezza)
                box = riquadro_png(base, larghezza, altezza)
            except Exception:
                continue

            # 2. luminanza del fondo proprio sotto il testo, su più fotogrammi
            sorgente_info = sorgenti.get(scena.scene_number) or {}
            percorso = sorgente_info.get("percorso") if isinstance(sorgente_info, dict) else sorgente_info
            trim_in = float(getattr(scena, "trim_in_sec", 0) or 0.0)
            tempi = []
            for i in range(max(2, int(campioni))):
                frazione = i / max(1, int(campioni) - 1)
                relativo = inizio + (fine - inizio) * frazione
                tempi.append(round(trim_in + relativo, 3))
            analisi = text_contrast.analizza_sfondo(
                Path(percorso) if percorso else None,
                box=box,
                tempi=tempi,
                larghezza=larghezza,
                altezza=altezza,
                massimo_campioni=int(campioni),
            )

            # 3. stile: automatico salvo richiesta manuale esplicita
            richiesta = dict(testo.get("contrasto") or {})
            if "automatico" not in richiesta:
                richiesta["automatico"] = bool(contrasto_auto)
            stile = text_contrast.stile_automatico(
                richiesta, analisi, rapporto_minimo=float(richiesta.get("rapporto_minimo") or rapporto_minimo)
            )
            try:
                disegna_png(testo, png, larghezza=larghezza, altezza=altezza, stile=stile)
            except Exception:
                continue
            try:
                base.unlink(missing_ok=True)
            except OSError:
                pass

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
                    "contrasto": stile,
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
