"""Fase 0-ter · V14 — i contratti del core **dentro** i percorsi operativi.

La Fase 0-bis aveva i contratti (timeline, impronte, elementi testuali, manifest)
ma nessun percorso operativo li usava: erano moduli «da collaudo». Qui si verifica
che il ponte ``agents/integrazione_core.py`` li esegua su un progetto reale e che
il render li registri, senza ricalcolare nulla per conto proprio.

Su `a68ac49` (PRE) il modulo non esiste e questi test falliscono.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import struct
import wave
from pathlib import Path

import pytest

from kora_studio.agents import integrazione_core, render_state, signature_library, sonic_signature
from kora_studio.core import firma_resolver, impronte, manifest_export, timeline

RADICE = pathlib.Path(__file__).resolve().parents[2]


def _progetto(scene: list[dict], **extra) -> dict:
    return {"id": "prj_prova", "fps": 25, "preferences": {}, "storyboard": scene, **extra}


def _scena(numero: int, durata: float, testi: list[dict] | None = None, **extra) -> dict:
    frame = int(round(durata * 25))
    return {
        "scene_number": numero,
        "scene_uid": f"s{numero}",
        "duration_sec": durata,
        "start_sec": 0.0,
        "end_sec": durata,
        "start_frame": 0,
        "end_frame": frame,
        "duration_frames": frame,
        "narrative_goal": "prova",
        "is_outro": False,
        "selected_asset_id": f"asset{numero}",
        "camera_motion": "slow_push_in",
        "transition": "cross_dissolve",
        "screen_texts": testi or [],
        **extra,
    }


def _testo(testo: str, **stile) -> dict:
    return {
        "id": f"t{abs(hash(testo)) % 10000}",
        "testo": testo,
        "inizio": 0.2,
        "fine": 2.0,
        "stile": {"font": "kora_sans", "size": 48, "colore": "#FFFFFF", **stile},
        "posizione": {"x": 0.5, "y": 0.8},
    }


# --------------------------------------------------------------------------- #
# 1. il ponte esiste e produce i tre contratti
# --------------------------------------------------------------------------- #


def test_il_ponte_produce_timeline_elementi_e_impronte() -> None:
    progetto = _progetto([_scena(1, 3.0, [_testo("Ciao")]), _scena(2, 4.0)])
    stato = integrazione_core.stato(progetto, firma={"montabile": False, "motivo": "spenta"})
    assert stato["protocollo"] == "kora-integrazione-core/1"
    assert stato["ok"] is True
    assert stato["timeline"]["protocollo"] == timeline.PROTOCOLLO
    assert stato["testi"]["protocollo"] == "kora-elemento-testo/1"
    assert stato["testi"]["totale"] == 1
    assert stato["impronte"]["protocollo"] == "kora-impronte/1"
    assert set(stato["impronte"]["nodi"]) == set(impronte.NODI)
    assert stato["impronte"]["grafo"]["ok"] is True


def test_la_timeline_canonica_racconta_la_durata_del_progetto() -> None:
    progetto = _progetto([_scena(1, 3.0), _scena(2, 4.5)])
    stato = integrazione_core.stato(progetto)
    assert stato["coerenza"]["durata_coerente"] is True
    assert stato["coerenza"]["durata_timeline_sec"] == pytest.approx(7.5, abs=0.05)
    assert stato["coerenza"]["quantizzazione_frame_sec"] == pytest.approx(0.12, abs=0.01)
    assert stato["coerenza"]["timeline_valida"] is True


def test_un_testo_illeggibile_si_dichiara_e_non_sparisce() -> None:
    storto = {"testo": "", "stile": {"size": "non-un-numero"}}
    progetto = _progetto([_scena(1, 3.0, [storto])])
    stato = integrazione_core.stato(progetto)
    # il contratto accetta o dichiara: in nessun caso il testo svanisce senza traccia
    assert stato["testi"]["totale"] + len(stato["testi"]["ignorati"]) == 1


def test_identificativi_duplicati_sono_dichiarati() -> None:
    doppio = _testo("Ciao")
    progetto = _progetto([_scena(1, 3.0, [doppio, dict(doppio)])])
    stato = integrazione_core.stato(progetto)
    assert stato["testi"]["duplicati"]
    assert any("duplicati" in avviso for avviso in stato["avvisi"])


# --------------------------------------------------------------------------- #
# 2. le impronte discriminano: cambiare un testo non invalida il video
# --------------------------------------------------------------------------- #


def test_cambiare_un_testo_cambia_solo_il_nodo_testi() -> None:
    base = _progetto([_scena(1, 3.0, [_testo("Ciao")]), _scena(2, 4.0)])
    variante = _progetto([_scena(1, 3.0, [_testo("Ciao a tutti")]), _scena(2, 4.0)])
    prima = integrazione_core.stato(base)["impronte"]["nodi"]
    dopo = integrazione_core.stato(variante)["impronte"]["nodi"]
    assert prima["testi"] != dopo["testi"]
    assert prima["video"] == dopo["video"]
    assert prima["render"] != dopo["render"]


def test_la_firma_entra_nell_impronta_dell_audio() -> None:
    progetto = _progetto([_scena(1, 3.0), _scena(2, 4.0)])
    montata = {"montabile": True, "file": "/tmp/firma.wav", "durata_sec": 2.586,
               "sha256": "c" * 64, "posizione": "outro", "firma_id": "istituzionale",
               "versione": 1}
    spenta = {"montabile": False, "motivo": "firma disattivata"}
    con = integrazione_core.stato(progetto, firma=montata)["impronte"]["nodi"]
    senza = integrazione_core.stato(progetto, firma=spenta)["impronte"]["nodi"]
    assert con["audio"] != senza["audio"]


def test_la_firma_montata_finisce_nella_timeline_canonica() -> None:
    progetto = _progetto([_scena(1, 3.0), _scena(2, 4.0)])
    firma = {"montabile": True, "file": "/tmp/firma.wav", "durata_sec": 2.586,
             "sha256": "d" * 64, "posizione": "outro", "firma_id": "istituzionale",
             "versione": 1}
    stato = integrazione_core.stato(progetto, firma=firma)
    traccia = stato["timeline"]["tracce"]["audio"]["firma"]
    assert traccia["montata"] is True
    assert traccia["durata_sec"] == pytest.approx(2.586, abs=0.01)
    assert traccia["fine_frame"] > traccia["inizio_frame"]
    assert stato["coerenza"]["firma_coerente"] is True


# --------------------------------------------------------------------------- #
# 3. il manifest canonico dell'export: tre revisioni e stato
# --------------------------------------------------------------------------- #


def test_il_manifest_di_export_congela_tre_revisioni(tmp_path: Path) -> None:
    export = tmp_path / "reel.mp4"
    export.write_bytes(b"mp4-di-prova")
    progetto = _progetto([_scena(1, 3.0), _scena(2, 4.0)])
    contratto = integrazione_core.stato(progetto)
    manifest = integrazione_core.manifest_di_export(
        contratto,
        export_file=export,
        revisioni={"corrente": 7, "generazione": 6, "export": 6},
        misure={"durata_sec": 7.0, "frame_totali": 175},
        impronta_render=contratto["impronte"]["nodi"]["render"],
    )
    assert manifest["protocollo"] == manifest_export.PROTOCOLLO
    assert manifest["revisioni"] == {"corrente": 7, "generazione": 6, "export": 6}
    assert manifest["revisioni_distinte"] is True
    assert manifest["export"]["sha256"] == hashlib.sha256(b"mp4-di-prova").hexdigest()
    assert manifest["impronta_snapshot"]
    assert manifest_export.verifica(manifest, verifica_asset=False)["ok"] is True


def test_lo_stato_del_manifest_dice_fresco_o_obsoleto(tmp_path: Path) -> None:
    export = tmp_path / "reel.mp4"
    export.write_bytes(b"mp4")
    contratto = integrazione_core.stato(_progetto([_scena(1, 3.0)]))
    manifest = integrazione_core.manifest_di_export(
        contratto,
        export_file=export,
        revisioni={"corrente": 3, "generazione": 3, "export": 3},
        impronta_render=contratto["impronte"]["nodi"]["render"],
    )
    fresco = integrazione_core.stato_manifest(
        manifest, firma={"impronta_render": contratto["impronte"]["nodi"]["render"]}
    )
    assert fresco["stato"] == "fresco"
    obsoleto = integrazione_core.stato_manifest(
        manifest, firma={"impronta_render": "e" * 64}
    )
    assert obsoleto["stato"] == "obsoleto"
    assert obsoleto["storico_valido"] is True


# --------------------------------------------------------------------------- #
# 4. il render registra i contratti
# --------------------------------------------------------------------------- #


def test_il_render_registra_i_contratti_e_il_manifest_canonico() -> None:
    sorgente = (RADICE / "kora_studio/agents/production_json.py").read_text(encoding="utf-8")
    assert "integrazione_core" in sorgente
    assert "manifest_core.json" in sorgente
    assert "contratti_core" in sorgente
    # nessun ricalcolo parallelo: il render non ricostruisce le impronte a mano
    assert "impronte.nodi_da_progetto" not in sorgente


def test_l_impronta_del_render_dipende_dall_asset_della_firma(tmp_path: Path, monkeypatch) -> None:
    """Cambiare l'asset della firma invalida il render: è la promessa della cache."""
    data_dir = tmp_path / "kora_data"
    brand_dir = data_dir / "brand"
    firma_dir = brand_dir / "sonic_signature"
    monkeypatch.setattr(sonic_signature, "DATA_DIR", data_dir)
    monkeypatch.setattr(signature_library, "DATA_DIR", data_dir)
    firma_dir.mkdir(parents=True, exist_ok=True)
    asset = firma_dir / "kora_sonic_signature.wav"
    campioni = int(2.0 * 44100)
    with wave.open(str(asset), "wb") as uscita:
        uscita.setnchannels(1)
        uscita.setsampwidth(2)
        uscita.setframerate(44100)
        uscita.writeframes(struct.pack(f"<{campioni}h", *([1] * campioni)))
    sha = hashlib.sha256(asset.read_bytes()).hexdigest()
    monkeypatch.setattr(firma_resolver, "SHA_ISTITUZIONALE", sha)
    monkeypatch.setattr(sonic_signature, "SHA256_UFFICIALE", sha)
    sonic_signature.scrivi_meta(
        {"file": str(asset), "sha256": sha, "durata_sec": 2.0, "approvato": True}, firma_dir
    )

    progetto = {
        "id": "prj_render",
        "fps": 25,
        "preferences": {"firma_vocale": {"stato": "attiva"}},
        "storyboard": [_scena(1, 3.0)],
    }
    prima = render_state.impronta_progetto(progetto, impianto=None, opzioni_outro=None)

    # stesso progetto, asset diverso: l'impronta deve cambiare
    altro = firma_dir / "kora_sonic_signature.wav"
    campioni = int(2.0 * 44100)
    with wave.open(str(altro), "wb") as uscita:
        uscita.setnchannels(1)
        uscita.setsampwidth(2)
        uscita.setframerate(44100)
        uscita.writeframes(struct.pack(f"<{campioni}h", *([9] * campioni)))
    dopo = render_state.impronta_progetto(progetto, impianto=None, opzioni_outro=None)
    assert prima != dopo
    nodo = render_state._nodo_audio(progetto, __import__("kora_studio.agents.firma", fromlist=["x"]))
    assert nodo["risoluzione"]["montabile"] is False, "asset alterato: il render lo dichiara"
    assert nodo["risoluzione"]["codice_blocco"] == "istituzionale_alterato"
