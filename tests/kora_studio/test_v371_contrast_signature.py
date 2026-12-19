"""3.7.1 — leggibilità dei testi e KORA Sonic Signature.

I test che richiedono FFmpeg o Pillow si dichiarano **saltati** quando lo
strumento manca: nessun PASS inventato. Le chiamate a Cartesia sono sempre
simulate: qui si verifica il comportamento del motore, non la voce del provider.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from kora_studio.agents import sonic_signature, text_contrast, text_overlay, voiceover_auto
from kora_studio.agents.production_json import (
    _clip_audio,
    _componi_timeline,
    preflight,
)
from kora_studio.agents.sound_designer import SoundDesigner
from kora_studio.db.models import StoryboardScene

FFMPEG = shutil.which("ffmpeg")
serve_ffmpeg = pytest.mark.skipif(not FFMPEG, reason="FFmpeg non disponibile in questo ambiente")

try:  # Pillow è una dipendenza dell'app, ma un test non deve esplodere se manca
    from PIL import Image  # noqa: F401

    SERVE_PIL = False
except Exception:  # pragma: no cover
    SERVE_PIL = True
serve_pil = pytest.mark.skipif(SERVE_PIL, reason="Pillow non disponibile")


# --------------------------------------------------------------------------- #
# fixture: clip sintetiche chiare, scure e in movimento
# --------------------------------------------------------------------------- #
def _clip(percorso: Path, *, colore: str, secondi: float = 2.0) -> Path:
    subprocess.run(
        [
            FFMPEG, "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", f"color=c={colore}:s=1080x1920:d={secondi}:r=25",
            "-pix_fmt", "yuv420p", str(percorso),
        ],
        check=True, timeout=120,
    )
    return percorso


def _clip_in_movimento(percorso: Path) -> Path:
    """Due metà nette (scuro → chiaro): la scena cambia davvero, senza dipendere dai tempi."""
    subprocess.run(
        [
            FFMPEG, "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "color=c=0x0A0C10:s=1080x1920:d=1.6:r=25",
            "-f", "lavfi", "-i", "color=c=0xF4F1EA:s=1080x1920:d=1.6:r=25",
            "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]",
            "-map", "[v]", "-pix_fmt", "yuv420p", str(percorso),
        ],
        check=True, timeout=180,
    )
    return percorso


def _scena(numero: int = 1, **extra) -> StoryboardScene:
    base = dict(
        scene_number=numero,
        start_frame=0,
        end_frame=75,
        duration_frames=75,
        start_sec=0.0,
        end_sec=3.0,
        duration_sec=3.0,
        narrative_goal="prova",
    )
    base.update(extra)
    return StoryboardScene(**base)


# --------------------------------------------------------------------------- #
# § 3 — contrasto adattivo
# --------------------------------------------------------------------------- #
@serve_ffmpeg
@serve_pil
def test_testo_su_fondo_chiaro_usa_blu_kora(tmp_path: Path):
    sorgente = _clip(tmp_path / "chiaro.mp4", colore="0xF2F0EA")
    box = {"x": 200, "y": 800, "larghezza": 640, "altezza": 160}
    analisi = text_contrast.analizza_sfondo(sorgente, box=box, tempi=[0.4, 1.0, 1.6])
    stile = text_contrast.stile_automatico({}, analisi)
    assert analisi["campionamenti"] >= 2
    assert stile["colore"] == "blu_kora"
    assert stile["rapporto"] >= 4.5
    assert stile["sotto_soglia"] is False


@serve_ffmpeg
@serve_pil
def test_testo_su_fondo_scuro_usa_avorio(tmp_path: Path):
    sorgente = _clip(tmp_path / "scuro.mp4", colore="0x101418")
    box = {"x": 200, "y": 800, "larghezza": 640, "altezza": 160}
    analisi = text_contrast.analissa = None  # noqa: F841  (difesa contro refusi)
    analisi = text_contrast.analizza_sfondo(sorgente, box=box, tempi=[0.4, 1.0, 1.6])
    stile = text_contrast.stile_automatico({}, analisi)
    assert stile["colore"] == "ivory"
    assert stile["rapporto"] >= 4.5


@serve_ffmpeg
@serve_pil
def test_contrasto_misurato_su_clip_in_movimento(tmp_path: Path):
    sorgente = _clip_in_movimento(tmp_path / "movimento.mp4")
    box = {"x": 200, "y": 800, "larghezza": 640, "altezza": 160}
    analisi = text_contrast.analizza_sfondo(sorgente, box=box, tempi=[0.3, 1.0, 2.0, 3.0])
    assert analisi["campionamenti"] >= 3
    # la scena cambia: la luminanza non è costante e il campionamento lo deve vedere
    luminanze = {c["mediana"] for c in analisi["campioni"]}
    assert len(luminanze) > 1
    stile = text_contrast.stile_automatico({}, analisi)
    assert stile["rapporto"] is not None
    assert stile["colore"] in ("ivory", "blu_kora")


@serve_pil
def test_un_solo_colore_per_tutto_il_testo(tmp_path: Path):
    """Nessun cambio di colore a metà frase: si conta un solo colore di riempimento."""
    testo = {"testo": "Il vento ha una nuova direzione.", "posizione": "center", "dimensione": 56}
    png = tmp_path / "testo.png"
    stile = text_contrast.stile_automatico(
        {}, {"luminanza_mediana": 0.02, "luminanza_p95": 0.02, "campionamenti": 3, "metodo": "prova"}
    )
    text_overlay.disegna_png(testo, png, stile=stile)
    from PIL import Image

    immagine = Image.open(png).convert("RGBA")
    pixel = [p[:3] for p in immagine.getdata() if p[3] > 240]
    assert pixel
    # il colore pieno è uno solo: le altre tinte sono i bordi antialiasati
    dominante = max(set(pixel), key=pixel.count)
    assert dominante == text_contrast.AVORIO
    assert pixel.count(dominante) > len(pixel) * 0.9


def test_sotto_soglia_viene_dichiarato_non_nascosto():
    # fondo medio: nessuno dei due colori arriva a 4,5 senza intervento
    analisi = {"luminanza_mediana": 0.216, "luminanza_p95": 0.216, "campionamenti": 4, "metodo": "prova"}
    stile = text_contrast.stile_automatico({}, analisi)
    if stile["sotto_soglia"]:
        assert "sotto la soglia" in stile["nota"]
    else:  # il gradiente deve aver portato il contrasto sopra soglia
        assert stile["gradiente"]["attivo"] is True
        assert stile["rapporto"] >= 4.5


def test_gradiente_vietato_dall_utente_resta_vietato():
    # 3.7.2 — il divieto è `consentito: false`. `attivo: false` è soltanto lo
    # stato normale di un rinforzo spento (lo scrivono così il JSON e lo Studio)
    # e non deve impedire al motore di usarlo quando serve al contrasto.
    analisi = {"luminanza_mediana": 0.3, "luminanza_p95": 0.3, "campionamenti": 3, "metodo": "prova"}
    stile = text_contrast.stile_automatico({"gradiente": {"attivo": False, "consentito": False}}, analisi)
    assert stile["gradiente"]["attivo"] is False


def test_rinforzo_spento_ma_consentito_puo_attivarsi():
    analisi = {"luminanza_mediana": 0.3, "luminanza_p95": 0.55, "campionamenti": 3, "metodo": "prova"}
    stile = text_contrast.stile_automatico({"gradiente": {"attivo": False}}, analisi)
    assert stile["sotto_soglia"] is False, "il motore deve garantire il contrasto"
    assert stile["rapporto"] >= analisi["luminanza_p95"] * 0 + 4.5
    # su un fondo chiaro la scelta che garantisce è il blu KORA (uso dello scrim
    # solo se nessun colore basta): la strategia resta dichiarata
    assert stile["colore"] in ("blu_kora", "ivory")
    assert stile["strategia"] in (
        "blu_su_chiaro", "avorio_su_scuro", "gradiente_locale",
        "scrim_localizzato", "sfondo_semitrasparente", "riposizionamento",
    )


def test_rapporto_contrasto_wcag():
    assert text_contrast.rapporto_contrasto(1.0, 0.0) == 21.0
    assert text_contrast.rapporto_contrasto(0.5, 0.5) == 1.0


# --------------------------------------------------------------------------- #
# § 4/5 — KORA Sonic Signature
# --------------------------------------------------------------------------- #
def _asset_approvato(base: Path, durata: float = 2.2, modello: str = "sonic-3.6") -> Path:
    file = sonic_signature.cartella(base) / "kora_sonic_signature.mp3"
    file.write_bytes(b"\x00" * 2048)
    cfg = sonic_signature.normalizza_config({"testo": sonic_signature.TESTO_FIRMA, "profilo": "brando"})
    sonic_signature.scrivi_meta(
        {
            "file": str(file),
            "durata_sec": durata,
            "testo": sonic_signature.TESTO_FIRMA,
            "profilo": "brando",
            "voice_id": "voce-di-prova",
            "modello": modello,
            "impronta": sonic_signature.impronta(cfg, voice_id="voce-di-prova", modello=modello),
            "approvato": True,
        },
        base,
    )
    return file


class _ClientFinto:
    """Simula l'unico adapter Cartesia: conta le chiamate e scrive un finto audio."""

    def __init__(self, durata: float = 2.4) -> None:
        self.chiamate = 0
        self.settings = SimpleNamespace(model="sonic-3.6")
        self._durata = durata

    def sintetizza(self, testo, destinazione: Path, *, voice_id: str, **kwargs):
        self.chiamate += 1
        destinazione = Path(destinazione)
        destinazione.parent.mkdir(parents=True, exist_ok=True)
        destinazione.write_bytes(b"\x00" * 4096)
        return SimpleNamespace(percorso=destinazione, durata=self._durata, da_cache=False)


