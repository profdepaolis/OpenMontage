"""3.6.19 — import del Reel scritto fuori (ChatGPT): o tutto, o niente."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from kora_studio import reel_spec
from kora_studio.agents.director import KoraDirector
from kora_studio.api.app import create_app
from kora_studio.db.database import Database
RADICE_TEST = Path(__file__).resolve().parents[2]

ESEMPIO = (RADICE_TEST / "docs" / "esempio_reel_scuola_vela.json")


@pytest.fixture()
def reel() -> dict:
    return json.loads(ESEMPIO.read_text(encoding="utf-8"))


@pytest.fixture()
def director(isolated_env) -> KoraDirector:
    return KoraDirector(db=Database(Path(isolated_env["db_path"])))


@pytest.fixture()
def client(isolated_env, director):
    return TestClient(create_app(db_path=isolated_env["db_path"], auto_seed=False))


@pytest.fixture()
def materiali(tmp_path, reel) -> Path:
    """Una cartella con i file citati dal Reel: immagini vere, non segnaposti."""
    cartella = tmp_path / "materiali"
    cartella.mkdir()
    nomi = {s["materiale"] for s in reel["scene"] if s.get("materiale")}
    for i, nome in enumerate(sorted(nomi)):
        Image.new("RGB", (640, 360), (30 + i * 10, 90, 120)).save(cartella / nome)
    return cartella


def test_esempio_valido_senza_avvisi(reel):
    normalizzato = reel_spec.normalizza(reel)
    assert normalizzato["progetto"]["titolo"] == "La scuola di vela KORA"
    assert normalizzato["progetto"]["durata_secondi"] == 30.0
    assert len(normalizzato["scene"]) == 7
    # unico avviso: è un file v1, letto con le regole v2
    assert normalizzato["avvisi"] == ["File kora-reel/1: letto e interpretato con le regole del protocollo v2."]


def test_frame_contigui_e_numerazione(reel):
    scene = reel_spec.costruisci_scene(reel_spec.normalizza(reel))
    assert scene[0].start_frame == 0
    for prima, dopo in zip(scene, scene[1:]):
        assert dopo.start_frame == prima.end_frame
    assert scene[-1].is_outro is True
    assert scene[-1].shot_framing == "outro_logo"


def test_troppe_scene_rifiutate(reel):
    # 3.6.21 — il minimo è 1 scena; a essere rifiutato è il superamento di 30
    reel["scene"] = [
        {"numero": i + 1, "durata_secondi": 3, "materiale": "clip.mp4", "voce": "Una frase."}
        for i in range(31)
    ]
    with pytest.raises(reel_spec.ReelSpecError) as errore:
        reel_spec.normalizza(reel)
    assert any("scene:" in p for p in errore.value.problemi)


def test_durata_fuori_intervallo_rifiutata(reel):
    # 3.6.21 — fino a 60 s per scena: fuori intervallo significa oltre
    reel["scene"][0]["durata_secondi"] = 61
    with pytest.raises(reel_spec.ReelSpecError) as errore:
        reel_spec.normalizza(reel)
    assert any("durata_secondi" in p for p in errore.value.problemi)


def test_movimento_inventato_rifiutato(reel):
    reel["scene"][1]["movimento"] = "drone_orbitale"
    with pytest.raises(reel_spec.ReelSpecError) as errore:
        reel_spec.normalizza(reel)
    assert any("scene[1].movimento" in p for p in errore.value.problemi)


def test_sinonimi_italiani_tradotti(reel):
    reel["scene"][1]["inquadratura"] = "campo ampio"
    reel["scene"][1]["movimento"] = "carrello avanti"
    reel["scene"][1]["transizione"] = "dissolvenza"
    normalizzato = reel_spec.normalizza(reel)
    scena = normalizzato["scene"][1]
    assert scena["shot_framing"] == "campo_ampio"
    assert scena["camera_motion"] == "slow_push_in"
    assert scena["transition"] == "cross_dissolve"


def test_voce_troppo_veloce_e_solo_un_avviso(reel):
    reel["scene"][0]["durata_secondi"] = 2
    reel["scene"][0]["voce"] = (
        "Questo è un testo volutamente lunghissimo che nessuna voce può pronunciare in due secondi netti"
    )
    normalizzato = reel_spec.normalizza(reel)
    assert any("parole" in a for a in normalizzato["avvisi"])
    # il testo non viene mai tagliato
    assert normalizzato["scene"][0]["spoken_text"].startswith("Questo è un testo volutamente")


def test_import_senza_materiali_crea_comunque_le_scene(client, reel):
    res = client.post("/api/reel/importa", json={"reel": reel})
    assert res.status_code == 200, res.text
    dati = res.json()
    assert dati["scene"] == 7
    assert dati["media_importati"] == 0


def test_import_con_cartella_abbina_i_materiali(client, reel, materiali):
    res = client.post("/api/reel/importa", json={"reel": reel, "cartella_materiali": str(materiali)})
    assert res.status_code == 200, res.text
    dati = res.json()
    assert dati["media_importati"] == 7
    assert dati["media_mancanti"] == []

    progetto = client.get(f"/api/projects/{dati['progetto']}").json()
    progetto = progetto.get("project", progetto)
    scene = progetto["storyboard"]
    assert len(scene) == 7
    assert all(s["selected_asset_id"] for s in scene)


def test_import_dichiara_sottotitoli_editoriali(client, reel):
    progetto_id = client.post("/api/reel/importa", json={"reel": reel}).json()["progetto"]
    assert client.get(f"/api/projects/{progetto_id}/caption-source").json()["caption_source"] == "editorial"


def test_import_rifiutato_non_crea_progetti(client, reel):
    reel["scene"] = [
        {"numero": i + 1, "durata_secondi": 3, "materiale": "clip.mp4", "voce": "Una frase."}
        for i in range(31)
    ]
    res = client.post("/api/reel/importa", json={"reel": reel})
    assert res.status_code == 400
    assert res.json()["detail"]["problemi"]
    assert client.get("/api/projects").json() == []


def test_materiale_mancante_viene_elenco_non_errore(client, reel, materiali):
    for file in materiali.iterdir():
        if file.name == "vela_03.jpg":
            file.unlink()
    dati = client.post("/api/reel/importa", json={"reel": reel, "cartella_materiali": str(materiali)}).json()
    assert dati["media_mancanti"] == ["vela_03.jpg"]
    assert any("vela_03.jpg" in a for a in dati["avvisi"])


def test_cartella_non_valida_400(client, reel):
    res = client.post("/api/reel/importa", json={"reel": reel, "cartella_materiali": "non/esiste"})
    assert res.status_code == 400


def test_spec_endpoint_descrive_i_limiti(client):
    dati = client.get("/api/reel/spec").json()
    assert dati["formato"] == "kora-reel/2"
    assert dati["scene_min"] == 1 and dati["scene_max"] == 30
    assert "tiziana" in dati["voci_ammesse"]
    assert "outro_logo" in dati["inquadrature_ammesse"]


def test_pagina_importa_raggiungibile(client):
    res = client.get("/importa")
    assert res.status_code == 200
    assert "Importa un Reel scritto fuori" in res.text


# ---------------------------------------------------------------- teaser muto 3.6.20
TEASER = {
    "formato": "kora-reel/1",
    "progetto": {
        "titolo": "KORA — Teaser 01 — Il vento",
        "tema": "Il vento anticipa una nuova esperienza KORA.",
        "preset": "KORA Cinematic Identity",
        "voce": "brando",
        "modalita": "GUIDATA",
        "durata_secondi": 20,
        "obiettivo": "Suscitare attesa per il 29 e 30 dicembre.",
        "call_to_action": "29 e 30 dicembre 2026. Segna le date.",
    },
    "musica": {"brano": "Minimal Cinematic Ambient", "volume": 0.22, "note": "Nessun voiceover."},
    "scene": [
        {
            "numero": 1,
            "durata_secondi": 3,
            "obiettivo": "Gancio visivo.",
            "voce": "",
            "inquadratura": "primissimo_piano",
            "movimento": "static_breathe",
            "transizione": "cut_on_motion",
            "materiale": "teaser01_01_vela.mp4",
        },
        {
            "numero": 2,
            "durata_secondi": 4,
            "voce": "",
            "titolo_schermo": "Qualcosa sta cambiando.",
            "inquadratura": "dettaglio_ravvicinato",
            "movimento": "tilt_up",
            "materiale": "teaser01_02_vela.mp4",
        },
        {
            "numero": 3,
            "durata_secondi": 6,
            "voce": "",
            "titolo_schermo": "Il vento ha una nuova direzione.",
            "inquadratura": "campo_ampio",
            "movimento": "static_breathe",
            "materiale": "teaser01_03_mare.mp4",
        },
        {
            "numero": 4,
            "durata_secondi": 4,
            "voce": "",
            "titolo_schermo": "29 · 30 DICEMBRE 2026",
            "inquadratura": "campo_ampio",
            "movimento": "slow_pull_out",
            "materiale": "teaser01_04_mare.mp4",
        },
        {
            "numero": 5,
            "durata_secondi": 3,
            "voce": "",
            "titolo_schermo": "The Art of Being.",
            "inquadratura": "outro_logo",
            "movimento": "static_breathe",
            "materiale": "logo_kora.png",
            "outro": True,
        },
    ],
}


def test_teaser_senza_voce_accettato():
    normalizzato = reel_spec.normalizza(TEASER)
    assert normalizzato["progetto"]["voiceover_abilitato"] is False
    assert len(normalizzato["scene"]) == 5
    assert normalizzato["progetto"]["durata_secondi"] == 20.0
    assert any("voiceover è disattivato" in a for a in normalizzato["avvisi"])


def test_teaser_importato_come_progetto(client):
    res = client.post("/api/reel/importa", json={"reel": TEASER})
    assert res.status_code == 200, res.text
    dati = res.json()
    assert dati["senza_voce"] is True
    assert dati["scene"] == 5
    progetto = client.get(f"/api/projects/{dati['progetto']}").json()
    progetto = progetto.get("project", progetto)
    assert progetto["preferences"]["senza_voce"] is True
    # 3.7.5 — il testo del JSON nasce come **elemento** con identità stabile:
    # `title_text` non viene più riscritto (era la doppia scrittura della 3.7.4.3)
    scena2 = progetto["storyboard"][1]
    assert scena2["title_text"] is None
    assert [e["testo"] for e in scena2["elementi"]] == ["Qualcosa sta cambiando."]
    assert scena2["elementi"][0]["id"].startswith("el:")


def test_scena_muta_dentro_un_reel_narrato_rifiutata():
    reel = dict(TEASER)
    reel["scene"] = [dict(s) for s in TEASER["scene"]]
    reel["scene"][0] = {**reel["scene"][0], "voce": "Il vento arriva prima di tutto."}
    # la scena 3 resta muta e senza titolo: dentro un Reel che parla è un buco
    reel["scene"][2].pop("titolo_schermo", None)
    with pytest.raises(reel_spec.ReelSpecError) as errore:
        reel_spec.normalizza(reel)
    assert any("senza voce" in p for p in errore.value.problemi)


def test_voiceover_dichiarato_acceso_accettato_se_i_testi_ci_sono():
    reel = dict(TEASER)
    reel["progetto"] = {**TEASER["progetto"], "voiceover_abilitato": True}
    reel["scene"] = [dict(s) for s in TEASER["scene"]]
    reel["scene"][0] = {**reel["scene"][0], "voce": "Il vento arriva prima di tutto."}
    normalizzato = reel_spec.normalizza(reel)
    assert normalizzato["progetto"]["voiceover_abilitato"] is True
