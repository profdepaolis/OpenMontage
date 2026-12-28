"""3.7.4.1 — audit macOS Intel: font, misure, collaudo autosufficiente.

Queste prove nascono da un difetto **visto sul Mac vero** e riprodotto qui:
senza `assets/kora/` (o su macOS, dove `/usr/share/fonts/truetype/dejavu` non
esiste) il testo dei fotogrammi usciva dal font bitmap di Pillow — 10 px fissi,
8 px di altezza, qualunque dimensione fosse richiesta. Il video «ok», il testo
illeggibile, nessun errore.

La prima prova è la più importante: la dimensione richiesta **deve** arrivare ai
pixel. Le altre difendono le misure del collaudo, che erano sbagliate in modo
silenzioso (la maschera chiamata «blu» contava il giallo).
"""

from __future__ import annotations
from tests.kora_studio._precondizioni import ASSETS_MANCANTI, MOTIVO_ASSETS

import importlib.util
import sys
from pathlib import Path

import pytest
RADICE = Path(__file__).resolve().parents[2]


def _misure():
    percorso = RADICE / "tools" / "audit_3723" / "misure.py"
    specifica = importlib.util.spec_from_file_location("misure_collaudo", percorso)
    modulo = importlib.util.module_from_spec(specifica)
    assert specifica and specifica.loader
    specifica.loader.exec_module(modulo)
    return modulo


def _senza_font_di_sistema(monkeypatch, tmp_path: Path):
    """Simula il Mac appena installato: niente font di marca, niente DejaVu."""
    from kora_studio.agents import fonts

    monkeypatch.setattr(fonts, "ASSETS_KORA_DIR", str(tmp_path / "assets" / "kora"))
    monkeypatch.setattr(fonts, "SISTEMA_MAC", ("/System/Library/Fonts/Supplemental/Georgia.ttf",))
    monkeypatch.setattr(fonts, "SISTEMA_LINUX", ("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",))
    monkeypatch.setattr(fonts, "_utente_font", lambda: [])
    return fonts


@pytest.mark.skipif(ASSETS_MANCANTI, reason=MOTIVO_ASSETS)
def test_il_font_di_marca_e_quello_usato_quando_c_e():
    from kora_studio.agents import fonts

    font = fonts.carica_font(70, sans=True)
    scelta = fonts.diagnostica()["scelte"]["sans"]
    assert scelta["marca"] is True, "con gli asset presenti si usa il font del Marchio"
    assert font.getbbox("IL VENTO CAMBIA")[3] - font.getbbox("IL VENTO CAMBIA")[1] > 30


def test_senza_font_il_ripiego_resta_scalabile(monkeypatch, tmp_path):
    """Il difetto del Mac: la dimensione richiesta deve arrivare ai pixel."""
    fonts = _senza_font_di_sistema(monkeypatch, tmp_path)
    font = fonts.carica_font(70, sans=True)
    bbox = font.getbbox("IL VENTO CAMBIA")
    altezza = bbox[3] - bbox[1]
    assert altezza >= 40, (
        f"a 70 px il testo è alto {altezza} px: è il bitmap da 10 px di Pillow "
        "(8 px di glifo), il difetto che rendeva illeggibili i render sul Mac"
    )


def test_il_bitmap_di_pillow_sarebbe_bocciato_dalla_misura():
    """La prova che il collaudo nuovo avrebbe visto il difetto."""
    from PIL import Image, ImageDraw, ImageFont

    misure = _misure()
    logo = Path(__file__).with_suffix(".png")
    for etichetta, font in (
        ("bitmap", ImageFont.load_default()),
        ("scalabile", ImageFont.load_default(size=70)),
    ):
        immagine = Image.new("RGB", (1080, 200), (20, 30, 45))
        disegno = ImageDraw.Draw(immagine)
        disegno.text((60, 60), "IL VENTO CAMBIA", font=font, fill=(255, 196, 0))
        percorso = logo.with_name(f"prova_{etichetta}.png")
        immagine.save(percorso)
        risultato = misure.misura(percorso)
        percorso.unlink()
        if etichetta == "bitmap":
            assert risultato["altezza_glifo"] <= 12, "il bitmap resta alto ~8 px"
            assert risultato["altezza_glifo"] < 0.4 * 70, "e la soglia del collaudo lo boccia"
        else:
            assert risultato["altezza_glifo"] >= 30


def test_la_maschera_del_blu_non_e_la_maschera_del_giallo():
    """Il test della 3.7.4 si chiamava «blu» e contava i pixel dorati."""
    from PIL import Image

    misure = _misure()
    base = Path(__file__).with_name("prova_colori.png")

    oro = Image.new("RGB", (200, 60), (20, 20, 20))
    for x in range(40, 160):
        for y in range(20, 40):
            oro.putpixel((x, y), (255, 196, 0))  # #FFC400, il colore impostato in B
    oro.save(base)
    letto = misure.misura(base)
    assert letto["oro"] > 40, "l'oro va riconosciuto come oro"
    assert letto["blu"] == 0, "e non deve mai contare come blu"

    blu = Image.new("RGB", (200, 60), (20, 20, 20))
    for x in range(40, 160):
        for y in range(20, 40):
            blu.putpixel((x, y), (0, 0, 255))
    blu.save(base)
    letto = misure.misura(base)
    assert letto["blu"] > 40
    assert letto["oro"] == 0
    base.unlink()


def test_la_scheda_del_video_distingue_contenuti_diversi(tmp_path):
    misure = _misure()
    primo = tmp_path / "a.mp4"
    primo.write_bytes(b"contenuto A")
    scheda = misure.scheda_video(primo)
    assert scheda["esiste"] and scheda["bytes"] == 11 and len(scheda["sha256"]) == 64

    secondo = tmp_path / "b.mp4"
    secondo.write_bytes(b"contenuto B")
    assert misure.scheda_video(secondo)["sha256"] != scheda["sha256"]
    assert misure.scheda_video(tmp_path / "manca.mp4")["esiste"] is False


def test_il_collaudo_dichiara_la_fixture_e_i_tre_esiti():
    sorgente = (RADICE / "tools" / "audit_3723" / "collaudo_ab.py").read_text(encoding="utf-8")
    assert 'FIXTURE_SHA256 = "ef645e63' in sorgente, "la fixture ha un'impronta dichiarata"
    for frammento in ("def salta(", '"saltato"', "stesso SHA-256 nel cestino", "altezza_glifo"):
        assert frammento in sorgente, f"manca {frammento} nel collaudo"


def test_il_pacchetto_contiene_i_font_e_la_fixture():
    """Il difetto vero del confezionamento: il pacchetto non portava `assets/kora/`."""
    import zipfile

    consegna = RADICE / "consegna_3.7.4.1"
    zip_path = consegna / "KORA_Studio_3.7.4.1.zip"
    if zip_path.is_file():
        with zipfile.ZipFile(zip_path) as archivio:
            nomi = archivio.namelist()
    elif (consegna / "pacchetto").is_dir():
        nomi = [p.relative_to(consegna / "pacchetto").as_posix() for p in (consegna / "pacchetto").rglob("*")]
    else:
        pytest.skip("pacchetto non ancora confezionato")

    assert any(n.endswith("assets/kora/SpaceGrotesk.ttf") for n in nomi), (
        "il pacchetto deve contenere i font di marca: senza, su macOS il testo esce di 8 px"
    )
    assert any(n.endswith("assets/kora/PlayfairDisplay.ttf") for n in nomi)
    assert any(n.endswith("teaser01_originale.json") for n in nomi), "la fixture viaggia col collaudo"
