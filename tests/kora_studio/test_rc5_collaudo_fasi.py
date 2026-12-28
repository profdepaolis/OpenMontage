"""RC5 · il collaudo cumulativo: una fase un comando, e ogni esito è quello che è.

Qui non si collauda il prodotto: si collauda **lo strumento di collaudo**, su un
database minimo costruito nel test. Serve a dimostrare tre cose:

* la fase 0 passa con due avvisi dichiarati e nessun FAIL quando l'ambiente è
  quello giusto;
* la fase 4 **misura davvero** un MP4 (fotogrammi decodificati, formato, durata)
  e dice `NOT_TESTED` per ciò che non può provare (la firma, se l'asset manca);
* senza prerequisiti la fase esce con 2 e dichiara `NOT_TESTED`, non con un PASS.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from tests.kora_studio._precondizioni import interprete_conforme, MOTIVO_INTERPRETE

RADICE = Path(__file__).resolve().parents[2]
CUMULATIVO = RADICE / "tools" / "collaudo_3753" / "collaudo_cumulativo_3753.sh"
RENDER = RADICE / "tools" / "collaudo_3753" / "collaudo_render_3753.py"
FFMPEG = shutil.which("ffmpeg") or __import__("imageio_ffmpeg").get_ffmpeg_exe()

pytestmark = pytest.mark.skipif(not CUMULATIVO.is_file(), reason="collaudo cumulativo assente")


# ------------------------------------------------------------ ambiente minimo
@pytest.mark.skipif(not interprete_conforme(), reason=MOTIVO_INTERPRETE)
def test_la_fase_0_dichiara_ambiente_e_avvisi(tmp_path):
    esito = subprocess.run(
        ["bash", str(CUMULATIVO), "--fase", "0", "--out", str(tmp_path / "fase0.json")],
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert esito.returncode == 0, esito.stdout[-3000:]
    rapporto = json.loads((tmp_path / "fase0.json").read_text(encoding="utf-8"))
    assert rapporto["fase"] == 0
    assert rapporto["versione"] == "3.7.5.3"
    assert rapporto["conteggi"]["PASS"] >= 5
    assert rapporto["conteggi"]["FAIL"] == 0
    stati = {voce["prova"]: voce["stato"] for voce in rapporto["prove"]}
    assert qualsiasi(stati, "ffmpeg trovato dal motore") == "PASS"
    # ffprobe può esserci o no: se manca deve essere dichiarato, mai ignorato
    if "ffprobe assente" in stati:
        assert stati["ffprobe assente"] == "WARN"


def qualsiasi(stati: dict, frammento: str) -> str:
    for prova, stato in stati.items():
        if frammento in prova:
            return stato
    return "assente"


# -------------------------------------------------- un database con un progetto
def _database_con_progetto(tmp_path: Path, scene: int = 25) -> tuple[Path, str]:
    """Un database KORA minimo: solo la tabella `projects`, con uno storyboard vero."""
    db = tmp_path / "kora_data" / "kora_studio.db"
    db.parent.mkdir(parents=True, exist_ok=True)
    projeto = "prj_collaudo_rc5"
    storyboard = [
        {
            "scene_number": numero,
            "scene_uid": f"s{numero}",
            "duration_sec": scene / 25,
            "duration_frames": scene,
            "narrative_goal": "prova",
            "selected_asset_id": f"asset{numero}",
        }
        for numero in (1, 2)
    ]
    with sqlite3.connect(db) as conn:
        conn.execute(
            """CREATE TABLE projects (
                id TEXT PRIMARY KEY, title TEXT, theme TEXT, mode TEXT, preset TEXT,
                production_mode TEXT, voice_id TEXT, fps INTEGER, target_duration_sec REAL,
                total_frames INTEGER, status TEXT, current_version INTEGER,
                concept_json TEXT, storyboard_json TEXT, edit_plan_json TEXT, audio_plan_json TEXT,
                qc_report_json TEXT, export_bundle_json TEXT, preferences_json TEXT,
                output_video_path TEXT, created_at TEXT, updated_at TEXT)"""
        )
        conn.execute(
            "INSERT INTO projects VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                projeto, "Collaudo RC5", "cucina", "AUTO", "cinematic_identity", "AUTO", "brando",
                25, 2.0, scene * 2, "Completato", 3,
                "{}", json.dumps(storyboard), "{}", "{}", "{}", "{}", "{}",
                None, "2026-11-19T00:00:00Z", "2026-11-19T00:00:00Z",
            ),
        )
    return db, projeto


def _reel(percorso: Path, frame: int) -> Path:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            FFMPEG, "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", f"testsrc=size=1080x1920:rate=25:duration={frame / 25 + 1:.3f}",
            "-frames:v", str(frame), "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            str(percorso),
        ],
        check=True,
        capture_output=True,
        timeout=300,
    )
    return percorso


@pytest.mark.skipif(not FFMPEG, reason="FFmpeg non disponibile")
def test_la_fase_4_misura_il_file_e_dichiara_cio_che_non_prova(tmp_path):
    db, progetto = _database_con_progetto(tmp_path)
    attesi = 50  # due scene da 25 fotogrammi
    reel = _reel(db.parent / "exports" / progetto / f"{progetto}_reel_final.mp4", attesi)
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE projects SET output_video_path = ? WHERE id = ?", (str(reel), progetto))

    esito = subprocess.run(
        [sys.executable, str(RENDER), "--fase", "4", "--db", str(db), "--progetto", progetto,
         "--out", str(tmp_path / "fase4.json")],
        capture_output=True, text=True, timeout=600,
    )
    rapporto = json.loads((tmp_path / "fase4.json").read_text(encoding="utf-8"))
    stati = {(v["codice"], v["prova"]): v for v in rapporto["prove"]}

    assert rapporto["conteggi"]["FAIL"] == 0, rapporto["prove"]
    r6 = next(v for (c, p), v in stati.items() if c == "R6")
    assert r6["stato"] == "PASS" and "50" in r6["dettaglio"]
    r8 = next(v for (c, p), v in stati.items() if c == "R8")
    assert "1080×1920" in r8["dettaglio"]
    r16 = next(v for (c, p), v in stati.items() if c == "R16")
    assert r16["stato"] == "PASS", "la diagnosi non deve modificare il database"
    # la firma non c'è in questa copia: NOT_TESTED, mai PASS
    r12 = next(v for (c, p), v in stati.items() if c == "R12")
    assert r12["stato"] == "NOT_TESTED"
    assert esito.returncode in (0, 2)


@pytest.mark.skipif(not FFMPEG, reason="FFmpeg non disponibile")
def test_un_fotogramma_mancante_e_un_fail_non_un_avviso(tmp_path):
    db, progetto = _database_con_progetto(tmp_path)
    reel = _reel(db.parent / "exports" / progetto / f"{progetto}_reel_final.mp4", 49)  # 49 invece di 50
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE projects SET output_video_path = ? WHERE id = ?", (str(reel), progetto))

    subprocess.run(
        [sys.executable, str(RENDER), "--fase", "4", "--db", str(db), "--progetto", progetto,
         "--out", str(tmp_path / "fase4.json")],
        capture_output=True, text=True, timeout=600,
    )
    rapporto = json.loads((tmp_path / "fase4.json").read_text(encoding="utf-8"))
    r6 = next(v for v in rapporto["prove"] if v["codice"] == "R6")
    assert r6["stato"] == "FAIL"
    assert "-1" in r6["dettaglio"]
    assert rapporto["codice_uscita"] == 1


def test_senza_prerequisiti_la_fase_dichiara_not_tested(tmp_path):
    esito = subprocess.run(
        ["bash", str(CUMULATIVO), "--fase", "4", "--out", str(tmp_path / "fase4.json")],
        capture_output=True, text=True, timeout=180,
    )
    assert esito.returncode == 2, esito.stdout[-2000:]
    rapporto = json.loads((tmp_path / "fase4.json").read_text(encoding="utf-8"))
    assert rapporto["conteggi"]["PASS"] == 0
    assert rapporto["conteggi"]["NOT_TESTED"] >= 1
    assert "NOT_TESTED" in esito.stdout or "non esiste" in esito.stdout