def test_firma_riusa_l_asset_approvato_senza_chiamare_il_motore(tmp_path: Path):
    base = tmp_path / "firma"
    _asset_approvato(base)
    client = _ClientFinto()
    esito = sonic_signature.genera(
        {"abilitata": True, "testo": sonic_signature.TESTO_FIRMA},
        client=client,
        base=base,
        voice_id="voce-di-prova",
    )
    assert esito["ok"] is True
    assert esito["riuso"] is True
    assert esito["chiamate_api"] == 0
    assert client.chiamate == 0


def test_firma_si_rigenera_solo_se_i_parametri_cambiano(tmp_path: Path):
    base = tmp_path / "firma"
    client = _ClientFinto()
    primo = sonic_signature.genera(
        {"abilitata": True, "testo": "KORA. The Art of Being."},
        client=client, base=base, voice_id="voce-di-prova",
    )
    assert client.chiamate == 1
    sonic_signature.approva(base)
    secondo = sonic_signature.genera(
        {"abilitata": True, "testo": "KORA. The Art of Being."},
        client=client, base=base, voice_id="voce-di-prova",
    )
    assert client.chiamate == 1, "la firma approvata non deve essere rigenerata"
    assert secondo["riuso"] is True
    terzo = sonic_signature.genera(
        {"abilitata": True, "testo": "KORA. The Art of Being. Vento."},
        client=client, base=base, voice_id="voce-di-prova",
    )
    assert client.chiamate == 2, "testo cambiato: la firma va rigenerata"
    assert terzo["ok"] is True
    assert primo["file"]


