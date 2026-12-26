"""RC 3.7.5.3-consolidato — prove delle correzioni del 2026-12-26.

Il collaudo tecnico sul Mac Intel (sessione KORA_COLLAUDO_20261226T213106Z_9af926)
non è stato superato. Le correzioni applicate qui vengono esercitate fuori dal
Mac: sono prove di unità e di integrazione sintetica, non il collaudo Mac Intel.
Mac Intel reale: NOT_TESTED in questo ambiente.
"""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[2]
T_ANALISI = RADICE / "tools" / "collaudo_3753" / "analisi_stadi_3753.py"
T_RENDER = RADICE / "tools" / "collaudo_3753" / "collaudo_render_reale_3753.py"
T_AMBIENTE = RADICE / "tools" / "collaudo_3753" / "ambiente_python_3753.py"


def _modulo(percorso: Path, nome: str):
    specifica = importlib.util.spec_from_file_location(nome, percorso)
    modulo = importlib.util.module_from_spec(specifica)
    specifica.loader.exec_module(modulo)  # type: ignore[union-attr]
    return modulo


# ---------------------------------------------------------------- testi (F)
def _scena(numero: int, *, elementi=None, screen_texts=None, **extra):
    scena = {
        "scene_number": numero,
        "start_frame": 0,
        "end_frame": 25,
        "duration_frames": 25,
        "start_sec": 0.0,
        "end_sec": 1.0,
        "duration_sec": 1.0,
    }
    if elementi is not None:
        scena["elementi"] = elementi
    if screen_texts is not None:
        scena["screen_texts"] = screen_texts
    scena.update(extra)
    return scena


def test_conta_testi_legge_la_forma_del_renderer():
    modulo = _modulo(T_ANALISI, "analisi_stadi_3753")
    scene = [
        _scena(1, screen_texts=[{"testo": "KORA", "inizio": 0.0, "fine": 1.0}]),
        _scena(2, elementi=[{"id": "el:1", "ruolo": "editoriale", "testo": "Il mare si impara", "attivo": True}]),
        _scena(3, screen_texts=[{"testo": "un passo alla volta"}]),
        _scena(4, elementi=[{"id": "el:2", "ruolo": "cta", "testo": "Prenota il tuo corso", "attivo": True}]),
        _scena(5, screen_texts=[{"testo": "Kora. The Art of Being."}]),
        _scena(6),  # scena senza testo: non conta
        _scena(7, elementi=[{"id": "el:3", "ruolo": "sottotitolo", "testo": "solo sottotitolo", "attivo": True}]),
    ]
    esito = modulo._conta_testi(scene)
    assert esito["scene_con_testo"] == 5
    assert {v["indice"] for v in esito["testi"]} == {0, 1, 2, 3, 4}


def test_sottotitoli_nel_mirror_non_contano():
    modulo = _modulo(T_ANALISI, "analisi_stadi_3753")
    scene = [
        _scena(1, screen_texts=[{"testo": "solo sottotitolo", "ruolo": "sottotitolo"}]),
        _scena(2, screen_texts=[{"testo": "testo vero", "ruolo": "editoriale"}]),
        _scena(3, screen_texts=[{"testo": "spento", "attivo": False}]),
    ]
    esito = modulo._conta_testi(scene)
    assert esito["scene_con_testo"] == 1
    assert esito["testi"][0]["indice"] == 1


def test_conta_testi_elementi_filtrati_e_distinti():
    modulo = _modulo(T_ANALISI, "analisi_stadi_3753")
    scene = [
        _scena(
            1,
            elementi=[
                {"id": "a", "ruolo": "editoriale", "testo": "  stesso testo  ", "attivo": True},
                {"id": "b", "ruolo": "editoriale", "testo": "stesso testo", "attivo": True},  # doppione
                {"id": "c", "ruolo": "editoriale", "testo": "", "attivo": True},  # vuoto
                {"id": "d", "ruolo": "editoriale", "testo": "spento ma presente", "attivo": False},  # inattivo
            ],
        )
    ]
    esito = modulo._conta_testi(scene)
    assert esito["scene_con_testo"] == 1
    assert esito["testi"][0]["testi_distinti"] == 1


def test_render_reale_testi_per_scena_5_di_riferimento():
    modulo = _modulo(T_RENDER, "collaudo_render_reale_3753")
    scene = [
        _scena(1, screen_texts=[{"testo": "Uno"}]),
        _scena(2, elementi=[{"ruolo": "editoriale", "testo": "Due", "attivo": True}]),
        _scena(3, screen_texts=[{"testo": "Tre"}]),
        _scena(4, elementi=[{"ruolo": "payoff", "testo": "Quattro", "attivo": True}]),
        _scena(5, screen_texts=[{"testo": "Cinque"}]),
        _scena(6),
        _scena(7),
    ]
    trovati = modulo._testi_per_scena(scene)
    assert len(trovati) == 5
    assert [n for n, _ in trovati] == [1, 2, 3, 4, 5]


