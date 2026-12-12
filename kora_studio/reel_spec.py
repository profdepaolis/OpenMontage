"""Importazione di un Reel «scritto fuori» (ChatGPT) dentro KORA.

Perché esiste: l'utente progetta la campagna dove vuole (per esempio in un
progetto ChatGPT con la filosofia KORA), ma il Reel deve nascere con le regole
dell'app: stesse inquadrature, stessi movimenti, stesse durate, stesse voci.
Qui un file JSON dichiarato (`kora-reel/1`) diventa scene vere, senza che
nessuno debba ricopiare a mano.

Regole di questa unità:
- tutto è verificato **prima** di creare il progetto: o si importa intero, o non
  si importa nulla (niente progetti a metà);
- i limiti sono espliciti e restituiti da `limiti()`: sono gli stessi che
  finiscono nel documento da dare a ChatGPT;
- il testo della voce non viene mai riscritto: se è troppo lungo si **avvisa**,
  non si taglia;
- nessun valore inventato: se un campo manca e non ha un default sensato, è un
  errore con il percorso esatto (`scene[2].movimento`).
"""

from __future__ import annotations

import math
import uuid
from typing import Any, Optional

FPS = 25
FORMATO = "kora-reel/1"

PRESET = (
    "KORA Cinematic Identity",
    "KORA Experience",
    "KORA Seasonal",
    "KORA Editorial",
    "KORA Custom",
)

VOCI = ("brando", "tiziana", "felice")

INQUADRATURE = (
    "campo_ampio",
    "piano_medio",
    "dettaglio_ravvicinato",
    "primissimo_piano",
    "outro_logo",
)

MOVIMENTI = (
    "slow_push_in",
    "slow_pull_out",
    "pan_left",
    "pan_right",
    "tilt_up",
    "tilt_down",
    "micro_parallax",
    "static_breathe",
)

TRANSIZIONI = ("cross_dissolve", "warm_fade", "cut_on_motion", "fade_black")

MODALITA = ("AUTO", "GUIDATA")

#: etichette italiane: nel file si può scrivere «campo ampio» o «campo_ampio»
SINONIMI_INQUADRATURA = {
    "campo ampio": "campo_ampio",
    "campo lungo": "campo_ampio",
    "wide": "campo_ampio",
    "piano medio": "piano_medio",
    "medium": "piano_medio",
    "dettaglio": "dettaglio_ravvicinato",
    "dettaglio ravvicinato": "dettaglio_ravvicinato",
    "close up": "dettaglio_ravvicinato",
    "primissimo piano": "primissimo_piano",
    "primissimo": "primissimo_piano",
    "logo": "outro_logo",
    "chiusura": "outro_logo",
}

SINONIMI_MOVIMENTO = {
    "carrello avanti": "slow_push_in",
    "zoom in": "slow_push_in",
    "push in": "slow_push_in",
    "carrello indietro": "slow_pull_out",
    "zoom out": "slow_pull_out",
    "panoramica sinistra": "pan_left",
    "pan sinistra": "pan_left",
    "panoramica destra": "pan_right",
    "pan destra": "pan_right",
    "tilt su": "tilt_up",
    "tilt giù": "tilt_down",
    "tilt giu": "tilt_down",
    "parallasse": "micro_parallax",
    "fermo": "static_breathe",
    "statico": "static_breathe",
}

SINONIMI_TRANSIZIONE = {
    "dissolvenza": "cross_dissolve",
    "dissolvenza incrociata": "cross_dissolve",
    "fade caldo": "warm_fade",
    "stacco": "cut_on_motion",
    "cut": "cut_on_motion",
    "nero": "fade_black",
    "fade a nero": "fade_black",
}

#: limiti dichiarati a chi scrive il Reel (e verificati qui)
LIMITI = {
    "scene_min": 4,
    "scene_max": 9,
    "durata_scena_min_sec": 2.0,
    "durata_scena_max_sec": 8.0,
    "durata_reel_min_sec": 15.0,
    "durata_reel_max_sec": 45.0,
    "parole_al_secondo_max": 2.6,
    "sottotitolo_caratteri_max": 84,
    "formati_materiale": [".jpg", ".jpeg", ".png", ".heic", ".mp4", ".mov", ".m4v"],
}


class ReelSpecError(ValueError):
    """Il file non è importabile. `problemi` elenca ogni errore con il suo percorso."""

    def __init__(self, problemi: list[str]):
        self.problemi = problemi
        super().__init__("; ".join(problemi))


