"""3.7.5.2 — la firma sonora: una decisione, tre stati, zero sorprese.

I collaudi del mandato (punto D) sono qui, uno per uno, con i numeri del
documento di consegna:

1.  firma attiva + voce spenta
2.  firma spenta + voce attiva
3.  entrambe attive
4.  entrambe disattivate
5.  import JSON senza dichiarazione di firma
6.  import JSON con firma esplicitamente disattivata
7.  recupero di un progetto esistente dal Mixer
8.  persistenza dopo salvataggio e riavvio
9.  ascolto isolato della firma
10. invalidazione della cache audio/video
11. durata della firma disponibile nell'outro
12. integrità SHA-256 dell'asset (e parametri approvati non toccati)
13. nessuna regressione tipografica rispetto alla 3.7.5.1

Il collaudo gira su un brand finto e isolato: nessun test tocca la firma vera,
nessuno chiama Cartesia (`chiamate_api` è sempre 0).
"""

from __future__ import annotations

import hashlib
import json
import struct
import wave
from pathlib import Path

import pytest

from kora_studio.agents import firma as modulo_firma
from kora_studio.agents import preferenze, signature_library, sonic_signature
from kora_studio.agents import mixer
from kora_studio.agents.director import KoraDirector
from kora_studio.api.app import create_app
from kora_studio.db.database import Database
from kora_studio.db.models import ProductionMode, StoryboardScene

# --------------------------------------------------------------------------- #
# impalcatura: un brand finto, isolato, con un asset «approvato» di 2,586 s
# --------------------------------------------------------------------------- #
DURATA_FIRMA = 2.586


def _scrivi_wav(percorso: Path, secondi: float = DURATA_FIRMA, frequenza: int = 44100) -> Path:
    """Un WAV vero, della durata dichiarata: serve a durata e SHA-256."""
    percorso.parent.mkdir(parents=True, exist_ok=True)
    campioni = int(round(secondi * frequenza))
    with wave.open(str(percorso), "wb") as uscita:
        uscita.setnchannels(1)
        uscita.setsampwidth(2)
        uscita.setframerate(frequenza)
        uscita.writeframes(struct.pack(f"<{campioni}h", *([0] * campioni)))
    return percorso


@pytest.fixture()
def brand(isolated_env, monkeypatch):
    """Il brand del test: asset approvato, configurazione, libreria vuota."""
    data_dir = isolated_env["data_dir"]
    brand_dir = data_dir / "brand"
    firma_dir = brand_dir / "sonic_signature"
    firma_dir.mkdir(parents=True, exist_ok=True)

    # tutte le letture del motore guardano qui, mai nell'installazione vera
    monkeypatch.setattr(modulo_firma, "BRAND_DIR", brand_dir)
    monkeypatch.setattr(signature_library, "DATA_DIR", data_dir)
    monkeypatch.setattr(sonic_signature, "DATA_DIR", data_dir)

    asset = _scrivi_wav(firma_dir / "kora_sonic_signature.wav")
    # 3.7.5.3 (Fase 0-ter) — il brand finto dichiara **il proprio** asset come
    # ufficiale: il resolver canonico verifica l'hash e lo confronta con questo
    # valore, non con quello dell'installazione vera. La protezione non si
    # allenta: un file alterato resta non montabile (V07).
    from kora_studio.core import firma_resolver as _resolver

    _sha_prova = hashlib.sha256(asset.read_bytes()).hexdigest()
    monkeypatch.setattr(_resolver, "SHA_ISTITUZIONALE", _sha_prova)
    monkeypatch.setattr(sonic_signature, "SHA256_UFFICIALE", _sha_prova)
    config = sonic_signature.normalizza_config(
        {
            "testo": sonic_signature.TESTO_FIRMA,
            "profilo": "brando",
            "velocita": sonic_signature.VELOCITA_APPROVATA,
        }
    )
    sonic_signature.scrivi_config(config, brand_dir)
    sonic_signature.scrivi_meta(
        {
            "testo": sonic_signature.TESTO_FIRMA,
            "profilo": "brando",
            "velocita": sonic_signature.VELOCITA_APPROVATA,
            "voice_id": sonic_signature.VOICE_ID_APPROVATO,
            "modello": sonic_signature.MODELLO_APPROVATO,
            "durata_sec": DURATA_FIRMA,
            "file": str(asset),
            "sha256": hashlib.sha256(asset.read_bytes()).hexdigest(),
            "impronta": sonic_signature.IMPRONTA_APPROVATA,
            "approvato": True,
            "approvato_il": "2026-11-01T09:00:00Z",
        },
        firma_dir,
    )
    return {"brand": brand_dir, "firma": firma_dir, "asset": asset}


