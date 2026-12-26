"""RC5 · A-RC4-07 / A-RC4-09 — la cache delle clip si misura, il montaggio dice dove perde.

Il difetto: una clip **troncata** restava valida per sempre, perché si guardava
solo l'esistenza del file e la sua dimensione in byte. Il reel usciva a 624
fotogrammi invece di 625 e nessuno se ne accorgeva.

Questi test usano FFmpeg davvero (quello di `imageio-ffmpeg`, come in produzione)
e clip vere: nessuna simulazione del decodificatore.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from kora_studio.agents import cinematic_editor, scene_cache
from kora_studio.agents.cinematic_editor import CinematicEditor

FFMPEG = shutil.which("ffmpeg") or __import__("imageio_ffmpeg").get_ffmpeg_exe()
serve_ffmpeg = pytest.mark.skipif(not FFMPEG, reason="FFmpeg non disponibile")

FPS = 25


def _clip(percorso: Path, frame: int, *, fps: int = FPS) -> Path:
    """Una clip vera di `frame` fotogrammi, prodotta da FFmpeg (testsrc)."""
    import subprocess

    percorso.parent.mkdir(parents=True, exist_ok=True)
    # RC5.2 (P2-bis): il montaggio scrive su `.tmp` — il formato va dichiarato
    contenitore = [] if percorso.suffix.lower() in (".mp4", ".mov", ".mkv") else ["-f", "mp4"]
    subprocess.run(
        [
            FFMPEG,
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"testsrc=size=108x192:rate={fps}:duration={frame / fps + 1:.3f}",
            "-frames:v",
            str(frame),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            *contenitore,
            str(percorso),
        ],
        check=True,
        capture_output=True,
        timeout=120,
    )
    return percorso


def _scena(frame: int = 25, numero: int = 1) -> SimpleNamespace:
    return SimpleNamespace(
        scene_number=numero,
        selected_asset_id="ast_1",
        is_outro=False,
        duration_frames=frame,
        crop_focus=None,
        shot_plan=None,
        camera_motion="slow_push_in",
        motion_intensity=1.0,
        motion_easing="ease_in_out",
        motion_speed=1.0,
        composition="regola_terzi",
        trim_in_sec=None,
        trim_out_sec=None,
        shot_source="stock",
        duration_sec=frame / FPS,
    )


class _ScenaConDump(SimpleNamespace):
    """Una scena che sa descriversi come le vere (`model_dump`), senza dipendere dal DB."""

    def __init__(self, frame: int = 25, numero: int = 1) -> None:
        super().__init__(**_scena(frame=frame, numero=numero).__dict__)

    def model_dump(self) -> dict:
        return {chiave: valore for chiave, valore in self.__dict__.items()}


class VaultFinto:
    def __init__(self, asset: dict) -> None:
        self.asset = asset

    def get_asset(self, asset_id: str):
        return self.asset if asset_id == self.asset["id"] else None

    def get_logo_asset(self):
        return None


def _editor(asset_path: Path) -> CinematicEditor:
    import hashlib

    sha = hashlib.sha256(asset_path.read_bytes()).hexdigest()
    vault = VaultFinto(
        {
            "id": "ast_1",
            "sha256": sha,
            "media_type": "video",
            "working_path": str(asset_path),
            "original_path": str(asset_path),
            "authenticity_status": "originale",
            "filename": asset_path.name,
            "category": "Broll",
        }
    )
    editor = CinematicEditor.__new__(CinematicEditor)
    editor.vault = vault
    editor.media_lab = None
    editor.colorist = None
    editor.opzioni_outro = {}
    return editor


def _contrassegna(editor: CinematicEditor, scena, clip: Path, sorgente_sha: str) -> dict:
    """Scrive il contrassegno come farebbe il montaggio, senza rigenerare la clip."""
    eseguibile = cinematic_editor.eseguibile_ffmpeg()
    misura = scene_cache.misura_clip(clip)
    return scene_cache.scrivi_contrassegno(
        clip,
        {
            "sorgente_sha": sorgente_sha,
            "frame_attesi": scena.duration_frames,
            "frame_decodificati": misura["frame_decodificati"],
            "fps": FPS,
            "larghezza": 108,
            "altezza": 192,
            "codec": misura["codec"],
            "eseguibile": {"percorso": eseguibile["percorso"], "versione": eseguibile["versione"]},
            "eseguibile_sha": eseguibile["sha256"],
        },
    )


# ------------------------------------------------------------------ 1. la misura
@serve_ffmpeg
def test_la_misura_conta_i_fotogrammi_decodificati(tmp_path):
    """La verità è il decodificatore, non il numero dichiarato dal contenitore."""
    clip = _clip(tmp_path / "clip.mp4", 25)
    misura = scene_cache.misura_clip(clip)
    assert misura["leggibile"] is True
    assert misura["frame_decodificati"] == 25
    assert misura["fps"] == pytest.approx(25.0, abs=0.01)
    assert (misura["larghezza"], misura["altezza"]) == (108, 192)
    assert misura["codec"] == "h264"
    assert len(misura["sha256"]) == 64


@serve_ffmpeg
def test_una_clip_troncata_non_e_valida_e_dice_perche(tmp_path):
    clip = _clip(tmp_path / "troncata.mp4", 10)
    esito = scene_cache.valida(clip, attesi_frame=25, fps=FPS, larghezza=108, altezza=192)
    assert esito["valida"] is False
    assert "frame_diversi" in esito["motivi"]
    assert "non_tracciata" in esito["motivi"], "senza contrassegno non si presume nulla"
    assert any("fotogrammi" in frase for frase in esito["spiegazione"])


@serve_ffmpeg
def test_un_file_illeggibile_e_un_anomalia_non_una_clip_valida(tmp_path):
    rotto = tmp_path / "rotto.mp4"
    rotto.write_bytes(b"\x00" * 4096)
    misura = scene_cache.misura_clip(rotto)
    assert misura["leggibile"] is False
    assert misura["errore"], "un file rotto deve dire come si è rotto"
    esito = scene_cache.valida(rotto, attesi_frame=25)
    assert esito["valida"] is False
    assert "non_leggibile" in esito["motivi"]


# ------------------------------------------------- 2. la diagnosi dello stadio
def test_la_diagnosi_dice_in_quale_stadio_si_perde_il_fotogramma():
    """Tre numeri, tre diagnosi diverse: piano, clip, montaggio."""
    assert scene_cache.diagnosi_frame(attesi=625, clip=625, finale=625)["stadio"] == "nessuno"

    perso_nelle_clip = scene_cache.diagnosi_frame(attesi=625, clip=624, finale=624)
    assert perso_nelle_clip["stadio"] == "clip"
    assert perso_nelle_clip["coerente"] is False
    assert "624" in perso_nelle_clip["dettaglio"] and "625" in perso_nelle_clip["dettaglio"]

    perso_al_montaggio = scene_cache.diagnosi_frame(attesi=625, clip=625, finale=624)
    assert perso_al_montaggio["stadio"] == "montaggio"

    non_misurabile = scene_cache.diagnosi_frame(attesi=625, clip=None, finale=625)
    assert non_misurabile["stadio"] == "non_misurabile"
    assert "clip" in non_misurabile["dettaglio"]


# ------------------------------------------------- 3. riuso della clip: solo se misurata
@serve_ffmpeg
def test_la_clip_valida_porta_il_contrassegno_e_si_riusa(tmp_path):
    clip = _clip(tmp_path / "asset.mp4", 40)
    editor = _editor(clip)
    scena = _scena(frame=25)
    scenes_dir = tmp_path / "scene_cache"
    scenes_dir.mkdir()

    chiave = editor._scene_cache_key(scena, editor.vault.asset["sha256"], 12.0) + "_108x192"
    cache = scenes_dir / f"scene_01_{chiave}.mp4"
    shutil.copyfile(_clip(scenes_dir / "temp.mp4", 25), cache)
    _contrassegna(editor, scena, cache, editor.vault.asset["sha256"])

    percorso, stat = editor._render_scene_clip(
        scena, {"default_warmth": 12.0}, scenes_dir, fps=FPS, width=108, height=192
    )
    assert percorso == cache
    assert stat["cache_hit"] is True, "una clip misurata e contrassegnata si riusa"
    assert stat["frame_decodificati"] == 25
    assert "misurata" in stat["cache_motivo"]


@serve_ffmpeg
def test_senza_contrassegno_la_clip_non_e_presunta_valida(tmp_path):
    """Clip senza contrassegno: `non_tracciata` — si rigenera una volta, e si dichiara."""
    from kora_studio.agents import scene_cache as sc

    clip = _clip(tmp_path / "asset.mp4", 40)
    editor = _editor(clip)
    scena = _scena(frame=25)
    scenes_dir = tmp_path / "scene_cache"
    scenes_dir.mkdir()

    chiave = editor._scene_cache_key(scena, editor.vault.asset["sha256"], 12.0)
    cache = scenes_dir / f"scene_01_{chiave}.mp4"
    shutil.copyfile(_clip(scenes_dir / "temp.mp4", 25), cache)

    esito = sc.valida(cache, attesi_frame=25, fps=FPS, larghezza=108, altezza=192)
    assert esito["valida"] is False
    assert "non_tracciata" in esito["motivi"]

    # la rigenerazione vera è provata dal test successivo; qui si prova il giudizio
    assert sc.leggi_contrassegno(cache) is None


@serve_ffmpeg
def test_una_clip_troncata_non_si_riusa_e_il_montaggio_torna_coerente(tmp_path):
    """La clip troncata in cache non si riusa: rigenerata, il montaggio torna coerente."""
    asset = _clip(tmp_path / "asset.mp4", 40)
    editor = _editor(asset)
    scena = _scena(frame=25)
    scenes_dir = tmp_path / "scene_cache"
    scenes_dir.mkdir()

    chiave = editor._scene_cache_key(scena, editor.vault.asset["sha256"], 12.0) + "_108x192"
    cache = scenes_dir / f"scene_01_{chiave}.mp4"
    # la clip in cache è **troncata**: 10 fotogrammi invece di 25
    shutil.copyfile(_clip(scenes_dir / "temp.mp4", 10), cache)
    _contrassegna(editor, scena, cache, editor.vault.asset["sha256"])

    # il render vero non può girare con un Colorist finto: si sostituisce la sola
    # scrittura del file, lasciando la misura finale a FFmpeg
    def finto_ffmpeg(args, timeout=300):
        _clip(Path(args[-1]), 25)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    originale = cinematic_editor.run_ffmpeg
    cinematic_editor.run_ffmpeg = finto_ffmpeg
    try:
        editor.colorist = SimpleNamespace(
            analyze_video_sample=lambda *a, **k: {"luminosita": 0.5, "saturazione": 0.5, "temperatura": 5000},
            compute_adaptive_grade=lambda *a, **k: {"filter": "null", "adjustments": {}},
        )
        percorso, stat = editor._render_scene_clip(
            scena, {"default_warmth": 12.0}, scenes_dir, fps=FPS, width=108, height=192
        )
    finally:
        cinematic_editor.run_ffmpeg = originale

    assert percorso == cache
    assert stat["cache_hit"] is False, "la clip troncata non si riusa"
    assert "frame_diversi" in stat["rigenerata"]["motivi"]
    assert stat["frame_decodificati"] == 25
    assert stat["clip_completa"] is True
    contrassegno = scene_cache.leggi_contrassegno(cache)
    assert contrassegno["frame_decodificati"] == 25
    assert contrassegno["eseguibile_sha"], "il contrassegno dichiara l'eseguibile"


@serve_ffmpeg
def test_una_clip_incompleta_ferma_il_montaggio(tmp_path):
    """Se il file prodotto resta corto, il montaggio si ferma con i numeri in chiaro."""
    asset = _clip(tmp_path / "asset.mp4", 40)
    editor = _editor(asset)
    scena = _scena(frame=25)
    scenes_dir = tmp_path / "scene_cache"
    scenes_dir.mkdir()
    editor.colorist = SimpleNamespace(
        analyze_video_sample=lambda *a, **k: {"luminosita": 0.5, "saturazione": 0.5, "temperatura": 5000},
        compute_adaptive_grade=lambda *a, **k: {"filter": "null", "adjustments": {}},
    )

    def ffmpeg_che_sbaglia(args, timeout=300):
        _clip(Path(args[-1]), 10)  # produce 10 fotogrammi invece di 25
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    originale = cinematic_editor.run_ffmpeg
    cinematic_editor.run_ffmpeg = ffmpeg_che_sbaglia
    try:
        with pytest.raises(scene_cache.AnomaliaClipFrame) as errore:
            editor._render_scene_clip(
                scena, {"default_warmth": 12.0}, scenes_dir, fps=FPS, width=108, height=192
            )
    finally:
        cinematic_editor.run_ffmpeg = originale
    assert "attesi 25" in str(errore.value)
    assert "decodificati 10" in str(errore.value)


# ------------------------------------------- 4. il grafo del render, con gli eseguibili
@serve_ffmpeg
def test_il_montaggio_deposita_il_grafo_con_eseguibili_e_misure(tmp_path):
    """Il grafo del render esiste, dichiara l'eseguibile e i tre conteggi."""
    class Scena(_ScenaConDump):
        pass

    scene = [Scena(frame=25, numero=n) for n in (1, 2)]
    editor = CinematicEditor.__new__(CinematicEditor)
    editor.opzioni_outro = {}
    attesi = sum(s.duration_frames for s in scene)

    stats = [
        {
            "scene_number": s.scene_number,
            "frame": s.duration_frames,
            "frame_decodificati": s.duration_frames,
            "cache_hit": True,
            "contrassegno": str(tmp_path / f"s{s.scene_number}.meta.json"),
            "eseguibile_sha": "0" * 64,
        }
        for s in scene
    ]
    # RC5.2 (P2): il precheck pretende input veri e contrassegnati PRIMA di ffmpeg
    for stat in stats:
        _contrassegna(
            editor, next(s for s in scene if s.scene_number == stat["scene_number"]),
            _clip(tmp_path / f"clip{stat['scene_number']}.mp4", stat["frame"]),
            "a" * 64,  # sorgente finta: basta un'impronta coerente col contrassegno
        )
        stat["contrassegno_impronta"] = scene_cache.leggi_contrassegno(
            tmp_path / f"clip{stat['scene_number']}.mp4"
        )["impronta"]
        stat["eseguibile_sha"] = None
    editor._render_scene_clip = lambda scena, *a, **k: (
        tmp_path / f"clip{scena.scene_number}.mp4",
        stats[scena.scene_number - 1],
    )

    def ffmpeg_che_monta(args, timeout=300):
        numero = attesi
        for argomento in args:
            if isinstance(argomento, str) and argomento.isdigit():
                if int(argomento) in (attesi, 25):
                    numero = attesi
        _clip(Path(args[-1]), numero)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    originale = cinematic_editor.run_ffmpeg
    cinematic_editor.run_ffmpeg = ffmpeg_che_monta
    try:
        risultato = editor.render_reel(
            project_id="prj_prova",
            title="prova",
            scenes=scene,
            preset="cinematic_identity",
            project_dir=tmp_path,
            audio_mix_path=None,
            output_mp4=tmp_path / "reel.mp4",
            include_subtitles=False,
            fps=FPS,
        )
    finally:
        cinematic_editor.run_ffmpeg = originale

    assert risultato["frame_attesi"] == attesi
    assert risultato["frame_clip"] == attesi
    assert risultato["frame_finale"] == attesi
    assert risultato["diagnosi_frame"]["stadio"] == "nessuno"

    grafo = json.loads((tmp_path / "render_graph.json").read_text(encoding="utf-8"))
    assert grafo["protocollo"] == "kora-render-graph/1"
    assert grafo["piano"]["attesi"] == attesi
    assert len(grafo["clip"]) == 2
    assert grafo["finale"]["frame_decodificati"] == attesi
    assert grafo["eseguibili"]["voce"]["sha256"], "il grafo dichiara l'eseguibile che ha montato"
    assert grafo["eseguibili"]["voce"]["versione"]
    assert grafo["filtri"] and grafo["comando"]["argomenti"]
