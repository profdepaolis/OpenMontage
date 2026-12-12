"""3.7.0 — adapter Cartesia unico: test offline con un finto trasporto HTTP.

Nessuna rete, nessuna chiave: qui si verifica il contratto (`/tts/bytes`, `/voices`),
la tipologia degli errori, i retry controllati, la cache SHA-256 e la verifica della
durata. La sintesi live è dichiarata separatamente come NOT TESTED quando manca
una chiave autorizzata.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Optional

import pytest

from kora_studio.agents import cartesia_client as cc

MP3_FINTO = b"ID3" + b"\x00" * 4096


class RispostaFinta:
    def __init__(
        self,
        stato: int = 200,
        contenuto: bytes = MP3_FINTO,
        headers: Optional[dict[str, str]] = None,
        corpo_json: Any = None,
    ) -> None:
        self.status_code = stato
        self.content = contenuto
        self.headers = headers or {"content-type": "audio/mpeg"}
        self.text = json.dumps(corpo_json) if corpo_json is not None else ""
        self._json = corpo_json

    def json(self) -> Any:
        if self._json is None:
            raise ValueError("nessun JSON")
        return self._json


class SessioneFinta:
    """Registra le richieste e restituisce risposte in coda."""

    def __init__(self, risposte: list[Any]) -> None:
        self.risposte = list(risposte)
        self.chiamate: list[dict[str, Any]] = []

    def request(self, metodo: str, url: str, **kwargs: Any) -> Any:
        self.chiamate.append({"metodo": metodo, "url": url, **kwargs})
        if not self.risposte:
            raise AssertionError("richiesta inattesa: la coda delle risposte è vuota")
        risposta = self.risposte.pop(0)
        if isinstance(risposta, Exception):
            raise risposta
        return risposta


def _client(risposte: list[Any], tmp_path: Path, **settings: Any) -> tuple[cc.CartesiaClient, SessioneFinta]:
    impostazioni = cc.CartesiaSettings(
        api_key="sk_car_test_key_for_unit_tests",
        model="sonic-3",
        max_retries=settings.pop("max_retries", 2),
        **settings,
    )
    sessione = SessioneFinta(risposte)
    client = cc.CartesiaClient(
        impostazioni, session=sessione, dormi=lambda _s: None, cache_dir=tmp_path / "cache"
    )
    return client, sessione


@pytest.fixture()
def audio_via_ffmpeg(tmp_path: Path) -> Path:
    """Un vero MP3 di 1 s, per misurare la durata (salta se FFmpeg non c'è)."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        pytest.skip("FFmpeg non disponibile: verifica durata non eseguibile")
    uscita = tmp_path / "vero.mp3"
    subprocess.run(
        [
            ffmpeg, "-y", "-loglevel", "error", "-f", "lavfi",
            "-i", "sine=frequency=440:duration=1.0", "-c:a", "libmp3lame", "-b:a", "128k", str(uscita),
        ],
        check=True,
        timeout=60,
    )
    return uscita


# --------------------------------------------------------------------------- #
# Funzioni pure
# --------------------------------------------------------------------------- #
def test_velocita_ammessa_e_limitata():
    assert cc.clamp_speed("+8%") == 1.08
    assert cc.clamp_speed("-10%") == 0.9
    assert cc.clamp_speed(0.1) == cc.SPEED_MIN
    assert cc.clamp_speed(9) == cc.SPEED_MAX
    assert cc.clamp_speed("boh") == 1.0
    assert cc.clamp_speed(None) == 1.0


def test_chiave_riconosciuta_e_uuid_scambiato_per_chiave():
    assert cc.valida_chiave(" sk_car_abc ") == "sk_car_abc"
    with pytest.raises(cc.CartesiaError) as errore:
        cc.valida_chiave("c8403b5c-6465-4396-9065-a440d376528a")
    assert "ID voce" in str(errore.value)
    assert errore.value.tipo is cc.ErroreCartesia.CONFIG
    with pytest.raises(cc.CartesiaError):
        cc.valida_chiave("")


def test_pulizia_del_testo():
    assert cc.pulisci_testo("**KORA**  https://kora.it\nvedi 🎬") == "KORA vedi"


def test_cache_key_cambia_col_parametro():
    base = dict(
        testo="ciao", voice_id="v", model="sonic-3", language="it",
        speed=1.0, emotion="", version="2025-04-16", container="mp3",
        sample_rate=44100, bit_rate=128000,
    )
    assert cc.chiave_cache(**base) == cc.chiave_cache(**base)
    assert cc.chiave_cache(**base) != cc.chiave_cache(**{**base, "speed": 1.08})
    assert cc.chiave_cache(**base) != cc.chiave_cache(**{**base, "voice_id": "altro"})


def test_payload_ha_la_forma_documentata():
    client = cc.CartesiaClient(cc.CartesiaSettings(api_key="sk_car_x", model="sonic-3"), session=SessioneFinta([]))
    payload = client.payload("Il vento.", voice_id="uuid-voce", speed=1.2)
    assert payload["model_id"] == "sonic-3"
    # 3.7.1-hotfix.1 — la velocità è il tag documentato, non `generation_config`
    assert payload["transcript"] == '<speed ratio="1.2"/> Il vento.'
    assert payload["voice"] == {"mode": "id", "id": "uuid-voce"}
    assert payload["output_format"]["container"] == "mp3"
    assert "generation_config" not in payload


def test_payload_rifiuta_testo_vuoto_e_voce_mancante():
    client = cc.CartesiaClient(cc.CartesiaSettings(api_key="sk_car_x"), session=SessioneFinta([]))
    with pytest.raises(cc.CartesiaError) as testo:
        client.payload("   ", voice_id="uuid")
    assert testo.value.tipo is cc.ErroreCartesia.VALIDATION
    with pytest.raises(cc.CartesiaError):
        client.payload("ciao", voice_id="")


# --------------------------------------------------------------------------- #
# Contratto HTTP
# --------------------------------------------------------------------------- #
def test_intestazioni_contengono_chiave_versione_e_accept():
    client = cc.CartesiaClient(cc.CartesiaSettings(api_key="sk_car_x", model="sonic-3.6"), session=SessioneFinta([]))
    intestazioni = client.intestazioni()
    assert intestazioni["X-API-Key"] == "sk_car_x"
    assert intestazioni["Authorization"] == "Bearer sk_car_x"
    assert intestazioni["Cartesia-Version"] == cc.VERSIONI_API["sonic-3.6"]
    assert intestazioni["Accept"] == "audio/mpeg"


def test_sintesi_scrive_il_file_e_ne_misura_la_durata(tmp_path: Path, audio_via_ffmpeg: Path):
    reale = audio_via_ffmpeg.read_bytes()
    client, sessione = _client([RispostaFinta(contenuto=reale)], tmp_path)
    destinazione = tmp_path / "voce.mp3"
    esito = client.sintetizza("Il vento arriva prima del sole.", destinazione, voice_id="uuid-voce")
    assert destinazione.is_file()
    assert 0.8 <= esito.durata <= 1.3
    assert esito.da_cache is False
    assert sessione.chiamate[0]["url"].endswith("/tts/bytes")
    assert sessione.chiamate[0]["metodo"] == "POST"


def test_risposta_troppo_piccola_e_errore_audio(tmp_path: Path):
    client, _ = _client([RispostaFinta(contenuto=b"ID3")], tmp_path)
    with pytest.raises(cc.CartesiaError) as errore:
        client.sintetizza("ciao", tmp_path / "voce.mp3", voice_id="uuid")
    assert errore.value.tipo is cc.ErroreCartesia.AUDIO
    assert not (tmp_path / "voce.mp3").exists()


def test_risposta_json_non_e_audio(tmp_path: Path):
    client, _ = _client(
        [RispostaFinta(contenuto=b'{"error":"x"}', headers={"content-type": "application/json"})],
        tmp_path,
    )
    with pytest.raises(cc.CartesiaError) as errore:
        client.sintetizza("ciao", tmp_path / "voce.mp3", voice_id="uuid")
    assert errore.value.tipo is cc.ErroreCartesia.AUDIO


# --------------------------------------------------------------------------- #
# Errori tipizzati e retry
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "stato,tipo",
    [
        (401, cc.ErroreCartesia.AUTH),
        (403, cc.ErroreCartesia.AUTH),
        (402, cc.ErroreCartesia.QUOTA),
        (404, cc.ErroreCartesia.VOICE),
        (422, cc.ErroreCartesia.VALIDATION),
    ],
)
def test_errori_non_ritentabili_sono_tipizzati(tmp_path: Path, stato: int, tipo: cc.ErroreCartesia):
    client, sessione = _client([RispostaFinta(stato=stato, contenuto=b"{}", corpo_json={"error": "x"})], tmp_path)
    with pytest.raises(cc.CartesiaError) as errore:
        client.sintetizza("ciao", tmp_path / "voce.mp3", voice_id="uuid")
    assert errore.value.tipo is tipo
    assert errore.value.stato == stato
    assert len(sessione.chiamate) == 1  # nessun retry su 401/402/404/422


