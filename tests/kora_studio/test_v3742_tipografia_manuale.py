"""3.7.4.2 — Typography Studio: la modalità manuale è manuale, e i controlli ci sono.

I difetti riprodotti sul progetto reale «Teaser 01 · Il vento» dopo la 3.7.4.1:

* scegliendo un colore manuale, il motore continuava ad accendere da sé lo scrim
  (`sfondo.attivo`) e il gradiente per «salvare» il contrasto: il rettangolo nero
  dietro al testo restava lì e non c'era modo di spegnerlo;
* i parametri già modificati sembravano tornare indietro quando si toccava il
  colore (il pannello rimandava **tutto** lo stile a ogni salvataggio);
* l'elenco «Strategie ammesse» era informativo e l'override di scena non compariva.

Le prove qui sotto guardano il comportamento, non la presenza degli endpoint.
"""

from __future__ import annotations

import base64
import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kora_studio.agents import text_contrast, text_overlay, typography

RADICE = Path(__file__).resolve().parents[2]
FIXTURE = RADICE / "tools" / "audit_3723" / "teaser01_originale.json"

#: fondo chiaro: il caso in cui il motore, prima, imponeva lo scrim
LUMINANZE_CHIARE = [0.62, 0.70, 0.78, 0.82, 0.86, 0.90, 0.93]


def _misura_chiara() -> dict:
    return {
        "luminanza_p98": 0.93,
        "luminanza_p95": 0.90,
        "luminanza_mediana": 0.82,
        "luminanza_max": 0.95,
        "distribuzione": LUMINANZE_CHIARE,
    }


# --------------------------------------------------------------- il motore
def test_manuale_non_accende_scrim_ne_gradiente():
    """Il difetto principale: il velo imposto sopra il colore scelto dall'utente."""
    decisione = text_contrast.decide(
        {"automatico": False, "colore": "#F7F3EA", "rapporto_minimo": 4.5},
        _misura_chiara(),
    )
    assert decisione["sfondo"]["attivo"] is False, "nessuno scrim imposto in manuale"
    assert decisione["gradiente"]["attivo"] is False, "nessun gradiente imposto in manuale"
    assert decisione["intervento"] != "velo"
    assert decisione["posizione_scelta"] is None, "il testo non si sposta in manuale"
    assert decisione["colore_hex"] == "#F7F3EA", "il colore dell'utente resta il suo"
    assert "correzioni automatiche spente" in decisione["nota"]
    # il QA dichiara comunque il problema: non lo nasconde
    assert decisione["sotto_soglia"] is True
    assert decisione["garantito"] is False


def test_manuale_con_correzioni_chieste_dall_utente_puo_usare_il_velo():
    decisione = text_contrast.decide(
        {
            "automatico": False,
            "colore": "#F7F3EA",
            "rapporto_minimo": 4.5,
            "correzioni_automatiche": True,
        },
        _misura_chiara(),
    )
    assert decisione["sfondo"]["attivo"] is True
    assert decisione["correzioni_automatiche"] is True


def test_lo_scrim_scelto_dall_utente_resta_acceso():
    """Manuale non vuol dire «senza rinforzi»: chi accende lo scrim lo vede acceso."""
    decisione = text_contrast.decide(
        {
            "automatico": False,
            "colore": "#F7F3EA",
            "rapporto_minimo": 4.5,
            "sfondo": {"attivo": True, "consentito": True, "opacita": 0.5, "colore": "#12110F"},
        },
        _misura_chiara(),
    )
    assert decisione["sfondo"]["attivo"] is True
    assert decisione["sfondo"]["opacita"] == pytest.approx(0.5), "l'opacità dell'utente non si tocca"


def test_una_strategia_spenta_non_viene_usata_nemmeno_in_automatico():
    decisione = text_contrast.decide(
        {
            "automatico": True,
            "rapporto_minimo": 4.5,
            "sfondo": {"consentito": False},
            "gradiente": {"consentito": False},
        },
        _misura_chiara(),
    )
    assert decisione["sfondo"]["attivo"] is False
    assert decisione["gradiente"]["attivo"] is False


