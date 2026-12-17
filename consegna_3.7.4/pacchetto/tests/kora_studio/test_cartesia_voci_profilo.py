"""3.6.18 — voce Cartesia per profilo: Tiziana non prende in prestito la voce maschile."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kora_studio import prefs
from kora_studio.agents import cartesia_tts
from kora_studio.agents.director import KoraDirector
from kora_studio.api.app import create_app
from kora_studio.db.database import Database


@pytest.fixture()
def file_prefs(tmp_path, monkeypatch):
    percorso = tmp_path / "settings" / "motori.json"
    monkeypatch.setattr(prefs, "FILE_PREFERENZE", percorso)
    # l'ambiente non deve mascherare la preferenza salvata
    for nome in (
        "KORA_CARTESIA_VOICE_ID",
        "KORA_CARTESIA_VOICE_TIZIANA",
        "KORA_CARTESIA_VOICE_GENERE_TIZIANA",
        "KORA_CARTESIA_VOICE_GENERE",
        "CARTESIA_API_KEY",
    ):
        monkeypatch.delenv(nome, raising=False)
    return percorso


@pytest.fixture()
def director(isolated_env) -> KoraDirector:
    return KoraDirector(db=Database(Path(isolated_env["db_path"])))


@pytest.fixture()
def client(isolated_env, director):
    return TestClient(create_app(db_path=isolated_env["db_path"], auto_seed=False))


def test_senza_dichiarazione_vale_la_voce_maschile_predefinita(file_prefs):
    assert cartesia_tts.voce_per_profilo("tiziana") == cartesia_tts.VOCE_IT_DEFAULT
    assert cartesia_tts.genere_voce("tiziana") == "masculine"


def test_voce_femminile_assegnata_a_tiziana(file_prefs):
    prefs.imposta_cartesia("tiziana", "aaaa-bbbb-femminile", "feminine")
    assert cartesia_tts.voce_per_profilo("tiziana") == "aaaa-bbbb-femminile"
    assert cartesia_tts.genere_voce("tiziana") == "feminine"
    # Brando resta con la sua
    assert cartesia_tts.voce_per_profilo("brando") == cartesia_tts.VOCE_IT_DEFAULT
    assert cartesia_tts.genere_voce("brando") == "masculine"


def test_la_scelta_sopravvive_al_salvataggio_dei_soli_interruttori(file_prefs):
    prefs.imposta_cartesia("tiziana", "voce-femminile", "feminine")
    prefs.scrivi({"voce": {"preferito": "cartesia", "abilitati": {"kokoro": True, "cartesia": True}}})
    dati = json.loads(file_prefs.read_text(encoding="utf-8"))
    assert dati["voce"]["cartesia"]["voci"]["tiziana"] == "voce-femminile"
    assert cartesia_tts.genere_voce("tiziana") == "feminine"


def test_profilo_o_genere_non_validi_rifiutati(file_prefs):
    with pytest.raises(ValueError):
        prefs.imposta_cartesia("gianni", "x", "feminine")
    with pytest.raises(ValueError):
        prefs.imposta_cartesia("tiziana", "x", "robotico")


def test_cancellazione_torna_al_predefinito(file_prefs):
    prefs.imposta_cartesia("tiziana", "voce-femminile", "feminine")
    prefs.imposta_cartesia("tiziana", "", "")
    assert cartesia_tts.voce_per_profilo("tiziana") == cartesia_tts.VOCE_IT_DEFAULT
    assert prefs.voce_cartesia("tiziana") == ""


def test_api_lettura_e_scrittura(client):
    lettura = client.get("/api/impostazioni/cartesia").json()
    profili = {p["profilo"]: p for p in lettura["profili"]}
    assert set(profili) == set(prefs.PROFILI_VOCE)
    assert profili["tiziana"]["dichiarata"] is False

    res = client.put(
        "/api/impostazioni/cartesia",
        json={"profilo": "tiziana", "voce_id": "voce-donna-123", "genere": "feminine"},
    )
    assert res.status_code == 200
    assert res.json()["voci"]["tiziana"] == "voce-donna-123"

    dopo = {p["profilo"]: p for p in client.get("/api/impostazioni/cartesia").json()["profili"]}
    assert dopo["tiziana"]["voce_effettiva"] == "voce-donna-123"
    assert dopo["tiziana"]["genere_effettivo"] == "feminine"
    assert dopo["brando"]["genere_effettivo"] == "masculine"


def test_api_profilo_sconosciuto_400(client):
    res = client.put("/api/impostazioni/cartesia", json={"profilo": "gianni", "voce_id": "x"})
    assert res.status_code == 400


def test_elenco_voci_senza_chiave_non_inventa_nulla(client, monkeypatch):
    monkeypatch.delenv("CARTESIA_API_KEY", raising=False)
    res = client.get("/api/media/cartesia/voci")
    assert res.status_code == 503
    assert "Cartesia" in res.json()["detail"]


def test_messaggio_genere_sbagliato_dice_dove_rimediare():
    import inspect

    sorgente = inspect.getsource(__import__("kora_studio.agents.voice_director", fromlist=["x"]))
    assert "/motori" in sorgente
    assert "Voci Cartesia per profilo" in sorgente