def test_firma_senza_voice_id_non_inventa_una_voce(tmp_path: Path, monkeypatch):
    """3.7.1-hotfix.1 — «nessuna voce» significa *risoluzione vuota*, non
    «il chiamante non ha passato un ID»: la voce arriva dal profilo e, se non
    c'è, la firma si ferma invece di prendere in prestito un'altra voce."""
    monkeypatch.setattr(
        sonic_signature,
        "risolvi_profilo",
        lambda profilo: {"profilo": profilo, "voice_id": "", "origine": "errore", "modello": ""},
    )
    esito = sonic_signature.genera(
        {"abilitata": True}, client=_ClientFinto(), base=tmp_path / "firma", voice_id=""
    )
    assert esito["ok"] is False
    assert "Voice ID" in esito["motivo"]
    assert esito["chiamate_api"] == 0


class _LibreriaVuota:
    def list_sounds(self):
        return []

    def get_sound(self, sound_id):
        return None


def _designer() -> SoundDesigner:
    designer = SoundDesigner.__new__(SoundDesigner)
    designer.sound_library = _LibreriaVuota()
    designer.engine = None
    return designer


def test_firma_disattivata_non_entra_nel_piano_audio(tmp_path: Path):
    designer = _designer()
    piano = designer.plan_audio(
        scenes=[_scena(1)],
        preset="cinematic_identity",
        include_music=False,
        consenti_silenzio=True,
        firma={"richiesta": False, "montabile": False},
    )
    assert piano["firma"] is None


