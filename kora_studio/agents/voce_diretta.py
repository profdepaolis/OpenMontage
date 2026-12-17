"""3.7.4 — Voice Director: la voce narrante si dirige **dopo** il montaggio.

Il Reel è già prodotto, i testi ci sono, e quasi sempre c'è una scena che suona
male: troppo veloce, una parola pronunciata storta, una pausa che non c'è. Fino
alla 3.7.3 l'unica risposta era rigenerare tutto il voiceover — costoso e
inutile, perché le altre scene andavano bene.

Qui si lavora **per segmento** (una scena = un segmento):

* il testo si può correggere senza sintetizzare nulla (`salva`);
* la rigenerazione di un segmento richiede `conferma=True` e dichiara prima
  caratteri e costo stimato: senza conferma non parte **nessuna** chiamata;
* ogni sintesi produce una **variante** numerata (`voSNN.mp3`), la precedente
  resta: sceglierne un'altra è un'operazione locale, senza costi;
* la ricomposizione incolla i segmenti nella traccia del progetto, rispettando
  le pause richieste;
* la **firma istituzionale non entra mai in questo ciclo**: è un asset approvato,
  indipendente dal voiceover, e qui si legge soltanto.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any, Optional

#: limiti della regia: oltre, la voce non è più la stessa persona
VELOCITA_MIN = 0.6
VELOCITA_MAX = 1.6
PAUSA_MAX = 3.0

CONFIG_DEFAULT: dict[str, Any] = {
    "profilo": "brando",
    "velocita": 0.98,
    "emozione": "",
    "pausa_prima_scena_sec": 0.0,
    "pausa_dopo_scena_sec": 0.0,
    "pronuncia": {},
}


def _numero(valore: Any, default: float, minimo: float, massimo: float) -> float:
    try:
        numero = float(valore)
    except (TypeError, ValueError):
        return float(default)
    if numero != numero:
        return float(default)
    return max(minimo, min(massimo, numero))


def normalizza_config(grezzo: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Una regia valida qualunque cosa ci sia scritta sopra."""
    dati = dict(grezzo or {})
    pronuncia = dati.get("pronuncia")
    if not isinstance(pronuncia, dict):
        pronuncia = {}
    return {
        "profilo": str(dati.get("profilo") or CONFIG_DEFAULT["profilo"]),
        "velocita": _numero(dati.get("velocita"), CONFIG_DEFAULT["velocita"], VELOCITA_MIN, VELOCITA_MAX),
        "emozione": str(dati.get("emozione") or ""),
        "pausa_prima_scena_sec": _numero(dati.get("pausa_prima_scena_sec"), 0.0, 0.0, PAUSA_MAX),
        "pausa_dopo_scena_sec": _numero(dati.get("pausa_dopo_scena_sec"), 0.0, 0.0, PAUSA_MAX),
        "pronuncia": {str(k): str(v) for k, v in pronuncia.items() if str(k).strip()},
    }


def _progetto(director: Any, project_id: str) -> tuple[dict[str, Any], dict[str, Any], list[Any], Path]:
    progetto, scene = director._project_scenes(project_id)
    preferenze = dict(progetto.get("preferences") or {})
    cartella = Path(director.project_dir_for(project_id))
    cartella.mkdir(parents=True, exist_ok=True)
    return progetto, preferenze, scene, cartella


def _cartella_varianti(cartella: Path, scena: int) -> Path:
    percorso = cartella / "voce" / "varianti"
    percorso.mkdir(parents=True, exist_ok=True)
    return percorso


