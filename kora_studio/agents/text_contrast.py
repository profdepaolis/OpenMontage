"""3.7.1 — leggibilità dei testi: contrasto adattivo misurato, non deciso a occhio.

Il problema reale del Teaser 01 approvato: testi bianchi su vele e riflessi
d'acqua. Un bianco su un bianco non si legge, per quanto sia elegante.

Come funziona (e cosa **non** fa):

1. si disegna il testo una prima volta su PNG trasparente per conoscere
   l'ingombro **esatto** delle lettere (non un rettangolo ipotetico);
2. si campionano N fotogrammi della sorgente sottostante nella durata del testo
   e si misura la luminanza **solo dentro quell'area** (non la media
   dell'intera immagine: il cielo chiaro in alto non deve decidere il colore
   di una scritta che sta in basso);
3. si scelgono colore e rinforzi con una scala di interventi discreti:
   colore adattivo → ombra morbida → gradiente cinematografico localizzato →
   velo semitrasparente (sempre opzionale, sempre dichiarato);
4. si calcola il rapporto di contrasto WCAG **sul fondo effettivo**, cioè
   tenendo conto del gradiente/velo: se resta sotto 4,5:1 lo si dichiara e il
   controllo qualità lo segnala. Nessun PASS inventato.

Il colore viene scelto **una volta per elemento testuale**: nessun cambio di
colore a metà frase (sarebbe un difetto, non una feature).
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, Iterable, Optional

#: palette KORA (le stesse tinte del Brand Profile)
AVORIO = (247, 243, 234)  # Warm Ivory #F7F3EA
BLU_KORA = (34, 76, 102)  # Adriatic Blue #224C66
OSSIDIANA = (18, 17, 15)  # Obsidian #12110F
ORO = (154, 128, 82)  # KORA Gold #9A8052

PALETTE_CONTRASTO: dict[str, tuple[int, int, int]] = {
    "ivory": AVORIO,
    "avorio": AVORIO,
    "bianco": (255, 255, 255),
    "white": (255, 255, 255),
    "blu": BLU_KORA,
    "blu_kora": BLU_KORA,
    "adriatico": BLU_KORA,
    "deep": OSSIDIANA,
    "ossidiana": OSSIDIANA,
    "nero": OSSIDIANA,
    "black": OSSIDIANA,
    "oro": ORO,
    "gold": ORO,
}

#: soglia di riferimento per i testi ordinari (WCAG AA)
RAPPORTO_MINIMO = 4.5

#: quanti fotogrammi campionare per ogni testo
CAMPIONI_DEFAULT = 5

#: scala di interventi: dal più discreto al più invasivo
INTERVENTI = ("nessuno", "ombra", "gradiente", "velo")

#: valori predefiniti dei rinforzi (eleganti, mai aggressivi)
OMBRA_DEFAULT = {"attiva": True, "consentita": True, "opacita": 0.45, "raggio": 7, "offset": 3}
CONTORNO_DEFAULT = {"attivo": False, "spessore": 2, "opacita": 0.35}
#: il gradiente è spento di default: si accende solo se serve davvero
GRADIENTE_DEFAULT = {"attivo": False, "consentito": True, "opacita": 0.28, "feather": 70}
#: il velo è l'ultima risorsa: un rettangolo nero non è mai la prima scelta
SFONDO_DEFAULT = {"attivo": False, "consentito": True, "opacita": 0.32, "raggio": 26, "margine": 26}


# --------------------------------------------------------------------------- #
# misura
# --------------------------------------------------------------------------- #
def _canale_lineare(valore: float) -> float:
    """sRGB 0-255 → luminanza relativa lineare (definizione WCAG)."""
    c = max(0.0, min(255.0, float(valore))) / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminanza_relativa(colore: Iterable[float]) -> float:
    r, g, b = tuple(float(c) for c in list(colore)[:3])
    return 0.2126 * _canale_lineare(r) + 0.7152 * _canale_lineare(g) + 0.0722 * _canale_lineare(b)


def rapporto_contrasto(a: float, b: float) -> float:
    """Rapporto WCAG fra due luminanze (1:1 … 21:1)."""
    chiaro, scuro = max(a, b), min(a, b)
    return round((chiaro + 0.05) / (scuro + 0.05), 2)


def _composita(sfondo: tuple[int, int, int], velo: tuple[int, int, int], alfa: float) -> tuple[int, int, int]:
    """Fondo effettivo quando sopra c'è un velo/gradiente a opacità `alfa`."""
    a = max(0.0, min(1.0, float(alfa)))
    return tuple(int(round(sfondo[i] * (1 - a) + velo[i] * a)) for i in range(3))


