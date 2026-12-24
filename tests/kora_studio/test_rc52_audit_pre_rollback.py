"""RC5.2 · audit pre-rollback su fixture sintetiche, mai sul Mac reale."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
STRUMENTO = RADICE / "tools" / "collaudo_3753" / "audit_pre_rollback_3753.py"
DUPLICATO = "prj_62154ab84c"
CANONICO = "prj_0614530f2c"
JOB = "job_6f0ec873a9"


def _fixture(tmp_path: Path) -> dict:
    installazione = tmp_path / "installazione"
    cartella = installazione / "kora_data" / "projects" / DUPLICATO
    cartella.mkdir(parents=True)
    (cartella / "render_graph.json").write_text("{}", encoding="utf-8")
    (cartella / "manifest_eseguibili.json").write_text(
        json.dumps({"eseguibili": {"ffmpeg": "locale"}}), encoding="utf-8"
    )
    db = installazione / "kora_data" / "kora_studio.db"
    connessione = sqlite3.connect(db)
    connessione.execute(
        "CREATE TABLE projects (id TEXT PRIMARY KEY, title TEXT, fps INTEGER, storyboard_json TEXT,"
        " preferences_json TEXT, target_duration_sec REAL, current_version INTEGER,"
        " qc_report_json TEXT, export_bundle_json TEXT)"
    )
    connessione.execute(
        "CREATE TABLE project_versions (project_id TEXT, version INTEGER, summary TEXT,"
        " agent_name TEXT, created_at TEXT)"
    )
    for progetto in (DUPLICATO, CANONICO):
        connessione.execute(
            "INSERT INTO projects VALUES (?,?,?,?,?,?,?,?,?)",
            (
                progetto, progetto, 25, json.dumps([{"duration_frames": 25, "screen_text": "prova"}]),
                json.dumps({"outro_testi": {"payoff": "Essere"}}), 1.0, 1,
                json.dumps({} if progetto == DUPLICATO else {"checks": [1]}),
                json.dumps({"file": "x.mp4"}),
            ),
        )
        connessione.execute(
            "INSERT INTO project_versions VALUES (?,?,?,?,?)",
            (progetto, 1, "fixture", "director", "2026-01-01"),
        )
    connessione.commit()
    connessione.close()
    render = tmp_path / "render.json"
    render.write_text(
        json.dumps({
            "progetto_originale": CANONICO,
            "contesto": {
                "copia": DUPLICATO,
                "job": {"id": JOB, "state": "completed", "error_message": "segreto-da-non-copiare"},
                "cartella_progetto": str(cartella),
                "output_video_path": str(tmp_path / "assente.mp4"),
            },
        }),
        encoding="utf-8",
    )
    return {"installazione": installazione, "db": db, "render": render, "cartella": cartella}


def _esegui(fixture: dict, tmp_path: Path, render: Path | None = None) -> tuple[int, dict, str]:
    uscita = tmp_path / "audit.json"
    comando = [
        sys.executable, str(STRUMENTO),
        "--installazione", str(fixture["installazione"]),
        "--db", str(fixture["db"]),
        "--render-json", str(render or fixture["render"]),
        "--workdir", str(tmp_path / "work"), "--out", str(uscita),
        "--python", sys.executable,
    ]
    esito = subprocess.run(comando, capture_output=True, text=True, timeout=300)
    rapporto = json.loads(uscita.read_text(encoding="utf-8")) if uscita.is_file() else {}
    return esito.returncode, rapporto, esito.stdout + esito.stderr


def test_audit_sintetico_rileva_anomalia_e_conserva_originale(tmp_path: Path):
    fixture = _fixture(tmp_path)
    prima = hashlib.sha256(fixture["db"].read_bytes()).hexdigest()
    codice, rapporto, _ = _esegui(fixture, tmp_path)
    assert codice == 1  # QC vuoto deliberato nel duplicato
    assert rapporto["contesto"]["render_eseguito"] is False
    assert rapporto["contesto"]["rollback_eseguito"] is False
    assert rapporto["contesto"]["identita"]["duplicato"] == DUPLICATO
    assert rapporto["contesto"]["identita"]["job_id"] == JOB
    assert (tmp_path / "work" / "db" / "sessione.db").is_file()
    assert (tmp_path / "work" / "db" / "originale.db").is_file()
    assert hashlib.sha256(fixture["db"].read_bytes()).hexdigest() == prima
    assert "segreto-da-non-copiare" not in json.dumps(rapporto)


def test_audit_senza_render_json_restituisce_not_tested(tmp_path: Path):
    installazione = tmp_path / "vuota"
    installazione.mkdir()
    uscita = tmp_path / "audit.json"
    esito = subprocess.run(
        [sys.executable, str(STRUMENTO), "--installazione", str(installazione),
         "--db", str(tmp_path / "assente.db"), "--render-json", str(tmp_path / "assente.json"),
         "--workdir", str(tmp_path / "work"), "--out", str(uscita)],
        capture_output=True, text=True, timeout=120,
    )
    assert esito.returncode == 2
    rapporto = json.loads(uscita.read_text(encoding="utf-8"))
    assert rapporto["conteggi"]["NOT_TESTED"] >= 1
    assert rapporto["conteggi"]["PASS"] == 0


def test_audit_rifiuta_job_diverso_senza_divulgare_errori(tmp_path: Path):
    fixture = _fixture(tmp_path)
    dati = json.loads(fixture["render"].read_text(encoding="utf-8"))
    dati["contesto"]["job"]["id"] = "job_diverso"
    fixture["render"].write_text(json.dumps(dati), encoding="utf-8")
    codice, rapporto, _ = _esegui(fixture, tmp_path)
    assert codice == 1
    assert any(voce["prova"] == "Identità progetto/job" and voce["stato"] == "FAIL" for voce in rapporto["prove"])
    assert "segreto-da-non-copiare" not in json.dumps(rapporto)

    # Un ID presente solo in un messaggio grezzo non è un'identità strutturata:
    # senza i campi required l'audit deve fermarsi, non inventare un PASS.
    dati = json.loads(fixture["render"].read_text(encoding="utf-8"))
    dati["contesto"]["job"].pop("id")
    fixture["render"].write_text(json.dumps(dati), encoding="utf-8")
    codice, rapporto, _ = _esegui(fixture, tmp_path)
    assert codice == 2
    assert any(voce["prova"] == "Identità progetto/job" and voce["stato"] == "NOT_TESTED" for voce in rapporto["prove"])

    dati = json.loads(fixture["render"].read_text(encoding="utf-8"))
    dati["contesto"]["job"]["id"] = JOB
    dati.pop("progetto_originale")
    fixture["render"].write_text(json.dumps(dati), encoding="utf-8")
    codice, rapporto, _ = _esegui(fixture, tmp_path)
    assert codice == 2
    assert any(voce["prova"] == "Identità progetto/job" and voce["stato"] == "NOT_TESTED" for voce in rapporto["prove"])
    assert "segreto-da-non-copiare" not in json.dumps(rapporto)
