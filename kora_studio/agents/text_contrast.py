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

#: margine sul rapporto dichiarato.
#:
#: 3.7.2 — è **calibrato su una misura**, non scelto a occhio: confrontando il
#: rapporto garantito sui fotogrammi di sorgente con quello misurato sugli
#: stessi testi nel MP4 esportato (grading + H.264 + antialiasing sul bordo
#: delle lettere) il video conserva il 73–78% del valore calcolato. Con un
#: margine 1,35 un testo che deve valere 4,5 nel video viene deciso a 6,08 e
#: arriva sul file con 4,4–4,9. Il margine precedente (1,12) produceva testi
#: dichiarati «garantiti» e misurati a 3,8–4,3 sul video finale.
MARGINE_COMPRESSIONE = 1.35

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


#: lato della griglia di misura: sotto i ~150 px le lettere di una scritta larga
#: si fondono e i percentili descrivono una macchia, non il testo
SCALA_MISURA = 200


def _dimensioni_misura(
    ritaglio: tuple[int, int, int, int], scala: int = SCALA_MISURA
) -> tuple[int, int]:
    """Dimensioni della griglia di misura, con lo stesso rapporto dell'area.

    Prima la scala valeva come **larghezza**: un testo di 775 px su una riga
    finiva in una griglia 64×11, cioè 11 righe per 130 px di altezza. Le lettere
    diventavano una macchia e i percentili erano casuali (p98 = 0,0 su un tavolo
    chiaro). Ora si scala il lato lungo, con un tetto per non pesare.
    """
    _, _, w, h = ritaglio
    lato = max(64, min(360, int(scala or SCALA_MISURA)))
    w = max(2, int(w))
    h = max(2, int(h))
    if w >= h:
        return lato, max(2, int(round(lato * h / w)))
    return max(2, int(round(lato * w / h))), lato


def _fotogramma_grigio(
    sorgente: Path,
    quando_sec: float,
    box: tuple[int, int, int, int],
    ffmpeg: Optional[str] = None,
    larghezza: int = 1080,
    altezza: int = 1920,
    scala: int = SCALA_MISURA,
) -> Optional[bytes]:
    """Un fotogramma della sorgente, ritagliato sull'area del testo, in scala di grigi."""
    from kora_studio.media_tools import find_ffmpeg

    eseguibile = ffmpeg or find_ffmpeg()
    if not eseguibile:
        return None
    x, y, w, h = box
    scala_w, scala_h = _dimensioni_misura(box, scala)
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
        f"crop={larghezza}:{altezza},crop={w}:{h}:{x}:{y},scale={scala_w}:{scala_h},format=gray",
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
        # 3.7.2 — `attivo: false` significa «spento adesso», non «mai»: lo Studio
        # e il JSON scrivono così lo stato normale di scrim e gradiente. Prima
        # era letto come divieto, e un testo su fondo chiaro non poteva usare né
        # lo scrim né lo sfondo (restava sotto soglia senza rimedio).
        if valore.get(chiave_consenso) is False and chiave_consenso in risultato:
            risultato[chiave_consenso] = False
        if valore.get(chiave_attiva) is True and chiave_consenso in risultato:
            risultato[chiave_consenso] = True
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
    """3.7.1 compatibility: la stessa decisione di `decide`, con le chiavi storiche.

    Da 3.7.2 esiste **un solo** motore di decisione. Questa funzione resta perché
    i chiamanti 3.7.1 leggono ancora `rapporto_picchi`; non è un secondo motore:
    è `decide` più due numeri di comodo.
    """
    esito = decide(richiesta, analisi, rapporto_minimo=rapporto_minimo)
    massimo = analisi.get("luminanza_max")
    if isinstance(massimo, (int, float)) and esito.get("colore_hex"):
        rgb = tuple(int(esito["colore_hex"].lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))
        esito["rapporto_picchi"] = rapporto_contrasto(luminanza_relativa(rgb), float(massimo))
    else:
        esito["rapporto_picchi"] = esito.get("rapporto")
    return esito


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


# =========================================================================== #
# 3.7.2 — misura reale delle lettere, decisione a 8 strategie, verifica finale
# =========================================================================== #
#: percentili usati per descrivere la distribuzione del fondo sotto le lettere
PERCENTILI: tuple[int, ...] = (1, 5, 10, 25, 50, 75, 90, 95, 98, 99, 100)

#: indice del percentile 98 dentro `PERCENTILI` (il «caso peggiore» credibile)
INDICE_P98 = PERCENTILI.index(98)

#: indice del percentile 2: per un testo **scuro** il caso peggiore è il fondo
#: più scuro sotto le lettere, non il più chiaro (vedi `_rapporto_fondo`)
INDICE_P02 = PERCENTILI.index(5)

#: quanto il velo del gradiente copre davvero i glifi nel punto peggiore
COPERTURA_GRADIENTE = 0.9

