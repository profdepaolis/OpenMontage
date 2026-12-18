#!/usr/bin/env python3
"""3.7.5 — collaudo del Piano Effettivo di Composizione: 32 prove.

Le prove sono scritte per essere **eseguibili su due motori**: quello della
3.7.4.3 (dove devono FALLIRE) e quello della 3.7.5 (dove devono passare). Non
usano nomi interni nuovi se non dentro un `try`: se un modulo non esiste, la
prova che lo richiede risulta fallita con il motivo, invece di bloccare il
collaudo.

    # sul motore in esame
    python tools/audit_375/collaudo_375.py --radice . --out evidenze/collaudo.json
    # sulla versione precedente (worktree pulito al commit 3.7.4.3)
    python tools/audit_375/collaudo_375.py --radice /tmp/base --out /tmp/collaudo_base.json

Nessuna chiamata di rete, nessuna sintesi vocale, nessuna scrittura sul
database: solo il codice in prova e file temporanei.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import tempfile
import traceback
from pathlib import Path
from typing import Any, Callable

PROVE: list[tuple[str, str, Callable[[dict], None]]] = []


def prova(codice: str, titolo: str):
    def registra(funzione: Callable[[dict], None]) -> Callable[[dict], None]:
        PROVE.append((codice, titolo, funzione))
        return funzione

    return registra


# --------------------------------------------------------------------------- #
# ambiente
# --------------------------------------------------------------------------- #
def prepara(radice: Path) -> dict[str, Any]:
    sys.path.insert(0, str(radice))
    for nome in [n for n in sys.modules if n == "kora_studio" or n.startswith("kora_studio.")]:
        sys.modules.pop(nome, None)

    contesto: dict[str, Any] = {"radice": radice, "moduli": {}, "errore": None}
    fixture = radice / "tests" / "kora_studio" / "fixtures" / "prj_5a32d5e07a_estratto.json"
    contesto["fixture"] = fixture
    contesto["progetto"] = json.loads(fixture.read_text(encoding="utf-8"))["project"]

    from kora_studio.agents import preferenze, typography
    from kora_studio.db.models import StoryboardScene

    contesto["moduli"].update({"preferenze": preferenze, "typography": typography})
    contesto["StoryboardScene"] = StoryboardScene
    contesto["scene"] = [StoryboardScene(**s) for s in contesto["progetto"]["storyboard"]]

    for nome in ("testi", "piano_composizione", "composizione", "migrazione_testi", "render_state"):
        try:
            modulo = __import__(f"kora_studio.agents.{nome}", fromlist=["x"])
            contesto["moduli"][nome] = modulo
        except Exception as exc:  # modulo assente nella versione in prova
            contesto["moduli"][nome] = None
            contesto.setdefault("assenti", {})[nome] = f"{type(exc).__name__}: {exc}"
    return contesto


def modulo(ctx: dict, nome: str) -> Any:
    mod = ctx["moduli"].get(nome)
    if mod is None:
        raise AssertionError(
            f"modulo `{nome}` assente in questa versione ({ctx.get('assenti', {}).get(nome, 'non importabile')})"
        )
    return mod


def scena_minima(ctx: dict, numero: int = 1, **campi) -> Any:
    base = {
        "scene_number": numero,
        "start_frame": 0,
        "end_frame": 50,
        "duration_frames": 50,
        "start_sec": 0.0,
        "end_sec": 2.0,
        "duration_sec": 2.0,
        "narrative_goal": "collaudo",
        "spoken_text": "",
    }
    base.update(campi)
    return ctx["StoryboardScene"](**base)


def piano_del_progetto(ctx: dict) -> dict:
    return modulo(ctx, "piano_composizione").costruisci(
        ctx["progetto"], scene=ctx["scene"], revisione=61
    )


def elementi_scena(piano: dict, numero: int) -> list[dict]:
    return next(s for s in piano["scene"] if s["numero"] == numero)["elementi"]


# --------------------------------------------------------------------------- #
# T — elementi di testo (18)
# --------------------------------------------------------------------------- #
def _doppioni(scene: list[Any]) -> list[int]:
    """Le scene in cui `title_text` riscrive un testo già presente.

    È il difetto misurato nella 3.7.4.3: s3, s5, s6, s7 avevano la stessa frase
    in due campi della stessa scena.
    """
    def normale(valore: Any) -> str:
        return " ".join(str(valore or "").lower().split())

    doppie = []
    for scena in scene:
        titolo = normale(getattr(scena, "title_text", ""))
        if not titolo:
            continue
        for voce in getattr(scena, "screen_texts", None) or []:
            if isinstance(voce, dict) and normale(voce.get("testo")) == titolo:
                doppie.append(int(getattr(scena, "scene_number", 0)))
                break
    return doppie


@prova("T1", "dopo la migrazione nessuna scena ha la stessa scrittura in due campi")
def t1(ctx):
    doppie = _doppioni(ctx["scene"])
    migrazione = ctx["moduli"].get("migrazione_testi")
    if migrazione is None:
        raise AssertionError(
            f"non esiste una migrazione degli elementi: la stessa frase resta in due campi "
            f"nelle scene {doppie}"
        )
    tmp = Path(tempfile.mkdtemp())
    backup = migrazione.backup_verificato(ctx["progetto"], tmp / "backup")
    esito = migrazione.migra(ctx["progetto"], applica=True, revisione=61, backup=backup)
    scene = [ctx["StoryboardScene"](**s) for s in esito["progetto"]["storyboard"]]
    restano = _doppioni(scene)
    assert not restano, f"scritture doppie rimaste nelle scene {restano} (prima: {doppie})"
    piano = modulo(ctx, "piano_composizione").costruisci(
        esito["progetto"], scene=scene, revisione=61
    )
    for numero in (3, 5, 6, 7):
        disegnati = [e for e in elementi_scena(piano, numero) if e.get("disegnabile")]
        assert len(disegnati) == 1, f"scena {numero}: {[e['testo'] for e in disegnati]}"


@prova("T2", "il titolo legacy diverso resta un elemento autonomo da verificare")
def t2(ctx):
    testi = modulo(ctx, "testi")
    scena = scena_minima(
        ctx,
        title_text="Un titolo mai visto",
        screen_texts=[{"testo": "Il testo editoriale", "inizio": 0.0, "fine": 2.0}],
    )
    elementi = testi.elementi_di(scena)
    assert len(elementi) == 2, [e["testo"] for e in elementi]
    assert elementi[-1]["ruolo"] == "titolo"
    assert elementi[-1].get("stato") == "da_verificare"


@prova("T3", "eliminare marca `attivo: False`, non cancella")
def t3(ctx):
    testi = modulo(ctx, "testi")
    scena = scena_minima(ctx, screen_texts=[{"testo": "A"}, {"testo": "B"}])
    elementi = testi.elementi_di(scena)
    dopo = testi.elimina(elementi, elementi[1]["id"])
    assert len(dopo) == 2 and dopo[1]["attivo"] is False


@prova("T4", "gli id non vengono mai riusati")
def t4(ctx):
    testi = modulo(ctx, "testi")
    scena = scena_minima(ctx, scene_uid="abc12345", screen_texts=[{"testo": "Primo"}])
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


@prova("T5", "lo specchio `screen_texts` porta l'id dell'elemento")
def t5(ctx):
    testi = modulo(ctx, "testi")
    scena = scena_minima(ctx, screen_texts=[{"testo": "Uno", "inizio": 0.0, "fine": 1.0}])
    testi.scrivi_elementi(scena, testi.elementi_di(scena))
    assert scena.screen_texts[0]["elemento_id"].startswith("el:")


@prova("T6", "l'uguaglianza dei contenuti è normalizzata")
def t6(ctx):
    testi = modulo(ctx, "testi")
    assert testi.normalizza_contenuto("Qualcosa sta cambiando.") == testi.normalizza_contenuto(
        "  qualcosa   STA cambiando "
    )


@prova("T7", "il `title_text` coperto è archiviato in `testi_legacy`")
def t7(ctx):
    testi = modulo(ctx, "testi")
    scena = scena_minima(
        ctx,
        title_text="Titolo originale",
        screen_texts=[{"testo": "Titolo originale", "inizio": 0.0, "fine": 2.0}],
    )
    testi.scrivi_elementi(scena, testi.elementi_di(scena))
    assert scena.title_text is None
    assert (scena.testi_legacy or {}).get("title_text") == "Titolo originale"


@prova("T8", "lo stile di scena batte quello importato (s3 = 70 px)")
def t8(ctx):
    piano = piano_del_progetto(ctx)
    elemento = [e for e in elementi_scena(piano, 3) if e.get("disegnabile")][0]
    assert elemento["stile"]["dimensione"] == 70.0, elemento["stile"]["dimensione"]
    assert elemento["stile"]["posizione"] == "top"
    assert elemento["provenienza"]["dimensione"] == "scena"


@prova("T9", "lo stile scelto dopo (Studio, chiusura) batte scena e progetto")
def t9(ctx):
    typography = ctx["moduli"]["typography"]
    risolto = typography.risolvi(
        {"globale": {"dimensione": 40}, "scene": {"uid:aaaa": {"stile": {"dimensione": 50}}}},
        scena=1,
        indice=0,
        testo={"testo": "x", "ruolo": "editoriale"},
        ruolo="editoriale",
        uid="aaaa",
        elemento_stile={"dimensione": 66},
    )
    assert risolto["stile"]["dimensione"] == 66
    assert risolto["provenienza"]["dimensione"] == "elemento"


@prova("T10", "l'override si aggancia all'id dell'elemento")
def t10(ctx):
    typography = ctx["moduli"]["typography"]
    impianto = {"globale": {}, "scene": {"7": {"testi": {"el:zzz:0": {"dimensione": 88}}}}}
    con_id = typography.risolvi(impianto, scena=7, indice=0, testo={"testo": "x"}, elemento_id="el:zzz:0")
    senza = typography.risolvi(impianto, scena=7, indice=0, testo={"testo": "x"})
    assert con_id["stile"]["dimensione"] == 88 and senza["stile"]["dimensione"] != 88


@prova("T11", "il pannello elenca gli elementi con id, ruolo e stato")
def t11(ctx):
    studio = modulo(ctx, "typography_studio") if "typography_studio" in ctx["moduli"] else None
    if studio is None:
        studio = __import__("kora_studio.agents.typography_studio", fromlist=["x"])
        ctx["moduli"]["typography_studio"] = studio
    stato = studio._stato_scene(
        ctx["scene"], ctx["moduli"]["typography"].leggi_impianto(ctx["progetto"]["preferences"])
    )
    testi = stato[2]["testi"]
    assert testi and all(t.get("id", "").startswith("el:") for t in testi), testi


@prova("T12", "gli elementi eliminati restano visibili al pannello")
def t12(ctx):
    studio = ctx["moduli"].get("typography_studio")
    if studio is None:
        studio = __import__("kora_studio.agents.typography_studio", fromlist=["x"])
        ctx["moduli"]["typography_studio"] = studio
    stato = studio._stato_scene(
        ctx["scene"], ctx["moduli"]["typography"].leggi_impianto(ctx["progetto"]["preferences"])
    )
    assert all("testi_eliminati" in voce for voce in stato)


@prova("T13", "aggiungere un testo crea un elemento con id nuovo")
def t13(ctx):
    testi = modulo(ctx, "testi")
    scena = scena_minima(ctx, screen_texts=[{"testo": "Esistente"}])
    elementi = testi.elementi_di(scena)
    usati = {e["id"] for e in elementi}
    nuovo = testi.normalizza_elemento(
        {"testo": "Nuovo", "inizio": 0.5, "fine": 1.5},
        scene_uid=getattr(scena, "scene_uid", None),
        indice=len(elementi),
        durata_scena=2.0,
        usati=usati,
    )
    assert nuovo["id"] not in usati and nuovo["testo"] == "Nuovo"


@prova("T14", "modificare il testo conserva l'identità")
def t14(ctx):
    testi = modulo(ctx, "testi")
    scena = scena_minima(ctx, screen_texts=[{"testo": "Prima"}])
    elementi = testi.elementi_di(scena)
    modificato = testi.normalizza_elemento(
        {**elementi[0], "testo": "Dopo"},
        scene_uid=getattr(scena, "scene_uid", None),
        indice=0,
        durata_scena=2.0,
        usati=set(),
    )
    assert modificato["id"] == elementi[0]["id"] and modificato["testo"] == "Dopo"


@prova("T15", "payoff e nota sono ruoli veri, con stile proprio")
def t15(ctx):
    typography = ctx["moduli"]["typography"]
    assert "payoff" in typography.RUOLI and "payoff" in typography.RUOLI_DISEGNABILI
    assert "nota" in typography.RUOLI
    assert typography.STILI_RUOLO["payoff"]["dimensione"] != typography.STILI_RUOLO["nota"]["dimensione"]


@prova("T16", "nessun elemento esce dalla propria scena")
def t16(ctx):
    piano = piano_del_progetto(ctx)
    for scena in piano["scene"]:
        for elemento in scena["elementi"]:
            assert 0.0 <= float(elemento["inizio"]) < float(elemento["fine"]) <= scena["durata"] + 1e-6, (
                scena["numero"],
                elemento,
            )


@prova("T17", "l'impronta degli elementi è deterministica")
def t17(ctx):
    testi = modulo(ctx, "testi")
    elemento = {
        "id": "el:x:0", "ruolo": "editoriale", "testo": "a", "inizio": 0.0,
        "fine": 1.0, "attivo": True, "origine": {"fonte": "utente"}, "stile": {},
    }
    assert testi.impronta([elemento]) == testi.impronta([dict(elemento)])


@prova("T18", "il piano si costruisce anche senza `screen_texts` (solo elementi)")
def t18(ctx):
    scene = copy.deepcopy(ctx["scene"])
    for scena in scene:
        scena.screen_texts = []
        scena.elementi = [
            {
                "id": f"el:manuale{i}:0", "ruolo": "editoriale", "testo": f"Testo {i}",
                "inizio": 0.0, "fine": float(scena.duration_sec or 1.0), "attivo": True,
                "origine": {"fonte": "utente"}, "stile": {},
            }
            for i, _ in enumerate([scena])
        ]
    piano = modulo(ctx, "piano_composizione").costruisci(ctx["progetto"], scene=scene)
    disegnati = [e for s in piano["scene"] for e in s["elementi"] if e["disegnabile"]]
    assert len(disegnati) == len(scene), (len(disegnati), len(scene))


# --------------------------------------------------------------------------- #
# P — il piano (6)
# --------------------------------------------------------------------------- #
@prova("P1", "il piano dichiara protocollo, versione, fonti e impronta")
def p1(ctx):
    piano = piano_del_progetto(ctx)
    assert piano["protocollo"].startswith("kora-piano-composizione/")
    assert piano["versione_motore"] == "3.7.5"
    assert len(piano["impronta"]) == 64 and len(piano["impronta_testi"]) == 64
    assert piano["fonti"]["json"].startswith("solo inizializzazione")


@prova("P2", "anteprima e montaggio disegnano con lo stesso motore")
def p2(ctx):
    # prima prova, eseguibile su entrambe le versioni: chi disegna i testi?
    import inspect

    editor = __import__("kora_studio.agents.cinematic_editor", fromlist=["x"])
    sorgente_anteprima = inspect.getsource(editor.CinematicPreviewRenderer.render)
    if "_render_subtitle_overlay_png" in sorgente_anteprima:
        raise AssertionError(
            "l'anteprima disegna con `_render_subtitle_overlay_png` (motore parallelo: 5,2% della "
            "larghezza, y=60%, tinta (226,208,168)), il montaggio con `text_overlay.segmenti_testo`"
        )
    if "composizione.segmenti_piano" not in sorgente_anteprima:
        raise AssertionError("l'anteprima non passa dal compositore unico")

    composizione = modulo(ctx, "composizione")
    preferenze = ctx["moduli"]["preferenze"]
    piano = piano_del_progetto(ctx)
    scala = preferenze.scala_piano(piano, 0.5)
    tmp = Path(tempfile.mkdtemp())
    from PIL import Image

    base = tmp / "fondo.png"
    Image.new("RGB", (540, 960), (40, 44, 38)).save(base)
    sorgenti = {s.scene_number: {"percorso": str(base)} for s in ctx["scene"]}
    a = composizione.segmenti_piano(scala, out_dir=tmp / "a", larghezza=540, altezza=960, sorgenti=sorgenti)
    b = composizione.segmenti_piano(piano, out_dir=tmp / "b", larghezza=1080, altezza=1920, sorgenti=sorgenti)
    for numero in b:
        firma_a = [(s["ruolo"], s["testo"]) for s in a[numero]]
        firma_b = [(s["ruolo"], s["testo"]) for s in b[numero]]
        assert firma_a == firma_b, f"scena {numero}: {firma_a} ≠ {firma_b}"
    assert a[3] and b[3]


@prova("P3", "la geometria scala con la risoluzione, la scelta no")
def p3(ctx):
    composizione = modulo(ctx, "composizione")
    preferenze = ctx["moduli"]["preferenze"]
    piano = piano_del_progetto(ctx)
    tmp = Path(tempfile.mkdtemp())
    from PIL import Image

    base = tmp / "fondo.png"
    Image.new("RGB", (540, 960), (40, 44, 38)).save(base)
    sorgenti = {s.scene_number: {"percorso": str(base)} for s in ctx["scene"]}
    piccolo = composizione.segmenti_piano(preferenze.scala_piano(piano, 0.5), out_dir=tmp / "a", larghezza=540, altezza=960, sorgenti=sorgenti)
    grande = composizione.segmenti_piano(piano, out_dir=tmp / "b", larghezza=1080, altezza=1920, sorgenti=sorgenti)
    assert abs(piccolo[3][0]["stile"]["dimensione"] * 2 - grande[3][0]["stile"]["dimensione"]) < 0.01


@prova("P4", "l'impronta dei testi ignora i campi che non finiscono nei pixel")
def p4(ctx):
    piano_composizione = modulo(ctx, "piano_composizione")
    piano = piano_del_progetto(ctx)
    impronta = piano_composizione.impronta_testi(piano)
    copia = copy.deepcopy(piano)
    copia["scene"][2]["sottotitoli"]["testo"] = ""
    assert piano_composizione.impronta_testi(copia) == impronta


@prova("P5", "l'impronta sente un pixel di differenza (dimensione)")
def p5(ctx):
    piano_composizione = modulo(ctx, "piano_composizione")
    piano = piano_del_progetto(ctx)
    impronta = piano_composizione.impronta_testi(piano)
    copia = copy.deepcopy(piano)
    copia["scene"][2]["elementi"][0]["stile"]["dimensione"] += 1
    assert piano_composizione.impronta_testi(copia) != impronta


@prova("P6", "i sottotitoli sono un canale separato dentro il piano")
def p6(ctx):
    scene = copy.deepcopy(ctx["scene"])
    scene[0].subtitle_text = "Una battuta"
    piano = modulo(ctx, "piano_composizione").costruisci(ctx["progetto"], scene=scene)
    canale = next(s for s in piano["scene"] if s["numero"] == 1)["sottotitoli"]
    assert canale["attivo"] is True
    assert canale["motore"] == "hyperframes_captions"
    assert canale["stile"]


# --------------------------------------------------------------------------- #
# S — migrazione (4)
# --------------------------------------------------------------------------- #
@prova("S1", "il dry-run è in sola lettura")
def s1(ctx):
    migrazione = modulo(ctx, "migrazione_testi")
    progetto = copy.deepcopy(ctx["progetto"])
    prima = json.dumps(progetto, sort_keys=True)
    eventi: list[dict] = []
    esito = migrazione.migra(progetto, applica=False, giornale=eventi.append)
    assert esito["applicato"] is False and esito["eventi"] == [] and eventi == []
    assert json.dumps(progetto, sort_keys=True) == prima


@prova("S2", "non si scrive senza backup verificato")
def s2(ctx):
    migrazione = modulo(ctx, "migrazione_testi")
    try:
        migrazione.migra(ctx["progetto"], applica=True, revisione=61)
    except PermissionError:
        return
    raise AssertionError("la migrazione ha accettato di scrivere senza backup")


@prova("S3", "la migrazione è idempotente")
def s3(ctx):
    migrazione = modulo(ctx, "migrazione_testi")
    tmp = Path(tempfile.mkdtemp())
    backup = migrazione.backup_verificato(ctx["progetto"], tmp / "backup")
    primo = migrazione.migra(ctx["progetto"], applica=True, revisione=61, backup=backup)
    secondo = migrazione.migra(primo["progetto"], applica=True, revisione=62, backup=backup)
    assert primo["eventi"] and secondo["eventi"] == []
    assert secondo["piano"]["idempotente"] is True


@prova("S4", "il ripristino è selettivo e conserva il resto")
def s4(ctx):
    migrazione = modulo(ctx, "migrazione_testi")
    tmp = Path(tempfile.mkdtemp())
    backup = migrazione.backup_verificato(ctx["progetto"], tmp / "backup")
    migrato = migrazione.migra(ctx["progetto"], applica=True, revisione=61, backup=backup)
    ripristinato = migrazione.ripristina(migrato["progetto"], migrato["eventi"], scene=[3])
    s3 = next(s for s in ripristinato["progetto"]["storyboard"] if s["scene_number"] == 3)
    s5 = next(s for s in ripristinato["progetto"]["storyboard"] if s["scene_number"] == 5)
    assert s3["title_text"] == "Qualcosa sta cambiando."
    assert s5["elementi"]


# --------------------------------------------------------------------------- #
# R — chiusura e audio (4)
# --------------------------------------------------------------------------- #
@prova("R1", "dissolvenza a zero resta zero")
def r1(ctx):
    render_state = modulo(ctx, "render_state")
    # 3.7.5 — la chiusura si decide in `preferences.outro_testi`: il `reel_spec`
    # non partecipa più (i suoi valori sono materializzati all'importazione)
    opzioni = render_state.opzioni_outro(
        {}, {"preferences": {"outro_testi": {"dissolvenza_finale_sec": 0}}}
    )
    assert opzioni["dissolvenza_finale_sec"] == 0.0, opzioni
    piano = modulo(ctx, "piano_composizione").costruisci(
        {"preferences": {"outro_testi": {"dissolvenza_finale_sec": 0}}}, scene=[]
    )
    assert piano["chiusura"]["dissolvenza_finale_sec"] == 0.0


@prova("R2", "la dissolvenza finale si applica dopo i testi")
def r2(ctx):
    import inspect

    sorgente = inspect.getsource(
        __import__("kora_studio.agents.cinematic_editor", fromlist=["x"])
    )
    if "aggiungi_overlay" not in sorgente:
        raise AssertionError(
            "il montaggio non passa da un compositore unico: la dissolvenza non può essere "
            "dopo i testi perché i testi si disegnano in due punti diversi"
        )
    pos_testi = sorgente.index("aggiungi_overlay")
    if "fade=t=out" not in sorgente[pos_testi:]:
        raise AssertionError("nessuna dissolvenza finale dopo la composizione dei testi")


@prova("R3", "payoff e footer sono elementi della chiusura, non testo inciso")
def r3(ctx):
    progetto = copy.deepcopy(ctx["progetto"])
    progetto["preferences"]["outro_testi"] = {
        "payoff": "The Art of Being.",
        "footer": "POLICORO",
        "payoff_stile": {"dimensione": 46, "inizio_payoff": 1.0},
        "dissolvenza_finale_sec": 0,
    }
    piano = modulo(ctx, "piano_composizione").costruisci(progetto, scene=ctx["scene"])
    chiusura = next(s for s in piano["scene"] if s["is_outro"])
    payoff = next(e for e in chiusura["elementi"] if e["ruolo"] == "payoff")
    assert payoff["stile"]["dimensione"] == 46
    assert payoff["inizio"] == 1.0
    import inspect

    sorgente = inspect.getsource(__import__("kora_studio.agents.cinematic_editor", fromlist=["x"]))
    assert "render_logo_outro_frame(src_path, outro_png)" in sorgente


@prova("R4", "voce spenta e firma accesa: zero chiamate alla sintesi")
def r4(ctx):
    piano_composizione = modulo(ctx, "piano_composizione")
    # 3.7.5 — la firma è una decisione persistente (`preferences.firma_vocale`)
    progetto = {
        "preferences": {
            "voiceover_abilitato": False,
            "firma_vocale": {"abilitata": True, "usa_asset_approvato": True},
        }
    }
    audio = piano_composizione.audio_del_progetto(progetto)
    assert audio["voce"]["muto"] is True
    assert audio["firma"]["richiesta"] is True and audio["firma"]["muto"] is False
    assert audio["firma"]["chiamate_api"] == 0


# --------------------------------------------------------------------------- #
# esecuzione
# --------------------------------------------------------------------------- #
def esegui(radice: Path, out: Path | None) -> dict[str, Any]:
    ctx = prepara(radice)
    risultati = []
    for codice, titolo, funzione in PROVE:
        try:
            funzione(ctx)
            risultati.append({"prova": codice, "titolo": titolo, "esito": "PASS", "dettaglio": ""})
        except AssertionError as exc:
            risultati.append({"prova": codice, "titolo": titolo, "esito": "FAIL", "dettaglio": str(exc)[:400]})
        except Exception as exc:  # errore inatteso: è comunque un fallimento
            risultati.append(
                {
                    "prova": codice,
                    "titolo": titolo,
                    "esito": "FAIL",
                    "dettaglio": f"{type(exc).__name__}: {exc}",
                    "traccia": traceback.format_exc(limit=2)[-400:],
                }
            )
    passate = sum(1 for r in risultati if r["esito"] == "PASS")
    esito = {
        "radice": str(radice),
        "prove_totali": len(risultati),
        "passate": passate,
        "fallite": len(risultati) - passate,
        "ok": passate == len(risultati),
        "risultati": risultati,
        "moduli_assenti": ctx.get("assenti") or {},
    }
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(esito, ensure_ascii=False, indent=2), encoding="utf-8")
    return esito


def main() -> int:
    parser = argparse.ArgumentParser(description="Collaudo 3.7.5 — 32 prove del piano di composizione")
    parser.add_argument("--radice", default=str(Path(__file__).resolve().parents[2]))
    parser.add_argument("--out", default=None)
    args = parser.parse_args()
    esito = esegui(Path(args.radice).resolve(), Path(args.out) if args.out else None)
    for riga in esito["risultati"]:
        segno = "✔" if riga["esito"] == "PASS" else "✘"
        print(f"{segno} {riga['prova']:>3}  {riga['titolo']}" + (f"  — {riga['dettaglio']}" if riga["dettaglio"] else ""))
    print(f"\n{esito['passate']}/{esito['prove_totali']} prove superate — ok: {esito['ok']}")
    return 0 if esito["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
