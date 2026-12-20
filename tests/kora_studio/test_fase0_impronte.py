"""Fase 0 / F0.1 — impronte per nodo, invalidazione selettiva, propagazione.

Collaudi del mandato coperti qui:
1. invalidazione selettiva corretta, **inclusi i nodi dipendenti**;
   «nessuna nuova revisione per operazioni prive di modifiche».
"""

from __future__ import annotations

from copy import deepcopy

from kora_studio.core import impronte


def _base() -> dict:
    return {
        "testi": impronte.nodo_testi(
            [
                {"id": "el:a0000000:0", "scena": 1, "contenuto": "Il mare si impara."},
                {"id": "el:a0000000:1", "scena": 1, "contenuto": "12 luglio 2027"},
            ]
        ),
        "video": impronte.nodo_video(
            [
                {"numero": 1, "uid": "scena_01", "durata_sec": 5.0, "asset": "clip_01"},
                {"numero": 2, "uid": "scena_02", "durata_sec": 5.0, "asset": "clip_02"},
            ]
        ),
        "audio": impronte.nodo_audio(
            {"firma_id": "istituzionale", "versione": 1, "sha256": "a" * 64, "durata_sec": 2.586}
        ),
    }


def test_calcolo_deterministico():
    prima = impronte.calcola(_base())
    dopo = impronte.calcola(_base())
    assert prima["impronta_progetto"] == dopo["impronta_progetto"]
    assert prima["protocollo"] == "kora-impronte/1"
    assert set(prima["nodi"]) == set(impronte.NODI)


def test_ogni_nodo_ha_payload_e_dipendenze():
    stato = impronte.calcola(_base())
    for nome in impronte.NODI:
        nodo = stato["nodi"][nome]
        assert len(nodo["impronta"]) == 64
        assert len(nodo["impronta_payload"]) == 64
        assert nodo["dipende_da"] == list(impronte.DIPENDENZE[nome])


def test_cambio_di_un_testo_non_tocca_il_mix():
    prima = impronte.calcola(_base())
    modificato = _base()
    modificato["testi"] = impronte.nodo_testi(
        [
            {"id": "el:a0000000:0", "scena": 1, "contenuto": "Il mare si insegna."},
            {"id": "el:a0000000:1", "scena": 1, "contenuto": "12 luglio 2027"},
        ]
    )
    dopo = impronte.calcola(modificato)
    differenze = impronte.invalidati(prima, dopo)

    assert differenze["diretti"] == ["testi"]
    assert "mix" in differenze["invariati"]
    assert differenze["tutti"] == ["testi", "piano", "anteprima", "render", "export"]
    # il mix dipende solo dall'audio: non va rifatto per una virgola in un testo
    assert "mix" not in differenze["tutti"]


def test_cambio_audio_propaga_a_mix_render_export():
    prima = impronte.calcola(_base())
    modificato = _base()
    modificato["audio"] = impronte.nodo_audio(
        {"firma_id": "istituzionale", "versione": 1, "sha256": "b" * 64, "durata_sec": 2.586}
    )
    differenze = impronte.invalidati(prima, impronte.calcola(modificato))
    assert differenze["diretti"] == ["audio"]
    assert differenze["tutti"] == ["audio", "piano", "anteprima", "mix", "render", "export"]
    assert "testi" in differenze["invariati"] and "video" in differenze["invariati"]


def test_cambio_video_non_tocca_il_mix_ma_tocca_l_anteprima():
    prima = impronte.calcola(_base())
    modificato = _base()
    modificato["video"] = impronte.nodo_video(
        [{"numero": 1, "uid": "scena_01", "durata_sec": 6.0, "asset": "clip_01"}]
    )
    differenze = impronte.invalidati(prima, impronte.calcola(modificato))
    assert differenze["diretti"] == ["video"]
    assert "anteprima" in differenze["tutti"]
    assert "mix" not in differenze["tutti"]


def test_nessuna_revisione_quando_non_cambia_nulla():
    stato = impronte.calcola(_base())
    esito = impronte.revisione_necessaria(stato, impronte.calcola(_base()))
    assert esito["nuova"] is False
    assert "identiche" in esito["motivo"]
    assert esito["nodi"] == []


def test_revisione_al_primo_stato():
    esito = impronte.revisione_necessaria(None, impronte.calcola(_base()))
    assert esito["nuova"] is True
    assert "primo stato" in esito["motivo"]


def test_revisione_necessaria_quando_cambia_un_testo():
    prima = impronte.calcola(_base())
    modificato = _base()
    modificato["testi"]["elementi"][0]["contenuto"] = "Diverso"
    esito = impronte.revisione_necessaria(prima, impronte.calcola(modificato))
    assert esito["nuova"] is True
    assert esito["prodotti"] == ["testi", "piano", "anteprima", "render", "export"]


def test_prodotti_da_rifare_in_ordine_canonico():
    assert impronte.prodotti_da_rifare(["audio"]) == [
        "audio",
        "piano",
        "anteprima",
        "mix",
        "render",
        "export",
    ]
    # ordine canonico anche se l'ingresso è disordinato
    assert impronte.prodotti_da_rifare(["export", "testi"]) == [
        "testi",
        "piano",
        "anteprima",
        "render",
        "export",
    ]


def test_panoramica_copre_tutti_i_nodi():
    vista = impronte.panoramica()
    assert vista["protocollo"] == "kora-impronte/1"
    assert set(vista["nodi"]) == set(impronte.NODI)
    assert vista["nodi"]["piano"]["dipende_da"] == ["testi", "video", "audio"]


def test_nodi_da_progetto_non_modifica_l_ingresso():
    progetto = {
        "fps": 25,
        "storyboard": [
            {
                "scene_number": 1,
                "scene_uid": "a0000000-1111",
                "duration_sec": 5.0,
                "selected_asset_id": "clip_01",
                "screen_texts": [{"testo": "Ciao", "inizio": 0.0, "fine": 2.0}],
            }
        ],
    }
    copia = deepcopy(progetto)
    nodi = impronte.nodi_da_progetto(progetto, firma={"firma_id": "istituzionale"})
    assert set(nodi) == {"testi", "video", "audio"}
    assert progetto == copia
    assert nodi["testi"]["elementi"][0]["testo"] == "Ciao"


def test_impronta_progetto_cambia_se_cambia_qualsiasi_nodo():
    riferimento = impronte.calcola(_base())["impronta_progetto"]
    for nodo in ("testi", "video", "audio"):
        modificato = _base()
        if nodo == "testi":
            modificato["testi"] = impronte.nodo_testi([{"id": "x", "contenuto": "altro"}])
        elif nodo == "video":
            modificato["video"] = impronte.nodo_video([{"numero": 9}])
        else:
            modificato["audio"] = impronte.nodo_audio({"firma_id": "altra"})
        assert impronte.calcola(modificato)["impronta_progetto"] != riferimento


def test_impronta_stabile_rispetto_all_ordine_delle_chiavi():
    a = impronte.impronta({"b": 1, "a": 2})
    b = impronte.impronta({"a": 2, "b": 1})
    assert a == b
