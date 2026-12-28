"""3.6.22 — riconoscimento automatico dei materiali (blocco `materiali`, v2)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from kora_studio import materiali_import as mi
from kora_studio import prefs
from kora_studio import reel_spec
from kora_studio.agents.director import KoraDirector
from kora_studio.api.app import create_app
from kora_studio.db.database import Database
RADICE_TEST = Path(__file__).resolve().parents[2]

FOTO = (RADICE_TEST / "docs" / "KORA_Teaser_01_Il_Vento_v2_FOTO.json")


@pytest.fixture()
def reel() -> dict:
    return json.loads(FOTO.read_text(encoding="utf-8"))


@pytest.fixture()
def director(isolated_env) -> KoraDirector:
    return KoraDirector(db=Database(Path(isolated_env["db_path"])))


@pytest.fixture()
def client(isolated_env, director):
    return TestClient(create_app(db_path=isolated_env["db_path"], auto_seed=False))


def _foto(percorso: Path, colore=None) -> Path:
    """Un'immagine vera. Il colore deriva dal nome: file diversi restano distinti
    anche per il Media Vault, che deduplica per contenuto (sha256)."""
    percorso.parent.mkdir(parents=True, exist_ok=True)
    if colore is None:
        seme = sum(percorso.name.encode("utf-8"))
        colore = (seme % 256, (seme * 7) % 256, (seme * 13) % 256)
    Image.new("RGB", (640, 960), colore).save(percorso)
    return percorso


def _finto_video(percorso: Path) -> Path:
    """Un file con il nome giusto: il risolutore guarda i nomi, non il contenuto."""
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_bytes(b"\x00\x00\x00\x18ftypmp42 kora test")
    return percorso


# --------------------------------------------------------------------------- #
# 1 · percorsi
# --------------------------------------------------------------------------- #


def test_tilde_diventa_la_home_reale():
    casa = Path(mi.espandi_percorso("~"))
    assert casa == Path.home().resolve()
    assert str(casa).startswith("/")
    assert mi.espandi_percorso("~/Desktop/vela") == Path.home().resolve() / "Desktop" / "vela"


def test_percorso_relativo_risolto_rispetto_al_file_json(tmp_path):
    base = tmp_path / "01_TEASER_IL_VENTO"
    base.mkdir()
    assert mi.espandi_percorso("./materiali", base) == (base / "materiali").resolve()


def test_slug_toglie_accenti_maiuscole_spazi_underscore():
    assert mi.slug("VELA 6.jpeg") == mi.slug("vela_6.jpeg") == mi.slug("Véla-6.jpeg")


# --------------------------------------------------------------------------- #
# 2 · ricerca e associazione
# --------------------------------------------------------------------------- #


def test_nomi_con_spazi_accenti_e_sottocartelle(tmp_path):
    cartella = tmp_path / "materiali"
    _foto(cartella / "VELA 6.jpeg")
    _foto(cartella / "sotto" / "vela_10.jpeg")
    _foto(cartella / "logo_kora.png")

    esito = mi.risolvi_materiali(
        [("VELA 6.jpeg", [1]), ("VELA 10.jpeg", [2]), ("logo_kora.png", [3])],
        [cartella],
    )
    stati = {m.nome: m.stato for m in esito["materiali"]}
    assert stati == {"VELA 6.jpeg": "trovato", "VELA 10.jpeg": "trovato", "logo_kora.png": "trovato"}
    assert esito["duplicati"] == []


def test_stesso_file_usato_in_piu_scene(tmp_path):
    cartella = tmp_path / "materiali"
    _finto_video(cartella / "master_01_vela.mp4")
    esito = mi.risolvi_materiali([("master_01_vela.mp4", [1, 2, 5])], [cartella])
    assert len(esito["materiali"]) == 1
    assert esito["materiali"][0].scene == [1, 2, 5]
    assert esito["materiali"][0].percorso == cartella / "master_01_vela.mp4"


def test_ordine_delle_cartelle_vince_la_prima(tmp_path):
    prima = tmp_path / "prima"
    seconda = tmp_path / "seconda"
    _foto(prima / "VELA 6.jpeg", (1, 2, 3))
    _foto(seconda / "VELA 6.jpeg", (4, 5, 6))

    esito = mi.risolvi_materiali([("VELA 6.jpeg", [1])], [prima, seconda])
    voce = esito["materiali"][0]
    assert voce.percorso == prima / "VELA 6.jpeg"
    assert voce.origine == str(prima)
    # la copia nell'altra cartella non si perde: viene elencata come duplicato
    assert [d["nome"] for d in esito["duplicati"]] == ["VELA 6.jpeg"]
    assert len(esito["duplicati"][0]["percorsi"]) == 2


def test_il_nome_esatto_vince_sulla_variante(tmp_path):
    cartella = tmp_path / "materiali"
    _foto(cartella / "VELA 6.jpeg")
    _foto(cartella / "VELA_6.jpeg")

    esito = mi.risolvi_materiali([("VELA 6.jpeg", [4])], [cartella])
    voce = esito["materiali"][0]
    assert voce.stato == "trovato"
    assert voce.corrispondenza == "esatto"
    assert voce.percorso == cartella / "VELA 6.jpeg"


def test_due_file_ugualmente_plausibili_sono_ambigui(tmp_path):
    cartella = tmp_path / "materiali"
    _foto(cartella / "VELA 6.jpeg")
    _foto(cartella / "VELA_6.jpeg")

    esito = mi.risolvi_materiali([("VELA-6.jpeg", [4])], [cartella])
    voce = esito["materiali"][0]
    assert voce.stato == "ambiguo"
    assert voce.percorso is None
    assert len(voce.candidati) == 2
    # nessuna scelta arbitraria: è il nome a restare senza associazione
    assert len({c for c in voce.candidati}) == 2


def test_materiale_mancante(tmp_path):
    cartella = tmp_path / "materiali"
    cartella.mkdir()
    esito = mi.risolvi_materiali([("VELA 6.jpeg", [1])], [cartella])
    assert esito["materiali"][0].stato == "mancante"


def test_ricerca_non_ricorsiva_non_entra_nelle_sottocartelle(tmp_path):
    cartella = tmp_path / "materiali"
    _foto(cartella / "sotto" / "VELA 6.jpeg")

    piano = mi.risolvi_materiali([("VELA 6.jpeg", [1])], [cartella], ricorsiva=False)
    assert piano["materiali"][0].stato == "mancante"
    profondo = mi.risolvi_materiali([("VELA 6.jpeg", [1])], [cartella], ricorsiva=True)
    assert profondo["materiali"][0].stato == "trovato"


def test_cartella_inesistente_viene_ignorata(tmp_path):
    esito = mi.risolvi_materiali([("VELA 6.jpeg", [1])], [tmp_path / "non_esiste"])
    assert esito["materiali"][0].stato == "mancante"
    assert esito["cartelle_consultate"] == []


def test_media_vault_usato_solo_se_il_nome_e_univoco(tmp_path):
    assets = [
        {"id": "ast_1", "filename": "VELA_6.jpeg", "original_path": "/x/VELA 6.jpeg"},
        {"id": "ast_2", "filename": "mare.mp4", "original_path": "/x/mare.mp4"},
    ]
    esito = mi.risolvi_materiali(
        [("VELA 6.jpeg", [1]), ("MASTER.mp4", [2])], [], vault_assets=assets
    )
    trovato, mancante = esito["materiali"]
    assert trovato.stato == "trovato" and trovato.asset_id == "ast_1"
    assert trovato.origine == "media_vault"
    assert mancante.stato == "mancante"


# --------------------------------------------------------------------------- #
# 3 · protocollo: il blocco `materiali`
# --------------------------------------------------------------------------- #


def test_blocco_materiali_letto_e_normalizzato(reel):
    normalizzato = reel_spec.normalizza(reel)
    blocco = normalizzato["materiali"]
    assert blocco["cartella"].startswith("~/Desktop/KORA_CAMPAGNA_VELA_2026")
    assert blocco["ricerca_automatica"] is True
    assert blocco["ricerca_ricorsiva"] is True
    assert blocco["associazione_automatica"] is True


def test_blocco_materiali_assente_resta_compatibile():
    vecchio = json.loads((RADICE_TEST / "docs" / "esempio_reel_scuola_vela.json").read_text(encoding="utf-8"))
    assert "materiali" not in vecchio
    normalizzato = reel_spec.normalizza(vecchio)
    assert normalizzato["materiali"]["cartella"] == ""
    assert normalizzato["materiali"]["ricerca_automatica"] is True


def test_blocco_materiali_non_valido_e_un_problema_bloccante(reel):
    reel["materiali"] = "non un oggetto, non una stringa di percorso"
    reel["materiali"] = {"cartella": 42, "ricerca_ricorsiva": "forse"}
    with pytest.raises(reel_spec.ReelSpecError) as errore:
        reel_spec.normalizza(reel)
    assert any("ricerca_ricorsiva" in p for p in errore.value.problemi)


def test_chiavi_sconosciute_nascondono_un_avviso_non_un_errore(reel):
    reel["materiali"]["cartella_preferita"] = "/tmp"
    normalizzato = reel_spec.normalizza(reel)
    assert any("chiavi ignorate" in a for a in normalizzato["avvisi"])


def test_spec_espone_il_blocco_materiali(client):
    dati = client.get("/api/reel/spec").json()
    blocco = dati["materiali_blocco"]
    assert blocco["campo"] == "materiali"
    assert blocco["facoltativo"] is True
    assert set(blocco["chiavi"]) == {
        "cartella",
        "ricerca_automatica",
        "ricerca_ricorsiva",
        "associazione_automatica",
    }
    assert blocco["ordine_di_ricerca"][0].startswith("materiali.cartella")


# --------------------------------------------------------------------------- #
# 4 · caso di collaudo: 5 materiali, 7 scene, 23 s
# --------------------------------------------------------------------------- #


@pytest.fixture()
def cartella_collaudo(tmp_path) -> Path:
    """La cartella del Mac, ricostruita: 5 materiali richiesti + 2 foto estranee."""
    cartella = tmp_path / "KORA_CAMPAGNA_VELA_2026" / "01_TEASER_IL_VENTO" / "materiali"
    _finto_video(cartella / "master_01_vela.mp4")
    _finto_video(cartella / "master_02_mare.mp4")
    # In questa sandbox non esiste FFmpeg: un .mp4 finto non supererebbe il Vault.
    # Per i test delle API gli stessi nomi esistono anche come .jpeg leggibili.
    _foto(cartella / "master_01_vela.jpeg")
    _foto(cartella / "master_02_mare.jpeg")
    _foto(cartella / "VELA 6.jpeg")
    _foto(cartella / "VELA 10.jpeg")
    _foto(cartella / "logo_kora.png")
    # foto presenti nella cartella ma non citate dal Reel
    _foto(cartella / "VELA 7.jpeg")
    _foto(cartella / "VELA 8.jpeg")
    return cartella


def test_report_del_collaudo_trova_tutto_e_niente_di_piu(reel, cartella_collaudo, director):
    normalizzato = reel_spec.normalizza(reel)
    from kora_studio.api.app import _cerca_materiali, _scene_per_materiale

    richiesti = _scene_per_materiale(normalizzato)
    esito = mi.risolvi_materiali(richiesti, [cartella_collaudo], vault_assets=[])
    riepilogo = mi.report(
        materiali=esito["materiali"],
        scene_totali=len(normalizzato["scene"]),
        durata_secondi=normalizzato["progetto"]["durata_secondi"],
        cartelle=[cartella_collaudo],
        cartella_usata=cartella_collaudo,
        duplicati=esito["duplicati"],
    )
    assert riepilogo["richiesti"] == 5
    assert riepilogo["individuati"] == 5
    assert riepilogo["mancanti"] == []
    assert riepilogo["ambigui"] == []
    assert riepilogo["scene_totali"] == 7
    assert riepilogo["scene_associabili"] == 7
    assert riepilogo["durata_secondi"] == 23.0
    nomi = {m["nome"] for m in riepilogo["materiali"]}
    assert nomi == {
        "master_01_vela.mp4",
        "master_02_mare.mp4",
        "VELA 6.jpeg",
        "VELA 10.jpeg",
        "logo_kora.png",
    }
    # le foto estranee restano fuori
    assert "VELA 7.jpeg" not in nomi and "VELA 8.jpeg" not in nomi
    assert all(m["stato"] == "trovato" for m in riepilogo["materiali"])
    assert len({m["percorso"] for m in riepilogo["materiali"]}) == 5


def test_endpoint_verifica_non_crea_progetti(client, reel, cartella_collaudo):
    reel = json.loads(json.dumps(reel).replace(".mp4", ".jpeg"))
    reel["materiali"]["cartella"] = str(cartella_collaudo)
    res = client.post("/api/reel/materiali/verifica", json={"reel": reel})
    assert res.status_code == 200, res.text
    dati = res.json()
    assert dati["report"]["richiesti"] == 5
    assert dati["report"]["individuati"] == 5
    assert dati["report"]["durata_secondi"] == 23.0
    assert dati["report"]["cartella_usata"] == str(cartella_collaudo)
    assert client.get("/api/projects").json() == []


def test_importazione_associa_tutte_le_scene(client, director, reel, cartella_collaudo):
    reel = json.loads(json.dumps(reel).replace(".mp4", ".jpeg"))
    reel["materiali"]["cartella"] = str(cartella_collaudo)
    res = client.post("/api/reel/importa", json={"reel": reel})
    assert res.status_code == 200, res.text
    dati = res.json()
    assert dati["report"]["individuati"] == 5
    assert dati["report"]["scene_associabili"] == 7
    assert dati["media_mancanti"] == []

    progetto = client.get(f"/api/projects/{dati['progetto']}").json()
    progetto = progetto.get("project", progetto)
    scene = progetto["storyboard"]
    assert len(scene) == 7
    assert all(s["selected_asset_id"] for s in scene)
    # riuso non distruttivo: due scene sulla stessa clip condividono l'asset
    assert scene[0]["selected_asset_id"] == scene[1]["selected_asset_id"]
    assert scene[2]["selected_asset_id"] == scene[5]["selected_asset_id"]
    # e ogni materiale diverso ha il suo asset: niente associazioni incrociate
    assert len({s["selected_asset_id"] for s in scene}) == 5


def test_percorso_relativo_al_file_json(client, reel, cartella_collaudo, tmp_path):
    reel = json.loads(json.dumps(reel).replace(".mp4", ".jpeg"))
    reel["materiali"]["cartella"] = "./materiali"
    finto_json = cartella_collaudo.parent / "KORA_Teaser_01_Il_Vento_v2_FOTO.json"
    res = client.post(
        "/api/reel/materiali/verifica",
        json={"reel": reel, "percorso_json": str(finto_json)},
    )
    assert res.status_code == 200, res.text
    assert res.json()["report"]["individuati"] == 5


def test_materiali_mancanti_elencati_e_progetto_creato(client, reel, tmp_path):
    reel["materiali"]["cartella"] = str(tmp_path / "vuota")
    (tmp_path / "vuota").mkdir()
    res = client.post("/api/reel/importa", json={"reel": reel})
    assert res.status_code == 200, res.text
    dati = res.json()
    assert dati["media_importati"] == 0
    assert set(dati["media_mancanti"]) == {
        "master_01_vela.mp4",
        "master_02_mare.mp4",
        "VELA 6.jpeg",
        "VELA 10.jpeg",
        "logo_kora.png",
    }


def test_ambiguita_riportata_e_scena_lasciata_vuota(client, reel, tmp_path):
    cartella = tmp_path / "materiali"
    _foto(cartella / "VELA 6.jpeg")
    _foto(cartella / "VELA_6.jpeg")
    reel = json.loads(json.dumps(reel).replace(".mp4", ".jpeg"))
    reel["scene"][3]["materiale"] = "VELA-6.jpeg"
    reel["materiali"]["cartella"] = str(cartella)
    res = client.post("/api/reel/importa", json={"reel": reel})
    assert res.status_code == 200, res.text
    dati = res.json()
    assert [a["nome"] for a in dati["report"]["ambigui"]] == ["VELA-6.jpeg"]

    progetto = client.get(f"/api/projects/{dati['progetto']}").json()
    progetto = progetto.get("project", progetto)
    quarta = next(s for s in progetto["storyboard"] if s["scene_number"] == 4)
    assert quarta["selected_asset_id"] is None


def test_associazione_automatica_spenta_lascia_le_scene_da_abbinare(
    client, reel, cartella_collaudo
):
    reel = json.loads(json.dumps(reel).replace(".mp4", ".jpeg"))
    reel["materiali"]["cartella"] = str(cartella_collaudo)
    reel["materiali"]["associazione_automatica"] = False
    res = client.post("/api/reel/importa", json={"reel": reel})
    assert res.status_code == 200, res.text
    dati = res.json()
    assert dati["media_importati"] == 5
    progetto = client.get(f"/api/projects/{dati['progetto']}").json()
    progetto = progetto.get("project", progetto)
    assert all(s["selected_asset_id"] is None for s in progetto["storyboard"])
    assert any("associazione_automatica spenta" in a for a in dati["avvisi"])


# --------------------------------------------------------------------------- #
# 5 · ricollega, cartelle, impostazioni
# --------------------------------------------------------------------------- #


def test_ricollega_materiali_mancanti(client, reel, tmp_path, cartella_collaudo):
    reel = json.loads(json.dumps(reel).replace(".mp4", ".jpeg"))
    reel["materiali"]["cartella"] = str(tmp_path / "ancora_vuota")
    (tmp_path / "ancora_vuota").mkdir()
    creato = client.post("/api/reel/importa", json={"reel": reel}).json()
    pid = creato["progetto"]
    assert creato["media_importati"] == 0

    res = client.post(
        f"/api/projects/{pid}/materiali/ricollega",
        json={"cartella_materiali": str(cartella_collaudo)},
    )
    assert res.status_code == 200, res.text
    dati = res.json()
    assert dati["scene_collegate"] == 7
    assert dati["report"]["individuati"] == 5

    progetto = client.get(f"/api/projects/{pid}").json()
    progetto = progetto.get("project", progetto)
    assert all(s["selected_asset_id"] for s in progetto["storyboard"])


def test_ricollega_su_progetto_senza_materiali_dichiarati(client, reel):
    creato = client.post("/api/reel/importa", json={"reel": reel}).json()
    res = client.post(f"/api/projects/{creato['progetto']}/materiali/ricollega", json={})
    # il collaudo dichiara i materiali → il ricollega è possibile, ma senza cartella non trova nulla
    assert res.status_code == 200
    assert res.json()["scene_collegate"] == 0


def test_sfoglia_cartelle_elenca_le_sottocartelle(client, tmp_path):
    casa = tmp_path / "casa"
    (casa / "01_TEASER_IL_VENTO" / "materiali").mkdir(parents=True)
    (casa / "02_REEL_MARE").mkdir()
    (casa / "nascosta" / ".cache").mkdir(parents=True)
    (casa / "note.json").write_text("{}", encoding="utf-8")

    res = client.get("/api/fs/cartelle", params={"percorso": str(casa)})
    assert res.status_code == 200, res.text
    dati = res.json()
    nomi = {c["nome"] for c in dati["cartelle"]}
    assert nomi == {"01_TEASER_IL_VENTO", "02_REEL_MARE", "nascosta"}
    assert str(casa / "note.json") in dati["json"]
    assert dati["genitore"] == str(casa.parent)


def test_sfoglia_cartelle_rifiuta_percorsi_inesistenti(client, tmp_path):
    res = client.get("/api/fs/cartelle", params={"percorso": str(tmp_path / "boh")})
    assert res.status_code == 400


def test_cartella_di_lavoro_salvata_e_letta(client, tmp_path):
    lavoro = tmp_path / "KORA_CAMPAGNA_VELA_2026"
    lavoro.mkdir()
    res = client.put("/api/impostazioni/importazione", json={"cartella_lavoro": str(lavoro)})
    assert res.status_code == 200, res.text
    assert res.json()["cartella_lavoro"] == str(lavoro.resolve())
    assert client.get("/api/impostazioni/importazione").json()["cartella_lavoro"] == str(
        lavoro.resolve()
    )


def test_cartella_di_lavoro_inesistente_rifiutata(client, tmp_path):
    res = client.put(
        "/api/impostazioni/importazione", json={"cartella_lavoro": str(tmp_path / "non_esiste")}
    )
    assert res.status_code == 400
    assert "non accessibile" in res.json()["detail"]


def test_cartella_di_lavoro_usata_come_ripiego(client, reel, tmp_path):
    lavoro = tmp_path / "lavoro"
    _foto(lavoro / "VELA 6.jpeg")
    _foto(lavoro / "VELA 10.jpeg")
    _foto(lavoro / "logo_kora.png")
    _finto_video(lavoro / "master_01_vela.mp4")
    _finto_video(lavoro / "master_02_mare.mp4")
    client.put("/api/impostazioni/importazione", json={"cartella_lavoro": str(lavoro)})
    reel["materiali"]["cartella"] = str(tmp_path / "inesistente")
    res = client.post("/api/reel/materiali/verifica", json={"reel": reel})
    assert res.status_code == 200, res.text
    dati = res.json()
    assert dati["report"]["individuati"] == 5
    assert dati["report"]["cartella_usata"] == str(lavoro.resolve())


def test_retrocompatibilita_file_v1_senza_blocco_materiali(client):
    vecchio = json.loads((RADICE_TEST / "docs" / "esempio_reel_scuola_vela.json").read_text(encoding="utf-8"))
    res = client.post("/api/reel/importa", json={"reel": vecchio})
    assert res.status_code == 200, res.text
    dati = res.json()
    assert dati["protocollo"] == "kora-reel/1"
    assert dati["scene"] == 7
    assert dati["report"]["richiesti"] == 7  # sette nomi distinti nel file di esempio
