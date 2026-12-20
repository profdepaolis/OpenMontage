"""Fase 0-bis / V05 — un solo responsabile del disegno per ogni elemento.

Mandato 0-bis (V05, F0.3): un ID è **un** livello. Due copie identiche si riducono a una
(deduplicazione dichiarata); due copie con contenuto diverso non sono una scelta, sono un
difetto: si dichiarano come `doppioni` e non si disegnano due volte. Il renderer nativo è
il predefinito; un motore esterno non disponibile è un fallback **dichiarato**.

Sulla Fase 0 consegnata il controllo guardava solo i motori: due copie dello stesso ID
con lo stesso motore passavano con `ok: True`. Questi collaudi fallivano.
"""

from __future__ import annotations

from kora_studio.core import elemento_testo as et


def _testo(ident: str = "t1", contenuto: str = "Il vento cambia.", **extra) -> dict:
    elemento = et.normalizza(
        {"id": ident, "testo": contenuto, "inizio": 0.0, "fine": 3.0, **extra},
        scena=1,
        durata_scena=5.0,
    )
    return elemento


def test_la_copia_identica_viene_deduplicata_e_dichiarata():
    elemento = _testo()
    esito = et.verifica_unico_disegnatore([elemento, dict(elemento)])

    assert esito["ok"] is True
    assert esito["strati"] == 1
    assert esito["deduplicati"] == ["t1"]
    assert esito["doppioni"] == []
    assert sum(1 for v in esito["disegnatori"] if v["id"] == "t1") == 1


def test_due_copie_diverse_dello_stesso_id_sono_un_doppione_dichiarato():
    primo = _testo(contenuto="Il vento cambia.")
    secondo = _testo(contenuto="Il vento resta.")
    esito = et.verifica_unico_disegnatore([primo, secondo])

    assert esito["ok"] is False
    assert esito["doppioni"] == ["t1"]
    # un ID resta **un** livello: la seconda copia non si disegna e il difetto si dichiara
    assert esito["strati"] == 1
    assert esito["disegnatori"][0]["copie"] == 2


def test_il_motore_nativo_e_il_predefinito_e_l_esterno_e_un_fallback_dichiarato():
    elemento = _testo(engine="hyperframes")
    esito = et.verifica_unico_disegnatore([elemento], disponibili=("nativo",))

    assert esito["ok"] is True
    voce = esito["disegnatori"][0]
    assert voce["engine"] == "nativo"
    assert voce["richiesto"] == "hyperframes"
    assert voce["fallback"] is True
    assert esito["fallback"][0]["id"] == "t1"


def test_elementi_diversi_restano_diversi():
    esito = et.verifica_unico_disegnatore([_testo("t1"), _testo("t2")])
    assert esito["ok"] is True
    assert esito["strati"] == 2
    assert esito["doppioni"] == []


def test_lo_stesso_id_in_scene_diverse_resta_un_solo_livello():
    """Due scene diverse, stesso ID: un solo livello grafico, non due."""
    primo = _testo("t1")
    secondo = et.normalizza(
        {"id": "t1", "testo": "Altro.", "inizio": 0.0, "fine": 3.0}, scena=2, durata_scena=5.0
    )
    esito = et.verifica_unico_disegnatore([primo, secondo])
    assert esito["ok"] is False
    assert esito["doppioni"] == ["t1"]
