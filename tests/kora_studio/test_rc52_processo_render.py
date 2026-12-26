"""RC5.2 · regressioni del processo di render (non dei filtri).

I quattro test del pacchetto correttivo (12_PROPOSTA §P8), sulle garanzie
introdotte da P1 (stdin isolata), P2/P2-bis (precheck + scrittura atomica),
P4 (lock di produzione) e P6 (ri-derivazione validata alla duplicazione).

Nessun test qui tocca i filtri compositivi né i tempi: sono le garanzie di
ciclo di vita del processo — un `q` non può più troncare un montaggio, un
input non può cambiare sotto ffmpeg, due lavori non possono sovrapporsi,
una copia non porta derivati del sorgente.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from kora_studio import media_tools
from kora_studio.agents import cinematic_editor, scene_cache
from kora_studio.agents.cinematic_editor import CinematicEditor

FPS = 25


def _scena(numero: int, frame: int = 25):
    from kora_studio.db.models import StoryboardScene

    return StoryboardScene(
        scene_number=numero,
        start_frame=(numero - 1) * frame,
        end_frame=numero * frame,
        duration_frames=frame,
        start_sec=(numero - 1) * frame / FPS,
        end_sec=numero * frame / FPS,
        duration_sec=frame / FPS,
        narrative_goal="prova RC5.2",
        selected_asset_id="ast_prova",
        shot_source="stock",
    )


def _editor() -> CinematicEditor:
    editor = CinematicEditor.__new__(CinematicEditor)
    editor.opzioni_outro = {}
    return editor


# ------------------------------------------------------------------ P1
def test_run_ffmpeg_devnull_e_nostdin(monkeypatch, tmp_path):
    """P1: il figlio non eredita la tastiera — `q` non può più troncare nulla."""
    chiamate: dict = {}

    class FintoPopen:
        def __init__(self, argv, **kwargs):
            chiamate["argv"] = argv
            chiamate["kwargs"] = kwargs
            self.pid = 4242
            self.returncode = 0

        def communicate(self, timeout=None):
            return "ok", ""

        def kill(self):
            pass

    monkeypatch.setattr(media_tools.subprocess, "Popen", FintoPopen)
    monkeypatch.setattr(media_tools, "find_ffmpeg", lambda: "/bin/true")

    proc = media_tools.run_ffmpeg(["-nostdin", "-i", "in.mp4", "out.mp4"], timeout=5)

    assert chiamate["kwargs"].get("stdin") is subprocess.DEVNULL, "stdin isolata dal figlio"
    assert "-nostdin" in chiamate["argv"], "il comando dichiara -nostdin"
    assert proc._kora_pid == 4242
    assert proc._kora_cwd
    assert proc._kora_avviato_utc and proc._kora_terminato_utc
    assert proc._kora_durata_sec is not None


# ------------------------------------------------------------------ P2 / P2-bis
def test_mux_rifiuta_input_corto(monkeypatch, tmp_path):
    """P2: la pre-misura ferma il montaggio PRIMA di ffmpeg se una clip non è conforme."""
    clip1 = tmp_path / "clip1.mp4"
    clip2 = tmp_path / "clip2.mp4"
    clip1.write_bytes(b"\x00" * 2048)
    clip2.write_bytes(b"\x00" * 2048)

    chiamate = {"ffmpeg": 0}

    def finto_run_ffmpeg(*args, **kwargs):
        chiamate["ffmpeg"] += 1
        return SimpleNamespace(returncode=0, stdout="", stderr="", pid=999)

    monkeypatch.setattr(cinematic_editor, "run_ffmpeg", finto_run_ffmpeg)
    monkeypatch.setattr(cinematic_editor.composizione, "segmenti_piano", lambda *a, **k: {})

    def finto_clip(self, scena, preset_cfg, scenes_dir, fps=FPS, width=None, height=None, crf=18):
        clip = tmp_path / f"clip{scena.scene_number}.mp4"
        return clip, {
            "cache_hit": False,
            "scene_number": scena.scene_number,
            "frame": scena.duration_frames,
            "frame_decodificati": 10,  # la clip è più corta del piano: non si monta
            "contrassegno_impronta": "stessa-impronta",
            "eseguibile_sha": "deadbeef",
        }

    monkeypatch.setattr(CinematicEditor, "_render_scene_clip", finto_clip)

    def finta_valida(clip, **kwargs):
        return {
            "valida": False,
            "motivi": ["frame_diversi"],
            "spiegazione": ["fotogrammi diversi da quelli attesi"],
            "misura": {"frame_decodificati": 10, "frame_dichiarati": 10},
            "contrassegno": {"impronta": "stessa-impronta"},
        }

    monkeypatch.setattr(scene_cache, "valida", finta_valida)

    editor = _editor()
    with pytest.raises(scene_cache.AnomaliaInputPrecheck) as excinfo:
        editor.render_reel(
            project_id="prj_prova",
            title="prova RC5.2",
            scenes=[_scena(1), _scena(2)],
            preset="cinematic_identity",
            project_dir=tmp_path,
            audio_mix_path=None,
            output_mp4=tmp_path / "out.mp4",
            fps=FPS,
        )

    assert chiamate["ffmpeg"] == 0, "ffmpeg non parte con input non verificati"
    messaggio = str(excinfo.value)
    assert "Input del montaggio" in messaggio
    assert "frame_diversi" in messaggio
    assert not (tmp_path / "out.mp4").exists(), "nessun output visibile senza verifica"


# ------------------------------------------------------------------ P4
def test_produzione_lock_rifiutato_nomina_pid_job_fase(tmp_path):
    """P4: un secondo richiedente riceve un errore che nomina pid, job e fase."""
    processo = subprocess.Popen(["sleep", "20"])
    try:
        lock_path = tmp_path / ".kora_produzione.lock"
        lock_path.write_text(
            json.dumps(
                {
                    "pid": processo.pid,
                    "hostname": socket.gethostname(),
                    "job_id": "job_20261226_RC52",
                    "fase": "montaggio",
                    "avviato_utc": media_tools._ora_utc(),
                    "timeout_sec": 600,
                }
            ),
            encoding="utf-8",
        )
        with pytest.raises(media_tools.ProduzioneBloccata) as excinfo:
            with media_tools.produzione_lock(tmp_path, "montaggio", job_id="job_secondo"):
                pass
        messaggio = str(excinfo.value)
        assert str(processo.pid) in messaggio, "nomina il pid del detentore"
        assert "job_20261226_RC52" in messaggio, "nomina il job del detentore"
        assert "montaggio" in messaggio, "nomina la fase del detentore"
        assert lock_path.exists(), "il lock del detentore non viene rimosso"
    finally:
        processo.terminate()
        processo.wait(timeout=5)


def test_produzione_lock_rilascio_garantito_dopo_eccezione(tmp_path):
    """P4: anche su eccezione dentro il ciclo, il lock non resta orfano."""
    lock_path = tmp_path / ".kora_produzione.lock"
    with pytest.raises(ValueError):
        with media_tools.produzione_lock(tmp_path, "montaggio", job_id="job_eccezione"):
            raise ValueError("interruzione simulata del montaggio")
    assert not lock_path.exists(), "il lock si rilascia comunque in finally"


def test_produzione_lock_stale_solo_se_pid_assente_e_vecchio(tmp_path):
    """P4: lock stale solo se il pid non esiste e l'età supera 2×timeout; mai auto-rimosso."""
    # un pid che non esiste (il massimo POSIX supera 4194304 sui kernel Linux)
    pid_inesistente = 4_194_304 + 12345
    while media_tools._pid_esiste(pid_inesistente):
        pid_inesistente += 1
    lock_path = tmp_path / ".kora_produzione.lock"
    detentore = {
        "pid": pid_inesistente,
        "hostname": socket.gethostname(),
        "job_id": "job_caduto",
        "fase": "montaggio",
        "avviato_utc": "2026-12-01T00:00:00+00:00",  # ~3 settimane fa
        "timeout_sec": 600,
    }
    lock_path.write_text(json.dumps(detentore), encoding="utf-8")
    with pytest.raises(media_tools.ProduzioneBloccata) as excinfo:
        with media_tools.produzione_lock(tmp_path, "montaggio", job_id="job_nuovo", timeout_sec=600):
            pass
    messaggio = str(excinfo.value)
    assert "stale" in messaggio.lower()
    assert "manualmente" in messaggio.lower(), "stale: KORA dice come rimuoverlo, non lo rimuove"
    assert lock_path.exists(), "il lock stale NON viene auto-rimosso"

    # e se il pid invece esiste (anche fosse questo stesso processo), il lock non è
    # stale: blocco normale senza rimozione; la ri-entrata passa solo dal nesting
    detentore["pid"] = os.getpid()
    detentore["hostname"] = socket.gethostname()
    detentore["avviato_utc"] = media_tools._ora_utc()
    lock_path.write_text(json.dumps(detentore), encoding="utf-8")
    with pytest.raises(media_tools.ProduzioneBloccata):
        with media_tools.produzione_lock(
            tmp_path, "montaggio", job_id="job_nuovo", timeout_sec=600
        ):
            pass
    assert lock_path.exists()


