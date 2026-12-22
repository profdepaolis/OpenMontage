"""RC5.1 — A-RC5-11: lo strumento del render reale.

Qui si prova lo **strumento**, non il render del Mac: le misure vengono
esercitate su un file costruito apposta (che non è una prova della correzione,
è la prova che il metro misura), e i prerequisiti mancanti devono produrre
NOT_TESTED, mai un PASS.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[2]
STRUMENTO = RADICE / "tools" / "collaudo_3753" / "collaudo_render_reale_3753.py"

pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("av") is None, reason="PyAV assente: le misure non si possono esercitare"
)


def _modulo():
    specifica = importlib.util.spec_from_file_location("collaudo_render_reale_3753", STRUMENTO)
    modulo = importlib.util.module_from_spec(specifica)
    specifica.loader.exec_module(modulo)  # type: ignore[union-attr]
    return modulo


@pytest.fixture(scope="module")
def video(tmp_path_factory) -> Path:
    """File di prova: 100 fotogrammi, 25 fps, 4 s di audio. Piccolo apposta."""
    cartella = tmp_path_factory.mktemp("video")
    uscita = cartella / "prova.mp4"
    from kora_studio.media_tools import find_ffmpeg

    ffmpeg = find_ffmpeg()
    assert ffmpeg, "ffmpeg non trovato dal motore"
    comando = [
        ffmpeg, "-y", "-loglevel", "error",
        "-f", "lavfi", "-i", "testsrc=size=216x384:rate=25",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=4",
        "-frames:v", "100", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest", str(uscita),
    ]
    esito = subprocess.run(comando, capture_output=True, text=True, timeout=600)
    assert uscita.is_file(), esito.stderr[-800:]
    return uscita


def test_le_misure_leggono_il_file_e_non_si_fidano(video: Path):
    modulo = _modulo()
    misure = modulo.misure_mp4(video)
    assert misure["fotogrammi"] == 100
    assert abs(misure["fps"] - 25.0) < 0.01
    assert (misure["larghezza"], misure["altezza"]) == (216, 384)
    assert misure["video_stream"] == 1
    assert misure["audio_stream"] == 1
    assert abs(misure["durata_video"] - 4.0) <= 0.1
    assert abs(misure["durata_audio"] - 4.0) <= 0.15


def test_le_attese_sono_quelle_della_specifica():
    modulo = _modulo()
    assert modulo.FRAME_ATTESI == 625
    assert modulo.FPS_ATTESI == 25
    assert modulo.DURATA_ATTESA == 25.0
    assert (modulo.LARGHEZZA, modulo.ALTEZZA) == (1080, 1920)


def test_senza_prerequisiti_dichiara_not_tested_e_non_pass(tmp_path: Path):
    rapporto = tmp_path / "render.json"
    esito = subprocess.run(
        [sys.executable, str(STRUMENTO), "--installazione", str(tmp_path / "vuoto"),
         "--db", str(tmp_path / "assente.db"), "--out", str(rapporto)],
        capture_output=True, text=True, timeout=300,
    )
    assert esito.returncode == 2
    dati = json.loads(rapporto.read_text(encoding="utf-8"))
    assert dati["protocollo"] == "kora-collaudo-render-reale/1"
    assert dati["conteggi"]["PASS"] == 0
    assert dati["conteggi"]["NOT_TESTED"] >= 1
    assert any("Installazione" in voce["prova"] for voce in dati["prove"])


def test_fase_4_senza_reale_dichiara_che_non_ha_reso_nulla(tmp_path: Path):
    rapporto = tmp_path / "fase4.json"
    esito = subprocess.run(
        ["bash", str(RADICE / "tools" / "collaudo_3753" / "collaudo_cumulativo_3753.sh"),
         "--fase", "4", "--db", str(tmp_path / "nessuno.db"), "--out", str(rapporto)],
        capture_output=True, text=True, timeout=300,
    )
    dati = json.loads(rapporto.read_text(encoding="utf-8"))
    prove = {voce["prova"]: voce["stato"] for voce in dati["prove"]}
    assert prove.get("Render eseguito da questo collaudo") == "NOT_TESTED"


def test_fase_4_reale_senza_database_e_not_tested(tmp_path: Path):
    rapporto = tmp_path / "fase4reale.json"
    esito = subprocess.run(
        ["bash", str(RADICE / "tools" / "collaudo_3753" / "collaudo_cumulativo_3753.sh"),
         "--fase", "4", "--reale", "--installazione", str(RADICE),
         "--out", str(rapporto)],
        capture_output=True, text=True, timeout=300,
    )
    assert esito.returncode == 2, esito.stdout[-1500:]
    dati = json.loads(rapporto.read_text(encoding="utf-8"))
    assert dati["conteggi"]["PASS"] == 0
