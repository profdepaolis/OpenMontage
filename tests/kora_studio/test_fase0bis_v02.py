"""Fase 0-bis / V02 — precedenza per campo: manuale > piatto > annidato > preset.

Mandato 0-bis (V02): la decisione è **per singolo campo**, con la provenienza dichiarata,
e un `0` / `false` / `""` non viene scavalcato da un «valore falso».

Sulla Fase 0 consegnata lo stile arrivava come blocco unico: `dimensione` piatta non
esisteva in `stile`, il preset e il manuale non entravano campo per campo e la
`provenienza` non distingueva i livelli. Questi collaudi fallivano.
"""

from __future__ import annotations

from kora_studio.core import elemento_testo as et


def _elemento(**extra):
    dati = {"id": "t1", "testo": "Il vento cambia.", "inizio": 0.0, "fine": 4.0}
    dati.update(extra)
    return dati


def test_il_manuale_vince_su_file_e_preset_solo_per_il_campo_scelto():
    """Un override manuale non deve trascinarsi dietro gli altri campi."""
    elemento = et.normalizza(
        _elemento(dimensione=73, colore_hex="#F7F3EA", posizione="bottom"),
        preset={"dimensione": 60, "colore": "#224C66", "posizione": "center"},
        manuale={"dimensione": 58},
        scena=1,
        durata_scena=6.0,
    )
    stile = elemento["stile"]

    assert stile["dimensione"] == 58
    assert elemento["provenienza"]["stile.dimensione"] == "manuale"
    # il file resta la fonte del colore e della posizione: il manuale non li ha toccati
    assert stile["colore"] == "#F7F3EA"
    assert elemento["provenienza"]["stile.colore"] == "json"
    assert stile["posizione"] == "bottom"
    assert elemento["provenienza"]["stile.posizione"] == "json"


def test_il_preset_entra_solo_dove_il_file_tace():
    elemento = et.normalizza(
        _elemento(),
        preset={"dimensione": 60, "colore": "#224C66"},
        scena=1,
        durata_scena=6.0,
    )
    assert elemento["stile"]["dimensione"] == 60
    assert elemento["provenienza"]["stile.dimensione"] == "preset"
    assert elemento["stile"]["colore"] == "#224C66"
    assert elemento["provenienza"]["stile.colore"] == "preset"


def test_zero_e_false_e_stringa_vuota_sono_valori_non_assenza():
    """`0`, `false` e `""` restano quello che sono: nessun default li sostituisce."""
    elemento = et.normalizza(
        _elemento(
            opacita=0,
            spaziatura=0,
            contrasto={"automatico": True, "correzioni_automatiche": False},
            ombra={"attiva": False, "opacita": 0.0},
        ),
        scena=1,
        durata_scena=6.0,
    )
    stile = elemento["stile"]

    assert stile["opacita"] == 0
    assert elemento["provenienza"]["stile.opacita"] == "json"
    assert stile["spaziatura"] == 0
    assert stile["contrasto"]["correzioni_automatiche"] is False
    assert stile["ombra"]["attiva"] is False


def test_la_provenienza_copre_ogni_campo_dichiarato():
    elemento = et.normalizza(
        _elemento(dimensione=73, colore="#F7F3EA", font="kora_sans"),
        preset={"peso": 500},
        manuale={"interlinea": 1.15},
        scena=2,
        durata_scena=6.0,
    )
    provenienza = elemento["provenienza"]
    for campo in ("dimensione", "colore", "font", "peso", "interlinea"):
        assert f"stile.{campo}" in provenienza, campo
    assert provenienza["stile.peso"] == "preset"
    assert provenienza["stile.interlinea"] == "manuale"


def test_i_sinonimi_sono_lo_stesso_campo_non_un_conflitto():
    """`dimensione_px` e `dimensione` sono un solo campo: se dicono lo stesso, niente conflitto."""
    elemento = et.normalizza(
        _elemento(dimensione=73, dimensione_px=73),
        scena=1,
        durata_scena=6.0,
    )
    assert elemento["stile"]["dimensione"] == 73
    assert elemento["conflitti"] == []


def test_un_conflitto_vero_viene_dichiarato_e_non_silenzioso():
    elemento = et.normalizza(
        _elemento(dimensione=73, dimensione_px=60),
        scena=1,
        durata_scena=6.0,
    )
    campi = {c["campo"] for c in elemento["conflitti"]}
    assert "stile.dimensione" in campi
    assert elemento["stile"]["dimensione"] == 73
