"""RC5 · A-RC4-11 — gli eseguibili dichiarati nel manifest, e verificabili.

Perché questi test
------------------
Il manifest di export dichiarava gli asset ma non **con quale FFmpeg** era stato
prodotto il file: due render fatti con binari diversi erano indistinguibili. Qui
si verifica che il blocco ``eseguibili`` ci sia, che dichiari anche l'**assenza**
(presente: false), che la verifica non riscriva niente, e che un manifest scritto
prima della 3.7.5.3 resti valido con un avviso — non bocciato per cortesia.
"""

from __future__ import annotations

import json
from pathlib import Path

from kora_studio.core import eseguibili, manifest_export


def _export(tmp_path: Path) -> Path:
    file = tmp_path / "reel.mp4"
    file.write_bytes(b"\x00" * 2048)
    return file


def _manifest(tmp_path: Path, **extra) -> dict:
    return manifest_export.costruisci(
        export_file=_export(tmp_path),
        revisioni={"corrente": 28, "generazione": 27, "export": 27},
        impronte={"nodi": {"render": "a" * 64}, "impronta_progetto": "b" * 64},
        misure={"frame_finale": 625},
        **extra,
    )


# ------------------------------------------------------------------ il blocco c'è
def test_il_manifest_dichiara_gli_eseguibili_reali(tmp_path):
    """ffmpeg c'è e si dichiara con percorso, versione, SHA-256 e origine."""
    manifest = _manifest(tmp_path)
    blocco = manifest["eseguibili"]
    assert blocco["protocollo"] == "kora-eseguibili/1"
    assert blocco["rilevati_il"]

    ffmpeg = blocco["voci"]["ffmpeg"]
    assert ffmpeg["presente"] is True
    assert Path(ffmpeg["percorso"]).is_file()
    assert ffmpeg["versione"], "la versione va misurata, non lasciata vuota"
    assert len(ffmpeg["sha256"]) == 64
    assert ffmpeg["origine"] in {"PATH", "venv", "imageio-ffmpeg", "runtime", "esplicito"}

    # su questa macchina ffprobe non c'è: va **dichiarato** assente, non omesso
    ffprobe = blocco["voci"]["ffprobe"]
    if not ffprobe["presente"]:
        assert ffprobe["sha256"] is None
        assert "assente" in ffprobe["nota"].lower()
        assert "ffprobe" in blocco["mancanti"]


def test_un_manifest_con_eseguibili_si_verifica_senza_avvisi(tmp_path):
    manifest = _manifest(tmp_path)
    esito = manifest_export.verifica(manifest, verifica_asset=False)
    assert esito["ok"] is True, esito["errori"]
    assert esito["eseguibili"]["stato"] == "verificato"
    assert esito["eseguibili"]["avvisi"] == []
    assert esito["eseguibili"]["riscritto"] is False
    assert esito["avvisi"] == []


def test_un_manifest_storico_senza_blocco_resta_valido_con_avviso(tmp_path):
    """Un manifest scritto prima della 3.7.5.3 non diventa invalido: si dichiara."""
    manifest = _manifest(tmp_path, eseguibili=False)
    assert manifest["eseguibili"] is None
    esito = manifest_export.verifica(manifest, verifica_asset=False)
    assert esito["ok"] is True, esito["errori"]
    assert esito["eseguibili"]["stato"] == "assente"
    assert any("non dichiara gli eseguibili" in avviso for avviso in esito["avvisi"])


# ---------------------------------------------- l'assenza dichiarata è un dato vero
def test_una_assenza_dichiarata_e_ancora_vera_non_e_un_incoerenza():
    blocco = eseguibili.blocco_eseguibili()
    esito = eseguibili.verifica_blocco(blocco)
    for nome, voce in esito["voci"].items():
        if blocco["voci"][nome]["presente"] is False:
            assert voce["stato"] == "assenza_ancora_vera", voce
    # l'assenza dichiarata non produce avvisi: è la verità, non una mancanza
    assert esito["avvisi"] == []


# ------------------------------------------- un binario diverso è un avviso, non una riscrittura
def test_un_binario_diverso_e_un_avviso_e_non_una_riscrittura(tmp_path):
    manifest = _manifest(tmp_path)
    originale = json.loads(json.dumps(manifest))
    manifest["eseguibili"]["voci"]["ffmpeg"]["sha256"] = "0" * 64

    esito = manifest_export.verifica(manifest, verifica_asset=False)
    assert esito["ok"] is True, "un binario diverso non rende invalido il manifest storico"
    assert esito["eseguibili"]["voci"]["ffmpeg"]["stato"] == "diverso"
    assert any("binario diverso" in avviso for avviso in esito["avvisi"])
    assert manifest["eseguibili"]["voci"]["ffmpeg"]["sha256"] == "0" * 64, "la verifica non riscrive"
    assert originale["eseguibili"]["voci"]["ffmpeg"]["sha256"] != "0" * 64


def test_un_binario_comparso_o_scomparso_si_dichiara(tmp_path):
    manifest = _manifest(tmp_path)
    ffmpeg = manifest["eseguibili"]["voci"]["ffmpeg"]

    # dichiarato assente, ma il binario c'è: "comparso"
    comparso = json.loads(json.dumps(manifest))
    comparso["eseguibili"]["voci"]["ffmpeg"] = {
        **ffmpeg,
        "presente": False,
        "sha256": None,
        "versione": None,
        "percorso": None,
    }
    esito = eseguibili.verifica_blocco(comparso["eseguibili"])
    assert esito["voci"]["ffmpeg"]["stato"] == "comparso"
    assert any("comparso" in avviso for avviso in esito["avvisi"])

    # dichiarato presente ma percorso inesistente: "scomparso"
    scomparso = json.loads(json.dumps(manifest))
    scomparso["eseguibili"]["voci"]["ffmpeg"]["percorso"] = str(tmp_path / "non_esiste_ffmpeg")
    esito = eseguibili.verifica_blocco(scomparso["eseguibili"])
    assert esito["voci"]["ffmpeg"]["stato"] == "scomparso"
    assert any("non più presente" in avviso for avviso in esito["avvisi"])


# ------------------------------------------------ il manifest di export del core lo porta
def test_il_manifest_di_export_del_core_porta_gli_eseguibili(tmp_path):
    manifest = _manifest(tmp_path)
    scritto = manifest_export.scrivi(manifest, tmp_path / "manifest.json")
    riletto = manifest_export.leggi(tmp_path / "manifest.json")
    assert riletto["eseguibili"]["voci"]["ffmpeg"]["sha256"] == manifest["eseguibili"]["voci"]["ffmpeg"]["sha256"]
    assert len(scritto["sha256"]) == 64

    riepilogo = manifest_export.riepilogo(riletto)
    assert riepilogo["misure"]["frame_finale"] == 625
