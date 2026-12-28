"""3.6.21 — protocollo kora-reel/2: limiti larghi, voce facoltativa, clip riusate."""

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

TEASER_V2 = (RADICE_TEST / "docs" / "KORA_Teaser_01_Il_Vento_v2.json")
TEASER_V1 = (RADICE_TEST / "docs" / "esempio_reel_scuola_vela.json")


def _carica(percorso: Path) -> dict:
    return json.loads(percorso.read_text(encoding="utf-8"))


@pytest.fixture()
def director(isolated_env) -> KoraDirector:
    return KoraDirector(db=Database(Path(isolated_env["db_path"])))


@pytest.fixture()
def client(isolated_env, director):
    return TestClient(create_app(db_path=isolated_env["db_path"], auto_seed=False))


# ---------------------------------------------------------------- limiti tecnici


def test_limiti_tecnici_v2():
    limiti = reel_spec.limiti()
    assert limiti["scene_min"] == 1
    assert limiti["scene_max"] == 30
    assert limiti["durata_scena_min_sec"] == 0.5
    assert limiti["durata_scena_max_sec"] == 60.0
    assert limiti["durata_reel_min_sec"] == 3.0
    assert limiti["durata_reel_max_sec"] == 180.0
    assert limiti["fps_ammessi"] == [24, 25, 30, 60]
    assert limiti["formati_video"] == ["9:16", "4:5", "1:1", "16:9"]
    # i consigli sono separati dai limiti: non bloccano
    assert "parole_al_secondo_max" in limiti["consigli_non_bloccanti"]


def test_una_sola_scena_e_una_sola_clip():
    reel = {
        "formato": "kora-reel/2",
        "progetto": {
            "titolo": "Clip unica",
            "modalita_creativa": "VISUAL_ONLY",
            "fps": 30,
            "formato_video": "1:1",
        },
        "scene": [
            {
                "numero": 1,
                "durata_secondi": 12,
                "materiale": "master_unica.mp4",
                "movimento": "none",
                "transizione": "none",
            }
        ],
    }
    normalizzato = reel_spec.normalizza(reel)
    assert len(normalizzato["scene"]) == 1
    assert normalizzato["progetto"]["durata_secondi"] == 12.0
    assert normalizzato["progetto"]["voiceover_abilitato"] is False
    assert normalizzato["progetto"]["fps"] == 30
    assert normalizzato["progetto"]["formato_video"] == "1:1"


def test_trenta_scene_e_scena_da_sessanta_secondi():
    # 29 scene da 4 s (116 s) + una da 60 s = 176 s, dentro i 180 s tecnici
    scene = [
        {
            "numero": i + 1,
            "durata_secondi": 4,
            "materiale": "clip.mp4",
            "movimento": "none",
        }
        for i in range(29)
    ]
    scene.append({"numero": 30, "durata_secondi": 60, "materiale": "clip.mp4", "movimento": "none"})
    reel = {"formato": "kora-reel/2", "progetto": {"titolo": "Massimo"}, "scene": scene}
    normalizzato = reel_spec.normalizza(reel)
    assert len(normalizzato["scene"]) == 30
    assert normalizzato["scene"][-1]["durata_secondi"] == 60.0


def test_trentuno_scene_rifiutate():
    scene = [
        {"numero": i + 1, "durata_secondi": 3, "materiale": "clip.mp4"} for i in range(31)
    ]
    with pytest.raises(reel_spec.ReelSpecError) as errore:
        reel_spec.normalizza({"formato": "kora-reel/2", "progetto": {"titolo": "Troppe"}, "scene": scene})
    assert any("scene:" in p for p in errore.value.problemi)


def test_scena_sotto_mezzo_secondo_rifiutata():
    reel = {
        "formato": "kora-reel/2",
        "progetto": {"titolo": "Corto"},
        "scene": [{"numero": 1, "durata_secondi": 0.3, "materiale": "a.mp4"}],
    }
    with pytest.raises(reel_spec.ReelSpecError) as errore:
        reel_spec.normalizza(reel)
    assert any("durata_secondi" in p for p in errore.value.problemi)