def test_produzione_lock_rientrante_solo_se_annidato(tmp_path):
    """P4: due `with` annidati sullo stesso progetto passano; il rilascio avviene al termine."""
    lock_path = tmp_path / ".kora_produzione.lock"
    with media_tools.produzione_lock(tmp_path, "montaggio", job_id="job_annidato"):
        assert lock_path.exists()
        with media_tools.produzione_lock(tmp_path, "export", job_id="job_annidato"):
            assert lock_path.exists()
        assert lock_path.exists(), "il livello interno non rimuove il lock del livello esterno"
    assert not lock_path.exists(), "il livello esterno rilascia alla fine"


# ------------------------------------------------------------------ P6
def _seme_sorgente(isolated_env, project_id: str) -> dict:
    """Progetto sintetico ``prj_sorg`` con riferimenti assoluti ai suoi derivati."""
    import os as _os

    from kora_studio.config import DATA_DIR, PROJECTS_DIR

    proj_dir = PROJECTS_DIR / project_id
    (proj_dir / "scene_cache").mkdir(parents=True, exist_ok=True)
    (proj_dir / "subtitles" / "piano").mkdir(parents=True, exist_ok=True)
    (proj_dir / "exports").mkdir(parents=True, exist_ok=True)
    radice = str(PROJECTS_DIR)
    edit_plan = {
        "output_mp4": f"{radice}/{project_id}/exports/reel.mp4",
        "remotion_spec_path": f"{radice}/{project_id}/remotion_composition.json",
        "screen_texts": [],
    }
    audio_plan = {"mix_verifica": {"percorso": f"{radice}/{project_id}/audio_mix.wav"}}
    esterno = {"materiali_report": {"cartella_usata": "/Users/rapace/Desktop/KORA_CAMPAGNA_VELA_2026/estrazione"}}
    preferences = {**esterno, "materiali_report": {"cartella_usata": "/Users/rapace/Desktop/KORA_CAMPAGNA_VELA_2026/estrazione"}}
    # un asset condiviso che esiste davvero dentro kora_data: resta invariato
    condiviso = DATA_DIR / "sound_library" / "next_to_you_joth_cc0.mp3"
    condiviso.parent.mkdir(parents=True, exist_ok=True)
    condiviso.write_bytes(b"ID3" + b"\x00" * 128)
    audio_plan["music"] = {"file_path": str(condiviso)}
    return {"edit_plan": edit_plan, "audio_plan": audio_plan, "preferences": preferences}


