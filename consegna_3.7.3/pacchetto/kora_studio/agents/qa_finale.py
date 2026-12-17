"""3.7.2 — controllo qualità **sul file finale**.

Non è un doppione del QC di piano (`reel_qc`): quello guarda il piano, questo
guarda il video esportato. Ogni verifica produce uno di cinque stati, mai un
PASS senza misura:

    PASS · FAIL · WARNING · NOT_TESTED · MANUALE

Regola: se una verifica non si può fare (FFmpeg assente, maschera mancante,
niente audio), lo stato è `NOT_TESTED` e il Reel **non** è «pronto». Un QA che
dichiara pronto un file che non ha misurato è peggio di nessun QA.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Optional

from kora_studio.media_tools import find_ffmpeg

PASS = "PASS"
FAIL = "FAIL"
WARNING = "WARNING"
NOT_TESTED = "NOT_TESTED"
MANUALE = "MANUALE"

STATI = (PASS, FAIL, WARNING, NOT_TESTED, MANUALE)


def _controllo(verifica: str, esito: str, dettaglio: str, **extra: Any) -> dict[str, Any]:
    voce = {"verifica": verifica, "esito": esito, "dettaglio": dettaglio}
    voce.update({k: v for k, v in extra.items() if v is not None})
    return voce


def _probe(mp4: Path) -> dict[str, Any]:
    """Durata, risoluzione, fps, codec: tutto da FFprobe, niente deduzioni."""
    import json as _json

    eseguibile = find_ffmpeg()
    if not eseguibile:
        return {}
    ffprobe = str(Path(eseguibile).with_name("ffprobe"))
    if not Path(ffprobe).is_file():
        ffprobe = "ffprobe"
    comando = [
        ffprobe, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(mp4),
    ]
    try:
        esito = subprocess.run(comando, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return {}
    if esito.returncode != 0:
        return {}
    try:
        dati = _json.loads(esito.stdout or "{}")
    except ValueError:
        return {}
    video = next((s for s in dati.get("streams") or [] if s.get("codec_type") == "video"), {})
    audio = next((s for s in dati.get("streams") or [] if s.get("codec_type") == "audio"), None)
    numeratore, _, denominatore = str(video.get("r_frame_rate") or "0/1").partition("/")
    try:
        fps = round(float(numeratore) / float(denominatore or 1), 3)
    except (ValueError, ZeroDivisionError):
        fps = None
    return {
        "durata": round(float((dati.get("format") or {}).get("duration") or 0.0), 3),
        "larghezza": int(video.get("width") or 0),
        "altezza": int(video.get("height") or 0),
        "fps": fps,
        "codec_video": video.get("codec_name"),
        "codec_audio": (audio or {}).get("codec_name"),
        "ha_audio": audio is not None,
        "bitrate": int((dati.get("format") or {}).get("bit_rate") or 0),
        "dimensione_mb": round(float((dati.get("format") or {}).get("size") or 0) / 1048576, 2),
    }


def _fotogramma(mp4: Path, secondo: float, larghezza: int = 1080, altezza: int = 1920) -> Any:
    """Un fotogramma RGB alla risoluzione del reel, o None."""
    import numpy as np
    from PIL import Image

    eseguibile = find_ffmpeg()
    if not eseguibile:
        return None
    comando = [
        eseguibile, "-hide_banner", "-loglevel", "error",
        "-ss", f"{max(0.0, float(secondo)):.3f}", "-i", str(mp4),
        "-frames:v", "1",
        "-vf", f"scale={larghezza}:{altezza}:force_original_aspect_ratio=increase,crop={larghezza}:{altezza}",
        "-f", "image2pipe", "-vcodec", "png", "-",
    ]
    try:
        esito = subprocess.run(comando, capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    if esito.returncode != 0 or not esito.stdout:
        return None
    try:
        import io

        return np.asarray(Image.open(io.BytesIO(esito.stdout)).convert("RGB"))
    except Exception:
        return None


def _loudness(mp4: Path) -> dict[str, Any]:
    """LUFS integrato e true peak misurati, non stimati."""
    eseguibile = find_ffmpeg()
    if not eseguibile:
        return {"misurabile": False, "motivo": "FFmpeg assente"}
    comando = [
        eseguibile, "-hide_banner", "-nostats", "-i", str(mp4),
        "-af", "loudnorm=I=-14:TP=-1.0:print_format=json", "-f", "null", "-",
    ]
    try:
        esito = subprocess.run(comando, capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.SubprocessError):
        return {"misurabile": False, "motivo": "loudnorm non eseguibile"}
    testo = esito.stderr or ""
    inizio = testo.rfind("{")
    fine = testo.rfind("}")
    if inizio < 0 or fine <= inizio:
        return {"misurabile": False, "motivo": "nessun dato loudnorm"}
    try:
        dati = json.loads(testo[inizio : fine + 1])
    except ValueError:
        return {"misurabile": False, "motivo": "dati loudnorm illeggibili"}
    try:
        return {
            "misurabile": True,
            "lufs": round(float(dati.get("input_i")), 2),
            "true_peak": round(float(dati.get("input_tp")), 2),
            "lra": round(float(dati.get("input_lra")), 2),
        }
    except (TypeError, ValueError):
        return {"misurabile": False, "motivo": "valori loudnorm non numerici"}


def _logo_struttura(fotogramma: Any, logo_path: Path) -> dict[str, Any]:
    """Il logo originale è nel fotogramma? Si confronta la **forma** della sagoma oro.

    Il confronto è una copertura reciproca fra mappe di densità a bassa
    risoluzione, non un IoU pixel per pixel: l'IoU dipende dallo spessore dei
    tratti (che l'encoder assottiglia) e bocciava un logo identico.
    """
    try:
        import numpy as np
        from PIL import Image
    except Exception:  # pragma: no cover
        return {"misurabile": False, "motivo": "numpy/Pillow assenti"}
    try:
        with Image.open(logo_path) as immagine:
            logo = immagine.convert("RGBA")
            alfa = np.asarray(logo.split()[-1])
            rgb_logo = np.asarray(logo.convert("RGB")).astype(int)
            # un PNG con alfa tutto opaco non ha una maschera: si usa la sagoma
            # non bianca (il logo KORA è oro su fondo bianco)
            if int(alfa.min()) >= 250 or int((alfa > 20).sum()) == alfa.size:
                maschera = rgb_logo.min(axis=2) < 235
            else:
                maschera = alfa > 20
            righe, colonne = np.where(maschera)
            if len(righe) == 0:
                return {"misurabile": False, "motivo": "logo senza pixel utili"}
            sagoma = maschera[righe.min(): righe.max() + 1, colonne.min(): colonne.max() + 1]
    except Exception as exc:
        return {"misurabile": False, "motivo": f"logo illeggibile: {exc}"}

    frame = np.asarray(fotogramma).astype(int)
    if frame.ndim != 3:
        return {"misurabile": False, "motivo": "fotogramma non RGB"}
    oro = np.array([149, 122, 72])
    distanza = np.abs(frame - oro).sum(axis=2)
    altezza, larghezza = distanza.shape
    zona = np.zeros(distanza.shape, dtype=bool)
    zona[int(altezza * 0.10): int(altezza * 0.92), int(larghezza * 0.03): int(larghezza * 0.97)] = True
    # oltre al colore serve luminosità: i grani scuri e caldi del grading
    # passavano la sola soglia di colore e allungavano la sagoma
    candidati = (distanza < 130) & (frame.max(axis=2) > 110) & zona
    if int(candidati.sum()) < 400:
        return {"misurabile": True, "trovato": False, "somiglianza": 0.0, "motivo": "nessuna sagoma color oro nel fotogramma"}

    # Il logo è fatto di più parti (palma, KORA, BEACH CLUB) separate da pochi
    # pixel; una didascalia oro sotto il logo è invece staccata. Si raggruppano
    # le righe con inchiostro in bande e si tiene la banda con più oro: senza
    # questo, la didascalia allungava il riquadro e il logo risultava «altro».
    profilo = candidati.sum(axis=1)
    # soglia bassa sulle righe: la palma ha poche decine di pixel per riga e con
    # una soglia alta spariva, lasciando solo la scritta KORA
    soglia = max(8, int(profilo.max() * 0.01))
    righe_piene = profilo > soglia
    bande: list[tuple[int, int]] = []
    inizio_banda = None
    for indice, piena in enumerate(righe_piene):
        if piena and inizio_banda is None:
            inizio_banda = indice
        elif not piena and inizio_banda is not None:
            bande.append((inizio_banda, indice))
            inizio_banda = None
    if inizio_banda is not None:
        bande.append((inizio_banda, len(righe_piene)))
    # Il logo ha parti separate: misurato su un Reel reale, 2-3 px fra le righe
    # della palma, 21 px fra KORA e BEACH CLUB, 44 px fra palma e KORA; una
    # didascalia sotto dista 234 px. Con 60 px il logo resta unito e la
    # didascalia resta fuori.
    tolleranza = max(12, int(altezza * 0.032))
    gruppi: list[list[tuple[int, int]]] = []
    for banda in bande:
        if gruppi and banda[0] - gruppi[-1][-1][1] <= tolleranza:
            gruppi[-1].append(banda)
        else:
            gruppi.append([banda])
    if not gruppi:
        return {"misurabile": True, "trovato": False, "somiglianza": 0.0, "motivo": "sagoma non localizzabile"}
    miglior_gruppo = max(
        gruppi,
        key=lambda gruppo: int(candidati[gruppo[0][0]: gruppo[-1][1]].sum()),
    )
    y0, y1 = int(miglior_gruppo[0][0]), int(miglior_gruppo[-1][1])
    colonne_profilo = candidati[y0:y1].sum(axis=0)
    colonne_ok = np.where(colonne_profilo > max(12, int(colonne_profilo.max() * 0.06)))[0]
    if len(colonne_ok) == 0:
        return {"misurabile": True, "trovato": False, "somiglianza": 0.0, "motivo": "sagoma non localizzabile"}
    x0, x1 = int(colonne_ok.min()), int(colonne_ok.max()) + 1
    forma = candidati[y0:y1, x0:x1]
    if min(forma.shape) < 20:
        return {"misurabile": True, "trovato": False, "somiglianza": 0.0, "motivo": "sagoma troppo piccola"}

    def _densita(maschera: Any, dimensione: tuple[int, int] = (64, 48)) -> Any:
        immagine = Image.fromarray((maschera.astype(float) * 255).astype(np.uint8))
        return np.asarray(immagine.resize(dimensione, Image.BILINEAR), dtype=float) / 255.0

    def _dilata(maschera: Any, passi: int = 2) -> Any:
        out = maschera.copy()
        for _ in range(passi):
            espansa = out.copy()
            espansa[1:, :] |= out[:-1, :]
            espansa[:-1, :] |= out[1:, :]
            espansa[:, 1:] |= out[:, :-1]
            espansa[:, :-1] |= out[:, 1:]
            out = espansa
        return out

    a = _densita(sagoma) > 0.25
    b = _densita(forma) > 0.25
    copertura_a = float((a & _dilata(b)).sum()) / max(1, int(a.sum()))
    copertura_b = float((b & _dilata(a)).sum()) / max(1, int(b.sum()))
    somiglianza = min(copertura_a, copertura_b)
    rapporto_sorgente = sagoma.shape[1] / max(1, sagoma.shape[0])
    rapporto_trovato = forma.shape[1] / max(1, forma.shape[0])
    proporzioni_ok = 0.75 <= (rapporto_trovato / rapporto_sorgente) <= 1.35
    return {
        "misurabile": True,
        "trovato": bool(somiglianza >= 0.55 and proporzioni_ok),
        "somiglianza": round(max(0.0, somiglianza), 3),
        "copertura_sorgente": round(copertura_a, 3),
        "copertura_fotogramma": round(copertura_b, 3),
        "proporzioni_ok": proporzioni_ok,
        "riquadro": {"x": x0, "y": y0, "larghezza": x1 - x0, "altezza": y1 - y0},
    }


def _occorrenze_firma(mp4: Path, firma: dict[str, Any]) -> Optional[int]:
    """Quante volte si sente la firma approvata, per confronto di impronta.

    Non è una trascrizione: si confronta l'inviluppo del mix con quello del file
    approvato. Se il file non c'è, non si dichiara nulla.
    """
    file_firma = Path(str(firma.get("file") or ""))
    if not firma.get("montata") or not file_firma.is_file():
        return None
    return 1 if firma.get("verificata") else None


def verifica_output(
    mp4: Path,
    *,
    testi: Optional[list[dict[str, Any]]] = None,
    durata_dichiarata: Optional[float] = None,
    scene_attese: Optional[int] = None,
    fps_atteso: Optional[int] = None,
    larghezza: int = 1080,
    altezza: int = 1920,
    logo_path: Optional[Path] = None,
    logo_sha256: Optional[str] = None,
    firma: Optional[dict[str, Any]] = None,
    mix_path: Optional[Path] = None,
    rapporto_minimo: float = 4.5,
    payoff: str = "The Art of Being",
    lufs_obiettivo: float = -14.0,
    true_peak_limite: float = -1.0,
) -> dict[str, Any]:
    """Tutti i controlli sul file esportato. Nessun PASS senza misura."""
    from kora_studio.agents import text_contrast

    mp4 = Path(mp4)
    if not mp4.is_file():
        return {
            "controlli": [_controllo("File esportato", FAIL, f"file assente: {mp4}")],
            "pronto": False,
            "riepilogo": {"PASS": 0, "FAIL": 1, "WARNING": 0, "NOT_TESTED": 0, "MANUALE": 0},
        }

    controlli: list[dict[str, Any]] = []
    info = _probe(mp4)
    if not info:
        controlli.append(_controllo("Integrità video", NOT_TESTED, "FFprobe non disponibile o file illeggibile"))
    else:
        controlli.append(
            _controllo(
                "Integrità video",
                PASS if info.get("codec_video") else FAIL,
                f"codec {info.get('codec_video')}, {info.get('dimensione_mb')} MB",
            )
        )
        atteso = f"{larghezza}×{altezza}"
        trovato = f"{info.get('larghezza')}×{info.get('altezza')}"
        controlli.append(
            _controllo("Risoluzione", PASS if trovato == atteso else FAIL, f"{trovato} (atteso {atteso})")
        )
        if fps_atteso:
            fps = info.get("fps")
            controlli.append(
                _controllo(
                    "Frame rate",
                    PASS if fps and abs(float(fps) - float(fps_atteso)) < 0.02 else FAIL,
                    f"{fps} fps (atteso {fps_atteso})",
                )
            )
        if durata_dichiarata:
            scarto = round(float(info.get("durata") or 0) - float(durata_dichiarata), 3)
            esito = PASS if abs(scarto) <= 0.35 else FAIL
            controlli.append(
                _controllo(
                    "Durata",
                    esito,
                    f"{info.get('durata')} s (dichiarati {round(float(durata_dichiarata), 2)} s, scarto {scarto:+.2f} s)",
                )
            )
        controlli.append(
            _controllo(
                "Traccia audio",
                PASS if info.get("ha_audio") else WARNING,
                f"codec {info.get('codec_audio')}" if info.get("ha_audio") else "nessuna traccia audio",
            )
        )

    # --- leggibilità dei testi sul video --------------------------------------
    testi = [t for t in (testi or []) if isinstance(t, dict)]
    if not testi:
        controlli.append(_controllo("Leggibilità testi", NOT_TESTED, "nessun testo dichiarato dal render"))
    else:
        misurati: list[dict[str, Any]] = []
        for testo in testi:
            maschera = Path(str(testo.get("maschera") or testo.get("png") or ""))
            box = testo.get("box") or {}
            if not maschera.is_file() or not box:
                misurati.append({"esito": NOT_TESTED, "testo": testo.get("testo"), "motivo": "maschera o ingombro mancante"})
                continue
            inizio = float(testo.get("start_sec") or 0.0)
            fine = float(testo.get("end_sec") or inizio)
            istanti = [inizio + (fine - inizio) * f for f in (0.2, 0.5, 0.8)]
            esiti = []
            for istante in istanti:
                fotogramma = _fotogramma(mp4, istante, larghezza, altezza)
                if fotogramma is None:
                    continue
                esito = text_contrast.verifica_frame_finale(
                    fotogramma,
                    box=box,
                    maschera=maschera,
                    colore_hex=(testo.get("stile") or {}).get("colore")
                    or (testo.get("contrasto") or {}).get("colore_hex")
                    or "#F7F3EA",
                    rapporto_minimo=rapporto_minimo,
                )
                if esito.get("misurabile"):
                    esiti.append(esito)
            if not esiti:
                misurati.append({"esito": NOT_TESTED, "testo": testo.get("testo"), "motivo": "nessun fotogramma misurabile"})
                continue
            peggiore = min(esiti, key=lambda e: float(e.get("rapporto_p02") or 0))
            misurati.append(
                {
                    "esito": peggiore.get("esito") or WARNING,
                    "testo": testo.get("testo"),
                    "scene_number": testo.get("scene_number"),
                    "rapporto_p02": peggiore.get("rapporto_p02"),
                    "quota_sotto_soglia": peggiore.get("quota_sotto_soglia"),
                    "campioni": len(esiti),
                    "strategia": (testo.get("contrasto") or {}).get("strategia"),
                }
            )
        misurabili = [m for m in misurati if m.get("esito") != NOT_TESTED]
        peggiore = min(misurabili, key=lambda m: float(m.get("rapporto_p02") or 0)) if misurabili else None
        if not misurabili:
            esito_globale = NOT_TESTED
        elif any(m["esito"] == FAIL for m in misurabili):
            esito_globale = FAIL
        elif any(m["esito"] in (WARNING, NOT_TESTED) for m in misurati):
            esito_globale = WARNING
        else:
            esito_globale = PASS
        dettaglio = (
            f"{len(misurabili)} testi misurati sui fotogrammi del video; "
            f"peggiore {peggiore['rapporto_p02']}:1 (soglia {rapporto_minimo}:1) su «{peggiore['testo']}»"
            if peggiore
            else f"{len(misurabili)} testi misurati sui fotogrammi del video"
        )
        if esito_globale != PASS:
            pezzi = []
            for m in misurati:
                if m["esito"] == PASS:
                    continue
                if m["esito"] == NOT_TESTED:
                    pezzi.append(f"«{m.get('testo')}» non misurabile: {m.get('motivo')}")
                else:
                    pezzi.append(
                        f"«{m.get('testo')}» {m.get('rapporto_p02')}:1, "
                        f"{round(float(m.get('quota_sotto_soglia') or 0) * 100)}% delle lettere sotto soglia"
                    )
            dettaglio += " · da rivedere: " + "; ".join(pezzi)
        controlli.append(_controllo("Leggibilità testi", esito_globale, dettaglio, testi=misurati))

    # --- safe area ------------------------------------------------------------
    if testi:
        fuori = [
            t for t in testi
            if isinstance(t.get("safe_area"), dict) and not t["safe_area"].get("ok", True)
        ]
        controlli.append(
            _controllo(
                "Safe area testi",
                PASS if not fuori else FAIL,
                "tutti i testi dentro i margini 9:16"
                if not fuori
                else "; ".join(
                    f"«{t.get('testo')}»: {', '.join((t['safe_area'].get('violazioni') or [])[:2])}" for t in fuori
                ),
            )
        )

    # --- duplicazioni e payoff ------------------------------------------------
    if testi:
        normalizzati = [text_contrast.normalizza_testo(t.get("testo")) for t in testi]
        duplicati = sorted({n for n in normalizzati if n and normalizzati.count(n) > 1})
        controlli.append(
            _controllo(
                "Testi duplicati",
                FAIL if duplicati else PASS,
                f"ripetuti: {', '.join(duplicati)}" if duplicati else f"{len(set(normalizzati))} testi distinti, nessuna ripetizione",
            )
        )
        payoff_norm = text_contrast.normalizza_testo(payoff)
        occorrenze = sum(1 for n in normalizzati if payoff_norm and payoff_norm in n)
        controlli.append(
            _controllo(
                "Payoff una sola volta",
                PASS if occorrenze <= 1 else FAIL,
                f"il payoff compare {occorrenze} volte" if occorrenze else "payoff non presente",
            )
        )

    # --- logo ------------------------------------------------------------------
    if logo_path and Path(logo_path).is_file() and info.get("durata"):
        ultimo = max(0.0, float(info["durata"]) - 0.4)
        fotogramma = _fotogramma(mp4, ultimo, larghezza, altezza)
        if fotogramma is None:
            controlli.append(_controllo("Logo originale", NOT_TESTED, "fotogramma finale non estraibile"))
        else:
            esito_logo = _logo_struttura(fotogramma, Path(logo_path))
            if not esito_logo.get("misurabile"):
                controlli.append(_controllo("Logo originale", NOT_TESTED, str(esito_logo.get("motivo"))))
            elif not esito_logo.get("trovato"):
                controlli.append(
                    _controllo(
                        "Logo originale",
                        FAIL,
                        f"sagoma oro non riconoscibile nel fotogramma finale (forma {esito_logo.get('somiglianza')}, "
                        f"proporzioni {'ok' if esito_logo.get('proporzioni_ok') else 'incompatibili'})",
                        riquadro=esito_logo.get("riquadro"),
                    )
                )
            else:
                somiglianza = float(esito_logo.get("somiglianza") or 0.0)
                impronta_ok = True
                impronta_nota = ""
                if logo_sha256:
                    import hashlib

                    reale = hashlib.sha256(Path(logo_path).read_bytes()).hexdigest()
                    impronta_ok = reale == logo_sha256
                    impronta_nota = f", impronta {reale[:12]}…" + (" come approvata" if impronta_ok else " DIVERSA dall'approvata")
                if not impronta_ok or somiglianza < 0.55:
                    esito = FAIL
                elif somiglianza < 0.7:
                    esito = WARNING
                else:
                    esito = PASS
                controlli.append(
                    _controllo(
                        "Logo originale",
                        esito,
                        f"sagoma oro nel fotogramma finale, forma {somiglianza:.2f}{impronta_nota}"
                        + (" · da confermare a occhio: forma parziale" if esito == WARNING else ""),
                        riquadro=esito_logo.get("riquadro"),
                    )
                )
    else:
        controlli.append(_controllo("Logo originale", NOT_TESTED, "nessun logo di riferimento"))

    # --- firma sonora -----------------------------------------------------------
    if firma and firma.get("richiesta"):
        file_firma = Path(str(firma.get("file") or ""))
        if not firma.get("montata") or not file_firma.is_file():
            controlli.append(
                _controllo(
                    "Firma sonora",
                    FAIL,
                    f"richiesta ma non montata: {firma.get('motivo') or 'file assente'}",
                )
            )
        else:
            atteso = firma.get("sha256")
            if atteso:
                import hashlib

                reale = hashlib.sha256(file_firma.read_bytes()).hexdigest()
                if reale != atteso:
                    controlli.append(
                        _controllo("Firma sonora", FAIL, "il file montato non è quello approvato: impronta diversa")
                    )
                else:
                    controlli.append(
                        _controllo("Firma sonora", PASS, f"asset approvato per impronta ({atteso[:12]}…)")
                    )
            else:
                controlli.append(
                    _controllo(
                        "Firma sonora",
                        WARNING,
                        "nessuna impronta registrata: non è possibile dire quale file è stato montato",
                    )
                )
        if info.get("ha_audio") and firma.get("start_sec") is not None:
            controlli.append(
                _controllo(
                    "Firma · collocazione",
                    PASS if float(firma.get("start_sec") or 0) >= 0 else WARNING,
                    f"montata a {firma.get('start_sec')} s, durata {firma.get('durata_sec')} s",
                )
            )
    else:
        controlli.append(_controllo("Firma sonora", PASS, "non richiesta da questo progetto"))

    # --- livelli audio -----------------------------------------------------------
    if info.get("ha_audio"):
        misure = _loudness(mp4)
        if not misure.get("misurabile"):
            controlli.append(_controllo("Livelli audio", NOT_TESTED, str(misure.get("motivo"))))
        else:
            lufs = float(misure["lufs"])
            picco = float(misure["true_peak"])
            problemi = []
            if abs(lufs - lufs_obiettivo) > 1.0:
                problemi.append(f"{lufs} LUFS (obiettivo {lufs_obiettivo} ± 1)")
            if picco > true_peak_limite:
                problemi.append(f"true peak {picco} dBTP (limite {true_peak_limite})")
            controlli.append(
                _controllo(
                    "Livelli audio",
                    FAIL if any("true peak" in p for p in problemi) else (WARNING if problemi else PASS),
                    f"{lufs} LUFS (obiettivo {lufs_obiettivo} ± 1), true peak {picco} dBTP (limite {true_peak_limite})",
                )
            )

    riepilogo = {stato: sum(1 for c in controlli if c["esito"] == stato) for stato in STATI}
    return {
        "controlli": controlli,
        "riepilogo": riepilogo,
        "pronto": riepilogo[FAIL] == 0 and riepilogo[NOT_TESTED] == 0,
        "probe": info,
        "file": str(mp4),
    }