def test_fps_non_ammesso_rifiutato():
    reel = {
        "formato": "kora-reel/2",
        "progetto": {"titolo": "Fps", "fps": 29.97},
        "scene": [{"numero": 1, "durata_secondi": 5, "materiale": "a.mp4"}],
    }
    with pytest.raises(reel_spec.ReelSpecError) as errore:
        reel_spec.normalizza(reel)
    assert any("fps" in p for p in errore.value.problemi)


def test_formato_video_non_ammesso_rifiutato():
    reel = {
        "formato": "kora-reel/2",
        "progetto": {"titolo": "Formato", "formato_video": "21:9"},
        "scene": [{"numero": 1, "durata_secondi": 5, "materiale": "a.mp4"}],
    }
    with pytest.raises(reel_spec.ReelSpecError) as errore:
        reel_spec.normalizza(reel)
    assert any("formato_video" in p for p in errore.value.problemi)


# ---------------------------------------------------------------- voce facoltativa


def test_voiceover_disattivato_non_richiede_testi():
    reel = {
        "formato": "kora-reel/2",
        "progetto": {"titolo": "Muto", "voiceover_abilitato": False},
        "scene": [
            {"numero": 1, "durata_secondi": 5, "materiale": "a.mp4", "voce": None},
            {"numero": 2, "durata_secondi": 5, "materiale": "a.mp4"},
        ],
    }
    normalizzato = reel_spec.normalizza(reel)
    assert normalizzato["progetto"]["voiceover_abilitato"] is False
    assert all(s["voiceover_abilitato"] is False for s in normalizzato["scene"])
    assert normalizzato["scene"][0]["spoken_text"] == ""


def test_voce_vuota_ma_voiceover_acceso_rifiutata_se_non_ce_testo():
    reel = {
        "formato": "kora-reel/2",
        "progetto": {"titolo": "Buco", "voiceover_abilitato": True},
        "scene": [
            {"numero": 1, "durata_secondi": 5, "materiale": "a.mp4", "voce": "Una frase."},
            {"numero": 2, "durata_secondi": 5, "materiale": "a.mp4", "voce": ""},
        ],
    }
    with pytest.raises(reel_spec.ReelSpecError) as errore:
        reel_spec.normalizza(reel)
    assert any("senza voce" in p for p in errore.value.problemi)


def test_se_nessuna_scena_parla_il_voiceover_si_spegne_da_solo():
    reel = {
        "formato": "kora-reel/2",
        "progetto": {"titolo": "Solo immagini", "modalita_creativa": "CUSTOM"},
        "scene": [{"numero": 1, "durata_secondi": 8, "materiale": "a.png"}],
    }
    normalizzato = reel_spec.normalizza(reel)
    assert normalizzato["progetto"]["voiceover_abilitato"] is False
    assert any("voiceover è disattivato" in a for a in normalizzato["avvisi"])


# ---------------------------------------------------------------- clip e trim


def test_clip_riusata_con_intervalli_diversi():
    normalizzato = reel_spec.normalizza(_carica(TEASER_V2))
    scene = normalizzato["scene"]
    assert {s["materiale"] for s in scene} == {"master_01_vela.mp4", "master_02_mare.mp4", "logo_kora.png"}
    intervalli = [(s["materiale"], s["trim_in"], s["trim_out"]) for s in scene if s["trim_in"] is not None]
    assert intervalli.count(("master_01_vela.mp4", 0.0, 3.0)) == 1
    assert intervalli.count(("master_01_vela.mp4", 3.0, 10.0)) == 1
    assert intervalli.count(("master_02_mare.mp4", 0.0, 6.0)) == 1
    assert intervalli.count(("master_02_mare.mp4", 6.0, 10.0)) == 1


def test_trim_invertito_rifiutato():
    reel = {
        "formato": "kora-reel/2",
        "progetto": {"titolo": "Trim"},
        "scene": [
            {"numero": 1, "durata_secondi": 4, "materiale": "a.mp4", "trim_in": 8, "trim_out": 3}
        ],
    }
    with pytest.raises(reel_spec.ReelSpecError) as errore:
        reel_spec.normalizza(reel)
    assert any("trim_out" in p for p in errore.value.problemi)


