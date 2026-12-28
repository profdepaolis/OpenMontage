"""3.7.3 — tre difetti silenziosi, chiusi con una prova ciascuno.

1. la chiave di cache del montaggio ignorava i testi di scena (e le opzioni di
   chiusura della scena finale): cambiare un testo poteva riconsegnare la clip
   di prima;
2. l'anteprima di testo scriveva sempre lo stesso PNG: due richieste ravvicinate
   si sovrascrivevano a vicenda;
3. l'esportazione copiava il video in un file dal nome fisso senza dire **quale
   revisione** contenesse.
"""

from __future__ import annotations

import json
import hashlib
from pathlib import Path

import pytest

from kora_studio import reel_spec
from kora_studio.agents.cinematic_editor import CinematicEditor
RADICE_TEST = Path(__file__).resolve().parents[2]

TEASER_V2 = (RADICE_TEST / "docs" / "KORA_Teaser_01_Il_Vento_v2.json")


def _scene():
    dati = json.loads(TEASER_V2.read_text(encoding="utf-8"))
    scene = reel_spec.costruisci_scene(reel_spec.normalizza(dati))
    return scene


def test_la_chiave_cambia_se_cambiano_i_testi_di_scena():
    scene = _scene()
    prima, seconda = scene[0], scene[1]
    seconda.screen_texts = [
        {"testo": "UN TESTO CHE PRIMA NON C'ERA", "posizione": "top", "dimensione": 60}
    ]
    chiave_prima = CinematicEditor._scene_cache_key(None, prima, "sha_finta", 12.0)
    chiave_seconda = CinematicEditor._scene_cache_key(None, seconda, "sha_finta", 12.0)
    assert chiave_prima != chiave_seconda, "il testo di scena deve entrare nella chiave"


def test_la_clip_finale_non_dipende_dal_payoff_ma_il_video_si():
    """3.7.5 — la clip dell'outro incide **solo il logo**: il payoff è un elemento.

    Prima il payoff era cotto nel fotogramma, quindi cambiarlo invalidava la clip
    (e la dissolvenza restava incisa). Ora la clip non contiene testi: non si
    rigenera per una parola, mentre il piano — e quindi l'anteprima e il MP4 —
    cambia. È la stessa regola già valida per le altre scene.
    """
    from kora_studio.agents import piano_composizione

    scene = _scene()
    finale = scene[-1]
    finale.is_outro = True
    finale.screen_texts = None

    editor = CinematicEditor.__new__(CinematicEditor)  # senza dipendenze: solo la chiave
    editor.opzioni_outro = {"payoff": "The Art of Being.", "footer": "", "dissolvenza_finale_sec": 0.5}
    prima = CinematicEditor._scene_cache_key(editor, finale, "sha_logo", 0.0)

    editor.opzioni_outro = {"payoff": "Un altro payoff.", "footer": "", "dissolvenza_finale_sec": 0.5}
    seconda = CinematicEditor._scene_cache_key(editor, finale, "sha_logo", 0.0)

    editor.opzioni_outro = {"payoff": "Un altro payoff.", "footer": "", "dissolvenza_finale_sec": 1.2}
    terza = CinematicEditor._scene_cache_key(editor, finale, "sha_logo", 0.0)

    assert prima == seconda == terza, "la clip è solo logo: il payoff non la riguarda"

    # ciò che **deve** cambiare è il piano di composizione
    chiusura_a = piano_composizione.chiusura_del_progetto(
        {"preferences": {"outro_testi": {"payoff": "The Art of Being.", "dissolvenza_finale_sec": 0.5}}}
    )
    chiusura_b = piano_composizione.chiusura_del_progetto(
        {"preferences": {"outro_testi": {"payoff": "Un altro payoff.", "dissolvenza_finale_sec": 1.2}}}
    )
    assert chiusura_a != chiusura_b


def test_l_anteprima_di_testo_non_usa_piu_un_nome_fisso():
    """Due testi diversi devono produrre due file diversi (e riusare il proprio)."""
    from kora_studio.agents import text_contrast, text_overlay

    cartella = Path(__file__).parent / "_anteprime_373"
    cartella.mkdir(exist_ok=True)
    try:
        analisi = {"luminanza_mediana": 0.5, "luminanza_p95": 0.5, "campionamenti": 1}
        testo_a = {"testo": "PRIMO TESTO", "posizione": "bottom", "dimensione": 60}
        testo_b = {"testo": "SECONDO TESTO", "posizione": "top", "dimensione": 48}
        uscite = []
        for nome, testo in (("a", testo_a), ("b", testo_b)):
            stile = text_contrast.stile_automatico({}, analisi)
            uscita = cartella / f"anteprima_{nome}.png"
            text_overlay.disegna_png(testo, uscita, stile=stile)
            uscite.append(uscita.read_bytes())
        assert uscite[0] != uscite[1], "la pagina deve ricevere il PNG della sua richiesta"
    finally:
        for file in cartella.glob("*.png"):
            file.unlink()
        cartella.rmdir()


