"""3.7.4.3 — la pipeline di produzione, verificata sui difetti del progetto reale.

L'archivio diagnostico (`KORA_AUDIT_3742_20261217-234921.zip`) contiene il
progetto `prj_5a32d5e07a`, revisione 61: sette scene, quattro testi, la firma
sonora approvata e due esportazioni in `storico/`. I difetti misurati lì sono
cinque, e ognuno ha qui la sua prova:

1. il pannello Tipografia salvava gli override di scena, ma il montaggio veniva
   chiamato senza impianto: 70 px nel pannello, 60 px nel video;
2. la cache dell'anteprima guardava solo le scene: cambiare la tipografia e
   premere «Anteprima» restituiva il video di prima; nello stesso tempo la cache
   delle clip si invalidava per i testi, che non stanno nelle clip;
3. la firma sonora spariva dal mix quando la narrazione era spenta
   (`audio_plan["firma"] == null` con `firma_vocale.abilitata: true`);
4. ogni scheda di esportazione dichiarava `revisione: null`, `versione_motore`
   vecchia e due orari che non tornavano;
5. il percorso dell'interfaccia e quello da JSON producevano video diversi.

I dati sono un estratto fedele del progetto (`fixtures/prj_5a32d5e07a_estratto.json`),
non una ricostruzione a mano.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from PIL import Image

from kora_studio.agents import cinematic_editor, preferenze, text_overlay, typography
from kora_studio.agents.cinematic_editor import CinematicEditor, impronta_anteprima
from kora_studio.db.models import StoryboardScene

RADICE = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "prj_5a32d5e07a_estratto.json"


@pytest.fixture()
def reale() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture()
def progetto(reale) -> dict:
    return reale["project"]


@pytest.fixture()
def scene(reale) -> list[StoryboardScene]:
    return [StoryboardScene(**s) for s in reale["project"]["storyboard"]]


@pytest.fixture()
def director(isolated_env):
    from kora_studio.agents.director import KoraDirector
    from kora_studio.db.database import Database

    return KoraDirector(db=Database(Path(isolated_env["db_path"])))


# --------------------------------------------------------------------------- #
# 1. gli override tipografici arrivano al disegnatore (e quindi a FFmpeg)
# --------------------------------------------------------------------------- #
def test_override_di_scena_arrivano_al_disegnatore(progetto, scene, tmp_path):
    """Il difetto nº 1: scena 3 con 70 px nel pannello e 60 px nel video."""
    decisioni = preferenze.risolvi(progetto)
    impianto = decisioni["testi"]["impianto"]

    scena3 = next(s for s in scene if s.scene_number == 3)
    con_impianto = text_overlay.segmenti_testo([scena3], tmp_path / "con", tipografia=impianto)
    senza_impianto = text_overlay.segmenti_testo([scena3], tmp_path / "senza", tipografia=None)

    assert con_impianto and senza_impianto
    assert con_impianto[0]["stile"]["dimensione"] == 70.0, "70 px sono quelli scelti nello Studio"
    assert senza_impianto[0]["stile"]["dimensione"] == 60.0, "senza impianto vale il default di ruolo"
    assert con_impianto[0]["provenienza"]["dimensione"] == "scena"
    assert con_impianto[0]["stile"]["posizione"] == "top"
    # il PNG è davvero più alto: non è solo un numero nel dizionario
    assert con_impianto[0]["box"]["altezza"] > senza_impianto[0]["box"]["altezza"]


def test_il_montaggio_da_interfaccia_riceve_gli_argomenti_dello_studio(
    director, progetto, scene, tmp_path, monkeypatch
):
    """Il montaggio prende la tipografia da un solo posto, non da un default.

    3.7.5 — il «posto» è il Piano Effettivo di Composizione: l'interfaccia passa
    quel piano, e al disegnatore arrivano gli stili già risolti (70 px sulla
    scena 3, contrasto manuale). La verifica è sulla catena, non sulla copia dei
    dizionari: chi disegna riceve **il** piano.
    """
    argomenti = director.argomenti_testi(progetto, scene)
    assert argomenti["tipografia"]["scene"], "le scene con override devono arrivare"
    assert argomenti["contrasto_auto"] is False, "il progetto ha il contrasto manuale"
    assert set(argomenti["sorgenti_testo"]) == set()  # nessun materiale nell'estratto

    piano = argomenti["piano"]
    scene_piano = {s["numero"]: s for s in piano["scene"]}
    elemento3 = next(e for e in scene_piano[3]["elementi"] if e["disegnabile"])
    assert elemento3["stile"]["dimensione"] == 70.0
    assert elemento3["provenienza"]["dimensione"] == "scena"
    # una sola scritta per scena: il titolo legacy identico non è un secondo disegno
    for numero, scena_piano in scene_piano.items():
        attivi = [e["testo"] for e in scena_piano["elementi"] if e["disegnabile"]]
        assert len(attivi) == len(set(attivi)), f"scena {numero}: doppia scrittura {attivi}"

    acquisito: dict = {}

    def finto_segmenti(piano_, **kwargs):
        acquisito.update(kwargs)
        acquisito["piano"] = piano_
        return {}

    # RC5.2 (P2): il precheck del montaggio pretende che gli input esistano e
    # passino `scene_cache.valida()` PRIMA di ffmpeg; e (P2-bis) il finale
    # viene pubblicato solo se il temporaneo esiste. La finta run_ffmpeg
    # crea quindi l'output dichiarato in coda alla argv (argv[-1] = output_tmp).
    (tmp_path / "finta.mp4").write_bytes(b"\x00" * 2048)

    monkeypatch.setattr(cinematic_editor.composizione, "segmenti_piano", finto_segmenti)
    monkeypatch.setattr(
        CinematicEditor, "_render_scene_clip", lambda self, *a, **k: (tmp_path / "finta.mp4", {"cache_hit": True})
    )
    monkeypatch.setattr(
        cinematic_editor.scene_cache,
        "valida",
        lambda *a, **k: {
            "valida": True,
            "motivi": [],
            "spiegazione": [],
            "misura": {"frame_decodificati": 0},
            "contrassegno": None,
        },
    )

    def finto_run_ffmpeg(*args, **kwargs):
        argv = args[0]
        Path(argv[-1]).write_bytes(b"\x00" * 2048)

    monkeypatch.setattr(cinematic_editor, "run_ffmpeg", finto_run_ffmpeg)

    editor = CinematicEditor.__new__(CinematicEditor)
    editor.opzioni_outro = {}
    editor.render_reel(
        project_id="prj_prova",
        title="prova",
        scenes=[s for s in scene if getattr(s, "screen_texts", None)],
        preset="cinematic_identity",
        project_dir=tmp_path,
        audio_mix_path=None,
        output_mp4=tmp_path / "out.mp4",
        fps=25,
        **argomenti,
    )

    assert acquisito["piano"]["impronta"] == piano["impronta"]
    assert acquisito["larghezza"] == 1080


def test_colore_scritto_senza_cancelletto_non_diventa_avorio(progetto, scene, tmp_path):
    """Scena 7: `colore: "B59A62"` — l'oro scelto tornava avorio, in silenzio."""
    impianto = preferenze.risolvi(progetto)["testi"]["impianto"]
    scena7 = next(s for s in scene if s.scene_number == 7)
    segmento = text_overlay.segmenti_testo([scena7], tmp_path / "s7", tipografia=impianto)[0]
    assert segmento["stile"]["colore"] == "#B59A62"
    rgba = text_overlay.colore_rgba(segmento["stile"]["colore"])
    assert rgba[:3] == (181, 154, 98), "oro KORA, non avorio"
    # una stringa che non è un colore continua a non essere inventata
    assert typography.normalizza_colore_libero("oro caldo") is None