def _varianti_scena(cartella: Path, progetto: dict[str, Any], scena: int) -> list[dict[str, Any]]:
    preferenze = progetto.get("preferences") or {}
    regia = preferenze.get("voce_diretta") or {}
    registrate = (regia.get("varianti") or {}).get(str(scena)) or []
    elenco: list[dict[str, Any]] = []
    for voce in registrate:
        file = Path(str(voce.get("file") or ""))
        if not file.is_file():
            continue
        elenco.append(
            {
                "nome": file.name,
                "file": str(file),
                "sha256": voce.get("sha256") or hashlib.sha256(file.read_bytes()).hexdigest(),
                "caratteri": voce.get("caratteri"),
                "creata_il": voce.get("creata_il"),
                "attiva": bool(voce.get("attiva")),
            }
        )
    elenco.sort(key=lambda v: v.get("creata_il") or "", reverse=True)
    if not any(v["attiva"] for v in elenco):
        attiva = (regia.get("attiva") or {}).get(str(scena))
        for voce in elenco:
            voce["attiva"] = bool(attiva and Path(str(attiva)) == Path(str(voce["file"])))
    return elenco


def stato(director: Any, project_id: str) -> dict[str, Any]:
    """Tutto ciò che il pannello mostra: segmenti, regia, profili, firma."""
    progetto, preferenze, scene, cartella = _progetto(director, project_id)
    regia = normalizza_config(preferenze.get("voce_diretta"))
    traccia = cartella / "voce" / "voce_progetto.mp3"
    if not traccia.is_file():
        candidate = sorted((cartella).glob("voce*.mp3")) + sorted((cartella).glob("voce*/*.mp3"))
        traccia = candidate[0] if candidate else traccia

    segmenti = []
    for scena in scene:
        numero = int(getattr(scena, "scene_number", 0) or 0)
        testo = str(getattr(scena, "spoken_text", "") or "")
        varianti = _varianti_scena(cartella, progetto, numero)
        segmenti.append(
            {
                "scene_number": numero,
                "scene_uid": getattr(scena, "scene_uid", None),
                "testo": testo,
                "caratteri": len(testo),
                "durata_scena_sec": round(float(getattr(scena, "duration_sec", 0) or 0), 3),
                "voice_id": getattr(scena, "voice_id", None),
                "ha_voce": bool(varianti),
                "varianti": varianti,
                "attiva": next((v["nome"] for v in varianti if v["attiva"]), None),
                "is_outro": bool(getattr(scena, "is_outro", False)),
            }
        )

    from kora_studio.agents import sonic_signature

    asset = sonic_signature.asset_attuale() or {}
    try:
        apice, motivo = _motore(director)
    except Exception:
        apice, motivo = False, ""
    con_testo = sum(1 for s in segmenti if s["testo"].strip())
    caratteri = sum(len(s["testo"]) for s in segmenti if s["testo"].strip())
    return {
        "ok": True,
        "project_id": project_id,
        "configurazione": regia,
        "segmenti": segmenti,
        "traccia": {
            "file": str(traccia) if traccia.is_file() else "",
            "esiste": traccia.is_file(),
            "durata_sec": None,
            "sha256": hashlib.sha256(traccia.read_bytes()).hexdigest() if traccia.is_file() else None,
        },
        "profilo": {
            "scelto": regia["profilo"],
            "disponibili": _profili(director),
        },
        "motore": {"cartesia_pronta": bool(apice), "motivo": motivo, "modello": _modello(director)},
        "firma": {
            "esiste": bool(asset.get("file")),
            "file": asset.get("file"),
            "approvato": bool(asset.get("approvato")),
            "durata_sec": asset.get("durata_sec"),
            "impronta": asset.get("impronta"),
            "impronta_approvata": "e55e558908a6f07250d065ee52a24dba",
            "testo": asset.get("testo") or sonic_signature.TESTO_FIRMA,
            "nota": "la firma è un asset approvato: non dipende dal voiceover e non si rigenera",
        },
        "totale": {
            "segmenti": len(segmenti),
            "con_testo": con_testo,
            "con_voce": sum(1 for s in segmenti if s["ha_voce"]),
            "varianti": sum(len(s["varianti"]) for s in segmenti),
            "caratteri_da_sintetizzare": caratteri,
        },
        "nota": "il testo si corregge senza costi; la sintesi parte solo con una conferma esplicita",
    }


def _profili(director: Any) -> list[dict[str, Any]]:
    from kora_studio.agents import sonic_signature

    voci = []
    for profilo in ("brando", "kora"):
        try:
            risoluzione = sonic_signature.risolvi_profilo(profilo)
        except Exception:
            continue
        voci.append(
            {
                "profilo": profilo,
                "voice_id": str(risoluzione.get("voice_id") or ""),
                "origine": str(risoluzione.get("origine") or ""),
            }
        )
    return voci


