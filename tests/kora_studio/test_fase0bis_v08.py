"""Fase 0-bis / V08 — la timeline proietta i parametri effettivi, senza toccare il progetto.

Mandato 0-bis (V08, F0.3): la firma si posiziona con i parametri canonici
(`posizione`, `punto_sec`, `ingresso_sec`, `volume`, `ducking`, `fade`); le tracce audio
dichiarate entrano nella timeline con tempi in secondi **e** in frame; 25 s a 25 fps sono
625 frame; la proiezione non modifica il progetto.

Sulla Fase 0 consegnata la firma leggeva `firma["secondo"]` (ignorando `punto_sec`) e
`volume`/`ducking` non arrivavano; le tracce audio non esistevano nella timeline. Questi
collaudi fallivano.
"""

from __future__ import annotations

import copy

from kora_studio.core import timeline as tl


def _progetto(durate=(25.0,), **extra) -> dict:
    progetto = {
        "fps": 25,
        "titolo": "Prova sintetica",
        "storyboard": [
            {
                "scene_number": indice + 1,
                "duration_sec": durata,
                "screen_texts": [{"testo": f"Scena {indice + 1}", "inizio": 0.0, "fine": 2.0}],
            }
            for indice, durata in enumerate(durate)
        ],
    }
    progetto.update(extra)
    return progetto


def _firma(**extra) -> dict:
    decisione = {
        "montabile": True,
        "firma_id": "istituzionale",
        "versione": 1,
        "durata_sec": 2.586,
        "posizione": "secondi",
        "punto_sec": 7.0,
        "volume": 0.35,
        "ducking_musica": True,
    }
    decisione.update(extra)
    return decisione


def test_la_firma_a_punto_sec_si_posiziona_li_e_non_sull_outro():
    timeline = tl.costruisci(_progetto(), firma=_firma())
    firma = timeline["tracce"]["audio"]["firma"]

    assert firma["montata"] is True
    assert firma["inizio_sec"] == 7.0
    assert firma["fine_sec"] == round(7.0 + 2.586, 4)
    assert firma["inizio_frame"] == 175  # 7 s × 25 fps


def test_i_parametri_di_montaggio_arrivano_nella_timeline():
    timeline = tl.costruisci(
        _progetto(), firma=_firma(fade_in_sec=0.0, fade_out_sec=0.3)
    )
    firma = timeline["tracce"]["audio"]["firma"]

    assert firma["volume"] == 0.35
    assert firma["ducking_musica"] is True
    assert firma["fade_in_sec"] == 0.0
    assert firma["fade_out_sec"] == 0.3
    assert firma["punto_sec"] == 7.0


def test_il_volume_zero_non_viene_sostituito():
    timeline = tl.costruisci(_progetto(), firma=_firma(volume=0))
    assert timeline["tracce"]["audio"]["firma"]["volume"] == 0


def test_venticinque_secondi_sono_625_frame():
    timeline = tl.costruisci(_progetto((25.0,)))
    assert timeline["fps"] == 25
    assert timeline["totale_frame"] == 625
    scena = timeline["scene"][0]
    assert scena["inizio_frame"] == 0
    assert scena["fine_frame"] == 625
    assert scena["inizio_sec"] == 0.0
    assert scena["fine_sec"] == 25.0


def test_le_tracce_audio_dichiarate_entrano_con_tempi_e_frame():
    timeline = tl.costruisci(
        _progetto(),
        tracce={
            "voiceover": {"file": "vo.mp3", "inizio_sec": 1.0, "durata_sec": 4.0, "volume": 0.9},
            "musica": [
                {"file": "m.mp3", "inizio_sec": 0.0, "fine_sec": 25.0, "volume": 0.12, "ducking_musica": True}
            ],
        },
    )
    audio = timeline["tracce"]["audio"]

    assert timeline["tracce"]["dichiarate"] == {"voiceover": True, "musica": True, "ambienti": False}
    assert timeline["tracce"]["conteggi"]["voiceover"] == 1
    voiceover = audio["voiceover"][0]
    assert voiceover["inizio_sec"] == 1.0
    assert voiceover["fine_sec"] == 5.0
    assert voiceover["inizio_frame"] == 25
    assert voiceover["fine_frame"] == 125
    assert voiceover["volume"] == 0.9
    assert audio["musica"][0]["ducking_musica"] is True
    assert audio["ambienti"] == []


def test_una_traccia_fuori_dal_reel_viene_dichiarata():
    timeline = tl.costruisci(
        _progetto((25.0,)),
        tracce={"musica": {"file": "m.mp3", "inizio_sec": 0.0, "fine_sec": 30.0}},
    )
    musica = timeline["tracce"]["audio"]["musica"][0]
    assert musica["dentro_il_reel"] is False
    assert any("esce dal Reel" in avviso for avviso in timeline["avvisi"])


def test_la_proiezione_non_modifica_il_progetto():
    progetto = _progetto((25.0,))
    tracce = {"musica": [{"file": "m.mp3", "inizio_sec": 0.0, "fine_sec": 25.0}]}
    progetto_prima = copy.deepcopy(progetto)
    tracce_prima = copy.deepcopy(tracce)

    tl.costruisci(progetto, firma=_firma(), tracce=tracce)

    assert progetto == progetto_prima
    assert tracce == tracce_prima


def test_la_timeline_e_stabile_e_l_impronta_cambia_solo_col_contenuto():
    prima = tl.costruisci(_progetto(), firma=_firma())
    seconda = tl.costruisci(_progetto(), firma=_firma())
    assert prima["impronta"] == seconda["impronta"]

    diversa = tl.costruisci(_progetto((26.0,)), firma=_firma())
    assert diversa["impronta"] != prima["impronta"]
    assert diversa["totale_frame"] == 650


def test_la_firma_non_montabile_resta_dichiarata_e_ferma():
    timeline = tl.costruisci(
        _progetto(),
        firma={"montabile": False, "motivo": "hash atteso assente", "blocco": {"codice": "hash_mancante", "messaggio": "hash atteso assente"}},
    )
    firma = timeline["tracce"]["audio"]["firma"]
    assert firma["montata"] is False
    assert firma["codice"] == "hash_mancante"
