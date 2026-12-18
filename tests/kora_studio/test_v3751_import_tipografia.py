"""3.7.5.1 — importazione tipografica, precedenze, contrasto autorizzato, trasparenza.

Le prove qui sotto sono scritte perché **falliscano** sul motore 3.7.5: lì
`testi.da_import` leggeva solo il blocco annidato `stile`, l'ordine delle
precedenze metteva il progetto sopra il JSON, i campi ignoti non producevano
avvisi e le correzioni di contrasto non avevano un'autorizzazione esplicita.
Diagnosi: `consegna_3.7.5/10_AUDIT_IMPORTAZIONE_TIPOGRAFIA.md`.

Nessuna prova tocca ffmpeg, la rete, il database reale o la firma sonora.
"""

from __future__ import annotations

import copy

import pytest

from kora_studio import reel_spec
from kora_studio.agents import (
    piano_composizione,
    testi,
    text_contrast,
    text_overlay,
    typography,
)
from kora_studio.db.models import StoryboardScene

PROGETTO_MINIMO = {
    "titolo": "Teaser 02 — Il mare si impara",
    "tema": "Il mare come maestro",
    "preset": "KORA Cinematic Identity",
    "modalita_creativa": "VISUAL_ONLY",
    "fps": 25,
    "formato_video": "9:16",
    "voce": "brando",
    "voiceover_abilitato": False,
    "senza_voce": True,
}


def _reel_testi(*testi_schermo: list[dict], transizioni: list[str] | None = None) -> dict:
    """Un file kora-reel/2 con una scena per ogni lista di testi passata."""
    scene = []
    for indice, voci in enumerate(testi_schermo, start=1):
        scena = {
            "numero": indice,
            "durata_secondi": 6,
            "materiale": f"mare_{indice:02d}.mp4",
            "inquadratura": "campo_ampio",
            "movimento": "none",
            "testi_schermo": voci,
        }
        if transizioni:
            scena["transizione"] = transizioni[indice - 1]
        scene.append(scena)
    return {"formato": "kora-reel/2", "progetto": dict(PROGETTO_MINIMO), "scene": scene}


def _elementi(normalizzato: dict) -> list[list[dict]]:
    return [
        testi.elementi_di(scena, deriva=False) or testi.elementi_di(scena)
        for scena in reel_spec.costruisci_scene(normalizzato)
    ]


def _risolto(elemento: dict, scena: int = 1, impianto: dict | None = None) -> dict:
    return typography.risolvi(
        impianto, scena=scena, indice=0, testo=elemento, uid="uidprova", elemento_id=elemento.get("id")
    )


# --------------------------------------------------------------------------- #
# 1. importazione: i valori espliciti non si perdono più
# --------------------------------------------------------------------------- #
def test_i_campi_piatti_del_json_arrivano_nell_elemento():
    """Il caso del Teaser 02: scena 2 bottom/73, scena 4 top/80."""
    reel = _reel_testi(
        [{"testo": "Il mare si impara.", "inizio": 0.5, "fine": 5.5, "posizione": "center", "dimensione": 68}],
        [{"testo": "Si impara restando.", "inizio": 0.5, "fine": 5.5, "posizione": "bottom", "dimensione": 73}],
        [{"testo": "Senza fretta.", "inizio": 0.5, "fine": 5.5, "posizione": "center", "dimensione": 62}],
        [{"testo": "KORA · Il mare si impara", "inizio": 0.8, "fine": 5.8, "posizione": "top", "dimensione": 80}],
    )
    normalizzato = reel_spec.normalizza(reel)
    assert normalizzato["avvisi"] == [] or all("non riconosciuto" not in a for a in normalizzato["avvisi"])
    elementi = _elementi(normalizzato)

    assert elementi[1][0]["stile"]["posizione"] == "bottom"
    assert elementi[1][0]["stile"]["dimensione"] == 73
    assert elementi[3][0]["stile"]["posizione"] == "top"
    assert elementi[3][0]["stile"]["dimensione"] == 80
    assert elementi[1][0]["stile_origine"] == "import"

    risolto_2 = _risolto(elementi[1][0], scena=2)
    risolto_4 = _risolto(elementi[3][0], scena=4)
    assert risolto_2["stile"]["posizione"] == "bottom"
    assert risolto_2["stile"]["dimensione"] == 73
    assert risolto_4["stile"]["posizione"] == "top"
    assert risolto_4["stile"]["dimensione"] == 80
    # provenienza: importata, non «ruolo»
    assert risolto_2["provenienza"]["dimensione"] == "import"
    assert risolto_2["livelli"]["dimensione"] == {"livello": "import", "ambito": "testo"}


