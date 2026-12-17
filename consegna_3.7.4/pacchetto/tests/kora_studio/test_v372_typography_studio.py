"""3.7.2 — KORA Typography Studio: pannello e render devono essere lo stesso motore.

I test coprono ciò che l'utente chiede esplicitamente: un solo motore
tipografico, limiti applicati, ereditarietà da più livelli visibile nel pannello,
anteprima disegnata dal motore del render, annullabilità delle modifiche.
"""

from __future__ import annotations

import base64
import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from kora_studio.agents import text_overlay, typography, typography_studio
from kora_studio.agents.director import KoraDirector
from kora_studio.api.app import create_app
from kora_studio.db.database import Database
from kora_studio.db.models import CreativeRequestPayload


def _director(isolated_env):
    db = Database(Path(isolated_env["db_path"]))
    director = KoraDirector(db=db)
    tmp = Path(isolated_env["tmp_path"])
    for index, nome in enumerate(["mare.png", "tavolo.png", "pergolato.png"]):
        percorso = tmp / nome
        Image.new("RGB", (1080, 1920), (30 + index * 40, 70, 90)).save(percorso)
        director.vault.ingest_file(
            percorso,
            origin="test",
            authenticity_status="autentico",
            usage_rights="proprietario_kora",
            category="Mare",
            tags=["mare"],
        )
    design = director.design_reel(
        CreativeRequestPayload(theme="La quiete del mare d'inverno", duration_sec=25)
    )
    progetto = director.create_project_from_design(design, theme="La quiete del mare d'inverno")
    return director, progetto["id"]


@pytest.fixture()
def env(isolated_env):
    director, project_id = _director(isolated_env)
    _, scene = director._project_scenes(project_id)
    for scena in scene:
        scena.screen_texts = [
            {
                "testo": f"Scena {scena.scene_number}",
                "inizio": 0.4,
                "fine": max(1.0, float(scena.duration_sec) - 0.4),
                "ruolo": "editoriale",
            }
        ]
    director._persist_scenes(project_id, scene, "Testi di prova")
    return {"director": director, "project_id": project_id, "env": isolated_env}


@pytest.fixture()
def client_factory(isolated_env):
    def crea():
        app = create_app(db_path=isolated_env["db_path"], auto_seed=True)
        return TestClient(app)

    return crea


# --------------------------------------------------------------------------- #
# Il pannello legge dal motore
# --------------------------------------------------------------------------- #
def test_stato_espone_ruoli_limiti_preset_e_testi(env):
    dati = typography_studio.stato(env["director"], env["project_id"])
    assert dati["ruoli"] == list(typography.RUOLI)
    assert "voiceover" not in dati["ruoli_disegnabili"]
    assert dati["limiti"]["dimensione"] == list(typography.LIMITI["dimensione"])
    assert dati["safe_area"]["alto"] >= 96
    assert dati["preset"], "i preset di fabbrica devono essere elencati"
    assert dati["scene"] and dati["scene"][0]["testi"], "le scene devono mostrare i loro testi"
    primo = dati["scene"][0]["testi"][0]
    assert primo["stile"]["dimensione"] > 0
    assert primo["provenienza"], "ogni valore deve dichiarare da quale livello arriva"


def test_salvataggio_globale_e_di_scena_con_ereditarieta_visibile(env):
    direttore, progetto = env["director"], env["project_id"]
    esito = typography_studio.salva(
        direttore, progetto, {"globale": {"dimensione": 54, "colore": "#F7F3EA", "famiglia": "brand_default"}}
    )
    assert esito["toccate"] == ["progetto"]
    esito = typography_studio.salva(
        direttore, progetto, {"scene": {"2": {"stile": {"dimensione": 88, "posizione": "top"}}}}
    )
    assert "scena 2" in esito["toccate"]

    stato = typography_studio.stato(direttore, progetto)
    scena2 = next(s for s in stato["scene"] if s["scene_number"] == 2)
    scena3 = next(s for s in stato["scene"] if s["scene_number"] == 3)
    assert scena2["testi"][0]["stile"]["dimensione"] == 88
    assert scena2["testi"][0]["stile"]["colore"] == "#F7F3EA", "il colore arriva dal livello progetto"
    assert scena3["testi"][0]["stile"]["dimensione"] == 54, "la scena 3 eredita il livello progetto"


def test_i_limiti_si_applicano_alla_scrittura(env):
    direttore, progetto = env["director"], env["project_id"]
    typography_studio.salva(
        direttore,
        progetto,
        {"globale": {"dimensione": 900, "spaziatura": -300, "opacita": 5, "interlinea": 0.1}},
    )
    stile = typography_studio.stato(direttore, progetto)["scene"][0]["testi"][0]["stile"]
    assert stile["dimensione"] == typography.LIMITI["dimensione"][1]
    assert stile["spaziatura"] == typography.LIMITI["spaziatura"][0]
    assert stile["opacita"] == typography.LIMITI["opacita"][1]
    assert stile["interlinea"] == typography.LIMITI["interlinea"][0]


