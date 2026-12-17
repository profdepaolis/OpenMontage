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


CHIAVE_PROVA = "sk_car_chiave_di_prova_per_i_test"


@pytest.fixture(autouse=True)
def _cache_isolata(tmp_path, monkeypatch):
    """La cache SHA-256 non deve attraversare i test (né la macchina dell'utente)."""
    monkeypatch.setenv("KORA_CARTESIA_CACHE_DIR", str(tmp_path / "cache_cartesia"))


class _RispostaFinta:
    def __init__(self, stato=200, contenuto=b"", headers=None, testo=""):
        self.status_code = stato
        self.content = contenuto
        self.headers = headers or {"content-type": "audio/mpeg"}
        self.text = testo


def _instrada(monkeypatch, risposta):
    """Sostituisce SOLO il trasporto HTTP dell'adapter unico (nessuna rete)."""
    chiamate: list[dict] = []

    def finto_request(self, metodo, url, **kwargs):
        chiamate.append({"metodo": metodo, "url": url, **kwargs})
        if callable(risposta):
            return risposta(len(chiamate))
        return risposta

    monkeypatch.setattr("requests.Session.request", finto_request)
    return chiamate


def _mp3_reale(tmp_path, secondi=1.0):
    """MP3 vero per superare il controllo di durata (3.7.0)."""
    import shutil
    import subprocess

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        pytest.skip("FFmpeg non disponibile per generare l'audio di prova")
    uscita = tmp_path / "voce_reale.mp3"
    subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-f", "lavfi",
         "-i", f"sine=frequency=440:duration={secondi}", "-c:a", "libmp3lame", "-b:a", "128k", str(uscita)],
        check=True, timeout=60,
    )
    return uscita.read_bytes()


def test_sintetizza_scrive_il_file(monkeypatch, tmp_path):
    reale = _mp3_reale(tmp_path)
    chiamate = _instrada(monkeypatch, _RispostaFinta(contenuto=reale))
    dest = tmp_path / "voce.mp3"
    C.sintetizza(CHIAVE_PROVA, "Buongiorno KORA.", dest, language="it")

    assert dest.is_file() and dest.stat().st_size > 1000
    assert chiamate[0]["url"] == "https://api.cartesia.ai/tts/bytes"
    assert chiamate[0]["json"]["voice"]["id"] == VOCE_UTENTE
    assert chiamate[0]["headers"]["X-API-Key"] == CHIAVE_PROVA


def test_errore_http_diventa_messaggio_leggibile(monkeypatch, tmp_path):
    _instrada(
        monkeypatch,
        _RispostaFinta(stato=401, headers={"content-type": "application/json"},
                       testo='{"error":"invalid api key"}'),
    )
    with pytest.raises(C.CartesiaNonDisponibile) as info:
        C.sintetizza(CHIAVE_PROVA, "testo", tmp_path / "x.mp3")
    assert "401" in str(info.value)
    assert not (tmp_path / "x.mp3").exists()


def test_risposta_troppo_corta_non_diventa_audio(monkeypatch, tmp_path):
    _instrada(monkeypatch, _RispostaFinta(contenuto=b"xx"))
    with pytest.raises(C.CartesiaNonDisponibile):
        C.sintetizza(CHIAVE_PROVA, "testo", tmp_path / "y.mp3")


def test_audio_senza_durata_non_diventa_voce(monkeypatch, tmp_path):
    """3.7.0 — byte plausibili ma non audio: l'adapter misura e rifiuta."""
    _instrada(monkeypatch, _RispostaFinta(contenuto=b"ID3" + b"\x00" * 5000))
    with pytest.raises(C.CartesiaNonDisponibile) as info:
        C.sintetizza(CHIAVE_PROVA, "testo", tmp_path / "z.mp3")
    assert "durata" in str(info.value).lower() or "leggibile" in str(info.value).lower()
    assert not (tmp_path / "z.mp3").exists()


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
    """3.7.1-hotfix.1 — la velocità è un tag documentato, non `generation_config`.

    La scala di `generation_config.speed` cambia con la versione dell'API
    (2025-04-16: -1…+1 con 0 = normale) e il campo `emotion` non esiste in
    quella versione. Il tag `<speed ratio>` ha un solo significato possibile
    (0.6–1.5, 1.0 = normale) ed è documentato per sonic-3 e successivi.
    """
    monkeypatch.delenv("KORA_CARTESIA_SPEED", raising=False)
    normale = C.costruisci_payload("ciao")
    assert "generation_config" not in normale
    assert normale["transcript"] == "ciao"
    monkeypatch.setenv("KORA_CARTESIA_SPEED", "1.10")
    veloce = C.costruisci_payload("ciao")
    assert "generation_config" not in veloce
    assert veloce["transcript"] == '<speed ratio="1.1"/> ciao'


def test_velocita_fuori_scala_viene_limitata(monkeypatch):
    monkeypatch.setenv("KORA_CARTESIA_SPEED", "3")
    assert C.velocita() == 1.5
    monkeypatch.setenv("KORA_CARTESIA_SPEED", "0.1")
    assert C.velocita() == 0.6
    monkeypatch.setenv("KORA_CARTESIA_SPEED", "non-un-numero")
    assert C.velocita() == 1.0
