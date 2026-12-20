"""Fase 0 / F0.1 — manifest di export: tre revisioni, hash, stato fresco/obsoleto.

Collaudo del mandato: «tracciabilità tra progetto, preview, mix, render ed export;
manifest coerente con gli asset effettivamente utilizzati».
"""

from __future__ import annotations

import json
from pathlib import Path

from kora_studio.core import manifest_export


def _export(tmp_path: Path, contenuto: bytes = b"finto-mp4") -> Path:
    percorso = tmp_path / "export.mp4"
    percorso.write_bytes(contenuto)
    return percorso


def _asset(tmp_path: Path, nome: str = "firma.wav", contenuto: bytes = b"firma") -> Path:
    percorso = tmp_path / nome
    percorso.write_bytes(contenuto)
    return percorso


def _impronte(render: str = "r" * 64) -> dict:
    return {
        "protocollo": "kora-impronte/1",
        "nodi": {"testi": {"impronta": "t" * 64}, "render": {"impronta": render}},
        "impronta_progetto": "p" * 64,
    }


def test_manifest_ha_tre_revisioni_distinte(tmp_path: Path):
    export = _export(tmp_path)
    manifest = manifest_export.costruisci(
        export_file=export,
        revisioni={"corrente": 7, "generazione": 6, "export": 6},
        impronte=_impronte(),
        asset=[_asset(tmp_path)],
        misure={"w": 1080, "h": 1920, "fps": 25, "frame": 625, "durata_sec": 25.0},
    )
    assert manifest["revisioni"] == {"corrente": 7, "generazione": 6, "export": 6}
    assert manifest["revisioni_distinte"] is True
    assert manifest["protocollo"] == "kora-export-manifest/1"
    # il caso A.4 della baseline: il file esportato non è «la revisione corrente»
    assert manifest["revisioni"]["corrente"] != manifest["revisioni"]["export"]


def test_manifest_calcola_hash_di_export_e_asset(tmp_path: Path):
    export = _export(tmp_path)
    firma = _asset(tmp_path)
    manifest = manifest_export.costruisci(
        export_file=export,
        revisioni={"corrente": 6, "generazione": 6, "export": 6},
        impronte=_impronte(),
        asset=[{"file": firma, "ruolo": "firma"}],
    )
    assert manifest["export"]["sha256"] == manifest_export.sha_file(export)
    assert manifest["asset"][0]["sha256"] == manifest_export.sha_file(firma)
    assert manifest["asset"][0]["ruolo"] == "firma"
    assert manifest["asset"][0]["esiste"] is True


def test_verifica_ok_su_manifest_coerente(tmp_path: Path):
    export = _export(tmp_path)
    firma = _asset(tmp_path)
    manifest = manifest_export.costruisci(
        export_file=export,
        revisioni={"corrente": 6, "generazione": 6, "export": 6},
        impronte=_impronte(),
        asset=[{"file": firma, "ruolo": "firma"}],
    )
    esito = manifest_export.verifica(manifest)
    assert esito["ok"] is True, esito["errori"]
    assert esito["asset_verificati"] == 1


def test_verifica_blocca_asset_cambiato_dopo_l_export(tmp_path: Path):
    export = _export(tmp_path)
    firma = _asset(tmp_path)
    manifest = manifest_export.costruisci(
        export_file=export,
        revisioni={"corrente": 6, "generazione": 6, "export": 6},
        impronte=_impronte(),
        asset=[{"file": firma, "ruolo": "firma"}],
    )
    firma.write_bytes(b"firma-modificata")
    esito = manifest_export.verifica(manifest)
    assert esito["ok"] is False
    assert any("SHA-256 diverso" in e for e in esito["errori"])
    assert esito["asset"][0]["ok"] is False