def _norm(valore: Any) -> str:
    return str(valore or "").strip()


def _enum(valore: Any, ammessi: tuple[str, ...], sinonimi: dict[str, str], campo: str, problemi: list[str]) -> str:
    grezzo = _norm(valore).lower().replace("-", "_")
    if not grezzo:
        problemi.append(f"{campo}: manca (valori ammessi: {', '.join(ammessi)})")
        return ""
    candidato = sinonimi.get(grezzo.replace("_", " "), grezzo)
    if candidato not in ammessi and grezzo in ammessi:
        candidato = grezzo
    if candidato not in ammessi:
        problemi.append(f"{campo}: «{valore}» non è ammesso (usa uno di: {', '.join(ammessi)})")
        return ""
    return candidato


def _numero(valore: Any, campo: str, problemi: list[str]) -> float:
    try:
        numero = float(valore)
    except (TypeError, ValueError):
        problemi.append(f"{campo}: serve un numero (trovato: {valore!r})")
        return 0.0
    if math.isnan(numero) or numero <= 0:
        problemi.append(f"{campo}: deve essere maggiore di zero")
        return 0.0
    return numero


def normalizza(dati: dict[str, Any]) -> dict[str, Any]:
    """Trasforma il file in una descrizione pronta per il regista.

    Restituisce `{"progetto": {...}, "scene": [...], "avvisi": [...]}`.
    Solleva `ReelSpecError` se qualcosa impedisce un import onesto.
    """
    problemi: list[str] = []
    avvisi: list[str] = []

    if not isinstance(dati, dict):
        raise ReelSpecError(["Il file deve essere un oggetto JSON."])
    formato = _norm(dati.get("formato") or FORMATO)
    if formato != FORMATO:
        problemi.append(f"formato: atteso «{FORMATO}» (trovato «{formato}»)")

    grezzo_prog = dati.get("progetto") if isinstance(dati.get("progetto"), dict) else dati
    titolo = _norm(grezzo_prog.get("titolo") or grezzo_prog.get("title"))
    if not titolo:
        problemi.append("progetto.titolo: obbligatorio")
    tema = _norm(grezzo_prog.get("tema") or grezzo_prog.get("theme")) or titolo
    preset = _norm(grezzo_prog.get("preset")) or "KORA Cinematic Identity"
    if preset not in PRESET:
        problemi.append(f"progetto.preset: «{preset}» non è ammesso (usa: {', '.join(PRESET)})")
    voce = _norm(grezzo_prog.get("voce") or grezzo_prog.get("voice") or "brando").lower()
    if voce not in VOCI:
        problemi.append(f"progetto.voce: «{voce}» non è ammesso (usa: {', '.join(VOCI)})")
    senza_voce = bool(grezzo_prog.get("senza_voce", False))
    modalita = _norm(grezzo_prog.get("modalita") or "GUIDATA").upper()
    if modalita not in MODALITA:
        problemi.append(f"progetto.modalita: usa AUTO o GUIDATA (trovato «{modalita}»)")
    fps = int(_numero(grezzo_prog.get("fps") or FPS, "progetto.fps", problemi) or FPS)
    if fps != FPS:
        avvisi.append(f"progetto.fps: KORA lavora a {FPS} fps, il file chiedeva {fps}. Uso {FPS}.")
        fps = FPS

    scene_grezze = dati.get("scene")
    if not isinstance(scene_grezze, list) or not scene_grezze:
        raise ReelSpecError(problemi + ["scene: serve una lista con almeno una scena"])

    scene: list[dict[str, Any]] = []
    mute_senza_titolo: list[str] = []
    for indice, grezza in enumerate(scene_grezze):
        percorso = f"scene[{indice}]"
        if not isinstance(grezza, dict):
            problemi.append(f"{percorso}: deve essere un oggetto")
            continue
        numero = grezza.get("numero", indice + 1)
        try:
            numero = int(numero)
        except (TypeError, ValueError):
            problemi.append(f"{percorso}.numero: serve un intero")
            continue
        durata = _numero(grezza.get("durata_secondi", grezza.get("durata")), f"{percorso}.durata_secondi", problemi)
        if durata:
            if durata < LIMITI["durata_scena_min_sec"] or durata > LIMITI["durata_scena_max_sec"]:
                problemi.append(
                    f"{percorso}.durata_secondi: {durata:g} s fuori intervallo "
                    f"({LIMITI['durata_scena_min_sec']:g}–{LIMITI['durata_scena_max_sec']:g} s)"
                )
        testo_voce = _norm(grezza.get("voce") or grezza.get("spoken_text") or grezza.get("testo_voce"))
        sottotitolo = _norm(grezza.get("sottotitolo") or grezza.get("subtitle_text") or "")
        titolo_schermo = _norm(grezza.get("titolo_schermo") or "")
        # 3.6.20 — un teaser può non avere voce: la scena muta si accetta, ma se
        # il Reel altrove parla, quella scena deve almeno dire qualcosa a schermo.
        # La decisione si prende dopo aver visto tutte le scene (sotto).
        if not testo_voce and not titolo_schermo:
            mute_senza_titolo.append(percorso)
        if durata and testo_voce:
            parole = len([p for p in testo_voce.split() if p])
            ammesse = LIMITI["parole_al_secondo_max"] * durata
            if parole > ammesse:
                avvisi.append(
                    f"{percorso}: {parole} parole in {durata:g} s ({parole / durata:.1f}/s): "
                    f"la voce rischia di correre. Massimo consigliato {int(ammesse)} parole."
                )
        if len(sottotitolo) > LIMITI["sottotitolo_caratteri_max"]:
            avvisi.append(
                f"{percorso}.sottotitolo: {len(sottotitolo)} caratteri, oltre i "
                f"{LIMITI['sottotitolo_caratteri_max']} leggibili in {durata:g} s."
            )
        if not sottotitolo and testo_voce:
            avvisi.append(f"{percorso}.sottotitolo: vuoto, userò il testo della voce.")
        if not testo_voce and not sottotitolo and not titolo_schermo:
            avvisi.append(f"{percorso}: scena affidata solo al materiale e al suono.")

        scena = {
            "numero": numero,
            "durata_secondi": durata,
            "narrative_goal": _norm(grezza.get("obiettivo") or grezza.get("narrative_goal")) or "scena",
            "spoken_text": testo_voce,
            "subtitle_text": sottotitolo or testo_voce,
            "shot_framing": _enum(
                grezza.get("inquadratura", "piano_medio"),
                INQUADRATURE,
                SINONIMI_INQUADRATURA,
                f"{percorso}.inquadratura",
                problemi,
            ),
            "camera_motion": _enum(
                grezza.get("movimento", "static_breathe"),
                MOVIMENTI,
                SINONIMI_MOVIMENTO,
                f"{percorso}.movimento",
                problemi,
            ),
            "transition": _enum(
                grezza.get("transizione", "cross_dissolve"),
                TRANSIZIONI,
                SINONIMI_TRANSIZIONE,
                f"{percorso}.transizione",
                problemi,
            ),
            "materiale": _norm(grezza.get("materiale") or grezza.get("asset") or ""),
            "perche": _norm(grezza.get("perche") or grezza.get("visual_rationale") or ""),
            "sfx": _norm(grezza.get("sfx") or ""),
            "titolo_schermo": titolo_schermo,
            "outro": bool(grezza.get("outro", False)),
        }
        scene.append(scena)

    parlato = [s for s in scene if s["spoken_text"].strip()]
    if scene and not parlato:
        # nessuna scena parla: è un Reel muto, e lo dichiariamo noi per scritto
        senza_voce = True
        avvisi.append(
            "Nessuna scena ha testo di voce: questo è un Reel muto (musica, suoni, testi a schermo). "
            "Se doveva avere la voce fuori campo, aggiungi i testi e reimporta."
        )
    elif not senza_voce and mute_senza_titolo:
        problemi.append(
            "scene senza voce e senza titolo a schermo in un Reel narrato: "
            + ", ".join(mute_senza_titolo)
            + ". Scrivi il testo della voce, oppure un titolo a schermo, "
            "oppure dichiara «senza_voce: true» nel progetto se è un teaser muto."
        )
    elif senza_voce and len(parlato) < len(scene):
        avvisi.append(
            f"{len(scene) - len(parlato)} scena/e senza voce dentro un Reel con voce: "
            "è una scelta, ma controlla che i titoli a schermo bastino."
        )

    numeri = [s["numero"] for s in scene]
    if len(set(numeri)) != len(numeri):
        problemi.append("scene: i numeri di scena sono ripetuti")
    if scene and sorted(numeri) != list(range(1, len(scene) + 1)):
        avvisi.append("scene: numerazione non continua da 1, la rinumero io.")
        for posizione, scena in enumerate(sorted(scene, key=lambda s: s["numero"]), start=1):
            scena["numero"] = posizione
        scene = sorted(scene, key=lambda s: s["numero"])

    if len(scene) < LIMITI["scene_min"] or len(scene) > LIMITI["scene_max"]:
        problemi.append(
            f"scene: {len(scene)} scene, KORA ne gestisce da {LIMITI['scene_min']} a {LIMITI['scene_max']}"
        )
    durata_totale = round(sum(s["durata_secondi"] for s in scene), 3)
    if scene and (
        durata_totale < LIMITI["durata_reel_min_sec"] or durata_totale > LIMITI["durata_reel_max_sec"]
    ):
        problemi.append(
            f"durata totale: {durata_totale:g} s, fuori intervallo "
            f"({LIMITI['durata_reel_min_sec']:g}–{LIMITI['durata_reel_max_sec']:g} s)"
        )

    if scene and not scene[-1]["outro"]:
        avvisi.append("scene: nessuna scena finale dichiarata con «outro»: la chiusura non è garantita.")

    musica = dati.get("musica") if isinstance(dati.get("musica"), dict) else {}
    if problemi:
        raise ReelSpecError(problemi)

    return {
        "progetto": {
            "titolo": titolo,
            "tema": tema,
            "preset": preset,
            "voce": voce,
            "modalita": modalita,
            "fps": fps,
            "durata_secondi": durata_totale,
            "obiettivo": _norm(grezzo_prog.get("obiettivo") or ""),
            "pubblico": _norm(grezzo_prog.get("pubblico") or ""),
            "call_to_action": _norm(grezzo_prog.get("call_to_action") or ""),
            "caption_source": "editorial",
            "senza_voce": senza_voce,
        },
        "scene": scene,
        "musica": {
            "brano": _norm(musica.get("brano") or ""),
            "volume": musica.get("volume"),
            "entrata": _norm(musica.get("entrata") or ""),
            "note": _norm(musica.get("note") or ""),
        },
        "avvisi": avvisi,
    }