#: le otto strategie, in ordine di invasività crescente
STRATEGIE: tuple[dict[str, Any], ...] = (
    {"id": "avorio_su_scuro", "etichetta": "Avorio su fondo scuro", "invasivita": 0},
    {"id": "blu_su_chiaro", "etichetta": "Blu KORA su fondo chiaro", "invasivita": 0},
    {"id": "ombra_adattiva", "etichetta": "Ombra adattiva", "invasivita": 1},
    {"id": "contorno", "etichetta": "Contorno", "invasivita": 1},
    {"id": "gradiente_locale", "etichetta": "Gradiente localizzato", "invasivita": 2},
    {"id": "riposizionamento", "etichetta": "Riposizionamento in area sicura", "invasivita": 2},
    {"id": "scrim_localizzato", "etichetta": "Scrim localizzato", "invasivita": 3},
    {"id": "sfondo_semitrasparente", "etichetta": "Sfondo semitrasparente (ultima risorsa)", "invasivita": 4},
)

ETICHETTE_STRATEGIE = {voce["id"]: voce["etichetta"] for voce in STRATEGIE}


def elenco_strategie() -> list[dict[str, Any]]:
    """Le strategie come le mostra lo Studio (id, etichetta, invasività)."""
    return [dict(voce) for voce in STRATEGIE]


def normalizza_testo(testo: Any) -> str:
    """Testo comparabile: minuscole, senza punteggiatura, spazi singoli."""
    import re

    pulito = str(testo or "").lower()
    pulito = re.sub(r"[^\wàèéìòùáéíóúâêîôûäëïöüçñ\s]", " ", pulito)
    return re.sub(r"\s+", " ", pulito).strip()


def _linearizza(valori: Any) -> Any:
    import numpy as np

    # i byte grezzi di FFmpeg diventano un array di campioni 0-255
    if isinstance(valori, (bytes, bytearray)):
        valori = np.frombuffer(valori, dtype=np.uint8)
    campioni = np.asarray(valori, dtype=np.float32) / 255.0
    return np.where(campioni <= 0.04045, campioni / 12.92, ((campioni + 0.055) / 1.055) ** 2.4)


def _statistiche(valori: Any) -> dict[str, Any]:
    """Media, percentili e massimo di un array di luminanze già lineari."""
    import numpy as np

    vettore = np.asarray(valori, dtype=np.float32).ravel()
    if vettore.size == 0:
        return {"media": 0.0, "mediana": 0.0, "p95": 0.0, "p98": 0.0, "massimo": 0.0, "percentili": [0.0] * len(PERCENTILI)}
    percentili = [round(float(np.percentile(vettore, p)), 4) for p in PERCENTILI]
    return {
        "media": round(float(vettore.mean()), 4),
        "mediana": round(float(np.median(vettore)), 4),
        "p95": percentili[PERCENTILI.index(95)],
        "p98": percentili[INDICE_P98],
        "massimo": percentili[-1],
        "percentili": percentili,
    }


