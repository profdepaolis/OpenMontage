"""Fase 0-ter · V11 — un solo resolver per tutti i consumatori operativi.

Il difetto che questi test chiudono (R1 della consegna 0-bis): Mixer, Director,
piano di composizione, render e impronte risolvevano la firma per conto proprio,
chiamando ``sonic_signature.risolvi_per_reel`` con il solo ``config``. Se quel
percorso falliva, il Mixer inghiottiva l'errore e lasciava credere che la firma
fosse montata.

Su `a68ac49` (PRE) questi test falliscono: il resolver canonico non veniva
chiamato affatto e la facciata storica risolveva da sola.
"""

from __future__ import annotations

import ast
import pathlib

import pytest

RADICE = pathlib.Path(__file__).resolve().parents[2]

CONSUMATORI = {
    "mixer": RADICE / "kora_studio/agents/mixer.py",
    "director": RADICE / "kora_studio/agents/director.py",
    "production_json": RADICE / "kora_studio/agents/production_json.py",
    "render_state": RADICE / "kora_studio/agents/render_state.py",
    "collaudo_teaser": RADICE / "tools/collaudo_teaser_originale.py",
}


def _sorgente(nome: str) -> str:
    return CONSUMATORI[nome].read_text(encoding="utf-8")


# --------------------------------------------------------------------------- #
# 1-2. la risoluzione passa da un solo punto
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("nome", sorted(k for k in CONSUMATORI if k != "collaudo_teaser"))
def test_nessun_consumatore_risolve_da_solo(nome: str) -> None:
    """Nessun percorso operativo chiama più la risoluzione storica."""
    assert "sonic_signature.risolvi_per_reel" not in _sorgente(nome)


@pytest.mark.parametrize("nome", ["mixer", "director", "production_json", "render_state"])
def test_i_consumatori_usano_il_resolver_canonico(nome: str) -> None:
    sorgente = _sorgente(nome)
    assert "firma_resolver" in sorgente
    assert "risolvi_per_reel" in sorgente


def test_la_facciata_storica_delega_e_lo_dichiara() -> None:
    from kora_studio.agents import sonic_signature

    spenta = sonic_signature.risolvi_per_reel({"abilitata": False})
    assert spenta["deprecato"] is True
    assert spenta["contratto"] == "kora-firma-risoluzione/1"
    assert spenta["montabile"] is False
    assert spenta["chiamate_api"] == 0


# --------------------------------------------------------------------------- #
# 3. il Mixer riceve la decisione intera e non nasconde gli errori
# --------------------------------------------------------------------------- #


class _SoundDesigner:
    def plan_audio(self, **kwargs):
        return {"firma": kwargs.get("firma"), "musica": {}, "tracce": {}}


class _Director:
    vault = None
    sound_designer = _SoundDesigner()

    def _project_scenes(self, project_id):
        progetto = {
            "id": project_id,
            "preferences": {"firma_vocale": {"stato": "attiva"}},
            "preset": "cinematic_identity",
        }
        return progetto, []


def test_il_mixer_passa_al_resolver_la_decisione_non_solo_il_config(monkeypatch) -> None:
    from kora_studio.agents import mixer
    from kora_studio.core import firma_resolver

    ricevuto: dict = {}

    def finto(decisione, *, base=None, client=None):
        ricevuto.update(decisione or {})
        return {
            "contratto": "kora-firma-risoluzione/1",
            "richiesta": True,
            "montabile": True,
            "riuso": True,
            "file": "/tmp/firma.wav",
            "durata_sec": 2.586,
            "chiamate_api": 0,
            "sha256": "a" * 64,
            "sha256_verificato": True,
            "posizione": "outro",
            "bloccato": False,
            "blocco": None,
        }

    monkeypatch.setattr(firma_resolver, "risolvi_per_reel", finto)
    _, piano, _ = mixer._piano_progetto(_Director(), "prj_test")
    assert ricevuto.get("richiesta") is True, "al resolver arriva la decisione, non il solo config"
    assert isinstance(ricevuto.get("config"), dict)
    assert piano["firma"]["montabile"] is True
    assert piano["firma"]["montabile"] is True and piano["firma"]["riuso"] is True
    assert piano["firma"]["sha256_verificato"] is True


def test_il_mixer_dichiara_un_resolver_rotto_invece_di_tacere(monkeypatch) -> None:
    from kora_studio.agents import mixer
    from kora_studio.core import firma_resolver

    def rotto(*_args, **_kwargs):
        raise RuntimeError("resolver non disponibile")

    monkeypatch.setattr(firma_resolver, "risolvi_per_reel", rotto)
    _, piano, _ = mixer._piano_progetto(_Director(), "prj_test")
    firma = piano["firma"]
    assert firma["montabile"] is False
    assert firma["bloccato"] is True
    assert "resolver non disponibile" in firma["errore"]
    assert "ripiego" in firma["motivo"]


# --------------------------------------------------------------------------- #
# 4. il Director chiede la risoluzione alla decisione, non al config
# --------------------------------------------------------------------------- #


def test_il_director_passa_al_resolver_la_decisione(monkeypatch) -> None:
    from kora_studio.agents.director import KoraDirector
    from kora_studio.core import firma_resolver

    ricevuto: dict = {}

    def finto(decisione, *, base=None, client=None):
        ricevuto.update(decisione or {})
        return {
            "contratto": "kora-firma-risoluzione/1",
            "protocollo": firma_resolver.PROTOCOLLO,
            "montabile": True,
            "file": "/tmp/firma.wav",
            "durata_sec": 2.586,
            "chiamate_api": 0,
            "sha256": "b" * 64,
            "sha256_atteso": "b" * 64,
            "sha256_verificato": True,
            "posizione": "outro",
            "bloccato": False,
            "blocco": None,
            "coerenza_brand": {"ok": True},
        }

    monkeypatch.setattr(firma_resolver, "risolvi_per_reel", finto)

    class _Scena:
        is_outro = True
        start_sec = 12.0

    firma = KoraDirector.firma_per_piano(
        None, {"preferences": {"firma_vocale": {"stato": "attiva"}}}, [_Scena()], 17.0
    )
    assert ricevuto.get("abilitata") is True, "arriva la decisione intera, non il config"
    assert "config" in ricevuto
    assert firma["montabile"] is True
    assert firma["sha256_verificato"] is True
    assert firma["integrita"] is True
    assert firma["chiamate_api"] == 0


# --------------------------------------------------------------------------- #
# 5. la verifica Hash non si può spegnere dai consumatori
# --------------------------------------------------------------------------- #


def test_i_consumatori_non_chiamano_la_verifica_di_integrita_per_conto_proprio() -> None:
    """La verifica dell'hash è del resolver: un secondo controllo sarebbe un secondo verdetto."""
    for nome in ("mixer", "director", "production_json"):
        assert "verifica_integrita" not in _sorgente(nome)


def test_il_modulo_del_resolver_non_importa_generazione() -> None:
    """Il resolver non deve poter sintetizzare: nessun riferimento a `genera`."""
    albero = ast.parse((RADICE / "kora_studio/core/firma_resolver.py").read_text(encoding="utf-8"))
    nomi = {n.attr for n in ast.walk(albero) if isinstance(n, ast.Attribute)}
    nomi |= {n.id for n in ast.walk(albero) if isinstance(n, ast.Name)}
    assert "genera" not in nomi
    assert "cartesia" not in {str(n).lower() for n in nomi}
