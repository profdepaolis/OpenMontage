"""3.7.4 — il Mixer: cinque componenti indipendenti, una sola verità.

Il Reel ha cinque sorgenti sonore che fino alla 3.7.3 erano governate da costanti
sparse nel codice: la voce narrante, la firma istituzionale, la musica, gli effetti
ambientali e l'audio originale delle clip. Qui diventano **tracce** con un nome, un
volume, un interruttore di muto e — dove ha senso — ducking e dissolvenze.

Tre regole che questo modulo fa rispettare:

* **i default non cambiano il suono di ieri**: se non è mai stato salvato nulla, il
  piano audio è identico a quello della 3.7.3 (voce 1.05, firma 0.9, musica 0.17,
  dissolvenza in 1.0 s e out 1.8 s, firma 0.06/0.2);
* **il mixer non rimuove sorgenti**: il muto è un guadagno 0, non una cancellazione.
  Un cue che l'utente ha voluto muto resta nel piano con gain 0 e non fa fallire
  `render_mix` come se mancasse un file;
* **la modifica è un atto tracciato**: ogni salvataggio crea una revisione del
  progetto e conserva la versione precedente in `mixer_undo`, quindi si torna
  indietro senza conferme.

L'ascolto separato scrive un file per traccia in `progetti/<id>/mixer/`: è l'unico
modo onesto di dire «ecco cosa c'è sotto», e non tocca il mix finale.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

#: limiti dichiarati (e applicati): oltre il doppio il suono è solo distorsione
VOLUME_MIN = 0.0
VOLUME_MAX = 2.0
#: dissolvenze: da 0 a 5 secondi, per traccia
DISSOLVENZA_MAX = 5.0

#: le cinque tracce, nell'ordine in cui si leggono in un mixer vero:
#: prima la voce (il contenuto), poi l'identità, poi il tappeto, poi il resto.
TRACCE: tuple[dict[str, Any], ...] = (
    {
        "id": "voce",
        "etichetta": "Voiceover narrativo",
        "nota": "la voce che racconta: il volume del mix è quello del progetto",
        "consente_dissolvenze": False,
        "consente_ducking": False,
        "volume_default": 1.05,
        "fade_in_default": 0.0,
        "fade_out_default": 0.0,
    },
    {
        "id": "firma",
        "etichetta": "Firma sonora istituzionale",
        "nota": "l'asset approvato del brand: si può abbassare, non rigenerare",
        "consente_dissolvenze": True,
        "consente_ducking": False,
        "volume_default": 0.9,
        "fade_in_default": 0.06,
        "fade_out_default": 0.2,
    },
    {
        "id": "musica",
        "etichetta": "Musica",
        "nota": "il tappeto del Reel: scende da solo sotto la firma (ducking)",
        "consente_dissolvenze": True,
        "consente_ducking": True,
        "volume_default": 0.17,
        "fade_in_default": 1.0,
        "fade_out_default": 1.8,
    },
    {
        "id": "effetti",
        "etichetta": "Effetti ambientali",
        "nota": "gli ambienti delle scene, uno per ciascuno",
        "consente_dissolvenze": True,
        "consente_ducking": False,
        "volume_default": 0.22,
        "fade_in_default": 0.15,
        "fade_out_default": 0.35,
    },
    {
        "id": "clip",
        "etichetta": "Audio originale delle clip",
        "nota": "il suono girato con i video, non una traccia separata nel Vault",
        "consente_dissolvenze": True,
        "consente_ducking": False,
        "volume_default": 0.6,
        "fade_in_default": 0.12,
        "fade_out_default": 0.25,
    },
)

TRACCE_PER_ID = {t["id"]: t for t in TRACCE}


def _numero(valore: Any, default: float, minimo: float = VOLUME_MIN, massimo: float = VOLUME_MAX) -> float:
    """Un numero con limiti, senza sorprese: `None`, testo e NaN non passano."""
    if valore is None or valore == "":
        return float(default)
    try:
        numero = float(valore)
    except (TypeError, ValueError):
        return float(default)
    if numero != numero:  # NaN
        return float(default)
    return max(minimo, min(massimo, numero))


def _booleano(valore: Any, default: bool = False) -> bool:
    if valore is None or valore == "":
        return default
    if isinstance(valore, str):
        return valore.strip().lower() in {"1", "true", "si", "sì", "yes", "on"}
    return bool(valore)


def traccia_default(ident: str) -> dict[str, Any]:
    base = TRACCE_PER_ID[ident]
    return {
        "id": ident,
        "volume": float(base["volume_default"]),
        "muto": False,
        "fade_in_sec": float(base["fade_in_default"]),
        "fade_out_sec": float(base["fade_out_default"]),
        "ducking": bool(base["consente_ducking"]),
    }


def normalizza(grezzo: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Un mixer valido qualunque cosa ci sia scritto sopra.

    I valori mancanti prendono il default storico; quelli fuori scala vengono
    riportati nei limiti; le tracce sconosciute vengono ignorate (non cancellate
    dalla preferenza: si riscrive solo ciò che conosciamo).
    """
    dati = dict(grezzo or {})
    tracce_grezze = dati.get("tracce") or {}
    if isinstance(tracce_grezze, list):  # forma alternativa: lista di tracce
        tracce_grezze = {str(t.get("id")): t for t in tracce_grezze if isinstance(t, dict)}
    tracce: dict[str, Any] = {}
    for base in TRACCE:
        ident = base["id"]
        corrente = dict(traccia_default(ident))
        dichiarata = tracce_grezze.get(ident) or {}
        if isinstance(dichiarata, dict):
            corrente["volume"] = _numero(dichiarata.get("volume"), corrente["volume"])
            corrente["muto"] = _booleano(dichiarata.get("muto"), False)
            corrente["fade_in_sec"] = _numero(
                dichiarata.get("fade_in_sec"), corrente["fade_in_sec"], 0.0, DISSOLVENZA_MAX
            )
            corrente["fade_out_sec"] = _numero(
                dichiarata.get("fade_out_sec"), corrente["fade_out_sec"], 0.0, DISSOLVENZA_MAX
            )
            corrente["ducking"] = _booleano(
                dichiarata.get("ducking"), bool(base["consente_ducking"])
            )
            if not base["consente_dissolvenze"]:
                corrente["fade_in_sec"] = 0.0
                corrente["fade_out_sec"] = 0.0
            if not base["consente_ducking"]:
                corrente["ducking"] = False
        tracce[ident] = corrente
    return {"tracce": tracce, "nota": str(dati.get("nota") or "")}