# ------------------------------------------------------- i valori sono limitati
def test_i_rinforzi_accettano_solo_campi_noti_e_nei_limiti():
    contrasto = typography.normalizza_contrasto(
        {
            "automatico": False,
            "colore": "#f7f3ea",
            "ombra": {"attiva": True, "colore": "#224c66", "opacita": 4, "offset": -300, "raggio": 9},
            "sfondo": {"attivo": True, "opacita": 0.42, "margine": 40, "colore": "#12110F", "boh": 1},
        }
    )
    assert contrasto["colore"] == "#F7F3EA"
    assert contrasto["ombra"]["colore"] == "#224C66"
    assert contrasto["ombra"]["opacita"] == 1.0, "opacità riportata a 1"
    assert contrasto["ombra"]["offset"] == -60.0, "distanza riportata nel limite"
    assert "boh" not in contrasto["sfondo"], "campi sconosciuti scartati"
    assert contrasto["sfondo"]["margine"] == 40.0


def test_le_strategie_si_accendono_per_nome():
    contrasto = typography.normalizza_contrasto(
        {
            "automatico": True,
            "strategie": {
                "scrim_localizzato": False,
                "gradiente_locale": False,
                "riposizionamento": False,
            },
        }
    )
    assert contrasto["sfondo"]["consentito"] is False
    assert contrasto["gradiente"]["consentito"] is False
    assert contrasto["consenti_riposizionamento"] is False


def test_strategie_controllabili_dicono_il_campo_e_lo_stato():
    elenco = typography.strategie_controllabili(
        {"automatico": False, "colore": "#F7F3EA", "sfondo": {"consentito": False}}
    )
    per_id = {voce["id"]: voce for voce in elenco}
    assert per_id["scrim_localizzato"]["controllabile"] is True
    assert per_id["scrim_localizzato"]["campo"] == "sfondo.consentito"
    assert per_id["scrim_localizzato"]["abilitata"] is False
    assert per_id["gradiente_locale"]["abilitata"] is True
    # in manuale senza correzioni nessuna strategia è «usabile ora»
    assert all(not voce["usabile_ora"] for voce in elenco)


