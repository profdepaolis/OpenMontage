"""Fase 0 / F0.3 — timeline canonica: frame, contiguità, identificativi stabili.

Collaudi del mandato coperti qui:
2. persistenza e stabilità degli identificativi;
   relazioni temporali fra media, testi, audio e firma; nessuna modifica ai progetti.
"""

from __future__ import annotations

from copy import deepcopy

from kora_studio.core import timeline


def _progetto(durate=(5.0, 5.0), **extra) -> dict:
    scene = []
    for indice, durata in enumerate(durate):
        scena = {
            "scene_number": indice + 1,
            "scene_uid": f"a000000{indice}-1111-2222-3333-444444444444",
            "duration_sec": durata,
            "selected_asset_id": f"clip_{indice + 1:02d}",
            "screen_texts": [
                {"id": f"el:a000000{indice}:0", "testo": f"Testo {indice + 1}", "inizio": 1.0, "fine": 2.0}
            ],
        }
        scene.append(scena)
    progetto = {"fps": 25, "storyboard": scene}
    progetto.update(extra)
    return progetto


def test_durate_in_frame_e_contiguita():
    costruita = timeline.costruisci(_progetto((5.0, 5.0)))
    assert costruita["fps"] == 25
    assert costruita["totale_frame"] == 250
    assert costruita["durata_sec"] == 10.0
    assert [s["inizio_frame"] for s in costruita["scene"]] == [0, 125]
    assert [s["fine_frame"] for s in costruita["scene"]] == [125, 250]
    assert timeline.valida(costruita)["ok"] is True


def test_625_frame_di_riferimento():
    costruita = timeline.costruisci(_progetto((10.0, 10.0, 5.0)))
    assert costruita["totale_frame"] == 625
    assert costruita["durata_sec"] == 25.0


def test_arrotondamento_dei_frame():
    assert timeline.frame_da_secondi(0.5) == 13  # 12,5 → 13 (mezzi in su)
    assert timeline.frame_da_secondi(0.02) == 1  # 0,5 → 1
    assert timeline.frame_da_secondi(1.0) == 25
    assert timeline.secondi_da_frame(625) == 25.0


def test_identificativi_stabili_tra_due_costruzioni():
    prima = timeline.costruisci(_progetto())
    seconda = timeline.costruisci(_progetto())
    assert timeline.confronta(prima, seconda)["identiche"] is True
    assert [s["uid"] for s in prima["scene"]] == [s["uid"] for s in seconda["scene"]]
    assert prima["impronta"] == seconda["impronta"]


def test_identificativi_derivati_quando_mancano():
    progetto = {
        "fps": 25,
        "storyboard": [{"scene_number": 3, "duration_sec": 2.0, "screen_texts": [{"testo": "x"}]}],
    }
    prima = timeline.costruisci(progetto)
    seconda = timeline.costruisci(progetto)
    assert prima["scene"][0]["uid"] == "scena_03"
    assert prima["tracce"]["testi"][0]["id"] == "txt_03_00"
    assert prima["impronta"] == seconda["impronta"]


def test_la_timeline_non_modifica_il_progetto():
    progetto = _progetto()
    copia = deepcopy(progetto)
    timeline.costruisci(progetto)
    assert progetto == copia


def test_testi_relativi_alla_scena():
    costruita = timeline.costruisci(_progetto((5.0, 5.0)))
    testi = costruita["tracce"]["testi"]
    assert testi[0]["riferimento"] == "scena"
    assert testi[0]["inizio_frame"] == 25  # 1,0 s dentro la scena 1
    assert testi[1]["inizio_frame"] == 150  # 125 + 25: dentro la scena 2
    assert all(t["dentro_la_scena"] for t in testi)


def test_testi_assoluti_non_scorrono_con_la_scena():
    progetto = _progetto((5.0, 5.0))
    progetto["storyboard"][1]["screen_texts"] = [
        {"id": "el:assoluto", "testo": "Data", "inizio": 1.0, "fine": 2.0, "riferimento": "assoluto"}
    ]
    costruita = timeline.costruisci(progetto)
    testo = costruita["tracce"]["testi"][1]
    assert testo["riferimento"] == "assoluto"
    assert testo["inizio_frame"] == 25


def test_testo_che_esce_dalla_scena_viene_segnalato():
    progetto = _progetto((5.0,))
    progetto["storyboard"][0]["screen_texts"] = [
        {"id": "el:lungo", "testo": "Troppo lungo", "inizio": 0.0, "fine": 9.0}
    ]
    costruita = timeline.costruisci(progetto)
    assert costruita["tracce"]["testi"][0]["dentro_la_scena"] is False
    assert any("esce dalla scena" in a for a in timeline.valida(costruita)["avvisi"])