@pytest.fixture()
def progetto_sorgente(isolated_env):
    """Crea nel DB isolato un progetto ``prj_sorg`` con riferimenti assoluti."""
    from kora_studio.db.database import Database
    from kora_studio.config import PROJECTS_DIR

    db_path = Path(isolated_env["db_path"])
    db = Database(db_path)
    src = "prj_sorg"
    dati = _seme_sorgente(isolated_env, src)

    import json as _json
    from kora_studio.db.database import utcnow_iso

    with db.session() as conn:
        conn.execute(
            "INSERT INTO projects (id, title, theme, mode, preset, production_mode, voice_id, fps,"
            " target_duration_sec, total_frames, status, current_version, concept_json, storyboard_json,"
            " edit_plan_json, audio_plan_json, qc_report_json, export_bundle_json, preferences_json,"
            " output_video_path, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                src,
                "Progetto sorgente RC5.2",
                "tema",
                "reel",
                "cinematic_identity",
                "AUTO",
                "brando",
                25,
                20.0,
                500,
                "Pronto",
                1,
                "{}",
                "[]",
                _json.dumps(dati["edit_plan"], ensure_ascii=False),
                _json.dumps(dati["audio_plan"], ensure_ascii=False),
                "{}",
                "{}",
                _json.dumps(dati["preferences"], ensure_ascii=False),
                None,
                utcnow_iso(),
                utcnow_iso(),
            ],
        )
    yield src, db, dati