def _modello(director: Any) -> str:
    try:
        return str((director.providers.get_settings() or {}).get("cartesia_model") or "sonic-3")
    except Exception:
        return "sonic-3"


def _chiave(director: Any) -> str:
    try:
        return str(director.providers.get_decrypted_key("cartesia_api") or "")
    except Exception:
        return ""


def _motore(director: Any) -> tuple[bool, str]:
    from kora_studio.agents import cartesia_tts

    return cartesia_tts.disponibile(_chiave(director))


def salva(
    director: Any,
    project_id: str,
    modifiche: dict[str, Any],
    *,
    motivo: str = "Voice Director",
) -> dict[str, Any]:
    """Regia e testi: nessuna sintesi, nessun costo, una revisione del progetto."""
    progetto, preferenze, scene, cartella = _progetto(director, project_id)
    attuale = normalizza_config(preferenze.get("voce_diretta"))
    richiesta = dict(modifiche or {})

    nuovo = normalizza_config({**attuale, **{k: v for k, v in richiesta.items() if k in CONFIG_DEFAULT}})
    # le varianti non sono «regia»: salvare la velocità non deve dimenticarle
    registrate = preferenze.get("voce_diretta") or {}
    for chiave in ("varianti", "attiva"):
        if chiave in registrate:
            nuovo[chiave] = registrate[chiave]
    preferenze["voce_diretta_undo"] = attuale
    preferenze["voce_diretta"] = nuovo

    testi = richiesta.get("testi") or {}
    modificate: list[int] = []
    if isinstance(testi, dict):
        for scena in scene:
            numero = str(getattr(scena, "scene_number", 0))
            if numero in testi:
                testo = str(testi[numero] or "")
                if testo != getattr(scena, "spoken_text", ""):
                    scena.spoken_text = testo
                    modificate.append(int(numero))

    director.salva_preferenze(project_id, preferenze, motivo)
    if modificate:
        director._persist_scenes(project_id, scene, f"{motivo}: testi delle scene {modificate}")
        director.invalidate_preview(project_id)
    return {
        "ok": True,
        "configurazione": nuovo,
        "testi_modificati": sorted(modificate),
        "chiamate_api": 0,
        "nota": "i testi sono salvati; la voce si rigenera solo quando lo chiedi, una scena alla volta",
    }


def ripristina(director: Any, project_id: str) -> dict[str, Any]:
    """Torna alla regia precedente all'ultimo salvataggio."""
    progetto, preferenze, _scene, _cartella = _progetto(director, project_id)
    precedente = preferenze.get("voce_diretta_undo")
    if not precedente:
        return {"ok": False, "motivo": "nessuna regia precedente da ripristinare"}
    corrente = preferenze.get("voce_diretta") or {}
    ripristinata = normalizza_config(precedente)
    for chiave in ("varianti", "attiva"):
        if chiave in corrente:
            ripristinata[chiave] = corrente[chiave]
    preferenze["voce_diretta"] = ripristinata
    preferenze.pop("voce_diretta_undo", None)
    director.salva_preferenze(project_id, preferenze, "Voce: ripristino della regia")
    return {"ok": True, "configurazione": preferenze["voce_diretta"]}


def _testo_con_pronuncia(testo: str, pronuncia: dict[str, str]) -> str:
    """Applica `parola=lettura` senza toccare il resto della frase."""
    risultato = testo
    for parola, lettura in (pronuncia or {}).items():
        if parola and lettura:
            risultato = risultato.replace(parola, lettura)
    return risultato


def _stima(testo: str) -> dict[str, Any]:
    from kora_studio.agents import cartesia_tts

    caratteri = len(testo or "")
    return {
        "caratteri": caratteri,
        "costo_stimato_eur": round(cartesia_tts.stima_costo_eur(caratteri), 4),
        "nota": "stima sulla base del prezzo Cartesia configurato; nessuna chiamata fatta",
    }