@pytest.fixture()
def director(isolated_env, brand) -> KoraDirector:
    return KoraDirector(db=Database(Path(isolated_env["db_path"])))


@pytest.fixture()
def client(isolated_env, brand, director):
    app = create_app(db_path=isolated_env["db_path"], auto_seed=False)
    return __import__("fastapi.testclient", fromlist=["TestClient"]).TestClient(app)


def _scene(numero: int, durata: float, *, testo: str = "Una riga", outro: bool = False) -> StoryboardScene:
    inizio = 0.0 if numero == 1 else 0.0
    return StoryboardScene(
        scene_number=numero,
        start_frame=0,
        end_frame=int(round(durata * 30)),
        duration_frames=int(round(durata * 30)),
        start_sec=inizio,
        end_sec=round(inizio + durata, 3),
        duration_sec=round(durata, 3),
        narrative_goal="prova",
        spoken_text=testo,
        is_outro=outro,
        asset_mode="outro" if outro else "original",
    )


def _progetto(director: KoraDirector, preferenze_progetto: dict | None = None, *, titolo: str = "Prova firma"):
    """Un Reel minimo: una scena di testo e un outro da 5 s."""
    scene = [_scene(1, 12.0), _scene(2, 5.0, testo="", outro=True)]
    scene[1].start_sec = 12.0
    scene[1].end_sec = 17.0
    return director.create_project(
        title=titolo,
        theme="Mare",
        mode="theme",
        production_mode=ProductionMode.GUIDATA.value,
        voice_id="brando",
        target_duration_sec=17.0,
        preferences=preferenze_progetto or {},
        prebuilt_scenes=scene,
    )


def _scene_progetto(director: KoraDirector, project_id: str) -> list[StoryboardScene]:
    progetto = director.get_project(project_id)
    return [StoryboardScene(**s) for s in progetto["storyboard"]]


# --------------------------------------------------------------------------- #
# 1-4. i quattro incroci firma / voce
# --------------------------------------------------------------------------- #
def test_collaudo_1_firma_attiva_voce_spenta(director):
    progetto = _progetto(
        director,
        {"firma_vocale": {"stato": "attiva"}, "voiceover_abilitato": False, "senza_voce": True},
    )
    decisione = modulo_firma.decisione(director.get_project(progetto["id"]))
    assert decisione["stato"] == "attiva"
    assert decisione["abilitata"] is True
    assert decisione["indipendente_dalla_voce"] is True
    assert decisione["chiamate_api"] == 0

    piano = director.firma_per_piano(
        director.get_project(progetto["id"]), _scene_progetto(director, progetto["id"]), 17.0
    )
    assert piano["richiesta"] is True
    assert piano["montabile"] is True
    assert piano["chiamate_api"] == 0


def test_collaudo_2_firma_spenta_voce_attiva(director):
    progetto = _progetto(
        director,
        {"firma_vocale": {"stato": "disattivata"}, "voiceover_abilitato": True, "senza_voce": False},
    )
    decisione = modulo_firma.decisione(director.get_project(progetto["id"]))
    assert decisione["stato"] == "disattivata"
    assert decisione["abilitata"] is False
    assert "disattivata" in decisione["motivo"]

    piano = director.firma_per_piano(
        director.get_project(progetto["id"]), _scene_progetto(director, progetto["id"]), 17.0
    )
    assert piano["richiesta"] is False


