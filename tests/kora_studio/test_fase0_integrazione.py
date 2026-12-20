"""Fase 0 — integrazione F0.1 + F0.2 + F0.3 + F0.4 su un progetto realistico.

Verifica che i quattro contratti si parlino: gli elementi testuali canonici alimentano
la timeline, la timeline alimenta le impronte, le impronte decidono cosa rifare, il
manifest chiude il cerchio con gli hash effettivi.
"""

from __future__ import annotations

import json
import struct
import wave
from copy import deepcopy
from pathlib import Path

import pytest

from kora_studio.agents import signature_library, sonic_signature
from kora_studio.agents import firma as modulo_firma
from kora_studio.core import elemento_testo as et
from kora_studio.core import firma_resolver, impronte, manifest_export, timeline


@pytest.fixture()
def ambiente(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    data = tmp_path / "kora_data"
    brand = data / "brand"
    firma_dir = brand / "sonic_signature"
    firma_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(modulo_firma, "BRAND_DIR", brand)
    monkeypatch.setattr(signature_library, "DATA_DIR", data)
    monkeypatch.setattr(sonic_signature, "DATA_DIR", data)

    asset = firma_dir / "kora_sonic_signature.wav"
    campioni = int(round(2.586 * 8000))
    with wave.open(str(asset), "wb") as uscita:
        uscita.setnchannels(1)
        uscita.setsampwidth(2)
        uscita.setframerate(8000)
        uscita.writeframes(struct.pack(f"<{campioni}h", *([0] * campioni)))
    sha = manifest_export.sha_file(asset)
    sonic_signature.scrivi_meta(
        {
            "testo": sonic_signature.TESTO_FIRMA,
            "durata_sec": 2.586,
            "file": str(asset),
            "sha256": sha,
            "approvato": True,
        },
        firma_dir,
    )
    monkeypatch.setattr(firma_resolver, "SHA_ISTITUZIONALE", sha)
    return {"root": tmp_path, "brand": brand, "asset": asset, "sha": sha}


def _progetto() -> dict:
    """Teaser 02 come lo descrive la baseline: 3 scene, 625 frame, firma sull'outro."""
    scene = [
        {
            "scene_number": 1,
            "scene_uid": "a0000001-1111-2222-3333-444444444444",
            "duration_sec": 10.0,
            "selected_asset_id": "clip_01",
            "transition": "dissolvenza",
            "transition_duration_sec": 0.4,
            "screen_texts": [
                {"id": "el:a0000001:0", "ruolo": "titolo", "testo": "Il mare si impara.", "inizio": 0.4, "fine": 4.0},
                {"id": "el:a0000001:1", "ruolo": "nota", "testo": "12 luglio 2027", "inizio": 6.0, "fine": 9.0},
            ],
        },
        {
            "scene_number": 2,
            "scene_uid": "a0000002-1111-2222-3333-444444444444",
            "duration_sec": 10.0,
            "selected_asset_id": "clip_02",
            "screen_texts": [
                {"id": "el:a0000002:0", "ruolo": "editoriale", "testo": "Trentacinque anni.", "inizio": 1.0, "fine": 5.0}
            ],
        },
        {
            "scene_number": 3,
            "scene_uid": "a0000003-1111-2222-3333-444444444444",
            "duration_sec": 5.0,
            "selected_asset_id": "clip_03",
            "is_outro": True,
            "screen_texts": [
                {"id": "el:a0000003:0", "ruolo": "payoff", "testo": "Kora.", "inizio": 0.5, "fine": 3.0}
            ],
        },
    ]
    return {"id": "prj_4775e0f274", "fps": 25, "storyboard": scene}


def _stato(progetto: dict, firma_decisione: dict) -> dict:
    """Il giro completo: F0.4 → F0.3 → F0.1."""
    elementi = []
    for scena in progetto["storyboard"]:
        importati = et.importa(
            scena.get("screen_texts") or [],
            scena=scena["scene_number"],
            durata_scena=scena["duration_sec"],
        )["elementi"]
        scena_elementi = [et.verso_legacy(e) for e in importati]
        elementi.extend(importati)
        scena["elementi"] = scena_elementi
    progetto_pulito = {k: v for k, v in progetto.items()}
    tl = timeline.costruisci(progetto_pulito, firma=firma_decisione)
    traccia_firma = tl["tracce"]["audio"]["firma"]
    nodi = {
        "testi": impronte.nodo_testi(list(elementi)),
        "video": impronte.nodo_video(timeline.scene_da_timeline(tl)),
        "audio": impronte.nodo_audio(
            {
                "firma_id": traccia_firma.get("firma_id"),
                "versione": traccia_firma.get("versione"),
                "sha256": traccia_firma.get("sha256"),
                "durata_sec": traccia_firma.get("durata_sec"),
            }
        ),
    }
    return {"timeline": tl, "nodi": nodi, "stato": impronte.calcola(nodi)}


def test_pipeline_completa(ambiente):
    progetto = _progetto()
    decisione = firma_resolver.risolvi({"stato": "attiva", "firma_id": "istituzionale"}, base=ambiente["brand"])
    assert decisione["montabile"] is True

    esito = _stato(progetto, decisione)
    tl = esito["timeline"]

    # F0.3: base temporale unica
    assert tl["totale_frame"] == 625
    assert timeline.valida(tl)["ok"] is True
    assert tl["tracce"]["audio"]["firma"]["montata"] is True
    assert tl["tracce"]["audio"]["firma"]["sha256"] == ambiente["sha"]

    # F0.4: nessun doppio rendering su tutti gli elementi
    elementi = [e for s in progetto["storyboard"] for e in et.importa(s["elementi"])["elementi"]]
    unico = et.verifica_unico_disegnatore(elementi)
    assert unico["ok"] is True
    assert unico["elementi"] == 4

    # F0.1: tre nodi con impronta, progetto coerente
    stato = esito["stato"]
    assert set(stato["nodi"]) == set(impronte.NODI)
    assert stato["impronta_progetto"]

    # F0.1: manifest con le tre revisioni e gli asset davvero usati
    export = ambiente["root"] / "export.mp4"
    export.write_bytes(b"teaser-02")
    manifest = manifest_export.costruisci(
        export_file=export,
        revisioni={"corrente": 7, "generazione": 6, "export": 6},
        impronte=stato,
        asset=[{"file": ambiente["asset"], "ruolo": "firma"}],
        misure={"w": 1080, "h": 1920, "fps": 25, "frame": 625, "durata_sec": 25.0},
    )
    assert manifest_export.verifica(manifest)["ok"] is True
    assert manifest["asset"][0]["sha256"] == ambiente["sha"]


def test_un_testo_cambiato_non_rifa_il_mix(ambiente):
    decisione = firma_resolver.risolvi({"stato": "attiva", "firma_id": "istituzionale"}, base=ambiente["brand"])
    prima = _stato(_progetto(), decisione)
    modificato = _progetto()
    modificato["storyboard"][1]["screen_texts"][0]["testo"] = "Trentasei anni."
    dopo = _stato(modificato, decisione)

    assert prima["timeline"]["totale_frame"] == dopo["timeline"]["totale_frame"]
    assert prima["timeline"]["impronta"] == dopo["timeline"]["impronta"]  # i tempi non cambiano
    differenze = impronte.invalidati(prima["stato"], dopo["stato"])
    assert differenze["diretti"] == ["testi"]
    assert "mix" in differenze["invariati"]
    assert "audio" in differenze["invariati"]
    revisione = impronte.revisione_necessaria(prima["stato"], dopo["stato"])
    assert revisione["nuova"] is True
    assert "mix" not in revisione["prodotti"]


def test_firma_diversa_rifa_solo_audio_e_dipendenti(ambiente, tmp_path):
    decisione = firma_resolver.risolvi({"stato": "attiva", "firma_id": "istituzionale"}, base=ambiente["brand"])
    prima = _stato(_progetto(), decisione)

    altra = tmp_path / "altra.wav"
    altra.write_bytes(b"altra firma")
    (ambiente["brand"] / "signature").mkdir(parents=True, exist_ok=True)
    (ambiente["brand"] / "signature" / "libreria.json").write_text(
        json.dumps(
            {
                "protocollo": "kora-signature-library/1",
                "firme": [
                    {
                        "id": "firma-alt",
                        "nome": "Altra",
                        "file": str(altra),
                        "sha256": manifest_export.sha_file(altra),
                        "durata_sec": 2.0,
                        "approvata": True,
                    }
                ],
                "predefinita": None,
            }
        ),
        encoding="utf-8",
    )
    seconda = firma_resolver.risolvi({"stato": "attiva", "firma_id": "firma-alt"}, base=ambiente["brand"])
    dopo = _stato(_progetto(), seconda)

    differenze = impronte.invalidati(prima["stato"], dopo["stato"])
    assert differenze["diretti"] == ["audio"]
    assert differenze["tutti"] == ["audio", "piano", "anteprima", "mix", "render", "export"]
    assert "testi" in differenze["invariati"]


def test_progetto_legacy_senza_campi_fase0(ambiente):
    """Un progetto come lo salva la baseline: nessun campo nuovo, nessuna rottura."""
    legacy = {
        "id": "prj_0614530f2c",
        "fps": 25,
        "storyboard": [
            {
                "scene_number": 1,
                "scene_uid": None,
                "duration_sec": 4.0,
                "selected_asset_id": "clip_legacy",
                "screen_texts": [{"testo": "Solo campi piatti", "inizio": 0.0, "fine": 2.0, "stile": {"px": 64}}],
                "voce_da_ignorare": {"x": 1},
            }
        ],
    }
    copia = deepcopy(legacy)
    decisione = firma_resolver.risolvi({"stato": "non_specificata"}, base=ambiente["brand"])
    esito = _stato(legacy, decisione)
    assert esito["timeline"]["totale_frame"] == 100
    assert esito["timeline"]["scene"][0]["uid"] == "scena_01"
    # nessuna scrittura sul progetto in ingresso oltre al campo interno usato dal test
    assert legacy["storyboard"][0]["voce_da_ignorare"] == copia["storyboard"][0]["voce_da_ignorare"]


def test_nessuna_chiamata_di_rete_nei_contratti():
    for modulo in (impronte, manifest_export, timeline, et):
        sorgente = Path(modulo.__file__).read_text(encoding="utf-8")
        for vietato in ("requests.", "httpx.", "urllib.request", "openai", "elevenlabs"):
            assert vietato not in sorgente, f"{modulo.__name__} contiene {vietato}"
    sorgente_resolver = Path(firma_resolver.__file__).read_text(encoding="utf-8")
    assert "sintetizza(" not in sorgente_resolver
    assert "approva_variante(" not in sorgente_resolver


def test_le_costanti_istituzionali_restano_una_sola_verita():
    coerenza = firma_resolver.coerenza_costanti()
    assert coerenza["coerenti"] is True