# ---------------------------------------------------- ambiente python (C)
def test_candidati_preferiscono_la_venv_dell_installazione(monkeypatch):
    monkeypatch.setenv("KORA_COLLAUDO_PYTHON", "/usr/bin/python3")
    modulo = _modulo(T_AMBIENTE, "ambiente_python_3753")
    ordine = [origine for _, origine in modulo.candidati(Path("/tmp/installazione"))]
    assert ordine[0] == "radice/.venv"
    assert ordine.index("radice/.venv") < ordine.index("KORA_COLLAUDO_PYTHON")


def test_candidati_senza_venv_ricadono_su_interprete_esplicito(monkeypatch):
    monkeypatch.setenv("KORA_COLLAUDO_PYTHON", "/usr/bin/python3")
    modulo = _modulo(T_AMBIENTE, "ambiente_python_3753")
    ordine = modulo.candidati(Path("/tmp/inesistente-kora"))
    origini = [origine for _, origine in ordine]
    assert "KORA_COLLAUDO_PYTHON" in origini


# ---------------------------------------------------- grafo/eseguibili (D)
def test_trova_grafo_accetta_solo_il_grafo_reale(tmp_path):
    modulo = _modulo(T_ANALISI, "analisi_stadi_3753")
    assert modulo._trova_grafo(tmp_path) == ""
    (tmp_path / "render_state.json").write_text('{"finto": true}', encoding="utf-8")
    # render_state.json non è un manufatto del motore: non lo si accetta come grafo
    assert modulo._trova_grafo(tmp_path) == ""
    (tmp_path / "render_graph.json").write_text(
        json.dumps({"eseguibili": {"voce": {"sha256": "abc", "versione": "ffmpeg 8.0.1"}}}),
        encoding="utf-8",
    )
    trovato = modulo._trova_grafo(tmp_path)
    assert trovato.startswith("render_graph.json")


def test_manifest_eseguibili_legge_render_graph(tmp_path):
    modulo = _modulo(T_ANALISI, "analisi_stadi_3753")
    progetto = tmp_path / "progetto"
    progetto.mkdir()
    (progetto / "render_graph.json").write_text(
        json.dumps({"eseguibili": {"voce": {"sha256": "a" * 64, "versione": "8.0.1"},
                                   "ffprobe": {"sha256": "b" * 64, "versione": "8.0.1"}}}),
        encoding="utf-8",
    )
    esito = modulo._trova_manifest_eseguibili(tmp_path, progetto)
    assert esito.startswith("render_graph.json")
    assert "eseguibili" in esito or "voci" in esito


# ------------------------------------------------------------- firma (E/G)
def test_trova_firma_per_impronta(tmp_path, monkeypatch):
    modulo = _modulo(T_ANALISI, "analisi_stadi_3753")
    firma = tmp_path / "kora_data" / "brand" / "sonic_signature" / "firma_istituzionale.mp3"
    firma.parent.mkdir(parents=True)
    import hashlib

    contenuto = b"firma-reale-di-prova" * 1024
    firma.write_bytes(contenuto)
    impronta = hashlib.sha256(contenuto).hexdigest()
    # con l'asset reale la firma si riconosce dalla costante: qui la costante
    # (solo nel processo di prova) coincide con la fixture
    monkeypatch.setattr(modulo, "SHA_ISTITUZIONALE", impronta)
    trovato = modulo._trova_firma_istituzionale(tmp_path)
    assert trovato == str(firma)
    # un nome qualsiasi non basta: un file diverso con la stessa estensione non passa
    altro = firma.with_name("altra_copia_del_nome.mp3")
    altro.write_bytes(b"non-la-firma" * 512)
    assert modulo._trova_firma_istituzionale(tmp_path) == str(firma)


def test_sessione_base_default_persistente(monkeypatch, tmp_path):
    monkeypatch.setenv("KORA_COLLAUDO_BASE", str(tmp_path / "evidenze"))
    modulo = _modulo(RADICE / "tools" / "collaudo_3753" / "sessione_collaudo_3753.py", "sessione_collaudo_3753")
    dati = modulo.crea(Path(os.environ["KORA_COLLAUDO_BASE"]))
    assert Path(dati["sessione"]).is_relative_to(tmp_path)
    assert (Path(dati["sessione"]) / "evidenze").is_dir()