def test_collaudo_3_entrambe_attive(director):
    progetto = _progetto(
        director,
        {"firma_vocale": {"stato": "attiva"}, "voiceover_abilitato": True, "senza_voce": False},
    )
    decisione = modulo_firma.decisione(director.get_project(progetto["id"]))
    assert decisione["abilitata"] is True
    voce = preferenze.voce(director.get_project(progetto["id"]).get("preferences") or {})
    assert voce.get("abilitata") is True
    # firma e voce non si escludono: il ducking della musica è il loro accordo
    assert decisione["config"].get("ducking_musica") is not None


def test_collaudo_4_entrambe_disattivate(director):
    progetto = _progetto(
        director,
        {
            "firma_vocale": {"stato": "disattivata"},
            "voiceover_abilitato": False,
            "senza_voce": True,
        },
    )
    progetto_letto = director.get_project(progetto["id"])
    decisione = modulo_firma.decisione(progetto_letto)
    assert decisione["abilitata"] is False
    assert preferenze.voce(progetto_letto.get("preferences") or {}).get("abilitata") is False
    assert director.firma_per_piano(progetto_letto, _scene_progetto(director, progetto["id"]), 17.0)[
        "richiesta"
    ] is False


def test_senza_audio_azzera_il_master_ma_la_firma_resta_dichiarata(director):
    """`senza_audio` è il silenziamento totale: la decisione non si riscrive.

    La firma resta «richiesta» nel piano (a guadagno 0, con il conflitto
    dichiarato): cancellarla dallo stato sarebbe una modifica silenziosa del
    progetto, che il mandato A.12 vieta.
    """
    from kora_studio.agents import piano_composizione

    progetto = _progetto(director, {"firma_vocale": {"stato": "attiva"}, "senza_audio": True})
    letto = director.get_project(progetto["id"])
    decisione = preferenze.firma(letto.get("preferences") or {})
    assert decisione.get("abilitata") is True

    piano = piano_composizione.audio_del_progetto(letto, _scene_progetto(director, progetto["id"]))
    assert piano["master_muto"] is True
    assert piano["firma"]["richiesta"] is True
    assert piano["firma"]["volume"] == pytest.approx(0.0)
    assert any(c["risoluzione"] == "senza_audio" for c in piano["conflitti"])


# --------------------------------------------------------------------------- #
# 5-6. importazione JSON: dichiarare e non dichiarare sono cose diverse
# --------------------------------------------------------------------------- #
def test_collaudo_5_import_senza_dichiarazione_usa_la_predefinita(director):
    from kora_studio import reel_spec

    normalizzato = reel_spec.normalizza(
        {
            "formato": "kora-reel/2",
            "progetto": {"titolo": "Senza firma", "voiceover_abilitato": False},
            "scene": [{"numero": 1, "durata_secondi": 3, "materiale": "clip.mp4"}],
        }
    )
    # il blocco assente resta assente: non si inventa una disattivazione
    assert normalizzato["firma_vocale"] == {}

    progetto = _progetto(director, {}, titolo="Import senza firma")
    decisione = modulo_firma.decisione(director.get_project(progetto["id"]))
    assert decisione["stato"] == "non_specificata"
    assert decisione["origine"] == "predefinita_brand"
    # A.4 — in assenza di scelta si monta la firma istituzionale approvata
    assert decisione["abilitata"] is True
    assert decisione["montabile"] is True


