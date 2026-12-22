"""RC5 · revisioni spiegate e quattro stati del motore, senza false riconnessioni.

Due difetti chiusi qui:

* il pannello mostrava tre numeri (progetto, video, export) senza dire **che cosa
  fossero** né perché potessero essere diversi; e senza manifest lo stato
  dell'export non era dichiarato affatto;
* la Home chiamava «attivo» un motore solo perché era **configurato**, e una
  vecchia inferenza riuscita faceva credere che fosse ancora collegato.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(isolated_env):
    from kora_studio.api.app import create_app

    app = create_app(db_path=isolated_env["db_path"], auto_seed=False)
    with TestClient(app, headers={"X-Kora-Local": "1"}) as test_client:
        yield test_client


def _progetto(client: TestClient, titolo: str = "Revisioni RC5") -> str:
    risposta = client.post("/api/projects", json={"title": titolo, "theme": "cucina"})
    assert risposta.status_code in (200, 201), risposta.text
    return risposta.json()["project"]["id"]


def _revisione(pid: str, numero: int, isolated_env) -> None:
    import sqlite3

    with sqlite3.connect(isolated_env["db_path"]) as conn:
        conn.execute("UPDATE projects SET current_version = ? WHERE id = ?", (numero, pid))
        conn.commit()


def _manifest(pid: str, *, corrente: int, generazione: int, export: int) -> dict:
    from kora_studio.config import EXPORTS_DIR
    from kora_studio.core import manifest_export

    cartella = Path(EXPORTS_DIR) / pid
    cartella.mkdir(parents=True, exist_ok=True)
    video = cartella / f"{pid}_reel_final.mp4"
    video.write_bytes(b"\x00" * 8192)
    manifest = manifest_export.costruisci(
        export_file=video,
        revisioni={"corrente": corrente, "generazione": generazione, "export": export},
        impronte={"nodi": {"render": "a" * 64}, "impronta_progetto": "b" * 64},
        misure={"frame_finale": 625},
    )
    (cartella / "manifest_core.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


# ------------------------------------------------- senza manifest: stato assente
def test_senza_manifest_la_spiegazione_c_e_e_lo_stato_e_assente(client):
    pid = _progetto(client)
    corpo = client.get(f"/api/projects/{pid}/revisioni").json()

    revisioni = corpo["revisioni_export"]
    assert revisioni["stato_export"] == "assente"
    assert revisioni["verificato"] is False
    spiegazione = revisioni["spiegazione"]
    assert spiegazione["corrente"], "la revisione corrente va spiegata anche senza export"
    assert "nessun export" in spiegazione["export"]
    assert spiegazione["regola"], "la regola delle tre revisioni è dichiarata, non implicita"
    assert revisioni["export"] is None


# ------------------------------------- tre revisioni distinte: spiegate e distinte
def test_le_tre_revisioni_sono_spiegate_e_distinte(client, isolated_env):
    pid = _progetto(client)
    _revisione(pid, 28, isolated_env)
    _manifest(pid, corrente=28, generazione=27, export=27)

    corpo = client.get(f"/api/projects/{pid}/revisioni").json()
    revisioni = corpo["revisioni_export"]

    assert revisioni["corrente"] == 28
    assert revisioni["generazione"] == 27
    assert revisioni["export"] == 27
    assert revisioni["distinte"] is True
    assert revisioni["stato_export"] == "storico", (
        "il file è del progetto di prima: resta storia valida, non «aggiornato»"
    )
    spiegazione = revisioni["spiegazione"]
    assert "28" in spiegazione["corrente"]
    assert "27" in spiegazione["generazione"]
    assert "27" in spiegazione["export"]
    assert spiegazione["obsoleto"] is True
    assert "il file è storia" in spiegazione["motivo"]
    assert revisioni["stato"] in {"obsoleto", "sconosciuto"}