# ------------------------------------------------------------- i pixel veri
def test_lo_scrim_ha_il_colore_e_il_margine_scelti_nel_pannello(tmp_path):
    """Colore e margine dello scrim arrivano al PNG, non restano nel pannello."""
    from PIL import Image

    testo = {"testo": "IL VENTO CAMBIA", "inizio": 0.0, "fine": 4.0}
    comuni = {"dimensione": 60, "posizione": "center", "colore": "#F7F3EA"}

    def disegna(stile, nome):
        png = tmp_path / nome
        text_overlay.disegna_png(testo, png, stile=stile)
        maschera = tmp_path / f"m_{nome}"
        text_overlay.disegna_png(testo, maschera, stile=stile, maschera=True)
        box = text_overlay.riquadro_png(maschera)
        with Image.open(png) as immagine:
            return immagine.convert("RGBA"), box

    for colore, atteso in (("#FFC400", "oro"), ("#224C66", "blu")):
        rgba, box = disegna(
            {**comuni, "sfondo": {"attivo": True, "opacita": 1.0, "raggio": 0, "margine": 60, "colore": colore}},
            f"velo_{atteso}.png",
        )
        # dentro il margine di 60 px, a sinistra delle lettere
        punto = rgba.getpixel((max(0, box["x"] - 50), box["y"] + box["altezza"] // 2))
        assert punto[3] > 200, f"al margine di 60 px il velo non c'è ({punto} · box {box})"
        if atteso == "oro":
            assert punto[0] > 180 and punto[2] < 100, f"velo non oro: {punto}"
        else:
            assert punto[2] > 60 and punto[0] < 120, f"velo non blu: {punto}"

    # il margine è un parametro, non un numero cablato
    _, box = disegna(
        {**comuni, "sfondo": {"attivo": True, "opacita": 1.0, "raggio": 0, "margine": 0, "colore": "#FFC400"}},
        "velo_stretto.png",
    )
    stretto, box_stretto = disegna(
        {**comuni, "sfondo": {"attivo": True, "opacita": 1.0, "raggio": 0, "margine": 0, "colore": "#FFC400"}},
        "velo_stretto2.png",
    )
    fuori = stretto.getpixel((max(0, box_stretto["x"] - 20), box_stretto["y"] + box_stretto["altezza"] // 2))
    assert fuori[3] < 40, f"con margine 0 il velo esce dalle lettere ({fuori})"


def test_senza_scrim_nessun_rettangolo_scuro_dietro_al_testo(tmp_path):
    """Il difetto visto a occhio: il rettangolo nero dietro al testo.

    Senza rinforzi il livello del testo contiene solo inchiostro: se comparisse
    un velo (o un gradiente a tutta larghezza) la superficie opaca esploderebbe.
    """
    from PIL import Image

    testo = {"testo": "Qualcosa sta cambiando.", "inizio": 0.0, "fine": 4.0}
    comuni = {"dimensione": 70, "posizione": "center", "colore": "#F7F3EA"}

    def superficie(stile, nome):
        png = tmp_path / nome
        text_overlay.disegna_png(testo, png, stile=stile)
        with Image.open(png) as immagine:
            alfa = immagine.convert("RGBA").getchannel("A")
            return sum(1 for v in alfa.get_flattened_data() if v > 12) / (alfa.width * alfa.height)

    solo_testo = superficie(comuni, "solo_testo.png")
    con_velo = superficie(
        {**comuni, "sfondo": {"attivo": True, "opacita": 1.0, "margine": 40, "colore": "#000000"}},
        "con_velo.png",
    )
    assert solo_testo < 0.10, f"senza rinforzi il livello è opaco per il {solo_testo:.1%}"
    assert con_velo > solo_testo * 2, (
        f"il velo acceso deve allargare la superficie ({solo_testo:.1%} → {con_velo:.1%})"
    )


# ------------------------------------------------------------------- l'API
@pytest.fixture()
def client(isolated_env):
    from kora_studio.api.app import create_app

    app = create_app(db_path=isolated_env["db_path"], auto_seed=False)
    with TestClient(app, headers={"X-Kora-Local": "1"}) as test_client:
        yield test_client


@pytest.fixture()
def progetto(client, isolated_env):
    """Il progetto del caso reale: storyboard del Teaser 01 e un fondo chiaro in scena 3."""
    from PIL import Image

    from kora_studio import reel_spec
    from kora_studio.agents.director import KoraDirector
    from kora_studio.db.database import Database

    normalizzato = reel_spec.normalizza(json.loads(FIXTURE.read_text(encoding="utf-8")))
    scene = reel_spec.costruisci_scene(normalizzato)
    director = KoraDirector(db=Database(isolated_env["db_path"]))
    creato = director.create_project(
        title="Teaser 01 · Il vento",
        theme=normalizzato["progetto"]["tema"],
        mode="theme",
        preset=normalizzato["progetto"]["preset"],
        production_mode=normalizzato["progetto"]["produzione"],
        voice_id=normalizzato["progetto"]["voce"],
        target_duration_sec=normalizzato["progetto"]["durata_secondi"],
        concept=None,
        preferences={
            "origine": "test_3.7.4.2",
            "senza_voce": True,
            "senza_audio": True,
            "reel_spec": {"testi_contrasto": normalizzato.get("testi_contrasto") or {}},
        },
        prebuilt_scenes=scene,
    )
    pid = creato["id"]

    chiaro = Path(isolated_env["data_dir"]) / "fondo_chiaro.png"
    Image.new("RGB", (1080, 1920), (238, 232, 220)).save(chiaro)
    asset = director.vault.ingest_file(
        chiaro,
        origin="test",
        authenticity_status="autentico",
        usage_rights="proprietario_kora",
        category="Test",
        tags=["test"],
    )
    _proj, scene_db = director._project_scenes(pid)
    for scena in scene_db:
        if int(scena.scene_number) == 3:
            scena.selected_asset_id = str(asset["id"])
    director._persist_scenes(pid, scene_db, "test 3.7.4.2")
    return {"id": pid, "director": director, "env": isolated_env}


def test_l_api_dichiara_le_strategie_controllabili(client, progetto):
    pid = progetto["id"]
    stato = client.get(f"/api/tipografia/{pid}").json()
    assert stato["strategie_interattive"], "il pannello deve poterle accendere e spegnere"
    campi = {voce["campo"] for voce in stato["strategie_interattive"] if voce["campo"]}
    assert "sfondo.consentito" in campi
    assert "gradiente.consentito" in campi
    assert "consenti_riposizionamento" in campi
    assert stato["contrasto"]["correzioni_automatiche"] is False, "spente di default"
    assert "margine" in stato["rinforzi"]["sfondo"]["numeri"]
    assert stato["limiti"]["x"] == [-900, 900], "le coordinate X hanno limiti dichiarati"


def test_il_colore_manuale_non_riscrive_gli_altri_parametri(client, progetto):
    pid = progetto["id"]
    cliente = {
        "dimensione": 120,
        "peso": 700,
        "x": 40,
        "y": -60,
        "ombra": {"attiva": True, "opacita": 0.7, "offset": 6, "raggio": 12},
    }
    prima = client.put(f"/api/tipografia/{pid}", json={"globale": cliente, "motivo": "stile"}).json()
    for chiave, valore in cliente.items():
        assert prima["globale"][chiave] == valore, f"{chiave} non salvato"

    dopo = client.put(
        f"/api/tipografia/{pid}",
        json={"contrasto": {"automatico": False, "colore": "#224C66"}, "motivo": "colore manuale"},
    ).json()
    for chiave, valore in cliente.items():
        assert dopo["globale"][chiave] == valore, f"{chiave} è stato ripristinato dal colore manuale"
    assert dopo["globale"]["contrasto"]["colore"] == "#224C66"


def test_i_tre_livelli_si_sommano_e_le_provenienze_lo_dicono(client, progetto):
    pid = progetto["id"]
    client.put(f"/api/tipografia/{pid}", json={"globale": {"dimensione": 64}, "motivo": "progetto"})
    client.put(
        f"/api/tipografia/{pid}",
        json={"scene": {"3": {"stile": {"posizione": "top"}}}, "motivo": "scena"},
    )
    client.put(
        f"/api/tipografia/{pid}",
        json={"scene": {"3": {"testi": {"0": {"colore": "#FFC400"}}}}, "motivo": "testo"},
    )
    stato = client.get(f"/api/tipografia/{pid}").json()
    scena = next(s for s in stato["scene"] if s["scene_number"] == 3)
    testo = scena["testi"][0]

    assert stato["globale"]["dimensione"] == 64
    assert (scena["override_scena"] or {}).get("posizione") == "top", "l'override di scena si vede"
    assert testo["stile"]["colore"] == "#FFC400"
    assert testo["stile"]["dimensione"] == 64, "eredità dal progetto"
    assert testo["stile"]["posizione"] == "top", "eredità dalla scena"
    assert testo["provenienza"]["dimensione"] == "progetto"
    assert testo["provenienza"]["posizione"] == "scena"
    assert testo["provenienza"]["colore"] == "elemento"

    # salvare un solo campo al livello del testo non tocca gli altri livelli
    client.put(
        f"/api/tipografia/{pid}",
        json={"scene": {"3": {"testi": {"0": {"peso": 300}}}}, "motivo": "solo il peso"},
    )
    stato = client.get(f"/api/tipografia/{pid}").json()
    testo = next(s for s in stato["scene"] if s["scene_number"] == 3)["testi"][0]
    assert testo["stile"]["peso"] == 300
    assert testo["stile"]["colore"] == "#FFC400"
    assert stato["globale"]["dimensione"] == 64


def test_anteprima_manuale_su_fondo_chiaro_senza_velo(client, progetto):
    """Il caso reale: fondo chiaro, colore scelto a mano, nessun rettangolo scuro."""
    from PIL import Image

    pid = progetto["id"]
    client.put(
        f"/api/tipografia/{pid}",
        json={
            "globale": {"dimensione": 70, "posizione": "center"},
            "contrasto": {"automatico": False, "colore": "#F7F3EA", "rapporto_minimo": 4.5},
            "motivo": "manuale su fondo chiaro",
        },
    )
    esito = client.post(
        f"/api/tipografia/{pid}/anteprima",
        json={"scena": 3, "indice": 0, "override_testo": {}, "secondo": 0.5},
    ).json()
    assert esito.get("ok") is True, esito
    decisione = esito["contrasto"]
    assert decisione["colore_hex"] == "#F7F3EA"
    assert (decisione.get("sfondo") or {}).get("attivo") is False, (
        "lo scrim è stato imposto al colore manuale: è il difetto della 3.7.4.1"
    )
    assert (decisione.get("gradiente") or {}).get("attivo") is False
    assert decisione.get("manuale") is True
    assert decisione.get("correzioni_automatiche") is False

    dati = esito["immagine"].split(",", 1)[1]
    with Image.open(io.BytesIO(base64.b64decode(dati))) as immagine:
        rgb = immagine.convert("RGB")
        larghezza, altezza = rgb.size
    box = esito["box"]
    scala = larghezza / 1080.0
    y = min(altezza - 1, int((box["y"] + box["altezza"] + 24) * scala))
    riga = [rgb.getpixel((x, y)) for x in range(0, larghezza, 30)]
    scuri = [p for p in riga if sum(p) < 300]
    assert not scuri, f"{len(scuri)} pixel scuri sotto il testo: c'è un velo ({scuri[:3]})"


def test_l_anteprima_e_il_render_decidono_la_stessa_cosa(client, progetto, tmp_path):
    """Corrispondenza anteprima ↔ MP4: la decisione è la stessa sugli stessi pixel."""
    import subprocess

    from kora_studio.media_tools import find_ffmpeg

    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        pytest.skip("ffmpeg non disponibile in questa macchina")

    pid = progetto["id"]
    client.put(
        f"/api/tipografia/{pid}",
        json={
            "globale": {"dimensione": 70, "posizione": "center"},
            "contrasto": {"automatico": False, "colore": "#F7F3EA", "rapporto_minimo": 4.5},
            "motivo": "manuale",
        },
    )
    anteprima = client.post(
        f"/api/tipografia/{pid}/anteprima",
        json={"scena": 3, "indice": 0, "override_testo": {}, "secondo": 0.5},
    ).json()
    assert anteprima.get("ok") is True, anteprima
    decisione_anteprima = anteprima["contrasto"]

    director = progetto["director"]
    prefs = director.get_project(pid).get("preferences") or {}
    _proj, scene = director._project_scenes(pid)
    scena3 = next(s for s in scene if int(s.scene_number) == 3)
    asset = director.vault.get_asset(scena3.selected_asset_id) or {}
    sorgente = Path(str(asset.get("original_path") or ""))
    assert sorgente.is_file(), "il fondo di prova non è nel Vault"

    clip = tmp_path / "clip.mp4"
    subprocess.run(
        [
            ffmpeg, "-y", "-loglevel", "error", "-loop", "1", "-i", str(sorgente),
            "-t", "2", "-vf", "scale=1080:1920", "-r", "25", "-pix_fmt", "yuv420p", str(clip),
        ],
        check=True,
    )
    cartella = tmp_path / "overlay"
    cartella.mkdir()
    segmenti = text_overlay.segmenti_testo(
        scene,
        cartella,
        sorgenti={3: clip},
        tipografia=typography.leggi_impianto(prefs),
    )
    assert segmenti, "il montaggio non ha prodotto segmenti"
    segmento = next(
        (s for s in segmenti if str(s.get("testo")) == str(scena3.screen_texts[0].get("testo"))),
        segmenti[0],
    )
    decisione_render = segmento.get("contrasto") or segmento.get("decisione") or {}
    for chiave in ("colore_hex", "manuale", "correzioni_automatiche"):
        assert decisione_render.get(chiave) == decisione_anteprima.get(chiave), (
            f"{chiave}: anteprima {decisione_anteprima.get(chiave)} · "
            f"render {decisione_render.get(chiave)}"
        )
    assert (decisione_render.get("sfondo") or {}).get("attivo") is False, (
        "il render ha aggiunto uno scrim che l'anteprima non mostrava"
    )
