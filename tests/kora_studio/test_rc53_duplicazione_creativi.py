"""RC 3.7.5.3-consolidato — A-RC3-B: i testi creativi seguono la copia.

Nel collaudo reale (2026-12-26, Mac Intel) la duplicazione del progetto si è
fermata perché i riferimenti creativi (PNG degli overlay testuali) puntavano a
`<sorgente>/subtitles/…` o a `<sorgente>/preview/subtitles/…`, e `subtitles/` è
un derivato che NON si copia: il gemello nella copia non esisteva, e l'operatore
ha dovuto eseguire a mano la copia `preview/subtitles/` → `subtitles/`.

Qui si verifica che la duplicazione lo faccia da sé, in modo verificabile:
* il riferimento a `preview/subtitles/*.png` viene classificato come testo
  creativo e riscritto sul gemello che la copia eredita (preview non è un
  derivato);
* il riferimento a `subtitles/*.png` viene materializzato copiando il file
  creativo dal sorgente, con verifica byte per byte;
* se il creativo non c'è da nessuna delle due parti, la copia fallisce ancora
  in modo esplicito (mai un riferimento pendente silenzioso).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest


def _seme_sorgente(isolated_env, project_id: str) -> dict:
    from kora_studio.config import PROJECTS_DIR

    proj_dir = PROJECTS_DIR / project_id
    (proj_dir / "scene_cache").mkdir(parents=True, exist_ok=True)
    (proj_dir / "subtitles" / "piano" / "s01" / "elementi").mkdir(parents=True, exist_ok=True)
    (proj_dir / "preview" / "subtitles" / "piano" / "s02").mkdir(parents=True, exist_ok=True)
    # il creativo reale: un PNG di testo del sorgente
    png = b"\x89PNG\r\n\x1a\n" + b"KORA-testo-creativo" * 16
    testo_png = proj_dir / "subtitles" / "piano" / "s01" / "elementi" / "testo.png"
    testo_png.write_bytes(png)
    preview_png = proj_dir / "preview" / "subtitles" / "piano" / "s02" / "elementi" / "titolo.png"
    preview_png.parent.mkdir(parents=True, exist_ok=True)
    preview_png.write_bytes(png)
    radice = str(PROJECTS_DIR)
    return {
        "edit_plan": {
            "output_mp4": f"{radice}/{project_id}/exports/reel.mp4",
            "overlay": f"{radice}/{project_id}/subtitles/piano/s01/elementi/testo.png",
            "overlay_preview": f"{radice}/{project_id}/preview/subtitles/piano/s02/elementi/titolo.png",
        },
        "audio_plan": {},
        "preferences": {},
    }


@pytest.fixture()
def progetto_sorgente(isolated_env):
    import json as _json

    from kora_studio.db.database import Database, utcnow_iso
    from kora_studio.config import PROJECTS_DIR

    db_path = Path(isolated_env["db_path"])
    db = Database(db_path)
    src = "prj_creativo"
    dati = _seme_sorgente(isolated_env, src)

    with db.session() as conn:
        conn.execute(
            "INSERT INTO projects (id, title, theme, mode, preset, production_mode, voice_id, fps,"
            " target_duration_sec, total_frames, status, current_version, concept_json, storyboard_json,"
            " edit_plan_json, audio_plan_json, qc_report_json, export_bundle_json, preferences_json,"
            " output_video_path, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                src, "Sorgente testi creativi", "tema", "reel", "cinematic_identity", "AUTO",
                "brando", 25, 20.0, 500, "Pronto", 1, "{}", "[]",
                _json.dumps(dati["edit_plan"], ensure_ascii=False),
                _json.dumps(dati["audio_plan"], ensure_ascii=False),
                "{}", "{}", _json.dumps(dati["preferences"], ensure_ascii=False),
                None, utcnow_iso(), utcnow_iso(),
            ],
        )
    yield src, db


def test_la_copia_materializza_i_testi_creativi_senza_intervento_umano(progetto_sorgente, isolated_env):
    import json as _json

    from kora_studio.agents.director import KoraDirector
    from kora_studio.config import PROJECTS_DIR

    src, db = progetto_sorgente
    director = KoraDirector(db=db)
    risultato = director.duplica_progetto(src, titolo="copia testi")
    nuovo = risultato["project_id"]
    copia_dir = PROJECTS_DIR / nuovo

    # 1. il testo creativo del piano è stato copiato nella copia, byte per byte
    gemello = copia_dir / "subtitles" / "piano" / "s01" / "elementi" / "testo.png"
    assert gemello.is_file(), "il creativo del render viene materializzato nella copia"
    assert gemello.read_bytes() == (PROJECTS_DIR / src / "subtitles" / "piano" / "s01" / "elementi" / "testo.png").read_bytes()

    # 2. l'overlay della preview punta al gemello della copia (preview non è derivato)
    gemello_preview = copia_dir / "preview" / "subtitles" / "piano" / "s02" / "elementi" / "titolo.png"
    assert gemello_preview.is_file()

    copia = director.get_project(nuovo)
    testo_piano = _json.dumps(copia["edit_plan"])
    radice_nuova = str(PROJECTS_DIR / nuovo)
    radice_sorgente = str(PROJECTS_DIR / src)
    assert f"{radice_nuova}/subtitles/piano/s01/elementi/testo.png" in testo_piano
    assert f"{radice_nuova}/preview/subtitles/piano/s02/elementi/titolo.png" in testo_piano
    assert f"{radice_sorgente}/subtitles/" not in testo_piano
    assert f"{radice_sorgente}/preview/" not in testo_piano

    # 3. il rapporto dichiara la copia del creativo
    rapporto = _json.loads((copia_dir / "riderivazione_riferimenti.json").read_text(encoding="utf-8"))
    copiati = rapporto["creativi_copiati"]
    assert rapporto["ok"] is True
    assert any(v["a"].endswith("subtitles/piano/s01/elementi/testo.png") for v in copiati)
    for voce in copiati:
        assert voce["byte"] > 0 and len(voce["sha256"]) == 64

    # 4. i derivati restano fuori (il creativo è stato rimesso dentro apposta)
    registro = _json.loads((copia_dir / "derivati_invalidati.json").read_text(encoding="utf-8"))
    derivati = {voce["derivato"] for voce in registro["derivati"]}
    assert "subtitles" in derivati  # la cartella derivata non passa MAI alla copia
    assert (copia_dir / "subtitles").is_dir()  # i soli creativi referenziati, rimessi apposta


def test_creativo_assente_nel_sorgente_resta_un_fallimento_esplicito(progetto_sorgente, isolated_env):
    import json as _json

    from kora_studio.agents.director import KoraDirector

    src, db = progetto_sorgente
    with db.session() as conn:
        piano = _json.loads(conn.execute("SELECT edit_plan_json FROM projects WHERE id = ?", (src,)).fetchone()[0])
        piano["overlay"] = piano["overlay"].replace("testo.png", "inesistente.png")
        conn.execute("UPDATE projects SET edit_plan_json = ? WHERE id = ?", (_json.dumps(piano), src))

    director = KoraDirector(db=db)
    with pytest.raises(RuntimeError) as excinfo:
        director.duplica_progetto(src, titolo="copia fallita")
    assert "non verificabili" in str(excinfo.value)
    assert "inesistente.png" in str(excinfo.value)