def test_intervallo_corto_avvisa_ma_non_blocca():
    reel = {
        "formato": "kora-reel/2",
        "progetto": {"titolo": "Intervallo corto"},
        "scene": [{"numero": 1, "durata_secondi": 6, "materiale": "a.mp4", "trim_in": 0, "trim_out": 2}],
    }
    normalizzato = reel_spec.normalizza(reel)
    assert any("ripetuto" in a for a in normalizzato["avvisi"])


# ---------------------------------------------------------------- testi temporizzati


def test_testi_multipli_con_tempi_relativi():
    reel = {
        "formato": "kora-reel/2",
        "progetto": {"titolo": "Testi", "voiceover_abilitato": False},
        "scene": [
            {
                "numero": 1,
                "durata_secondi": 10,
                "materiale": "a.mp4",
                "testi_schermo": [
                    {"testo": "Primo", "inizio": 0, "fine": 4},
                    {"testo": "Secondo", "inizio": 4, "fine": 10, "posizione": "bottom"},
                ],
            }
        ],
    }
    normalizzato = reel_spec.normalizza(reel)
    testi = normalizzato["scene"][0]["testi_schermo"]
    assert [t["testo"] for t in testi] == ["Primo", "Secondo"]
    assert testi[1]["posizione"] == "bottom"
    assert testi[1]["fine"] == 10.0


def test_testo_oltre_la_scena_rifiutato():
    reel = {
        "formato": "kora-reel/2",
        "progetto": {"titolo": "Testo lungo"},
        "scene": [
            {
                "numero": 1,
                "durata_secondi": 5,
                "materiale": "a.mp4",
                "testi_schermo": [{"testo": "Troppo", "inizio": 0, "fine": 9}],
            }
        ],
    }
    with pytest.raises(reel_spec.ReelSpecError) as errore:
        reel_spec.normalizza(reel)
    assert any("supera la durata" in p for p in errore.value.problemi)


def test_testo_con_fine_prima_dell_inizio_rifiutato():
    reel = {
        "formato": "kora-reel/2",
        "progetto": {"titolo": "Ordine"},
        "scene": [
            {
                "numero": 1,
                "durata_secondi": 6,
                "materiale": "a.mp4",
                "testi_schermo": [{"testo": "X", "inizio": 5, "fine": 2}],
            }
        ],
    }
    with pytest.raises(reel_spec.ReelSpecError):
        reel_spec.normalizza(reel)


# ---------------------------------------------------------------- movimenti «none»


def test_movimento_e_transizione_none():
    normalizzato = reel_spec.normalizza(_carica(TEASER_V2))
    assert normalizzato["scene"][0]["camera_motion"] == "none"
    assert normalizzato["scene"][0]["transition"] == "none"
    scene = reel_spec.costruisci_scene(normalizzato)
    assert scene[0].camera_motion == "none"
    assert scene[0].transition == "none"


# ---------------------------------------------------------------- retrocompatibilità


def test_file_v1_resta_importabile():
    normalizzato = reel_spec.normalizza(_carica(TEASER_V1))
    assert normalizzato["progetto"]["formato_origine"] == "kora-reel/1"
    assert len(normalizzato["scene"]) == 7
    assert any("kora-reel/1" in a for a in normalizzato["avvisi"])


def test_v1_senza_testi_schermo_diventa_testo_temporizzato():
    reel = _carica(TEASER_V1)
    reel["scene"][6]["titolo_schermo"] = "The Art of Being."
    normalizzato = reel_spec.normalizza(reel)
    testi = normalizzato["scene"][6]["testi_schermo"]
    assert testi and testi[0]["testo"] == "The Art of Being."
    assert testi[0]["fine"] == 4.0


# ---------------------------------------------------------------- import reale


@pytest.fixture()
def clip_finte(tmp_path):
    """Tre file veri (immagini della stessa forma delle clip): due 'master' e il logo.

    Nel test l'estensione dei materiali viene riportata a .png: qui non c'è FFmpeg
    per generare MP4 veri, e il Vault rifiuterebbe un .mp4 che non è un video.
    """
    cartella = tmp_path / "materiali_v2"
    cartella.mkdir()
    for nome, colore in (
        ("master_01_vela.png", (40, 80, 120)),
        ("master_02_mare.png", (20, 120, 160)),
        ("logo_kora.png", (250, 247, 242)),
    ):
        Image.new("RGB", (540, 960), colore).save(cartella / nome)
    return cartella