def leggi(progetto: dict[str, Any]) -> dict[str, Any]:
    """Il mixer **effettivo** del progetto: salvato se c'è, default storici se no."""
    preferenze = (progetto or {}).get("preferences") or {}
    return normalizza(preferenze.get("mixer"))


def guadagno(traccia: dict[str, Any]) -> float:
    """Il guadagno da applicare: il muto è 0, non la sparizione della traccia."""
    if traccia.get("muto"):
        return 0.0
    return float(traccia.get("volume") or 0.0)


def applica_al_piano(
    piano: dict[str, Any],
    mixer: Optional[dict[str, Any]] = None,
    *,
    volume_progetto: Optional[float] = None,
) -> dict[str, Any]:
    """Scrive i valori del mixer nel piano audio che `render_mix` consuma.

    Modifica il piano in copia e restituisce la copia: chi chiama non ha sorprese
    sull'oggetto che aveva in mano. `volume_progetto` è il moltiplicatore storico
    del progetto per la firma (0,9 di default), così il fader resta relativo.
    """
    import copy

    piano = copy.deepcopy(piano or {})
    cfg = normalizza(mixer)
    tracce = cfg["tracce"]
    firma_progetto = 0.9 if volume_progetto is None else float(volume_progetto)

    # voce
    voce = tracce["voce"]
    piano["voice_volume"] = guadagno(voce)
    piano["voice_fade_in_sec"] = float(voce["fade_in_sec"])
    piano["voice_fade_out_sec"] = float(voce["fade_out_sec"])

    # musica (con dissolvenze e ducking)
    musica = tracce["musica"]
    piano["music_volume"] = guadagno(musica)
    piano["music_fade_in_sec"] = float(musica["fade_in_sec"])
    piano["music_fade_out_sec"] = float(musica["fade_out_sec"])

    # firma: il fader del mixer è relativo al volume del progetto
    firma = dict(piano.get("firma") or {})
    fader = tracce["firma"]
    firma["volume"] = round(firma_progetto * float(fader["volume"]) / 0.9, 4)
    firma["fade_in_sec"] = float(fader["fade_in_sec"])
    firma["fade_out_sec"] = float(fader["fade_out_sec"])
    firma["muto"] = bool(fader["muto"])
    firma["ducking_musica"] = bool(firma.get("ducking_musica")) and bool(musica["ducking"])
    piano["firma"] = firma

    # effetti: il guadagno della traccia moltiplica il gain di ogni cue
    effetti = tracce["effetti"]
    gain_effetti = guadagno(effetti)
    cues: list[dict[str, Any]] = []
    for cue in piano.get("sfx_cues") or []:
        cue = dict(cue)
        cue["gain"] = round(float(cue.get("gain") or 0.22) * (gain_effetti / 0.22), 4)
        cue["muto_traccia"] = bool(effetti["muto"])
        cues.append(cue)
    piano["sfx_cues"] = cues

    # clip
    clip_cfg = tracce["clip"]
    gain_clip = guadagno(clip_cfg)
    clips: list[dict[str, Any]] = []
    for clip in piano.get("clip_audio") or []:
        clip = dict(clip)
        clip["gain"] = round(float(clip.get("gain") or 0.6) * (gain_clip / 0.6), 4)
        clip["muto_traccia"] = bool(clip_cfg["muto"])
        clip["fade_in_sec"] = float(clip_cfg["fade_in_sec"])
        clip["fade_out_sec"] = float(clip_cfg["fade_out_sec"])
        clips.append(clip)
    piano["clip_audio"] = clips

    piano["mixer"] = cfg
    return piano


