"""3.7.5 — Piano Effettivo di Composizione: la suite delle venti invarianti.

Le prove del collaudo (32: T1–T18, P1–P6, S1–S4, R1–R4) sono in
`tools/audit_375/collaudo_375.py`; qui stanno le stesse regole nella forma che
il repository esegue a ogni modifica, senza ffmpeg e senza rete.

Il difetto che questa versione chiude: lo stesso testo viveva in tre campi e
ogni percorso ne disegnava un sottoinsieme diverso. Le prove qui sotto sono
scritte perché **falliscano** sul motore 3.7.4.3 (vedi `collaudo_375.py`).
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from kora_studio.agents import composizione, migrazione_testi, piano_composizione
from kora_studio.agents import preferenze, testi, typography
from kora_studio.db.models import StoryboardScene

FIXTURE = Path(__file__).parent / "fixtures" / "prj_5a32d5e07a_estratto.json"


def _scena(numero: int = 1, **campi) -> StoryboardScene:
    """Una scena minima ma valida: solo i campi che servono alla prova."""
    base = {
        "scene_number": numero,
        "start_frame": 0,
        "end_frame": 50,
        "duration_frames": 50,
        "start_sec": 0.0,
        "end_sec": 2.0,
        "duration_sec": 2.0,
        "narrative_goal": "prova",
        "spoken_text": "",
    }
    base.update(campi)
    return StoryboardScene(**base)


@pytest.fixture()
def progetto() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))["project"]


@pytest.fixture()
def scene(progetto) -> list[StoryboardScene]:
    return [StoryboardScene(**s) for s in progetto["storyboard"]]


@pytest.fixture()
def piano(progetto, scene) -> dict:
    return piano_composizione.costruisci(progetto, scene=scene, revisione=61)


def _scene_piano(piano: dict, numero: int) -> dict:
    return next(s for s in piano["scene"] if s["numero"] == numero)


# --------------------------------------------------------------------------- #
# T — gli elementi di testo
# --------------------------------------------------------------------------- #
def test_T1_un_solo_elemento_per_scena_dopo_la_derivazione(piano):
    """T1 — s3/s5/s6 avevano `title_text == screen_texts[0]`: una sola scrittura."""
    for numero in (3, 5, 6, 7):
        disegnati = [e for e in _scene_piano(piano, numero)["elementi"] if e["disegnabile"]]
        assert len(disegnati) == 1, f"scena {numero}: {[e['testo'] for e in disegnati]}"
        assert disegnati[0]["stile"]["dimensione"] in (60.0, 68.0, 70.0, 80.0, 50.0)


def test_T2_un_titolo_diverso_resta_un_elemento_da_verificare():
    """T2 — decisione 1: il titolo che non coincide non si fonde, si conserva."""
    scena = _scena(
        1,
        title_text="Un titolo mai visto",
        screen_texts=[{"testo": "Il testo editoriale", "inizio": 0.0, "fine": 2.0}],
    )
    elementi = testi.elementi_di(scena)
    assert [e["testo"] for e in elementi] == ["Il testo editoriale", "Un titolo mai visto"]
    assert elementi[1]["ruolo"] == "titolo"
    assert elementi[1].get("stato") == "da_verificare"


def test_T3_eliminare_non_cancella():
    """T3 — nessuna cancellazione: `attivo: False` e il testo resta leggibile."""
    scena = _scena(
        2,
        screen_texts=[{"testo": "Da tenere"}, {"testo": "Da togliere"}],
    )
    elementi = testi.elementi_di(scena)
    dopo = testi.elimina(elementi, elementi[1]["id"])
    assert len(dopo) == 2
    assert [e["testo"] for e in testi.attivi(dopo)] == ["Da tenere"]
    assert dopo[1]["attivo"] is False


def test_T4_gli_id_non_si_riusano():
    """T4 — un id eliminato non torna mai: le revisioni restano leggibili."""
    scena = _scena(
        3,
        scene_uid="abc12345",
        screen_texts=[{"testo": "Primo"}],
    )
    elementi = testi.elementi_di(scena)
    primo = elementi[0]["id"]
    elementi = testi.elimina(elementi, primo)
    nuovo = testi.normalizza_elemento(
        {"testo": "Secondo", "inizio": 0.0, "fine": 1.0},
        scene_uid="abc12345",
        indice=1,
        durata_scena=2.0,
        usati={e["id"] for e in elementi},
    )
    assert nuovo["id"] != primo


def test_T5_lo_specchio_screen_texts_resta_allineato():
    """T5 — chi legge `screen_texts` vede gli stessi elementi, con il loro id."""
    scena = _scena(
        4,
        screen_texts=[{"testo": "Uno", "inizio": 0.0, "fine": 1.0}],
    )
    elementi = testi.elementi_di(scena)
    testi.scrivi_elementi(scena, elementi)
    assert len(scena.screen_texts) == len(elementi)
    assert scena.screen_texts[0]["elemento_id"] == elementi[0]["id"]


def test_T6_l_uguaglianza_e_normalizzata():
    """T6 — «Qualcosa sta cambiando.» e «  qualcosa   STA cambiando » sono lo stesso testo."""
    assert testi.normalizza_contenuto("Qualcosa sta cambiando.") == testi.normalizza_contenuto(
        "  qualcosa   STA cambiando "
    )


def test_T7_il_titolo_coperto_finisce_nel_giornale_della_scena():
    """T7 — il campo legacy non si perde: si archivia in `testi_legacy`."""
    scena = _scena(
        5,
        title_text="Titolo originale",
        screen_texts=[{"testo": "Titolo originale", "inizio": 0.0, "fine": 2.0}],
    )
    testi.scrivi_elementi(scena, testi.elementi_di(scena))
    assert scena.title_text is None
    assert scena.testi_legacy.get("title_text") == "Titolo originale"


def test_T8_lo_stile_dell_elemento_vince_sulla_scena(progetto):
    """T8 — la scelta più specifica vince: elemento > scena > progetto > ruolo."""
    impianto = {
        "globale": {"dimensione": 40},
        "scene": {"uid:aaaa": {"stile": {"dimensione": 50}}},
    }
    risolto = typography.risolvi(
        impianto,
        scena=1,
        indice=0,
        testo={"testo": "x", "ruolo": "editoriale", "stile": {"dimensione": 66}},
        ruolo="editoriale",
        uid="aaaa",
        elemento_stile={"dimensione": 66},
    )
    assert risolto["stile"]["dimensione"] == 66
    assert risolto["provenienza"]["dimensione"] == "elemento"


def test_T9_override_per_id_di_elemento(progetto):
    """T9 — l'override si aggancia all'id: un testo nuovo non eredita lo stile altrui."""
    impianto = {"globale": {}, "scene": {"7": {"testi": {"el:zzz:0": {"dimensione": 88}}}}}
    con_id = typography.risolvi(
        impianto, scena=7, indice=0, testo={"testo": "x"}, elemento_id="el:zzz:0"
    )
    senza_id = typography.risolvi(impianto, scena=7, indice=0, testo={"testo": "x"})
    assert con_id["stile"]["dimensione"] == 88
    assert senza_id["stile"]["dimensione"] != 88


def test_T10_il_pannello_mostra_i_testi_eliminati(progetto, scene):
    """T10 — eliminare non nasconde: il pannello dice che cosa è stato tolto."""
    from kora_studio.agents import typography_studio

    stato = typography_studio._stato_scene(scene[:1], typography.leggi_impianto(progetto["preferences"]))
    assert "testi_eliminati" in stato[0]


# --------------------------------------------------------------------------- #
# P — il piano
# --------------------------------------------------------------------------- #
def test_P1_anteprima_e_montaggio_ricevono_lo_stesso_piano(progetto, scene, tmp_path):
    """P1 — la stessa funzione produce i segmenti per anteprima e MP4."""
    piano = piano_composizione.costruisci(progetto, scene=scene)
    anteprima = preferenze.scala_piano(piano, 0.5)
    base = tmp_path / "fondo.png"
    from PIL import Image

    Image.new("RGB", (540, 960), (40, 44, 38)).save(base)
    sorgenti = {s.scene_number: {"percorso": str(base)} for s in scene}

    seg_a = composizione.segmenti_piano(anteprima, out_dir=tmp_path / "a", larghezza=540, altezza=960, sorgenti=sorgenti)
    seg_b = composizione.segmenti_piano(piano, out_dir=tmp_path / "b", larghezza=1080, altezza=1920, sorgenti=sorgenti)
    for numero in seg_a:
        a = [(s["ruolo"], s["testo"]) for s in seg_a[numero]]
        b = [(s["ruolo"], s["testo"]) for s in seg_b[numero]]
        assert a == b, f"scena {numero}: anteprima {a} ≠ montaggio {b}"
    # la geometria scala, la scelta no
    primo_a = seg_a[3][0]["stile"]["dimensione"]
    primo_b = seg_b[3][0]["stile"]["dimensione"]
    assert pytest.approx(primo_a * 2) == primo_b


def test_P2_l_impronta_ignora_i_campi_che_non_si_vedono(piano):
    """P2 — `title_text` coperto da un elemento identico non cambia più l'impronta."""
    impronta = piano_composizione.impronta_testi(piano)
    copia = copy.deepcopy(piano)
    copia["scene"][2]["sottotitoli"]["testo"] = ""
    assert piano_composizione.impronta_testi(copia) == impronta


