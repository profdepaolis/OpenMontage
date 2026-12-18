"""3.7.5 — consolidamento: stato persistente, versione unica, backup, rollback.

Queste prove verificano **comportamenti**, non la presenza di moduli o di campi:

* mutare il `reel_spec` archiviato non cambia nessuna decisione (isolamento);
* la materializzazione non sovrascrive una scelta già presa;
* la migrazione materializza le impostazioni di un progetto vecchio;
* il backup è consistente e verificato, e una manomissione si vede;
* la migrazione rifiuta di applicarsi se il progetto è cambiato dopo il dry-run;
* il rollback rimette il progetto com'era **senza perdere revisioni**;
* la versione è una sola, e i punti non Python la seguono.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from kora_studio import manutenzione, versione
from kora_studio.agents import migrazione_testi, piano_composizione, preferenze, render_state

FIXTURE = Path(__file__).parent / "fixtures" / "prj_5a32d5e07a_estratto.json"
REPO = Path(__file__).resolve().parents[2]


def _progetto() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))["project"]


def _normalizzato() -> dict:
    """Il `reel_spec` del progetto reale: la sorgente iniziale dei valori."""
    return _progetto()["preferences"]["reel_spec"]


def _db_con_progetto(percorso: Path, progetto: dict, revisione: int = 61) -> Path:
    from kora_studio.db.database import Database

    Database(percorso)
    conn = sqlite3.connect(str(percorso))
    try:
        conn.execute(
            "INSERT INTO projects (id, title, theme, mode, preset, production_mode, status, storyboard_json,"
            " preferences_json, current_version, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'), datetime('now'))",
            (
                progetto["id"],
                progetto.get("title") or "Prova",
                "cucina",
                "theme",
                "cinematic_identity",
                "auto",
                "bozza",
                json.dumps(progetto["storyboard"], ensure_ascii=False),
                json.dumps(progetto["preferences"], ensure_ascii=False),
                revisione,
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return percorso


def _db_di_prova(percorso: Path) -> Path:
    from kora_studio.db.database import Database

    Database(percorso)
    return percorso


# --------------------------------------------------------------------------- #
# 1. stato persistente
# --------------------------------------------------------------------------- #
def test_lo_stato_iniziale_conserva_tutte_le_impostazioni():
    progetto = _progetto()
    prefs = piano_composizione.materializza_stato_iniziale(
        progetto["preferences"], progetto["preferences"]["reel_spec"]
    )
    mancanti = piano_composizione.stato_iniziale(prefs)["mancanti"]
    assert mancanti == [], mancanti
    for chiave in piano_composizione.CHIAVI_INIZIALI:
        assert piano_composizione._valore_presente(prefs, chiave), chiave
    assert prefs["firma_vocale"]["abilitata"] is True
    assert prefs["outro_testi"]["dissolvenza_finale_sec"] is not None


def test_la_materializzazione_non_sovrascrive_una_decisione():
    deciso = {"firma_vocale": {"abilitata": False}, "caption_style": "none"}
    prefs = piano_composizione.materializza_stato_iniziale(deciso, _normalizzato())
    assert prefs["firma_vocale"] == {"abilitata": False}
    assert prefs["caption_style"] == "none"
    # e resta idempotente: una seconda passata non cambia l'impronta
    ancora = piano_composizione.materializza_stato_iniziale(prefs, _normalizzato())
    assert piano_composizione.stato_iniziale(ancora)["impronta"] == piano_composizione.stato_iniziale(prefs)["impronta"]


def test_mutare_il_reel_spec_archiviato_non_cambia_le_decisioni():
    progetto = _progetto()
    prefs = piano_composizione.materializza_stato_iniziale(progetto["preferences"], _normalizzato())
    base = {**progetto, "preferences": prefs}

    mutato = json.loads(json.dumps(base))
    mutato["preferences"]["reel_spec"] = {
        "firma_vocale": {"abilitata": False},
        "musica": {"id": "un-altra-traccia"},
        "testi_contrasto": {"automatico": False, "rapporto_minimo": 21},
        "voce": {"profilo": "tiziana"},
        "ambienti": {"tuono": 0.9},
    }

    assert preferenze.firma(mutato["preferences"]) == preferenze.firma(base["preferences"])
    assert preferenze.risolvi(mutato)["testi"] == preferenze.risolvi(base)["testi"]
    assert render_state.opzioni_outro_da_progetto(mutato) == render_state.opzioni_outro_da_progetto(base)


def test_la_migrazione_materializza_lo_stato_di_un_progetto_vecchio(tmp_path):
    progetto = _progetto()
    prefs_prima = progetto["preferences"]
    assert "firma_vocale" not in prefs_prima  # progetto vecchio: solo reel_spec

    backup = migrazione_testi.backup_verificato(progetto, tmp_path / "backup")
    esito = migrazione_testi.migra(progetto, applica=True, revisione=61, backup=backup)
    prefs_dopo = esito["progetto"]["preferences"]

    assert prefs_dopo["firma_vocale"]["abilitata"] is True
    assert piano_composizione.stato_iniziale(prefs_dopo)["mancanti"] == []
    assert any(e["azione"] == "stato_iniziale_materializzato" for e in esito["eventi"])
    # il JSON storico resta archiviato: non si cancella nulla
    assert prefs_dopo["reel_spec"]


def test_dopo_la_migrazione_il_reel_spec_non_decide_piu(tmp_path):
    progetto = _progetto()
    backup = migrazione_testi.backup_verificato(progetto, tmp_path / "backup")
    migrato = migrazione_testi.migra(progetto, applica=True, revisione=61, backup=backup)["progetto"]
    mutato = json.loads(json.dumps(migrato))
    mutato["preferences"]["reel_spec"]["firma_vocale"] = {"abilitata": False}
    mutato["preferences"]["reel_spec"]["testi_contrasto"] = {"rapporto_minimo": 21}
    assert preferenze.firma(mutato["preferences"])["abilitata"] is True
    assert preferenze.risolvi(mutato)["testi"] == preferenze.risolvi(migrato)["testi"]


# --------------------------------------------------------------------------- #
# 2. versione: una sola fonte
# --------------------------------------------------------------------------- #
def test_la_versione_e_una_sola_in_tutto_il_progetto():
    import kora_studio

    assert kora_studio.__version__ == versione.VERSIONE
    assert piano_composizione.VERSIONE == versione.VERSIONE
    assert piano_composizione.PROTOCOLLO == versione.PROTOCOLLO_PEC

    pacchetto = json.loads((REPO / "kora_studio" / "frontend" / "package.json").read_text(encoding="utf-8"))
    assert pacchetto["version"] == versione.VERSIONE

    installer = (REPO / "kora_studio" / "installer" / "VERSIONE").read_text(encoding="utf-8").strip()
    assert installer == versione.VERSIONE

    sorgente = (REPO / "kora_studio" / "api" / "app.py").read_text(encoding="utf-8")
    assert "version=_VERSIONE" in sorgente


def test_la_versione_e_esposta_dal_backend(tmp_path):
    from fastapi.testclient import TestClient

    from kora_studio.api import app as modulo

    client = TestClient(modulo.app)
    assert client.get("/openapi.json").json()["info"]["version"] == versione.VERSIONE


# --------------------------------------------------------------------------- #
# 3. backup
# --------------------------------------------------------------------------- #
def test_il_backup_del_database_e_consistente_e_verificato(tmp_path):
    db = _db_di_prova(tmp_path / "kora.db")
    esito = manutenzione.backup_completo(percorso_db=db, directory=tmp_path / "backup", cartelle={}, file={})
    assert esito["verificato"] is True
    assert esito["manifest"]["database"]["integrity_check"] == "ok"
    assert manutenzione.verifica_backup(tmp_path / "backup")["ok"] is True


def test_un_backup_manomesso_non_passa_la_verifica(tmp_path):
    db = _db_di_prova(tmp_path / "kora.db")
    manutenzione.backup_completo(percorso_db=db, directory=tmp_path / "backup", cartelle={}, file={})
    copia = tmp_path / "backup" / "kora_studio.db"
    dati = bytearray(copia.read_bytes())
    dati[-100] = (dati[-100] + 1) % 256
    copia.write_bytes(bytes(dati))
    verifica = manutenzione.verifica_backup(tmp_path / "backup")
    assert verifica["ok"] is False
    assert any("database" in p for p in verifica["problemi"])


def test_il_backup_copia_anche_i_progetti_su_disco(tmp_path):
    db = _db_di_prova(tmp_path / "kora.db")
    progetti = tmp_path / "projects" / "prj_x"
    progetti.mkdir(parents=True)
    (progetti / "render.json").write_text('{"ok": true}', encoding="utf-8")
    esito = manutenzione.backup_completo(
        percorso_db=db, directory=tmp_path / "backup", cartelle={"projects": tmp_path / "projects"}, file={}
    )
    assert esito["manifest"]["cartelle"]["projects"]["file"] == 1
    assert (tmp_path / "backup" / "projects" / "prj_x" / "render.json").is_file()
    assert manutenzione.verifica_backup(tmp_path / "backup")["ok"] is True


# --------------------------------------------------------------------------- #
# 4. migrazione con guardie, e rollback
# --------------------------------------------------------------------------- #
def test_il_dry_run_non_scrive(tmp_path):
    progetto = {**_progetto(), "id": "prj_prova", "title": "Prova"}
    db = _db_con_progetto(tmp_path / "kora.db", progetto)
    prima = manutenzione.leggi_progetto(db, "prj_prova")
    piano = manutenzione.piano_migrazione(db, "prj_prova")
    dopo = manutenzione.leggi_progetto(db, "prj_prova")
    assert piano["revisione"] == 61 and piano["impronta"]
    assert piano["piano"]["scene_da_migrare"] == [1, 2, 3, 4, 5, 6, 7]
    assert piano["scrive"] is False
    assert prima == dopo


def test_la_migrazione_si_rifiuta_se_il_progetto_e_cambiato(tmp_path):
    progetto = {**_progetto(), "id": "prj_prova", "title": "Prova"}
    db = _db_con_progetto(tmp_path / "kora.db", progetto)
    manutenzione.backup_completo(percorso_db=db, directory=tmp_path / "backup", cartelle={}, file={})
    piano = manutenzione.piano_migrazione(db, "prj_prova")
    conn = sqlite3.connect(str(db))
    conn.execute("UPDATE projects SET current_version = 62 WHERE id = 'prj_prova'")
    conn.commit()
    conn.close()

    with pytest.raises(migrazione_testi.ConflittoRevisione):
        manutenzione.applica_migrazione(
            percorso_db=db,
            project_id="prj_prova",
            giornale=tmp_path / "g.jsonl",
            backup={"percorso": str(tmp_path / "backup"), "verificato": True},
            revisione_attesa=piano["revisione"],
            impronta_attesa=piano["impronta"],
        )
    assert manutenzione.leggi_progetto(db, "prj_prova")["current_version"] == 62
    assert not (tmp_path / "g.jsonl").is_file()  # nessuna scrittura, nemmeno il giornale


def test_la_migrazione_scrive_una_revisione_e_il_rollback_non_le_perde(tmp_path):
    progetto = {**_progetto(), "id": "prj_prova", "title": "Prova"}
    db = _db_con_progetto(tmp_path / "kora.db", progetto)
    manutenzione.backup_completo(percorso_db=db, directory=tmp_path / "backup", cartelle={}, file={})
    piano = manutenzione.piano_migrazione(db, "prj_prova")

    esito = manutenzione.applica_migrazione(
        percorso_db=db,
        project_id="prj_prova",
        giornale=tmp_path / "g.jsonl",
        backup={"percorso": str(tmp_path / "backup"), "verificato": True},
        revisione_attesa=piano["revisione"],
        impronta_attesa=piano["impronta"],
    )
    assert esito["revisione_partenza"] == 61 and esito["revisione_nuova"] == 62
    migrato = manutenzione.leggi_progetto(db, "prj_prova")
    assert piano_composizione.stato_iniziale(migrato["preferences"])["mancanti"] == []

    ritorno = manutenzione.rollback(
        percorso_db=db, project_id="prj_prova", backup=tmp_path / "backup", giornale=tmp_path / "g.jsonl"
    )
    assert ritorno["ripristinato"] is True and ritorno["revisioni_conservate"] is True
    versioni = [r["version"] for r in manutenzione.revisioni(db, "prj_prova")["revisioni"]]
    assert 62 in versioni and ritorno["revisione_dopo"] in versioni
    ripristinato = manutenzione.leggi_progetto(db, "prj_prova")
    assert "firma_vocale" not in (ripristinato["preferences"] or {})  # com'era prima


def test_il_rollback_rifiuta_un_backup_non_integro(tmp_path):
    progetto = {**_progetto(), "id": "prj_prova", "title": "Prova"}
    db = _db_con_progetto(tmp_path / "kora.db", progetto)
    manutenzione.backup_completo(percorso_db=db, directory=tmp_path / "backup", cartelle={}, file={})
    copia = tmp_path / "backup" / "kora_studio.db"
    dati = bytearray(copia.read_bytes())
    dati[-80] = (dati[-80] + 7) % 256
    copia.write_bytes(bytes(dati))
    with pytest.raises(PermissionError):
        manutenzione.rollback(percorso_db=db, project_id="prj_prova", backup=tmp_path / "backup")