def _piano_progetto(director: Any, project_id: str) -> tuple[dict[str, Any], dict[str, Any], list[Any]]:
    """Il piano audio del progetto, costruito *senza* montare nulla.

    `plan_audio` non tocca ffmpeg: serve a sapere quali sorgenti esistono davvero
    (musica scelta, ambienti delle scene, audio delle clip, firma) prima di
    promettere un ascolto.
    """
    progetto, scene = director._project_scenes(project_id)
    preferenze = progetto.get("preferences") or {}
    # 3.7.5 — la firma si legge dal piano audio del progetto: prima si cercava
    # `reel_spec.firma` (chiave inesistente) e il Mixer dichiarava «nessuna firma»
    # mentre il montaggio la suonava. Ora i due leggono la stessa decisione.
    from kora_studio.agents import piano_composizione

    decisioni_audio = piano_composizione.audio_del_progetto(progetto, scene)
    traccia_firma = decisioni_audio.get("firma") or {}
    firma_cfg = traccia_firma.get("config") or {}
    firma: dict[str, Any] = {
        "richiesta": bool(traccia_firma.get("richiesta")),
        "stato": traccia_firma.get("stato"),
        "origine": traccia_firma.get("origine"),
        "motivo": traccia_firma.get("motivo"),
        "montabile": bool(traccia_firma.get("montabile")),
        "chiamate_api": 0,
    }
    if traccia_firma.get("richiesta"):
        # 3.7.5.3 (Fase 0-ter) — un solo resolver per tutti i consumatori: entra la
        # decisione intera (stato, origine, motivo), non solo il config; senza client
        # la firma si riusa o non si monta, e un blocco si dichiara nel piano.
        from kora_studio.core import firma_resolver

        try:
            risoluzione = firma_resolver.risolvi_per_reel(traccia_firma, client=None)
            firma = {"richiesta": True, **firma, **risoluzione}
            if risoluzione.get("blocco"):
                firma["motivo"] = risoluzione["blocco"].get("messaggio") or risoluzione.get("motivo")
        except Exception as errore:  # dichiarato, non silenzioso: il piano non monta la firma
            firma.update(
                {
                    "montabile": False,
                    "bloccato": True,
                    "errore": f"{type(errore).__name__}: {errore}",
                    "motivo": "risoluzione della firma non riuscita: nessun ripiego automatico",
                }
            )
    clip_cues: list[dict[str, Any]] = []
    try:
        from kora_studio.agents.production_json import _clip_audio

        clip_cues, _senza = _clip_audio(scene, director.vault)
    except Exception:
        clip_cues = []
    # 3.7.5 — musica e ambienti sono decisioni persistenti (`preferences.musica`,
    # `preferences.ambienti`), materializzate dal JSON all'importazione
    preferenza_musica = preferenze.get("musica") or {}
    piano = director.sound_designer.plan_audio(
        scenes=scene,
        preset=progetto.get("preset") or "cinematic_identity",
        preferred_music_id=preferenza_musica.get("id"),
        include_music=True,
        music_start_sec=float(preferenza_musica.get("inizio_secondi") or 0.0),
        music_volume=preferenza_musica.get("volume"),
        voice_volume=float(preferenza_musica.get("volume_voce") or 1.05),
        ambienti=(preferenze.get("ambienti") or {}),
        firma=firma,
        clip_audio=clip_cues,
    )
    piano["decisioni_audio"] = decisioni_audio
    return progetto, piano, scene