# --------------------------------------------------------------------------- #
# 2. cache: la clip non contiene testo, l'anteprima sì
# --------------------------------------------------------------------------- #
def test_chiave_della_clip_ignora_i_testi_e_segue_il_resto(scene):
    editor = CinematicEditor.__new__(CinematicEditor)
    editor.opzioni_outro = {"payoff": "", "footer": "", "dissolvenza_finale_sec": 0.5}
    scena = next(s for s in scene if s.scene_number == 3)
    chiave = editor._scene_cache_key(scena, "sha-finto", 12.0)

    scena.screen_texts = [dict(t) for t in scena.screen_texts]
    scena.screen_texts[0]["testo"] = "Un altro testo, stesso fotogramma."
    assert editor._scene_cache_key(scena, "sha-finto", 12.0) == chiave, (
        "i testi si disegnano al montaggio: non devono rifare il grading delle clip"
    )

    scena.duration_frames += 25
    assert editor._scene_cache_key(scena, "sha-finto", 12.0) != chiave
    scena.duration_frames -= 25
    assert editor._scene_cache_key(scena, "sha-finto", 25.0) != chiave, "la resa colore conta"


def test_impronta_anteprima_cambia_con_la_tipografia(scene, progetto):
    altra = json.loads(json.dumps(progetto))
    altra["preferences"]["tipografia"]["globale"]["dimensione"] = 96

    def _impronta(proj):
        impianto = preferenze.risolvi(proj)["testi"]["impianto"]
        return impronta_anteprima(
            scene,
            testi=preferenze.impronta_testi(proj, scene),
            tipografia=impianto,
            opzioni_outro=preferenze.argc_render(proj)["opzioni_outro"],
            audio_sig="",
        )

    prima, dopo = _impronta(progetto), _impronta(altra)
    assert prima != dopo, "cambiare la tipografia deve invalidare l'anteprima"
    assert _impronta(progetto) == prima, "la stessa configurazione resta la stessa impronta"


