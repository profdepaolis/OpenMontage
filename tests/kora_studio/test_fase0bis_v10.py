"""Fase 0-bis / V10 — il manifest è verificabile o non lo è.

Mandato 0-bis (V10): un manifest dichiara le **tre revisioni** (`corrente`, `generazione`,
`export`), l'**SHA-256 dell'export** e quello di ogni asset consumato; `verifica` non
risponde `ok: true` quando questi dati mancano o sono discordi. Lo snapshot congelato ha
un'impronta propria: un manifest storico resta com'è e resta leggibile.

Sulla Fase 0 consegnata revisioni `null`, hash dell'export assente e hash dell'asset
discorde producevano `verifica.ok: true`. Questi collaudi fallivano.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kora_studio.core import manifest_export as me


@pytest.fixture()
def materiale(tmp_path: Path) -> dict:
    export = tmp_path / "reel.mp4"
    export.write_bytes(b"export sintetico")
    firma = tmp_path / "firma.wav"
    firma.write_bytes(b"firma sintetica")
    return {"export": export, "firma": firma, "cartella": tmp_path}


def _manifest(materiale: dict, **extra) -> dict:
    parametri = dict(
        export_file=materiale["export"],
        revisioni={"corrente": 101, "generazione": 12, "export": 7},
        impronte={"nodi": {"render": {"impronta": "r" * 64}}, "impronta_progetto": "p" * 64},
        asset=[{"file": materiale["firma"], "ruolo": "firma", "sha256": me.sha_file(materiale["firma"])}],
        misure={"lufs": -14.5, "true_peak_db": -1.4},
    )
    parametri.update(extra)
    return me.costruisci(**parametri)


def test_un_manifest_completo_e_verificabile(materiale):
    manifest = _manifest(materiale)
    esito = me.verifica(manifest)

    assert esito["ok"] is True, esito["errori"]
    assert esito["asset_verificati"] == 1
    assert manifest["revisioni"] == {"corrente": 101, "generazione": 12, "export": 7}
    assert manifest["export"]["sha256"] == me.sha_file(materiale["export"])
    assert manifest["impronta_snapshot"]


def test_revisioni_nulle_non_passano(materiale):
    manifest = _manifest(materiale)
    manifest["revisioni"] = {"corrente": None, "generazione": None, "export": None}
    esito = me.verifica(manifest)

    assert esito["ok"] is False
    for chiave in ("corrente", "generazione", "export"):
        assert any(chiave in errore for errore in esito["errori"]), chiave


def test_l_export_senza_hash_non_passa(materiale):
    manifest = _manifest(materiale, calcola_hash_export=False)
    esito = me.verifica(manifest)
    assert esito["ok"] is False
    assert any("SHA-256" in errore for errore in esito["errori"])


def test_l_hash_dell_export_discorde_non_passa(materiale):
    manifest = _manifest(materiale)
    manifest["export"]["sha256"] = "0" * 64
    esito = me.verifica(manifest)
    assert esito["ok"] is False
    assert any("export" in errore and "SHA-256" in errore for errore in esito["errori"])


def test_l_asset_alterato_dopo_l_export_non_passa(materiale):
    manifest = _manifest(materiale)
    materiale["firma"].write_bytes(b"firma cambiata dopo l'export")
    esito = me.verifica(manifest)

    assert esito["ok"] is False
    assert esito["asset"][0]["ok"] is False
    assert "SHA-256 diverso" in esito["asset"][0]["motivo"]


def test_un_asset_senza_hash_non_e_verificabile(materiale):
    manifest = _manifest(materiale)
    manifest["asset"][0].pop("sha256")
    esito = me.verifica(manifest)
    assert esito["ok"] is False
    assert any("asset" in errore for errore in esito["errori"])


def test_lo_snapshot_manomesso_non_passa(materiale):
    manifest = _manifest(materiale)
    manifest["snapshot"]["misure"]["lufs"] = -6.0
    esito = me.verifica(manifest)
    assert esito["ok"] is False
    assert any("snapshot" in errore for errore in esito["errori"])


def test_il_protocollo_e_la_versione_di_schema_sono_obbligatori(materiale):
    manifest = _manifest(materiale)
    manifest["protocollo"] = "altro-protocollo"
    manifest["versione_schema"] = 99
    esito = me.verifica(manifest)
    assert esito["ok"] is False
    assert any("protocollo" in errore for errore in esito["errori"])
    assert any("schema" in errore for errore in esito["errori"])


def test_un_manifest_obsoleto_resta_storia_valida(materiale):
    manifest = _manifest(materiale)
    stato = me.stato(manifest, "z" * 64)
    assert stato["stato"] == "obsoleto"
    assert stato["storico_valido"] is True
    assert stato["integro"] is True


def test_il_round_trip_su_disco_conserva_tutto(materiale):
    manifest = _manifest(materiale)
    percorso = materiale["cartella"] / "manifest.json"
    me.scrivi(manifest, percorso)
    riletto = me.leggi(percorso)

    assert riletto == manifest
    assert me.verifica(riletto)["ok"] is True
    # il JSON è leggibile e non contiene valori non serializzabili
    json.dumps(riletto)