def _sorgenti(director: Any, project_id: str, traccia: str) -> list[dict[str, Any]]:
    """Le sorgenti reali di una traccia: file che esistono, non promesse."""
    progetto = director.get_project(project_id) or {}
    preferenze = progetto.get("preferences") or {}

    if traccia == "voce":
        try:
            progetto_scene, _ = director._project_scenes(project_id)
        except Exception:
            progetto_scene = progetto
        candidati = [
            (progetto_scene or {}).get("output_video_path"),
        ]
        percorso = None
        for chiave in ("voce", "voiceover_path", "voce_file"):
            percorso = (preferenze.get(chiave) if isinstance(preferenze.get(chiave), str) else None) or percorso
        # il voiceover vive nella cartella del progetto: si cerca lì
        try:
            cartella = director.project_dir_for(project_id)
        except Exception:
            cartella = None
        if cartella and cartella.is_dir():
            for candidato in sorted(cartella.glob("voce*")):
                if candidato.suffix.lower() in {".mp3", ".wav", ".m4a", ".aac"}:
                    percorso = str(candidato)
                    break
            for candidato in sorted(cartella.glob("*voiceover*")):
                if candidato.suffix.lower() in {".mp3", ".wav", ".m4a", ".aac"}:
                    percorso = percorso or str(candidato)
        return [{"file": percorso, "nota": "voiceover del progetto"}] if percorso else []

    try:
        _, piano, _scene = _piano_progetto(director, project_id)
    except Exception:
        return []

    if traccia == "firma":
        firma = piano.get("firma") or {}
        percorso = firma.get("file_path")
        return [{"file": str(percorso), "nota": "firma istituzionale approvata"}] if percorso else []
    if traccia == "musica":
        musica = piano.get("music") or {}
        percorso = musica.get("file_path")
        return [{"file": str(percorso), "nota": str(musica.get("name") or "traccia del progetto")}] if percorso else []
    if traccia == "effetti":
        return [
            {"file": str(cue.get("file_path")), "nota": f"ambiente della scena {cue.get('scene_number', '?')}"}
            for cue in (piano.get("sfx_cues") or [])
            if cue.get("file_path")
        ]
    if traccia == "clip":
        return [
            {"file": str(clip.get("file_path")), "nota": "audio originale della clip"}
            for clip in (piano.get("clip_audio") or [])
            if clip.get("file_path")
        ]
    return []


def _scrivi_preferenze(director: Any, project_id: str, preferenze: dict[str, Any], summary: str) -> None:
    """Salva le preferenze e crea una revisione: il mixer è tracciato come il resto."""
    import json as _json

    from kora_studio.db.database import utcnow_iso

    with director.db.session() as conn:
        conn.execute(
            "UPDATE projects SET preferences_json = ?, updated_at = ? WHERE id = ?",
            (_json.dumps(preferenze, ensure_ascii=False), utcnow_iso(), project_id),
        )
    director.save_project_snapshot(project_id, summary, "Mixer 3.7.4")