def test_collaudo_6_import_con_firma_disattivata_non_monta(director):
    from kora_studio import reel_spec

    normalizzato = reel_spec.normalizza(
        {
            "formato": "kora-reel/2",
            "progetto": {"titolo": "Firma negata", "voiceover_abilitato": False},
            "audio": {"firma_vocale": {"abilitata": False}},
            "scene": [{"numero": 1, "durata_secondi": 3, "materiale": "clip.mp4"}],
        }
    )
    assert normalizzato["firma_vocale"]["stato"] == "disattivata"
    assert normalizzato["firma_vocale"]["abilitata"] is False

    progetto = _progetto(director, {"firma_vocale": normalizzato["firma_vocale"]})
    decisione = modulo_firma.decisione(director.get_project(progetto["id"]))
    assert decisione["stato"] == "disattivata"
    assert decisione["abilitata"] is False
    assert decisione["origine"] in ("progetto", "reel_spec")


def test_la_dichiarazione_del_reel_spec_non_si_butta(director):
    """Il Teaser 02: firma chiesta nel JSON, mai materializzata, progetto muto."""
    progetto = _progetto(
        director,
        {
            "reel_spec": {"firma_vocale": {"abilitata": True, "posizione": "outro", "volume": 0.9}},
            "voiceover_abilitato": False,
            "senza_voce": True,
        },
    )
    decisione = modulo_firma.decisione(director.get_project(progetto["id"]))
    assert decisione["stato"] == "attiva"
    assert decisione["origine"] == "reel_spec"
    assert decisione["abilitata"] is True
    assert "reel_spec" in decisione["motivo"]


# --------------------------------------------------------------------------- #
# 7-8. il Mixer: recupero e persistenza
# --------------------------------------------------------------------------- #
def test_collaudo_7_recupero_progetto_esistente_dal_mixer(director):
    progetto = _progetto(
        director,
        {"reel_spec": {"firma_vocale": {"abilitata": True}}, "senza_voce": True},
    )
    prima = mixer.stato(director, progetto["id"])
    assert prima["firma"]["abilitata"] is True
    assert prima["firma"]["origine"] == "reel_spec"
    assert prima["firma"]["comandi"] == ["attiva", "disattivata", "non_specificata"]

    esito = mixer.imposta_firma(director, progetto["id"], stato="attiva")
    assert esito["ok"] is True
    assert esito["chiamate_api"] == 0

    prefs = director.get_project(progetto["id"]).get("preferences") or {}
    assert prefs["firma_vocale"]["stato"] == "attiva"
    # la revisione è registrata come ogni altra scelta del progetto
    versioni = director.get_project_versions(progetto["id"])
    assert versioni, "il comando deve lasciare una revisione"
    assert "firma" in str(versioni[0]["summary"]).lower()

    dopo = mixer.stato(director, progetto["id"])
    assert dopo["firma"]["origine"] == "progetto"
    assert dopo["firma"]["abilitata"] is True


def test_collaudo_8_persistenza_dopo_riavvio(isolated_env, director):
    progetto = _progetto(director, {"firma_vocale": {"stato": "attiva", "volume": 0.9}})
    mixer.imposta_firma(director, progetto["id"], stato="disattivata")

    # un altro direttore sullo stesso database: è un «riavvio»
    altro = KoraDirector(db=Database(Path(isolated_env["db_path"])))
    progetto_letto = altro.get_project(progetto["id"])
    assert progetto_letto["preferences"]["firma_vocale"]["stato"] == "disattivata"
    assert modulo_firma.decisione(progetto_letto)["abilitata"] is False
    # tornare a «non specificata» toglie la chiave, non scrive un falso «spenta»
    mixer.imposta_firma(director, progetto["id"], stato="non_specificata")
    prefs = director.get_project(progetto["id"])["preferences"]
    assert "firma_vocale" not in prefs
    assert modulo_firma.decisione(director.get_project(progetto["id"]))["stato"] == "non_specificata"


