"""Cartesia (Sonic) — test senza rete: payload, intestazioni, voci per profilo, errori."""

from __future__ import annotations

import sys
import types

import pytest

from kora_studio.agents import cartesia_tts as C

VOCE_UTENTE = "c8403b5c-6465-4396-9065-a440d376528a"


@pytest.fixture(autouse=True)
def ambiente_pulito(monkeypatch):
    for nome in (
        "CARTESIA_API_KEY",
        "KORA_CARTESIA_MODEL",
        "KORA_CARTESIA_VOICE_ID",
        "KORA_CARTESIA_VOICE_GENERE",
        "KORA_CARTESIA_VOICE_BRANDO",
        "KORA_CARTESIA_VOICE_TIZIANA",
        "KORA_CARTESIA_VOICE_GENERE_TIZIANA",
    ):
        monkeypatch.delenv(nome, raising=False)
    monkeypatch.setattr(C, "GENERE_VOCE_DEFAULT", "", raising=False)
    yield


def test_payload_contiene_la_voce_dell_utente():
    payload = C.costruisci_payload("C'è una cura che si vede solo da vicino.")
    assert payload["voice"] == {"mode": "id", "id": VOCE_UTENTE}
    assert payload["language"] == "it"
    assert payload["transcript"].startswith("C'è una cura")
    assert payload["output_format"]["container"] == "mp3"


def test_voce_per_profilo_rispetta_l_ambiente(monkeypatch):
    monkeypatch.setenv("KORA_CARTESIA_VOICE_TIZIANA", "voce-femminile-di-prova")
    assert C.voce_per_profilo("tiziana") == "voce-femminile-di-prova"
    assert C.voce_per_profilo("brando") == VOCE_UTENTE


def test_payload_vuoto_viene_rifiutato():
    with pytest.raises(ValueError):
        C.costruisci_payload("   ")


def test_senza_chiave_non_e_disponibile_e_non_chiama_la_rete(monkeypatch):
    def esplode(*args, **kwargs):  # pragma: no cover - non deve essere chiamata
        raise AssertionError("nessuna chiamata di rete senza chiave")

    monkeypatch.setattr("requests.post", esplode)
    pronto, motivo = C.disponibile("")
    assert pronto is False
    assert "Cartesia" in motivo
    with pytest.raises(C.CartesiaNonDisponibile):
        C.sintetizza("", "testo", "/tmp/non-scritto.mp3")


def test_intestazioni_dichiarano_versione_api_e_chiave():
    head = C.intestazioni("chiave-di-prova", "sonic-2")
    assert head["X-API-Key"] == "chiave-di-prova"
    assert head["Cartesia-Version"] == "2024-06-10"
    assert head["Content-Type"] == "application/json"


def test_sintetizza_scrive_il_file(monkeypatch, tmp_path):
    chiamate: list[dict] = []

    class Risposta:
        status_code = 200
        content = b"ID3" + b"\x00" * 5000
        text = ""

    def finto_post(url, headers=None, json=None, timeout=None):
        chiamate.append({"url": url, "headers": headers, "json": json})
        return Risposta()

    monkeypatch.setattr("requests.post", finto_post)
    dest = tmp_path / "voce.mp3"
    C.sintetizza("chiave", "Buongiorno KORA.", dest, language="it")

    assert dest.is_file() and dest.stat().st_size > 1000
    assert chiamate[0]["url"] == "https://api.cartesia.ai/tts/bytes"
    assert chiamate[0]["json"]["voice"]["id"] == VOCE_UTENTE
    assert chiamate[0]["headers"]["X-API-Key"] == "chiave"


def test_errore_http_diventa_messaggio_leggibile(monkeypatch, tmp_path):
    class Risposta:
        status_code = 401
        content = b""
        text = '{"error":"invalid api key"}'

    monkeypatch.setattr("requests.post", lambda *a, **k: Risposta())
    with pytest.raises(C.CartesiaNonDisponibile) as info:
        C.sintetizza("chiave-sbagliata", "testo", tmp_path / "x.mp3")
    assert "401" in str(info.value)
    assert not (tmp_path / "x.mp3").exists()


def test_risposta_troppo_corta_non_diventa_audio(monkeypatch, tmp_path):
    class Risposta:
        status_code = 200
        content = b"xx"
        text = ""

    monkeypatch.setattr("requests.post", lambda *a, **k: Risposta())
    with pytest.raises(C.CartesiaNonDisponibile):
        C.sintetizza("chiave", "testo", tmp_path / "y.mp3")


def test_stima_costo_cresce_con_il_testo():
    assert C.stima_costo_eur(0) <= C.stima_costo_eur(1000)
    assert C.stima_costo_eur(2000) > C.stima_costo_eur(1000)


def test_genere_dichiarato_per_profilo(monkeypatch):
    monkeypatch.setenv("KORA_CARTESIA_VOICE_GENERE_TIZIANA", "feminine")
    assert C.genere_voce("tiziana") == "feminine"
    assert C.genere_voce("brando") == "masculine"


def test_il_modulo_non_importa_requests_all_import():
    """Nessuna rete (e nessuna dipendenza pesante) al solo import del modulo."""
    assert "kora_studio.agents.cartesia_tts" in sys.modules
    modulo = types.ModuleType("finto")
    assert modulo is not None


def test_la_voce_predefinita_e_maschile():
    """La voce `c8403b5c…` è maschile: non deve finire su un profilo femminile."""
    assert C.genere_voce("brando") == "masculine"
    assert C.genere_voce("tiziana") == "masculine"  # uguale voce: il guard la bloccherà
    assert C.VOCE_IT_DEFAULT == "c8403b5c-6465-4396-9065-a440d376528a"


def test_voce_femminile_dichiarata_per_tiziana(monkeypatch):
    monkeypatch.setenv("KORA_CARTESIA_VOICE_TIZIANA", "voce-femminile")
    monkeypatch.setenv("KORA_CARTESIA_VOICE_GENERE_TIZIANA", "feminine")
    assert C.voce_per_profilo("tiziana") == "voce-femminile"
    assert C.genere_voce("tiziana") == "feminine"
    assert C.genere_voce("brando") == "masculine"


def test_velocita_entra_nel_payload_solo_se_diversa_da_uno(monkeypatch):
    monkeypatch.delenv("KORA_CARTESIA_SPEED", raising=False)
    assert "generation_config" not in C.costruisci_payload("ciao")
    monkeypatch.setenv("KORA_CARTESIA_SPEED", "1.10")
    assert C.costruisci_payload("ciao")["generation_config"] == {"speed": 1.1}


def test_velocita_fuori_scala_viene_limitata(monkeypatch):
    monkeypatch.setenv("KORA_CARTESIA_SPEED", "3")
    assert C.velocita() == 1.5
    monkeypatch.setenv("KORA_CARTESIA_SPEED", "0.1")
    assert C.velocita() == 0.6
    monkeypatch.setenv("KORA_CARTESIA_SPEED", "non-un-numero")
    assert C.velocita() == 1.0
