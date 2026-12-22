"""RC5 · A-RC4-08 — duplicare un progetto: il creativo si copia, il derivato no.

Il difetto: la copia ereditava il video, l'export e la cache delle clip del
progetto sorgente. Il pannello mostrava un Reel che la copia non aveva mai
prodotto, e «esporta» poteva dichiarare valido un file del progetto di partenza.

Qui si verifica il contrario: la copia nasce con il **creativo** intatto, senza
derivati, e con un registro `derivati_invalidati.json` che dice che cosa è stato
lasciato fuori e perché.
"""

from __future__ import annotations

import json

import pytest


@pytest.fixture()
def director(isolated_env):
    from kora_studio.agents.director import KoraDirector
    from kora_studio.db.database import Database

    db = Database(db_path=isolated_env["db_path"])
    return KoraDirector(db)


def _progetto_con_derivati(director, tmp_path):
    from kora_studio.config import PROJECTS_DIR

    progetto = director.create_project(title="Sorgente RC5", theme="cucina")
    pid = progetto["id"]
    cartella = PROJECTS_DIR / pid
    cartella.mkdir(parents=True, exist_ok=True)

    # creativo: resta
    (cartella / "creativo.json").write_text('{"idea": "resta"}', encoding="utf-8")
    # derivati: non devono passare alla copia
    (cartella / "scene_cache").mkdir(exist_ok=True)
    (cartella / "scene_cache" / "scene_01.mp4").write_bytes(b"\x00" * 2048)
    (cartella / "scene_cache" / "scene_01.mp4.meta.json").write_text("{}", encoding="utf-8")
    (cartella / "subtitles").mkdir(exist_ok=True)
    (cartella / "subtitles" / "s1.png").write_bytes(b"\x89PNG\r\n")
    (cartella / "render_manifest.json").write_text('{"protocollo": "finto"}', encoding="utf-8")
    (cartella / "audio_mix.json").write_text('{"traccia": "finta"}', encoding="utf-8")
    (cartella / "render_graph.json").write_text('{"protocollo": "kora-render-graph/1"}', encoding="utf-8")
    return pid, cartella


def test_la_copia_si_rigenera_i_derivati_senza_toccare_il_sorgente(director, tmp_path):
    from kora_studio.config import PROJECTS_DIR

    pid, cartella = _progetto_con_derivati(director, tmp_path)

    # il sorgente dichiara un video e un export: sono derivati, non creativo
    with director.db.session() as conn:
        conn.execute(
            "UPDATE projects SET output_video_path = ?, qc_report_json = ?, export_bundle_json = ? WHERE id = ?",
            (str(cartella / "reel.mp4"), '{"passed": true}', '{"export": "vecchio"}', pid),
        )

    esito = director.duplica_progetto(pid, "Copia RC5")
    copia_id = esito["project_id"]
    copia_dir = PROJECTS_DIR / copia_id

    # creativo copiato
    assert (copia_dir / "creativo.json").is_file(), "il creativo si copia"
    # derivati assenti
    for residuo in ("scene_cache", "subtitles", "render_manifest.json", "audio_mix.json", "render_graph.json"):
        assert not (copia_dir / residuo).exists(), f"{residuo} non deve passare alla copia"

    # il registro dice che cosa è stato lasciato fuori e perché
    registro = json.loads((copia_dir / "derivati_invalidati.json").read_text(encoding="utf-8"))
    assert registro["protocollo"] == "kora-derivati-invalidati/1"
    assert registro["da"] == pid and registro["a"] == copia_id
    derivati = {voce["derivato"] for voce in registro["derivati"]}
    assert {"scene_cache", "subtitles", "render_manifest.json", "audio_mix.json", "render_graph.json"} <= derivati
    assert {"qc_report_json", "export_bundle_json", "output_video_path"} <= derivati
    for voce in registro["derivati"]:
        assert voce["motivo"], "ogni derivato invalidato ha il suo motivo"

    # il database della copia non eredita i derivati
    copia = director.get_project(copia_id)
    assert copia["output_video_path"] in (None, "")
    assert not (copia.get("qc_report") or {})
    assert not (copia.get("export_bundle") or {})
    # e dichiara da dove viene
    assert copia["preferences"]["duplicazione"]["da"] == pid

    # il sorgente non è stato toccato
    assert (cartella / "scene_cache" / "scene_01.mp4").is_file()
    assert (cartella / "render_manifest.json").is_file()
    sorgente = director.get_project(pid)
    assert sorgente["output_video_path"] == str(cartella / "reel.mp4")
    assert sorgente["qc_report"]["passed"] is True


def test_la_copia_non_eredita_anteprima_cache_ne_esportazioni(director, tmp_path):
    """Nessun export valido per un derivato obsoleto: la copia non ne ha nessuno."""
    from kora_studio.config import EXPORTS_DIR, PROJECTS_DIR

    pid, _ = _progetto_con_derivati(director, tmp_path)
    esito = director.duplica_progetto(pid)
    copia_id = esito["project_id"]

    # un export del sorgente esiste: non deve diventare l'export della copia
    export_sorgente = EXPORTS_DIR / pid / f"{pid}_reel_final.mp4"
    export_sorgente.parent.mkdir(parents=True, exist_ok=True)
    export_sorgente.write_bytes(b"\x00" * 4096)

    assert not (EXPORTS_DIR / copia_id).exists(), "la copia nasce senza cartella di export"
    assert not (PROJECTS_DIR / copia_id / "exports").exists()
    assert esito["derivati_invalidati"], "la copia dichiara i derivati invalidati"
    assert esito["registro_derivati"].endswith("derivati_invalidati.json")