def test_firma_montata_anche_senza_voiceover(tmp_path: Path):
    file = _asset_approvato(tmp_path / "firma")
    designer = _designer()
    piano = designer.plan_audio(
        scenes=[_scena(1)],
        preset="cinematic_identity",
        include_music=False,
        consenti_silenzio=True,
        firma={
            "montabile": True,
            "file": str(file),
            "durata_sec": 2.2,
            "start_sec": 0.8,
            "volume": 0.9,
            "ducking_musica": True,
            "riuso": True,
        },
    )
    assert piano["firma"]["start_sec"] == 0.8
    assert piano["firma"]["riuso"] is True
    assert piano["firma"]["ducking_musica"] is True


def test_firma_con_voiceover_resta_un_elemento_distinto(tmp_path: Path):
    voce = tmp_path / "voce.mp3"
    voce.write_bytes(b"\x00" * 1024)
    file = _asset_approvato(tmp_path / "firma")
    designer = _designer()
    piano = designer.plan_audio(
        scenes=[_scena(1, spoken_text="Testo narrato.", voiceover_enabled=True)],
        preset="cinematic_identity",
        include_music=False,
        firma={
            "montabile": True,
            "file": str(file),
            "durata_sec": 2.2,
            "start_sec": 0.5,
            "testo": sonic_signature.TESTO_FIRMA,
        },
    )
    assert piano["firma"] is not None
    assert piano["firma"]["testo"] == sonic_signature.TESTO_FIRMA


def test_ducking_musicale_ha_rampe_e_non_gradini():
    filtro = SoundDesigner._ducking_filter(start_sec=10.0, duration_sec=2.0, rampa=0.8)
    assert "volume=" in filtro and "eval=frame" in filtro
    assert "9.200" in filtro and "12.800" in filtro  # ingresso e uscita con rampa
    assert "0.450" in filtro


# --------------------------------------------------------------------------- #
# § 9/10 — audio originale delle clip, durata, intro/outro
# --------------------------------------------------------------------------- #
class _VaultFinto:
    def __init__(self, asset: dict) -> None:
        self.asset = asset

    def get_asset(self, asset_id):
        return self.asset if asset_id == self.asset.get("id") else None

    def get_logo_asset(self):
        return self.asset

    def list_assets(self):
        return [self.asset]


@serve_ffmpeg
def test_clip_senza_traccia_audio_viene_segnalata_non_bloccata(tmp_path: Path):
    video = _clip(tmp_path / "muto.mp4", colore="0x203040")
    vault = _VaultFinto({"id": "a1", "original_path": str(video), "filename": "muto.mp4"})
    scene = [_scena(1, selected_asset_id="a1", original_audio=True, original_audio_volume=0.4)]
    cues, senza = _clip_audio(scene, vault)
    assert cues == []
    assert senza and senza[0]["scena"] == 1
    assert "traccia audio" in senza[0]["motivo"]


@serve_ffmpeg
def test_clip_con_audio_entra_nel_mix_con_trim_e_volume(tmp_path: Path):
    video = tmp_path / "con_audio.mp4"
    subprocess.run(
        [
            FFMPEG, "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "color=c=0x203040:s=540x960:d=3:r=25",
            "-f", "lavfi", "-i", "sine=frequency=300:duration=3",
            "-c:v", "libx264", "-c:a", "aac", "-shortest", str(video),
        ],
        check=True, timeout=180,
    )
    vault = _VaultFinto({"id": "a2", "original_path": str(video), "filename": "con_audio.mp4"})
    scene = [
        _scena(1, selected_asset_id="a2", original_audio=True, original_audio_volume=0.42,
               trim_in_sec=0.5, duration_sec=2.0)
    ]
    cues, senza = _clip_audio(scene, vault)
    assert senza == []
    assert cues and cues[0]["gain"] == pytest.approx(0.42)
    assert cues[0]["trim_in_sec"] == pytest.approx(0.5)