def test_429_viene_ritentato_e_poi_riesce(tmp_path: Path, audio_via_ffmpeg: Path):
    reale = audio_via_ffmpeg.read_bytes()
    client, sessione = _client(
        [
            RispostaFinta(stato=429, contenuto=b"{}", corpo_json={"error": "rate"}, headers={"retry-after": "0"}),
            RispostaFinta(contenuto=reale),
        ],
        tmp_path,
    )
    esito = client.sintetizza("ciao", tmp_path / "voce.mp3", voice_id="uuid")
    assert esito.durata > 0
    assert len(sessione.chiamate) == 2


def test_5xx_esaurisce_i_tentativi_e_riporta_il_numero(tmp_path: Path):
    client, sessione = _client(
        [RispostaFinta(stato=503, contenuto=b"{}", corpo_json={"error": "down"})] * 3,
        tmp_path,
        max_retries=2,
    )
    with pytest.raises(cc.CartesiaError) as errore:
        client.sintetizza("ciao", tmp_path / "voce.mp3", voice_id="uuid")
    assert errore.value.tipo is cc.ErroreCartesia.SERVER
    assert len(sessione.chiamate) == 3


def test_errore_di_rete_diventa_tipizzato(tmp_path: Path):
    client, _ = _client([ConnectionError("dns")] * 3, tmp_path, max_retries=1)
    with pytest.raises(cc.CartesiaError) as errore:
        client.sintetizza("ciao", tmp_path / "voce.mp3", voice_id="uuid")
    assert errore.value.tipo is cc.ErroreCartesia.NETWORK
    assert errore.value.riprova is True