# --------------------------------------------------------------------------- #
# 9. ascolto isolato
# --------------------------------------------------------------------------- #
def test_collaudo_9_ascolto_isolato_della_firma(director, monkeypatch):
    from kora_studio.agents import mixer
    import kora_studio.media_tools as media_tools

    progetto = _progetto(director, {"firma_vocale": {"stato": "attiva"}})
    sorgenti = mixer._sorgenti(director, progetto["id"], "firma")
    assert len(sorgenti) == 1
    assert Path(sorgenti[0]["file"]).is_file()

    chiamate: list[list[str]] = []

    def _ffmpeg_finto(comando):
        chiamate.append(list(comando))
        # l'ultimo argomento è il file di uscita: il test lo crea come farebbe ffmpeg
        Path(comando[-1]).write_bytes(b"ascolto")
        return None

    monkeypatch.setattr(media_tools, "run_ffmpeg", _ffmpeg_finto)
    esito = mixer.ascolto(director, progetto["id"], "firma")
    assert esito["ok"] is True
    assert esito["sorgenti"] == 1
    assert Path(esito["file"]).is_file()
    assert chiamate and "-af" in chiamate[0]


def test_ascolto_firma_spenta_spiega_il_motivo(director):
    progetto = _progetto(director, {"firma_vocale": {"stato": "disattivata"}})
    esito = mixer.ascolto(director, progetto["id"], "firma")
    assert esito["ok"] is False
    assert "disattivata" in esito["motivo"]
    assert "origine" in esito["motivo"]


# --------------------------------------------------------------------------- #
# 10. invalidazione della cache
# --------------------------------------------------------------------------- #
def test_collaudo_10_la_firma_entra_nelle_impronte(director):
    from kora_studio.agents import render_state

    acceso = _progetto(director, {"firma_vocale": {"stato": "attiva"}}, titolo="Acceso")
    spento = _progetto(director, {"firma_vocale": {"stato": "disattivata"}}, titolo="Spento")

    scena = _scene_progetto(director, acceso["id"])
    firma_accesa = director.firma_impronta(director.get_project(acceso["id"]))
    firma_spenta = director.firma_impronta(director.get_project(spento["id"]))
    assert firma_accesa and firma_spenta and firma_accesa != firma_spenta

    assert director.audio_signature(scena, 30, firma_sig=firma_accesa) != director.audio_signature(
        scena, 30, firma_sig=firma_spenta
    )
    # impronta del render: include il nodo audio, quindi «accendere la firma» rende
    # obsoleto il video uscito senza
    progetto_acceso = director.get_project(acceso["id"])
    progetto_spento = director.get_project(spento["id"])
    progetto_spento["storyboard"] = progetto_acceso["storyboard"]
    assert render_state.impronta_progetto(progetto_acceso) != render_state.impronta_progetto(
        progetto_spento
    )


def test_collaudo_10_bis_il_mix_diventa_obsoleto_al_cambio_firma(director, monkeypatch):
    progetto = _progetto(director, {"firma_vocale": {"stato": "attiva"}})
    cartella = Path(director.project_dir_for(progetto["id"]))
    cartella.mkdir(parents=True, exist_ok=True)
    (cartella / "audio_mix.wav").write_bytes(b"mix-finto")
    director.mark_audio_built(progetto["id"], note="prova")
    assert director.audio_state(progetto["id"])["valid"] is True

    mixer.imposta_firma(director, progetto["id"], stato="disattivata")
    stato = director.audio_state(progetto["id"])
    assert stato["valid"] is False


# --------------------------------------------------------------------------- #
# 11. la durata della firma, nell'outro
# --------------------------------------------------------------------------- #
def test_collaudo_11_durata_disponibile_nell_outro(director):
    progetto = _progetto(director, {"firma_vocale": {"stato": "attiva", "posizione": "outro"}})
    decisione = modulo_firma.decisione(director.get_project(progetto["id"]))
    piano = director.firma_per_piano(
        director.get_project(progetto["id"]), _scene_progetto(director, progetto["id"]), 17.0
    )
    assert piano["durata_sec"] == pytest.approx(DURATA_FIRMA, abs=1e-3)
    # l'outro comincia a 12 s: la firma entra dentro l'outro, non a caso
    assert piano["start_sec"] == pytest.approx(12.0, abs=5.0)
    assert piano["start_sec"] + piano["durata_sec"] <= 17.0 + 1e-6
    assert modulo_firma.posizione_secondi(
        decisione, durata_totale=17.0, inizio_outro=12.0
    ) == pytest.approx(piano["start_sec"], abs=1e-6)