def test_intro_e_outro_entrano_nella_timeline_solo_se_dichiarate(tmp_path: Path):
    logo = {"id": "logo", "original_path": "/tmp/logo.png", "filename": "LOGO KORA.PNG"}
    vault = _VaultFinto(logo)
    scene = [_scena(1), _scena(2, start_sec=3.0, end_sec=6.0)]

    solo_scene, info = _componi_timeline(scene, {}, {}, vault=vault, fps=25)
    assert len(solo_scene) == 2
    assert info["intro_montata"] is False and info["outro_montata"] is False

    con_outro, info2 = _componi_timeline(
        scene, {}, {"tipo": "logo", "durata_secondi": 2.4}, vault=vault, fps=25
    )
    assert info2["outro_montata"] is True
    assert len(con_outro) == 3
    assert con_outro[-1].is_outro is True
    assert con_outro[-1].duration_sec == pytest.approx(2.4)
    assert info2["durata_sec"] == pytest.approx(8.4)


def test_voce_che_non_ci_sta_propone_estensione_non_accelerazione():
    segmenti = [
        {"scene_number": 1, "start_sec": 0.15, "durata_sec": 4.2, "oltre_scena_sec": 0.6}
    ]
    proposta = voiceover_auto.proponi_estensione(segmenti, 3.0)
    assert proposta is not None
    assert proposta["estensione_sec"] > 0
    assert "accelerata" in proposta["nota"]
    assert voiceover_auto.proponi_estensione([], 3.0) is None


# --------------------------------------------------------------------------- #
# § 7 — voiceover automatico nella produzione da JSON
# --------------------------------------------------------------------------- #
def test_preflight_considera_generabile_il_voiceover_con_voice_id(monkeypatch, tmp_path: Path):
    import kora_studio.agents.production_json as pj

    monkeypatch.setattr(pj, "_voice_id_profilo", lambda profilo: "voce-uuid")
    materiale = tmp_path / "clip.mp4"
    materiale.write_bytes(b"\x00" * 32)
    vault = _VaultFinto({"id": "x", "original_path": str(materiale), "filename": "clip.mp4"})
    progetto = {"preferences": {"voiceover_abilitato": True, "reel_spec": {"voce": "brando"}}}
    esito = preflight(progetto, [_scena(1, selected_asset_id="x")], vault=vault, project_dir=tmp_path)
    voce = [c for c in esito["controlli"] if c["controllo"] == "Voiceover"][0]
    assert voce["esito"] == "PASS"
    assert "generabile" in voce["dettaglio"]
    assert esito["ok"] is True


def test_preflight_blocca_voiceover_senza_voce_ni_voice_id(monkeypatch, tmp_path: Path):
    import kora_studio.agents.production_json as pj

    monkeypatch.setattr(pj, "_voice_id_profilo", lambda profilo: "")
    materiale = tmp_path / "clip.mp4"
    materiale.write_bytes(b"\x00" * 32)
    vault = _VaultFinto({"id": "x", "original_path": str(materiale), "filename": "clip.mp4"})
    progetto = {"preferences": {"voiceover_abilitato": True, "reel_spec": {"voce": "brando"}}}
    esito = preflight(progetto, [_scena(1, selected_asset_id="x")], vault=vault, project_dir=tmp_path)
    assert esito["ok"] is False
    assert any(b["controllo"] == "Voiceover" for b in esito["blocchi"])


def test_genera_voiceover_non_chiama_il_motore_senza_testo(tmp_path: Path):
    client = _ClientFinto()
    esito = voiceover_auto.genera_voiceover(
        [_scena(1, voiceover_enabled=False)], client=client, voice_id="voce", cartella=tmp_path
    )
    assert esito["ok"] is False
    assert client.chiamate == 0