def costruisci_scene(normalizzato: dict[str, Any], fps: int = FPS) -> list[Any]:
    """Crea le `StoryboardScene` vere con i tempi in frame, contigui."""
    from kora_studio.db.models import StoryboardScene

    scene = []
    cursore = 0
    for scena in normalizzato["scene"]:
        frame = max(1, int(round(scena["durata_secondi"] * fps)))
        inizio = cursore
        fine = cursore + frame
        scene.append(
            StoryboardScene(
                scene_number=scena["numero"],
                start_frame=inizio,
                end_frame=fine,
                duration_frames=frame,
                start_sec=round(inizio / fps, 3),
                end_sec=round(fine / fps, 3),
                duration_sec=round(frame / fps, 3),
                narrative_goal=scena["narrative_goal"],
                spoken_text=scena["spoken_text"],
                voice_id=normalizzato["progetto"]["voce"],
                subtitle_text=scena["subtitle_text"],
                visual_rationale=scena["perche"],
                shot_framing=scena["shot_framing"],
                camera_motion=scena["camera_motion"],
                transition=scena["transition"],
                sfx_category=scena["sfx"] or None,
                music_cue="musica_cinematic" if normalizzato["musica"]["brano"] else None,
                title_text=scena["titolo_schermo"] or None,
                is_outro=scena["outro"],
                scene_uid=uuid.uuid4().hex,
                asset_mode="outro" if scena["outro"] else "original",
            )
        )
        cursore = fine
    return scene


def limiti() -> dict[str, Any]:
    """I limiti in forma leggibile: sono la parte «contratto» del file da dare a ChatGPT."""
    return {
        "formato": FORMATO,
        "fps": FPS,
        **LIMITI,
        "preset_ammessi": list(PRESET),
        "voci_ammesse": list(VOCI),
        "inquadrature_ammesse": list(INQUADRATURE),
        "movimenti_ammessi": list(MOVIMENTI),
        "transizioni_ammesse": list(TRANSIZIONI),
        "modalita_ammesse": list(MODALITA),
        "sinonimi_accettati": {
            "inquadratura": SINONIMI_INQUADRATURA,
            "movimento": SINONIMI_MOVIMENTO,
            "transizione": SINONIMI_TRANSIZIONE,
        },
    }