def test_import_v2_teaser_con_tre_materiali(client, clip_finte):
    reel = json.loads(json.dumps(_carica(TEASER_V2)).replace(".mp4", ".png"))
    res = client.post(
        "/api/reel/importa",
        json={"reel": reel, "cartella_materiali": str(clip_finte)},
    )
    assert res.status_code == 200, res.text
    dati = res.json()
    assert dati["protocollo"] == "kora-reel/2"
    assert dati["modalita_creativa"] == "TEASER"
    assert dati["scene"] == 5
    assert dati["durata_secondi"] == 23.0
    assert dati["voiceover_abilitato"] is False
    assert dati["media_importati"] == 3

    progetto = client.get(f"/api/projects/{dati['progetto']}").json()
    progetto = progetto.get("project", progetto)
    scene = progetto["storyboard"]
    # la stessa clip in due scene, con intervalli diversi e un solo file nel Vault
    assert scene[0]["selected_asset_id"] == scene[1]["selected_asset_id"]
    assert scene[0]["trim_out_sec"] == 3.0
    assert scene[1]["trim_in_sec"] == 3.0
    assert scene[3]["selected_asset_id"] == scene[2]["selected_asset_id"]
    assert scene[1]["screen_texts"][0]["testo"] == "Qualcosa sta cambiando."
    assert progetto["preferences"]["voiceover_abilitato"] is False
    assert progetto["preferences"]["protocollo"] == "kora-reel/2"


def test_import_v1_continua_a_funzionare(client):
    res = client.post("/api/reel/importa", json={"reel": _carica(TEASER_V1)})
    assert res.status_code == 200, res.text
    assert res.json()["protocollo"] == "kora-reel/1"


def test_note_render_dichiarate_nell_esito(client):
    """3.7.1 — intro/outro, audio clip e contrasto sono implementati: ora sono note, non limiti."""
    dati = client.post("/api/reel/importa", json={"reel": _carica(TEASER_V2)}).json()
    assert any("Testi a schermo" in a for a in dati["note"])
    assert any("Audio originale" in a for a in dati["note"])


def test_spec_endpoint_parla_v2(client):
    dati = client.get("/api/reel/spec").json()
    assert dati["formato"] == "kora-reel/2"
    assert "kora-reel/1" in dati["formati_accettati"]
    assert set(dati["modalita_creative"]) == {"NARRATIVE", "CINEMATIC", "TEASER", "VISUAL_ONLY", "CUSTOM"}
    assert "none" in dati["movimenti_ammessi"]
    assert "none" in dati["transizioni_ammesse"]


def test_movimento_none_non_anima_il_fotogramma():
    from kora_studio.agents.ai_media_lab import motion_expressions

    zoom, x, y = motion_expressions("none", 50)
    assert zoom == "1.0"
    assert "on/" not in zoom  # nessuna progressione temporale
    assert x == "iw/2-(iw/zoom/2)" and y == "ih/2-(ih/zoom/2)"


def test_due_scene_sulla_stessa_clip_non_condividono_la_cache():
    """La chiave di cache del montaggio deve tenere conto dell'intervallo scelto."""
    from kora_studio.agents.cinematic_editor import CinematicEditor

    scena = reel_spec.costruisci_scene(reel_spec.normalizza(_carica(TEASER_V2)))
    prima, seconda = scena[0], scena[1]
    # stessa clip, ma intervalli diversi: due file montati diversi
    assert prima.selected_asset_id == seconda.selected_asset_id is None  # nessun Vault nei test
    assert (prima.trim_in_sec, prima.trim_out_sec) == (0.0, 3.0)
    assert (seconda.trim_in_sec, seconda.trim_out_sec) == (3.0, 10.0)
    chiavi = {
        CinematicEditor._scene_cache_key(None, s, "sha_finta", 12.0) for s in (prima, seconda)
    }
    assert len(chiavi) == 2