# --------------------------------------------------------------------------- #
# Cache SHA-256
# --------------------------------------------------------------------------- #
def test_la_seconda_sintesi_identica_viene_dalla_cache(tmp_path: Path, audio_via_ffmpeg: Path):
    reale = audio_via_ffmpeg.read_bytes()
    client, sessione = _client([RispostaFinta(contenuto=reale)], tmp_path)
    primo = client.sintetizza("Il vento.", tmp_path / "a.mp3", voice_id="uuid")
    secondo = client.sintetizza("Il vento.", tmp_path / "b.mp3", voice_id="uuid")
    assert primo.da_cache is False
    assert secondo.da_cache is True
    assert secondo.durata == pytest.approx(primo.durata, abs=0.01)
    assert len(sessione.chiamate) == 1
    assert (tmp_path / "b.mp3").is_file()


def test_cambiare_la_velocita_invalida_la_cache(tmp_path: Path, audio_via_ffmpeg: Path):
    reale = audio_via_ffmpeg.read_bytes()
    client, sessione = _client([RispostaFinta(contenuto=reale), RispostaFinta(contenuto=reale)], tmp_path)
    client.sintetizza("Il vento.", tmp_path / "a.mp3", voice_id="uuid", speed=1.0)
    client.sintetizza("Il vento.", tmp_path / "b.mp3", voice_id="uuid", speed=1.08)
    assert len(sessione.chiamate) == 2