def test_colore_font_spaziatura_opacita_tempi_animazioni_conservati():
    reel = _reel_testi(
        [
            {
                "testo": "Tutto dichiarato",
                "inizio": 1.25,
                "fine": 4.75,
                "posizione": "top_left",
                "dimensione": 71,
                "colore": "#112233",
                "font": "space_grotesk",
                "spaziatura": 2.5,
                "opacita": 0.65,
                "animazione_ingresso": "slide_down",
                "animazione_uscita": "nessuna",
                "allineamento": "left",
                "interlinea": 1.4,
            }
        ]
    )
    elemento = _elementi(reel_spec.normalizza(reel))[0][0]
    risolto = _risolto(elemento)
    stile = risolto["stile"]

    assert (elemento["inizio"], elemento["fine"]) == (1.25, 4.75)
    assert stile["posizione"] == "top_left"
    assert stile["dimensione"] == 71
    assert stile["famiglia"] == "space_grotesk"
    assert stile["colore_hex"] == "#112233"
    assert stile["spaziatura"] == 2.5
    assert stile["opacita"] == 0.65
    assert stile["allineamento"] == "left"
    assert stile["interlinea"] == 1.4
    assert stile["animazione_ingresso"] == "slide_down"
    assert stile["animazione_uscita"] == "nessuna"


def test_zero_e_false_espliciti_non_diventano_default():
    reel = _reel_testi(
        [
            {
                "testo": "Zero e false",
                "inizio": 0,
                "fine": 3,
                "spaziatura": 0,
                "opacita": 1.0,
                "contrasto": {"automatico": False, "colore": "#00FF88", "correzioni_automatiche": False},
            }
        ]
    )
    elemento = _elementi(reel_spec.normalizza(reel))[0][0]
    stile = _risolto(elemento)["stile"]
    assert stile["spaziatura"] == 0.0
    assert stile["contrasto"]["correzioni_automatiche"] is False
    assert stile["contrasto"]["autorizzazione"] == "negata"
    assert stile["contrasto"]["colore"] == "#00FF88"


def test_il_blocco_annidato_stile_arriva_ugualmente():
    reel = _reel_testi(
        [{"testo": "Annidato", "inizio": 0, "fine": 3,
          "stile": {"posizione": "bottom", "dimensione": 77, "colore": "#ABCDEF"}}]
    )
    elemento = _elementi(reel_spec.normalizza(reel))[0][0]
    assert elemento["stile"]["posizione"] == "bottom"
    assert elemento["stile"]["dimensione"] == 77
    stile = _risolto(elemento)["stile"]
    assert stile["dimensione"] == 77
    assert stile["colore_hex"] == "#ABCDEF"


def test_conflitto_tra_piatto_e_annidato_vince_il_piatto_e_si_dichiara():
    reel = _reel_testi(
        [{"testo": "Conflitto", "inizio": 0, "fine": 3, "dimensione": 70,
          "stile": {"dimensione": 90, "posizione": "top"}}]
    )
    elemento = _elementi(reel_spec.normalizza(reel))[0][0]
    assert elemento["stile"]["dimensione"] == 70          # il piatto vince
    assert elemento["stile"]["posizione"] == "top"        # l'altro campo si fonde
    conflitti = elemento["origine"]["conflitti"]
    assert conflitti["dimensione"]["vince"] == "piatto"
    assert conflitti["dimensione"]["annidato"] == 90