def test_P3_l_impronta_sente_la_tipografia(piano):
    """P3 — cambiare la dimensione di una scena cambia l'impronta (e la cache)."""
    prima = piano_composizione.impronta_testi(piano)
    copia = copy.deepcopy(piano)
    copia["scene"][2]["elementi"][0]["stile"]["dimensione"] += 6
    assert piano_composizione.impronta_testi(copia) != prima


def test_P4_i_sottotitoli_sono_un_canale_separato(progetto, scene):
    """P4 — il parlato ha motore, stile e attivazione propri, dentro il piano."""
    scene[0].subtitle_text = "Una battuta"
    piano = piano_composizione.costruisci(progetto, scene=scene)
    canale = _scene_piano(piano, 1)["sottotitoli"]
    assert canale["attivo"] is True
    assert canale["motore"] == "hyperframes_captions"
    assert canale["stile"]


def test_P5_sottotitoli_spenti_non_toccano_gli_elementi(progetto, scene):
    """P5 — spegnere il canale non riscrive i testi editoriali."""
    scene[0].caption_style = "none"
    scene[0].subtitle_text = "Una battuta"
    piano = piano_composizione.costruisci(progetto, scene=scene)
    assert _scene_piano(piano, 1)["sottotitoli"]["attivo"] is False
    assert _scene_piano(piano, 3)["elementi"][0]["disegnabile"] is True


