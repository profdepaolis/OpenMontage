"""Fase 0-bis / V03 — piatto su annidato: vince il piatto, e il conflitto si dichiara.

Mandato 0-bis (V03, SPEC_JSON 3.7.5.1 §2.1): quando il file dichiara lo stesso campo in
forma piatta e dentro `stile`, vince il campo piatto e il conflitto finisce in
`origine.conflitti`, con **entrambi** i valori. Solo i valori realmente diversi sono
conflitti: un default scritto dall'importatore non conta.

Sulla Fase 0 consegnata vinceva l'annidato (era la regola della baseline) e il conflitto
non veniva dichiarato: questi collaudi fallivano.
"""

from __future__ import annotations

from kora_studio.core import elemento_testo as et


def test_il_colore_piatto_vince_sull_annidato():
    elemento = et.normalizza(
        {
            "id": "t1",
            "testo": "Il vento cambia.",
            "inizio": 0.0,
            "fine": 5.0,
            "colore": "#F7F3EA",
            "stile": {"colore": "#224C66"},
        },
        scena=1,
        durata_scena=6.0,
    )
    assert elemento["stile"]["colore"] == "#F7F3EA"
    conflitti = [c for c in elemento["conflitti"] if c["campo"] == "stile.colore"]
    assert len(conflitti) == 1
    assert conflitti[0]["valore_piatto"] == "#F7F3EA"
    assert conflitti[0]["valore_annidato"] == "#224C66"
    assert conflitti[0]["vince"] == "piatto"
    # il conflitto è anche nella forma leggibile dell'origine
    assert conflitti[0] in (elemento["origine"]["conflitti"])


def test_la_dimensione_piatta_vince_sull_annidata():
    elemento = et.normalizza(
        {
            "id": "t2",
            "testo": "Il vento cambia.",
            "inizio": 0.0,
            "fine": 5.0,
            "dimensione": 73,
            "stile": {"dimensione": 60},
        },
        scena=1,
        durata_scena=6.0,
    )
    assert elemento["stile"]["dimensione"] == 73
    assert any(
        c["campo"] == "stile.dimensione" and c["vince"] == "piatto"
        for c in elemento["conflitti"]
    )


def test_valori_uguali_non_sono_un_conflitto():
    elemento = et.normalizza(
        {
            "id": "t3",
            "testo": "Il vento cambia.",
            "inizio": 0.0,
            "fine": 5.0,
            "colore": "#F7F3EA",
            "stile": {"colore": "#F7F3EA"},
        },
        scena=1,
        durata_scena=6.0,
    )
    assert elemento["stile"]["colore"] == "#F7F3EA"
    assert [c for c in elemento["conflitti"] if c["campo"] == "stile.colore"] == []


def test_il_font_piatto_vince_e_porta_la_traduzione_del_motore():
    """Il nome del protocollo deve arrivare al motore: `kora_sans` → `space_grotesk`."""
    elemento = et.normalizza(
        {
            "id": "t4",
            "testo": "Il vento cambia.",
            "inizio": 0.0,
            "fine": 5.0,
            "font": "kora_sans",
            "stile": {"famiglia": "kora_serif"},
        },
        scena=1,
        durata_scena=6.0,
    )
    assert elemento["stile"]["font"] == "kora_sans"
    assert elemento["stile"]["font_motore"] == "space_grotesk"
    assert any(c["campo"] == "stile.font" for c in elemento["conflitti"])


def test_il_conflitto_e_una_dichiarazione_della_forma_di_origine():
    """`origine.conflitti` e `conflitti` dicono la stessa cosa: una sola verità, due lettori."""
    elemento = et.normalizza(
        {
            "id": "t5",
            "testo": "x",
            "inizio": 0.0,
            "fine": 2.0,
            "colore_hex": "#F7F3EA",
            "stile": {"color": "#224C66"},
        },
        scena=1,
        durata_scena=3.0,
    )
    assert elemento["origine"]["conflitti"] == elemento["conflitti"]
    assert elemento["stile"]["colore"] == "#F7F3EA"