def _luminanza_grigio(dati: bytes) -> tuple[float, float, float, float]:
    """Media, mediana, 95° percentile e massimo della luminanza relativa di un frame."""
    if not dati:
        return 0.0, 0.0, 0.0, 0.0
    import numpy as np

    campioni = np.frombuffer(dati, dtype=np.uint8).astype(np.float32) / 255.0
    lineare = np.where(campioni <= 0.04045, campioni / 12.92, ((campioni + 0.055) / 1.055) ** 2.4)
    return (
        round(float(lineare.mean()), 4),
        round(float(np.median(lineare)), 4),
        round(float(np.percentile(lineare, 95)), 4),
        round(float(lineare.max()), 4),
    )


def _ritaglia_box(box: dict[str, Any], larghezza: int, altezza: int) -> tuple[int, int, int, int]:
    """Box di misura: anche i numeri dispari devono restare dentro il fotogramma."""
    x = max(0, int(box.get("x") or 0))
    y = max(0, int(box.get("y") or 0))
    w = max(2, int(box.get("larghezza") or larghezza - x))
    h = max(2, int(box.get("altezza") or altezza - y))
    w = min(w, larghezza - x)
    h = min(h, altezza - y)
    return x, y, w - (w % 2), h - (h % 2)


def _fotogramma_grigio(
    sorgente: Path,
    quando_sec: float,
    box: tuple[int, int, int, int],
    ffmpeg: Optional[str],
    larghezza: int = 1080,
    altezza: int = 1920,
) -> Optional[bytes]:
    """Un fotogramma della sorgente, ritagliato sull'area del testo, in scala di grigi."""
    from kora_studio.media_tools import find_ffmpeg

    eseguibile = ffmpeg or find_ffmpeg()
    if not eseguibile:
        return None
    x, y, w, h = box
    comando = [
        eseguibile,
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{max(0.0, float(quando_sec)):.3f}",
        "-i",
        str(sorgente),
        "-frames:v",
        "1",
        "-vf",
        # le coordinate sono quelle del fotogramma finale: prima si porta la
        # sorgente alla stessa geometria del render, poi si ritaglia l'area del testo
        f"scale={larghezza}:{altezza}:force_original_aspect_ratio=increase,"
        f"crop={larghezza}:{altezza},crop={w}:{h}:{x}:{y},scale=64:-2,format=gray",
        "-f",
        "rawvideo",
        "-",
    ]
    try:
        esito = subprocess.run(comando, capture_output=True, timeout=45)
    except (OSError, subprocess.SubprocessError):
        return None
    return esito.stdout or None


def _luminanze_immagine(percorso: Path, box: tuple[int, int, int, int]) -> list[tuple[float, float, float, float]]:
    try:
        from PIL import Image
    except Exception:  # pragma: no cover - PIL fa parte delle dipendenze
        return []
    try:
        with Image.open(percorso) as immagine:
            rgb = immagine.convert("RGB")
            x, y, w, h = box
            ritaglio = rgb.crop((x, y, x + w, y + h)).resize((64, 32))
            grigio = ritaglio.convert("L").tobytes()
    except Exception:
        return []
    return [_luminanza_grigio(grigio)]


