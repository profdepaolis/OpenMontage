"""3.7.0 — Errore 01: nessun Reel esce muto «per omissione».

Tre livelli:
1. `audio_qc` misura davvero l'energia (silenzio ≠ «audio piano»);
2. `render_mix` si rifiuta di produrre un mix vuoto se il silenzio non è dichiarato;
3. se il mix esce comunque silenzioso, la produzione si ferma invece di esportare.
I test che richiedono FFmpeg si dichiarano saltati quando il binario non c'è:
non si finge un PASS.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from kora_studio.agents import audio_qc
from kora_studio.agents.sound_designer import MixAudioVuoto, SoundDesigner
from kora_studio.db.database import Database
from kora_studio.vault.sound_library import SoundLibrary

FFMPEG = shutil.which("ffmpeg")
serve_ffmpeg = pytest.mark.skipif(not FFMPEG, reason="FFmpeg non disponibile in questo ambiente")


def _tono(percorso: Path, secondi: float = 2.0, frequenza: int = 440) -> Path:
    subprocess.run(
        [FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi",
         "-i", f"sine=frequency={frequenza}:duration={secondi}",
         "-c:a", "libmp3lame", "-b:a", "128k", str(percorso)],
        check=True, timeout=60,
    )
    return percorso


def _silenzio(percorso: Path, secondi: float = 2.0) -> Path:
    subprocess.run(
        [FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi",
         "-i", f"anullsrc=channel_layout=stereo:sample_rate=48000",
         "-t", str(secondi), "-c:a", "libmp3lame", str(percorso)],
        check=True, timeout=60,
    )
    return percorso


@pytest.fixture()
def sound_designer(tmp_path: Path) -> SoundDesigner:
    return SoundDesigner(SoundLibrary(Database(tmp_path / "kora_data" / "k.db")))


# --------------------------------------------------------------------------- #
# Livello 1 — la misura
# --------------------------------------------------------------------------- #
@serve_ffmpeg
def test_un_tono_e_audio_udibile(tmp_path: Path):
    esito = audio_qc.verifica_audio(_tono(tmp_path / "tono.mp3"))
    assert esito["stato"] == "ok"
    assert esito["ha_stream_audio"] is True
    assert esito["silenzio"] is False
    assert esito["picco_db"] is not None


@serve_ffmpeg
def test_il_silenzio_digitale_viene_riconosciuto(tmp_path: Path):
    esito = audio_qc.verifica_audio(_silenzio(tmp_path / "muto.mp3"))
    assert esito["stato"] == "muto"
    assert esito["silenzio"] is True
    assert "silenzio" in esito["messaggio"].lower()


@serve_ffmpeg
def test_silenzio_richiesto_non_e_un_errore(tmp_path: Path):
    esito = audio_qc.verifica_audio(_silenzio(tmp_path / "muto.mp3"), atteso_audio=False)
    assert esito["stato"] == "non_richiesto"


def test_file_inesistente_non_diventa_mai_un_pass(tmp_path: Path):
    esito = audio_qc.verifica_audio(tmp_path / "non_esiste.mp4")
    assert esito["stato"] == "non_verificato"
    assert esito["esiste"] is False


@serve_ffmpeg
def test_video_senza_audio_viene_dichiarato_assente(tmp_path: Path):
    video = tmp_path / "muto.mp4"
    subprocess.run(
        [FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i",
         "color=c=black:s=320x240:d=1", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video)],
        check=True, timeout=60,
    )
    esito = audio_qc.verifica_audio(video)
    assert esito["ha_stream_audio"] is False
    assert esito["stato"] == "assente"


# --------------------------------------------------------------------------- #
# Livello 2 — il mix si rifiuta di essere vuoto
# --------------------------------------------------------------------------- #
def test_mix_senza_alcuna_sorgente_si_ferma(sound_designer: SoundDesigner, tmp_path: Path):
    with pytest.raises(MixAudioVuoto) as errore:
        sound_designer.render_mix(
            total_duration_sec=3.0,
            audio_plan={"music": None, "include_music": False, "sfx_cues": []},
            voice_audio_path=None,
            output_wav=tmp_path / "mix.wav",
        )
    assert "muto" in str(errore.value).lower()
    assert not (tmp_path / "mix.wav").exists()


def test_musica_richiesta_ma_mancante_non_viene_sostituita(sound_designer: SoundDesigner, tmp_path: Path):
    with pytest.raises(MixAudioVuoto) as errore:
        sound_designer.render_mix(
            total_duration_sec=3.0,
            audio_plan={
                "music": {"name": "Traccia scelta", "file_path": str(tmp_path / "non_c_e.mp3")},
                "include_music": True,
                "sfx_cues": [],
            },
            voice_audio_path=None,
            output_wav=tmp_path / "mix.wav",
        )
        assert "non disponibile su disco" in str(errore.value) or "non trovata" in str(errore.value)


@serve_ffmpeg
def test_mix_con_musica_reale_produce_audio_udibile(sound_designer: SoundDesigner, tmp_path: Path):
    musica = _tono(tmp_path / "musica.mp3", secondi=4.0, frequenza=220)
    piano = {
        "music": {"name": "Tono", "file_path": str(musica)},
        "include_music": True,
        "music_volume": 0.5,
        "sfx_cues": [],
    }
    uscita = sound_designer.render_mix(
        total_duration_sec=3.0, audio_plan=piano, voice_audio_path=None, output_wav=tmp_path / "mix.wav"
    )
    assert uscita.is_file()
    verifica = piano["mix_verifica"]
    assert verifica["stato"] == "ok"
    assert verifica["ha_stream_audio"] is True


@serve_ffmpeg
def test_silenzio_dichiarato_produce_davvero_un_file_silenzioso(sound_designer: SoundDesigner, tmp_path: Path):
    piano = {"music": None, "include_music": False, "sfx_cues": [], "silenzio_esplicito": True}
    uscita = sound_designer.render_mix(
        total_duration_sec=2.0, audio_plan=piano, voice_audio_path=None, output_wav=tmp_path / "muto.wav"
    )
    assert uscita.is_file()
    assert piano["mix_verifica"]["stato"] in ("non_richiesto", "muto")


def test_il_silenzio_esplicito_arriva_dal_piano_audio(sound_designer: SoundDesigner):
    piano = sound_designer.plan_audio(
        scenes=[], preset="cinematic_identity", include_music=False, consenti_silenzio=True
    )
    assert piano["silenzio_esplicito"] is True
    piano2 = sound_designer.plan_audio(scenes=[], preset="cinematic_identity", include_music=False)
    assert piano2["silenzio_esplicito"] is False


# --------------------------------------------------------------------------- #
# Livello 3 — audio e video finiscono insieme
# --------------------------------------------------------------------------- #
@serve_ffmpeg
def test_sincronia_audio_video(tmp_path: Path):
    clip = tmp_path / "clip.mp4"
    subprocess.run(
        [FFMPEG, "-y", "-loglevel", "error",
         "-f", "lavfi", "-i", "color=c=black:s=320x240:d=2",
         "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(clip)],
        check=True, timeout=90,
    )
    esito = audio_qc.sincronia_audio_video(clip)
    assert esito["ok"] is True
    assert esito["scarto_sec"] <= 0.35
