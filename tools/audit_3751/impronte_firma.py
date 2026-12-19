#!/usr/bin/env python3
"""Le impronte e la firma sonora: che cosa la cache **non** vede — sola lettura.

Misura, sugli stessi dati, due cose:

1. il **piano audio** cambia quando il blocco `firma_vocale` viene aggiunto al JSON;
2. l'**impronta del render** (`render_state.impronta_progetto`) e l'**impronta del
   mix** (`Director.audio_signature`) restano identiche.

Se (1) cambia e (2) no, un progetto può passare da «senza firma» a «con firma»
restando dichiarato aggiornato: il manifest video non lo vede, e l'anteprima
può riusare il mix vecchio.

Uso::

    .venv/bin/python tools/audit_3751/impronte_firma.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
JSON_TEASER02 = RADICE / "consegna_3.7.5" / "evidenze" / "riproduzione" / "teaser02_contratto.json"
BLOCCO = {
    "abilitata": True,
    "profilo": "brando",
    "testo": "Kora. The Art of Being.",
    "usa_asset_approvato": True,
    "posizione": "outro",
    "volume": 0.9,
    "ducking_musica": True,
    "ingresso_secondi": 0.2,
    "dissolvenza_musica_sec": 0.8,
    "velocita": 0.88,
}


def _prefs(grezzo: dict) -> dict:
    from kora_studio import reel_spec
    from kora_studio.agents import piano_composizione

    normalizzato = reel_spec.normalizza(dict(grezzo))
    progetto = normalizzato.get("progetto") or {}
    prefs = {
        "origine": "chatgpt_reel_spec",
        "senza_voce": not bool(progetto.get("voiceover_abilitato")),
        "voiceover_abilitato": bool(progetto.get("voiceover_abilitato")),
        "senza_audio": bool(progetto.get("senza_audio")),
        "reel_spec": {
            "firma_vocale": normalizzato.get("firma_vocale") or {},
            "musica": normalizzato.get("musica"),
        },
    }
    return piano_composizione.materializza_stato_iniziale(prefs, normalizzato)


def _misura(etichetta: str, prefs: dict) -> dict:
    from kora_studio.agents import director as _director
    from kora_studio.agents import piano_composizione, render_state
    from kora_studio.db.models import StoryboardScene

    audio = piano_composizione.audio_del_progetto({"preferences": prefs}, [])
    firma = audio.get("firma") or {}
    def _scena(numero: int, secondo_inizio: float, durata: float, outro: bool) -> StoryboardScene:
        return StoryboardScene(
            scene_number=numero,
            scene_uid=f"scena-{numero}",
            narrative_goal="",
            duration_sec=durata,
            duration_frames=round(durata * 25),
            start_sec=secondo_inizio,
            end_sec=secondo_inizio + durata,
            start_frame=round(secondo_inizio * 25),
            end_frame=round((secondo_inizio + durata) * 25),
            spoken_text="",
            subtitle_text="",
            voice_id="brando",
            screen_texts=[],
            is_outro=outro,
        )

    scene = [_scena(1, 0.0, 6.0, False), _scena(2, 6.0, 5.0, True)]
    progetto = {"preferences": prefs, "preset": "cinematic_identity", "fps": 25, "storyboard": []}
    return {
        "percorso": etichetta,
        "piano_firma_richiesta": firma.get("richiesta"),
        "piano_firma_volume": firma.get("volume"),
        "impronta_render": render_state.impronta_progetto(progetto, scene=scene),
        "impronta_mix": _director.KoraDirector.audio_signature(scene, 25),
    }


def main() -> int:
    grezzo = json.loads(JSON_TEASER02.read_text(encoding="utf-8"))
    corretto = dict(grezzo)
    audio = dict(corretto.get("audio") or {})
    audio["firma_vocale"] = dict(BLOCCO)
    corretto["audio"] = audio

    senza = _misura("JSON senza audio.firma_vocale", _prefs(grezzo))
    con = _misura("JSON con audio.firma_vocale", _prefs(corretto))

    for voce in (senza, con):
        print(f"\n{voce['percorso']}")
        print(f"   piano audio · firma richiesta : {voce['piano_firma_richiesta']} (volume {voce['piano_firma_volume']})")
        print(f"   impronta del render           : {voce['impronta_render'][:32]}…")
        print(f"   impronta del mix              : {voce['impronta_mix']}")

    print("\n   il piano cambia :", senza["piano_firma_richiesta"] != con["piano_firma_richiesta"])
    print("   impronta render cambia :", senza["impronta_render"] != con["impronta_render"])
    print("   impronta mix cambia    :", senza["impronta_mix"] != con["impronta_mix"])
    print(
        "\n   lettura: la firma entra nel piano e nel mix, ma non in nessuna delle due\n"
        "   impronte; il mix è dichiarato valido da `Director.audio_signature`, che\n"
        "   guarda solo testo, voce, durata e outro delle scene."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
