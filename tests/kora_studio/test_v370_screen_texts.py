"""3.7.0 — i testi_schermo vengono disegnati davvero (non solo validati).

Il difetto documentato: il protocollo accettava testo, tempi, posizione, font,
dimensione, colore, allineamento, spaziatura, opacità e animazioni, ma il
montaggio non disegnava nulla. Questi test verificano il PNG, i tempi assoluti,
i filtri e — quando FFmpeg c'è — che il testo finisca nel video.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from kora_studio.agents import text_overlay as t

FFMPEG = shutil.which("ffmpeg")
serve_ffmpeg = pytest.mark.skipif(not FFMPEG, reason="FFmpeg non disponibile in questo ambiente")


def _scena(numero: int, inizio: float, durata: float, testi: list[dict]) -> SimpleNamespace:
    return SimpleNamespace(
        scene_number=numero, start_sec=inizio, duration_sec=durata, screen_texts=testi
    )


# --------------------------------------------------------------------------- #
# Aspetto
# --------------------------------------------------------------------------- #
def test_il_png_ha_le_dimensioni_del_reel_ed_e_trasparente(tmp_path: Path):
    from PIL import Image

    png = t.disegna_png({"testo": "Il vento cambia tutto"}, tmp_path / "t.png")
    immagine = Image.open(png)
    assert immagine.size == (t.WIDTH, t.HEIGHT)
    assert immagine.mode == "RGBA"
    assert immagine.getbbox() is not None  # c'è inchiostro


def test_posizione_e_allineamento_cambiano_il_punto_di_disegno(tmp_path: Path):
    from PIL import Image

    alto = t.disegna_png({"testo": "KORA", "posizione": "top"}, tmp_path / "alto.png")
    basso = t.disegna_png({"testo": "KORA", "posizione": "bottom"}, tmp_path / "basso.png")
    sinistra = t.disegna_png(
        {"testo": "KORA", "posizione": "top_left", "allineamento": "left"}, tmp_path / "sx.png"
    )
    destra = t.disegna_png(
        {"testo": "KORA", "posizione": "top_right", "allineamento": "right"}, tmp_path / "dx.png"
    )
    box_alto = Image.open(alto).getbbox()
    box_basso = Image.open(basso).getbbox()
    box_sx = Image.open(sinistra).getbbox()
    box_dx = Image.open(destra).getbbox()
    assert box_alto[1] < box_basso[1]
    assert box_sx[0] < box_dx[0]


def test_colore_e_opacita_arrivano_al_pixel(tmp_path: Path):
    from PIL import Image

    png = t.disegna_png(
        {"testo": "KORA", "colore": "#D6C39B", "opacita": 0.5, "dimensione": 120, "posizione": "center"},
        tmp_path / "c.png",
    )
    immagine = Image.open(png).convert("RGBA")
    colori = [px for px in immagine.getdata() if px[3] > 0]
    assert colori, "nessun pixel disegnato"
    r, g, b, a = max(colori, key=lambda px: px[3])
    assert (r, g, b) == (0xD6, 0xC3, 0x9B)
    assert 100 <= a <= 140  # 0.5 × 255 con anti-aliasing


def test_palette_di_marca_per_nome():
    assert t.colore_rgba("ivory")[:3] == (247, 243, 234)
    assert t.colore_rgba("oro")[:3] == (214, 195, 155)
    assert t.colore_rgba("inesistente")[:3] == (247, 243, 234)


def test_testo_vuoto_non_produce_un_png(tmp_path: Path):
    with pytest.raises(ValueError):
        t.disegna_png({"testo": "   "}, tmp_path / "vuoto.png")


def test_spaziatura_e_dimensione_sono_limitati(tmp_path: Path):
    """Valori assurdi non devono rompere il render: si applicano i limiti."""
    png = t.disegna_png({"testo": "KORA", "dimensione": 9999, "spaziatura": 999}, tmp_path / "x.png")
    assert png.is_file()


# --------------------------------------------------------------------------- #
# Tempi
# --------------------------------------------------------------------------- #
def test_i_tempi_diventano_assoluti_sommando_la_scena(tmp_path: Path):
    scene = [
        _scena(1, 0.0, 5.0, [{"testo": "Uno", "inizio": 0.5, "fine": 2.5}]),
        _scena(2, 5.0, 4.0, [{"testo": "Due", "inizio": 1.0, "fine": 3.0}]),
    ]
    segmenti = t.segmenti_testo(scene, tmp_path / "out")
    assert [s["start_sec"] for s in segmenti] == [0.5, 6.0]
    assert [s["end_sec"] for s in segmenti] == [2.5, 8.0]
    assert all(Path(s["png"]).is_file() for s in segmenti)


def test_testi_non_validi_o_vuoti_vengono_saltati(tmp_path: Path):
    scene = [
        _scena(1, 0.0, 5.0, [
            {"testo": "", "inizio": 0, "fine": 1},
            {"testo": "ok", "inizio": 3.0, "fine": 2.0},  # fine prima di inizio
            {"testo": "valido", "inizio": 1.0, "fine": 2.0},
        ])
    ]
    segmenti = t.segmenti_testo(scene, tmp_path / "out")
    assert len(segmenti) == 1
    assert segmenti[0]["testo"] == "valido"


def test_scena_senza_testi_non_genera_nulla(tmp_path: Path):
    assert t.segmenti_testo([_scena(1, 0.0, 3.0, [])], tmp_path / "out") == []


# --------------------------------------------------------------------------- #
# Filtri FFmpeg
# --------------------------------------------------------------------------- #
def test_filtro_fade_in_e_fade_out_con_tempi_assoluti():
    filtri = t.filtri_overlay(
        {"durata_sec": 3.0, "start_sec": 12.5, "animazione_ingresso": "fade_in",
         "animazione_uscita": "fade_out"},
        9, 0,
    )
    assert "[9:v]format=rgba" in filtri["sorgente"]
    assert "fade=t=in:st=0" in filtri["sorgente"]
    assert "fade=t=out:st=2.550" in filtri["sorgente"]
    assert "setpts=PTS+12.5000/TB" in filtri["sorgente"]
    assert filtri["y"] == "0"


def test_filtro_slide_ha_lo_scostamento_e_torna_a_zero():
    filtri = t.filtri_overlay(
        {"durata_sec": 2.0, "start_sec": 4.0, "animazione_ingresso": "slide_up",
         "animazione_uscita": "fade_out"},
        3, 1,
    )
    assert "max(0" in filtri["y"]
    assert "60" in filtri["y"]
    assert filtri["etichetta"] == "[vtextsrc1]"


def test_animazione_nessuna_non_aggiunge_dissolvenze():
    filtri = t.filtri_overlay(
        {"durata_sec": 2.0, "start_sec": 0.0, "animazione_ingresso": "nessuna",
         "animazione_uscita": "nessuna"},
        1, 0,
    )
    assert "fade=" not in filtri["sorgente"]


# --------------------------------------------------------------------------- #
# Prova finale: il testo compare davvero nel video
# --------------------------------------------------------------------------- #
@serve_ffmpeg
def test_il_testo_finisce_nel_video_renderizzato(tmp_path: Path):
    png = t.disegna_png(
        {"testo": "IL VENTO", "dimensione": 90, "colore": "#FFFFFF", "posizione": "center"},
        tmp_path / "testo.png",
        larghezza=540,
        altezza=960,
    )
    uscita = tmp_path / "con_testo.mp4"
    filtri = t.filtri_overlay(
        {"durata_sec": 1.0, "start_sec": 0.0, "animazione_ingresso": "fade_in",
         "animazione_uscita": "fade_out"},
        1, 0,
    )
    grafo = (
        "[0:v]format=yuv420p[base];"
        f"{filtri['sorgente']};"
        f"[base]{filtri['etichetta']}overlay=x=0:y={filtri['y']}:eof_action=pass:repeatlast=0[v]"
    )
    subprocess.run(
        [
            FFMPEG, "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "color=c=black:s=540x960:d=1:r=25",
            "-framerate", "25", "-loop", "1", "-t", "1", "-i", str(png),
            "-filter_complex", grafo, "-map", "[v]",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-t", "1", str(uscita),
        ],
        check=True, timeout=180,
    )
    assert uscita.is_file() and uscita.stat().st_size > 2000
    # un fotogramma del centro deve avere pixel chiari (il testo), non solo nero
    fotogramma = tmp_path / "frame.png"
    subprocess.run(
        [FFMPEG, "-y", "-loglevel", "error", "-ss", "0.5", "-i", str(uscita),
         "-frames:v", "1", str(fotogramma)],
        check=True, timeout=120,
    )
    from PIL import Image

    immagine = Image.open(fotogramma).convert("L")
    assert max(immagine.getdata()) > 150
