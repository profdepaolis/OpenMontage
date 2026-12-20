"""Fase 0-bis / V09 — impronte: tempi e durata entrano, il grafo dice la verità.

Mandato 0-bis (V09, F0.1): le impronte delle tracce audio si separano dai soli testi
editoriali, includono **tempi e parametri effettivi**; la durata del Reel entra nel nodo
audio (accorciare o allungare una scena sposta firma e mix, quindi il mix va rifatto); il
grafo dichiarato coincide con quello calcolato.

Sulla Fase 0 consegnata il nodo audio non conteneva la durata del Reel: portare una scena
da 25 a 26 s **non** invalidava il mix, e il grafo documentato (`render ← piano, anteprima,
mix`) non era quello del codice. Questi collaudi fallivano.
"""

from __future__ import annotations

from kora_studio.core import impronte as im


def _progetto(durate=(25.0,), testi=("A",)) -> dict:
    return {
        "fps": 25,
        "storyboard": [
            {
                "scene_number": indice + 1,
                "duration_sec": durata,
                "screen_texts": [{"testo": testo} for testo in testi],
            }
            for indice, durata in enumerate(durate)
        ],
    }


def _firma(**extra) -> dict:
    decisione = {
        "firma_id": "istituzionale",
        "versione": 1,
        "sha256": "a" * 64,
        "durata_sec": 2.586,
        "posizione": "outro",
        "punto_sec": 22.0,
        "volume": 0.35,
    }
    decisione.update(extra)
    return decisione


def _nodi(progetto: dict, firma: dict | None = None) -> dict:
    base = im.nodi_da_progetto(progetto, firma=firma or _firma())
    return im.calcola(base)


def test_la_durata_del_reel_entra_nell_audio_e_invalida_il_mix():
    corto = _nodi(_progetto((25.0,)))
    lungo = _nodi(_progetto((26.0,)))

    assert corto["nodi"]["audio"]["impronta"] != lungo["nodi"]["audio"]["impronta"]
    invalidati = im.invalidati(corto, lungo)
    assert "mix" in invalidati["tutti"]
    assert "render" in invalidati["tutti"]
    assert "audio" in invalidati["tutti"]


def test_a_parita_di_durata_totale_cambia_il_video_ma_non_il_mix():
    """Il taglio delle scene cambia l'immagine; il suono dipende dalla durata totale."""
    unita = _nodi(_progetto((25.0,)))
    divisa = _nodi(_progetto((12.0, 13.0)))
    invalidati = im.invalidati(unita, divisa)

    assert "video" in invalidati["tutti"]
    assert "anteprima" in invalidati["tutti"]
    assert "audio" not in invalidati["tutti"]
    assert "mix" not in invalidati["tutti"]


def test_venticinque_secondi_sono_625_frame():
    from kora_studio.core import timeline as tl

    assert tl.frame_da_secondi(25.0, 25) == 625
    assert tl.frame_da_secondi(26.0, 25) == 650


def test_un_cambio_solo_editoriale_non_invalida_ne_audio_ne_mix():
    base = _nodi(_progetto(testi=("A",)))
    cambiato = _nodi(_progetto(testi=("B",)))
    invalidati = im.invalidati(base, cambiato)

    assert "testi" in invalidati["tutti"]
    assert "piano" in invalidati["tutti"]
    assert "audio" not in invalidati["tutti"]
    assert "mix" not in invalidati["tutti"]


def test_i_parametri_della_firma_cambiano_l_impronta_dell_audio():
    base = _nodi(_progetto(), _firma(volume=0.35))
    forte = _nodi(_progetto(), _firma(volume=0.9))
    assert base["nodi"]["audio"]["impronta"] != forte["nodi"]["audio"]["impronta"]
    assert "mix" in im.invalidati(base, forte)["tutti"]


def test_la_normalizzazione_del_suono_entra_nell_impronta():
    progetto = _progetto()
    base = im.calcola(im.nodi_da_progetto(progetto, firma=_firma()))
    diversa = im.calcola(
        im.nodi_da_progetto(progetto, firma=_firma(), normalizzazione={"lufs": -16.0, "true_peak_db": -1.5})
    )
    assert base["nodi"]["audio"]["impronta"] != diversa["nodi"]["audio"]["impronta"]
    assert "mix" in im.invalidati(base, diversa)["tutti"]


def test_l_hash_dell_asset_video_entra_nell_impronta():
    """Due file diversi con lo stesso nome non sono lo stesso video."""
    primo = im.nodo_video(
        [{"scene_number": 1, "durata_sec": 5.0, "asset": "clip.mp4", "sha256": "a" * 64}]
    )
    secondo = im.nodo_video(
        [{"scene_number": 1, "durata_sec": 5.0, "asset": "clip.mp4", "sha256": "b" * 64}]
    )
    assert im.impronta(primo) != im.impronta(secondo)


def test_il_grafo_dichiarato_e_quello_calcolato():
    esito = im.verifica_grafo()
    assert esito["ok"] is True, esito["errori"]
    assert im.PRODOTTI["anteprima"] == ("render", "export")
    assert im.PRODOTTI["audio"] == ("piano", "anteprima", "mix", "render", "export")


def test_l_impronta_del_progetto_cambia_se_cambia_un_solo_nodo():
    base = _nodi(_progetto())
    altro = _nodi(_progetto((26.0,)))
    assert base["impronta_progetto"] != altro["impronta_progetto"]


def test_i_nodi_audio_portano_tempi_e_hash_della_traccia():
    base = im.nodi_da_progetto(
        _progetto(),
        firma=_firma(),
        voiceover={"file": "vo.mp3", "sha256": "c" * 64, "inizio_sec": 1.0, "fine_sec": 5.0, "volume": 0.9},
    )
    audio = base["audio"]
    assert audio["voiceover"]["inizio_sec"] == 1.0
    assert audio["voiceover"]["fine_sec"] == 5.0
    assert audio["voiceover"]["sha256"] == "c" * 64
    assert audio["durata_reel_sec"] == 25.0
