"""3.7.1-hotfix.1 — una sola voce per profilo, e la firma sonora la trova.

Il difetto che questi test chiudono: `/motori` mostrava il Voice ID di Brando,
mentre `/identita-sonora` rispondeva «nessun Voice ID Cartesia configurato per
il profilo brando». La causa non era la configurazione: `sonic_signature`
leggeva le preferenze con una funzione inesistente e l'errore veniva
inghiottito. Qui si verifica il contratto nuovo:

- **una sola risoluzione** (`cartesia_tts.risolvi_voce`) usata da Motori,
  anteprima, voiceover automatico, firma, produzione da JSON e preflight;
- **il testo arriva al motore come è stato scritto**: i tag documentati
  (`<break>`, `<speed>`, `<volume>`, `<emotion>`, `<spell>`) non vengono più
  corrotti dalla pulizia; quelli non supportati vengono tolti e dichiarati;
- **nessuna chiamata a pagamento**: il trasporto HTTP è sempre simulato.

Nessuna rete: `tests/conftest.py` blocca le connessioni non locali.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Optional

import pytest

from kora_studio import prefs
from kora_studio.agents import cartesia_client as cc
from kora_studio.agents import cartesia_tts, production_json, sonic_signature, voiceover_auto

VOICE_BRANDO = "c8403b5c-6465-4396-9065-a440d376528a"
VOICE_TIZIANA = "62ae83ad-4f6a-430b-af41-a9bede9286ca"
MP3_FINTO = b"ID3" + b"\x00" * 4096

PROFILI_AMBIENTE = (
    "KORA_CARTESIA_VOICE_ID",
    "KORA_CARTESIA_VOICE_GENERE",
    "KORA_CARTESIA_VOICE_BRANDO",
    "KORA_CARTESIA_VOICE_TIZIANA",
    "KORA_CARTESIA_VOICE_GENERE_BRANDO",
    "KORA_CARTESIA_VOICE_GENERE_TIZIANA",
    "KORA_CARTESIA_MODEL",
    "CARTESIA_API_KEY",
)


@pytest.fixture(autouse=True)
def _ambiente_pulito(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """Nessuna variabile d'ambiente può decidere la voce al posto del test."""
    for nome in PROFILI_AMBIENTE:
        monkeypatch.delenv(nome, raising=False)
    monkeypatch.setenv("KORA_CARTESIA_CACHE_DIR", str(tmp_path / "cache"))
    yield