def test_verifica_blocca_export_mancante(tmp_path: Path):
    export = _export(tmp_path)
    manifest = manifest_export.costruisci(
        export_file=export,
        revisioni={"corrente": 1, "generazione": 1, "export": 1},
        impronte=_impronte(),
    )
    export.unlink()
    esito = manifest_export.verifica(manifest)
    assert esito["ok"] is False
    assert any("export non trovato" in e for e in esito["errori"])


def test_manifest_incompleto_non_passa(tmp_path: Path):
    esito = manifest_export.verifica({"protocollo": "kora-export-manifest/1"})
    assert esito["ok"] is False
    assert any("export" in e for e in esito["errori"])
    assert any("asset" in e for e in esito["errori"])


def test_senza_misure_il_manifest_lo_dichiara(tmp_path: Path):
    manifest = manifest_export.costruisci(
        export_file=_export(tmp_path),
        revisioni={"corrente": 1, "generazione": 1, "export": 1},
        impronte=_impronte(),
    )
    assert manifest["misure"] == {}
    assert manifest["limiti"]  # nessuna misura inventata
    assert "nessuna misura" in manifest["limiti"][0]


def test_stato_fresco_obsoleto_sconosciuto(tmp_path: Path):
    manifest = manifest_export.costruisci(
        export_file=_export(tmp_path),
        revisioni={"corrente": 6, "generazione": 6, "export": 6},
        impronte=_impronte(render="r" * 64),
    )
    fresco = manifest_export.stato(manifest, "r" * 64)
    assert fresco["stato"] == "fresco"
    obsoleto = manifest_export.stato(manifest, "z" * 64)
    assert obsoleto["stato"] == "obsoleto"
    assert obsoleto["revisione_export"] == 6
    sconosciuto = manifest_export.stato(manifest, None)
    assert sconosciuto["stato"] == "sconosciuto"


def test_scrittura_e_rilettura_conservano_il_contenuto(tmp_path: Path):
    manifest = manifest_export.costruisci(
        export_file=_export(tmp_path),
        revisioni={"corrente": 3, "generazione": 3, "export": 2},
        impronte=_impronte(),
        asset=[{"file": _asset(tmp_path), "ruolo": "firma"}],
    )
    destinazione = tmp_path / "manifest.json"
    scritto = manifest_export.scrivi(manifest, destinazione)
    assert destinazione.is_file()
    assert scritto["sha256"] == manifest_export.sha_file(destinazione)
    riletto = manifest_export.leggi(destinazione)
    assert riletto["revisioni"] == manifest["revisioni"]
    assert len(riletto["asset"]) == 1


def test_manifest_illeggibile_restituisce_il_motivo(tmp_path: Path):
    percorso = tmp_path / "rotto.json"
    percorso.write_text("{ non json", encoding="utf-8")
    letto = manifest_export.leggi(percorso)
    assert "errore" in letto
    assente = manifest_export.leggi(tmp_path / "manca.json")
    assert "errore" in assente


def test_riepilogo_mostra_tre_revisioni_e_asset_mancanti(tmp_path: Path):
    firma = _asset(tmp_path)
    manifest = manifest_export.costruisci(
        export_file=_export(tmp_path),
        revisioni={"corrente": 9, "generazione": 8, "export": 7},
        impronte=_impronte(),
        asset=[{"file": firma, "ruolo": "firma"}],
    )
    riepilogo = manifest_export.riepilogo(manifest)
    assert riepilogo["revisioni"] == {
        "corrente": 9,
        "generazione": 8,
        "export": 7,
        "distinte": True,
    }
    assert riepilogo["asset_mancanti"] == []


def test_manifest_scritto_e_json_valido(tmp_path: Path):
    manifest = manifest_export.costruisci(
        export_file=_export(tmp_path),
        revisioni={"corrente": 1, "generazione": 1, "export": 1},
        impronte=_impronte(),
    )
    percorso = tmp_path / "m.json"
    manifest_export.scrivi(manifest, percorso)
    dati = json.loads(percorso.read_text(encoding="utf-8"))
    assert dati["protocollo"] == "kora-export-manifest/1"
