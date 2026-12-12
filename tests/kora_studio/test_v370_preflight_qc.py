"""3.7.0 — preflight prima del render e QC con esiti espliciti.

Il preflight deve fermare la produzione prima del montaggio; il QC non deve mai
dire PASS per un controllo che non è stato fatto (NOT TESTED ≠ PASS).
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from kora_studio.agents import reel_qc
from kora_studio.agents.production_json import preflight

FFMPEG = shutil.which("ffmpeg")
serve_ffmpeg = pytest.mark.skipif(not FFMPEG, reason="FFmpeg non disponibile")


# --------------------------------------------------------------------------- #
# Oggetti finti per il preflight
# --------------------------------------------------------------------------- #
class VaultFinto:
    def __init__(self, assets: dict[str, dict], logo: dict | None = None) -> None:
        self.assets = assets
        self.logo = logo

    def get_asset(self, asset_id: str):
        return self.assets.get(asset_id)

    def get_logo_asset(self):
        return self.logo


def _scena(numero=1, asset="ast_1", testi=None, durata=3.0, inizio=0.0, outro=False):
    return SimpleNamespace(
        scene_number=numero,
        selected_asset_id=asset,
        screen_texts=testi or [],
        duration_sec=durata,
        start_sec=inizio,
        is_outro=outro,
    )


def _progetto(**prefs):
    base = {
        "reel_spec": {"durata_secondi": 23.0, "musica": {"brano": "Minimal"}, "ambienti": {"vento": 0.5}},
        "senza_audio": False,
        "voiceover_abilitato": False,
    }
    base.update(prefs)
    return {"id": "prj_test", "title": "Teaser", "fps": 25, "preferences": base}


def _file(tmp_path: Path, nome: str = "clip.mp4") -> str:
    percorso = tmp_path / nome
    percorso.write_bytes(b"\x00" * 64)
    return str(percorso)


# --------------------------------------------------------------------------- #
# Preflight
# --------------------------------------------------------------------------- #
def test_preflight_ok_con_materiali_presenti(tmp_path: Path):
    clip = _file(tmp_path)
    esito = preflight(
        _progetto(),
        [_scena()],
        vault=VaultFinto({"ast_1": {"id": "ast_1", "original_path": clip}}),
        project_dir=tmp_path,
    )
    assert esito["ok"] is True
    assert all(c["esito"] != "FAIL" for c in esito["controlli"])


def test_preflight_blocca_la_scena_senza_materiale(tmp_path: Path):
    esito = preflight(
        _progetto(), [_scena(asset=None)], vault=VaultFinto({}), project_dir=tmp_path
    )
    assert esito["ok"] is False
    assert esito["blocchi"][0]["controllo"] == "Materiali"
    assert "nessun materiale" in esito["blocchi"][0]["dettaglio"]


def test_preflight_blocca_il_file_sparito(tmp_path: Path):
    esito = preflight(
        _progetto(),
        [_scena()],
        vault=VaultFinto({"ast_1": {"id": "ast_1", "original_path": str(tmp_path / "non_c_e.mp4")}}),
        project_dir=tmp_path,
    )
    assert esito["ok"] is False
    assert "file assente" in esito["blocchi"][0]["dettaglio"]


def test_preflight_blocca_voiceover_richiesto_senza_file(tmp_path: Path, monkeypatch):
    # 3.7.1 — senza Voice ID configurato il voiceover non è generabile: blocco
    import kora_studio.agents.production_json as pj

    monkeypatch.setattr(pj, "_voice_id_profilo", lambda profilo: "")
    clip = _file(tmp_path)
    esito = preflight(
        _progetto(voiceover_abilitato=True),
        [_scena()],
        vault=VaultFinto({"ast_1": {"id": "ast_1", "original_path": clip}}),
        project_dir=tmp_path,
    )
    assert esito["ok"] is False
    assert esito["blocchi"][0]["controllo"] == "Voiceover"


def test_preflight_con_senza_audio_non_chiede_voce_ne_musica(tmp_path: Path):
    clip = _file(tmp_path)
    esito = preflight(
        _progetto(senza_audio=True, voiceover_abilitato=False),
        [_scena()],
        vault=VaultFinto({"ast_1": {"id": "ast_1", "original_path": clip}}),
        project_dir=tmp_path,
    )
    assert esito["ok"] is True
    assert esito["senza_audio"] is True
    dettagli = {c["controllo"]: c for c in esito["controlli"]}
    assert "muto" in dettagli["Audio"]["dettaglio"].lower()


def test_preflight_avvisa_su_testi_oltre_la_scena(tmp_path: Path):
    clip = _file(tmp_path)
    esito = preflight(
        _progetto(),
        [_scena(testi=[{"testo": "x", "inizio": 0, "fine": 99}], durata=3.0)],
        vault=VaultFinto({"ast_1": {"id": "ast_1", "original_path": clip}}),
        project_dir=tmp_path,
    )
    testi = next(c for c in esito["controlli"] if c["controllo"] == "Testi a schermo")
    assert testi["esito"] == "WARNING"


# --------------------------------------------------------------------------- #
# QC
# --------------------------------------------------------------------------- #
def _video(tmp_path: Path, *, con_audio=True, silenzioso=False, secondi=1.0) -> Path:
    uscita = tmp_path / ("con.mp4" if con_audio else "muto.mp4")
    comando = [
        FFMPEG, "-y", "-loglevel", "error",
        "-f", "lavfi", "-i", f"color=c=navy:s=1080x1920:d={secondi}:r=25",
    ]
    if con_audio:
        sorgente = "anullsrc=channel_layout=stereo:sample_rate=48000" if silenzioso else "sine=frequency=440"
        comando += ["-f", "lavfi", "-i", f"{sorgente}:duration={secondi}"]
    comando += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-t", str(secondi)]
    if con_audio:
        comando += ["-c:a", "aac", "-b:a", "128k", "-shortest"]
    comando.append(str(uscita))
    subprocess.run(comando, check=True, timeout=180)
    return uscita


@serve_ffmpeg
def test_qc_pass_su_reel_corretto(tmp_path: Path):
    video = _video(tmp_path)
    esito = reel_qc.qc_reel(video, expected_duration_sec=1.0, scenes=[_scena()])
    assert esito["esito"] == "PASS", esito["falliti"]
    assert esito["pronto_per_pubblicazione"] is True


def test_qc_fail_su_file_mancante(tmp_path: Path):
    esito = reel_qc.qc_reel(tmp_path / "non_esiste.mp4")
    assert esito["esito"] == "FAIL"
    assert esito["pronto_per_pubblicazione"] is False


@serve_ffmpeg
def test_qc_fail_su_audio_silenzioso_non_richiesto(tmp_path: Path):
    video = _video(tmp_path, silenzioso=True)
    esito = reel_qc.qc_reel(video, expected_duration_sec=1.0, atteso_audio=True)
    assert esito["esito"] == "FAIL"
    assert any(c["controllo"] == "Audio udibile" and c["esito"] == "FAIL" for c in esito["controlli"])


@serve_ffmpeg
def test_qc_accetta_un_reel_muto_dichiarato(tmp_path: Path):
    video = _video(tmp_path, con_audio=False)
    esito = reel_qc.qc_reel(video, expected_duration_sec=1.0, atteso_audio=False)
    assert esito["pronto_per_pubblicazione"] is True
    assert any(c["controllo"] == "Audio" and c["esito"] == "PASS" for c in esito["controlli"])


@serve_ffmpeg
def test_qc_segnala_risoluzione_sbagliata(tmp_path: Path):
    video = _video(tmp_path)
    esito = reel_qc.qc_reel(video, expected_duration_sec=1.0, larghezza=720, altezza=1280)
    assert esito["esito"] == "FAIL"
    assert any(c["controllo"] == "Risoluzione" for c in esito["falliti"])


@serve_ffmpeg
def test_qc_conta_i_testi_disegnati(tmp_path: Path):
    video = _video(tmp_path)
    esito = reel_qc.qc_reel(
        video, expected_duration_sec=1.0, testi_richiesti=3, testi_disegnati=1
    )
    assert esito["esito"] == "FAIL"
    assert any(c["controllo"] == "Testi a schermo" for c in esito["falliti"])


@serve_ffmpeg
def test_qc_logo_non_testato_non_e_pass(tmp_path: Path):
    video = _video(tmp_path)
    esito = reel_qc.qc_reel(video, expected_duration_sec=1.0, logo_richiesto=True)
    assert any(c["controllo"] == "Impaginazione logo" and c["esito"] == "NOT TESTED" for c in esito["controlli"])
    assert esito["esito"] in ("WARNING", "PASS")


@serve_ffmpeg
def test_qc_dichiara_il_logo_originale_montato(tmp_path: Path):
    video = _video(tmp_path)
    esito = reel_qc.qc_reel(
        video, expected_duration_sec=1.0, logo_richiesto=True, logo_originale="/vault/LOGO KORA.PNG"
    )
    controllo = next(c for c in esito["controlli"] if c["controllo"] == "Logo originale")
    assert controllo["esito"] == "PASS"
    assert "LOGO KORA.PNG" in controllo["dettaglio"]