def test_duplicazione_rideriva_i_riferimenti_al_sorgente(progetto_sorgente, isolated_env):
    """P6: la copia non eredita riferimenti assoluti ai derivati del sorgente."""
    import json as _json

    from kora_studio.agents.director import KoraDirector
    from kora_studio.config import PROJECTS_DIR

    src, db, dati = progetto_sorgente
    director = KoraDirector(db=db)
    risultato = director.duplica_progetto(src, titolo="copia RC5.2")
    nuovo = risultato["project_id"]
    radice_sorgente = str(PROJECTS_DIR / src)
    radice_nuova = str(PROJECTS_DIR / nuovo)

    copia = director.get_project(nuovo)
    testo_edit = _json.dumps(copia["edit_plan"])
    testo_audio = _json.dumps(copia["audio_plan"])
    testo_prefs = _json.dumps(copia["preferences"])

    # le classi operative sono state ri-puntate alla radice della copia
    assert f"{radice_nuova}/exports/reel.mp4" in testo_edit
    assert f"{radice_nuova}/remotion_composition.json" in testo_edit
    assert f"{radice_nuova}/audio_mix.wav" in testo_audio
    # e non sopravvive alcun riferimento operativo al sorgente
    for blob in (testo_edit, testo_audio, testo_prefs):
        assert f"{radice_sorgente}/exports/" not in blob
        assert f"{radice_sorgente}/remotion_composition.json" not in blob
        assert f"{radice_sorgente}/audio_mix.wav" not in blob
    # gli esterni_storici restano elencati e non toccati
    rapporto = _json.loads(
        (PROJECTS_DIR / nuovo / "riderivazione_riferimenti.json").read_text(encoding="utf-8")
    )
    assert rapporto["esterni_storico"] == ["/Users/rapace/Desktop/KORA_CAMPAGNA_VELA_2026/estrazione"]
    assert "/Users/rapace/Desktop" in testo_prefs, "lo storico esterno non si riscrive mai"
    # l'asset condiviso dentro kora_data resta invariato e verificato esistente
    assert any(
        v["esiste"] and not v["firma"] for v in rapporto["asset_condivisi"]
    ), "l'asset condiviso resta al suo posto, verificato"
    # backup preventivi dei blob: uno per colonna-blob
    backup_dir = PROJECTS_DIR / nuovo / "blob_backup"
    assert backup_dir.is_dir()
    assert len(list(backup_dir.glob("*.json"))) >= 3
    # nessun residuo operativo sotto il prefisso del sorgente
    assert rapporto["colonna"]["edit_plan_json"]["residui_operativi"] == 0
    assert rapporto["colonna"]["audio_plan_json"]["residui_operativi"] == 0


def test_duplicazione_fallisce_esplicitamente_su_creative_non_verificabili(
    progetto_sorgente, isolated_env, tmp_path
):
    """P6: un riferimento creativo senza gemello nella copia → fallimento esplicito."""
    import json as _json

    from kora_studio.agents.director import KoraDirector
    from kora_studio.config import PROJECTS_DIR

    src, db, dati = progetto_sorgente
    # il piano porta un riferimento a un PNG di sottotitoli del sorgente: il gemello
    # non esisterà mai nella copia, perché `subtitles/` è un derivato e non si copia
    dati["edit_plan"]["screen_texts"] = [
        {"png": f"{PROJECTS_DIR}/{src}/subtitles/piano/s01/elementi/testo.png", "maschera": None}
    ]
    with db.session() as conn:
        conn.execute(
            "UPDATE projects SET edit_plan_json = ? WHERE id = ?",
            (_json.dumps(dati["edit_plan"], ensure_ascii=False), src),
        )

    director = KoraDirector(db=db)
    with pytest.raises(RuntimeError) as excinfo:
        director.duplica_progetto(src, titolo="copia che non si completa")
    messaggio = str(excinfo.value)
    assert "non verificabili" in messaggio
    assert "subtitles/piano/s01/elementi/testo.png" in messaggio

    # il rapporto resta su disco col percorso nominato, e i backup ci sono comunque
    destinazioni = [p for p in PROJECTS_DIR.iterdir() if p.is_dir() and p.name.startswith("prj_")]
    copie = [p for p in destinazioni if (p / "riderivazione_riferimenti.json").exists()]
    assert copie, "la copia parziale lascia il rapporto di ri-derivazione"
    rapporto = _json.loads((copie[0] / "riderivazione_riferimenti.json").read_text(encoding="utf-8"))
    assert rapporto["ok"] is False
    assert rapporto["non_verificabili"], "il percorso non verificabile è elencato, non silenziato"
    assert (copie[0] / "blob_backup").is_dir()