def analizza_sfondo(
    sorgente: Optional[Path],
    *,
    box: dict[str, Any],
    tempi: list[float],
    larghezza: int = 1080,
    altezza: int = 1920,
    massimo_campioni: int = CAMPIONI_DEFAULT,
    ffmpeg: Optional[str] = None,
) -> dict[str, Any]:
    """Luminanza dell'area occupata dal testo, su più fotogrammi della sua durata."""
    vuoto = {
        "campionamenti": 0,
        "luminanza_media": None,
        "luminanza_p95": None,
        "luminanza_max": None,
        "stabile": None,
        "metodo": "non_disponibile",
        "sorgente": str(sorgente) if sorgente else "",
        "box": dict(box),
    }
    if not sorgente:
        return vuoto
    percorso = Path(sorgente)
    if not percorso.is_file():
        return {**vuoto, "metodo": "sorgente_assente"}

    ritaglio = _ritaglia_box(box, larghezza, altezza)
    if ritaglio[2] < 4 or ritaglio[3] < 4:
        return {**vuoto, "metodo": "box_troppo_piccolo"}

    suffisso = percorso.suffix.lower()
    if suffisso in (".jpg", ".jpeg", ".png", ".webp", ".heic", ".tif", ".tiff"):
        misure = _luminanze_immagine(percorso, ritaglio)
        metodo = "immagine"
    else:
        istanti = sorted({round(float(t), 3) for t in tempi if t is not None})
        if not istanti:
            istanti = [0.0]
        if len(istanti) > massimo_campioni:
            passo = (len(istanti) - 1) / (massimo_campioni - 1)
            istanti = [istanti[int(round(i * passo))] for i in range(massimo_campioni)]
        misure = []
        illeggibili = 0
        for istante in istanti:
            dati = _fotogramma_grigio(percorso, istante, ritaglio, ffmpeg, larghezza, altezza)
            if not dati and istante > 0:
                # oltre la fine della clip (o seek rifiutato): si prova a inizio clip
                dati = _fotogramma_grigio(percorso, 0.0, ritaglio, ffmpeg, larghezza, altezza)
            if dati:
                misure.append(_luminanza_grigio(dati))
            else:
                illeggibili += 1
        metodo = "fotogrammi" if not illeggibili else f"fotogrammi_parziale ({illeggibili} illeggibili)"

    if not misure:
        return {**vuoto, "metodo": "estrazione_fallita"}

    medie = [m[0] for m in misure]
    mediane = [m[1] for m in misure]
    p95 = [m[2] for m in misure]
    massimi = [m[3] for m in misure]
    media = round(sum(medie) / len(medie), 4)
    #: luminanza tipica dell'area: la mediana dei fotogrammi, non il riflesso più brillante
    ordinati = sorted(mediane)
    centro = len(ordinati) // 2
    rappresentativa = round(
        ordinati[centro] if len(ordinati) % 2 else (ordinati[centro - 1] + ordinati[centro]) / 2, 4
    )
    peggiore = round(max(p95), 4)
    stabile = (max(mediane) - min(mediane)) < 0.25
    return {
        "campionamenti": len(misure),
        "luminanza_media": media,
        "luminanza_mediana": rappresentativa,
        "luminanza_p95": peggiore,
        "luminanza_max": round(max(massimi), 4),
        "stabile": bool(stabile),
        "metodo": metodo,
        "sorgente": str(percorso),
        "box": dict(box),
        "campioni": [
            {"t": round(float(t), 3), "mediana": round(m[1], 4), "media": round(m[0], 4), "p95": round(m[2], 4)}
            for t, m in zip(tempi, misure)
        ],
    }


# --------------------------------------------------------------------------- #
# decisione
# --------------------------------------------------------------------------- #
def _normalizza_rinforzo(
    valore: Any, base: dict[str, Any], chiave_attiva: str, chiave_consenso: str
) -> dict[str, Any]:
    """`false` esplicito resta un divieto; campo assente = «puoi, se serve»."""
    risultato = dict(base)
    if isinstance(valore, bool):
        risultato[chiave_attiva] = valore
        if chiave_consenso in risultato:
            risultato[chiave_consenso] = valore
    elif isinstance(valore, dict):
        for k, v in valore.items():
            if k in risultato and v is not None:
                risultato[k] = v
        if valore.get(chiave_attiva) is False and chiave_consenso in risultato:
            risultato[chiave_consenso] = False
    return risultato


def _colore_da(valore: Any) -> Optional[tuple[str, tuple[int, int, int]]]:
    if valore in (None, "", "auto", "automatico"):
        return None
    if isinstance(valore, (list, tuple)) and len(valore) >= 3:
        rgb = tuple(int(c) for c in valore[:3])
        return f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}", rgb
    testo = str(valore).strip()
    chiave = testo.lower().lstrip("#")
    if chiave in PALETTE_CONTRASTO:
        return testo.lower(), PALETTE_CONTRASTO[chiave]
    if testo.startswith("#") and len(testo) in (4, 7):
        esa = testo[1:]
        if len(esa) == 3:
            esa = "".join(c * 2 for c in esa)
        try:
            rgb = (int(esa[0:2], 16), int(esa[2:4], 16), int(esa[4:6], 16))
            return testo.upper(), rgb
        except ValueError:
            return None
    return None


