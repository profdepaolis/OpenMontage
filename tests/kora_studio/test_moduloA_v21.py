"""Modulo A · V21 — diagnostica verificabile: interprete, revisioni dell'export,
velocità dichiarata, manifest e confronto esplicito.

Ogni test corrisponde a una voce del Modulo A (A.2, A.3, A.4, A.5, A.6, A.8).
"""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
from pathlib import Path

import pytest

RADICE = pathlib.Path(__file__).resolve().parents[2]


# --------------------------------------------------------------------------- #
# A.5 — l'interprete del backend è verificabile
# --------------------------------------------------------------------------- #


def test_api_health_dichiara_l_interprete(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    from kora_studio.api.app import create_app

    client = TestClient(create_app(db_path=tmp_path / "kora.db", auto_seed=False))
    corpo = client.get("/api/health").json()
    assert "python" in corpo
    info = corpo["python"]
    for campo in ("executable", "prefix", "base_prefix", "version", "venv_attivo", "cwd", "moduli"):
        assert campo in info, f"campo mancante: {campo}"
    assert info["executable"]
    assert isinstance(info["venv_attivo"], bool)
    assert set(info["moduli"]) >= {"fastapi", "uvicorn"}


# --------------------------------------------------------------------------- #
# A.6 — velocità dichiarata contro effettiva, senza ricampionare
# --------------------------------------------------------------------------- #


def test_coerenza_velocita_dichiara_la_differenza_e_la_causa() -> None:
    from kora_studio.agents import sonic_signature

    coerente = sonic_signature.coerenza_velocita(
        {"velocita": sonic_signature.VELOCITA_APPROVATA},
        {"durata_sec": sonic_signature.DURATA_APPROVATA_SEC},
    )
    assert coerente["diversa"] is False
    assert coerente["effettiva_stimata"] == pytest.approx(sonic_signature.VELOCITA_APPROVATA, abs=0.01)

    diversa = sonic_signature.coerenza_velocita({"velocita": 0.95}, {"durata_sec": 2.8})
    assert diversa["diversa"] is True
    assert diversa["causa"] == "sorgente"
    assert diversa["ricampionamento"] is False
    assert diversa["dichiarata"] == 0.95
    assert diversa["effettiva_stimata"] < diversa["dichiarata"]


def test_lo_stato_della_firma_pubblica_la_coerenza_dell_asset() -> None:
    from kora_studio.agents import sonic_signature

    assert "coerenza_asset" in sonic_signature.stato()
    assert set(("dichiarata", "effettiva_stimata", "causa", "ricampionamento")) <= set(
        sonic_signature.stato()["coerenza_asset"]
    )


# --------------------------------------------------------------------------- #
# A.4 — le tre revisioni dell'export, lette dal manifest canonico
# --------------------------------------------------------------------------- #


def test_le_tre_revisioni_dell_export_sono_separate(tmp_path: Path, monkeypatch) -> None:
    from fastapi.testclient import TestClient

    import kora_studio.config as config
    from kora_studio.api.app import create_app
    from kora_studio.core import manifest_export

    exports = tmp_path / "exports"
    monkeypatch.setattr(config, "EXPORTS_DIR", exports)

    app = create_app(db_path=tmp_path / "kora.db", auto_seed=False)
    client = TestClient(app)
    creato = client.post(
        "/api/projects",
        json={
            "title": "Prova export",
            "theme": "Mare",
            "mode": "theme",
            "production_mode": "guidata",
            "voice_id": "brando",
            "target_duration_sec": 12,
        },
    )
    assert creato.status_code in (200, 201), creato.text
    project_id = creato.json().get("id") or creato.json().get("project", {}).get("id")

    cartella = exports / project_id
    cartella.mkdir(parents=True, exist_ok=True)
    export_file = cartella / "reel.mp4"
    export_file.write_bytes(b"mp4")
    manifest = manifest_export.costruisci(
        export_file=export_file,
        revisioni={"corrente": 7, "generazione": 6, "export": 6},
        impronte={"nodi": {nome: {"impronta": "a" * 64} for nome in
                           ("testi", "video", "audio", "piano", "anteprima", "mix", "render", "export")}},
        impronta_render="b" * 64,
        misure={"durata_sec": 5.0},
    )
    (cartella / "manifest_core.json").write_text(json.dumps(manifest), encoding="utf-8")

    risposta = client.get(f"/api/projects/{project_id}/revisioni")
    assert risposta.status_code == 200
    corpo = risposta.json()
    blocco = corpo["revisioni_export"]
    assert blocco["verificato"] is True
    assert blocco["export"] == 6
    assert blocco["generazione"] == 6
    assert blocco["corrente"] is not None
    assert blocco["stato"] in ("fresco", "obsoleto", "sconosciuto")
    assert blocco["manifest"].endswith("manifest_core.json")


def test_senza_export_il_blocco_dichiara_di_non_sapere(tmp_path: Path, monkeypatch) -> None:
    from fastapi.testclient import TestClient

    import kora_studio.config as config
    from kora_studio.api.app import create_app

    monkeypatch.setattr(config, "EXPORTS_DIR", tmp_path / "exports")
    client = TestClient(create_app(db_path=tmp_path / "kora.db", auto_seed=False))
    creato = client.post(
        "/api/projects",
        json={
            "title": "Senza export",
            "theme": "Mare",
            "mode": "theme",
            "production_mode": "guidata",
            "voice_id": "brando",
            "target_duration_sec": 12,
        },
    )
    project_id = creato.json().get("id") or creato.json().get("project", {}).get("id")
    blocco = client.get(f"/api/projects/{project_id}/revisioni").json()["revisioni_export"]
    assert blocco["verificato"] is False
    assert blocco["stato"] == "sconosciuto"
    assert blocco["nota"]


# --------------------------------------------------------------------------- #
# A.2 / A.3 — confronto esplicito e regola del «da reimportare»
# --------------------------------------------------------------------------- #


def test_il_confronto_dichiara_i_campi_non_confrontabili() -> None:
    sys.path.insert(0, str(RADICE / "tools/collaudo_3753"))
    from confronta_rapporti import confronta

    prima = {
        "progetti": [{"id": "p1", "testi": 3, "testi_con_stile": 3, "testi_senza_stile": 0,
                      "importati_senza_stile": 0, "testi_dichiarati_non_canonici": 0}],
        "riepilogo": {"verdetto": "tipografia a posto (nessun testo da importare)"},
    }
    dopo = {**prima}
    esito = confronta(prima, dopo)
    assert esito["verdetto"] == "identici"
    # MAC-06 (3.7.5.3): la regola non è più «esistono testi senza stile», ma
    # «esiste una perdita effettiva»; il confronto dichiara la stessa regola
    assert esito["regola_da_reimportare"] == "perdita_effettiva > 0"

    cambiata = {
        "progetti": [{"id": "p1", "testi": 3, "testi_con_stile": 1, "testi_senza_stile": 2,
                      "importati_senza_stile": 2, "testi_dichiarati_non_canonici": 0}],
        "riepilogo": {},
    }
    esito = confronta(prima, cambiata)
    assert esito["verdetto"] == "diversi"
    cambiati = [e for e in esito["esiti"] if e["esito"] == "cambiato"]
    assert {e["campo"] for e in cambiati} >= {"testi_con_stile", "testi_senza_stile"}


def test_la_diagnosi_dichiara_lo_strumento_e_la_regola(tmp_path: Path) -> None:
    """La diagnosi del pacchetto nuovo dichiara sé stessa e la regola A.3."""
    import sqlite3

    db = tmp_path / "kora.db"
    connessione = sqlite3.connect(db)
    connessione.execute(
        "CREATE TABLE projects (id TEXT PRIMARY KEY, title TEXT, storyboard_json TEXT, current_version INTEGER)"
    )
    connessione.execute(
        "INSERT INTO projects VALUES (?, ?, ?, ?)",
        (
            "prj_vuoto",
            "Senza testi",
            json.dumps(
                [
                    {
                        "scene_number": 1,
                        "duration_sec": 3.0,
                        "screen_texts": [],
                    }
                ]
            ),
            1,
        ),
    )
    connessione.commit()
    connessione.close()

    strumento = RADICE / "tools/collaudo_3753/diagnosi_progetti_tipografia.py"
    out = tmp_path / "rapporto.json"
    esito = subprocess.run(
        [sys.executable, str(strumento), "--db", str(db), "--out", str(out)],
        capture_output=True,
        text=True,
    )
    assert esito.returncode == 0, esito.stderr
    rapporto = json.loads(out.read_text(encoding="utf-8"))
    assert rapporto["versione_diagnosi"] == "3.7.5.3"
    assert rapporto["strumento_sha256"]
    assert rapporto["interprete"]
    # MAC-06 (3.7.5.3): regola corretta — tre progetti storici senza perdita
    # effettiva non devono più finire «da reimportare»
    assert rapporto["riepilogo"]["regola_da_reimportare"] == "perdita_effettiva > 0"
    # MAC-06 (3.7.5.3): il verdetto parla di perdita effettiva, non di testi da importare
    assert rapporto["riepilogo"]["verdetto"] == "tipografia a posto (nessuna perdita effettiva di stile)"
    assert rapporto["riepilogo"]["da_reimportare"] == []


# --------------------------------------------------------------------------- #
# A.8 — il manifest rifiuta di scrivere righe che non tornano
# --------------------------------------------------------------------------- #


def test_il_manifest_rifiuta_un_conteggio_inatteso(tmp_path: Path) -> None:
    cartella = tmp_path / "consegna"
    cartella.mkdir()
    (cartella / "uno.txt").write_text("uno", encoding="utf-8")
    strumento = RADICE / "tools/collaudo_3753/aggiorna_manifest.py"
    esito = subprocess.run(
        [sys.executable, str(strumento), str(cartella), "abc", "--attesi", "5"],
        capture_output=True,
        text=True,
    )
    assert esito.returncode == 1
    assert not (cartella / "MANIFEST_SHA256.md").exists(), "un manifest sbagliato non si scrive"


def test_il_manifest_si_verifica_con_la_stessa_regola(tmp_path: Path) -> None:
    cartella = tmp_path / "consegna"
    cartella.mkdir()
    (cartella / "uno.txt").write_text("uno", encoding="utf-8")
    (cartella / "due.txt").write_text("due", encoding="utf-8")
    strumento = RADICE / "tools/collaudo_3753/aggiorna_manifest.py"
    assert subprocess.run(
        [sys.executable, str(strumento), str(cartella), "abc", "--attesi", "2"],
        capture_output=True,
    ).returncode == 0
    testo = (cartella / "MANIFEST_SHA256.md").read_text(encoding="utf-8")
    assert "grep -E '^[0-9a-f]{64}  \\./'" in testo
    assert "grep -v '^#'" not in testo
    esito = subprocess.run(
        [sys.executable, str(strumento), "--verifica", str(cartella)], capture_output=True, text=True
    )
    assert esito.returncode == 0, esito.stderr
    assert "2/2" in esito.stdout