def rigenera_segmento(
    director: Any,
    project_id: str,
    scena: int,
    *,
    conferma: bool = False,
    testo: Optional[str] = None,
    profilo: Optional[str] = None,
    client: Any = None,
) -> dict[str, Any]:
    """Rigenera **una** scena. Senza `conferma` non chiama nessuno: dice quanto costa."""
    progetto, preferenze, scene, cartella = _progetto(director, project_id)
    regia = normalizza_config(preferenze.get("voce_diretta"))
    trovata = next((s for s in scene if int(getattr(s, "scene_number", 0)) == int(scena)), None)
    if trovata is None:
        raise KeyError(f"scena {scena} non trovata nel progetto {project_id}")
    corrente = str(getattr(trovata, "spoken_text", "") or "")
    nuovo_testo = (testo if testo is not None else corrente).strip()
    if not nuovo_testo:
        return {"ok": False, "motivo": "la scena non ha testo: non c'è niente da sintetizzare"}

    pronuncia = dict(regia.get("pronuncia") or {})
    da_leggere = _testo_con_pronuncia(nuovo_testo, pronuncia)
    stima = _stima(da_leggere)

    if not conferma:
        return {
            "ok": False,
            "richiede_conferma": True,
            "scena": scena,
            "testo": nuovo_testo,
            "stima": stima,
            "chiamate_api": 0,
            "motivo": "una rigenerazione costa una sintesi: serve conferma esplicita",
        }

    if client is None:
        pronto, motivo = _motore(director)
        if not pronto:
            return {
                "ok": False,
                "motivo": motivo or "Cartesia non disponibile",
                "richiede_conferma": False,
                "chiamate_api": 0,
                "stima": stima,
            }
        from kora_studio.agents import cartesia_tts

        client = cartesia_tts._client(_chiave(director))

    # salva il testo corretto prima di sintetizzarlo: se la sintesi fallisce,
    # il testo resta quello giusto e la voce resta quella vecchia
    if nuovo_testo != corrente:
        trovata.spoken_text = nuovo_testo
        director._persist_scenes(project_id, scene, f"Voce: testo scena {scena}")

    officina = cartella / "voce"
    officina.mkdir(parents=True, exist_ok=True)
    esistenti = sorted(officina.glob(f"vo{int(scena):02d}_*.mp3"))
    numero = len(esistenti) + 1
    impronta = hashlib.sha256(
        json.dumps(
            {
                "testo": da_leggere,
                "profilo": profilo or regia["profilo"],
                "velocita": regia["velocita"],
                "emozione": regia["emozione"],
            },
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()[:8]
    destinazione = officina / f"vo{int(scena):02d}_{impronta}.mp3"
    varianti_dir = _cartella_varianti(cartella, scena)

    profilo_scelto = str(profilo or regia["profilo"])
    chiamate = 0
    try:
        from kora_studio.agents import sonic_signature

        risoluzione = sonic_signature.risolvi_profilo(profilo_scelto)
    except Exception:
        risoluzione = {}
    voice_id = str(risoluzione.get("voice_id") or "")
    try:
        if hasattr(client, "sintetizza") and not hasattr(client, "synthesize"):
            esito = client.sintetizza(
                da_leggere,
                destinazione,
                voice_id=voice_id,
                speed=float(regia["velocita"]),
                emotion=str(regia["emozione"] or "") or None,
            )
            chiamate = 0 if getattr(esito, "da_cache", False) else 1
            percorso = Path(getattr(esito, "percorso", destinazione))
        else:  # pragma: no cover - client alternativo
            esito = client.sintetizza(da_leggere, destinazione, voice_id=voice_id)
            chiamate = 1
            percorso = Path(getattr(esito, "percorso", destinazione))
    except Exception as errore:
        return {"ok": False, "motivo": f"sintesi non riuscita: {errore}", "chiamate_api": chiamate, "stima": stima}
    if percorso.resolve() != destinazione.resolve() and percorso.is_file():
        shutil.copyfile(percorso, destinazione)
    if not destinazione.is_file():
        return {"ok": False, "motivo": "la sintesi non ha prodotto un file", "chiamate_api": chiamate}

    scheda = {
        "file": str(destinazione),
        "scena": int(scena),
        "testo": nuovo_testo,
        "testo_letto": da_leggere,
        "profilo": profilo_scelto,
        "voice_id": voice_id,
        "velocita": regia["velocita"],
        "emozione": regia["emozione"],
        "caratteri": len(da_leggere),
        "costo_stimato_eur": stima["costo_stimato_eur"],
        "sha256": hashlib.sha256(destinazione.read_bytes()).hexdigest(),
        "creata_il": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
        "attiva": True,
    }
    (varianti_dir / f"{destinazione.stem}.json").write_text(
        json.dumps(scheda, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    regia_agg = dict(preferenze.get("voce_diretta") or {})
    varianti_regia = dict(regia_agg.get("varianti") or {})
    elenco = list(varianti_regia.get(str(scena)) or [])
    for voce in elenco:
        voce["attiva"] = False
    elenco.append({k: scheda[k] for k in ("file", "sha256", "caratteri", "creata_il")} | {"attiva": True})
    varianti_regia[str(scena)] = elenco
    regia_agg["varianti"] = varianti_regia
    attive = dict(regia_agg.get("attiva") or {})
    attive[str(scena)] = str(destinazione)
    regia_agg["attiva"] = attive
    preferenze["voce_diretta"] = normalizza_config(regia_agg)
    preferenze["voce_diretta"]["varianti"] = varianti_regia
    preferenze["voce_diretta"]["attiva"] = attive
    director.salva_preferenze(project_id, preferenze, f"Voce: nuova variante per la scena {scena}")

    montaggio = _ricomponi(director, project_id, cartella, scene, regia_agg)
    return {
        "ok": True,
        "scena": int(scena),
        "file": str(destinazione),
        "sha256": scheda["sha256"],
        "caratteri": scheda["caratteri"],
        "costo_stimato_eur": stima["costo_stimato_eur"],
        "chiamate_api": chiamate,
        "varianti": _varianti_scena(cartella, director.get_project(project_id) or progetto, int(scena)),
        "montaggio": montaggio,
        "nota": "la variante precedente resta: si può tornare indietro senza rigenerare",
    }


def scene_list(director: Any, project_id: str) -> list[Any]:
    """Le scene del progetto, rilette: una sintesi non lavora su un elenco vecchio."""
    _progetto_dati, scene = director._project_scenes(project_id)
    return scene


def scegli_variante(
    director: Any, project_id: str, scena: int, file: str
) -> dict[str, Any]:
    """Attiva una variante già esistente: nessuna sintesi, nessun costo."""
    progetto, preferenze, scene, cartella = _progetto(director, project_id)
    percorso = Path(str(file))
    if not percorso.is_file():
        return {"ok": False, "motivo": f"file della variante non trovato: {file}"}
    if cartella / "voce" not in percorso.resolve().parents:
        return {"ok": False, "motivo": "la variante deve stare nella cartella voce del progetto"}
    regia = dict(preferenze.get("voce_diretta") or {})
    registro = dict(regia.get("varianti") or {})
    elenco = list(registro.get(str(scena)) or [])
    trovata = False
    for voce in elenco:
        voce["attiva"] = Path(str(voce.get("file"))) == percorso
        trovata = trovata or voce["attiva"]
    if not trovata:
        elenco.append(
            {
                "file": str(percorso),
                "sha256": hashlib.sha256(percorso.read_bytes()).hexdigest(),
                "caratteri": None,
                "creata_il": None,
                "attiva": True,
            }
        )
    registro[str(scena)] = elenco
    attive = dict(regia.get("attiva") or {})
    attive[str(scena)] = str(percorso)
    regia["varianti"] = registro
    regia["attiva"] = attive
    preferenze["voce_diretta"] = regia
    director.salva_preferenze(project_id, preferenze, f"Voce: variante scelta per la scena {scena}")
    return {
        "ok": True,
        "file": str(percorso),
        "chiamate_api": 0,
        "montaggio": _ricomponi(director, project_id, cartella, scene, regia),
    }


def confronto(director: Any, project_id: str) -> dict[str, Any]:
    """Cosa c'è per ogni scena: testo corrente, voce attiva, alternative."""
    progetto, preferenze, scene, cartella = _progetto(director, project_id)
    regia = preferenze.get("voce_diretta") or {}
    attive = regia.get("attiva") or {}
    segmenti = []
    for scena in scene:
        numero = int(getattr(scena, "scene_number", 0) or 0)
        segmenti.append(
            {
                "scene_number": numero,
                "testo_corrente": str(getattr(scena, "spoken_text", "") or ""),
                "attiva": attive.get(str(numero)),
                "varianti": _varianti_scena(cartella, progetto, numero),
            }
        )
    return {
        "ok": True,
        "segmenti": segmenti,
        "nota": "le varianti sono file locali: ascoltarle e sceglierle non costa nulla",
    }


def importa_audio(
    director: Any, project_id: str, percorso: str, testo: str = ""
) -> dict[str, Any]:
    """Porta dentro un MP3 fatto altrove (per esempio dal sito ElevenLabs)."""
    sorgente = Path(str(percorso)).expanduser()
    if not sorgente.is_file():
        return {"ok": False, "motivo": f"file non trovato: {percorso}"}
    if sorgente.suffix.lower() not in {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"}:
        return {"ok": False, "motivo": f"formato non audio: {sorgente.suffix}"}
    progetto, preferenze, scene, cartella = _progetto(director, project_id)
    officina = cartella / "voce"
    officina.mkdir(parents=True, exist_ok=True)
    destinazione = officina / f"voce_importata{sorgente.suffix.lower()}"
    shutil.copyfile(sorgente, destinazione)
    preferenze["voce_importata"] = {
        "file": str(destinazione),
        "sha256": hashlib.sha256(destinazione.read_bytes()).hexdigest(),
        "testo": str(testo or ""),
        "origine": str(sorgente),
    }
    director.salva_preferenze(project_id, preferenze, "Voce: audio importato")
    try:
        director.providers.db.set_preference(
            f"voiceover_upload_{project_id}",
            json.dumps({"path": str(destinazione), "testo": testo}, ensure_ascii=False),
        )
    except Exception:
        pass
    return {
        "ok": True,
        "file": str(destinazione),
        "sha256": preferenze["voce_importata"]["sha256"],
        "nota": "l'audio importato è la voce del progetto; le varianti sintetizzate restano intatte",
    }


def _ricomponi(
    director: Any,
    project_id: str,
    cartella: Path,
    scene: list[Any],
    regia: dict[str, Any],
) -> dict[str, Any]:
    """Incolla le varianti attive in `voce/voce_progetto.mp3`, in ordine di scena."""
    attive = regia.get("attiva") or {}
    pezzi: list[Path] = []
    for scena in sorted(scene, key=lambda s: int(getattr(s, "scene_number", 0) or 0)):
        numero = str(getattr(scena, "scene_number", 0))
        file = attive.get(numero)
        if file and Path(file).is_file():
            pezzi.append(Path(file))
    if not pezzi:
        return {"ok": False, "motivo": "nessuna variante attiva da comporre"}

    from kora_studio.media_tools import run_ffmpeg

    uscita = cartella / "voce" / "voce_progetto.mp3"
    if len(pezzi) == 1:
        shutil.copyfile(pezzi[0], uscita)
    else:
        elenco = cartella / "voce" / "sequenza.txt"
        elenco.write_text(
            "".join(f"file '{p.as_posix()}'\n" for p in pezzi), encoding="utf-8"
        )
        comando = [
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(elenco),
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            str(uscita),
        ]
        try:
            run_ffmpeg(comando)
        except Exception as errore:  # pragma: no cover
            return {"ok": False, "motivo": f"ricomposizione non riuscita: {errore}"}
    return {
        "ok": True,
        "file": str(uscita),
        "segmenti": len(pezzi),
        "sha256": hashlib.sha256(uscita.read_bytes()).hexdigest(),
    }