def test_annulla_riporta_l_impianto_precedente(env):
    direttore, progetto = env["director"], env["project_id"]
    typography_studio.salva(direttore, progetto, {"globale": {"dimensione": 40}})
    typography_studio.salva(direttore, progetto, {"globale": {"dimensione": 120}})
    assert typography_studio.stato(direttore, progetto)["globale"]["dimensione"] == 120
    typography_studio.annulla(direttore, progetto)
    assert typography_studio.stato(direttore, progetto)["globale"]["dimensione"] == 40


def test_applica_a_tutte_vale_anche_dove_esiste_un_override(env):
    """«Applica a tutte» deve agire sulle scene con override, non solo su quelle vuote."""
    direttore, progetto = env["director"], env["project_id"]
    typography_studio.salva(direttore, progetto, {"scene": {"2": {"stile": {"dimensione": 130}}}})
    esito = typography_studio.applica(
        direttore, progetto, {"modo": "progetto", "stile": {"dimensione": 70, "famiglia": "playfair"}}
    )
    assert esito["ok"]
    assert "2" in esito["scene_ripulite"]
    assert all(s["testi"][0]["stile"]["famiglia"] == "playfair" for s in esito["scene"])
    assert all(s["testi"][0]["stile"]["dimensione"] == 70 for s in esito["scene"])
    assert esito["globale"]["famiglia"] == "playfair"


def test_ripristina_toglie_solo_l_override_della_scena(env):
    direttore, progetto = env["director"], env["project_id"]
    typography_studio.salva(direttore, progetto, {"globale": {"dimensione": 50}})
    typography_studio.salva(direttore, progetto, {"scene": {"2": {"stile": {"dimensione": 120}}}})
    dopo = typography_studio.ripristina(direttore, progetto, {"scena": 2})
    assert dopo["ok"]
    scena2 = next(s for s in dopo["scene"] if s["scene_number"] == 2)
    assert scena2["testi"][0]["stile"]["dimensione"] == 50, "torna al livello progetto"


def test_il_pannello_non_accetta_un_livello_vuoto(env):
    with pytest.raises(ValueError):
        typography_studio.salva(env["director"], env["project_id"], {"motivo": "niente"})


def test_eliminare_un_testo_inesistente_e_un_errore_404(env):
    with pytest.raises(KeyError):
        typography_studio.aggiorna_testi(
            env["director"], env["project_id"], {"scena": 1, "azione": "elimina", "indice": 9}
        )


def test_aggiunta_modifica_ed_eliminazione_testi(env):
    direttore, progetto = env["director"], env["project_id"]
    aggiunto = typography_studio.aggiorna_testi(
        direttore,
        progetto,
        {"scena": 1, "azione": "aggiungi", "testo": "Aggiunto a mano", "inizio": 1.0, "fine": 2.0},
    )
    assert len(aggiunto["testi"]) == 2
    modificato = typography_studio.aggiorna_testi(
        direttore,
        progetto,
        {"scena": 1, "azione": "modifica", "indice": 1, "testo": "Corretto", "fine": 3.5},
    )
    assert modificato["testi"][1]["testo"] == "Corretto"
    assert modificato["testi"][1]["fine"] == 3.5
    rimosso = typography_studio.aggiorna_testi(
        direttore, progetto, {"scena": 1, "azione": "elimina", "indice": 1}
    )
    assert len(rimosso["testi"]) == 1