def _grigio_immagine(
    sorgente: Path,
    box: tuple[int, int, int, int],
    larghezza: int = 1080,
    altezza: int = 1920,
    scala: int = SCALA_MISURA,
) -> Optional[bytes]:
    """Come `_fotogramma_grigio`, ma per una foto: nessuna ricerca nel tempo.

    Due difetti trovati misurando il video finale:

    * la funzione non esisteva: il ramo «immagine» sollevava `NameError` e il
      contrasto risultava «non misurabile» su tutte le scene con foto;
    * una foto non ha la geometria del reel. Va portata a 1080×1920 con lo
      **stesso** ritaglio «cover» che usa FFmpeg per il video, altrimenti si
      misura un'area diversa da quella dove il testo finirà (è così che un
      testo su un tavolo chiaro veniva dichiarato leggibile).
    """
    from PIL import Image

    x, y, w, h = box
    if w < 2 or h < 2:
        return None
    try:
        with Image.open(sorgente) as immagine:
            rgb = immagine.convert("RGB")
            scala_cover = max(larghezza / rgb.width, altezza / rgb.height)
            nuovo = (max(larghezza, round(rgb.width * scala_cover)), max(altezza, round(rgb.height * scala_cover)))
            rgb = rgb.resize(nuovo, Image.LANCZOS)
            sinistra = max(0, (rgb.width - larghezza) // 2)
            alto = max(0, (rgb.height - altezza) // 2)
            rgb = rgb.crop((sinistra, alto, sinistra + larghezza, alto + altezza))
            grigio = rgb.convert("L").crop((x, y, x + w, y + h))
            scala_w, scala_h = _dimensioni_misura(box, scala)
            # byte grezzi in scala di grigi, come esce da FFmpeg in `_fotogramma_grigio`
            return grigio.resize((scala_w, scala_h), Image.LANCZOS).tobytes()
    except Exception:
        return None


def _maschera_lettere(
    maschera: Path, ritaglio: tuple[int, int, int, int], scala: int = SCALA_MISURA
) -> Any:
    """La maschera dei glifi, ridotta alla scala di misura (una matrice bool)."""
    import numpy as np
    from PIL import Image

    x, y, w, h = ritaglio
    scala_w, scala_h = _dimensioni_misura(ritaglio, scala)
    try:
        with Image.open(maschera) as immagine:
            alfa = immagine.convert("RGBA").split()[-1]
            piccolo = alfa.crop((x, y, x + w, y + h)).resize((scala_w, scala_h), Image.LANCZOS)
            return np.asarray(piccolo, dtype=np.uint8) > 96
    except Exception:
        return None


def misura_lettere(
    sorgente: Optional[Path],
    *,
    box: dict[str, Any],
    maschera: Path,
    tempi: list[float],
    larghezza: int = 1080,
    altezza: int = 1920,
    massimo_campioni: int = CAMPIONI_DEFAULT,
    scala: int = SCALA_MISURA,
) -> dict[str, Any]:
    """Luminanza del fondo **sotto le lettere**, fotogramma per fotogramma.

    Restituisce la distribuzione completa (percentili 1…100) del caso peggiore:
    una media nasconderebbe il riflesso che attraversa la scritta, ed è proprio
    quello che rende illeggibile un testo.
    """
    vuoto: dict[str, Any] = {
        "campionamenti": 0,
        "pixel_lettere": 0,
        "luminanza_mediana": None,
        "luminanza_p95": None,
        "luminanza_p98": None,
        "luminanza_max": None,
        "stabile": None,
        "metodo": "non_disponibile",
        "sorgente": str(sorgente) if sorgente else "",
        "box": dict(box or {}),
        "distribuzione": [],
        "campioni": [],
    }
    if not sorgente:
        return vuoto
    percorso = Path(sorgente)
    if not percorso.is_file():
        return {**vuoto, "metodo": "sorgente_assente"}
    ritaglio = _ritaglia_box(box or {}, larghezza, altezza)
    if ritaglio[2] < 4 or ritaglio[3] < 4:
        return {**vuoto, "metodo": "box_troppo_piccolo"}
    matrice = _maschera_lettere(Path(maschera), ritaglio, scala)
    if matrice is None or matrice.size == 0:
        return {**vuoto, "metodo": "maschera_illeggibile"}
    if int(matrice.sum()) < 12:
        return {**vuoto, "metodo": "maschera_vuota"}

    campioni: list[dict[str, Any]] = []
    suffisso = percorso.suffix.lower()
    if suffisso in (".jpg", ".jpeg", ".png", ".webp", ".heic", ".tif", ".tiff"):
        dati = _grigio_immagine(percorso, ritaglio, larghezza, altezza, scala)
        if dati:
            lineare = _linearizza(dati).reshape(matrice.shape)
            campioni.append({"t": 0.0, **_statistiche(lineare[matrice])})
        metodo = "immagine"
    else:
        istanti = sorted({round(float(t), 3) for t in tempi if t is not None}) or [0.0]
        if len(istanti) > massimo_campioni:
            passo = (len(istanti) - 1) / max(1, massimo_campioni - 1)
            istanti = [istanti[int(round(i * passo))] for i in range(massimo_campioni)]
        illeggibili = 0
        for istante in istanti:
            dati = _fotogramma_grigio(percorso, istante, ritaglio, None, larghezza, altezza, scala)
            if not dati and istante > 0:
                dati = _fotogramma_grigio(percorso, 0.0, ritaglio, None, larghezza, altezza, scala)
            if not dati:
                illeggibili += 1
                continue
            lineare = _linearizza(dati)
            if lineare.size != matrice.size:
                continue
            campioni.append({"t": istante, **_statistiche(lineare.reshape(matrice.shape)[matrice])})
        metodo = "fotogrammi" if not illeggibili else f"fotogrammi_parziale ({illeggibili} illeggibili)"

    if not campioni:
        return {**vuoto, "metodo": "estrazione_fallita"}
    distribuzione = [
        round(max((c.get("percentili") or [0.0] * len(PERCENTILI))[i] for c in campioni), 4)
        for i in range(len(PERCENTILI))
    ]
    mediane = [c["mediana"] for c in campioni]
    ordinati = sorted(mediane)
    centro = len(ordinati) // 2
    rappresentativa = (
        ordinati[centro] if len(ordinati) % 2 else (ordinati[centro - 1] + ordinati[centro]) / 2
    )
    return {
        "campionamenti": len(campioni),
        "pixel_lettere": int(matrice.sum()),
        "luminanza_media": round(sum(c["media"] for c in campioni) / len(campioni), 4),
        "luminanza_mediana": round(rappresentativa, 4),
        "luminanza_p95": round(max(c["p95"] for c in campioni), 4),
        "luminanza_p98": round(max(c["p98"] for c in campioni), 4),
        "luminanza_max": round(max(c["massimo"] for c in campioni), 4),
        "stabile": bool((max(mediane) - min(mediane)) < 0.25),
        "metodo": metodo,
        "sorgente": str(percorso),
        "box": dict(box or {}),
        "distribuzione": distribuzione,
        "campioni": campioni,
    }


def _srgb_da_lineare(valore: float) -> float:
    """Luminanza relativa lineare → canale sRGB 0-255 (l'inverso di WCAG)."""
    y = max(0.0, min(1.0, float(valore)))
    c = y * 12.92 if y <= 0.0031308 else 1.055 * (y ** (1 / 2.4)) - 0.055
    return max(0.0, min(255.0, c * 255.0))


def _composita_distribuzione(distribuzione: list[float], alfa: float) -> list[float]:
    """La distribuzione del fondo quando sopra c'è un velo a opacità `alfa`.

    La composizione si fa in sRGB, come la fa il disegnatore (Pillow) e come la
    fa il video: fondere direttamente le luminanze lineari darebbe un risultato
    più scuro del vero, cioè una garanzia più ottimistica di quella reale.
    """
    a = max(0.0, min(1.0, float(alfa)))
    out: list[float] = []
    for valore in distribuzione:
        canale = _srgb_da_lineare(valore)
        fuso = canale * (1 - a) + float(OSSIDIANA[0]) * a
        out.append(luminanza_relativa((fuso, fuso, fuso)))
    return out


def _distribuzione_da(mediana: float, p95: float, p98: float, massimo: float) -> list[float]:
    """Una distribuzione plausibile quando la sorgente dà solo pochi numeri.

    3.7.2 — non si inventa un fondo **nero**: la vecchia versione scendeva a metà
    della mediana, e su un fondo uniforme chiaro (0,87) creava una coda scura al
    0,44 che faceva perdere il blu KORA («peggiore 5,76 su un fondo chiarissimo»).
    Con pochi numeri si resta vicini alla mediana verso il basso (-10%) e si sale
    verso il massimo dichiarato: se il fondo ha variazioni, le dicono p95/p98.
    """
    p95 = float(p95 if p95 is not None else mediana)
    p98 = float(p98 if p98 is not None else p95)
    massimo = float(massimo if massimo is not None else p98)
    mediana = float(mediana)
    basso = round(mediana * 0.9, 4)
    return [
        basso, round((basso + mediana) / 2, 4), round(basso + (mediana - basso) * 0.75, 4),
        round(mediana, 4), round((mediana + p95) / 2, 4), round(p95, 4),
        round((p95 + p98) / 2, 4), round(p98, 4), round((p98 + massimo) / 2, 4),
        round(massimo, 4), round(massimo, 4),
    ]


def _rapporto_fondo(l_testo: float, valori: list[float]) -> float:
    """Rapporto nel **caso peggiore** del fondo sotto le lettere.

    Il caso peggiore dipende dal colore del testo: per un testo chiaro è il
    fondo più chiaro (p98), per un testo scuro è il fondo più scuro (p5).
    Prendere sempre il p98 faceva sembrare ottimo il blu KORA su una scena
    chiara anche quando le lettere attraversavano un tronco scuro: proprio il
    punto che rende illeggibile una scritta. Qui si valuta **entrambi** gli
    estremi e si tiene il rapporto peggiore, che è l'unica lettura onesta.
    """
    if not valori:
        return 1.0
    chiaro = valori[min(INDICE_P98, len(valori) - 1)]
    scuro = valori[min(INDICE_P02, len(valori) - 1)]
    return min(rapporto_contrasto(l_testo, chiaro), rapporto_contrasto(l_testo, scuro))


def _scegli_colore(
    distribuzione: list[float], minimo: float, manuale: Optional[tuple[str, tuple[int, int, int]]] = None
) -> tuple[str, tuple[int, int, int], float]:
    """Colore del testo: avorio su fondo scuro, blu KORA su fondo chiaro.

    Un solo colore per l'intero testo: nessun cambio a metà frase. La scelta è
    fatta sul **p98** del fondo, quindi sul riflesso peggiore sotto le lettere.
    """
    if manuale:
        nome, rgb = manuale
        return nome, rgb, _rapporto_fondo(luminanza_relativa(rgb), distribuzione)
    candidati = [
        ("ivory", AVORIO, _rapporto_fondo(luminanza_relativa(AVORIO), distribuzione)),
        ("blu_kora", BLU_KORA, _rapporto_fondo(luminanza_relativa(BLU_KORA), distribuzione)),
    ]
    # vince il candidato con il rapporto peggiore più alto; a parità, l'avorio
    candidati.sort(key=lambda voce: (voce[2], voce[0] == "ivory"), reverse=True)
    nome, rgb, rapporto = candidati[0]
    return nome, rgb, rapporto


def rapporto_effettivo(dichiarato: float) -> float:
    """Il rapporto che il motore deve **raggiungere** davvero.

    Non è il numero scritto nel file: chi chiede 4,5 riceve una garanzia a
    5,04, perché sotto la compressione il bordo delle lettere si impasta e il
    contrasto misurato a monte scende. Una sola funzione, usata dal render e
    dal pannello, così l'anteprima non promette meno del video.
    """
    minimo = max(1.0, float(dichiarato or RAPPORTO_MINIMO))
    return round(max(minimo, minimo * MARGINE_COMPRESSIONE), 2)


def _quota_sotto(distribuzione: list[float], l_testo: float, minimo: float) -> Optional[float]:
    """Che percentuale dell'area delle lettere resta sotto la soglia.

    Si stima dai percentili: non è un conteggio pixel per pixel, ed è dichiarata
    come stima (`quota_stimata`) quando la distribuzione è approssimata.
    """
    if not distribuzione:
        return None
    quota = 0.0
    precedente = 0
    for indice, valore in enumerate(distribuzione):
        ampiezza = (PERCENTILI[indice] - precedente) / 100.0
        precedente = PERCENTILI[indice]
        if ampiezza <= 0:
            continue
        if rapporto_contrasto(l_testo, float(valore)) < minimo:
            quota += ampiezza
    return round(min(1.0, max(0.0, quota)), 4)


def decide(
    richiesta: Optional[dict[str, Any]],
    misura: dict[str, Any],
    *,
    rapporto_minimo: float = RAPPORTO_MINIMO,
    posizioni_alternative: Optional[list[dict[str, Any]]] = None,
) -> dict[str, Any]:
    """Sceglie colore e strategia per UN testo, dichiarando ciò che **garantisce**.

    Regola dura: ombra e contorno sono mitigazioni (aiutano l'occhio, non
    cambiano il fondo) e non fanno mai passare un testo da «sotto soglia» a
    «leggibile». A far salire il rapporto sono solo le scelte che cambiano
    davvero il fondo composto (gradiente, scrim, sfondo) o la posizione.
    """
    richiesta = dict(richiesta or {})
    automatico = bool(richiesta.get("automatico", True))
    # il margine di compressione vale sempre: se la richiesta dichiara 4,5 e il
    # render chiede 5,04, si usa il più severo dei due (prima il valore della
    # richiesta scavalcava il margine e ogni garanzia era ottimistica)
    minimo = max(
        float(richiesta.get("rapporto_minimo") or 0.0),
        float(rapporto_minimo),
        rapporto_effettivo(richiesta.get("rapporto_minimo") or rapporto_minimo),
    )
    ombra = _normalizza_rinforzo(richiesta.get("ombra"), OMBRA_DEFAULT, "attiva", "consentita")
    contorno = _normalizza_rinforzo(richiesta.get("contorno"), CONTORNO_DEFAULT, "attivo", "consentito")
    gradiente = _normalizza_rinforzo(richiesta.get("gradiente"), GRADIENTE_DEFAULT, "attivo", "consentito")
    sfondo = _normalizza_rinforzo(richiesta.get("sfondo"), SFONDO_DEFAULT, "attivo", "consentito")
    consenti_riposizionamento = bool(richiesta.get("consenti_riposizionamento", True))
    # 3.7.5.1 — un colore dichiarato è una scelta, non un suggerimento: vale
    # anche con `automatico: true` (prima veniva scartato e il motore sceglieva
    # avorio o blu al posto dell'utente). `auto`/`automatico` restano `None`.
    manuale = _colore_da(richiesta.get("colore") or richiesta.get("colore_hex"))
    # 3.7.4 (da hotfix.2) — in modalità MANUALE il motore non sposta il testo:
    # la posizione è una scelta dell'utente come il colore. Può solo dichiarare
    # che il contrasto non basta.
    correzioni_automatiche = bool(richiesta.get("correzioni_automatiche", False))

    # 3.7.5.1 — «controllo» e «autorizzazione a modificare il visual» sono due cose.
    # `autorizzazione: "negata"` = l'utente ha spento le correzioni automatiche:
    # il motore misura, dichiara il rapporto e **non** aggiunge velo, gradiente,
    # ombra, contorno, riposizionamento né cambia il colore dichiarato.
    # `"ereditata"` = nessuno ha mai scelto (progetti di prima): comportamento
    # di sempre, così nulla cambia d'aspetto senza una decisione.
    autorizzazione = str(richiesta.get("autorizzazione") or "ereditata")
    if autorizzazione == "negata" and manuale is None:
        dichiarato = _colore_da(richiesta.get("colore_hex") or richiesta.get("colore"))
        if dichiarato is not None:
            manuale = dichiarato
    if manuale is not None:
        consenti_riposizionamento = False
    correzioni_negate = autorizzazione == "negata"
    manuale_bloccato = (manuale is not None and not correzioni_automatiche) or correzioni_negate
    if correzioni_negate:
        # 3.7.5.1 — negata la correzione, il risultato non contiene più i rinforzi
        # che cambiano il fondo composto: niente velo, niente gradiente. Ombra e
        # contorno restano quelli **dichiarati** dallo stile (l'identità KORA li
        # ha da sempre): non si accendono e non si rafforzano, ma non si tolgono
        # a un progetto che li aveva già, altrimenti il Teaser 01 cambierebbe
        # aspetto senza che nessuno l'abbia chiesto.
        gradiente["attivo"] = False
        sfondo["attivo"] = False

    fondo = misura.get("luminanza_p98")
    if fondo is None:
        fondo = misura.get("luminanza_p95")
    if fondo is None:
        fondo = misura.get("luminanza_mediana")
    if fondo is None:
        # 3.7.4 (da hotfix.2) — con un colore MANUALE il fondo non serve per
        # decidere: prima questo ramo restituiva avorio, cioè il motore cambiava
        # di nascosto la scelta dell'utente proprio quando non riusciva a misurare.
        if manuale is not None:
            return {
                "strategia": "manuale",
                "strategia_etichetta": "Colore scelto dall'utente (fondo non misurabile)",
                "richiesto": False,
                "applicato": "manuale",
                "colore": "manuale",
                "colore_hex": str(manuale[0]).upper(),
                "rapporto": None,
                "rapporto_minimo": minimo,
                "sotto_soglia": None,
                "garantito": False,
                "quota_sotto_soglia": None,
                "quota_stimata": False,
                "distribuzione_fondo": [],
                "intervento": "nessuno",
                "posizione_scelta": None,
                "nota": "contrasto non verificabile: fondo non misurabile, colore manuale rispettato",
                # 3.7.4.2 — le stesse chiavi del percorso normale: il pannello
                # non deve indovinare in che ramo è finita la decisione
                "manuale": True,
                "correzioni_automatiche": bool(richiesta.get("correzioni_automatiche", False)),
                "autorizzazione": autorizzazione,
                "correzioni_applicate": [],
                "ombra": ombra,
                "contorno": contorno,
                "gradiente": gradiente,
                "sfondo": sfondo,
            }
        return {
            "strategia": "nessuno",
            "strategia_etichetta": "Nessuna (fondo non misurabile)",
            "richiesto": automatico,
            "applicato": "nessuno",
            "colore": "ivory",
            "colore_hex": "#F7F3EA",
            "rapporto": None,
            "rapporto_minimo": minimo,
            "sotto_soglia": None,
            "garantito": False,
            "quota_sotto_soglia": None,
            "quota_stimata": False,
            "distribuzione_fondo": [],
            "intervento": "nessuno",
            "posizione_scelta": None,
            "ombra": ombra,
            "contorno": contorno,
            "gradiente": gradiente,
            "sfondo": sfondo,
            "opacita": float(richiesta.get("opacita") or 1.0),
            "nota": "fondo non misurabile: nessuna garanzia di contrasto (NOT TESTED)",
            "manuale": manuale is not None,
            "correzioni_automatiche": bool(richiesta.get("correzioni_automatiche", False)),
            "autorizzazione": autorizzazione,
            "correzioni_applicate": [],
            "analisi": misura,
        }

    fondo = float(fondo)
    distribuzione = list(misura.get("distribuzione") or [])
    if len(distribuzione) != len(PERCENTILI):
        distribuzione = _distribuzione_da(
            float(misura.get("luminanza_mediana") or fondo),
            float(misura.get("luminanza_p95") or fondo),
            float(fondo),
            float(misura.get("luminanza_max") or fondo),
        )

    colore_nome, colore_rgb, rapporto = _scegli_colore(distribuzione, minimo, manuale)
    l_testo = luminanza_relativa(colore_rgb)
    # 3.7.4.2 — MANUALE VUOL DIRE MANUALE.
    #
    # Il difetto visto sul Mac nel progetto reale Teaser 01: scelto il colore a
    # mano, il motore continuava a «salvare» il contrasto accendendo da sé lo
    # scrim (`sfondo.attivo`) e il gradiente. Il risultato era il rettangolo nero
    # dietro al testo che l'utente non riusciva a spegnere, e un colore
    # dichiarato dall'utente ma di fatto circondato da un velo imposto.
    #
    # Regola: in manuale il motore non accende nulla da sé. Può solo dichiarare
    # il rapporto misurato. Chi vuole le correzioni automatiche anche col colore
    # manuale lo chiede con `correzioni_automatiche: true` (interruttore nel
    # pannello, spento di default).
    if manuale is not None:
        # 3.7.4 (da hotfix.2) — con un colore scelto dall'utente la strategia NON
        # è «avorio su scuro»: dichiararla così era falso (si leggeva «avorio»
        # con un testo blu o rosso sullo schermo).
        strategia = "manuale"
    else:
        strategia = "avorio_su_scuro" if colore_nome != "blu_kora" else "blu_su_chiaro"
    garantito = rapporto >= minimo
    intervento = "nessuno"
    nota = ""
    #: 3.7.5.1 — l'elenco di ciò che il motore ha **effettivamente** aggiunto
    correzioni_applicate: list[str] = []
    posizione_scelta: Optional[dict[str, Any]] = None
    distribuzione_finale = distribuzione

    # mitigazioni dichiarate: non cambiano il rapporto
    if ombra.get("consentita", True) and ombra.get("attiva"):
        # l'ombra è parte dello stile dichiarato: si dichiara anche quando non la
        # si rafforza (con le correzioni negate l'opacità resta quella del file)
        if not manuale_bloccato:
            ombra["opacita"] = round(min(0.9, max(float(ombra.get("opacita") or 0.45), 0.45)), 2)
            correzioni_applicate.append("ombra")
        intervento = "ombra"
    if contorno.get("consentito", True) and contorno.get("attivo") and not correzioni_negate:
        if not manuale_bloccato:
            contorno["spessore"] = max(2, int(contorno.get("spessore") or 2))

    # gradiente localizzato
    if not garantito and not manuale_bloccato and gradiente.get("consentito", True):
        alfa = max(0.18, float(gradiente.get("opacita") or 0.28))
        while alfa <= 0.62:
            nuova = _composita_distribuzione(distribuzione, alfa * COPERTURA_GRADIENTE)
            nome, rgb, candidato = _scegli_colore(nuova, minimo, manuale)
            if candidato >= minimo:
                gradiente.update({"attivo": True, "opacita": round(alfa, 2)})
                colore_nome, colore_rgb = nome, rgb
                l_testo, rapporto, garantito = luminanza_relativa(rgb), candidato, True
                distribuzione_finale = nuova
                strategia, intervento = "gradiente_locale", "gradiente"
                correzioni_applicate.append("gradiente_localizzato")
                nota = "gradiente localizzato dietro al testo: il contrasto è calcolato sul velo composto"
                break
            alfa = round(alfa + 0.06, 2)

    # riposizionamento: un'area vicina, misurata, può bastare senza velo
    if not garantito and not manuale_bloccato and consenti_riposizionamento and posizioni_alternative:
        migliore = None
        for candidata in posizioni_alternative:
            sua = list(candidata.get("distribuzione") or [])
            if len(sua) != len(PERCENTILI):
                continue
            _, rgb_c, candidato = _scegli_colore(sua, minimo, manuale)
            if candidato >= minimo and (migliore is None or candidato > migliore[1]):
                migliore = (candidata, candidato, rgb_c, sua)
        if migliore:
            candidata, candidato, rgb_c, sua = migliore
            colore_rgb = rgb_c
            l_testo, rapporto, garantito = luminanza_relativa(rgb_c), candidato, True
            distribuzione_finale = sua
            strategia, intervento = "riposizionamento", "riposizionamento"
            correzioni_applicate.append("riposizionamento")
            posizione_scelta = {
                "etichetta": candidata.get("etichetta"),
                "posizione": candidata.get("posizione"),
                "y": candidata.get("y"),
                "box": candidata.get("box"),
            }
            nota = (
                f"testo spostato in «{candidata.get('etichetta') or 'area alternativa'}»: "
                f"lì il contrasto misurato è {candidato:.2f}:1"
            )

    # scrim localizzato
    if not garantito and not manuale_bloccato and sfondo.get("consentito", True):
        alfa = max(0.30, float(sfondo.get("opacita") or 0.32))
        while alfa <= 0.78:
            nuova = _composita_distribuzione(distribuzione, alfa)
            nome, rgb, candidato = _scegli_colore(nuova, minimo, manuale)
            if candidato >= minimo:
                sfondo.update({"attivo": True, "opacita": round(alfa, 2), "pieno": False})
                colore_nome, colore_rgb = nome, rgb
                l_testo, rapporto, garantito = luminanza_relativa(rgb), candidato, True
                distribuzione_finale = nuova
                strategia, intervento = "scrim_localizzato", "velo"
                correzioni_applicate.append("scrim_localizzato")
                nota = "scrim localizzato dietro al testo (rettangolo morbido, non un fondo pieno)"
                break
            alfa = round(alfa + 0.06, 2)

    # sfondo semitrasparente: ultima risorsa
    if not garantito and not manuale_bloccato and sfondo.get("consentito", True):
        alfa = 0.55
        while alfa <= 0.92:
            nuova = _composita_distribuzione(distribuzione, alfa)
            nome, rgb, candidato = _scegli_colore(nuova, minimo, manuale)
            if candidato >= minimo:
                sfondo.update({"attivo": True, "opacita": round(alfa, 2), "pieno": False})
                colore_nome, colore_rgb = nome, rgb
                l_testo, rapporto, garantito = luminanza_relativa(rgb), candidato, True
                distribuzione_finale = nuova
                strategia, intervento = "sfondo_semitrasparente", "velo"
                correzioni_applicate.append("sfondo_semitrasparente")
                nota = "sfondo semitrasparente: ultima risorsa, usato perché nessun'altra strategia bastava"
                break
            alfa = round(alfa + 0.06, 2)

    sotto = not garantito or rapporto < minimo
    if manuale is not None:
        nota = (
            f"colore scelto dall'utente rispettato ({'#%02X%02X%02X' % colore_rgb}); "
            + (
                f"contrasto {rapporto:.2f}:1 sufficiente sulla scena"
                if not sotto
                else f"contrasto {rapporto:.2f}:1 sotto la soglia {minimo:.1f}:1: "
                "il motore lo segnala e non cambia né il colore né la posizione"
            )
        )
        if manuale_bloccato:
            nota += "; correzioni automatiche spente: nessuno scrim, nessun gradiente, nessuno spostamento"
            if sotto:
                nota += ". Serve un intervento tuo (colore, testo più corto o fondo dedicato)"
    if correzioni_negate and not correzioni_applicate:
        nota = (
            f"correzioni automatiche spente: contrasto misurato {rapporto:.2f}:1 "
            f"(soglia {minimo:.1f}:1) — "
            + ("sufficiente" if not sotto else "sotto soglia, nessun intervento applicato")
        )
    if sotto and not nota:
        nota = (
            f"contrasto {rapporto:.2f}:1 sotto la soglia {minimo:.1f}:1 anche dopo i rinforzi consentiti: "
            "serve una correzione manuale (colore, posizione, testo più corto o fondo dedicato)"
        )
    if sotto and not automatico:
        garantito = False

    quota = _quota_sotto(distribuzione_finale, l_testo, minimo)
    return {
        "strategia": strategia,
        "strategia_etichetta": ETICHETTE_STRATEGIE.get(strategia, strategia),
        "posizione_scelta": posizione_scelta,
        "richiesto": automatico,
        "applicato": "auto" if automatico else "manuale",
        "luminanza_fondo": round(fondo, 4),
        "colore": colore_nome,
        "colore_hex": "#%02X%02X%02X" % colore_rgb,
        "rapporto": rapporto,
        "rapporto_minimo": minimo,
        "sotto_soglia": bool(sotto),
        "garantito": bool(garantito),
        "quota_sotto_soglia": quota,
        "quota_stimata": len(distribuzione) == len(PERCENTILI),
        "distribuzione_fondo": [round(v, 4) for v in distribuzione_finale],
        "intervento": intervento,
        "manuale": manuale is not None,
        "correzioni_automatiche": correzioni_automatiche,
        "autorizzazione": autorizzazione,
        "correzioni_applicate": correzioni_applicate,
        "ombra": ombra,
        "contorno": contorno,
        "gradiente": gradiente,
        "sfondo": sfondo,
        "opacita": float(richiesta.get("opacita") or 1.0),
        "nota": nota,
        "analisi": misura,
    }


def verifica_frame_finale(
    fotogramma: Any,
    *,
    box: dict[str, Any],
    maschera: Path,
    colore_hex: str,
    rapporto_minimo: float = RAPPORTO_MINIMO,
    scala: int = 96,
) -> dict[str, Any]:
    """Contrasto **misurato sul video esportato**: testo dipinto contro il suo intorno.

    Si individua l'anello di pixel attorno ai glifi e si confronta la sua
    luminanza con quella del colore effettivamente dipinto. È l'unica misura che
    il render non può smentire, perché il render è già avvenuto.
    """
    try:
        import numpy as np
        from PIL import Image
    except Exception:  # pragma: no cover
        return {"misurabile": False, "motivo": "numpy/Pillow non disponibili"}

    x = max(0, int(box.get("x") or 0))
    y = max(0, int(box.get("y") or 0))
    w = max(2, int(box.get("larghezza") or 0))
    h = max(2, int(box.get("altezza") or 0))
    altezza_scala = max(2, int(round(scala * h / max(1, w))))
    try:
        with Image.open(maschera) as immagine:
            alfa = immagine.convert("RGBA").split()[-1]
            piccolo = np.asarray(alfa.crop((x, y, x + w, y + h)).resize((scala, altezza_scala)), dtype=np.uint8)
    except Exception:
        return {"misurabile": False, "motivo": "maschera non leggibile"}
    if int((piccolo > 96).sum()) < 12:
        return {"misurabile": False, "motivo": "maschera vuota"}

    frame = np.asarray(fotogramma, dtype=np.float32)
    if frame.ndim != 3 or frame.shape[2] < 3:
        return {"misurabile": False, "motivo": "fotogramma non RGB"}
    ritaglio = Image.fromarray(frame[:, :, :3].astype(np.uint8)).crop((x, y, x + w, y + h)).resize((scala, altezza_scala))
    rgb = np.asarray(ritaglio, dtype=np.float32)

    def _dilata(maschera: Any, passi: int) -> Any:
        out = maschera.copy()
        for _ in range(max(1, passi)):
            espanso = out.copy()
            espanso[1:, :] |= out[:-1, :]
            espanso[:-1, :] |= out[1:, :]
            espanso[:, 1:] |= out[:, :-1]
            espanso[:, :-1] |= out[:, 1:]
            espanso[1:, 1:] |= out[:-1, :-1]
            espanso[1:, :-1] |= out[:-1, 1:]
            espanso[:-1, 1:] |= out[1:, :-1]
            espanso[:-1, :-1] |= out[1:, 1:]
            out = espanso
        return out

    glifi = piccolo > 96
    anello = _dilata(glifi, 3) & ~glifi
    if int(anello.sum()) < 12:
        return {"misurabile": False, "motivo": "anello di fondo non identificabile"}

    def _lum(colori: Any) -> Any:
        lineare = _linearizza(colori)
        return 0.2126 * lineare[..., 0] + 0.7152 * lineare[..., 1] + 0.0722 * lineare[..., 2]

    dichiarato = tuple(int(colore_hex.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))
    distanza = np.abs(rgb - np.array(dichiarato, dtype=np.float32)).sum(axis=2)
    dipinti = glifi & (distanza < 60)
    colore_testo = float(np.median(_lum(rgb[dipinti]))) if int(dipinti.sum()) >= 8 else luminanza_relativa(dichiarato)

    fondo = _lum(rgb[anello])
    p50 = float(np.percentile(fondo, 50))
    p98 = float(np.percentile(fondo, 98))
    rapporto_mediano = rapporto_contrasto(colore_testo, p50)
    rapporto_p98 = rapporto_contrasto(colore_testo, p98)
    quota = round(float((np.array([rapporto_contrasto(colore_testo, float(v)) for v in fondo[:: max(1, fondo.size // 2000)]]) < rapporto_minimo).mean()), 4)
    if rapporto_p98 >= rapporto_minimo:
        esito = "PASS" if quota <= 0.02 else "WARNING"
    elif rapporto_mediano >= rapporto_minimo:
        esito = "WARNING"
    else:
        esito = "FAIL"
    return {
        "misurabile": True,
        "esito": esito,
        "rapporto_mediano": rapporto_mediano,
        "rapporto_p02": rapporto_p98,
        "quota_sotto_soglia": quota,
        "colore_testo": round(colore_testo, 4),
        "luminanza_fondo_p50": round(p50, 4),
        "luminanza_fondo_p98": round(p98, 4),
        "pixel_anello": int(anello.sum()),
        "box": dict(box),
    }