def ascolto(director: Any, project_id: str, traccia: str) -> dict[str, Any]:
    """Un file con la **sola** traccia richiesta, allo stesso volume del mix.

    Serve a sentire cosa c'è sotto: se la traccia non ha sorgenti reali lo dice,
    invece di restituire un silenzio che sembra un guasto.
    """
    if traccia not in TRACCE_PER_ID:
        return {"ok": False, "motivo": f"traccia sconosciuta: {traccia}"}
    progetto = director.get_project(project_id)
    if not progetto:
        return {"ok": False, "motivo": f"progetto non trovato: {project_id}"}
    from kora_studio.agents import firma as _firma

    mixer = leggi(progetto)
    sorgenti = [s for s in _sorgenti(director, project_id, traccia) if s.get("file") and Path(str(s["file"])).is_file()]
    if not sorgenti:
        dettaglio = ""
        if traccia == "firma":
            decisione_firma = _firma.decisione(progetto)
            dettaglio = (
                f" ({decisione_firma.get('motivo')}; stato: {decisione_firma.get('stato')}, "
                f"origine: {decisione_firma.get('origine')})"
            )
        return {
            "ok": False,
            "motivo": (
                f"la traccia «{TRACCE_PER_ID[traccia]['etichetta']}» non ha sorgenti in questo progetto"
                + dettaglio
            ),
            "traccia": traccia,
            "volume": mixer["tracce"][traccia]["volume"],
            "decisione": (_firma.decisione(progetto).get("stato") if traccia == "firma" else None),
        }

    from kora_studio.media_tools import run_ffmpeg

    cartella = Path(director.project_dir_for(project_id)) / "mixer"
    cartella.mkdir(parents=True, exist_ok=True)
    uscita = cartella / f"ascolto_{traccia}.mp3"
    gain = max(guadagno(mixer["tracce"][traccia]), 0.0001)
    if len(sorgenti) == 1:
        comando = [
            "-y",
            "-i",
            sorgenti[0]["file"],
            "-af",
            f"volume={gain:.3f}",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            str(uscita),
        ]
    else:
        ingressi: list[str] = []
        filtri: list[str] = []
        etichette: list[str] = []
        for indice, sorgente in enumerate(sorgenti):
            ingressi.extend(["-i", sorgente["file"]])
            filtri.append(f"[{indice}:a]volume={gain:.3f}[a{indice}]")
            etichette.append(f"[a{indice}]")
        filtri.append(
            f"{''.join(etichette)}amix=inputs={len(etichette)}:duration=longest:normalize=0[out]"
        )
        comando = [
            "-y",
            *ingressi,
            "-filter_complex",
            ";".join(filtri),
            "-map",
            "[out]",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            str(uscita),
        ]
    try:
        run_ffmpeg(comando)
    except Exception as errore:  # pragma: no cover - dipende da ffmpeg
        return {"ok": False, "motivo": f"ascolto non riuscito: {errore}"}
    return {
        "ok": True,
        "traccia": traccia,
        "etichetta": TRACCE_PER_ID[traccia]["etichetta"],
        "file": str(uscita),
        "volume": mixer["tracce"][traccia]["volume"],
        "muto": bool(mixer["tracce"][traccia]["muto"]),
        "gain_applicato": round(guadagno(mixer["tracce"][traccia]), 3),
        "sorgenti": len(sorgenti),
    }


def _preferenze_mixer(progetto: dict[str, Any]) -> dict[str, Any]:
    """Le preferenze del progetto, in copia: il mixer scrive solo la sua chiave."""
    return dict((progetto or {}).get("preferences") or {})