def test_posizioni_della_firma():
    base = {"config": {"posizione": "intro", "ingresso_secondi": 0.4}, "firma": {"durata_sec": 2.586}}
    assert modulo_firma.posizione_secondi(base, durata_totale=17.0, inizio_outro=12.0) == pytest.approx(0.4)
    fine = {"config": {"posizione": "fine"}, "firma": {"durata_sec": 2.586}}
    assert modulo_firma.posizione_secondi(fine, durata_totale=17.0, inizio_outro=12.0) == pytest.approx(
        17.0 - 2.586 - 0.15, abs=1e-3
    )
    punto = {"config": {"posizione": "secondi", "punto_sec": 5.0}, "firma": {"durata_sec": 2.586}}
    assert modulo_firma.posizione_secondi(punto, durata_totale=17.0) == pytest.approx(5.0)
    # un punto oltre la fine viene riportato dentro: la firma non esce dal Reel
    oltre = {"config": {"posizione": "secondi", "punto_sec": 99.0}, "firma": {"durata_sec": 2.586}}
    assert modulo_firma.posizione_secondi(oltre, durata_totale=17.0) == pytest.approx(17.0 - 2.586, abs=1e-3)


# --------------------------------------------------------------------------- #
# 12. integrità dell'asset e parametri approvati
# --------------------------------------------------------------------------- #
def test_collaudo_12_integrita_sha256(brand, director):
    progetto = _progetto(director, {"firma_vocale": {"stato": "attiva"}})
    decisione = modulo_firma.decisione(director.get_project(progetto["id"]))
    sha_reale = hashlib.sha256(brand["asset"].read_bytes()).hexdigest()
    assert decisione["firma"]["sha256"] == sha_reale
    assert decisione["montabile"] is True

    # il file non viene mai riscritto: la decisione è una lettura
    prima = brand["asset"].read_bytes()
    modulo_firma.decisione(director.get_project(progetto["id"]))
    assert brand["asset"].read_bytes() == prima

    # e se qualcuno lo altera, il controllo lo dice
    brand["asset"].write_bytes(prima + b"\x00\x00")
    controllo = sonic_signature.verifica_integrita(brand["asset"])
    assert controllo["sha256"] != sha_reale


def test_parametri_approvati_intatti():
    """La protezione della firma originale: nessun test, nessun codice la cambia."""
    assert sonic_signature.TESTO_FIRMA == "Kora. The Art of Being."
    assert sonic_signature.VELOCITA_APPROVATA == pytest.approx(0.88)
    assert sonic_signature.DURATA_APPROVATA_SEC == pytest.approx(2.586)
    assert sonic_signature.IMPRONTA_APPROVATA == "e55e558908a6f07250d065ee52a24dba"
    assert (
        sonic_signature.SHA256_UFFICIALE
        == "d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2"
    )


