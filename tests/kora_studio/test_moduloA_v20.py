"""Modulo A · V20 — revisioni solo quando cambia qualcosa, e salvataggi che lo dicono.

Prima della 3.7.5.3 ogni salvataggio creava una revisione, anche a contenuto
identico: «torna alla revisione precedente» non tornava da nessuna parte e
l'archivio si riempiva di voci indistinguibili. Qui si verifica la guardia
sull'impronta dei contenuti e il feedback che il salvataggio porta con sé.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from kora_studio.agents.director import KoraDirector
from kora_studio.db.database import Database
from kora_studio.db.models import ProductionMode, StoryboardScene


def _scena(numero: int, durata: float) -> StoryboardScene:
    frame = int(round(durata * 25))
    return StoryboardScene(
        scene_number=numero,
        start_frame=0,
        end_frame=frame,
        duration_frames=frame,
        start_sec=0.0,
        end_sec=durata,
        duration_sec=durata,
        narrative_goal="prova",
        spoken_text="testo",
    )


@pytest.fixture()
def director(tmp_path: Path) -> KoraDirector:
    db = Database(tmp_path / "kora.db")
    return KoraDirector(db=db)


def _progetto(director: KoraDirector) -> str:
    progetto = director.create_project(
        title="Prova revisioni",
        theme="Mare",
        mode="theme",
        production_mode=ProductionMode.GUIDATA.value,
        voice_id="brando",
        target_duration_sec=5.0,
        preferences={},
        prebuilt_scenes=[_scena(1, 5.0)],
    )
    return progetto["id"]


def test_un_salvataggio_identico_non_crea_una_revisione(director: KoraDirector) -> None:
    identificativo = _progetto(director)
    prima = director.get_project(identificativo)["current_version"]

    identica = director.save_project_snapshot(identificativo, "salvataggio senza modifiche", "test")
    assert identica == prima, "nessuna revisione nuova quando il contenuto è identico"
    assert director.ultimo_salvataggio()["creata"] is False
    assert "identico" in director.ultimo_salvataggio()["motivo"]
    assert len(director.get_project_versions(identificativo)) == 1


def test_una_modifica_crea_una_revisione_nuova(director: KoraDirector) -> None:
    identificativo = _progetto(director)
    prima = director.get_project(identificativo)["current_version"]
    director.salva_preferenze(identificativo, {"senza_audio": True}, "test")
    progetto = director.get_project(identificativo)
    assert progetto["current_version"] > prima
    assert len(director.get_project_versions(identificativo)) >= 2
    # e un salvataggio identico, subito dopo, non aggiunge nulla
    duplicata = director.save_project_snapshot(identificativo, "di nuovo", "test")
    assert duplicata == progetto["current_version"]
    assert director.ultimo_salvataggio()["creata"] is False


def test_la_forzatura_resta_un_atto_esplicito(director: KoraDirector) -> None:
    identificativo = _progetto(director)
    prima = director.get_project(identificativo)["current_version"]
    senza_forza = director.save_project_snapshot(identificativo, "identico", "test")
    assert senza_forza == prima
    revisione = director.save_project_snapshot(
        identificativo, "produzione completata", "ExportManager", forza=True
    )
    assert revisione > prima
    assert director.ultimo_salvataggio()["creata"] is True


def test_i_campi_volatili_non_contano(director: KoraDirector) -> None:
    identificativo = _progetto(director)
    progetto = director.get_project(identificativo)
    impronta = director._impronta_contenuto(progetto)
    diverso = {**progetto, "updated_at": "2999-01-01T00:00:00Z", "current_version": 99}
    assert director._impronta_contenuto(diverso) == impronta


def test_il_salvataggio_del_mixer_riporta_la_revisione(director: KoraDirector) -> None:
    from kora_studio.agents import mixer

    identificativo = _progetto(director)
    esito = mixer.salva(director, identificativo, {"tracce": {"voce": {"volume": 0.5}}})
    assert esito["ok"] is True
    assert "revisione" in esito
    assert esito["revisione"].get("creata") is True
    assert esito["revisione"].get("revisione")


def test_il_salvataggio_ripetuto_del_mixer_non_duplica_la_revisione(director: KoraDirector) -> None:
    from kora_studio.agents import mixer

    identificativo = _progetto(director)
    primo = mixer.salva(director, identificativo, {"tracce": {"voce": {"volume": 0.5}}})
    secondo = mixer.salva(director, identificativo, {"tracce": {"voce": {"volume": 0.5}}})
    assert primo["revisione"]["creata"] is True
    assert secondo["revisione"]["creata"] is False
    assert secondo["revisione"]["revisione"] == primo["revisione"]["revisione"]