def test_cache_disattivabile(tmp_path: Path, audio_via_ffmpeg: Path):
    reale = audio_via_ffmpeg.read_bytes()
    client, sessione = _client([RispostaFinta(contenuto=reale), RispostaFinta(contenuto=reale)], tmp_path)
    client.sintetizza("Il vento.", tmp_path / "a.mp3", voice_id="uuid", usa_cache=False)
    client.sintetizza("Il vento.", tmp_path / "b.mp3", voice_id="uuid", usa_cache=False)
    assert len(sessione.chiamate) == 2


def test_prune_della_cache(tmp_path: Path, audio_via_ffmpeg: Path):
    reale = audio_via_ffmpeg.read_bytes()
    client, _ = _client([RispostaFinta(contenuto=reale)], tmp_path)
    client.sintetizza("Il vento.", tmp_path / "a.mp3", voice_id="uuid")
    assert client.svuota_cache() >= 2  # mp3 + json


# --------------------------------------------------------------------------- #
# Voci e diagnostica
# --------------------------------------------------------------------------- #
def test_elenco_voci_normalizza_i_campi(tmp_path: Path):
    client, sessione = _client(
        [
            RispostaFinta(
                contenuto=b"{}",
                corpo_json={
                    "data": [
                        {"id": "abc", "name": "Alessio", "gender": "masculine", "language": "it",
                         "description": "caldo", "is_public": True}
                    ]
                },
            )
        ],
        tmp_path,
    )
    voci = client.voci()
    assert voci[0]["id"] == "abc"
    assert voci[0]["genere"] == "masculine"
    assert voci[0]["pubblica"] is True
    assert sessione.chiamate[0]["url"].endswith("/voices")
    assert sessione.chiamate[0]["metodo"] == "GET"


def test_stato_senza_chiave_non_solleva(tmp_path: Path):
    client = cc.CartesiaClient(cc.CartesiaSettings(api_key=""), session=SessioneFinta([]), cache_dir=tmp_path)
    stato = client.stato()
    assert stato["configurata"] is False
    assert stato["raggiungibile"] is False
    assert "sk_car_" in stato["suggerimento"]


def test_stato_raggiungibile_elenca_le_voci(tmp_path: Path):
    client, _ = _client(
        [RispostaFinta(contenuto=b"{}", corpo_json={"data": [{"id": "abc", "name": "Alessio"}]})],
        tmp_path,
    )
    stato = client.stato()
    assert stato["raggiungibile"] is True
    assert stato["voci"][0]["id"] == "abc"


def test_voce_esiste_verifica_l_uuid(tmp_path: Path):
    client, _ = _client(
        [RispostaFinta(contenuto=b"{}", corpo_json={"data": [{"id": cc.VOCE_RIFERIMENTO_ALESSIO}]})],
        tmp_path,
    )
    assert client.voce_esiste(cc.VOCE_RIFERIMENTO_ALESSIO) is True


def test_scrittura_atomica_non_lascia_file_parziali(tmp_path: Path):
    destinazione = tmp_path / "sub" / "voce.mp3"
    cc.scrivi_atomico(destinazione, b"contenuto")
    assert destinazione.read_bytes() == b"contenuto"
    assert not list(destinazione.parent.glob("*.part"))