# --------------------------------------------------------------------------- #
# 13. nessuna regressione tipografica
# --------------------------------------------------------------------------- #
def test_collaudo_13_nessuna_regressione_tipografica(director):
    from kora_studio import reel_spec
    from kora_studio.agents import typography

    normalizzato = reel_spec.normalizza(
        {
            "formato": "kora-reel/2",
            "progetto": {"titolo": "Tipografia e firma", "voiceover_abilitato": False},
            "testi": {"contrasto": {"automatico": True, "rapporto_minimo": 5.0}},
            "audio": {"firma_vocale": {"abilitata": True, "posizione": "outro", "volume": 0.9}},
            "scene": [
                {
                    "numero": 1,
                    "durata_secondi": 3,
                    "materiale": "clip.mp4",
                    "testi_schermo": [
                        {
                            "testo": "Prova",
                            "inizio": 0,
                            "fine": 2,
                            "stile": {"famiglia": "serif", "dimensione": 48},
                            "contrasto": {"colore": "ivory", "ombra": {"attiva": True, "opacita": 0.5}},
                        }
                    ],
                }
            ],
        }
    )
    testo = normalizzato["scene"][0]["testi_schermo"][0]
    assert testo["contrasto"]["colore"] == "ivory"
    assert testo["contrasto"]["rapporto_minimo"] == pytest.approx(5.0)
    assert normalizzato["testi_contrasto"]["rapporto_minimo"] == pytest.approx(5.0)
    # la firma nuova non disturba i campi tipografici: stanno in blocchi distinti
    assert normalizzato["firma_vocale"]["abilitata"] is True
    # confronto diretto con lo stesso JSON senza blocco firma: il risultato
    # tipografico deve essere **identico** (la firma non tocca i testi)
    without = json.loads(json.dumps(normalizzato))
    without.pop("firma_vocale")
    again = reel_spec.normalizza(
        {
            "formato": "kora-reel/2",
            "progetto": {"titolo": "Tipografia e firma", "voiceover_abilitato": False},
            "testi": {"contrasto": {"automatico": True, "rapporto_minimo": 5.0}},
            "scene": [
                {
                    "numero": 1,
                    "durata_secondi": 3,
                    "materiale": "clip.mp4",
                    "testi_schermo": [
                        {
                            "testo": "Prova",
                            "inizio": 0,
                            "fine": 2,
                            "stile": {"famiglia": "serif", "dimensione": 48},
                            "contrasto": {"colore": "ivory", "ombra": {"attiva": True, "opacita": 0.5}},
                        }
                    ],
                }
            ],
        }
    )
    assert again["scene"] == normalizzato["scene"]
    assert again["testi_contrasto"] == normalizzato["testi_contrasto"]
    assert typography.normalizza_contrasto(testo["contrasto"]) == typography.normalizza_contrasto(
        again["scene"][0]["testi_schermo"][0]["contrasto"]
    )


# --------------------------------------------------------------------------- #
# la libreria (Sonic Signature Studio: solo architettura, sintesi spenta)
# --------------------------------------------------------------------------- #
def test_libreria_contiene_l_istituzionale_senza_copiarla(brand):
    elenco = signature_library.elenca()
    firme = {f["id"]: f for f in elenco["firme"]}
    assert "istituzionale" in firme
    istituzionale = firme["istituzionale"]
    assert istituzionale["origine"] == "istituzionale"
    assert istituzionale["approvata"] is True
    assert istituzionale["sha256"] == hashlib.sha256(brand["asset"].read_bytes()).hexdigest()
    # riferimento, non copia: il file resta uno solo
    assert len(list(brand["firma"].glob("*.wav"))) == 1


def test_la_sintesi_non_e_attiva_e_non_chiama(brand):
    piano = signature_library.pianifica_sintesi({"testo": "Una prova di firma nuova", "profilo": "brando"})
    assert piano["sintesi_abilitata"] is False
    assert piano["richiede_conferma"] is True
    assert piano["crediti"]["stima"] is None  # niente preventivi inventati
    esito = signature_library.sintetizza({"testo": "Una prova di firma nuova"}, conferma=True)
    assert esito["ok"] is False
    assert esito["chiamate_api"] == 0
    assert "Sonic Signature Studio" in esito["motivo"]


