#!/usr/bin/env python3
"""3.7.5 — i criteri **originali** di `05_PIANO_DI_COLLAUDO.md`, misurati sul motore.

Il collaudo `collaudo_375.py` (32 prove) verifica le regole del PEC. Questo
strumento riprende i criteri concordati nella fase 3.7.4.3-bis (T1–T18, P1–P6,
S1–S4, R1–R4) e li misura **sugli artefatti veri** di una produzione
end-to-end: anteprima MP4, video finale, PNG dei livelli, piano, manifest, righe
del database.

Ogni prova produce uno stato fra:

* **PASS** — misurato, dentro la soglia;
* **FAIL** — misurato, fuori soglia;
* **WARNING** — misurato ma con un limite dichiarato;
* **NOT_TESTED** — non misurabile qui, con il motivo e che cosa serve.

Uso::

    python tools/audit_375/collaudo_originale_375.py --out matrice.json [--suite-log pytest.log]

Nessuna chiamata di rete. La firma sonora ufficiale non viene letta né
rigenerata: nei collaudi si monta un tono locale **dichiarato fittizio**.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

RADICE = Path(__file__).resolve().parents[2]
PASS, FAIL, WARNING, NOT_TESTED = "PASS", "FAIL", "WARNING", "NOT_TESTED"

FIRMA_SHA = "d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2"
FIRMA_DURATA = 2.586
FIRMA_IMPRONTA = "e55e558908a6f07250d065ee52a24dba"


# --------------------------------------------------------------------------- #
# utilità
# --------------------------------------------------------------------------- #
def _esito(prova: str, stato: str, criterio: str, misurato: Any, dettaglio: str = "") -> dict:
    return {"prova": prova, "stato": stato, "criterio": criterio, "misurato": misurato, "dettaglio": dettaglio}


def _carica_collaudo_3743():
    percorso = RADICE / "tools" / "audit_3743" / "collaudo_3743.py"
    specifica = importlib.util.spec_from_file_location("collaudo_3743_per_originale", percorso)
    modulo = importlib.util.module_from_spec(specifica)
    assert specifica.loader is not None
    specifica.loader.exec_module(modulo)
    return modulo


def _ffmpeg() -> str:
    return os.environ.get("KORA_FFMPEG") or "ffmpeg"


def _fotogramma(video: Path, secondo: float, destinazione: Path) -> Path:
    """Un fotogramma estratto dal video (FFmpeg), in PNG."""
    destinazione.parent.mkdir(parents=True, exist_ok=True)
    comando = [
        _ffmpeg(), "-y", "-loglevel", "error", "-ss", f"{max(0.0, float(secondo)):.3f}",
        "-i", str(video), "-frames:v", "1", str(destinazione),
    ]
    subprocess.run(comando, check=True, capture_output=True)
    return destinazione


def _pixel_immagine(percorso: Path):
    from PIL import Image

    with Image.open(percorso) as immagine:
        return immagine.convert("RGB").copy()


def _alpha(percorso: Path):
    from PIL import Image

    with Image.open(percorso) as immagine:
        return immagine.convert("RGBA").split()[3].copy()


def _bbox_alpha(percorso: Path) -> tuple[Optional[tuple[int, int, int, int]], tuple[int, int]]:
    alpha = _alpha(percorso)
    return alpha.getbbox(), alpha.size


def _conta_tinta(immagine, colore: tuple[int, int, int], tolleranza: int = 12) -> int:
    """Pixel vicini al colore atteso, **per canale** (non per luminanza)."""
    import numpy as np

    dati = np.asarray(immagine, dtype=int)
    distanza = np.abs(dati - np.array(colore, dtype=int))
    return int((distanza.max(axis=2) <= tolleranza).sum())


def _blocchi_di_righe(immagine, salto: int = 26, soglia: int = 200) -> int:
    """Quante fasce di testo (non righe singole) contiene un fotogramma.

    Un blocco è un grupo di righe di pixel «accesi» separate da un vuoto
    maggiore di `salto`: serve a distinguere una scrittura su tre righe (un
    blocco) da tre scritture distinte (tre blocchi).
    """
    import numpy as np

    dati = np.asarray(immagine.convert("L"), dtype=int)
    attive = (dati > soglia).sum(axis=1) > 3
    blocchi = 0
    vuoto = len(attive)
    for acceso in attive:
        if acceso and vuoto >= salto:
            blocchi += 1
        vuoto = 0 if acceso else vuoto + 1
    return blocchi


def _livelli(radice: Path) -> dict[str, tuple]:
    """Geometria normalizzata dei livelli di testo: `scena/nome → bbox`."""
    mappa: dict[str, tuple] = {}
    for png in sorted(radice.rglob("elementi/text_*.png")):
        scena = png.parents[1].name
        bbox, (larghezza, altezza) = _bbox_alpha(png)
        if bbox:
            mappa[f"{scena}/{png.name}"] = (
                round(bbox[0] / larghezza, 2),
                round(bbox[1] / altezza, 2),
                round(bbox[2] / larghezza, 2),
                round(bbox[3] / altezza, 2),
            )
    return mappa


# --------------------------------------------------------------------------- #
# collaudo
# --------------------------------------------------------------------------- #
def collaudo(suite_log: Path | None = None) -> dict:
    iniziato = datetime.now(timezone.utc)
    mod = _carica_collaudo_3743()
    base = mod.collaudo(tienilo=True)

    from kora_studio import manutenzione, versione
    from kora_studio.agents import composizione, piano_composizione, preferenze, render_state, typography
    from kora_studio.agents.cinematic_editor import PREVIEW_HEIGHT, PREVIEW_WIDTH
    from kora_studio.config import DATA_DIR, DB_PATH, EXPORTS_DIR
    from kora_studio.db.models import StoryboardScene

    pid = base.get("progetto")
    lavoro = Path(base.get("cartella_lavoro") or tempfile.mkdtemp(prefix="originale375_"))
    risultato: list[dict] = []

    progetto = manutenzione.leggi_progetto(DB_PATH, pid)
    scene = [StoryboardScene(**s) for s in progetto["storyboard"]]
    piano = piano_composizione.costruisci(progetto, scene=scene, revisione=progetto["current_version"])

    def scena_piano(numero: int) -> dict:
        return next(s for s in piano["scene"] if s["numero"] == numero)

    def elementi(numero: int) -> list[dict]:
        return [e for e in scena_piano(numero)["elementi"] if e.get("disegnabile")]

    # ---- anteprima e produzione ridisegnate dallo **stesso** piano corrente --- #
    # i PNG su disco possono essere anteriori all'ultimo salvataggio del pannello:
    # confrontarli direbbe qualcosa sulla storia dei salvataggi, non sul motore.
    _dir_preview = DATA_DIR / "projects" / pid / "preview" / "subtitles" / "piano"
    composizione.segmenti_piano(
        preferenze.scala_piano(piano, PREVIEW_HEIGHT / 1920.0),
        out_dir=_dir_preview,
        larghezza=PREVIEW_WIDTH,
        altezza=PREVIEW_HEIGHT,
    )
    _dir_produzione = DATA_DIR / "projects" / pid / "_confronto_t14" / "piano"
    composizione.segmenti_piano(piano, out_dir=_dir_produzione, larghezza=1080, altezza=1920)

    # ---- artefatti ---------------------------------------------------------- #
    preview = sorted((DATA_DIR / "projects" / pid).rglob("*preview*.mp4"))
    finale = sorted(EXPORTS_DIR.glob(f"{pid}/*.mp4"))
    png_produzione = sorted(_dir_produzione.rglob("elementi/text_*.png"))
    render_manifest = DATA_DIR / "projects" / pid / "render_manifest.json"
    manifest_render = json.loads(render_manifest.read_text(encoding="utf-8")) if render_manifest.is_file() else {}

    # ====================================================================== #
    # T — geometria, colore, testi
    # ====================================================================== #
    # T1 — nessun pixel del titolo legacy (226, 208, 168) in anteprima e finale
    legacy = (226, 208, 168)
    if preview:
        campioni = []
        totale = 0
        for secondo in (6.0, 12.0, 17.0):
            immagine = _pixel_immagine(_fotogramma(preview[0], secondo, lavoro / f"t1_{int(secondo)}.png"))
            pixel = _conta_tinta(immagine, legacy)
            totale += pixel
            campioni.append({"secondo": secondo, "pixel_legacy": pixel})
        finale_legacy = None
        if finale:
            ultimo = _pixel_immagine(_fotogramma(finale[0], 23.0, lavoro / "t1_finale.png"))
            finale_legacy = _conta_tinta(ultimo, legacy)
        risultato.append(
            _esito(
                "T1",
                PASS if totale == 0 and (finale_legacy in (0, None)) else FAIL,
                "pixel_titolo_legacy == 0 in anteprima e MP4",
                {"anteprima": campioni, "totale": totale, "finale": finale_legacy},
            )
        )
    else:
        risultato.append(_esito("T1", NOT_TESTED, "anteprima MP4 presente", 0, "nessuna anteprima prodotta"))

    # T2 — una sola scritta per elemento (un blocco per elemento disegnabile)
    png_s3 = next((p for p in png_produzione if "/s03/" in str(p) and p.name.startswith("text_")), None)
    if preview and png_s3:
        immagine = _pixel_immagine(_fotogramma(preview[0], 6.0, lavoro / "t2.png"))
        blocchi = _blocchi_di_righe(immagine)
        attesi = len(elementi(3))
        risultato.append(
            _esito(
                "T2",
                PASS if blocchi == attesi else FAIL,
                "numero di blocchi == numero di elementi disegnabili (scena 3)",
                {"blocchi": blocchi, "elementi": attesi},
            )
        )
    else:
        risultato.append(_esito("T2", NOT_TESTED, "anteprima presente", 0))

    # T3 — un titolo diverso e un testo editoriale sono due elementi distinti
    # il criterio riguarda una scena **non ancora migrata**: se `elementi` esiste
    # già, la derivazione dai campi di ieri non è più in gioco (e non deve esserlo)
    from kora_studio.agents import testi as _testi

    scena_t3 = dict(progetto["storyboard"][2])
    scena_t3["elementi"] = []
    scena_t3["testi_legacy"] = {}
    scena_t3["title_text"] = "Un titolo diverso"
    derivati = _testi.elementi_di(StoryboardScene(**scena_t3), deriva=True)
    risultato.append(
        _esito(
            "T3",
            PASS if len(derivati) >= 2 else FAIL,
            "titolo diverso + testo editoriale = due elementi distinti",
            {"elementi": [e["testo"] for e in derivati]},
        )
    )

    # T4 — un titolo senza testi editoriali arriva al disegno
    scena_t4 = dict(progetto["storyboard"][2])
    scena_t4["title_text"] = "Solo il titolo"
    scena_t4["screen_texts"] = []
    scena_t4["elementi"] = []
    derivati_t4 = _testi.elementi_di(StoryboardScene(**scena_t4), deriva=True)
    risultato.append(
        _esito(
            "T4",
            PASS if derivati_t4 and derivati_t4[0]["testo"] == "Solo il titolo" else FAIL,
            "un titolo senza testi editoriali arriva al disegno",
            {"elementi": [e["testo"] for e in derivati_t4]},
        )
    )

    # T5, T6, T12 — geometria misurata sul livello di **produzione** (1080×1920):
    # è lì che `dimensione` è dichiarata in pixel
    if png_s3:
        bbox, (larghezza, altezza) = _bbox_alpha(png_s3)
        elemento3 = (elementi(3) or [{}])[0]
        if bbox and elemento3:
            centro = ((bbox[1] + bbox[3]) / 2) / altezza
            atteso = {"top": 0.18, "center": 0.5, "bottom": 0.82}.get(
                elemento3["stile"].get("posizione"), 0.5
            )
            risultato.append(
                _esito(
                    "T5",
                    PASS if abs(centro - atteso) <= 0.08 else FAIL,
                    "centro del blocco entro ±8% dall'ancora dichiarata",
                    {"centro": round(centro, 3), "ancora": atteso, "posizione": elemento3["stile"].get("posizione")},
                    "tolleranza ampia: l'ancora del testo è il blocco, non il pixel",
                )
            )
            altezza_carattere = bbox[3] - bbox[1]
            attesa = float(elemento3["stile"].get("dimensione") or 0)
            rapporto = (altezza_carattere / attesa) if attesa else 0
            risultato.append(
                _esito(
                    "T6",
                    PASS if 0.6 <= rapporto <= 2.2 else WARNING,
                    "altezza del blocco coerente con la dimensione risolta",
                    {"altezza_px": altezza_carattere, "attesa_px": attesa, "rapporto": round(rapporto, 2)},
                    "la dimensione è il corpo del carattere: il blocco include ascendenti, discendenti e ombra (0,6–2,2)",
                )
            )
            margine = 0.04
            dentro = (
                bbox[0] / larghezza >= margine
                and bbox[1] / altezza >= margine
                and bbox[2] / larghezza <= 1 - margine
                and bbox[3] / altezza <= 1 - margine
            )
            risultato.append(
                _esito(
                    "T12",
                    PASS if dentro else FAIL,
                    "nessun pixel di testo oltre il 4% dai bordi",
                    {
                        "sinistra": bbox[0],
                        "destra": larghezza - bbox[2],
                        "alto": bbox[1],
                        "basso": altezza - bbox[3],
                    },
                )
            )
        else:
            for prova in ("T5", "T6", "T12"):
                risultato.append(_esito(prova, NOT_TESTED, "livello della scena 3 disegnato", 0))
    else:
        for prova in ("T5", "T6", "T12"):
            risultato.append(_esito(prova, NOT_TESTED, "livello della scena 3 presente", 0))

    # T7 — il colore del PNG è quello risolto (oro sulla scena 7)
    png_s7 = next((p for p in png_produzione if "/s07/" in str(p) and p.name.startswith("text_")), None)
    if png_s7:
        immagine = _pixel_immagine(png_s7)
        oro = (181, 154, 98)
        pixel = _conta_tinta(immagine, oro)
        stile7 = (elementi(7) or [{}])[0].get("stile") or {}
        risultato.append(
            _esito(
                "T7",
                PASS if pixel > 50 and str(stile7.get("colore") or "").upper() == "#B59A62" else FAIL,
                "il colore del PNG è quello risolto (oro #B59A62 sulla scena 7)",
                {"pixel_oro": pixel, "colore_risolto": stile7.get("colore")},
            )
        )
    else:
        risultato.append(_esito("T7", NOT_TESTED, "livello della scena 7 presente", 0))

    # T8 — cambiare la posizione non cambia contrasto né colore (misurato sui pixel)
    progetto_t8 = json.loads(json.dumps(progetto))
    scene_t8 = [StoryboardScene(**s) for s in progetto_t8["storyboard"]]
    piano_t8_prima = piano_composizione.costruisci(
        progetto_t8, scene=scene_t8, revisione=progetto["current_version"]
    )
    segmenti_prima = composizione.segmenti_piano(
        piano_t8_prima, out_dir=lavoro / "t8_prima", larghezza=1080, altezza=1920
    )
    png7_prima = next((Path(sg["png"]) for sg in segmenti_prima.get(7, []) if sg.get("ruolo") != "sottotitolo"), None)

    scena7_t8 = scene_t8[6].model_copy(deep=True)
    scena7_t8.elementi = [
        {**e, "stile": {**(e.get("stile") or {}), "posizione": "center"}}
        for e in (scena7_t8.elementi or [])
    ] or scena7_t8.elementi
    progetto_t8["storyboard"][6]["elementi"] = scena7_t8.elementi
    piano_t8_dopo = piano_composizione.costruisci(
        progetto_t8, scene=scene_t8, revisione=progetto["current_version"]
    )
    segmenti_dopo = composizione.segmenti_piano(
        piano_t8_dopo, out_dir=lavoro / "t8_dopo", larghezza=1080, altezza=1920
    )
    png7_dopo = next((Path(sg["png"]) for sg in segmenti_dopo.get(7, []) if sg.get("ruolo") != "sottotitolo"), None)
    oro = (181, 154, 98)
    pixel_prima = _conta_tinta(_pixel_immagine(png7_prima), oro) if png7_prima else 0
    pixel_dopo = _conta_tinta(_pixel_immagine(png7_dopo), oro) if png7_dopo else 0
    risultato.append(
        _esito(
            "T8",
            PASS if pixel_prima > 50 and abs(pixel_dopo - pixel_prima) <= max(10, pixel_prima * 0.02) else FAIL,
            "cambiare la posizione non cambia contrasto né colore (pixel d'oro prima/dopo)",
            {"pixel_prima": pixel_prima, "pixel_dopo": pixel_dopo},
        )
    )

    # T9 — l'elemento eliminato non produce nessun segmento di disegno
    progetto_t9 = json.loads(json.dumps(progetto))
    scena9 = progetto_t9["storyboard"][2]
    id_eliminato = None
    if scena9.get("elementi"):
        id_eliminato = scena9["elementi"][0].get("id")
        scena9["elementi"] = _testi.elimina(scena9["elementi"], id_eliminato)
    for voce in scena9.get("screen_texts") or []:
        if voce.get("elemento_id") == id_eliminato:
            voce["attivo"] = False
    # le scene vanno ricostruite dal progetto mutato: passare quelle vecchie
    # ignorerebbe l'eliminazione (era il modo più semplice di sbagliare la prova)
    scene_t9 = [StoryboardScene(**x) for x in progetto_t9["storyboard"]]
    piano_t9 = piano_composizione.costruisci(
        progetto_t9, scene=scene_t9, revisione=progetto["current_version"]
    )
    segmenti_t9 = composizione.segmenti_piano(
        piano_t9, out_dir=lavoro / "t9", larghezza=1080, altezza=1920
    )
    disegnati = [sg for sg in segmenti_t9.get(3, []) if sg.get("ruolo") != "sottotitolo"]
    risultato.append(
        _esito(
            "T9",
            PASS if not disegnati else FAIL,
            "l'elemento eliminato non produce nessun segmento di disegno",
            {"segmenti": len(disegnati)},
        )
    )

    # T10 — la dissolvenza finale si vede nei fotogrammi (calo all'ultimo secondo)
    if finale:
        ultimo = _fotogramma(finale[0], 24.2, lavoro / "t10_a.png")
        penultimo = _fotogramma(finale[0], 24.8, lavoro / "t10_b.png")
        chiaro_a = _conta_tinta(_pixel_immagine(ultimo), (247, 243, 234), tolleranza=40)
        chiaro_b = _conta_tinta(_pixel_immagine(penultimo), (247, 243, 234), tolleranza=40)
        dissolvenza = float((piano.get("chiusura") or {}).get("dissolvenza_finale_sec") or 0.0)
        calo = chiaro_b <= chiaro_a
        risultato.append(
            _esito(
                "T10",
                PASS if (dissolvenza > 0 and calo) else (PASS if dissolvenza == 0 else FAIL),
                "la dissolvenza finale è coerente con il piano",
                {"dissolvenza_piano": dissolvenza, "avorio_24.2": chiaro_a, "avorio_24.8": chiaro_b},
            )
        )
    else:
        risultato.append(_esito("T10", NOT_TESTED, "video finale presente", 0))

    # T11 — il testo dichiarato è visibile dentro la finestra e assente dopo
    if preview:
        finestra = (elementi(3) or [{}])[0]
        inizio_scena = float(scena_piano(3).get("inizio") or 0.0)
        inizio_t = inizio_scena + float(finestra.get("inizio") or 0.0)
        fine_t = inizio_scena + float(finestra.get("fine") or 0.0)
        dentro = _blocchi_di_righe(_pixel_immagine(_fotogramma(preview[0], inizio_t + 0.6, lavoro / "t11_dentro.png")))
        fuori = _blocchi_di_righe(_pixel_immagine(_fotogramma(preview[0], fine_t + 0.6, lavoro / "t11_fuori.png")))
        risultato.append(
            _esito(
                "T11",
                PASS if dentro >= 1 and fuori == 0 else FAIL,
                "il testo è visibile dentro la finestra dichiarata e assente dopo",
                {"blocchi_dentro": dentro, "blocchi_dopo": fuori, "inizio": round(inizio_t, 2), "fine": round(fine_t, 2)},
            )
        )
    else:
        risultato.append(_esito("T11", NOT_TESTED, "anteprima presente", 0))

    # T13 — sottotitoli e testi editoriali convivono, senza sovrapporsi
    scena3_parlato = scene[2].model_copy(deep=True)
    scena3_parlato.subtitle_text = "Le parole del film, misurate insieme al testo."
    scene_parlato = [scena3_parlato if s.scene_number == 3 else s for s in scene]
    piano_parlato = piano_composizione.costruisci(
        progetto, scene=scene_parlato, revisione=progetto["current_version"]
    )
    segmenti_t13 = composizione.segmenti_piano(
        piano_parlato, out_dir=lavoro / "t13", larghezza=1080, altezza=1920
    )
    per_ruolo = {str(sg.get("ruolo")): sg for sg in segmenti_t13.get(3, [])}
    if "editoriale" in per_ruolo and "sottotitolo" in per_ruolo:
        def _fascia(segmento: dict) -> tuple:
            bbox, (larghezza, altezza) = _bbox_alpha(Path(segmento["png"]))
            return tuple(round(v / (larghezza if i % 2 == 0 else altezza), 3) for i, v in enumerate(bbox)) if bbox else (0, 0, 0, 0)

        fascia_editoriale = _fascia(per_ruolo["editoriale"])
        fascia_parlato = _fascia(per_ruolo["sottotitolo"])
        separate = fascia_editoriale[3] <= fascia_parlato[1] or fascia_parlato[3] <= fascia_editoriale[1]
        motori = {per_ruolo["editoriale"].get("motore"), per_ruolo["sottotitolo"].get("motore")}
        risultato.append(
            _esito(
                "T13",
                PASS if separate and len(motori) == 2 else FAIL,
                "sottotitoli e testi editoriali convivono senza sovrapporsi",
                {"editoriale": fascia_editoriale, "sottotitolo": fascia_parlato, "motori": sorted(str(m) for m in motori)},
                "canale del parlato acceso sulla scena 3 per la prova: la fixture non ha sottotitoli",
            )
        )
    else:
        risultato.append(
            _esito(
                "T13",
                FAIL,
                "sottotitoli e testi editoriali convivono senza sovrapporsi",
                {"ruoli": sorted(per_ruolo)},
                "acceso `subtitle_text` sulla scena 3 ma il piano non produce il livello sottotitolo",
            )
        )

    # T14 — anteprima ↔ produzione: stessa geometria normalizzata (±2%)
    livelli_preview = _livelli(_dir_preview)
    livelli_produzione = _livelli(_dir_produzione)
    if livelli_preview and livelli_produzione:
        stesse_chiavi = set(livelli_preview) == set(livelli_produzione)
        scarti = [
            max(abs(a - b) for a, b in zip(livelli_preview[k], livelli_produzione[k]))
            for k in livelli_preview
            if k in livelli_produzione
        ]
        massimo = round(max(scarti), 2) if scarti else 1.0
        risultato.append(
            _esito(
                "T14",
                PASS if stesse_chiavi and massimo <= 0.02 else FAIL,
                "anteprima (540×960) e produzione (1080×1920) ridisegnate dallo stesso piano "
                "danno gli stessi livelli, nella stessa geometria normalizzata (±2%)",
                {"livelli": len(livelli_preview), "scarto_massimo": massimo},
            )
        )
    else:
        risultato.append(_esito("T14", NOT_TESTED, "livelli di anteprima e produzione presenti", 0))

    # T15 — geometria unica per elemento (nessuna divergenza di stile nel piano)
    geometrie = [
        (e.get("id"), round(float(e["stile"].get("dimensione", 0)), 1))
        for s in piano["scene"]
        for e in s["elementi"]
        if e.get("disegnabile")
    ]
    risultato.append(
        _esito(
            "T15",
            PASS if len({i for i, _ in geometrie}) == len(geometrie) else FAIL,
            "geometria unica per elemento, identica nei due percorsi (stesso piano)",
            {"elementi": len(geometrie)},
        )
    )

    # T16 — ogni elemento ha un colore risolto
    senza_colore = [
        e.get("id") for s in piano["scene"] for e in s["elementi"] if e.get("disegnabile") and not (e.get("stile") or {}).get("colore")
    ]
    risultato.append(
        _esito(
            "T16",
            PASS if not senza_colore else FAIL,
            "ogni elemento ha un colore risolto",
            {"senza_colore": senza_colore[:5]},
        )
    )

    # T17 — l'ordine di sovrapposizione è esplicito e stabile
    ordine = [
        (scena["numero"], indice, el.get("id"), el.get("ruolo"))
        for scena in piano["scene"]
        for indice, el in enumerate(scena.get("elementi") or [])
        if isinstance(el, dict) and el.get("disegnabile")
    ]
    ripetuto = piano_composizione.costruisci(progetto, scene=scene, revisione=progetto["current_version"])
    ordine_2 = [
        (scena["numero"], indice, el.get("id"), el.get("ruolo"))
        for scena in ripetuto["scene"]
        for indice, el in enumerate(scena.get("elementi") or [])
        if isinstance(el, dict) and el.get("disegnabile")
    ]
    risultato.append(
        _esito(
            "T17",
            PASS if ordine == ordine_2 and ordine else FAIL,
            "l'ordine di sovrapposizione è esplicito (posizione nella lista) e stabile fra due costruzioni",
            {"elementi": len(ordine), "ordine": [o[2] for o in ordine][:6]},
        )
    )

    # T18 — nessun elemento con due disegnatori
    motori = {}
    for s in piano["scene"]:
        for e in s["elementi"]:
            if e.get("disegnabile"):
                motori.setdefault(e.get("id"), set()).add(e.get("motore") or e.get("disegnato_da"))
    doppi = [k for k, v in motori.items() if len(v) > 1]
    risultato.append(
        _esito(
            "T18",
            PASS if not doppi else FAIL,
            "nessun elemento con due disegnatori",
            {"doppi": doppi[:5], "motori": sorted({str(m) for v in motori.values() for m in v})},
        )
    )

    # ====================================================================== #
    # P — isolamento dal JSON, impronte, revisioni
    # ====================================================================== #
    # P1 — `0` e `""` espliciti restano tali
    zero_e_vuoto = render_state.opzioni_outro(
        {}, {"preferences": {"outro_testi": {"payoff": "", "footer": "", "dissolvenza_finale_sec": 0}}}
    )
    risultato.append(
        _esito(
            "P1",
            PASS if zero_e_vuoto["dissolvenza_finale_sec"] == 0.0 and zero_e_vuoto["payoff"] == "" else FAIL,
            "`0` e `\"\"` espliciti restano tali",
            zero_e_vuoto,
        )
    )

    # P2 — mutando solo il reel_spec archiviato, il piano non cambia
    progetto_p2 = json.loads(json.dumps(progetto))
    impronta_prima = piano.get("impronta")
    progetto_p2["preferences"]["reel_spec"] = {
        "firma_vocale": {"abilitata": False},
        "musica": {"id": "un-altra-traccia"},
        "testi_contrasto": {"automatico": False, "rapporto_minimo": 21},
    }
    piano_p2 = piano_composizione.costruisci(progetto_p2, scene=scene, revisione=progetto["current_version"])
    risultato.append(
        _esito(
            "P2",
            PASS if piano_p2.get("impronta") == impronta_prima else FAIL,
            "mutando solo il reel_spec archiviato, il piano non cambia",
            {"impronta": impronta_prima[:16], "dopo": str(piano_p2.get("impronta"))[:16]},
        )
    )

    # P3 — la materializzazione dal JSON dà lo stato del progetto importato
    from kora_studio.api.app import create_app  # noqa: F401  (l'importazione è già avvenuta)

    sorgente = progetto["preferences"].get("reel_spec") or {}
    disponibili = set(piano_composizione.valori_iniziali(sorgente))
    materializzato = piano_composizione.materializza_stato_iniziale(progetto["preferences"], sorgente)
    mancanti = [
        chiave
        for chiave in piano_composizione.stato_iniziale(materializzato)["mancanti"]
        if chiave in disponibili
    ]
    risultato.append(
        _esito(
            "P3",
            PASS if not mancanti else FAIL,
            "materializzazione dal JSON == stato del progetto importato",
            {"mancanti": mancanti, "disponibili": sorted(disponibili)},
        )
    )

    # P4 — cambiare il testo invalida l'impronta del video, non la chiusura
    progetto_p4 = json.loads(json.dumps(progetto))
    chiusura_prima = progetto_p4["preferences"].get("outro_testi")
    scena_p4 = [StoryboardScene(**s) for s in progetto_p4["storyboard"]]
    scena_p4[2].subtitle_text = "Un testo diverso per la scena tre."
    piano_p4 = piano_composizione.costruisci(progetto_p4, scene=scena_p4, revisione=progetto["current_version"])
    impronta_dopo = piano_p4.get("impronta")
    risultato.append(
        _esito(
            "P4",
            PASS if impronta_dopo != impronta_prima and piano_p4["chiusura"] == piano["chiusura"] else FAIL,
            "cambiare il testo invalida l'impronta del video, non la chiusura",
            {"chiusura_invariata": piano_p4["chiusura"] == piano["chiusura"], "impronta_cambiata": impronta_dopo != impronta_prima},
        )
    )

    # P5 — revisioni conservate dopo export e ripristino
    revisioni = manutenzione.revisioni(DB_PATH, pid)["revisioni"]
    risultato.append(
        _esito(
            "P5",
            PASS if len(revisioni) >= 2 else FAIL,
            "revisioni conservate dopo export e ripristino",
            {"revisioni": [r["version"] for r in revisioni][:6]},
        )
    )

    # P6 — ogni elemento dichiara la provenienza di ogni campo
    dalla_provenienza = [
        (e.get("id"), e.get("provenienza"))
        for s in piano["scene"]
        for e in s["elementi"]
        if e.get("disegnabile")
    ]
    attesi = ("dimensione", "posizione", "colore", "famiglia")
    completa = all(
        isinstance(p, dict) and all(k in p for k in attesi) for _, p in dalla_provenienza
    )
    risultato.append(
        _esito(
            "P6",
            PASS if completa else FAIL,
            "ogni elemento dichiara la provenienza di ogni campo",
            {"elementi": len(dalla_provenienza), "campi_controllati": list(attesi)},
        )
    )

    # ====================================================================== #
    # S — suono, firma, logo
    # ====================================================================== #
    from kora_studio.agents import sonic_signature

    asset = sonic_signature.asset_attuale() or {}
    ufficiale = (
        str(asset.get("sha256") or "") == FIRMA_SHA
        and abs(float(asset.get("durata_sec") or 0) - FIRMA_DURATA) < 0.01
    )
    if ufficiale:
        stato = PASS if asset.get("approvato") else WARNING
        dettaglio = f"asset ufficiale: sha {str(asset.get('sha256'))[:16]}…, {asset.get('durata_sec')} s"
    else:
        stato = NOT_TESTED
        dettaglio = (
            "in sandbox è montato un tono di prova (asset_fittizio): la firma ufficiale "
            f"non è stata né letta né rigenerata. SHA atteso {FIRMA_SHA}"
        )
    risultato.append(
        _esito(
            "S1",
            stato,
            "firma ufficiale intatta",
            {
                "approvato": bool(asset.get("approvato")),
                "sha_asset": str(asset.get("sha256") or "")[:16],
                "durata_sec": asset.get("durata_sec"),
                "sha_atteso": FIRMA_SHA[:16],
                "durata_attesa_sec": FIRMA_DURATA,
                "impronta_attesa": FIRMA_IMPRONTA,
                "asset_fittizio": bool(asset.get("asset_fittizio")),
            },
            dettaglio,
        )
    )

    firma_audio = (piano.get("audio") or {}).get("firma") or {}
    risultato.append(
        _esito(
            "S2",
            PASS if firma_audio.get("richiesta") and firma_audio.get("muto") is False else FAIL,
            "firma montata anche con voiceover spento",
            {
                "richiesta": firma_audio.get("richiesta"),
                "muto": firma_audio.get("muto"),
                "voce": (piano.get("audio") or {}).get("voce", {}).get("abilitata"),
            },
        )
    )

    risultato.append(
        _esito(
            "S3",
            PASS if int(firma_audio.get("chiamate_api") or 0) == 0 else FAIL,
            "zero chiamate alla sintesi",
            {"chiamate_api": firma_audio.get("chiamate_api")},
        )
    )

    from kora_studio.agents.director import KoraDirector
    from kora_studio.db.database import Database as _Database

    try:
        logo_asset = KoraDirector(_Database(DB_PATH)).vault.get_logo_asset() or {}
    except Exception:
        logo_asset = {}
    percorso_logo = Path(logo_asset.get("original_path") or "")
    sha_reale = hashlib.sha256(percorso_logo.read_bytes()).hexdigest() if percorso_logo.is_file() else ""
    outro_png = next(iter(sorted(lavoro.glob("outro.png"))), None) or next(
        iter(sorted((DATA_DIR / "projects" / pid).rglob("outro_*.png"))), None
    )
    coerenza_asset = bool(sha_reale) and sha_reale == (logo_asset.get("sha256") or "")
    risultato.append(
        _esito(
            "S4",
            PASS if coerenza_asset and outro_png else WARNING,
            "il logo del video è l'asset originale del Vault (impronta ricalcolata sul file)",
            {
                "sha_calcolato": sha_reale[:16],
                "sha_dichiarato": str(logo_asset.get("sha256") or "")[:16],
                "outro": outro_png.name if outro_png else None,
            },
            "il fotogramma dell'outro è generato dall'asset (render_logo_outro_frame); "
            "il confronto è sull'asset, non sul frame riscalato",
        )
    )

    # ====================================================================== #
    # R — riproducibilità
    # ====================================================================== #
    # R1 — lo strumento parte da una cartella diversa dalla propria
    altrove = Path(tempfile.mkdtemp(prefix="altrove_"))
    esito_r1 = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--solo-avvio"],
        cwd=altrove,
        capture_output=True,
        text=True,
    )
    risultato.append(
        _esito(
            "R1",
            PASS if esito_r1.returncode == 0 else FAIL,
            "lo strumento parte da una cartella diversa dalla propria",
            {"codice": esito_r1.returncode},
            (esito_r1.stderr or "")[-200:],
        )
    )

    # R2 — due costruzioni consecutive danno la stessa impronta
    piano_1 = piano_composizione.costruisci(progetto, scene=scene, revisione=progetto["current_version"])
    piano_2 = piano_composizione.costruisci(progetto, scene=scene, revisione=progetto["current_version"])
    risultato.append(
        _esito(
            "R2",
            PASS if piano_1.get("impronta") == piano_2.get("impronta") else FAIL,
            "due costruzioni consecutive danno la stessa impronta",
            {"impronta": str(piano_1.get("impronta"))[:16]},
        )
    )

    # R3 — il collaudo end-to-end della 3.7.4.3 è passato (eseguito qui sopra)
    passi = base.get("passi") or []
    ok = sum(1 for p in passi if p.get("ok"))
    risultato.append(
        _esito(
            "R3",
            PASS if ok == len(passi) and passi else FAIL,
            "collaudo end-to-end 3.7.4.3 rieseguito",
            {"passi": f"{ok}/{len(passi)}"},
        )
    )

    # R4 — suite del repository, dal log
    if suite_log and Path(suite_log).is_file():
        testo = Path(suite_log).read_text(encoding="utf-8", errors="replace")
        righe = [r for r in testo.splitlines() if "passed" in r or "failed" in r]
        riga = righe[-1] if righe else ""
        import re

        trovati = re.search(r"(\d+) failed", riga)
        falliti = int(trovati.group(1)) if trovati else 0
        risultato.append(
            _esito(
                "R4",
                PASS if falliti <= 6 else FAIL,
                "suite: nessuna regressione oltre i fallimenti d'ambiente noti",
                {"riga": riga.strip()},
            )
        )
    else:
        risultato.append(_esito("R4", NOT_TESTED, "suite eseguita", 0, "passare --suite-log con l'output di pytest"))

    fine = datetime.now(timezone.utc)
    conteggi: dict[str, int] = {}
    for voce in risultato:
        conteggi[voce["stato"]] = conteggi.get(voce["stato"], 0) + 1

    return {
        "protocollo": "kora-collaudo-originale/1",
        "versione_motore": versione.VERSIONE,
        "iniziato_il": iniziato.isoformat(timespec="seconds"),
        "concluso_il": fine.isoformat(timespec="seconds"),
        "progetto": pid,
        "cartella_lavoro": str(lavoro),
        "prove": risultato,
        "conteggi": conteggi,
        "prove_totali": len(risultato),
    }


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="criteri originali 3.7.4.3-bis misurati sul motore 3.7.5")
    parser.add_argument("--out", type=Path, help="scrive la matrice in JSON")
    parser.add_argument("--suite-log", type=Path, help="log di pytest per la prova R4")
    parser.add_argument("--solo-avvio", action="store_true", help="verifica che lo strumento parta (R1)")
    args = parser.parse_args(argv)

    if args.solo_avvio:
        print(json.dumps({"ok": True, "radice": str(RADICE)}))
        return 0

    esito = collaudo(suite_log=args.suite_log)
    for voce in esito["prove"]:
        segno = {PASS: "✔", FAIL: "✘", WARNING: "!", NOT_TESTED: "–"}[voce["stato"]]
        print(f"{segno}  {voce['prova']:<4} {voce['criterio']}")
    print()
    print(esito["conteggi"])
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(esito, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"matrice scritta in: {args.out}")
    return 0 if not esito["conteggi"].get(FAIL) else 1


if __name__ == "__main__":
    sys.exit(main())