# --------------------------------------------------------------------------- #
# 3. la firma sonora non dipende dalla narrazione
# --------------------------------------------------------------------------- #
def test_firma_montata_anche_senza_voce(director, progetto, scene, isolated_env, monkeypatch):
    from kora_studio.agents import sonic_signature

    monkeypatch.setattr(sonic_signature, "DATA_DIR", Path(isolated_env["data_dir"]))
    asset = sonic_signature.cartella() / "kora_sonic_signature.mp3"
    asset.parent.mkdir(parents=True, exist_ok=True)
    asset.write_bytes(b"ID3:firma-di-prova")
    # 3.7.5.3 (Fase 0-ter) — il brand di prova dichiara il proprio asset come
    # ufficiale: il resolver canonico confronta l'hash con questo valore
    from kora_studio.core import firma_resolver as _resolver

    _sha_prova = hashlib.sha256(asset.read_bytes()).hexdigest()
    monkeypatch.setattr(_resolver, "SHA_ISTITUZIONALE", _sha_prova)
    monkeypatch.setattr(sonic_signature, "SHA256_UFFICIALE", _sha_prova)
    sonic_signature.scrivi_meta(
        {
            "file": str(asset),
            "approvato": True,
            "durata_sec": 2.586,
            "impronta": "e55e558908a6f07250d065ee52a24dba",
            "voice_id": sonic_signature.VOICE_ID_APPROVATO,
            "modello": sonic_signature.MODELLO_APPROVATO,
            "testo": sonic_signature.TESTO_FIRMA,
        }
    )

    # 3.7.5 — le decisioni si leggono dallo stato persistente: si materializza il
    # `reel_spec` archiviato come fa la migrazione, e poi si verifica il comportamento
    from kora_studio.agents import piano_composizione as _piano

    progetto = {
        **progetto,
        "preferences": _piano.materializza_stato_iniziale(
            progetto.get("preferences") or {},
            (progetto.get("preferences") or {}).get("reel_spec") or {},
        ),
    }
    decisioni = preferenze.risolvi(progetto)
    assert decisioni["voce"]["abilitata"] is False, "il progetto reale ha la narrazione spenta"
    assert decisioni["firma"]["abilitata"] is True, "ma la firma è chiesta lo stesso"

    firma = director.firma_per_piano(progetto, scene, 25.0)
    assert firma["montabile"] is True
    assert firma["riuso"] is True
    assert firma["chiamate_api"] == 0, "zero sintesi: si riusa l'asset approvato"
    assert firma["sha256"] == hashlib.sha256(asset.read_bytes()).hexdigest()
    assert firma["sha256_atteso"] == sonic_signature.SHA256_UFFICIALE
    # 3.7.5.3 — l'asset dichiarato ufficiale è integro: il resolver lo verifica e il
    # montaggio passa. Un file alterato non si monta più (vedi sotto), mentre la
    # 3.7.5.2 lo montava dichiarando `integrita: False`.
    assert firma["integrita"] is True
    assert firma["sha256_verificato"] is True

    # protezione: lo stesso progetto con un asset alterato non monta la firma
    asset.write_bytes(asset.read_bytes() + b"\x00")
    alterata = director.firma_per_piano(progetto, scene, 25.0)
    assert alterata["montabile"] is False
    assert alterata["bloccato"] is True
    assert alterata["blocco"]["codice"] == "istituzionale_alterato"
    # l'ultima scena è l'outro: la firma entra col suo ingresso dichiarato
    assert firma["start_sec"] == pytest.approx(scene[-1].start_sec + 0.2, abs=0.01)

    piano = director.sound_designer.plan_audio(
        scenes=scene, preset="cinematic_identity", firma=firma
    )
    assert piano["firma"] is not None, "la firma deve entrare nel piano audio"
    assert piano["firma"]["file_path"] == str(asset)
    assert piano["firma"]["volume"] > 0


