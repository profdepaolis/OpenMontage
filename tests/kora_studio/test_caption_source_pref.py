"""3.6.17 — la scelta dei sottotitoli si salva subito, e «manca la timeline» non è un conflitto."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kora_studio.agents.director import KoraDirector
from kora_studio.api.app import create_app
from kora_studio.db.database import Database
from kora_studio.db.models import ProductionMode


@pytest.fixture()
def director(isolated_env) -> KoraDirector:
    return KoraDirector(db=Database(Path(isolated_env["db_path"])))


@pytest.fixture()
def client(isolated_env, director):
    app = create_app(db_path=isolated_env["db_path"], auto_seed=False)
    return TestClient(app)


@pytest.fixture()
def project(director):
    concept = director.creative.surprise_me(duration_sec=20)[0]
    return director.create_project(
        title="Prova sottotitoli",
        theme="Mare",
        mode="theme",
        preset=concept.preset,
        production_mode=ProductionMode.GUIDATA.value,
        voice_id="brando",
        target_duration_sec=20,
        concept=concept,
    )


def test_default_fedele_alla_trascrizione(director, project):
    assert director.caption_source_for(project["id"]) == "transcript"


def test_scelta_editoriale_salvata_subito(client, director, project):
    res = client.put(
        f"/api/projects/{project['id']}/caption-source",
        json={"caption_source": "editorial"},
    )
    assert res.status_code == 200
    assert res.json()["caption_source"] == "editorial"
    # la preferenza è nel database, non solo nella risposta
    assert director.caption_source_for(project["id"]) == "editorial"
    assert client.get(f"/api/projects/{project['id']}/caption-source").json()["caption_source"] == "editorial"


def test_scelta_fedele_si_puo_ripristinare(client, director, project):
    client.put(f"/api/projects/{project['id']}/caption-source", json={"caption_source": "editorial"})
    client.put(f"/api/projects/{project['id']}/caption-source", json={"caption_source": "transcript"})
    assert director.caption_source_for(project["id"]) == "transcript"


def test_valore_non_valido_rifiutato(client, director, project):
    res = client.put(
        f"/api/projects/{project['id']}/caption-source",
        json={"caption_source": "inventato"},
    )
    assert res.status_code == 400
    assert director.caption_source_for(project["id"]) == "transcript"


def test_verifica_senza_timeline_non_parla_di_conflitti(client, project):
    res = client.post(f"/api/projects/{project['id']}/sync/verify")
    assert res.status_code == 200
    dati = res.json()
    assert dati["stato"] == "timeline_assente"
    assert dati["ok"] is False
    assert all(i["severity"] != "error" for i in dati["issues"])


def test_verifica_riporta_la_scelta_dichiarata(client, project):
    client.put(f"/api/projects/{project['id']}/caption-source", json={"caption_source": "editorial"})
    dati = client.post(f"/api/projects/{project['id']}/sync/verify").json()
    assert dati["caption_source"] == "editorial"


def test_progetto_inesistente_404(client):
    assert client.get("/api/projects/non-esiste/caption-source").status_code == 404
    assert (
        client.put("/api/projects/non-esiste/caption-source", json={"caption_source": "editorial"}).status_code
        == 404
    )
