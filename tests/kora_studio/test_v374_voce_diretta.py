"""3.7.4 — Voice Director: regia dopo il Reel, senza sorprese economiche.

Tre regole, una prova ciascuna:

1. rigenerare **senza conferma** non chiama nessuno e dice quanto costerebbe;
2. le varianti non si sovrascrivono: si ascoltano e si sceglie (nessuna sintesi);
3. la firma istituzionale è in sola lettura: il Voice Director non la tocca mai.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kora_studio.agents import voce_diretta
RADICE_TEST = Path(__file__).resolve().parents[2]


class _Esito:
    """Quello che il client vero restituisce: percorso del file e uso della cache."""

    def __init__(self, percorso: Path, da_cache: bool = False) -> None:
        self.percorso = percorso
        self.da_cache = da_cache


class _ClientFinto:
    """Un motore TTS che risponde senza rete — e conta le chiamate a pagamento."""

    def __init__(self) -> None:
        self.chiamate = 0
        self.testi: list[str] = []

    def sintetizza(self, testo: str, destinazione, **opzioni) -> _Esito:
        self.chiamate += 1
        self.testi.append(testo)
        destinazione = Path(destinazione)
        destinazione.parent.mkdir(parents=True, exist_ok=True)
        # un MP3 finto ma con un contenuto diverso per ogni testo: le varianti
        # devono poter essere distinte dal loro sha256
        destinazione.write_bytes(b"ID3" + testo.encode("utf-8") + b"|" + str(opzioni.get("speed")).encode())
        return _Esito(destinazione)


def _scena(numero: int, testo: str, frames: int = 75):
    from kora_studio.db.models import StoryboardScene

    inizio = (numero - 1) * frames
    return StoryboardScene(
        scene_number=numero,
        start_frame=inizio,
        end_frame=inizio + frames,
        duration_frames=frames,
        start_sec=inizio / 25,
        end_sec=(inizio + frames) / 25,
        duration_sec=frames / 25,
        narrative_goal=f"Scena {numero}",
        spoken_text=testo,
    )


@pytest.fixture()
def progetto_con_scene(isolated_env):
    from kora_studio.agents.director import KoraDirector

    director = KoraDirector()
    pid = director.create_project(title="Voce 3.7.4", theme="cucina")["id"]
    scene = [
        _scena(1, "Il vento attraversa il pergolato e resta."),
        _scena(2, "La luce di novembre sfiora le pietre."),
        _scena(3, "Nessuno parla, e va bene così."),
    ]
    director._persist_scenes(pid, scene, reason="test 3.7.4")
    return director, pid


def test_la_regia_si_salva_senza_chiamare_il_motore(progetto_con_scene):
    director, pid = progetto_con_scene
    prima = voce_diretta.stato(director, pid)
    esito = voce_diretta.salva(
        director,
        pid,
        {"velocita": 0.9, "emozione": "calmo", "pronuncia": {"KORA": "Kòra"}},
    )
    assert esito["ok"] is True
    assert esito["chiamate_api"] == 0
    stato = voce_diretta.stato(director, pid)
    assert stato["configurazione"]["velocita"] == pytest.approx(0.9)
    assert stato["configurazione"]["emozione"] == "calmo"
    assert stato["configurazione"]["pronuncia"]["KORA"] == "Kòra"
    assert stato["totale"]["segmenti"] == prima["totale"]["segmenti"]


def test_la_velocita_fuori_scala_viene_riportata_nei_limiti(progetto_con_scene):
    director, pid = progetto_con_scene
    voce_diretta.salva(director, pid, {"velocita": 4.2})
    stato = voce_diretta.stato(director, pid)
    assert stato["configurazione"]["velocita"] <= voce_diretta.VELOCITA_MAX


def test_senza_conferma_non_parte_nessuna_sintesi(progetto_con_scene):
    director, pid = progetto_con_scene
    client = _ClientFinto()
    esito = voce_diretta.rigenera_segmento(director, pid, 1, conferma=False, client=client)
    assert esito["richiede_conferma"] is True
    assert esito["chiamate_api"] == 0
    assert client.chiamate == 0
    assert esito["stima"]["caratteri"] > 0
    assert esito["stima"]["costo_stimato_eur"] >= 0


def test_con_la_conferma_si_crea_una_variante_e_si_ricompone(progetto_con_scene):
    director, pid = progetto_con_scene
    client = _ClientFinto()
    esito = voce_diretta.rigenera_segmento(director, pid, 1, conferma=True, client=client)
    assert esito["ok"] is True
    assert client.chiamate == 1
    assert len(esito["varianti"]) == 1

    # una seconda variante non cancella la prima: si aggiunge
    secondo = voce_diretta.rigenera_segmento(
        director, pid, 1, conferma=True, testo="Un testo diverso per la stessa scena", client=client
    )
    assert secondo["ok"] is True
    assert len(secondo["varianti"]) == 2
    attive = [v for v in secondo["varianti"] if v["attiva"]]
    assert len(attive) == 1, "una sola variante può essere quella attiva"
    # la variante attiva è la più recente
    assert attive[0]["file"] == secondo["file"]


def test_scegliere_una_variante_non_costa_niente(progetto_con_scene):
    director, pid = progetto_con_scene
    client = _ClientFinto()
    primo = voce_diretta.rigenera_segmento(director, pid, 1, conferma=True, client=client)
    secondo = voce_diretta.rigenera_segmento(director, pid, 1, conferma=True, client=client)
    chiamate_prima = client.chiamate
    vecchia = next(v for v in secondo["varianti"] if not v["attiva"] if v["file"] in [p["file"] for p in primo["varianti"]])
    esito = voce_diretta.scegli_variante(director, pid, 1, vecchia["file"])
    assert esito["ok"] is True
    assert client.chiamate == chiamate_prima, "scegliere non deve sintetizzare"


def test_il_confronto_elenca_le_varianti_per_scena(progetto_con_scene):
    director, pid = progetto_con_scene
    client = _ClientFinto()
    voce_diretta.rigenera_segmento(director, pid, 1, conferma=True, client=client)
    esito = voce_diretta.confronto(director, pid)
    assert esito["ok"] is True
    assert esito["segmenti"]
    assert any(segmento["varianti"] for segmento in esito["segmenti"])


def test_la_firma_istituzionale_non_viene_mai_toccata(progetto_con_scene):
    """Il Voice Director legge la firma e basta: nessun ramo la rigenera."""
    director, pid = progetto_con_scene
    sorgente = (RADICE_TEST / "kora_studio" / "agents/voce_diretta.py").read_text(encoding="utf-8")
    # la firma si importa in sola lettura, e non si chiamano funzioni che la scrivono
    for vietato in ("sintetizza_firma", "costruisci(", "approva_variante", "importa("):
        assert vietato not in sorgente, f"{vietato} scriverebbe la firma dal Voice Director"


def test_un_progetto_senza_storyboard_lo_dice_con_chiarezza(isolated_env):
    from kora_studio.agents.director import KoraDirector

    director = KoraDirector()
    pid = director.create_project(title="Senza scene", theme="cucina")["id"]
    with pytest.raises(ValueError) as errore:
        voce_diretta.stato(director, pid)
    assert "storyboard" in str(errore.value).lower()


def test_il_pannello_chiede_conferma_prima_di_spendere():
    sorgente = (RADICE_TEST / "kora_studio" / "frontend/src/components/VoiceDirectorPanel.tsx").read_text(encoding="utf-8")
    assert "conferma: false" in sorgente
    assert "conferma: true" in sorgente
    assert "data-kora-conferma" in sorgente
