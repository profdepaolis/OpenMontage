"""RC3 — §8: la diagnosi tipografica classifica, non allarma.

Il difetto che il mandato chiama «tre progetti storici da reimportare con zero
testi senza stile» nasce da una regola binaria: *qualunque* assenza di stile
diventava «da reimportare», anche quando lo stile non era mai stato dichiarato
(assenza intenzionale) o era dichiarato in forma grezza (stile ereditato).

Qui si verifica che ogni testo senza stile riceva **una** delle quattro
categorie — perdita effettiva · stile ereditato · assenza intenzionale · dato
non verificabile — e che «da reimportare» compaia **solo** con una perdita
effettiva.
"""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
STRUMENTO = RADICE / "tools" / "collaudo_3753" / "diagnosi_progetti_tipografia.py"


def voce_testo(**campi) -> dict:
    base = {"testo": "Prova", "inizio": 0, "fine": 2}
    base.update(campi)
    return base


def scena_di(numero: int, testi: list[dict]) -> dict:
    return {
        "scene_number": numero,
        "start_frame": 0,
        "end_frame": 90,
        "duration_frames": 90,
        "start_sec": 0.0,
        "end_sec": 3.0,
        "duration_sec": 3.0,
        "narrative_goal": "prova",
        "spoken_text": "",
        "screen_texts": testi,
    }


def database(percorso: Path, progetti: dict[str, list[dict]]) -> Path:
    conn = sqlite3.connect(percorso)
    conn.execute("CREATE TABLE projects (id TEXT PRIMARY KEY, title TEXT, storyboard_json TEXT, current_version INTEGER)")
    for identificativo, scene in progetti.items():
        conn.execute(
            "INSERT INTO projects VALUES (?, ?, ?, ?)",
            (identificativo, identificativo, json.dumps(scene), 1),
        )
    conn.commit()
    conn.close()
    return percorso


def esegui(db: Path, out: Path) -> dict:
    esito = subprocess.run(
        [sys.executable, str(STRUMENTO), "--db", str(db), "--out", str(out)],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert esito.returncode == 0, esito.stderr + esito.stdout
    return json.loads(out.read_text(encoding="utf-8"))


def test_le_quattro_categorie_sono_distinte(tmp_path):
    db = database(
        tmp_path / "kora.db",
        {
            "prj_perdita": [scena_di(1, [voce_testo(id="el:1", stile_origine="import", stile={})])],
            "prj_ereditato": [scena_di(1, [voce_testo(famiglia="serif", dimensione=48)])],
            "prj_intenzionale": [scena_di(1, [voce_testo()])],
            "prj_non_verificabile": [scena_di(1, [voce_testo(id="el:2", stile={})])],
        },
    )
    rapporto = esegui(db, tmp_path / "diagnosi.json")
    per_id = {p["id"]: p for p in rapporto["progetti"]}

    assert per_id["prj_perdita"]["classificazione_progetto"] == "perdita_effettiva"
    assert per_id["prj_perdita"]["reimport_consigliato"] is True
    assert per_id["prj_ereditato"]["classificazione_progetto"] == "stile_ereditato"
    assert per_id["prj_ereditato"]["reimport_consigliato"] is False
    assert per_id["prj_intenzionale"]["classificazione_progetto"] == "assenza_intenzionale"
    assert per_id["prj_intenzionale"]["reimport_consigliato"] is False
    assert per_id["prj_non_verificabile"]["classificazione_progetto"] == "non_verificabile"
    assert per_id["prj_non_verificabile"]["reimport_consigliato"] is False

    assert [v["id"] for v in rapporto["riepilogo"]["da_reimportare"]] == ["prj_perdita"]
    assert rapporto["riepilogo"]["classificazione"] == {
        "perdita_effettiva": 1,
        "stile_ereditato": 1,
        "assenza_intenzionale": 1,
        "non_verificabile": 1,
    }
    assert rapporto["sha256_database_prima"] == rapporto["sha256_database_dopo"], "la diagnosi è in sola lettura"


def test_zero_testi_senza_stile_non_e_da_reimportare(tmp_path):
    db = database(
        tmp_path / "kora.db",
        {
            "prj_pulito": [
                scena_di(1, [voce_testo(id="el:1", stile_origine="import", stile={"famiglia": "serif", "dimensione": 48})])
            ]
        },
    )
    rapporto = esegui(db, tmp_path / "diagnosi.json")

    progetto = rapporto["progetti"][0]
    assert progetto["testi_senza_stile"] == 0
    assert progetto["reimport_consigliato"] is False
    assert progetto["classificazione_progetto"] == "con_stile"
    assert rapporto["riepilogo"]["da_reimportare"] == []
    assert "a posto" in rapporto["riepilogo"]["verdetto"]


def test_tre_progetti_storici_senza_perdita_non_finiscono_da_reimportare(tmp_path):
    """La forma dei tre progetti storici: zero testi senza stile, nessuna perdita."""

    db = database(
        tmp_path / "kora.db",
        {
            "prj_5a32d5e07a": [
                scena_di(1, [voce_testo(id="el:1", stile_origine="import", stile={"famiglia": "serif", "dimensione": 48})])
            ],
            "prj_4775e0f274": [scena_di(1, [voce_testo(famiglia="sans", dimensione=36)])],
            "prj_0614530f2c": [scena_di(1, [voce_testo()])],
        },
    )
    rapporto = esegui(db, tmp_path / "diagnosi.json")

    assert rapporto["riepilogo"]["da_reimportare"] == []
    assert rapporto["riepilogo"]["verdetto"].startswith("tipografia a posto")
    categorie = {p["id"]: p["classificazione_progetto"] for p in rapporto["progetti"]}
    assert categorie == {
        "prj_5a32d5e07a": "con_stile",
        "prj_4775e0f274": "stile_ereditato",
        "prj_0614530f2c": "assenza_intenzionale",
    }