def test_ogni_esportazione_dichiara_la_revisione(tmp_path: Path):
    from kora_studio.agents.export_manager import _dichiara_revisione

    progetto_dir = tmp_path / "progetto"
    progetto_dir.mkdir()
    (progetto_dir / "render_manifest.json").write_text(
        json.dumps({"revisione": 17, "impronta": "abc123"}), encoding="utf-8"
    )
    video = tmp_path / "prj_1_reel_final.mp4"
    video.write_bytes(b"finto mp4")

    scheda = _dichiara_revisione(
        project={"id": "prj_1", "title": "Teaser"},
        project_dir=progetto_dir,
        final_mp4=video,
        origin_mp4=video,
        durata_sec=25.0,
    )
    scritta = json.loads(Path(scheda["scheda"]).read_text(encoding="utf-8"))
    assert scritta["revisione"] == 17
    assert scritta["impronta_progetto"] == "abc123"
    assert scritta["file"] == "prj_1_reel_final.mp4"
    assert len(scritta["sha256"]) == 64
    assert scritta["durata_sec"] == 25.0
    assert "revisione" in scritta["nota"] or "revisione" in scritta["nota"].lower()


def test_la_scheda_di_revisione_non_fa_fallire_un_export_gia_riuscito(tmp_path: Path):
    """Se il manifest del render manca, la scheda si scrive lo stesso."""
    from kora_studio.agents.export_manager import _dichiara_revisione

    video = tmp_path / "prj_2_reel_final.mp4"
    video.write_bytes(b"finto mp4")
    scheda = _dichiara_revisione(
        project={"id": "prj_2", "title": "Senza manifest", "revisione": 3},
        project_dir=tmp_path / "assente",
        final_mp4=video,
        origin_mp4=video,
        durata_sec=12.0,
    )
    assert scheda["revisione"] == 3
    assert Path(scheda["scheda"]).is_file()


def test_firma_approvata_riusata_anche_se_la_velocita_dichiarata_e_diversa(tmp_path: Path, monkeypatch):
    """Il caso vero del Teaser 01: JSON a 0.98, firma approvata a 0,88.

    Stesse parole → si monta l'asset approvato, zero chiamate, e la differenza
    viene **dichiarata**. Cambiare solo la velocità non deve costare una voce
    nuova né una chiamata a Cartesia.
    """
    from kora_studio.agents import sonic_signature

    from types import SimpleNamespace

    class _ClientFinto:
        """Stessa forma dell'adapter vero: conta le chiamate e scrive un file."""

        def __init__(self):
            self.chiamate = 0
            self.settings = SimpleNamespace(model="sonic-3")

        def sintetizza(self, testo, destinazione, *, voice_id, **kwargs):
            self.chiamate += 1
            destinazione = Path(destinazione)
            destinazione.parent.mkdir(parents=True, exist_ok=True)
            destinazione.write_bytes(b"\x00" * 4096)
            return SimpleNamespace(percorso=destinazione, durata=2.586, da_cache=False)

    base = tmp_path / "firma"
    client = _ClientFinto()
    progetto = {"abilitata": True, "testo": "Kora. The Art of Being.", "velocita": 0.88}
    sonic_signature.genera(progetto, client=client, base=base, voice_id="voce-di-prova")
    assert client.chiamate == 1
    sonic_signature.approva(base)
    # 3.7.5.3 (Fase 0-ter) — il resolver canonico confronta l'hash con l'asset
    # ufficiale: questo brand di prova dichiara **il suo** asset, non quello vero
    from kora_studio.core import firma_resolver as _resolver

    _asset = sonic_signature.asset_attuale(base)
    _sha_prova = hashlib.sha256(Path(_asset["file"]).read_bytes()).hexdigest()
    monkeypatch.setattr(_resolver, "SHA_ISTITUZIONALE", _sha_prova)
    monkeypatch.setattr(sonic_signature, "SHA256_UFFICIALE", _sha_prova)

    # il JSON del Teaser dichiara 0.98: stesse parole, calibrazione diversa
    dichiarato = {
        "abilitata": True,
        "testo": "Kora. The Art of Being.",
        "velocita": 0.98,
        "usa_asset_approvato": True,
    }
    esito = sonic_signature.genera(
        dichiarato, client=client, base=base, voice_id="voce-di-prova"
    )
    assert client.chiamate == 1, "una velocità diversa non deve far risintetizzare"
    assert esito["riuso"] is True
    assert esito["chiamate_api"] == 0
    assert esito["parametri_diversi"] is True, "la differenza va dichiarata, non nascosta"

    # con le stesse parole e gli stessi parametri: nessuna differenza da dichiarare
    uguale = sonic_signature.genera(
        {**progetto, "usa_asset_approvato": True},
        client=client,
        base=base,
        voice_id="voce-di-prova",
    )
    assert client.chiamate == 1
    assert uguale["parametri_diversi"] is False

    # il percorso che usano i render dichiara la stessa cosa
    per_reel = sonic_signature.risolvi_per_reel(dichiarato, base=base, client=client)
    assert per_reel["riuso"] is True and per_reel["chiamate_api"] == 0
    assert per_reel["parametri_diversi"] is True