def test_transizioni_registrate_ma_non_applicate():
    progetto = _progetto((5.0, 5.0))
    progetto["storyboard"][0]["transition"] = "dissolvenza"
    progetto["storyboard"][0]["transition_duration_sec"] = 0.4
    costruita = timeline.costruisci(progetto)
    transizioni = costruita["tracce"]["transizioni"]
    assert len(transizioni) == 1
    assert transizioni[0]["stato"] == "registrata_non_applicata"
    assert transizioni[0]["consuma_durata"] is False
    # la transizione non ruba durata: il totale resta quello delle scene
    assert costruita["totale_frame"] == 250


def test_taglio_di_transizione_ignorato():
    progetto = _progetto((5.0,))
    progetto["storyboard"][0]["transition"] = "cut"
    assert timeline.costruisci(progetto)["tracce"]["transizioni"] == []


def test_firma_posizionata_dall_outro():
    costruita = timeline.costruisci(
        _progetto((10.0, 10.0, 5.0)),
        firma={
            "montabile": True,
            "firma_id": "istituzionale",
            "versione": 1,
            "sha256_atteso": "a" * 64,
            "file": "/tmp/firma.mp3",
            "durata_sec": 2.586,
            "posizione": "outro",
        },
    )
    firma = costruita["tracce"]["audio"]["firma"]
    assert firma["montata"] is True
    assert firma["inizio_sec"] == 22.264  # 25 − 2,586 − 0,15
    assert firma["conflitto_durata"] is False
    assert firma["inizio_frame"] == timeline.frame_da_secondi(22.264)


def test_firma_piu_lunga_del_reel_dichiara_il_conflitto():
    costruita = timeline.costruisci(
        _progetto((5.0,)),
        firma={"montabile": True, "durata_sec": 30.0, "posizione": "outro", "firma_id": "x"},
    )
    firma = costruita["tracce"]["audio"]["firma"]
    assert firma["conflitto_durata"] is True
    assert any("nessun taglio automatico" in a for a in costruita["avvisi"])


def test_firma_bloccata_riporta_il_codice_nella_timeline():
    costruita = timeline.costruisci(
        _progetto(),
        firma={
            "montabile": False,
            "bloccato": True,
            "blocco": {"codice": "firma_non_disponibile", "messaggio": "firma scelta non disponibile"},
        },
    )
    firma = costruita["tracce"]["audio"]["firma"]
    assert firma["montata"] is False
    assert firma["bloccata"] is True
    assert firma["codice"] == "firma_non_disponibile"


def test_valida_segnala_scene_non_contigue():
    costruita = timeline.costruisci(_progetto((5.0, 5.0)))
    costruita["scene"][1]["inizio_frame"] = 200  # manomissione volontaria
    esito = timeline.valida(costruita)
    assert esito["ok"] is False
    assert any("non contigua" in e for e in esito["errori"])


def test_valida_segnala_totale_incoerente():
    costruita = timeline.costruisci(_progetto((5.0,)))
    costruita["totale_frame"] = 999
    esito = timeline.valida(costruita)
    assert esito["ok"] is False
    assert any("totale frame" in e for e in esito["errori"])


def test_impronta_cambia_con_la_durata():
    prima = timeline.costruisci(_progetto((5.0,)))
    dopo = timeline.costruisci(_progetto((6.0,)))
    assert prima["impronta"] != dopo["impronta"]
    assert timeline.confronta(prima, dopo)["identiche"] is False


def test_confronta_rileva_identificativi_diversi():
    prima = timeline.costruisci(_progetto((5.0,)))
    altro = _progetto((5.0,))
    altro["storyboard"][0]["scene_uid"] = "bbbbbbb0-1111-2222-3333-444444444444"
    dopo = timeline.costruisci(altro)
    assert timeline.confronta(prima, dopo)["identiche"] is False
    assert any("scene" in d for d in timeline.confronta(prima, dopo)["differenze"])


def test_payload_per_le_impronte():
    costruita = timeline.costruisci(_progetto((5.0,)))
    scene = timeline.scene_da_timeline(costruita)
    testi = list(timeline.testi_da_timeline(costruita))
    assert scene[0]["uid"] == costruita["scene"][0]["uid"]
    assert testi[0]["id"] == "el:a0000000:0"
    assert set(scene[0]) == {"numero", "uid", "inizio_frame", "fine_frame", "clip"}


def test_storyboard_vuoto_non_esplode():
    costruita = timeline.costruisci({"fps": 25, "storyboard": []})
    assert costruita["totale_frame"] == 0
    assert any("storyboard vuoto" in a for a in costruita["avvisi"])