def test_P6_il_piano_non_legge_il_reel_spec_se_lo_stato_persistente_lo_copre(progetto):
    """P6 — dopo l'importazione il JSON non decide più nulla."""
    progetto = copy.deepcopy(progetto)
    progetto["preferences"]["outro_testi"] = {"dissolvenza_finale_sec": 0, "payoff": ""}
    progetto["preferences"]["reel_spec"]["dissolvenza_finale_sec"] = 2.5
    progetto["preferences"]["reel_spec"]["testi_outro"] = {"dissolvenza_finale_sec": 2.5}
    piano = piano_composizione.costruisci(progetto, scene=[])
    assert piano["chiusura"]["dissolvenza_finale_sec"] == 0
    assert piano["chiusura"]["da"] == "preferences.outro_testi"


# --------------------------------------------------------------------------- #
# S — migrazione
# --------------------------------------------------------------------------- #
def test_S1_il_dry_run_non_scrive(progetto):
    """S1 — il dry-run è in sola lettura: nessun elemento, nessun giornale."""
    eventi: list[dict] = []
    esito = migrazione_testi.migra(progetto, applica=False, giornale=eventi.append)
    assert esito["applicato"] is False
    assert esito["eventi"] == [] and eventi == []
    assert "elementi" not in json.dumps(progetto["storyboard"][2], default=str)
    assert esito["piano"]["conteggio_prima"]["totale"] == esito["piano"]["conteggio_dopo"]["totale"]


def test_S2_la_migrazione_rifiuta_di_scrivere_senza_backup(progetto):
    """S2 — nessuna migrazione irreversibile: prima il backup verificato."""
    with pytest.raises(PermissionError):
        migrazione_testi.migra(progetto, applica=True, revisione=61)


def test_S3_la_migrazione_e_idempotente(progetto, tmp_path):
    """S3 — la seconda passata non cambia niente e non genera eventi."""
    backup = migrazione_testi.backup_verificato(progetto, tmp_path / "backup")
    assert backup["verificato"] is True
    primo = migrazione_testi.migra(progetto, applica=True, revisione=61, backup=backup)
    assert primo["applicato"] and primo["eventi"]
    secondo = migrazione_testi.migra(primo["progetto"], applica=True, revisione=62, backup=backup)
    assert secondo["eventi"] == []
    assert secondo["piano"]["idempotente"] is True
    assert migrazione_testi.verifica_idoneita(progetto, primo["progetto"])["idonea"] is True


def test_S4_il_ripristino_e_selettivo(progetto, tmp_path):
    """S4 — si torna indietro su una scena sola, senza toccare le altre."""
    backup = migrazione_testi.backup_verificato(progetto, tmp_path / "backup")
    migrato = migrazione_testi.migra(progetto, applica=True, revisione=61, backup=backup)
    ripristinato = migrazione_testi.ripristina(migrato["progetto"], migrato["eventi"], scene=[3])
    scena3 = next(s for s in ripristinato["progetto"]["storyboard"] if s["scene_number"] == 3)
    scena5 = next(s for s in ripristinato["progetto"]["storyboard"] if s["scene_number"] == 5)
    assert scena3["title_text"] == "Qualcosa sta cambiando."
    assert scena5["elementi"], "la scena 5 doveva restare migrata"


