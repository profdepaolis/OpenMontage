"""RC5.2 · analisi indipendente per stadi (A-RC51-07…18).

Le prove qui sotto riproducono i numeri della RC5.1 respinta — 298 fotogrammi
invece di 625, zero testi dichiarati mentre se ne vedono due, riferimenti
assoluti rimasti nei metadati — su una installazione finta, e verificano che lo
strumento li **attribuisca allo stadio giusto** invece di dare un verdetto
generico.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[2]
STRUMENTO = RADICE / "tools" / "collaudo_3753" / "analisi_stadi_3753.py"

COLONNE = (
    "id TEXT PRIMARY KEY, title TEXT, fps INTEGER, storyboard_json TEXT, preferences_json TEXT,"
    " target_duration_sec REAL, current_version INTEGER, qc_report_json TEXT, export_bundle_json TEXT"
)


def _mp4(percorso: Path, fotogrammi: int, fps: int = 25, larghezza: int = 1080, altezza: int = 1920) -> Path:
    """Video vero, con un numero di fotogrammi esatto e verificabile."""
    import av
    import numpy as np

    contenitore = av.open(str(percorso), mode="w")
    flusso = contenitore.add_stream("libx264", rate=fps)
    flusso.width, flusso.height, flusso.pix_fmt = larghezza, altezza, "yuv420p"
    flusso.options = {"preset": "ultrafast", "crf": "40"}
    for indice in range(fotogrammi):
        immagine = np.full((altezza, larghezza, 3), indice % 256, dtype=np.uint8)
        for pacchetto in flusso.encode(av.VideoFrame.from_ndarray(immagine, format="rgb24")):
            contenitore.mux(pacchetto)
    for pacchetto in flusso.encode():
        contenitore.mux(pacchetto)
    contenitore.close()
    return percorso


@pytest.fixture(scope="module")
def mp4_298(tmp_path_factory) -> Path:
    pytest.importorskip("av")
    cartella = tmp_path_factory.mktemp("video")
    return _mp4(cartella / "prj_prova_preview.mp4", 298)


def _scena(indice: int, testo: str | None = None) -> dict:
    scena = {"index": indice, "duration_frames": 89, "prompt": f"scena {indice}"}
    if testo:
        scena["screen_text"] = testo
    return scena


def _prepara(tmp_path: Path, scene: list[dict], *, qc: dict | None = None, meta_assoluto: bool = False) -> dict:
    installazione = tmp_path / "inst"
    (installazione / "kora_studio").mkdir(parents=True)
    progetto_id = "prj_prova"
    cartella = installazione / "kora_data" / "projects" / progetto_id
    cache = cartella / "scene_cache"
    cache.mkdir(parents=True)
    (cartella / "render_graph.json").write_text(json.dumps({"nodi": ["video", "audio"]}), encoding="utf-8")
    clip = cache / "scena_00.mp4"
    clip.write_bytes(b"\x00\x00\x00\x18ftypmp42")
    (cache / "scena_00.mp4.json").write_text(
        json.dumps({"frame_attesi": 89, "frame_decodificati": 42}), encoding="utf-8"
    )
    if meta_assoluto:
        (cartella / "meta.json").write_text(
            json.dumps({"firma": "/Users/po/KORA_prova_3.7.5.3_RC51/kora_data/assets/firma.mp3"}),
            encoding="utf-8",
        )
    db = installazione / "kora.db"
    connessione = sqlite3.connect(db)
    connessione.execute(f"CREATE TABLE projects ({COLONNE})")
    connessione.execute(
        "CREATE TABLE project_versions (project_id TEXT, version INTEGER, summary TEXT,"
        " agent_name TEXT, created_at TEXT)"
    )
    connessione.execute(
        "INSERT INTO projects VALUES (?,?,?,?,?,?,?,?,?)",
        (
            progetto_id,
            "Prova",
            25,
            json.dumps(scene, ensure_ascii=False),
            json.dumps({"outro_testi": {"payoff": "Essere."}}),
            25.0,
            7,
            json.dumps(qc or {}),
            json.dumps({"file": "x.mp4"}),
        ),
    )
    for versione in (5, 6, 7):
        connessione.execute(
            "INSERT INTO project_versions VALUES (?,?,?,?,?)",
            (progetto_id, versione, "modifica", "director", "2026-12-23T19:39:00Z"),
        )
    connessione.commit()
    connessione.close()
    return {"installazione": installazione, "db": db, "progetto": progetto_id, "cartella": cartella, "mp4": None}


def _esegui(contesto: dict, mp4: Path | None = None, *extra: str) -> tuple[int, dict]:
    uscita = contesto["installazione"] / "analisi.json"
    comando = [
        sys.executable,
        str(STRUMENTO),
        "--installazione",
        str(contesto["installazione"]),
        "--db",
        str(contesto["db"]),
        "--progetto",
        contesto["progetto"],
        "--cartella-progetto",
        str(contesto["cartella"]),
        "--out",
        str(uscita),
        *extra,
    ]
    if mp4:
        comando += ["--mp4", str(mp4)]
    esito = subprocess.run(comando, capture_output=True, text=True, timeout=300)
    rapporto = json.loads(uscita.read_text(encoding="utf-8")) if uscita.is_file() else {}
    rapporto["stdout"] = esito.stdout
    return esito.returncode, rapporto


def _voce(rapporto: dict, prova: str) -> dict:
    for voce in rapporto.get("prove", []):
        if voce["prova"].startswith(prova):
            return voce
    raise AssertionError(f"prova «{prova}» assente: {[v['prova'] for v in rapporto.get('prove', [])]}")


def test_frame_mancanti_attribuiti_al_render(tmp_path, mp4_298):
    scene = [_scena(indice) for indice in range(7)]
    contesto = _prepara(tmp_path, scene)
    codice, rapporto = _esegui(contesto, mp4_298)

    assert _voce(rapporto, "Stato creativo")["stato"] == "PASS"
    assert _voce(rapporto, "Stato creativo")["dettaglio"].startswith("7 scene · 623 fotogrammi")
    # 298 su 623 dichiarati: il numero della RC5.1, riprodotto
    assert _voce(rapporto, "Fotogrammi (A-RC51-07)")["stato"] == "FAIL"
    assert "298 decodificati su 623" in _voce(rapporto, "Fotogrammi (A-RC51-07)")["dettaglio"]
    assert _voce(rapporto, "Durata video (A-RC51-08)")["stato"] == "FAIL"
    assert _voce(rapporto, "Formato")["stato"] == "PASS"
    assert codice == 1


def test_cache_incompleta_visibile_prima_del_mp4(tmp_path):
    contesto = _prepara(tmp_path, [_scena(0)])
    codice, rapporto = _esegui(contesto)
    cache = rapporto["contesto"]["scene_cache"][0]
    assert (cache["frame_attesi"], cache["frame_decodificati"]) == (89, 42)
    assert _voce(rapporto, "Cache delle scene")["stato"] == "PASS"
    assert _voce(rapporto, "MP4 del progetto")["stato"] == "NOT_TESTED"
    # nessun MP4: niente verdetto sui fotogrammi, mai un PASS per assenza di prova
    assert "Fotogrammi (A-RC51-07)" not in [voce["prova"] for voce in rapporto["prove"]]
    assert rapporto["conteggi"]["NOT_TESTED"] >= 1
    assert codice == 1  # il QC vuoto resta un FAIL, indipendentemente dal video


def test_testi_dichiarati_contro_testi_visti(tmp_path):
    contesto = _prepara(tmp_path, [_scena(indice) for indice in range(7)])
    codice, rapporto = _esegui(contesto, None, "--testi-visti", "2")

    assert _voce(rapporto, "Testi attivi")["stato"] == "NOT_TESTED"
    smentita = _voce(rapporto, "Conteggio dei testi del collaudo smentito")
    assert smentita["stato"] == "FAIL"
    assert "il PO ne vede 2" in smentita["dettaglio"]
    assert codice == 1


def test_cinque_testi_originali_conservati(tmp_path):
    testi = ["Kora", "L'arte di essere", "Il tempo", "La cura", "Essere"]
    scene = [_scena(indice, testi[indice] if indice < 5 else None) for indice in range(7)]
    contesto = _prepara(tmp_path, scene)
    _, rapporto = _esegui(contesto)
    voce = _voce(rapporto, "Testi attivi")
    assert voce["stato"] == "PASS"
    assert "5 scene con testo" in voce["dettaglio"]
    assert len(rapporto["contesto"]["testi"]["testi"]) == 5


def test_riferimenti_assoluti_nei_metadati(tmp_path):
    contesto = _prepara(tmp_path, [_scena(0)], meta_assoluto=True)
    _, rapporto = _esegui(contesto)
    voce = _voce(rapporto, "Riferimenti assoluti")
    assert voce["stato"] == "FAIL"
    assert "/Users/" in voce["dettaglio"]


def _canonico(contesto: dict, *, fps: int = 25, frame: int = 625) -> Path:
    """Copia il fixture e cambia solo il riferimento canonico."""
    db = contesto["installazione"] / "canonico.db"
    shutil.copy2(contesto["db"], db)
    connessione = sqlite3.connect(db)
    connessione.execute(
        "UPDATE projects SET id = ?, fps = ?, storyboard_json = ? WHERE id = ?",
        ("prj_0614530f2c", fps, json.dumps([{"duration_frames": frame}]), "prj_prova"),
    )
    connessione.commit()
    connessione.close()
    return db


def _render_json(contesto: dict, mp4: Path) -> Path:
    percorso = contesto["installazione"] / "render.json"
    percorso.write_text(
        json.dumps({"contesto": {"output_video_path": str(mp4)}}), encoding="utf-8"
    )
    return percorso


def test_render_json_non_sostituisce_il_db_canonico(tmp_path, mp4_298):
    contesto = _prepara(tmp_path, [_scena(indice) for indice in range(7)])
    render = _render_json(contesto, mp4_298)
    _, rapporto = _esegui(contesto, mp4_298, "--render-json", str(render))
    assert _voce(rapporto, "Riferimento canonico")["stato"] == "NOT_TESTED"
    assert _voce(rapporto, "Fotogrammi (A-RC51-07)")["stato"] == "NOT_TESTED"
    assert _voce(rapporto, "Frequenza")["stato"] == "NOT_TESTED"


def test_fps_canonico_ha_precedenza_sul_duplicato(tmp_path, mp4_298):
    contesto = _prepara(tmp_path, [_scena(indice) for indice in range(7)])
    canonico = _canonico(contesto, fps=50, frame=625)
    _, rapporto = _esegui(
        contesto, mp4_298, "--db-canonico", str(canonico),
        "--progetto-canonico", "prj_0614530f2c",
    )
    assert rapporto["contesto"]["canonico"]["fps"] == 50
    assert "riferimento a 50 fps" in _voce(rapporto, "Frequenza")["dettaglio"]


def test_frame_canonici_hanno_precedenza_sullo_storyboard(tmp_path, mp4_298):
    contesto = _prepara(tmp_path, [_scena(indice) for indice in range(7)])
    canonico = _canonico(contesto, fps=25, frame=625)
    _, rapporto = _esegui(
        contesto, mp4_298, "--db-canonico", str(canonico),
        "--progetto-canonico", "prj_0614530f2c",
    )
    voce = _voce(rapporto, "Fotogrammi (A-RC51-07)")
    assert voce["stato"] == "FAIL"
    assert "298 decodificati su 625" in voce["dettaglio"]
    assert "riferimento canonico" in voce["dettaglio"]


def test_progetto_canonico_assente_resta_not_tested(tmp_path, mp4_298):
    contesto = _prepara(tmp_path, [_scena(0)])
    canonico = _canonico(contesto)
    _, rapporto = _esegui(
        contesto, mp4_298, "--db-canonico", str(canonico),
        "--progetto-canonico", "prj_assente",
    )
    assert _voce(rapporto, "Riferimento canonico")["stato"] == "NOT_TESTED"
    assert _voce(rapporto, "Fotogrammi (A-RC51-07)")["stato"] == "NOT_TESTED"


def test_senza_canonico_nessuna_misura_diventa_pass(tmp_path, mp4_298):
    contesto = _prepara(tmp_path, [_scena(indice) for indice in range(7)])
    render = _render_json(contesto, mp4_298)
    _, rapporto = _esegui(contesto, mp4_298, "--render-json", str(render))
    nomi = {voce["prova"]: voce["stato"] for voce in rapporto["prove"]}
    for nome in ("Fotogrammi (A-RC51-07)", "Frequenza", "Durata video (A-RC51-08)", "Durata audio (A-RC51-08)"):
        assert nomi.get(nome) == "NOT_TESTED", (nome, nomi.get(nome))


def test_progetto_assente_non_diventa_pass(tmp_path):
    contesto = _prepara(tmp_path, [_scena(0)])
    comando = [
        sys.executable,
        str(STRUMENTO),
        "--installazione",
        str(contesto["installazione"]),
        "--db",
        str(contesto["db"]),
        "--progetto",
        "prj_inesistente",
        "--out",
        str(contesto["installazione"] / "assente.json"),
    ]
    esito = subprocess.run(comando, capture_output=True, text=True, timeout=120)
    assert esito.returncode == 2
    rapporto = json.loads((contesto["installazione"] / "assente.json").read_text(encoding="utf-8"))
    assert _voce(rapporto, "Progetto in archivio")["stato"] == "NOT_TESTED"
