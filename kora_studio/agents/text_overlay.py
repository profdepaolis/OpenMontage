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
from kora_studio.agents import typography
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


def _margine_orizzontale(align: str, larghezza: int = 1080) -> int:
    """Il margine laterale, **proporzionale** alla larghezza.

    3.7.5 — era 96 px fissi: a 1080 erano l'8,9% (giusto), a 540 erano il 17,8%,
    quindi l'anteprima mandava a capo il testo dove il video non lo mandava,
    e la stessa frase appariva su due righe in anteprima e su una nel MP4.
    """
    return max(24, int(round(float(larghezza) * 96 / 1080)))


#: i campi dello stile che decidono **dove e quanto grande** è il testo.
#: 3.7.4 — recuperati da hotfix.2 i campi che mancavano: `x` (spostamento
#: orizzontale), `y_scostamento` (il nome che scrive il pannello), `rotazione`,
#: `opacita`. Senza di loro il pannello salvava valori che nessuno leggeva.
GEOMETRIA: tuple[str, ...] = (
    "posizione", "allineamento", "dimensione", "famiglia", "font", "spaziatura",
    "interlinea", "larghezza_massima", "peso", "gestione_righe", "x", "y",
    "y_scostamento", "rotazione", "opacita",
)


def _con_geometria(testo: dict[str, Any], stile: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Il testo con la geometria dello stile risolto.

    3.7.3 (C1) — prima il disegnatore impaginava sul **solo record** del testo:
    il pannello salvava `posizione`/`dimensione` in `preferences.tipografia`, ma
    `top`, `center` e `bottom` producevano lo stesso fotogramma (y=944, h=44).
    Lo stile risolto ha già la precedenza giusta (ruolo → JSON → progetto →
    scena → elemento), quindi è lui a decidere la geometria.
    """
    if not isinstance(stile, dict) or not stile:
        return testo
    geometria = {
        chiave: stile[chiave]
        for chiave in GEOMETRIA
        if stile.get(chiave) not in (None, "")
    }
    effettivo = {**testo, **geometria}
    # nomi alternativi: `famiglia`/`font` sono lo stesso campo
    if stile.get("famiglia") and not stile.get("font"):
        effettivo["font"] = stile["famiglia"]
    # il motore disegna con `y`; il pannello scrive `y_scostamento`
    if effettivo.get("y") in (None, "", 0, 0.0) and effettivo.get("y_scostamento") not in (None, ""):
        effettivo["y"] = effettivo["y_scostamento"]
    if stile.get("y_scostamento") not in (None, "") and stile.get("y") in (None, ""):
        effettivo["y"] = stile["y_scostamento"]
    return effettivo


def _impaginazione(
    testo: dict[str, Any], larghezza: int, altezza: int
) -> dict[str, Any]:
    """Righe, font, posizione: la geometria del testo, senza disegnare effetti.

    3.7.2 — larghezza massima, interlinea, spaziatura, gestione delle righe e
    scostamento verticale vengono dallo stile risolto (`typography.risolvi`), non
    da costanti sparse nel disegnatore.
    """
    contenuto = str(testo.get("testo") or "").strip()
    if not contenuto:
        raise ValueError("testo vuoto")
    size = int(float(testo.get("dimensione") or 58))
    size = max(18, min(170, size))
    famiglia = str(testo.get("famiglia") or testo.get("font") or "brand_default")
    font = _font(size, famiglia)
    spaziatura = max(-4.0, min(24.0, float(testo.get("spaziatura") or 0.0)))
    interlinea_fattore = max(0.9, min(2.4, float(testo.get("interlinea") or 1.28)))
    posizione = str(testo.get("posizione") or "center").lower()
    align = _allineamento(posizione, testo.get("allineamento"))
    margine = _margine_orizzontale(align, larghezza)

    larghezza_massima = max(0.30, min(1.0, float(testo.get("larghezza_massima") or 0.86)))
    utile = min(larghezza - 2 * margine, int(larghezza * larghezza_massima))

    # sintesi del grassetto: i due TTF di marca hanno un solo peso, quindi un
    # «700» si ottiene con un contorno sottile, dichiarato in `peso_sintetico`
    peso = int(float(testo.get("peso") or 400))
    peso_sintetico = 1 if peso >= 600 else 0

    gestione = str(testo.get("gestione_righe") or "automatica").lower()
    from PIL import Image, ImageDraw

    misuratore = ImageDraw.Draw(Image.new("RGBA", (8, 8)))

    def _larghezza(riga: str) -> float:
        return misuratore.textlength(riga, font=font) + spaziatura * max(0, len(riga) - 1)

    if gestione == "manuale":
        righe = [r for r in contenuto.split("\n") if r.strip()] or [contenuto]
    else:
        righe: list[str] = []
        for paragrafo in contenuto.split("\n"):
            corrente = ""
            for parola in paragrafo.split():
                prova = f"{corrente} {parola}".strip()
                if corrente and _larghezza(prova) > utile:
                    righe.append(corrente)
                    corrente = parola
                else:
                    corrente = prova
            if corrente:
                righe.append(corrente)
    righe = righe[:4] or [contenuto]

    interlinea = int(round(size * interlinea_fattore))
    altezza_blocco = interlinea * len(righe)
    centro_y = int(altezza * POSIZIONI.get(posizione, 0.5))
    scostamento = float(testo.get("y") or 0.0)
    # 3.7.4 — lo spostamento orizzontale del pannello (prima veniva scartato)
    scostamento_x = float(testo.get("x") or 0.0)
    inizio_y = int(centro_y - altezza_blocco / 2 + scostamento)
    # 3.7.2 — la «posizione» non può portare il testo fuori dalla safe area: il
    # QA sul video finale trovava testi tagliati in basso di 48 px (1611 > 1600).
    # I margini sono quelli di `typography` (stessa fonte del pannello).
    margini = typography.safe_area(larghezza, altezza)
    limite_alto = margini["alto"]
    limite_basso = altezza - margini["basso"] - altezza_blocco
    if limite_basso < limite_alto:  # testo più alto dello spazio utile
        limite_basso = limite_alto
    inizio_y = max(limite_alto, min(limite_basso, inizio_y))
    return {
        "contenuto": contenuto,
        "size": size,
        "font": font,
        "famiglia": famiglia,
        "spaziatura": spaziatura,
        "align": align,
        "margine": margine,
        "righe": righe,
        "interlinea": interlinea,
        "inizio_y": inizio_y,
        "scostamento_x": scostamento_x,
        "peso_sintetico": peso_sintetico,
        "larghezza_utile": utile,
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
        # posizione X personalizzata: si somma all'ancoraggio e resta nella tela
        x = x + float(layout.get("scostamento_x") or 0.0)
        x = max(0.0, min(float(larghezza) - larghezza_riga, x))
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


def _colore_rinforzo(valore: Any) -> Optional[tuple[int, int, int]]:
    """Colore di un rinforzo (contorno, ombra) da HEX o da nome della palette.

    3.7.4 — recuperato da hotfix.2: il contorno aveva il colore cablato e il campo
    «colore» del pannello non arrivava ai pixel.
    """
    if valore in (None, "", "auto"):
        return None
    if isinstance(valore, (list, tuple)) and len(valore) >= 3:
        return tuple(int(c) for c in valore[:3])  # type: ignore[return-value]
    testo = str(valore).strip().lstrip("#")
    if len(testo) == 3:
        testo = "".join(c * 2 for c in testo)
    if len(testo) == 6:
        try:
            return (int(testo[0:2], 16), int(testo[2:4], 16), int(testo[4:6], 16))
        except ValueError:
            return None
    return None


def _rinforzo_attivo(rinforzo: Any) -> bool:
    """Un rinforzo è attivo se lo dichiara con uno qualunque dei suoi due nomi.

    3.7.4 — il decisore scrive `attivo`/`consentito`, il pannello `attiva`/
    `consentita`: leggere un solo nome significava ignorare l'altro (l'ombra
    compariva, il gradiente no).
    """
    if not isinstance(rinforzo, dict):
        return False
    for chiave in ("attivo", "attiva", "consentito", "consentita"):
        if chiave in rinforzo and rinforzo.get(chiave) is not None:
            return bool(rinforzo.get(chiave))
    return False


def _gradiente_locale(tela: Any, box: tuple[int, int, int, int], opacita: float, colore: tuple[int, int, int]) -> None:
    """Velo cinematografico localizzato: sfumatura **verticale** dietro al testo.

    3.7.2 — una rampa verticale a tutta larghezza, non un'ellisse: l'ellisse
    lasciava vedere i bordi del rettangolo quando il testo era largo quasi quanto
    il fotogramma, e sembrava una banda disegnata invece di una luce attenuata.
    """
    import numpy as np
    from PIL import Image, ImageFilter

    x0, y0, x1, y1 = box
    altezza_immagine, larghezza_immagine = tela.size[1], tela.size[0]
    # Plateau, non campana: dentro l'area delle lettere il velo ha **esattamente**
    # l'opacità dichiarata, e sfuma solo fuori. Con la rampa a campana il velo
    # era più debole ai bordi del riquadro (0,17 invece di 0,25) e il video
    # misurava meno del numero dichiarato: 3,8:1 dove il motore prometteva 6,1.
    opacita = float(max(0.0, min(1.0, opacita)))
    piuma = max(40, int((y1 - y0) * 0.45))
    alto = max(0, int(y0) - piuma)
    basso = min(altezza_immagine, int(y1) + piuma)
    if basso <= alto:
        return
    righe = np.arange(alto, basso, dtype=np.float32)
    # dentro il riquadro → 1, sulle piume → rampa morbida
    rampa = np.ones_like(righe)
    sopra = righe < y0
    sotto = righe > y1
    if piuma > 0:
        rampa[sopra] = np.clip((righe[sopra] - alto) / piuma, 0.0, 1.0)
        rampa[sotto] = np.clip((basso - 1 - righe[sotto]) / piuma, 0.0, 1.0)
    rampa = np.clip(rampa, 0.0, 1.0) ** 1.2
    alfa = (rampa * opacita * 255.0).astype(np.uint8)
    strato = np.zeros((basso - alto, larghezza_immagine, 4), dtype=np.uint8)
    strato[:, :, 0] = colore[0]
    strato[:, :, 1] = colore[1]
    strato[:, :, 2] = colore[2]
    strato[:, :, 3] = alfa[:, None]
    velo = Image.fromarray(strato, "RGBA")
    alone = Image.new("RGBA", tela.size, (0, 0, 0, 0))
    alone.paste(velo, (0, alto))
    tela.alpha_composite(alone)


def _valore_rinforzo(valore: Any, predefinito: float) -> float:
    """3.7.4.2 — `0` è un valore, non un'assenza.

    Con `float(x or default)` un margine di 0 px tornava a 26 e un'ombra senza
    distanza tornava a 3: il pannello mostrava un numero che il disegno non
    rispettava.
    """
    if valore is None or valore == "":
        return float(predefinito)
    try:
        return float(valore)
    except (TypeError, ValueError):
        return float(predefinito)


def _velo_sfondo(
    tela: Any,
    box: tuple[int, int, int, int],
    opacita: float,
    raggio: int,
    margine: int,
    colore: tuple[int, int, int] = OSSIDIANA,
    margine_verticale: Optional[int] = None,
) -> None:
    """Sfondo semitrasparente arrotondato, opzionale: mai un rettangolo nero pieno.

    3.7.4.2 — colore e margini sono quelli scelti nel pannello: prima il velo
    aveva il colore cablato e un solo margine, e i controlli «colore» e «margini»
    dello Studio non arrivavano ai pixel.
    """
    from PIL import ImageDraw

    x0, y0, x1, y1 = box
    verticale = int(margine if margine_verticale is None else margine_verticale)
    disegno = ImageDraw.Draw(tela)
    disegno.rounded_rectangle(
        [x0 - margine, y0 - verticale, x1 + margine, y1 + verticale],
        radius=max(4, int(raggio)),
        fill=(
            int(colore[0]),
            int(colore[1]),
            int(colore[2]),
            int(round(max(0.0, min(1.0, opacita)) * 255)),
        ),
    )


def _richiesta_contrasto(
    testo: dict[str, Any], stile: dict[str, Any], *, automatico: bool, minimo: float
) -> dict[str, Any]:
    """Unisce la richiesta dell'elemento con quella dello stile risolto.

    3.7.3 (C7) — prima vinceva il **record importato dal JSON**: un testo con
    `contrasto.automatico: true` (o un colore del JSON) scavalcava la scelta
    manuale fatta nel pannello, e il video usciva avorio dove l'anteprima era
    rossa. La modifica dell'utente deve prevalere sulla sorgente iniziale.
    """
    richiesta: dict[str, Any] = {}
    for chiave, valore in (stile.get("contrasto") or {}).items():
        if valore is not None:
            richiesta[chiave] = valore
    for chiave, valore in (testo.get("contrasto") or {}).items():
        if chiave not in richiesta and valore is not None:
            richiesta[chiave] = valore
    richiesta.setdefault("automatico", bool(automatico))
    richiesta.setdefault("rapporto_minimo", float(minimo))
    # 3.7.5.1 — se le correzioni automatiche sono negate, il motore misura il
    # contrasto del colore dichiarato e non ne sceglie un altro al posto
    # dell'utente. Il colore del blocco `contrasto` (se c'è) vince; altrimenti si
    # usa quello che il disegno avrebbe comunque applicato, così il colore non
    # cambia senza che nessuno l'abbia deciso.
    if str(richiesta.get("autorizzazione") or "") == "negata" and not (
        richiesta.get("colore") or richiesta.get("colore_hex")
    ):
        dichiarato = stile.get("colore_hex") or stile.get("colore")
        if dichiarato:
            richiesta["colore_hex"] = dichiarato
    return richiesta


def _aree_alternative(stile: dict[str, Any]) -> list[tuple[str, str, float]]:
    """Aree candidate per il riposizionamento: le ancore verticali non occupate."""
    posizione = str(stile.get("posizione") or "center").lower()
    if posizione.startswith("top"):
        return [("centro", "center", 0.0), ("basso", "bottom", 0.0)]
    if posizione.startswith("bottom"):
        return [("centro", "center", 0.0), ("alto", "top", 0.0)]
    return [("alto", "top", 0.0), ("basso", "bottom", 0.0)]


def disegna_png(
    testo: dict[str, Any],
    out_png: Path,
    *,
    larghezza: int = WIDTH,
    altezza: int = HEIGHT,
    stile: Optional[dict[str, Any]] = None,
    maschera: bool = False,
) -> Path:
    """Disegna UN testo su PNG trasparente, con lo stile di contrasto deciso prima.

    Con `maschera=True` si disegnano **solo le lettere**, in bianco pieno e senza
    ombra, gradiente o velo: è la sagoma che serve a misurare il fondo e a
    verificare il contrasto sul video finale, non un effetto da mostrare.
    """
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)

    stile = dict(stile or {})
    # 3.7.3 (C1) — la geometria viene dallo stile risolto, non dal record grezzo
    layout = _impaginazione(_con_geometria(testo, stile), larghezza, altezza)
    if maschera:
        tela = Image.new("RGBA", (larghezza, altezza), (0, 0, 0, 0))
        disegno = ImageDraw.Draw(tela)
        righe = _posizioni_righe(layout, larghezza, disegno)
        _disegna_righe(disegno, righe, layout["font"], layout["spaziatura"], fill=(255, 255, 255, 255))
        tela.save(out_png, "PNG")
        return out_png
    opacita = float(stile.get("opacita", testo.get("opacita", 1.0)) or 1.0)
    # Ordine di precedenza: lo stile risolto (che è già stato deciso, anche per
    # il contrasto) vince sul testo grezzo. Prima `colore_hex` passava davanti a
    # `colore`: il colore scelto da `decide` veniva ignorato e il testo restava
    # avorio anche su fondo chiaro. Il difetto si vedeva solo misura di fuori.
    colore = colore_rgba(
        stile.get("colore") or stile.get("colore_hex") or testo.get("colore") or "ivory", opacita
    )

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
    if _rinforzo_attivo(grado):
        _gradiente_locale(
            tela,
            box,
            _valore_rinforzo(grado.get("opacita"), 0.3),
            _colore_rinforzo(grado.get("colore")) or OSSIDIANA,
        )

    velo = stile.get("sfondo") or {}
    if _rinforzo_attivo(velo):
        # 3.7.4.2 — colore e margini dal pannello, non più cablati
        _velo_sfondo(
            tela,
            box,
            _valore_rinforzo(velo.get("opacita"), 0.32),
            int(_valore_rinforzo(velo.get("raggio"), 26)),
            int(_valore_rinforzo(velo.get("margine"), 26)),
            _colore_rinforzo(velo.get("colore")) or OSSIDIANA,
            int(_valore_rinforzo(velo["margine_verticale"], 26))
            if velo.get("margine_verticale") is not None
            else None,
        )

    ombra = stile.get("ombra") or {}
    if _rinforzo_attivo(ombra):
        alone = Image.new("RGBA", (larghezza, altezza), (0, 0, 0, 0))
        alone_draw = ImageDraw.Draw(alone)
        offset = int(_valore_rinforzo(ombra.get("offset"), 3))
        spostate = [(riga, x + offset, y + offset) for riga, x, y in righe]
        ombra_rgb = _colore_rinforzo(ombra.get("colore")) or (0, 0, 0)
        _disegna_righe(
            alone_draw,
            spostate,
            layout["font"],
            layout["spaziatura"],
            fill=(
                ombra_rgb[0],
                ombra_rgb[1],
                ombra_rgb[2],
                int(round(float(ombra.get("opacita") or 0.45) * 255)),
            ),
        )
        alone = alone.filter(ImageFilter.GaussianBlur(radius=_valore_rinforzo(ombra.get("raggio"), 7)))
        tela.alpha_composite(alone)

    contorno = stile.get("contorno") or {}
    extra: dict[str, Any] = {}
    if _rinforzo_attivo(contorno):
        extra["stroke_width"] = max(1, int(contorno.get("spessore") or 2))
        # 3.7.4 — il contorno ha un colore suo: prima era sempre ossidiana
        contorno_rgb = _colore_rinforzo(contorno.get("colore")) or (12, 14, 13)
        extra["stroke_fill"] = (
            contorno_rgb[0],
            contorno_rgb[1],
            contorno_rgb[2],
            int(round(float(contorno.get("opacita") or 0.35) * 255)),
        )
    if layout.get("peso_sintetico"):
        extra.setdefault("stroke_width", int(layout["peso_sintetico"]))
        extra.setdefault("stroke_fill", colore)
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


_DURATE_CLIP: dict[str, Optional[float]] = {}


def _durata_sorgente(percorso: Optional[Path]) -> Optional[float]:
    """Durata della clip, letta una volta sola. `None` per le foto."""
    if not percorso or not percorso.is_file():
        return None
    if percorso.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".heic", ".tif", ".tiff"):
        return None
    chiave = str(percorso)
    if chiave in _DURATE_CLIP:
        return _DURATE_CLIP[chiave]
    durata: Optional[float] = None
    try:
        from kora_studio.media_tools import probe_media

        dati = probe_media(percorso) or {}
        valore = dati.get("duration_sec") or dati.get("duration")
        durata = float(valore) if valore else None
    except Exception:
        durata = None
    if durata is None:
        import subprocess

        from kora_studio.media_tools import find_ffmpeg

        ffmpeg = find_ffmpeg()
        if ffmpeg:
            ffprobe = str(Path(ffmpeg).with_name("ffprobe"))
            try:
                esito = subprocess.run(
                    [ffprobe if Path(ffprobe).is_file() else "ffprobe", "-v", "error",
                     "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(percorso)],
                    capture_output=True, text=True, timeout=30,
                )
                if esito.returncode == 0 and esito.stdout.strip():
                    durata = float(esito.stdout.strip())
            except (OSError, subprocess.SubprocessError, ValueError):
                durata = None
    _DURATE_CLIP[chiave] = durata
    return durata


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
    tipografia: Optional[dict[str, Any]] = None,
) -> list[dict[str, Any]]:
    """Un segmento per ogni testo: stile risolto, contrasto misurato, PNG pronto.

    Lo stile viene da `typography.risolvi` (ruolo → JSON → progetto → scena →
    elemento), quindi il pannello e il render non possono divergere. Il contrasto
    si misura sulle **lettere** e nel **punto peggiore** della durata del testo.
    """
    from kora_studio.agents import text_contrast, typography

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    sorgenti = sorgenti or {}
    segmenti: list[dict[str, Any]] = []

    for scena in scene:
        testi = getattr(scena, "screen_texts", None) or []
        for indice, testo in enumerate(testi):
            if not isinstance(testo, dict) or not str(testo.get("testo") or "").strip():
                continue
            risolto = typography.risolvi(
                tipografia,
                scena=int(getattr(scena, "scene_number", 0)),
                indice=indice,
                testo=testo,
                uid=getattr(scena, "scene_uid", None) or None,
            )
            if not risolto["disegnabile"]:
                continue
            stile = risolto["stile"]

            # nell'outro il logo occupa la fascia centrale: un testo «center»
            # finirebbe **sopra** il logo. Si sposta sotto, e lo si dichiara.
            spostato_per_logo = False
            if getattr(scena, "is_outro", False) and str(stile.get("posizione")) in (
                "center", "top", "top_left", "top_right",
            ):
                stile = {**stile, "posizione": "bottom"}
                risolto["provenienza"]["posizione"] = "regola_outro"
                spostato_per_logo = True

            inizio = float(testo.get("inizio") or 0.0)
            fine = float(testo.get("fine") or scena.duration_sec)
            if fine <= inizio:
                continue
            assoluto_inizio = round(float(scena.start_sec) + inizio, 3)
            assoluto_fine = round(float(scena.start_sec) + fine, 3)
            png = out_dir / f"text_s{scena.scene_number}_{indice}.png"
            maschera = out_dir / f"mask_s{scena.scene_number}_{indice}.png"

            try:
                disegna_png(testo, maschera, larghezza=larghezza, altezza=altezza, stile=stile, maschera=True)
                box = riquadro_png(maschera, larghezza, altezza)
            except Exception:
                continue

            sorgente_info = sorgenti.get(scena.scene_number) or {}
            percorso = sorgente_info.get("percorso") if isinstance(sorgente_info, dict) else sorgente_info
            trim_in = float(getattr(scena, "trim_in_sec", 0) or 0.0)
            durata_clip = _durata_sorgente(Path(percorso) if percorso else None)
            tempi = []
            for i in range(max(2, int(campioni))):
                frazione = i / max(1, int(campioni) - 1)
                istante = trim_in + inizio + (fine - inizio) * frazione
                # 3.7.2 — un trim oltre la fine della clip (4–8 s su una clip di
                # 5,26 s) faceva campionare istanti inesistenti: FFmpeg non
                # restituiva nulla e la misura ripiegava sul fotogramma 0,
                # cioè su **un altro momento del video**. Il contrasto veniva
                # dichiarato su un'immagine che non esisteva nel reel.
                if durata_clip:
                    istante = min(istante, max(0.0, durata_clip - 0.05))
                tempi.append(round(istante, 3))

            misura = text_contrast.misura_lettere(
                Path(percorso) if percorso else None,
                box=box,
                maschera=maschera,
                tempi=tempi,
                larghezza=larghezza,
                altezza=altezza,
                massimo_campioni=int(campioni),
            )

            richiesta = _richiesta_contrasto(testo, stile, automatico=contrasto_auto, minimo=rapporto_minimo)
            # la scelta si fa con un margine: la compressione H.264 sposta la
            # misura di qualche centesimo, e un testo scelto a 4,55 sul fotogramma
            # pulito può scendere sotto 4,5 nel video esportato
            dichiarato = float(richiesta.get("rapporto_minimo") or rapporto_minimo)
            minimo_effettivo = text_contrast.rapporto_effettivo(dichiarato)
            richiesta["rapporto_minimo"] = minimo_effettivo
            decisione = text_contrast.decide(richiesta, misura, rapporto_minimo=minimo_effettivo)

            # riposizionamento misurato: si prova un'area vicina e la si misura.
            # 3.7.4.2 — con il colore manuale e le correzioni automatiche spente
            # il testo non si sposta: la posizione è una scelta dell'utente.
            correzioni_spente = bool(decisione.get("manuale")) and not bool(
                decisione.get("correzioni_automatiche")
            )
            if (
                decisione.get("sotto_soglia")
                and richiesta.get("consenti_riposizionamento", True)
                and not correzioni_spente
                and percorso
            ):
                misurate: list[dict[str, Any]] = []
                for etichetta, posizione, scostamento in _aree_alternative(stile):
                    stile_alt = {**stile, "posizione": posizione, "y": scostamento}
                    maschera_alt = out_dir / f".mask_alt_s{scena.scene_number}_{indice}.png"
                    try:
                        disegna_png(testo, maschera_alt, larghezza=larghezza, altezza=altezza,
                                    stile=stile_alt, maschera=True)
                        box_alt = riquadro_png(maschera_alt, larghezza, altezza)
                    except Exception:
                        continue
                    misura_alt = text_contrast.misura_lettere(
                        Path(percorso), box=box_alt, maschera=maschera_alt,
                        tempi=tempi[:3], larghezza=larghezza, altezza=altezza, massimo_campioni=3,
                    )
                    misurate.append({
                        "etichetta": etichetta,
                        "posizione": posizione,
                        "y": scostamento,
                        "box": box_alt,
                        "distribuzione": misura_alt.get("distribuzione"),
                    })
                    maschera_alt.unlink(missing_ok=True)
                if misurate:
                    decisione = text_contrast.decide(
                        richiesta, misura, rapporto_minimo=minimo_effettivo, posizioni_alternative=misurate
                    )
                    scelta = decisione.get("posizione_scelta") or {}
                    if scelta.get("posizione"):
                        stile = {**stile, "posizione": scelta["posizione"], "y": float(scelta.get("y") or 0.0)}
                        if isinstance(scelta.get("box"), dict):
                            box = dict(scelta["box"])

            stile_finale = {
                **stile,
                "colore": decisione["colore_hex"],
                "colore_hex": decisione["colore_hex"],
            }
            for chiave in ("ombra", "contorno", "gradiente", "sfondo"):
                stile_finale[chiave] = decisione[chiave]
            # la maschera si ridisegna con lo stile definitivo: se il testo è stato
            # spostato, quella vecchia indicherebbe un punto che non c'è più
            try:
                disegna_png(testo, maschera, larghezza=larghezza, altezza=altezza, stile=stile_finale, maschera=True)
                box = riquadro_png(maschera, larghezza, altezza)
                disegna_png(testo, png, larghezza=larghezza, altezza=altezza, stile=stile_finale)
            except Exception:
                continue

            safe = typography.verifica_safe_area(box, larghezza=larghezza, altezza=altezza)
            segmenti.append(
                {
                    "png": png,
                    "maschera": maschera,
                    "start_sec": assoluto_inizio,
                    "end_sec": assoluto_fine,
                    "durata_sec": round(assoluto_fine - assoluto_inizio, 3),
                    "animazione_ingresso": str(stile.get("animazione_ingresso") or "fade_in"),
                    "animazione_uscita": str(stile.get("animazione_uscita") or "fade_out"),
                    "durata_animazione": float(stile.get("durata_animazione") or DISSOLVENZA),
                    "posizione": str(stile.get("posizione") or "center"),
                    "testo": str(testo.get("testo")),
                    "testo_normalizzato": text_contrast.normalizza_testo(str(testo.get("testo"))),
                    "ruolo": risolto["ruolo"],
                    # 3.7.4.3 — la chiave con cui questo testo è stato risolto
                    # (`uid:…` o numero): senza, il manifest non diceva a quale
                    # override di scena corrispondeva il fotogramma.
                    "chiave_scena": risolto.get("chiave_scena"),
                    "scene_number": scena.scene_number,
                    "box": box,
                    "safe_area": safe,
                    "stile": stile_finale,
                    "provenienza": risolto["provenienza"],
                    "spostato_per_logo": spostato_per_logo,
                    "contrasto": {**decisione, "rapporto_minimo_dichiarato": dichiarato},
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
