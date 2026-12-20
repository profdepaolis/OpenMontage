"""Fase 0-bis / V04 — l'importazione non modifica il JSON che riceve.

Mandato 0-bis (V04): la normalizzazione lavora su copie profonde. Il dizionario del file
— comprese le parti annidate (`stile`, `timing`, `geometria`, `posizione`) — deve essere
identico prima e dopo, e due importazioni dello stesso dato devono dare lo stesso esito.

Sulla Fase 0 consegnata la copia era superficiale: scrivere `timing.out` o i campi
annidati dello stile finiva nel dizionario del chiamante. Questi collaudi fallivano.
"""

from __future__ import annotations

import copy
import json

from kora_studio.core import elemento_testo as et


def _reale() -> dict:
    return {
        "id": "t1",
        "testo": "Il vento cambia.",
        "inizio": 0.5,
        "fine": 6.5,
        "posizione": "bottom",
        "dimensione": 73,
        "colore": "#F7F3EA",
        "stile": {
            "peso": 500,
            "interlinea": 1.15,
            "animazione_ingresso": "slide_up",
            "colore": "#224C66",
        },
        "timing": {"riferimento": "scena"},
        "geometria": {"x": 0.4, "y": 0.8},
        "contrasto": {"automatico": True, "correzioni_automatiche": False},
        "motion": {"ingresso": "fade", "uscita": "fade"},
    }


def test_l_ingresso_resta_identico_dopo_la_normalizzazione():
    dati = _reale()
    prima = copy.deepcopy(dati)

    et.normalizza(dati, scena=2, durata_scena=8.0, preset={"dimensione": 60}, manuale={"peso": 600})

    assert dati == prima


def test_la_normalizzazione_non_scrive_nei_blocchi_annidati():
    """Il difetto della Fase 0: `timing.out` aggiunto nel dizionario del chiamante."""
    dati = {"id": "t2", "testo": "x", "timing": {"in": 0.0}}
    prima = copy.deepcopy(dati)

    elemento = et.normalizza(dati, scena=1, durata_scena=7.0)

    assert dati == prima
    assert "out" not in dati["timing"]
    assert elemento["timing"]["out"] == 7.0


def test_due_importazioni_danno_lo_stesso_esito_e_non_si_contaminano():
    dati = _reale()
    prima = copy.deepcopy(dati)

    primo = et.normalizza(dati, scena=1, durata_scena=8.0)
    secondo = et.normalizza(dati, scena=1, durata_scena=8.0)

    assert dati == prima
    assert json.dumps(primo, sort_keys=True, ensure_ascii=False) == json.dumps(
        secondo, sort_keys=True, ensure_ascii=False
    )
    # modificare l'esito non tocca né l'ingresso né l'altro esito
    primo["stile"]["dimensione"] = 999
    assert dati == prima
    assert secondo["stile"]["dimensione"] == 73


def test_l_importazione_di_una_lista_non_modifica_i_dizionari():
    elementi = [_reale(), {"id": "t2", "testo": "x", "inizio": 0.0, "fine": 2.0}]
    prima = copy.deepcopy(elementi)

    esito = et.importa(elementi, scena=1, durata_scena=8.0)

    assert elementi == prima
    assert esito["conteggio"] == 2


def test_la_copia_e_profonda_anche_sui_blocchi_a_mappa():
    """`posizione`, `contrasto` e `stile` sono copiati: nessun riferimento condiviso."""
    dati = {"id": "t3", "testo": "x", "inizio": 0.0, "fine": 2.0, "contrasto": {"automatico": False}}
    prima = copy.deepcopy(dati)

    elemento = et.normalizza(dati, scena=1, durata_scena=3.0)
    elemento["stile"]["contrasto"]["automatico"] = True

    assert dati == prima
    assert dati["contrasto"]["automatico"] is False