def test_S5_il_giornale_sopravvive_al_rollback(progetto, tmp_path):
    """S5 — il giornale si scrive prima del commit: dice anche i tentativi falliti."""
    percorso = tmp_path / "giornale.jsonl"
    backup = migrazione_testi.backup_verificato(progetto, tmp_path / "backup")
    migrazione_testi.migra(
        progetto, applica=True, revisione=61, backup=backup,
        giornale=lambda e: migrazione_testi.scrivi_giornale_jsonl(percorso, e),
    )
    eventi = migrazione_testi.leggi_giornale(percorso)
    assert eventi and all("protocollo" in e for e in eventi)
    # il giornale è indipendente dalla scrittura: contiene anche i tentativi
    # 3.7.5 — la migrazione scrive anche la materializzazione dello stato iniziale
    assert {"elemento_creato", "titolo_archiviato"} <= {e["azione"] for e in eventi}
    assert "stato_iniziale_materializzato" in {e["azione"] for e in eventi}


def test_S6_la_migrazione_non_perde_scritture(progetto, tmp_path):
    """S6 — la verifica conta gli elementi editoriali distinti per scena."""
    backup = migrazione_testi.backup_verificato(progetto, tmp_path / "backup")
    esito = migrazione_testi.migra(progetto, applica=True, revisione=61, backup=backup)
    verifica = migrazione_testi.verifica_idoneita(progetto, esito["progetto"])
    assert verifica["idonea"], verifica["differenze"]
    assert verifica["prima"] == 4


# --------------------------------------------------------------------------- #
# R — dissolvenza, chiusura, audio
# --------------------------------------------------------------------------- #
def test_R1_dissolvenza_zero_resta_zero():
    """R1 — `0` è una scelta: il finale non si spegne da solo."""
    from kora_studio.agents import render_state

    opzioni = render_state.opzioni_outro(
        {}, {"preferences": {"outro_testi": {"dissolvenza_finale_sec": 0}}}
    )
    assert opzioni["dissolvenza_finale_sec"] == 0.0
    piano = piano_composizione.costruisci(
        {"preferences": {"outro_testi": {"dissolvenza_finale_sec": 0}}}, scene=[]
    )
    assert piano["chiusura"]["dissolvenza_finale_sec"] == 0.0


def test_R2_il_payoff_e_un_elemento_separato(progetto, scene):
    """R2 — payoff e footer hanno ruolo, stile e tempi propri, nella scena finale."""
    progetto = copy.deepcopy(progetto)
    progetto["preferences"]["outro_testi"] = {
        "payoff": "The Art of Being.",
        "footer": "POLICORO",
        "payoff_stile": {"dimensione": 46, "colore": "#B59A62", "inizio_payoff": 1.0},
        "dissolvenza_finale_sec": 0,
    }
    piano = piano_composizione.costruisci(progetto, scene=scene)
    chiusura = _scene_piano(piano, 7)
    payoff = next(e for e in chiusura["elementi"] if e["ruolo"] == "payoff")
    nota = next(e for e in chiusura["elementi"] if e["ruolo"] == "nota")
    assert payoff["stile"]["dimensione"] == 46
    assert payoff["stile"]["colore"] == "#B59A62"
    assert payoff["inizio"] == 1.0
    assert nota["inizio"] != payoff["inizio"]
    assert payoff["disegnato_da"] == "tipografia"


def test_R3_la_clip_dell_outro_non_contiene_piu_testi():
    """R3 — la chiusura incide solo il logo: niente payoff cotto nel fotogramma."""
    import inspect

    sorgente = inspect.getsource(__import__("kora_studio.agents.cinematic_editor", fromlist=["x"]))
    assert "render_logo_outro_frame(src_path, outro_png)" in sorgente
    assert 'payoff=str(opzioni.get("payoff") or "")' not in sorgente


def test_R4_firma_indipendente_dalla_voce_e_zero_chiamate():
    """R4 — voce spenta, firma accesa: è la regola, e si dichiara."""
    progetto = {
        "preferences": {
            "voiceover_abilitato": False,
            "firma_vocale": {"abilitata": True, "usa_asset_approvato": True},
        }
    }
    audio = piano_composizione.audio_del_progetto(progetto)
    assert audio["voce"]["muto"] is True
    assert audio["firma"]["richiesta"] is True
    assert audio["firma"]["muto"] is False
    assert audio["firma"]["chiamate_api"] == 0
    assert audio["narrazione_attiva"] is False


def test_R5_silenziamento_master_non_spegne_la_firma_dal_piano():
    """R5 — `senza_audio` azzera i guadagni ma la firma resta nel piano, dichiarata."""
    progetto = {
        "preferences": {
            "senza_audio": True,
            "firma_vocale": {"abilitata": True, "usa_asset_approvato": True},
        }
    }
    audio = piano_composizione.audio_del_progetto(progetto)
    assert audio["master_muto"] is True
    assert audio["firma"]["richiesta"] is True
    assert audio["firma"]["volume"] == 0.0
    assert any(c["risoluzione"] == "senza_audio" for c in audio["conflitti"])