# --------------------------------------------------------------------------- #
# 4. tracciabilità: revisione, versione, orari
# --------------------------------------------------------------------------- #
def test_scheda_di_esportazione_dichiara_revisione_e_versione(tmp_path, progetto):
    import kora_studio
    from kora_studio.agents import export_manager

    video = tmp_path / "prj_5a32d5e07a_reel_final.mp4"
    video.write_bytes(b"mp4-di-prova")
    scheda = export_manager._dichiara_revisione(
        project=progetto,
        project_dir=tmp_path / "progetto",
        final_mp4=video,
        origin_mp4=video,
        durata_sec=25.0,
    )

    assert scheda["revisione"] == 61, "la revisione del progetto, non None"
    assert scheda["revisione_video"] is None and scheda["revisione_video_dichiarata"] is False
    assert scheda["versione_motore"] == kora_studio.__version__
    assert scheda["impronta_progetto"], "l'impronta si calcola anche senza manifest"
    assert scheda["esportato_il_utc"].endswith("+00:00")
    assert scheda["sha256"] == hashlib.sha256(b"mp4-di-prova").hexdigest()
    scritta = json.loads((tmp_path / "prj_5a32d5e07a_reel_final.revisione.json").read_text(encoding="utf-8"))
    assert scritta["revisione"] == 61


def test_la_scheda_dice_perche_i_sottotitoli_sono_vuoti(tmp_path, progetto):
    """Difetto nº 5: `*_cues.json` era `[]` e nessun documento lo spiegava."""
    from kora_studio.agents import export_manager

    progetto_dir = tmp_path / "progetto"
    progetto_dir.mkdir()
    (progetto_dir / "project_timeline.json").write_text(
        json.dumps({"caption_cues": [], "transcript": {"alignment": "none"}}), encoding="utf-8"
    )
    video = tmp_path / "prj_5a32d5e07a_reel_final.mp4"
    video.write_bytes(b"mp4-di-prova")

    scheda = export_manager._dichiara_revisione(
        project=progetto,
        project_dir=progetto_dir,
        final_mp4=video,
        origin_mp4=video,
        durata_sec=25.0,
    )
    assert scheda["sottotitoli"]["cues"] == 0
    assert scheda["sottotitoli"]["fonte"] == "none"
    assert "testi a schermo restano quelli editoriali" in scheda["sottotitoli"]["nota"]

    (progetto_dir / "project_timeline.json").write_text(
        json.dumps(
            {
                "caption_cues": [{"start": 0.0, "end": 1.0, "text": "Ciao"}],
                "transcript": {"alignment": "parole"},
            }
        ),
        encoding="utf-8",
    )
    scheda = export_manager._dichiara_revisione(
        project=progetto,
        project_dir=progetto_dir,
        final_mp4=video,
        origin_mp4=video,
        durata_sec=25.0,
    )
    assert scheda["sottotitoli"] == {"cues": 1, "fonte": "parole"}


def test_l_archivio_dichiara_la_revisione(tmp_path):
    from kora_studio.agents import export_manager

    video = tmp_path / "prj_5a32d5e07a_reel_final.mp4"
    video.write_bytes(b"vecchio")
    (tmp_path / "prj_5a32d5e07a_reel_final.revisione.json").write_text(
        json.dumps({"revisione": 60, "esportato_il": "2026-12-17T19:31:17+01:00"}), encoding="utf-8"
    )

    revisione = export_manager._revisione_della_scheda(video)
    destinazione = export_manager.conserva_esportazione_precedente(video, revisione)

    assert "_rev60_" in destinazione.name
    scheda = json.loads(
        (destinazione.parent / f"{destinazione.stem}.revisione.json").read_text(encoding="utf-8")
    )
    assert scheda["archivio"] == destinazione.name
    assert scheda["archivio"] and scheda["archiviato_il"]
    assert video.exists() is False, "il video è stato spostato, non copiato"


# --------------------------------------------------------------------------- #
# 5. gli endpoint dell'interfaccia: import → tipografia → anteprima
# --------------------------------------------------------------------------- #
@pytest.fixture()
def client(isolated_env):
    from fastapi.testclient import TestClient

    from kora_studio.api.app import create_app

    app = create_app(db_path=isolated_env["db_path"], auto_seed=False)
    with TestClient(app, headers={"X-Kora-Local": "1"}) as test_client:
        yield test_client


