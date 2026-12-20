"""Fase 0-bis / V06 — la decisione sulla firma non perde valori né parametri.

Mandato 0-bis (V06): la normalizzazione della decisione rispetta `0`, `false` e `""`, dà
precedenza allo `stato` dichiarato su `abilitata`, e trasporta **tutti** i parametri
effettivi di montaggio (`posizione`, `punto_sec`, `ingresso_sec`, `volume`, `ducking`,
`livelli`, `fade`).

Sulla Fase 0 consegnata `volume: 0` diventava `None` (`config.get("volume") or …`),
`ducking` si leggeva solo da `config`, `punto_sec`/`ingresso_sec` sparivano e uno `stato`
esplicito veniva scavalcato da `abilitata`. Questi collaudi fallivano.
"""

from __future__ import annotations

from kora_studio.core import firma_resolver as fr


def test_zero_e_false_restano_valori():
    decisione = fr.normalizza_decisione(
        {
            "firma_id": "istituzionale",
            "versione": 1,
            "volume": 0,
            "ducking_musica": False,
            "fade_in_sec": 0.0,
            "livello_inferiore": 0.0,
        }
    )
    assert decisione["volume"] == 0
    assert decisione["ducking_musica"] is False
    assert decisione["ducking"] is False
    assert decisione["fade_in_sec"] == 0.0
    assert decisione["livello_ducking"] == 0.0


def test_lo_stato_esplicito_vince_su_abilitata():
    spenta = fr.normalizza_decisione({"firma_id": "istituzionale", "stato": "spenta", "abilitata": True})
    assert spenta["stato"] == "spenta"
    assert spenta["stato_origine"] == "esplicito"

    attiva = fr.normalizza_decisione({"firma_id": "istituzionale", "stato": "attiva", "abilitata": False})
    assert attiva["stato"] == "attiva"
    assert attiva["stato_origine"] == "esplicito"


def test_senza_stato_dichiarato_abilitata_decide_e_lo_dice():
    spenta = fr.normalizza_decisione({"firma_id": "istituzionale", "abilitata": False})
    assert spenta["stato"] == "spenta"
    assert spenta["stato_origine"] == "abilitata"

    ignota = fr.normalizza_decisione({"firma_id": "istituzionale"})
    assert ignota["stato"] == "non_specificata"
    assert ignota["stato_origine"] == "assente"


def test_i_parametri_di_montaggio_sono_trasportati_tutti():
    decisione = fr.normalizza_decisione(
        {
            "firma_id": "istituzionale",
            "versione": 2,
            "posizione": "secondi",
            "punto_sec": 7.0,
            "ingresso_sec": 0.5,
            "volume": 0.35,
            "ducking_musica": True,
            "livello_ducking": 0.9,
            "fade_in_sec": 0.2,
            "fade_out_sec": 0.4,
            "dissolvenza_finale_sec": 0.15,
        }
    )
    assert decisione["posizione"] == "secondi"
    assert decisione["punto_sec"] == 7.0
    assert decisione["secondo"] == 7.0  # nome storico, stesso valore
    assert decisione["ingresso_sec"] == 0.5
    assert decisione["volume"] == 0.35
    assert decisione["ducking_musica"] is True
    assert decisione["livello_ducking"] == 0.9
    assert decisione["fade_in_sec"] == 0.2
    assert decisione["fade_out_sec"] == 0.4
    assert decisione["dissolvenza_finale_sec"] == 0.15
    assert decisione["versione"] == 2


def test_la_configurazione_annidata_non_perde_i_parametri():
    decisione = fr.normalizza_decisione(
        {"firma": {"id": "istituzionale", "versione": 1}, "config": {"volume": 0, "posizione": "intro", "punto_sec": 0.0}}
    )
    assert decisione["firma_id"] == "istituzionale"
    assert decisione["volume"] == 0
    assert decisione["posizione"] == "intro"
    assert decisione["punto_sec"] == 0.0


def test_la_decisione_vuota_non_inventa_uno_stato():
    decisione = fr.normalizza_decisione(None)
    assert decisione["stato"] == "non_specificata"
    assert decisione["firma_id"] is None
    assert decisione["volume"] is None