def test_genera_voiceover_senza_voice_id_non_chiama(tmp_path: Path):
    client = _ClientFinto()
    esito = voiceover_auto.genera_voiceover(
        [_scena(1, spoken_text="Ciao", voiceover_enabled=True)],
        client=client, voice_id="", cartella=tmp_path,
    )
    assert esito["ok"] is False
    assert "Voice ID" in esito["motivo"]
    assert client.chiamate == 0


def test_protocollo_json_accetta_firma_e_contrasto():
    from kora_studio import reel_spec

    dati = json.loads(json.dumps({
        "formato": "kora-reel/2",
        "progetto": {"titolo": "Prova firma", "voce": "brando", "voiceover_abilitato": False},
        "testi": {"contrasto": {"automatico": True, "rapporto_minimo": 5.0}},
        "audio": {
            "musica": {"brano": "Minimal Cinematic Ambient", "volume": 0.2},
            "firma_vocale": {
                "abilitata": True,
                "profilo": "brando",
                "testo": "KORA. The Art of Being.",
                "usa_asset_approvato": True,
                "posizione": "outro",
                "volume": 0.9,
                "ducking_musica": True,
            },
        },
        "scene": [
            {
                "numero": 1,
                "durata_secondi": 3,
                "materiale": "clip.mp4",
                "testi_schermo": [
                    {"testo": "Prova", "inizio": 0, "fine": 2,
                     "contrasto": {"colore": "ivory", "ombra": {"attiva": True, "opacita": 0.5}}}
                ],
            }
        ],
    }))
    normalizzato = reel_spec.normalizza(dati)
    firma = normalizzato["firma_vocale"]
    assert firma["abilitata"] is True
    assert firma["ducking_musica"] is True
    assert firma["testo"] == "KORA. The Art of Being."
    assert normalizzato["testi_contrasto"]["rapporto_minimo"] == pytest.approx(5.0)
    testo = normalizzato["scene"][0]["testi_schermo"][0]
    assert testo["contrasto"]["colore"] == "ivory"
    assert testo["contrasto"]["ombra"]["opacita"] == pytest.approx(0.5)
    assert testo["contrasto"]["rapporto_minimo"] == pytest.approx(5.0)  # default ereditato


def test_json_senza_firma_resta_senza_firma():
    """3.7.5.2 — «non dichiarata» non è «spenta»: il blocco resta vuoto.

    Fino alla 3.7.5.1 l'assenza del blocco diventava `abilitata: False`, cioè un
    rifiuto che il JSON non aveva mai scritto. Ora l'assenza è `{}` e la
    decisione spetta alla predefinita del brand (`agents.firma.decisione`).
    """
    from kora_studio import reel_spec

    dati = {
        "formato": "kora-reel/2",
        "progetto": {"titolo": "Senza firma", "voiceover_abilitato": False},
        "scene": [{"numero": 1, "durata_secondi": 3, "materiale": "clip.mp4"}],
    }
    normalizzato = reel_spec.normalizza(dati)
    assert normalizzato["firma_vocale"] == {}
    assert "abilitata" not in normalizzato["firma_vocale"]


# --------------------------------------------------------------------------- #
# § 5 — il pannello «Identità sonora» parla con il motore vero
# --------------------------------------------------------------------------- #
@serve_pil
def test_api_palette_e_stato_firma():
    from fastapi.testclient import TestClient

    import kora_studio.api.app as app_module

    client = TestClient(app_module.create_app())
    palette = client.get("/api/brand/palette")
    assert palette.status_code == 200
    assert palette.json()["colori"]["blu_kora"] == "#224C66"
    stato = client.get("/api/brand/firma")
    assert stato.status_code == 200
    assert stato.json()["testo_istituzionale"] == sonic_signature.TESTO_FIRMA


@serve_pil
def test_api_anteprima_testo_restituisce_un_png(tmp_path: Path, monkeypatch):
    from fastapi.testclient import TestClient

    import kora_studio.api.app as app_module
    import kora_studio.config as config

    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "kora_data")
    client = TestClient(app_module.create_app())
    risposta = client.post(
        "/api/testi/anteprima",
        json={"testo": {"testo": "29 · 30 DICEMBRE 2026"}, "luminanza_fondo": 0.9},
    )
    assert risposta.status_code == 200
    assert risposta.headers["content-type"] == "image/png"
    assert risposta.content[:4] == b"\x89PNG"