REEL = {
    "formato": "kora-reel/2",
    "progetto": {
        "titolo": "Prova pipeline 3.7.4.3",
        "tema": "Il vento che apre la scena",
        "preset": "KORA Cinematic Identity",
        "voce": "brando",
        "durata_secondi": 5,
        "modalita": "GUIDATA",
    },
    "scene": [
        {
            "numero": 1,
            "durata_secondi": 2.5,
            "materiale": "vela.jpg",
            "inquadratura": "campo_ampio",
            "movimento": "slow_push_in",
            "testi_schermo": [{"testo": "Qualcosa sta cambiando.", "inizio": 0.2, "fine": 2.2}],
        },
        {
            "numero": 2,
            "durata_secondi": 2.5,
            "materiale": "vela.jpg",
            "inquadratura": "piano_medio",
            "movimento": "slow_push_in",
        },
    ],
}


@pytest.fixture()
def progetto_da_endpoint(client, tmp_path) -> str:
    materiali = tmp_path / "materiali"
    materiali.mkdir()
    Image.new("RGB", (1080, 1920), (40, 70, 96)).save(materiali / "vela.jpg")
    risposta = client.post(
        "/api/reel/importa", json={"reel": REEL, "cartella_materiali": str(materiali)}
    )
    assert risposta.status_code == 200, risposta.text
    return risposta.json()["progetto"]


def test_preferenze_e_firma_visibili_negli_endpoint(client, progetto_da_endpoint):
    """Il pannello deve poter rispondere a «perché la firma non c'è?»."""
    pid = progetto_da_endpoint
    revisioni = client.get(f"/api/projects/{pid}/revisioni").json()
    assert revisioni["ok"] is True
    assert revisioni["preferenze"]["voce"]["abilitata"] in (True, False)
    assert "firma" in revisioni["preferenze"]
    assert revisioni["preferenze"]["testi"]["da"] in (
        "tipografia.globale.contrasto",
        "reel_spec.testi_contrasto",
    )
    assert revisioni["video"]["revisione_progetto"] == revisioni["versioni"][0]["version"] if revisioni["versioni"] else True

    stato = client.get(f"/api/projects/{pid}/render-state").json()
    assert "preferenze" in stato
    assert "firma" in stato["preferenze"]


def test_l_anteprima_disegna_gli_override_e_si_invalida_quando_cambiano(
    client, progetto_da_endpoint
):
    """Il giro completo dagli endpoint veri: tipografia → anteprima → cache."""
    pid = progetto_da_endpoint
    from kora_studio.agents import typography_studio

    stato = client.get(f"/api/tipografia/{pid}").json()
    prima_scena = stato["scene"][0]
    # la chiave stabile dell'impianto: quella che il pannello usa davvero
    uid = typography_studio.chiave_di_scena(
        [prima_scena], prima_scena["scene_number"], prima_scena["scene_uid"]
    )

    client.put(
        f"/api/tipografia/{pid}",
        json={"scene": {uid: {"stile": {"dimensione": 90}}}, "motivo": "scena 1 a 90 px"},
    )
    prima = client.post(f"/api/projects/{pid}/preview")
    assert prima.status_code == 200, prima.text
    manifest = prima.json()
    assert manifest["cache_hit"] is False
    assert manifest["screen_texts_rendered"] >= 1, "i testi editoriali devono essere disegnati"
    testo = manifest["screen_texts"][0]
    assert testo["dimensione"] == pytest.approx(45.0, abs=0.5), (
        "90 px a 1080 di larghezza diventano 45 nel 540×960 dell'anteprima"
    )
    primo_mp4 = Path(manifest["preview_mp4"])
    assert primo_mp4.is_file()

    ripetuta = client.post(f"/api/projects/{pid}/preview").json()
    assert ripetuta["cache_hit"] is True, "nulla è cambiato: si riusa"

    client.put(
        f"/api/tipografia/{pid}",
        json={"scene": {uid: {"stile": {"dimensione": 110}}}, "motivo": "scena 1 a 110 px"},
    )
    dopo = client.post(f"/api/projects/{pid}/preview").json()
    assert dopo["cache_hit"] is False, "cambiata la tipografia, l'anteprima non può essere la vecchia"
    assert dopo["screen_texts"][0]["dimensione"] == pytest.approx(55.0, abs=0.5)

    # e la clip della scena non è stata rifatta: il testo non sta nella clip
    assert dopo["scene_clips_cached"] == manifest["scene_clips_cached"] + 0 or dopo[
        "scene_clips_cached"
    ] >= manifest["scene_clips_cached"]