# --------------------------------------------------------------------------- #
# 2. precedenze: manuale > import > preset > ruolo
# --------------------------------------------------------------------------- #
def test_precedenza_manuale_import_preset_ruolo():
    reel = _reel_testi(
        [{"testo": "Precedenze", "inizio": 0, "fine": 3, "posizione": "bottom", "dimensione": 73}]
    )
    elemento = _elementi(reel_spec.normalizza(reel))[0][0]

    # 1) solo ruolo: senza stile l'elemento non porta nulla
    senza = dict(elemento, stile={})
    assert _risolto(senza)["stile"]["dimensione"] == 60

    # 2) preset sopra il ruolo, sotto il valore importato
    preset = _risolto(elemento, impianto={"globale": {"dimensione": 40}, "globale_origine": "preset"})
    assert preset["stile"]["dimensione"] == 73
    assert preset["livelli"]["dimensione"]["livello"] == "import"

    # 3) modifica manuale sopra tutto
    manuale = _risolto(elemento, impianto={"globale": {"dimensione": 40}, "globale_origine": "manuale"})
    assert manuale["stile"]["dimensione"] == 40
    assert manuale["livelli"]["dimensione"] == {"livello": "manuale", "ambito": "progetto"}

    # 4) manuale di scena e di testo, in ordine di specificità
    scena = _risolto(elemento, impianto={"scene": {"uid:uidprova": {"stile": {"dimensione": 66}}}})
    assert scena["stile"]["dimensione"] == 66
    testo = _risolto(
        elemento,
        impianto={"scene": {"uid:uidprova": {"stile": {"dimensione": 66},
                                         "testi": {str(elemento["id"]): {"dimensione": 58}}}}},
    )
    assert testo["stile"]["dimensione"] == 58
    assert testo["livelli"]["dimensione"] == {"livello": "manuale", "ambito": "elemento"}


def test_senza_marcatore_il_globale_e_manuale_come_prima():
    """Compatibilità: i progetti di 3.7.5 non hanno `globale_origine`."""
    reel = _reel_testi([{"testo": "Legacy", "inizio": 0, "fine": 3, "dimensione": 73}])
    elemento = _elementi(reel_spec.normalizza(reel))[0][0]
    risolto = _risolto(elemento, impianto={"globale": {"dimensione": 40}})
    assert risolto["stile"]["dimensione"] == 40
    assert risolto["livelli"]["dimensione"]["livello"] == "manuale"


# --------------------------------------------------------------------------- #
# 3. trasparenza: niente si ignora in silenzio
# --------------------------------------------------------------------------- #
def test_campi_sconosciuti_nei_testi_producono_avvisi_e_i_sinonimi_si_riconducono():
    reel = _reel_testi(
        [{"testo": "Sinonimi", "inizio": 0, "fine": 3, "dimensione_px": 74, "colore_finto": "#FFFFFF"}]
    )
    normalizzato = reel_spec.normalizza(reel)
    avvisi = " ".join(normalizzato["avvisi"])
    assert "colore_finto" in avvisi
    assert "dimensione" in avvisi  # il sinonimo è indicato
    # il sinonimo noto è stato applicato
    assert normalizzato["scene"][0]["testi_schermo"][0]["dimensione"] == 74


def test_blocco_tipografia_di_scena_produce_un_avviso_esplicito():
    reel = _reel_testi([{"testo": "Scena", "inizio": 0, "fine": 3}])
    reel["scene"][0]["tipografia"] = {"posizione": "bottom", "dimensione_px": 73}
    normalizzato = reel_spec.normalizza(reel)
    assert any("tipografia" in a and "testi_schermo" in a for a in normalizzato["avvisi"])


def test_campi_di_progetto_sconosciuti_producono_avvisi():
    reel = _reel_testi([{"testo": "Progetto", "inizio": 0, "fine": 3}])
    reel["progetto"]["tipografia"] = {"globale": {"dimensione": 50}}
    normalizzato = reel_spec.normalizza(reel)
    assert any("tipografia" in a for a in normalizzato["avvisi"])