def test_importazione_di_un_audio_esterno(brand, tmp_path):
    sorgente = _scrivi_wav(tmp_path / "firma_personale.wav", secondi=1.5)
    esito = signature_library.registra_importazione(sorgente, nome="Firma personale")
    assert esito["ok"] is True
    assert esito["firma"]["sha256"] == hashlib.sha256(sorgente.read_bytes()).hexdigest()
    # l'importazione è una copia: l'istituzionale non si tocca
    assert esito["firma"]["id"] != "istituzionale"
    assert hashlib.sha256(brand["asset"].read_bytes()).hexdigest() == (
        modulo_firma.decisione({})["firma"]["sha256"]
    )
    rifiuto = signature_library.registra_importazione(sorgente, firma_id="istituzionale")
    assert rifiuto["ok"] is False
    assert "istituzionale" in rifiuto["motivo"]


def test_predefinita_del_brand(brand):
    assert modulo_firma.impostazioni()["predefinita_nuovi_progetti"] is True
    modulo_firma.scrivi_impostazioni(predefinita_nuovi_progetti=False)
    assert modulo_firma.impostazioni()["predefinita_nuovi_progetti"] is False
    progetto = {"preferences": {}}
    decisione = modulo_firma.decisione(progetto)
    assert decisione["stato"] == "non_specificata"
    assert decisione["abilitata"] is False
    assert "predefinita" in decisione["motivo"]
    modulo_firma.scrivi_impostazioni(predefinita_nuovi_progetti=True)


def test_incoerenza_brand_dichiarata_non_corretta(brand):
    """Se il brand dice 0,98 e l'asset è 0,88, vince l'asset e la differenza si vede."""
    sonic_signature.scrivi_config(
        sonic_signature.normalizza_config(
            {"testo": sonic_signature.TESTO_FIRMA, "profilo": "brando", "velocita": 0.98}
        ),
        brand["brand"],
    )
    decisione = modulo_firma.decisione({})
    assert decisione["coerenza"]["ok"] is False
    assert any("velocita" in nota for nota in decisione["coerenza"]["note"])
    assert decisione["config"]["velocita"] == pytest.approx(0.88)
    # e la configurazione del brand non è stata «riallineata» a sorpresa
    assert sonic_signature.leggi_config(brand["brand"])["velocita"] == pytest.approx(0.98)


# --------------------------------------------------------------------------- #
# API: il comando per progetto e la libreria
# --------------------------------------------------------------------------- #
def test_api_patch_firma_per_progetto(client, director):
    progetto = _progetto(director, {"firma_vocale": {"stato": "disattivata"}})
    letto = client.get(f"/api/projects/{progetto['id']}/firma")
    assert letto.status_code == 200
    assert letto.json()["stato"] == "disattivata"
    assert letto.json()["comandi"] == ["attiva", "disattivata", "non_specificata"]

    patch = client.patch(f"/api/projects/{progetto['id']}/firma", json={"stato": "attiva"})
    assert patch.status_code == 200
    corpo = patch.json()
    assert corpo["ok"] is True
    assert corpo["chiamate_api"] == 0
    assert corpo["stato_progetto"]["stato"] == "attiva"
    assert corpo["mixer"]["firma"]["abilitata"] is True

    assert client.get(f"/api/projects/{progetto['id']}/firma").json()["abilitata"] is True


def test_api_patch_rifiuta_stati_inventati(client, director):
    progetto = _progetto(director, {})
    patch = client.patch(f"/api/projects/{progetto['id']}/firma", json={"stato": "forse"})
    assert patch.status_code == 400


def test_api_libreria_e_impostazioni(client, brand):
    libreria = client.get("/api/brand/firma/libreria")
    assert libreria.status_code == 200
    corpo = libreria.json()
    assert any(f["id"] == "istituzionale" for f in corpo["firme"])
    assert corpo["capacita"]["sintesi_abilitata"] is False

    salva = client.put("/api/brand/firma/impostazioni", json={"predefinita_nuovi_progetti": False})
    assert salva.status_code == 200
    assert salva.json()["predefinita_nuovi_progetti"] is False
    client.put("/api/brand/firma/impostazioni", json={"predefinita_nuovi_progetti": True})
