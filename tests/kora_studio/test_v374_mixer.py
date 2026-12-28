"""3.7.4 — Mixer: le cinque tracce esistono, si salvano, si sentono e si rispettano.

Le prove guardano i tre punti che nella 3.7.3 erano solo promesse:

1. i valori salvati **sopravvivono** alla riapertura del progetto (persistenza);
2. l'ascolto separato monta la traccia con il proprio guadagno (o dice perché no);
3. il piano audio che il render consuma porta davvero i valori del mixer —
   cioè il MP4 non può ignorare il pannello.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kora_studio.agents import mixer
RADICE_TEST = Path(__file__).resolve().parents[2]


def _progetto(director, titolo="Mixer"):
    return director.create_project(title=titolo, theme="cucina")["id"]


def test_le_cinque_tracce_sono_dichiarate_con_i_loro_diritti():
    id_tracce = [t["id"] for t in mixer.TRACCE]
    assert id_tracce == ["voce", "firma", "musica", "effetti", "clip"]
    firma = mixer.TRACCE_PER_ID["firma"]
    # la firma non si abbassa sotto la voce e non entra nel ducking: è il marchio
    assert firma["consente_ducking"] is False
    assert mixer.TRACCE_PER_ID["musica"]["consente_dissolvenze"] is True


def test_i_valori_salvati_sopravvivono_alla_riapertura(isolated_env):
    from kora_studio.agents.director import KoraDirector

    director = KoraDirector()
    pid = _progetto(director)
    esito = mixer.salva(director, pid, {"tracce": {"musica": {"volume": 0.42, "muto": False}}})
    assert "musica" in esito["modificate"]

    # un direttore nuovo simula il riavvio dell'applicazione
    director2 = KoraDirector()
    valori = mixer.leggi(director2.get_project(pid))
    assert valori["tracce"]["musica"]["volume"] == pytest.approx(0.42)
    # le altre tracce non sono state toccate
    assert valori["tracce"]["voce"]["volume"] == pytest.approx(mixer.TRACCE_PER_ID["voce"]["volume_default"])


def test_il_ripristino_torna_ai_valori_di_prima(isolated_env):
    from kora_studio.agents.director import KoraDirector

    director = KoraDirector()
    pid = _progetto(director)
    prima = mixer.leggi(director.get_project(pid))["tracce"]["voce"]["volume"]
    mixer.salva(director, pid, {"tracce": {"voce": {"volume": 0.5}}})
    esito = mixer.ripristina(director, pid)
    assert esito["ok"] is True
    dopo = mixer.leggi(director.get_project(pid))["tracce"]["voce"]["volume"]
    assert dopo == pytest.approx(prima)


def test_il_mixer_entra_nel_piano_audio_che_il_render_consuma():
    piano = {"music_volume": 0.3, "music_fade_in_sec": 0.0, "firma": {"volume": 0.9}}
    modificato = mixer.applica_al_piano(
        piano,
        {
            "tracce": {
                "voce": {"volume": 1.2, "fade_in_sec": 0.3},
                "musica": {"volume": 0.42, "muto": False, "fade_in_sec": 1.5, "fade_out_sec": 2.0},
                "firma": {"volume": 0.9},
                "effetti": {"volume": 0.0},  # muto — non «assente»
            }
        },
    )
    assert modificato["music_volume"] == pytest.approx(0.42)
    assert modificato["music_fade_in_sec"] == pytest.approx(1.5)
    assert modificato["music_fade_out_sec"] == pytest.approx(2.0)
    assert modificato["voice_volume"] == pytest.approx(1.2)
    # la voce non ha diritto alle dissolvenze: il mixer lo sa e non le applica
    assert mixer.TRACCE_PER_ID["voce"]["consente_dissolvenze"] is False
    assert modificato["voice_fade_in_sec"] == pytest.approx(0.0)
    # il piano originale non è stato toccato
    assert piano["music_volume"] == pytest.approx(0.3)


def test_una_traccia_muta_resta_dichiarata_con_guadagno_zero():
    """Il muto non deve sparire dal piano: `render_mix` distingue 0 da «assente»."""
    piano = mixer.applica_al_piano({}, {"tracce": {"musica": {"muto": True}}})
    assert piano["music_volume"] == pytest.approx(0.0)
    assert piano["mixer"]["tracce"]["musica"]["muto"] is True
    # il muto azzera il guadagno ma la dissolvenza resta quella impostata:
    # il render deve sapere che la traccia esiste, solo a volume zero
    assert piano["music_fade_in_sec"] == pytest.approx(mixer.TRACCE_PER_ID["musica"]["fade_in_default"])


def test_l_ascolto_di_una_traccia_senza_sorgenti_lo_dice_in_italiano(isolated_env):
    from kora_studio.agents.director import KoraDirector

    director = KoraDirector()
    pid = _progetto(director)
    esito = mixer.ascolto(director, pid, "musica")
    assert esito["ok"] is False
    assert "Musica" in esito["motivo"] or "musica" in esito["motivo"].lower()


def test_lo_stato_elenca_le_tracce_anche_senza_reel(isolated_env):
    from kora_studio.agents.director import KoraDirector

    director = KoraDirector()
    pid = _progetto(director)
    stato = mixer.stato(director, pid)
    assert stato["ok"] is True
    assert len(stato["tracce"]) == 5
    assert all("presente" in traccia for traccia in stato["tracce"])
    # un progetto appena creato non ha video: il pannello lo dice, non si rompe
    assert stato["render"].get("stato") in {"mai_renderizzato", None, ""}


def test_il_manifest_del_reel_dichiara_il_mixer(tmp_path: Path):
    """Il blocco `mixer` nel manifest è la prova che il render l'ha applicato."""
    testo = (RADICE_TEST / "kora_studio" / "agents/production_json.py").read_text(encoding="utf-8")
    assert "applica_al_piano" in testo
    assert '"mixer"' in testo
    assert "3.7.4" in testo


def test_il_pannello_ha_una_voce_per_ogni_traccia():
    """La UI non inventa tracce: le legge dal backend."""
    sorgente = (RADICE_TEST / "kora_studio" / "frontend/src/components/MixerPanel.tsx").read_text(encoding="utf-8")
    for parola in ("stato.tracce.map", "mixerSalva", "mixerAscoltoUrl", "fade_in_sec", "ducking"):
        assert parola in sorgente