# --------------------------------------------------------------------------- #
# 3.7.2 — i tre difetti trovati misurando il video, non leggendo il codice
# --------------------------------------------------------------------------- #
@serve_pil
def test_il_colore_deciso_finisce_davvero_nel_png(tmp_path: Path):
    """Lo stile può portare `colore_hex`: non deve scavalcare la decisione.

    Prima `disegna_png` leggeva `stile["colore_hex"]` prima di `stile["colore"]`:
    il blu scelto da `decide` veniva ignorato e il testo restava avorio anche su
    fondo chiaro. Si vedeva solo guardando l'anteprima.
    """
    from PIL import Image

    from kora_studio.agents import text_overlay

    png = text_overlay.disegna_png(
        {"testo": "KORA", "posizione": "center"},
        tmp_path / "blu.png",
        stile={"colore": "#224C66", "colore_hex": "#F7F3EA", "dimensione": 80},
    )
    immagine = Image.open(png)
    pixel = [p[:3] for p in immagine.getdata() if p[3] > 240]
    assert pixel, "il testo deve avere pixel pieni"
    blu = sum(1 for r, g, b in pixel if b > r + 20 and b > 60)
    assert blu > len(pixel) * 0.5, f"il testo è ancora avorio: {pixel[:3]}"


def test_il_margine_di_compressione_non_viene_scavalcato():
    """La richiesta dichiara 4,5: il motore deve puntare a 6,08, non fermarsi a 4,5."""
    from kora_studio.agents import text_contrast as tc

    assert tc.rapporto_effettivo(4.5) == 6.08
    misura = {
        "luminanza_p98": 0.58,
        "luminanza_mediana": 0.3,
        "luminanza_max": 0.9,
        "luminanza_p95": 0.5,
        "distribuzione": [0.06, 0.09, 0.11, 0.2, 0.3, 0.4, 0.5, 0.55, 0.58, 0.7, 0.9],
    }
    esito = tc.decide({"automatico": True, "rapporto_minimo": 4.5}, misura)
    assert esito["rapporto_minimo"] == 6.08
    assert esito["rapporto"] >= 6.08
    assert esito["garantito"] is True


def test_il_fondo_scuro_conta_per_un_testo_scuro():
    """Il caso peggiore per il blu KORA è il fondo **più scuro**, non il più chiaro."""
    from kora_studio.agents import text_contrast as tc

    # fondo per metà cielo chiaro e per metà trave scura
    distribuzione = [0.02, 0.03, 0.04, 0.05, 0.35, 0.6, 0.75, 0.8, 0.82, 0.85, 0.88]
    avorio = tc._rapporto_fondo(tc.luminanza_relativa((247, 243, 234)), distribuzione)
    blu = tc._rapporto_fondo(tc.luminanza_relativa((34, 76, 102)), distribuzione)
    # entrambi devono scontare l'estremo peggiore: nessuno dei due è "gratis"
    assert avorio < 2.0, "l'avorio non può sembrare ottimo su un fondo chiaro"
    assert blu < 3.0, "il blu non può sembrare ottimo attraversando una trave scura"


def test_misura_del_contrasto_su_una_foto(tmp_path: Path):
    """Le scene con foto esistono: il ramo «immagine» non deve sollevare errori."""
    from PIL import Image

    from kora_studio.agents import text_contrast as tc
    from kora_studio.agents import text_overlay

    foto = tmp_path / "chiara.png"
    Image.new("RGB", (1080, 1920), (238, 234, 226)).save(foto)
    maschera = text_overlay.disegna_png({"testo": "KORA", "posizione": "center"}, tmp_path / "m.png", maschera=True)
    box = text_overlay.riquadro_png(maschera)
    misura = tc.misura_lettere(foto, box=box, maschera=maschera, tempi=[0.0])
    assert misura["metodo"] == "immagine"
    assert misura["pixel_lettere"] > 0
    esito = tc.decide({"automatico": True, "rapporto_minimo": 4.5}, misura)
    assert esito["strategia"] in ("blu_su_chiaro", "gradiente_locale", "scrim_localizzato", "sfondo_semitrasparente")
    assert esito["garantito"] is True, esito["nota"]