def salva(
    director: Any,
    project_id: str,
    modifiche: dict[str, Any],
    *,
    motivo: str = "Mixer",
) -> dict[str, Any]:
    """Salva solo le tracce dichiarate, conservando la versione precedente."""
    progetto = director.get_project(project_id)
    if not progetto:
        raise KeyError(f"progetto non trovato: {project_id}")
    preferenze = _preferenze_mixer(progetto)
    attuale = leggi(progetto)
    richieste = (modifiche or {}).get("tracce") or modifiche or {}
    if isinstance(richieste, list):
        richieste = {str(t.get("id")): t for t in richieste if isinstance(t, dict)}
    unite = {ident: dict(valori) for ident, valori in attuale["tracce"].items()}
    for ident, valori in richieste.items():
        if ident not in TRACCE_PER_ID or not isinstance(valori, dict):
            continue
        unite[ident].update(
            {
                chiave: valore
                for chiave, valore in valori.items()
                if chiave in {"volume", "muto", "fade_in_sec", "fade_out_sec", "ducking"}
            }
        )
    nuovo = normalizza({"tracce": unite, "nota": attuale.get("nota")})
    if nuovo == attuale:
        # 3.7.5.3 (Modulo A) — salvare gli stessi valori non è un salvataggio: non
        # scrive, non sposta l'undo e non crea una revisione. Prima ogni «salva»
        # produceva una voce di archivio indistinguibile dalla precedente.
        return {
            "ok": True,
            "mixer": nuovo,
            "modificate": [],
            "nota": "valori identici a quelli salvati: nulla è cambiato",
            "revisione": {
                "revisione": progetto.get("current_version"),
                "creata": False,
                "motivo": "valori identici: nessuna scrittura, nessuna revisione",
            },
        }
    preferenze["mixer_undo"] = attuale
    preferenze["mixer"] = nuovo
    _scrivi_preferenze(director, project_id, preferenze, motivo)
    return {
        "ok": True,
        "mixer": nuovo,
        "modificate": sorted(
            ident
            for ident in richieste
            if ident in TRACCE_PER_ID
            and (
                abs(float(unite[ident].get("volume") or 0) - float(attuale["tracce"][ident].get("volume") or 0)) > 1e-9
                or bool(unite[ident].get("muto")) != bool(attuale["tracce"][ident].get("muto"))
                or abs(float(unite[ident].get("fade_in_sec") or 0) - float(attuale["tracce"][ident].get("fade_in_sec") or 0)) > 1e-9
                or abs(float(unite[ident].get("fade_out_sec") or 0) - float(attuale["tracce"][ident].get("fade_out_sec") or 0)) > 1e-9
            )
        ),
        "nota": "i valori valgono dal prossimo render: il video attuale è precedente",
        # 3.7.5.3 (Modulo A) — il salvataggio dice cosa ha prodotto: una revisione nuova
        # oppure «nulla è cambiato». Prima l'interfaccia diceva sempre «salvato», anche
        # quando l'archivio non riceveva nulla di distinguibile.
        "revisione": (
            director.ultimo_salvataggio()
            if hasattr(director, "ultimo_salvataggio")
            else {}
        ),
    }


def ripristina(director: Any, project_id: str) -> dict[str, Any]:
    """Torna ai valori precedenti all'ultimo salvataggio."""
    progetto = director.get_project(project_id)
    if not progetto:
        raise KeyError(f"progetto non trovato: {project_id}")
    preferenze = _preferenze_mixer(progetto)
    precedente = preferenze.get("mixer_undo")
    if not precedente:
        return {"ok": False, "motivo": "nessun salvataggio precedente da ripristinare"}
    preferenze["mixer"] = normalizza(precedente)
    preferenze.pop("mixer_undo", None)
    _scrivi_preferenze(director, project_id, preferenze, "Mixer: ripristino")
    return {"ok": True, "mixer": preferenze["mixer"]}


