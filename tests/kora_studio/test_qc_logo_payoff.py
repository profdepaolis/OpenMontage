"""3.6.23 — il logo della chiusura è sempre quello originale, e il payoff si cerca dove è scritto.

Il caso vero: un teaser v2 muto, con «The Art of Being.» come **testo a schermo**
e non come sottotitolo, veniva bloccato dal Controllo Qualità con
«Outro privo di logo originale o payoff esatto» e l'export non partiva.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from kora_studio import reel_spec
from kora_studio.agents.brand_guardian import BrandGuardian
from kora_studio.agents.quality_controller import QualityController
from kora_studio.brand.brand_brain import BrandBrain
from kora_studio.db.database import Database
from kora_studio.vault.media_vault import MediaVault

RADICE_TEST = Path(__file__).resolve().parents[2]
FOTO = (RADICE_TEST / "docs" / "KORA_Teaser_01_Il_Vento_v2_FOTO.json")
NOME_CONTROLLO = "Logo originale e payoff esatto 'The Art of Being'"


@pytest.fixture()
def db(isolated_env) -> Database:
    return Database(Path(isolated_env["db_path"]))


@pytest.fixture()
def vault(db) -> MediaVault:
    from tests.kora_studio._precondizioni import ASSETS_MANCANTI, MOTIVO_ASSETS
    if ASSETS_MANCANTI:
        pytest.skip(MOTIVO_ASSETS)
    v = MediaVault(db)
    v.seed_kora_authentic_assets()
    return v


@pytest.fixture()
def qc(vault, db) -> QualityController:
    return QualityController(vault, BrandGuardian(BrandBrain(db)))


@pytest.fixture()
def scene():
    reel = json.loads(FOTO.read_text(encoding="utf-8"))
    return reel_spec.costruisci_scene(reel_spec.normalizza(reel))


def _controllo(report) -> object:
    return next(c for c in report.checks if c.name == NOME_CONTROLLO)


def _ispezione(qc, scene, tmp_path):
    mp4 = tmp_path / "finale.mp4"
    mp4.write_bytes(b"\x00" * 20000)
    return qc.inspect_reel(
        mp4,
        scene,
        expected_duration_sec=23.0,
        voiceover_present=False,
        caption_source="editorial",
    )


# --------------------------------------------------------------------------- #
# 1 · il logo è sempre quello originale
# --------------------------------------------------------------------------- #


def test_logo_canonico_e_quello_del_brand(vault):
    logo = vault.get_logo_asset()
    assert logo is not None
    assert logo["origin"] == "kora_brand_originale"
    assert logo["filename"].lower().startswith("logo kora")


def test_una_copia_piu_recente_non_prende_il_posto_del_logo(vault, tmp_path):
    copia = tmp_path / "logo_kora.png"
    Image.new("RGB", (512, 512), (250, 247, 242)).save(copia)
    asset = vault.ingest_file(copia, origin="reel_import", tags=["reel_import"])
    assert asset["category"] == "Logo"
    # il Vault ha ora due logo: quello canonico resta l'originale del brand
    assert vault.get_logo_asset()["id"] != asset["id"]
    assert vault.get_logo_asset()["origin"] == "kora_brand_originale"


# --------------------------------------------------------------------------- #
# 2 · chiusura riconosciuta anche senza "outro": true
# --------------------------------------------------------------------------- #


def test_inquadratura_outro_logo_basta_a_dichiarare_la_chiusura():
    reel = json.loads(FOTO.read_text(encoding="utf-8"))
    for scena in reel["scene"]:
        scena.pop("outro", None)
    normalizzato = reel_spec.normalizza(reel)
    assert normalizzato["scene"][-1]["outro"] is True
    assert all(not s["outro"] for s in normalizzato["scene"][:-1])


# --------------------------------------------------------------------------- #
# 3 · il payoff si cerca dove è stato scritto
# --------------------------------------------------------------------------- #


def test_teaser_muto_con_payoff_nei_testi_a_schermo_passa(qc, scene, tmp_path):
    ultima = scene[-1]
    assert ultima.subtitle_text == ""
    assert "The Art of Being." in [t["testo"] for t in ultima.screen_texts]

    report = _ispezione(qc, scene, tmp_path)
    controllo = _controllo(report)
    assert controllo.passed is True, controllo.detail
    assert "payoff" in controllo.detail.lower()


def test_payoff_nel_sottotitolo_continua_a_passare(qc, scene, tmp_path):
    ultima = scene[-1]
    ultima.screen_texts = []
    ultima.subtitle_text = "The Art of Being."
    controllo = _controllo(_ispezione(qc, scene, tmp_path))
    assert controllo.passed is True, controllo.detail


def test_payoff_nella_voce_passa(qc, scene, tmp_path):
    ultima = scene[-1]
    ultima.screen_texts = []
    ultima.subtitle_text = ""
    ultima.spoken_text = "KORA. The Art of Being."
    ultima.voiceover_enabled = True
    controllo = _controllo(_ispezione(qc, scene, tmp_path))
    assert controllo.passed is True, controllo.detail


def test_senza_payoff_il_controllo_fallisce_e_dice_cosa_fare(qc, scene, tmp_path):
    ultima = scene[-1]
    ultima.screen_texts = [{"testo": "29 · 30 DICEMBRE 2026", "inizio": 0.0, "fine": 2.0}]
    ultima.subtitle_text = ""
    ultima.spoken_text = ""
    controllo = _controllo(_ispezione(qc, scene, tmp_path))
    assert controllo.passed is False
    assert "payoff" in controllo.detail.lower()
    assert "testo a schermo" in controllo.detail.lower()


def test_senza_logo_nel_vault_il_controllo_fallisce(db, scene, tmp_path):
    vuoto = MediaVault(Database(Path(tmp_path / "vuoto.db")))
    qc_vuoto = QualityController(vuoto, BrandGuardian(BrandBrain(Database(Path(tmp_path / "vuoto.db")))))
    controllo = _controllo(_ispezione(qc_vuoto, scene, tmp_path))
    assert controllo.passed is False
    assert "logo" in controllo.detail.lower()


def test_senza_scena_di_chiusura_il_controllo_fallisce(qc, scene, tmp_path):
    for scena in scene:
        scena.is_outro = False
    controllo = _controllo(_ispezione(qc, scene, tmp_path))
    assert controllo.passed is False
    assert "chiusura" in controllo.detail.lower()


def test_chiusura_con_copia_del_logo_passa_comunque(qc, vault, scene, tmp_path):
    """Il montaggio usa il logo del Vault: la scena può puntare anche a una copia."""
    copia = tmp_path / "logo_campagna.png"
    Image.new("RGB", (512, 512), (250, 247, 242)).save(copia)
    asset = vault.ingest_file(copia, origin="reel_import", tags=["reel_import"])
    scene[-1].selected_asset_id = asset["id"]
    controllo = _controllo(_ispezione(qc, scene, tmp_path))
    assert controllo.passed is True, controllo.detail
