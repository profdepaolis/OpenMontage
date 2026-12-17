"""3.7.2 (revisione audit) — Contrasto: modalità automatica **e** manuale con HEX personalizzato.

La 3.7.2 sapeva scegliere il colore solo fra i due valori di marca (avorio /
blu KORA): l'audit indipendente l'ha segnalato come non conformità al mandato,
che chiede anche un colore HEX scelto dall'utente. Questi test verificano che:

* il pannello esponga modalità e limiti (nessuna seconda serie di costanti);
* un HEX manuale valido sia **persistente** e arrivi al render vero;
* un HEX non valido non diventi un colore inventato: si torna all'automatico;
* il colore manuale non scavalchi la misura: se è sotto soglia, lo si dichiara;
* l'anteprima e il render usino la stessa richiesta di contrasto.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from kora_studio.agents import text_contrast, text_overlay, typography, typography_studio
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
        CreativeRequestPayload(theme="Il vento sul mare d'inverno", duration_sec=20)
    )
    progetto = director.create_project_from_design(design, theme="Il vento sul mare d'inverno")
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


# --------------------------------------------------------------- normalizzatore
def test_hex_accettati_e_normalizzati():
    assert typography.normalizza_hex("#ABC") == "#AABBCC"
    assert typography.normalizza_hex("#224c66") == "#224C66"
    assert typography.normalizza_hex("224C66") is None, "senza # non è un colore"
    assert typography.normalizza_hex("#GGGGGG") is None
    assert typography.normalizza_hex("#12345") is None
    assert typography.normalizza_hex(None) is None


def test_manuale_senza_colore_valido_torna_automatico():
    esito = typography.normalizza_contrasto({"automatico": False, "colore": "blu"})
    assert esito["automatico"] is True
    assert esito["colore"] is None


def test_la_soglia_dichiarata_resta_nei_limiti_wcag():
    assert typography.normalizza_contrasto({"rapporto_minimo": 0.1})["rapporto_minimo"] == 1.0
    assert typography.normalizza_contrasto({"rapporto_minimo": 99})["rapporto_minimo"] == 21.0


# ---------------------------------------------------------------------- pannello
def test_lo_stato_espone_modalita_limiti_e_palette(env):
    dati = typography_studio.stato(env["director"], env["project_id"])
    assert dati["contrasto"]["automatico"] is True
    assert dati["contrasto"]["colore"] is None
    assert dati["contrasto_limiti"]["modalita"] == ["automatico", "manuale"]
    assert dati["contrasto_limiti"]["rapporto_minimo"] == [1.0, 21.0]
    assert [voce["hex"] for voce in dati["palette_manuale"]][:2] == ["#F7F3EA", "#224C66"]


def test_il_colore_manuale_si_salva_ed_resta(env):
    direttore, progetto = env["director"], env["project_id"]
    esito = typography_studio.salva(
        direttore, progetto, {"contrasto": {"automatico": False, "colore": "#9A8052"}}
    )
    assert "progetto" in esito["toccate"]
    stato = typography_studio.stato(direttore, progetto)
    assert stato["contrasto"] == {
        "automatico": False,
        "colore": "#9A8052",
        "rapporto_minimo": 4.5,
        "consenti_riposizionamento": True,
        # 3.7.4.2 — l'interruttore delle correzioni automatiche parte spento
        "correzioni_automatiche": False,
    }
    # persistente davvero: rileggo dal database, non dalla memoria del pannello
    progetto_db = direttore.get_project(progetto)
    impianto = typography.leggi_impianto(progetto_db.get("preferences") or {})
    assert (impianto["globale"]["contrasto"] or {})["colore"] == "#9A8052"


def test_il_contrasto_manuale_vale_per_ogni_testo_del_progetto(env):
    direttore, progetto = env["director"], env["project_id"]
    typography_studio.salva(
        direttore, progetto, {"contrasto": {"automatico": False, "colore": "#FFFFFF"}}
    )
    impianto = typography.leggi_impianto(direttore.get_project(progetto).get("preferences") or {})
    risolto = typography.risolvi(impianto, scena=1, indice=0, testo={"testo": "Ciao"})
    assert risolto["stile"]["contrasto"]["colore"] == "#FFFFFF"
    assert risolto["stile"]["contrasto"]["automatico"] is False


# ----------------------------------------------------------- anteprima e render
def test_l_anteprima_usa_il_colore_manuale_scelto(env):
    direttore, progetto = env["director"], env["project_id"]
    typography_studio.salva(
        direttore, progetto, {"contrasto": {"automatico": False, "colore": "#9A8052"}}
    )
    esito = typography_studio.anteprima(direttore, progetto, {"scena": 1, "indice": 0})
    assert esito["ok"] is True
    assert esito["stile"]["colore"] == "#9A8052"
    assert esito["contrasto"]["colore_hex"] == "#9A8052"


def test_il_render_e_l_anteprima_chiedono_lo_stesso_contrasto(env):
    """La richiesta che arriva al motore è identica: nessuna seconda verità."""
    direttore, progetto = env["director"], env["project_id"]
    typography_studio.salva(
        direttore,
        progetto,
        {"contrasto": {"automatico": False, "colore": "#224C66", "rapporto_minimo": 5.0}},
    )
    impianto = typography.leggi_impianto(direttore.get_project(progetto).get("preferences") or {})
    stile = typography.risolvi(impianto, scena=1, indice=0, testo={"testo": "Ciao"})["stile"]
    richiesta_render = text_overlay._richiesta_contrasto(  # noqa: SLF001 - è il punto di unione
        {"testo": "Ciao"}, stile, automatico=True, minimo=4.5
    )
    assert richiesta_render["automatico"] is False, "il progetto vince sul default automatico"
    assert richiesta_render["colore"] == "#224C66"
    assert richiesta_render["rapporto_minimo"] == 5.0


def test_un_colore_manuale_illeggibile_viene_dichiarato_non_nascosto(env):
    """Un HEX scelto a mano non scavalca la misura.

    Il motore non cambia il colore scelto dall'utente: o lo rende leggibile con
    una strategia **dichiarata** (e allora il rapporto raggiunto è ≥ soglia),
    oppure lo dichiara sotto soglia. Mai un PASS silenzioso.
    """
    misura = {"luminanza_mediana": 0.9, "luminanza_p95": 0.95, "luminanza_p98": 0.96}
    esito = text_contrast.decide(
        {"automatico": False, "colore": "#FFFFFF", "rapporto_minimo": 4.5}, misura
    )
    assert esito["colore_hex"] == "#FFFFFF", "il colore manuale non viene sostituito"
    if esito["garantito"]:
        assert esito["rapporto"] >= esito["rapporto_minimo"]
        assert esito["intervento"] != "nessuno", "se è garantito deve dire come"
    else:
        assert esito["sotto_soglia"] is True
        assert esito["nota"] or esito["quota_sotto_soglia"] is not None


# ------------------------------------------------------------------ API HTTP
def test_api_tipografia_accetta_il_contrasto_manuale(isolated_env):
    direttore, progetto = _director(isolated_env)
    app = create_app(db_path=Path(isolated_env["db_path"]), auto_seed=True)
    client = TestClient(app)
    risposta = client.put(
        f"/api/tipografia/{progetto}",
        json={"contrasto": {"automatico": False, "colore": "#9A8052"}},
    )
    assert risposta.status_code == 200, risposta.text
    stato = client.get(f"/api/tipografia/{progetto}")
    assert stato.status_code == 200
    assert stato.json()["contrasto"]["colore"] == "#9A8052"
    assert stato.json()["contrasto"]["automatico"] is False