def imposta_firma(
    director: Any,
    project_id: str,
    *,
    stato: str,
    motivo: str = "",
) -> dict[str, Any]:
    """Accende, spegne o riporta alla predefinita la firma **di questo progetto**.

    È l'unico modo per cambiare la decisione senza reimportare il JSON: scrive
    `preferences.firma_vocale`, conserva i parametri già scelti, crea una
    revisione e dichiara obsoleto il mix audio (che la firma la contiene).

    Non sintetizza nulla e non tocca l'asset del brand: `chiamate_api` è 0 per
    costruzione.
    """
    from kora_studio.agents import firma as _firma

    richiesto = str(stato or "").strip().lower().replace(" ", "_")
    if richiesto in ("attiva", "attivo", "on", "accesa", "true", "si", "sì"):
        richiesto = "attiva"
    elif richiesto in ("disattivata", "spenta", "off", "false", "no"):
        richiesto = "disattivata"
    elif richiesto in ("non_specificata", "predefinita", "auto", "default"):
        richiesto = "non_specificata"
    else:
        return {
            "ok": False,
            "motivo": f"stato non riconosciuto: «{stato}» (ammessi: attiva, disattivata, non_specificata)",
            "chiamate_api": 0,
        }

    progetto = director.get_project(project_id)
    if not progetto:
        raise KeyError(f"progetto non trovato: {project_id}")
    preferenze = _preferenze_mixer(progetto)
    prima = _firma.decisione(preferenze)

    if richiesto == "non_specificata":
        preferenze.pop("firma_vocale", None)
    else:
        dichiarato = preferenze.get("firma_vocale")
        base = dict(dichiarato) if isinstance(dichiarato, dict) else {}
        if not base:
            # si parte dalla dichiarazione del reel_spec, se c'è: è già una scelta
            archiviato = (preferenze.get("reel_spec") or {}).get("firma_vocale")
            base = dict(archiviato) if isinstance(archiviato, dict) else {}
        if not base:
            base = _firma._config_da_brand()  # parametri della firma approvata
        base["stato"] = richiesto
        base["abilitata"] = richiesto == "attiva"
        base.setdefault("firma_id", _firma.ID_ISTITUZIONALE)
        preferenze["firma_vocale"] = base

    dopo = _firma.decisione(preferenze)
    cambiata = prima["impronta"] != dopo["impronta"]
    if cambiata:
        _scrivi_preferenze(
            director,
            project_id,
            preferenze,
            motivo or f"Mixer: firma {richiesto.replace('_', ' ')}",
        )
        try:
            director.invalidate_audio(project_id, f"firma {richiesto}")
        except Exception:
            pass
    return {
        "ok": True,
        "cambiata": cambiata,
        "stato": dopo["stato"],
        "abilitata": dopo["abilitata"],
        "montabile": dopo["montabile"],
        "origine": dopo["origine"],
        "motivo": dopo["motivo"],
        "chiamate_api": 0,
        "decisione": dopo,
    }


def stato(director: Any, project_id: str) -> dict[str, Any]:
    """Tutto ciò che il pannello deve mostrare, compreso ciò che non può fare."""
    progetto = director.get_project(project_id)
    if not progetto:
        raise KeyError(f"progetto non trovato: {project_id}")
    mixer = leggi(progetto)
    render: dict[str, Any] = {}
    try:
        from kora_studio.agents import render_state

        render = render_state.stato(progetto, Path(director.project_dir_for(project_id)))
    except Exception:
        render = {}
    tracce = []
    for base in TRACCE:
        ident = base["id"]
        tracce.append(
            {
                **base,
                **mixer["tracce"][ident],
                "presente": bool(_sorgenti(director, project_id, ident)),
            }
        )
    from kora_studio.agents import firma as _firma

    # 3.7.5.2 — la stessa decisione del montaggio e del preflight
    decisione_firma = _firma.decisione(progetto)
    return {
        "ok": True,
        "project_id": project_id,
        "mixer": mixer,
        "tracce": tracce,
        "firma": {
            "stato": decisione_firma.get("stato"),
            "abilitata": decisione_firma.get("abilitata"),
            "montabile": decisione_firma.get("montabile"),
            "origine": decisione_firma.get("origine"),
            "motivo": decisione_firma.get("motivo"),
            "coerenza": decisione_firma.get("coerenza"),
            "predefinita": decisione_firma.get("predefinita"),
            "firma": decisione_firma.get("firma"),
            "impronta": decisione_firma.get("impronta"),
            "comandi": ["attiva", "disattivata", "non_specificata"],
        },
        "render": {
            "stato": (render or {}).get("stato"),
            "messaggio": (render or {}).get("messaggio"),
            "revisione_video": (render or {}).get("revisione_video"),
        },
        "limiti": {"volume": [VOLUME_MIN, VOLUME_MAX], "dissolvenza_sec": [0.0, DISSOLVENZA_MAX]},
        "nota": "le modifiche valgono dal prossimo render: il video resta quello della revisione indicata",
    }
