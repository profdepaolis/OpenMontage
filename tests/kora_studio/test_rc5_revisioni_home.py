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


# =====================================================================
# 3.7.5.3 — i quattro stati del motore, e nessuna riconnessione automatica
# =====================================================================
class _DBFinto:
    def __init__(self, store: dict | None = None) -> None:
        self.store = dict(store or {})

    def get_preference(self, key, default=None):
        return self.store.get(key, default)

    def set_preference(self, key, value):
        self.store[key] = value


class _AdapterFinto:
    def __init__(self, installed: bool = True, detail: str = "") -> None:
        self.installed = installed
        self.detail = detail

    def detect(self):
        return {
            "installed": self.installed,
            "binary": "/usr/local/bin/opencode",
            "version": "0.4.2" if self.installed else None,
            "detail": self.detail or ("pronto" if self.installed else "CLI non trovato"),
        }

    def raw_model_ids(self):
        return ["opencode/hy4-flash-free"]


def _manager(installed: bool = True, detail: str = "", store: dict | None = None):
    from kora_studio.ai_engine.model_manager import ModelManager

    adapter = _AdapterFinto(installed=installed, detail=detail)
    return ModelManager(_DBFinto(store), lambda pid: adapter)


def test_la_configurazione_non_riattiva_nulla():
    """Una scelta salvata non è una prova: `configurato` non significa `attivo`."""
    from kora_studio.ai_engine.model_manager import LAST_INFERENCE_KEY

    mm = _manager(
        installed=False,
        detail="CLI non trovato",
        store={
            LAST_INFERENCE_KEY: {
                "provider": "opencode",
                "model": "opencode/hy4-flash-free",
                "ok": True,
                "created_at": "2026-11-10T10:00:00Z",
            }
        },
    )
    stato = mm.status()["stato_motore"]
    assert stato["configurato"]["model"], "la configurazione c'è"
    assert stato["attivo"]["si"] is False
    assert stato["riconnessione_automatica"] is False
    # una vecchia inferenza riuscita non riaccende niente
    assert stato["ultima_inferenza"]["nota"].startswith("è storia")


def test_motore_configurato_ma_non_installato_non_e_attivo():
    mm = _manager(installed=False, detail="CLI non trovato")
    stato = mm.status()["stato_motore"]
    assert stato["disponibile"]["si"] is False
    assert stato["disponibile"]["installato"] is False
    assert "CLI non trovato" in stato["disponibile"]["motivo"]
    assert stato["attivo"]["si"] is False


def test_disponibile_ma_senza_prova_riuscita_non_e_attivo():
    mm = _manager(installed=True)
    stato = mm.status()["stato_motore"]
    assert stato["disponibile"]["si"] is True
    assert stato["attivo"]["si"] is False
    assert "nessuna prova" in stato["attivo"]["motivo"]


def test_attivo_solo_con_prova_riuscita_della_stessa_configurazione():
    from kora_studio.ai_engine.model_manager import TESTS_KEY

    mm = _manager(installed=True)
    configurazione = mm.effective_choice()
    altro = {
        "provider": configurazione["provider"],
        "model": "opencode/un-altro-modello",
        "ok": True,
        "latency_ms": 1200,
        "created_at": "2026-11-19T09:00:00Z",
    }
    mm.db.set_preference(TESTS_KEY, [altro])
    assert mm.status()["stato_motore"]["attivo"]["si"] is False, (
        "una prova di un altro modello non attiva questa configurazione"
    )

    stessa = dict(altro, model=configurazione["model"], latency_ms=980)
    mm.db.set_preference(TESTS_KEY, [altro, stessa])
    stato = mm.status()["stato_motore"]
    assert stato["attivo"]["si"] is True
    assert "980" in stato["attivo"]["prova"]
    assert stato["attivo"]["motivo"] == ""


def test_l_ultima_inferenza_e_storia_e_si_vede_che_e_diversa():
    from kora_studio.ai_engine.model_manager import LAST_INFERENCE_KEY

    mm = _manager(
        installed=True,
        store={
            LAST_INFERENCE_KEY: {
                "provider": "opencode",
                "model": "opencode/un-modello-vecchio",
                "ok": True,
                "created_at": "2026-10-01T08:30:00Z",
            }
        },
    )
    storia = mm.status()["stato_motore"]["ultima_inferenza"]
    assert storia["esiste"] is True
    assert storia["della_configurazione_attuale"] is False
    assert "altra configurazione" in storia["nota"]
    assert "è storia" in storia["nota"]