def stile_automatico(
    richiesta: Optional[dict[str, Any]],
    analisi: dict[str, Any],
    *,
    rapporto_minimo: float = RAPPORTO_MINIMO,
) -> dict[str, Any]:
    """Sceglie colore e rinforzi per UN elemento testuale, con il fondo misurato."""
    richiesta = dict(richiesta or {})
    automatico = bool(richiesta.get("automatico", True))
    minimo = float(richiesta.get("rapporto_minimo") or rapporto_minimo)

    ombra = _normalizza_rinforzo(richiesta.get("ombra"), OMBRA_DEFAULT, "attiva", "consentita")
    contorno = _normalizza_rinforzo(richiesta.get("contorno"), CONTORNO_DEFAULT, "attivo", "consentito")
    gradiente = _normalizza_rinforzo(richiesta.get("gradiente"), GRADIENTE_DEFAULT, "attivo", "consentito")
    sfondo = _normalizza_rinforzo(richiesta.get("sfondo"), SFONDO_DEFAULT, "attivo", "consentito")

    manuale = _colore_da(richiesta.get("colore"))
    if not automatico and manuale:
        colore_nome, colore_rgb = manuale
        metodo = "manuale"
    elif not automatico and not manuale:
        colore_nome, colore_rgb = "ivory", AVORIO
        metodo = "manuale_predefinito"
    else:
        colore_nome, colore_rgb, metodo = "ivory", AVORIO, "auto"

    p95 = analisi.get("luminanza_mediana")
    if p95 is None:
        p95 = analisi.get("luminanza_p95")
    if p95 is None:
        return {
            "richiesto": automatico,
            "applicato": metodo,
            "colore": colore_nome,
            "colore_hex": "#%02X%02X%02X" % colore_rgb,
            "rapporto": None,
            "rapporto_minimo": minimo,
            "sotto_soglia": None,
            "intervento": "nessuno",
            "ombra": ombra,
            "contorno": contorno,
            "gradiente": gradiente,
            "sfondo": sfondo,
            "opacita": float(richiesta.get("opacita") or 1.0),
            "nota": "fondo non misurabile: stile applicato senza verifica di contrasto",
            "analisi": analisi,
        }

    # p95 è già **luminanza relativa lineare**: non si riconverte in sRGB,
    # altrimenti il contrasto verrebbe calcolato su un colore che non esiste.
    fondo_lin = float(p95)
    l_avorio = luminanza_relativa(AVORIO)
    l_blu = luminanza_relativa(BLU_KORA)
    l_ossidiana = luminanza_relativa(OSSIDIANA)
    rapporto_avorio = rapporto_contrasto(l_avorio, fondo_lin)
    rapporto_blu = rapporto_contrasto(l_blu, fondo_lin)

    # il colore si sceglie una volta sola: priorità all'avorio di marca,
    # il blu KORA entra solo quando il fondo è chiaro e conviene davvero.
    if metodo == "auto":
        if rapporto_avorio >= minimo or rapporto_avorio >= rapporto_blu:
            colore_nome, colore_rgb, rapporto_finale = "ivory", AVORIO, rapporto_avorio
        else:
            colore_nome, colore_rgb, rapporto_finale = "blu_kora", BLU_KORA, rapporto_blu
    else:
        rapporto_finale = rapporto_contrasto(luminanza_relativa(colore_rgb), fondo_lin)

    intervento = "nessuno"
    if ombra.get("attiva"):
        intervento = "ombra"

    # escalazione discreta: prima il gradiente locale, poi (se serve) il velo
    if rapporto_finale < minimo and gradiente.get("consentito", True):
        alfa = float(gradiente.get("opacita_default") or gradiente.get("opacita") or 0.30)
        while alfa <= 0.62 and rapporto_finale < minimo:
            # velo scuro composto in spazio lineare: il fondo diventa più scuro davvero
            fondo_eff = fondo_lin * (1 - alfa) + l_ossidiana * alfa
            candidato = rapporto_contrasto(luminanza_relativa(colore_rgb), fondo_eff)
            if candidato >= minimo:
                gradiente["opacita"] = round(alfa, 2)
                gradiente["attivo"] = True
                rapporto_finale = candidato
                intervento = "gradiente"
                break
            alfa = round(alfa + 0.08, 2)
    if rapporto_finale < minimo and sfondo.get("consentito", True):
        alfa = float(sfondo.get("opacita") or 0.32)
        while alfa <= 0.55:
            fondo_eff = fondo_lin * (1 - alfa) + l_ossidiana * alfa
            candidato = rapporto_contrasto(luminanza_relativa(colore_rgb), fondo_eff)
            if candidato >= minimo:
                sfondo["attivo"] = True
                sfondo["opacita"] = round(alfa, 2)
                rapporto_finale = candidato
                intervento = "velo"
                break
            alfa = round(alfa + 0.06, 2)

    # riflessi e superfici chiare dentro l'area del testo: il gradiente locale
    # serve a non lasciare il testo illeggibile proprio dove passa la vela
    picco_lin = float(analisi.get("luminanza_p95") or fondo_lin)
    rapporto_picchi = rapporto_contrasto(luminanza_relativa(colore_rgb), picco_lin)
    if rapporto_picchi < minimo and gradiente.get("consentito", True):
        alfa = 0.18
        while alfa <= 0.5:
            picco_eff = picco_lin * (1 - alfa) + l_ossidiana * alfa
            fondo_eff = fondo_lin * (1 - alfa) + l_ossidiana * alfa
            if rapporto_contrasto(luminanza_relativa(colore_rgb), picco_eff) >= minimo or alfa >= 0.34:
                gradiente["attivo"] = True
                gradiente["opacita"] = round(alfa, 2)
                rapporto_finale = rapporto_contrasto(luminanza_relativa(colore_rgb), fondo_eff)
                rapporto_picchi = rapporto_contrasto(luminanza_relativa(colore_rgb), picco_eff)
                if intervento == "nessuno":
                    intervento = "gradiente"
                break
            alfa = round(alfa + 0.08, 2)

    sotto = rapporto_finale < minimo
    nota = ""
    if sotto:
        nota = (
            f"contrasto {rapporto_finale:.2f}:1 sotto la soglia {minimo:.1f}:1 anche dopo i rinforzi: "
            "serve un intervento manuale (colore, posizione o testo più corto)"
        )
    elif rapporto_picchi < minimo:
        nota = (
            f"sul fondo tipico il contrasto è {rapporto_finale:.2f}:1, ma nei riflessi scende a "
            f"{rapporto_picchi:.2f}:1: l'ombra morbida lo tiene leggibile, non è un contrasto pieno"
        )
    return {
        "richiesto": automatico,
        "applicato": metodo,
        "luminanza_fondo": round(fondo_lin, 4),
        "rapporto_picchi": rapporto_picchi,
        "colore": colore_nome,
        "colore_hex": "#%02X%02X%02X" % colore_rgb,
        "rapporto": rapporto_finale,
        "rapporto_minimo": minimo,
        "sotto_soglia": bool(sotto),
        "intervento": intervento,
        "ombra": ombra,
        "contorno": contorno,
        "gradiente": gradiente,
        "sfondo": sfondo,
        "opacita": float(richiesta.get("opacita") or 1.0),
        "nota": nota,
        "analisi": analisi,
    }


def riassunto(stili: list[dict[str, Any]], *, rapporto_minimo: float = RAPPORTO_MINIMO) -> dict[str, Any]:
    """Sintesi per il QC: quanti testi, quanti sotto soglia, il peggiore."""
    misurati = [s for s in stili if isinstance(s.get("rapporto"), (int, float))]
    sotto = [s for s in misurati if float(s["rapporto"]) < rapporto_minimo]
    peggiore = min((float(s["rapporto"]) for s in misurati), default=None)
    return {
        "testi": len(stili),
        "misurati": len(misurati),
        "sotto_soglia": len(sotto),
        "rapporto_minimo": rapporto_minimo,
        "rapporto_peggiore": peggiore,
        "rapporto_picchi_peggiore": min(
            (float(s["rapporto_picchi"]) for s in stili if isinstance(s.get("rapporto_picchi"), (int, float))),
            default=None,
        ),
        "colori": sorted({str(s.get("colore_hex")) for s in stili if s.get("colore_hex")}),
        "interventi": sorted({str(s.get("intervento")) for s in stili if s.get("intervento")}),
    }