# --------------------------------------------------------------------------- #
# Anteprima: stesso motore del render
# --------------------------------------------------------------------------- #
def test_anteprima_disegna_il_testo_sul_materiale_e_dichiara_il_contrasto(env):
    esito = typography_studio.anteprima(
        env["director"], env["project_id"], {"scena": 1, "secondo": 0.5}
    )
    assert esito["ok"], esito.get("motivo")
    assert esito["immagine"].startswith("data:image/jpeg;base64,")
    immagine = Image.open(io.BytesIO(base64.b64decode(esito["immagine"].split(",", 1)[1])))
    assert immagine.size == (typography_studio.LARGHEZZA // 2, typography_studio.ALTEZZA // 2)
    contrasto = esito["contrasto"]
    assert contrasto["strategia"], "l'anteprima deve dire quale strategia usa"
    assert "garantito" in contrasto
    assert esito["safe_area"]["ok"] is True, esito["safe_area"].get("violazioni")
    # il velo può coprire tutta la larghezza: è un effetto, non un testo fuori margine
    assert "safe_area_disegnato" in esito
    assert esito["provenienza"], "l'anteprima deve dire da dove viene lo stile"


def test_anteprima_usa_la_stessa_impaginazione_del_render(env):
    """Se l'anteprima e il render divergessero, due motori tipografici tornerebbero."""
    direttore, progetto = env["director"], env["project_id"]
    typography_studio.salva(
        direttore,
        progetto,
        {"globale": {"dimensione": 64, "larghezza_massima": 0.8, "interlinea": 1.35}},
    )
    esito = typography_studio.anteprima(direttore, progetto, {"scena": 1, "secondo": 0.5})
    _, scene = direttore._project_scenes(progetto)
    impianto = typography.leggi_impianto(direttore.get_project(progetto)["preferences"])
    risolto = typography.risolvi(impianto, scena=1, indice=0, testo=scene[0].screen_texts[0])
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as cartella:
        originale = text_overlay.disegna_png(
            scene[0].screen_texts[0],
            Path(cartella) / "r.png",
            larghezza=typography_studio.LARGHEZZA,
            altezza=typography_studio.ALTEZZA,
            stile=esito["stile"],
        )
        riquadro_render = text_overlay.riquadro_png(
            originale, typography_studio.LARGHEZZA, typography_studio.ALTEZZA
        )
        maschera = text_overlay.disegna_png(
            scene[0].screen_texts[0],
            Path(cartella) / "m.png",
            larghezza=typography_studio.LARGHEZZA,
            altezza=typography_studio.ALTEZZA,
            stile=esito["stile"],
            maschera=True,
        )
        riquadro_maschera = text_overlay.riquadro_png(
            maschera, typography_studio.LARGHEZZA, typography_studio.ALTEZZA
        )
    assert riquadro_render == esito["box_disegnato"], "il disegno del pannello e quello del render devono coincidere"
    assert riquadro_maschera == esito["box"], "la sagoma misurata deve essere la stessa del render"
    assert risolto["disegnabile"] is True


# --------------------------------------------------------------------------- #
# API
# --------------------------------------------------------------------------- #
def test_endpoint_tipografia_stato_e_salvataggio(env, client_factory):
    client = client_factory()
    progetto = env["project_id"]
    r = client.get(f"/api/tipografia/{progetto}")
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["ok"] and corpo["ruoli"] and corpo["limiti"]

    r = client.put(
        f"/api/tipografia/{progetto}",
        json={"globale": {"dimensione": 61}, "motivo": "test"},
    )
    assert r.status_code == 200
    assert r.json()["globale"]["dimensione"] == 61

    r = client.post(f"/api/tipografia/{progetto}/annulla")
    assert r.status_code == 200
    assert r.json()["globale"].get("dimensione") != 61

    r = client.get("/api/tipografia/progetto_inesistente")
    assert r.status_code == 404


def test_endpoint_preset_anteprima_applica_e_testi(env, client_factory):
    client = client_factory()
    progetto = env["project_id"]

    r = client.get("/api/tipografia/preset")
    assert r.status_code == 200
    nomi = [p["nome"] for p in r.json()["preset"]]
    assert "Editoriale KORA" in nomi

    r = client.post("/api/tipografia/preset", json={"nome": "Prova 3.7.2", "stile": {"dimensione": 72}})
    assert r.status_code == 200
    r = client.delete("/api/tipografia/preset/Prova 3.7.2")
    assert r.status_code == 200

    r = client.post(f"/api/tipografia/{progetto}/anteprima", json={"scena": 1, "secondo": 0.5})
    assert r.status_code == 200
    assert r.json()["immagine"].startswith("data:image/jpeg;base64,")

    r = client.post(
        f"/api/tipografia/{progetto}/applica",
        json={"modo": "progetto", "stile": {"dimensione": 58}},
    )
    assert r.status_code == 200 and r.json()["ok"]

    r = client.post(
        f"/api/tipografia/{progetto}/testi",
        json={"scena": 1, "azione": "modifica", "indice": 0, "testo": "Dal pannello"},
    )
    assert r.status_code == 200
    assert r.json()["testi"][0]["testo"] == "Dal pannello"

    r = client.get(f"/api/tipografia/{progetto}/esporta")
    assert r.status_code == 200
    esportato = r.json()
    r = client.post(f"/api/tipografia/{progetto}/importa", json={"impianto": esportato["impianto"]})
    assert r.status_code == 200 and r.json()["ok"]


def test_la_scena_espone_i_testi_e_li_accetta_dal_pannello_scene(env):
    direttore, progetto = env["director"], env["project_id"]
    dati = direttore.scene_editor.list_scenes(progetto)
    assert dati["scenes"][0]["screen_texts"], "l'editor deve mostrare i testi a schermo"
    esito = direttore.scene_editor.update_scene(
        progetto,
        1,
        {
            "screen_texts": [
                {"testo": "Nuovo", "inizio": 0.2, "fine": 2.4, "stile": {"dimensione": 5000}}
            ]
        },
    )
    assert esito["ok"]
    testo = esito["scenes"][0]["screen_texts"][0]
    assert testo["stile"]["dimensione"] == typography.LIMITI["dimensione"][1]
    assert testo["ruolo"] == "editoriale"
