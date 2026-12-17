"""Preferenze dei motori vocali, pagina di controllo e cancellazione materiali."""

from __future__ import annotations

import json

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kora_studio import prefs
from kora_studio.agents.director import KoraDirector
from kora_studio.api.app import create_app
from kora_studio.db.database import Database


@pytest.fixture()
def director(isolated_env) -> KoraDirector:
    db = Database(Path(isolated_env["db_path"]))
    return KoraDirector(db=db)


@pytest.fixture()
def client(isolated_env, director):
    app = create_app(db_path=isolated_env["db_path"], auto_seed=False)
    return TestClient(app)


@pytest.fixture()
def file_prefs(tmp_path, monkeypatch):
    percorso = tmp_path / "settings" / "motori.json"
    monkeypatch.setattr(prefs, "FILE_PREFERENZE", percorso)
    monkeypatch.delenv("KORA_TTS_ENGINE", raising=False)
    return percorso


def test_edge_parte_spento_e_gli_altri_accesi(file_prefs):
    dati = prefs.leggi()
    assert dati["voce"]["abilitati"]["edge"] is False
    assert dati["voce"]["abilitati"]["kokoro"] is True
    assert prefs.abilitato("edge") is False


def test_salvataggio_e_rilettura(file_prefs):
    prefs.scrivi({"voce": {"preferito": "cartesia", "abilitati": {"edge": True, "piper": False}}})
    assert file_prefs.is_file()
    dati = json.loads(file_prefs.read_text(encoding="utf-8"))
    assert dati["voce"]["preferito"] == "cartesia"
    assert dati["voce"]["abilitati"]["edge"] is True
    assert prefs.abilitato("piper") is False
    assert prefs.preferito() == "cartesia"


def test_motore_preferito_spento_viene_rifiutato(file_prefs):
    with pytest.raises(ValueError):
        prefs.scrivi({"voce": {"preferito": "edge", "abilitati": {"edge": False}}})


def test_tutti_i_motori_spenti_vengono_rifiutati(file_prefs):
    with pytest.raises(ValueError):
        prefs.scrivi({"voce": {"abilitati": {nome: False for nome in prefs.MOTORI_VOCE}}})


def test_ambiente_vince_sulla_preferenza_salvata(file_prefs, monkeypatch):
    prefs.scrivi({"voce": {"preferito": "kokoro"}})
    monkeypatch.setenv("KORA_TTS_ENGINE", "cartesia")
    assert prefs.preferito() == "cartesia"
    assert prefs.riepilogo()["preferito_da_ambiente"] is True


def test_file_corrotto_non_blocca(file_prefs):
    file_prefs.parent.mkdir(parents=True, exist_ok=True)
    file_prefs.write_text("{ non è json", encoding="utf-8")
    dati = prefs.leggi()
    assert dati["voce"]["abilitati"]["kokoro"] is True


def test_api_preferenze(client, file_prefs):
    res = client.get("/api/impostazioni/motori-voce")
    assert res.status_code == 200, res.text
    corpo = res.json()
    assert corpo["ok"] is True
    assert {m["id"] for m in corpo["motori"]} == set(prefs.MOTORI_VOCE)
    assert "disponibilita" in corpo

    aggiornato = client.put(
        "/api/impostazioni/motori-voce",
        json={"preferito": "kokoro", "abilitati": {"edge": True}},
    )
    assert aggiornato.status_code == 200, aggiornato.text
    assert aggiornato.json()["preferito"] == "kokoro"

    rifiutato = client.put(
        "/api/impostazioni/motori-voce",
        json={"preferito": "edge", "abilitati": {"edge": False, "kokoro": True}},
    )
    assert rifiutato.status_code == 400
    assert "spento" in rifiutato.json()["detail"]


def test_pagina_motori_raggiungibile(client):
    res = client.get("/motori")
    assert res.status_code == 200, res.text
    assert "Motori della voce" in res.text


def test_il_direttore_ha_tutti_i_motori_della_catena():
    """Regressione 3.6.13: la catena chiamava `_synthesize_cartesia` che non esisteva."""
    from kora_studio.agents.voice_director import VoiceDirector

    for nome in (
        "_synthesize_cartesia",
        "_sintetizza_kokoro",
        "_synthesize_elevenlabs",
        "_synthesize_openai_tts",
        "_synthesize_piper",
        "_synthesize_edge_tts",
    ):
        assert hasattr(VoiceDirector, nome), f"manca {nome}"


def test_provider_cartesia_presente_nel_catalogo(client):
    res = client.get("/api/providers")
    assert res.status_code == 200, res.text
    ids = {p["id"] for p in res.json()}
    assert "cartesia_api" in ids


def test_messaggio_chiave_cartesia_e_azionabile():
    from kora_studio.agents import cartesia_tts

    pronto, motivo = cartesia_tts.disponibile("")
    assert pronto is False
    assert "Provider AI" in motivo
    assert "CARTESIA_API_KEY" in motivo


def test_cancellazione_materiale_inesistente(client):
    res = client.delete("/api/vault/asset-che-non-esiste")
    assert res.status_code == 404