def test_le_transizioni_sono_dichiarate_registrate_ma_non_applicate():
    limiti = reel_spec.limiti()
    assert limiti["transizioni"]["registrate"] == list(reel_spec.TRANSIZIONI)
    assert limiti["transizioni"]["applicate_dal_montaggio"] == []
    assert "non applica" in limiti["transizioni"]["nota"]

    reel = _reel_testi(
        [{"testo": "Uno", "inizio": 0, "fine": 3}],
        [{"testo": "Due", "inizio": 0, "fine": 3}],
        transizioni=["none", "cross_dissolve"],
    )
    normalizzato = reel_spec.normalizza(reel)
    assert any("registrate" in nota and "non le applica" in nota for nota in normalizzato["note"])


def test_il_piano_dichiara_contrasto_e_transizione():
    reel = _reel_testi(
        [{"testo": "Piano", "inizio": 0, "fine": 3, "posizione": "bottom", "dimensione": 73,
          "contrasto": {"automatico": False, "colore": "#00FF88", "correzioni_automatiche": False}}],
        transizioni=["none"],
    )
    normalizzato = reel_spec.normalizza(reel)
    scene = reel_spec.costruisci_scene(normalizzato)
    progetto = {"id": "prj_prova", "preset": PROGETTO_MINIMO["preset"], "fps": 25, "preferences": {}}
    piano = piano_composizione.costruisci(progetto, scene=scene)

    elemento = piano["scene"][0]["elementi"][0]
    assert elemento["contrasto"]["autorizzazione"] == "negata"
    assert elemento["contrasto"]["correzioni_permesse"] is False
    # la transizione è della scena, non del testo: l'elemento non la duplica
    assert "transizione" not in elemento
    nota = elemento["contrasto"]["nota"]
    assert "spente" in nota and "senza aggiungere" in nota
    assert elemento["contrasto"]["correzioni_permesse"] is False
    assert piano["scene"][0]["transizione"]["dichiarata"] == "none"
    assert piano["scene"][0]["transizione"]["applicata_dal_montaggio"] is False
    assert piano["fonti"]["transizioni"].startswith("registrate")


# --------------------------------------------------------------------------- #
# 4. contrasto: controllare non è autorizzare
# --------------------------------------------------------------------------- #
def _misura_scura() -> dict:
    """Un fondo scuro con una zona chiara: il caso in cui oggi nasce lo scrim."""
    return {
        "luminanza_mediana": 0.62,
        "luminanza_p95": 0.88,
        "luminanza_p98": 0.95,
        "luminanza_max": 0.98,
        "distribuzione": [0.05, 0.10, 0.18, 0.32, 0.55, 0.72, 0.86, 0.95],
    }


def test_correzioni_negate_non_toccano_il_visual_ma_misurano():
    esito = text_contrast.decide(
        {
            "autorizzazione": "negata",
            "correzioni_automatiche": False,
            "automatico": True,
            "colore_hex": "#F7F3EA",
            "rapporto_minimo": 4.5,
        },
        _misura_scura(),
    )
    assert esito["correzioni_applicate"] == []          # nessuna correzione applicata
    # il velo e il gradiente non esistono proprio nel risultato
    assert esito["sfondo"]["attivo"] is False
    assert esito["gradiente"]["attivo"] is False
    assert esito["posizione_scelta"] is None
    # l'ombra morbida è stile dichiarato: resta quella del file, non rafforzata
    assert esito["ombra"]["attiva"] is True
    assert esito["intervento"] == "ombra"
    assert esito["manuale"] is True                     # il colore dichiarato è rispettato
    assert esito["colore_hex"] == "#F7F3EA"
    assert esito["posizione_scelta"] is None            # nessun riposizionamento
    assert esito["sfondo"].get("attivo") in (False, True)  # dichiarato, non forzato
    assert esito["rapporto"] is not None                # la misura c'è
    assert esito["autorizzazione"] == "negata"
    assert "correzioni automatiche spente" in esito["nota"]