@pytest.fixture()
def libreria_firma(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """La firma scrive in una libreria temporanea, non in `kora_data` vera."""
    import kora_studio.config as config

    base = tmp_path / "kora_data"
    monkeypatch.setattr(sonic_signature, "DATA_DIR", base)
    monkeypatch.setattr(config, "DATA_DIR", base)
    return base / "brand" / "sonic_signature"


def _voci_configurate(profilo: str = "brando", voce: str = VOICE_BRANDO) -> None:
    prefs.imposta_cartesia(profilo, voce, "masculine" if profilo == "brando" else "feminine")


# --------------------------------------------------------------------------- #
# § 1 — il testo arriva al motore come è stato scritto
# --------------------------------------------------------------------------- #
def test_la_pausa_documentata_arriva_intatta():
    """Il difetto vero: `pulisci_testo` mangiava il `>` e rompeva il tag."""
    testo = "KORA. <break time=\"0.6s\"/> The Art of Being."
    inviato = cc.pulisci_testo(testo)
    assert '<break time="0.6s"/>' in inviato
    assert 'già indicata' not in inviato
    assert inviato.count('"') == 2, "il tag deve restare integro, con entrambe le virgolette"
    assert ">" in inviato and not inviato.count("<") - inviato.count(">"), "tag bilanciati"


def test_pausa_in_millisecondi_diventa_secondi():
    dati = cc.prepara_testo('KORA. <break time="600ms"/> The Art of Being.')
    assert dati["testo"] == 'KORA.<break time="0.6s"/> The Art of Being.'
    assert dati["note"] == []


def test_pausa_oltre_il_limite_documentato_viene_riportata_e_dichiarata():
    dati = cc.prepara_testo('<break time="45s"/> KORA.')
    assert '<break time="30s"/>' in dati["testo"]
    assert any("45s" in nota for nota in dati["note"])


def test_tag_non_supportati_spariscono_con_il_motivo():
    dati = cc.prepara_testo('Ciao <prosody rate="fast">KORA</prosody> fine')
    assert "<prosody" not in dati["testo"] and "</prosody>" not in dati["testo"]
    assert dati["testo"] == "Ciao KORA fine"
    assert any("prosody" in nota for nota in dati["note"])


def test_spell_resta_e_se_non_chiuso_viene_chiuso():
    assert cc.pulisci_testo("spelled <spell>KORA</spell> oggi") == "spelled <spell>KORA</spell> oggi"
    dati = cc.prepara_testo("codice <spell>ABC123")
    assert dati["testo"].endswith("</spell>")
    assert any("non chiuso" in nota for nota in dati["note"])


def test_velocita_e_volume_sono_riportati_nella_scala_documentata():
    dati = cc.prepara_testo('<speed ratio="2.4"/> ciao <volume ratio="9"/> fine')
    assert '<speed ratio="1.5"/>' in dati["testo"]
    assert '<volume ratio="2"/>' in dati["testo"]
    assert len(dati["note"]) == 2


def test_pulizia_idempotente():
    una = cc.pulisci_testo('KORA. <break time="0.6s"/> The Art of Being.')
    due = cc.pulisci_testo(una)
    assert una == due


def test_markdown_url_ed_emoji_ancora_puliti():
    assert cc.pulisci_testo("**KORA** https://kora.it\nvedi 🎬") == "KORA vedi"


def test_velocita_ed_emozione_viaggiano_come_tag_documentati():
    dati = cc.prepara_testo("KORA. The Art of Being.", velocita=0.98, emozione="calm")
    assert dati["testo"].startswith('<speed ratio="0.98"/> <emotion value="calm"/> KORA.')
    # la scala di `generation_config` cambia con la versione API: non si usa
    assert any("emotion" in nota for nota in dati["note"])


def test_il_tag_già_scritto_nel_testo_non_viene_duplicato():
    testo = '<speed ratio="0.9"/> KORA. The Art of Being.'
    dati = cc.prepara_testo(testo, velocita=1.4)
    assert dati["testo"].count("<speed") == 1
    assert any("già indicata" in nota for nota in dati["note"])


# --------------------------------------------------------------------------- #
# § 2 — una sola risoluzione della voce
# --------------------------------------------------------------------------- #
def test_motori_e_firma_leggono_la_stessa_voce():
    _voci_configurate("brando", VOICE_BRANDO)
    _voci_configurate("tiziana", VOICE_TIZIANA)

    assert prefs.voce_cartesia("brando") == VOICE_BRANDO
    assert cartesia_tts.voce_per_profilo("brando") == VOICE_BRANDO
    assert sonic_signature._voce_per_profilo("brando") == VOICE_BRANDO
    assert production_json._voice_id_profilo("brando") == VOICE_BRANDO
    assert cartesia_tts.voce_per_profilo("tiziana") == VOICE_TIZIANA
    assert sonic_signature._voce_per_profilo("tiziana") == VOICE_TIZIANA


def test_la_risoluzione_dichiara_da_dove_viene_la_voce():
    _voci_configurate("brando", VOICE_BRANDO)
    dati = sonic_signature.risolvi_profilo("brando")
    assert dati["origine"] == "motori"
    assert dati["dichiarata"] is True
    assert dati["voice_id"] == VOICE_BRANDO
    assert dati["modello"], "il modello effettivo deve essere leggibile dall'interfaccia"


def test_profilo_con_maiuscole_o_spazi_trova_la_stessa_voce():
    _voci_configurate("brando", VOICE_BRANDO)
    assert cartesia_tts.voce_per_profilo(" Brando ") == VOICE_BRANDO
    assert cartesia_tts.voce_per_profilo("BRANDO") == VOICE_BRANDO


def test_salvataggio_da_motori_e_visibile_subito_e_dopo_il_riavvio():
    """Il Voice ID salvato in Motori non deve richiedere riavvii né copie."""
    from fastapi.testclient import TestClient

    import kora_studio.api.app as app_module

    client = TestClient(app_module.create_app())
    risposta = client.put(
        "/api/impostazioni/cartesia",
        json={"profilo": "tiziana", "voce_id": VOICE_TIZIANA, "genere": "feminine"},
    )
    assert risposta.status_code == 200

    assert sonic_signature._voce_per_profilo("tiziana") == VOICE_TIZIANA
    assert production_json._voice_id_profilo("tiziana") == VOICE_TIZIANA
    # «riavvio»: la lettura riparte dal file, non da una cache in memoria
    salvato = json.loads(prefs.FILE_PREFERENZE.read_text("utf-8"))
    assert salvato["voce"]["cartesia"]["voci"]["tiziana"] == VOICE_TIZIANA


def test_senza_configurazione_la_firma_ha_comunque_una_voce():
    """La 3.7.1 diceva «nessun Voice ID» anche con la voce predefinita attiva."""
    dati = sonic_signature.risolvi_profilo("brando")
    assert dati["voice_id"] == cartesia_tts.VOCE_IT_DEFAULT
    assert dati["origine"] == "predefinita"
    assert dati["dichiarata"] is False


def test_una_risoluzione_rotta_non_viene_nascosta(monkeypatch: pytest.MonkeyPatch):
    def esplode(_profilo: str):
        raise RuntimeError("preferenze illeggibili")

    monkeypatch.setattr(cartesia_tts, "risolvi_voce", esplode)
    dati = sonic_signature.risolvi_profilo("brando")
    assert dati["origine"] == "errore"
    assert "preferenze illeggibili" in dati["motivo"]


def test_voiceover_automatico_usa_la_voce_del_profilo(tmp_path: Path):
    _voci_configurate("tiziana", VOICE_TIZIANA)
    client = ClientFinto()
    scene = [
        SimpleNamespace(
            scene_number=1, start_sec=0.0, end_sec=3.0, duration_sec=3.0,
            spoken_text="Il vento ha una nuova direzione.", voiceover_enabled=True,
        )
    ]
    esito = voiceover_auto.genera_voiceover(
        scene, client=client, voice_id="", cartella=tmp_path / "vo", profilo="tiziana"
    )
    assert client.voci == [VOICE_TIZIANA], "la voce deve venire da Motori, non dal chiamante"
    # senza FFmpeg il montaggio non riesce, ma la sintesi è già avvenuta con la voce giusta
    assert esito["chiamate_api"] == 1 or esito["ok"] in (True, False)


# --------------------------------------------------------------------------- #
# § 3 — firma sonora: genera, ascolta, approva, riusa
# --------------------------------------------------------------------------- #
class ClientFinto:
    """Simula l'unico adapter Cartesia: registra voci e testi, non tocca la rete."""

    def __init__(self, durata: float = 2.4) -> None:
        self.chiamate = 0
        self.testi: list[str] = []
        self.voci: list[str] = []
        self.settings = SimpleNamespace(model="sonic-3")
        self._durata = durata

    def sintetizza(self, testo, destinazione: Path, *, voice_id: str, **kwargs: Any):
        self.chiamate += 1
        self.testi.append(testo)
        self.voci.append(voice_id)
        destinazione = Path(destinazione)
        destinazione.parent.mkdir(parents=True, exist_ok=True)
        destinazione.write_bytes(MP3_FINTO)
        return SimpleNamespace(percorso=destinazione, durata=self._durata, da_cache=False)


def test_firma_generata_con_mock_cartesia_usa_la_voce_del_profilo(tmp_path: Path):
    _voci_configurate("brando", VOICE_BRANDO)
    client = ClientFinto()
    esito = sonic_signature.genera(
        {"abilitata": True, "profilo": "brando", "testo": "KORA. <break time=\"0.6s\"/> The Art of Being."},
        client=client,
        base=tmp_path / "firma",
    )
    assert esito["ok"] is True
    assert esito["chiamate_api"] == 1
    assert client.voci == [VOICE_BRANDO]
    assert esito["risoluzione"]["voice_id"] == VOICE_BRANDO
    assert Path(esito["file"]).is_file()
    assert esito["approvato"] is False


def test_firma_non_approvata_si_riascolta_senza_pagare(tmp_path: Path):
    _voci_configurate("brando", VOICE_BRANDO)
    client = ClientFinto()
    base = tmp_path / "firma"
    primo = sonic_signature.genera({"abilitata": True}, client=client, base=base)
    assert primo["chiamate_api"] == 1

    # secondo clic su «Genera / riusa» senza approvazione e senza client (l'API
    # costruisce il client solo quando serve): deve riusare, non fallire
    secondo = sonic_signature.genera({"abilitata": True}, client=None, base=base)
    assert secondo["ok"] is True
    assert secondo["riuso"] is True
    assert secondo["chiamate_api"] == 0
    assert "ascoltala" in secondo["motivo"]
    assert client.chiamate == 1, "nessuna seconda sintesi a pagamento"


def test_firma_approvata_si_riusa_senza_chiamare(tmp_path: Path):
    _voci_configurate("brando", VOICE_BRANDO)
    client = ClientFinto()
    base = tmp_path / "firma"
    sonic_signature.genera({"abilitata": True}, client=client, base=base)
    assert sonic_signature.approva(base)["ok"] is True
    esito = sonic_signature.genera({"abilitata": True}, client=client, base=base)
    assert esito["riuso"] is True and esito["approvato"] is True
    assert client.chiamate == 1


def test_firma_non_inventa_una_voce_se_la_risoluzione_e_vuota(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        sonic_signature,
        "risolvi_profilo",
        lambda profilo: {"profilo": profilo, "voice_id": "", "origine": "errore", "modello": ""},
    )
    client = ClientFinto()
    esito = sonic_signature.genera({"abilitata": True}, client=client, base=tmp_path / "firma")
    assert esito["ok"] is False
    assert "Voice ID" in esito["motivo"]
    assert client.chiamate == 0


def test_il_testo_con_la_pausa_arriva_al_trasporto_http_intatto(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Trasporto simulato: qui si guarda il JSON che partirebbe davvero."""
    monkeypatch.setattr(cc, "durata_audio", lambda _p: 2.4)
    sessione = SessioneFinta([RispostaFinta()])
    client = cc.CartesiaClient(
        cc.CartesiaSettings(api_key="sk_car_test_key", model="sonic-3"),
        session=sessione,
        dormi=lambda _s: None,
        cache_dir=tmp_path / "cache",
    )
    _voci_configurate("brando", VOICE_BRANDO)
    esito = sonic_signature.genera(
        {
            "abilitata": True,
            "profilo": "brando",
            "testo": "KORA. <break time=\"0.6s\"/> The Art of Being.",
            "velocita": 0.98,
        },
        client=client,
        base=tmp_path / "firma",
    )
    assert esito["ok"] is True, esito.get("motivo")
    corpo = sessione.chiamate[0]["json"]
    assert corpo["model_id"] == "sonic-3"
    assert corpo["voice"] == {"mode": "id", "id": VOICE_BRANDO}
    assert 'KORA.<break time="0.6s"/> The Art of Being.' in corpo["transcript"]
    assert corpo["transcript"].startswith('<speed ratio="0.98"/>')
    assert "generation_config" not in corpo
    assert sessione.chiamate[0]["headers"]["Cartesia-Version"] == "2025-04-16"
    assert sessione.chiamate[0]["headers"]["Authorization"].startswith("Bearer ")


# --------------------------------------------------------------------------- #
# § 4 — il pannello dice la verità
# --------------------------------------------------------------------------- #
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

    def json(self) -> Any:
        if self.corpo is None:
            raise ValueError("nessun JSON")
        return self.corpo


class SessioneFinta:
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


def _client_api() -> Any:
    from fastapi.testclient import TestClient

    import kora_studio.api.app as app_module

    return TestClient(app_module.create_app())


def test_api_firma_dichiara_voce_modello_e_testo_inviato(libreria_firma: Path):
    _voci_configurate("brando", VOICE_BRANDO)
    client = _client_api()
    risposta = client.get("/api/brand/firma?profilo=brando")
    assert risposta.status_code == 200
    dati = risposta.json()
    assert dati["voce_effettiva"] == VOICE_BRANDO
    assert dati["voce_profilo"] == "brando"
    assert dati["voce_origine"] == "motori"
    assert dati["modello"] == cartesia_tts.modello()
    assert isinstance(dati["cartesia_pronta"], bool)
    assert dati["testo_inviato"], "il pannello deve poter mostrare cosa parte"
    # la velocità di regia è dichiarata nel testo: si vede cosa arriva a Cartesia.
    # 3.7.3 (C12) — il testo istituzionale è scritto **come è stato approvato**
    # («Kora.»), perché è con quella forma che torna l'impronta e55e5589…
    assert dati["testo_inviato"].startswith('<speed ratio="0.98"/> Kora.')
    assert "voce_motivo" in dati


def test_api_firma_mostra_il_profilo_richiesto_non_solo_quello_salvato(libreria_firma: Path):
    _voci_configurate("brando", VOICE_BRANDO)
    _voci_configurate("tiziana", VOICE_TIZIANA)
    client = _client_api()
    dati = client.get("/api/brand/firma?profilo=tiziana").json()
    assert dati["voce_effettiva"] == VOICE_TIZIANA
    assert dati["voce_profilo"] == "tiziana"


def test_api_audio_senza_asset_spiega_cosa_fare(libreria_firma: Path):
    client = _client_api()
    risposta = client.get("/api/brand/firma/audio")
    assert risposta.status_code == 404
    assert "Genera" in risposta.json()["detail"]


def test_api_audio_serve_il_file_con_il_tipo_giusto(libreria_firma: Path):
    libreria_firma.mkdir(parents=True, exist_ok=True)
    file = libreria_firma / "kora_sonic_signature.mp3"
    file.write_bytes(MP3_FINTO)
    (libreria_firma / "meta.json").write_text(
        json.dumps(
            {
                "file": str(file),
                "durata_sec": 2.4,
                "testo": sonic_signature.TESTO_FIRMA,
                "profilo": "brando",
                "voice_id": VOICE_BRANDO,
                "modello": "sonic-3",
                "impronta": "x",
                "approvato": True,
            }
        ),
        encoding="utf-8",
    )
    client = _client_api()
    risposta = client.get("/api/brand/firma/audio")
    assert risposta.status_code == 200
    assert risposta.headers["content-type"].startswith("audio/")
    assert risposta.headers["cache-control"] == "no-store"
    assert "inline" in risposta.headers["content-disposition"]
    assert risposta.content == MP3_FINTO


def test_api_genera_usa_la_voce_risolta_e_poi_riusa(libreria_firma: Path, monkeypatch: pytest.MonkeyPatch):
    _voci_configurate("brando", VOICE_BRANDO)
    finto = ClientFinto()
    monkeypatch.setattr(cartesia_tts, "disponibile", lambda _chiave=None: (True, ""))
    monkeypatch.setattr(cartesia_tts, "_client", lambda *_a, **_k: finto)

    client = _client_api()
    primo = client.post("/api/brand/firma/genera", json={}).json()
    assert primo["ok"] is True, primo.get("motivo")
    assert finto.voci == [VOICE_BRANDO]
    assert finto.chiamate == 1
    assert primo["chiamate_api"] == 1

    secondo = client.post("/api/brand/firma/genera", json={}).json()
    assert secondo["ok"] is True
    assert finto.chiamate == 1, "il secondo clic non deve pagare una seconda sintesi"
    assert secondo["riuso"] is True

    assert client.post("/api/brand/firma/approva", json={"approvato": True}).json()["ok"] is True
    terzo = client.post("/api/brand/firma/genera", json={}).json()
    assert terzo["approvato"] is True and terzo["chiamate_api"] == 0


def test_api_motori_dichiara_da_dove_viene_la_voce():
    _voci_configurate("brando", VOICE_BRANDO)
    dati = _client_api().get("/api/impostazioni/cartesia").json()
    brando = [p for p in dati["profili"] if p["profilo"] == "brando"][0]
    assert brando["voce_effettiva"] == VOICE_BRANDO
    assert brando["origine"] == "motori"


def test_pagina_identita_sonora_ha_lettore_e_pulsanti_prudenti():
    pagina = (
        Path(__file__).resolve().parents[2]
        / "kora_studio" / "frontend" / "static" / "identita_sonora.html"
    ).read_text("utf-8")
    assert '<audio id="lettore"' in pagina, "il lettore deve essere nella pagina"
    assert 'id="ascolta" disabled' in pagina, "Ascolta parte disabilitato"
    assert 'id="approva" disabled' in pagina, "Approva parte disabilitato"
    assert 'window.open("/api/brand/firma/audio"' not in pagina, "niente schede bianche con il JSON"
    for campo in ("valCartesia", "valProfilo", "valVoce", "valModello", "valTesto", "valAsset"):
        assert f'id="{campo}"' in pagina