def test_correzioni_ereditate_si_comportano_come_prima():
    """Compatibilità: un progetto di 3.7.5 non dichiara nulla."""
    esito = text_contrast.decide({"automatico": True, "rapporto_minimo": 4.5}, _misura_scura())
    assert esito["autorizzazione"] == "ereditata"
    assert esito["correzioni_applicate"] or esito["garantito"]


def test_il_blocco_contrasto_del_testo_arriva_al_render():
    from kora_studio.agents import text_overlay

    reel = _reel_testi(
        [{"testo": "Contrasto", "inizio": 0, "fine": 3,
          "contrasto": {"automatico": False, "colore": "#00FF88", "sfondo": {"attivo": False}}}]
    )
    elemento = _elementi(reel_spec.normalizza(reel))[0][0]
    stile = _risolto(elemento)["stile"]
    richiesta = text_overlay._richiesta_contrasto(elemento, stile, automatico=True, minimo=4.5)
    assert richiesta["colore"] == "#00FF88"
    assert richiesta["automatico"] is False
    assert richiesta["sfondo"]["attivo"] is False


def test_la_provenienza_distingue_manuale_e_automatica():
    reel = _reel_testi([{"testo": "Provenienza", "inizio": 0, "fine": 3, "dimensione": 73}])
    elemento = _elementi(reel_spec.normalizza(reel))[0][0]
    risolto = _risolto(
        elemento, impianto={"globale": {"posizione": "top"}, "globale_origine": "manuale"}
    )
    livelli = risolto["livelli"]
    assert livelli["dimensione"]["livello"] == "import"
    assert livelli["posizione"]["livello"] == "manuale"
    assert livelli["peso"]["livello"] == "ruolo"


# --------------------------------------------------------------------------- #
# 5. le due traduzioni che servono perché il valore arrivi ai pixel
# --------------------------------------------------------------------------- #
def test_la_famiglia_del_protocollo_arriva_al_disegnatore():
    """`kora_sans` e `kora_serif` sono i nomi del file; il motore ne usa altri.

    Senza traduzione `kora_sans` diventava «famiglia sconosciuta» → brand_default,
    e il testo usciva in Playfair benché il file chiedesse Space Grotesk.
    """
    reel = _reel_testi(
        [
            {"testo": "Sans", "inizio": 0, "fine": 3, "font": "kora_sans"},
            {"testo": "Serif", "inizio": 0, "fine": 3, "font": "kora_serif"},
        ]
    )
    elementi = _elementi(reel_spec.normalizza(reel))[0]
    assert _risolto(elementi[0])["stile"]["famiglia"] == "space_grotesk"
    assert _risolto(elementi[1])["stile"]["famiglia"] == "brand_default"


def test_il_colore_importato_non_diventa_avorio(tmp_path):
    """`colore` del file e `colore_hex` del motore sono lo stesso campo.

    Prima il colore importato restava in `colore_hex` mentre il disegnatore legge
    `colore` — che era ancora l'avorio di ruolo. Il difetto si vedeva solo nei
    pixel, non nei dizionari.
    """
    from PIL import Image

    reel = _reel_testi(
        [{"testo": "Oro", "inizio": 0, "fine": 3, "colore": "#B59A62", "dimensione": 73}]
    )
    elemento = _elementi(reel_spec.normalizza(reel))[0][0]
    risolto = _risolto(elemento)["stile"]
    assert risolto["colore"] == "#B59A62"
    assert risolto["colore_hex"] == "#B59A62"

    png = tmp_path / "oro.png"
    text_overlay.disegna_png(elemento, png, stile=risolto)
    with Image.open(png) as immagine:
        pixel = [p[:3] for p in immagine.convert("RGBA").getdata() if p[3] > 240]
    assert pixel, "il PNG non contiene lettere"
    vicini = [p for p in pixel if abs(p[0] - 0xB5) < 24 and abs(p[1] - 0x9A) < 24 and abs(p[2] - 0x62) < 24]
    assert len(vicini) > len(pixel) // 2, "il testo non è oro: il colore non è arrivato ai pixel"
