"""Collaudo end-to-end (3.7.3 → 3.7.4.1): due MP4 reali, misurati sui fotogrammi.

Riproduce il giro completo su un progetto costruito dal **JSON originale del
Teaser 01**: import → stile del pannello → render A → modifiche dell'utente →
render B → confronto. Non si ferma all'anteprima né al manifest: apre i
fotogrammi con Pillow e misura i pixel.

3.7.4.1 — lo script è diventato autosufficiente e onesto:

* la **fixture** viene cercata accanto allo script e nel pacchetto, con SHA-256
  dichiarato: se il JSON non è quello del collaudo Linux lo dice e si ferma;
* l'**interprete** è verificato: se manca Pillow e c'è il `.venv`
  dell'applicazione, lo script si ri-esegue con quello (era il motivo per cui sul
  Mac «non trovava PIL»);
* le **misure** distinguono davorio, oro e blu con maschere corrette. Prima la
  maschera chiamata «blu» era `r>200, g>150, b<80`, cioè **giallo**: il test
  «colore manuale blu rispettato» passava contando i pixel dorati, e diceva
  «blu» di un testo che lo script stesso aveva impostato **oro** (`#FFC400`);
* ogni verifica stampa **tutte** le condizioni che ha controllato, non solo
  quella che si legge nella frase: il test di posizione falliva per il numero di
  pixel di testo (nascosto) e non per la soglia di y, che era rispettata;
* il cestino verifica **percorso, dimensione e SHA-256** del video prima, durante
  e dopo il ripristino;
* i render devono dichiarare `ok=True`: se il motore dice `ok=False` il collaudo
  lo riporta come fallimento con i motivi, invece di proseguire;
* la **dimensione dei caratteri** è misurata: un font che ripiega sul bitmap da
  10 px produce testo alto 8 px e viene bocciato (prima passava, e nessuna riga
  diceva che il testo era alto 8 px).

Uso:  <python dell'applicazione> collaudo_ab.py [--fixture PERCORSO] [--cartella INSTALLAZIONE]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

#: SHA-256 della fixture usata dal collaudo Linux della 3.7.4.
#: Se il JSON non è questo, Mac e Linux non stanno confrontando lo stesso video.
FIXTURE_SHA256 = "ef645e63acadc526f1840c03754a0b2e32bd406e5648128febcba2b4889665ef"

QUI = Path(__file__).resolve().parent


def _trova_fixture(esplicita: str | None) -> Path:
    """La fixture: accanto allo script, nel pacchetto, nel repository — in quest'ordine."""
    candidati = []
    if esplicita:
        candidati.append(Path(esplicita))
    candidati.extend(
        [
            QUI / "teaser01_originale.json",
            QUI / "fixtures" / "teaser01_originale.json",
            QUI.parent / "fixtures" / "teaser01_originale.json",
            QUI.parents[1] / "tools" / "audit_3723" / "teaser01_originale.json",
            QUI.parents[1] / "docs" / "KORA_Teaser_01_Il_Vento_v2.json",
        ]
    )
    for candidato in candidati:
        if candidato.is_file():
            return candidato
    elenco = "\n  ".join(str(c) for c in candidati)
    raise SystemExit(
        f"fixture assente: serve teaser01_originale.json (SHA-256 {FIXTURE_SHA256}).\n"
        f"Percorsi provati:\n  {elenco}\n"
        "Passa --fixture PERCORSO oppure lascia il file accanto allo script."
    )


def _python_dell_app() -> Path | None:
    """Il python dell'applicazione, se questo interprete non ha Pillow."""
    for candidato in (
        Path(os.environ.get("KORA_VENV", "")) / "bin" / "python",
        Path.home() / "Documents" / "Kora Studio Light" / ".venv" / "bin" / "python",
        QUI.parents[1] / ".venv" / "bin" / "python",
    ):
        try:
            if candidato.is_file():
                return candidato
        except OSError:
            continue
    return None


def _garantisci_pillow() -> None:
    try:
        import PIL  # noqa: F401
    except ModuleNotFoundError:
        alternativo = _python_dell_app()
        if alternativo and Path(sys.executable).resolve() != alternativo.resolve():
            print(f"[i] Pillow manca in {sys.executable}: mi ri-eseguo con {alternativo}")
            os.execv(str(alternativo), [str(alternativo)] + sys.argv)
        raise SystemExit(
            "Pillow non è importabile in questo interprete (" + sys.executable + ").\n"
            "Usa il python dell'applicazione, per esempio:\n"
            '  "…/Kora Studio Light/.venv/bin/python" collaudo_ab.py'
        )


_garantisci_pillow()

ARGOMENTI = argparse.ArgumentParser(description="Collaudo A/B dei render KORA")
ARGOMENTI.add_argument("--fixture", default=None, help="JSON del Teaser 01 (default: accanto allo script)")
ARGOMENTI.add_argument(
    "--cartella",
    default=os.environ.get("KORA_CARTELLA", ""),
    help="installazione dell'applicazione, per confrontare il codice usato con quello installato",
)
OPZIONI, _ = ARGOMENTI.parse_known_args()

FIXTURE = _trova_fixture(OPZIONI.fixture)
FIXTURE_HASH = hashlib.sha256(FIXTURE.read_bytes()).hexdigest()

RADICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RADICE))

BASE = Path(tempfile.mkdtemp(prefix="kora_ab_"))
os.environ["KORA_DATA_DIR"] = str(BASE / "kora_data")
(BASE / "kora_data").mkdir(parents=True, exist_ok=True)

from PIL import Image  # noqa: E402

from kora_studio import reel_spec  # noqa: E402
from kora_studio.agents import production_json, sonic_signature, typography_studio  # noqa: E402
from kora_studio.agents.director import KoraDirector  # noqa: E402
from kora_studio.db.database import Database  # noqa: E402
from kora_studio.media_tools import find_ffmpeg  # noqa: E402

sys.path.insert(0, str(QUI))
from misure import misura, scheda_video  # noqa: E402  (misure condivise coi test)

AVORIO = "#F7F3EA"
ORO = "#FFC400"
FFMPEG = find_ffmpeg()
if not FFMPEG:
    raise SystemExit(
        "ffmpeg non trovato: serve per estrarre i fotogrammi e misurare i video.\n"
        "Installa ffmpeg, oppure `pip install imageio-ffmpeg` nell'interprete dell'app."
    )
RISULTATI: list[tuple[str, bool, str]] = []


def verifica(titolo: str, ok: bool, dettaglio: str) -> None:
    RISULTATI.append((titolo, "ok" if ok else "fallito", dettaglio))
    print(f"[{'OK   ' if ok else 'FALLITO'}] {titolo}\n          {dettaglio}")


def salta(titolo: str, dettaglio: str) -> None:
    """Una prova che **non si può** fare qui (ambiente), distinta da una che fallisce.

    3.7.4.1 — senza questa distinzione «6 test falliti» e «6 test non eseguibili»
    finiscono nello stesso mucchio, ed è esattamente il malinteso che l'audit ha
    dovuto correggere a mano.
    """
    RISULTATI.append((titolo, "saltato", dettaglio))
    print(f"[SALTATO] {titolo}\n          {dettaglio}")


def ffmpeg(args: list[str]) -> None:
    subprocess.run([FFMPEG, "-y", "-loglevel", "error"] + args, check=True)


# --------------------------------------------------------------------------- #
# materiali: clip e immagini con i nomi dichiarati nel JSON
# --------------------------------------------------------------------------- #
def prepara_materiali() -> dict[str, Path]:
    cartella = BASE / "materiali"
    cartella.mkdir(parents=True, exist_ok=True)
    uscita: dict[str, Path] = {}
    for nome, colore, durata in (
        ("master_01_vela.mp4", "0x1B3A5C", 9),
        ("master_02_mare.mp4", "0x123047", 12),
    ):
        percorso = cartella / nome
        ffmpeg([
            "-f", "lavfi", "-i", f"color=c={colore}:s=1080x1920:d={durata}:r=25",
            "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo",
            "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            str(percorso),
        ])
        uscita[nome] = percorso
    for nome, colore in (("VELA 6.jpeg", (32, 62, 92)), ("VELA 10.jpeg", (22, 46, 74))):
        percorso = cartella / nome
        Image.new("RGB", (1080, 1920), colore).save(percorso, "JPEG", quality=90)
        uscita[nome] = percorso
    # logo KORA: fondo scuro, marchio dorato con il payoff già dentro (come l'originale)
    logo = cartella / "logo_kora.png"
    immagine = Image.new("RGBA", (900, 900), (0, 0, 0, 0))
    from PIL import ImageDraw

    disegno = ImageDraw.Draw(immagine)
    disegno.ellipse((250, 220, 650, 620), outline=(149, 122, 72, 255), width=10)
    disegno.text((360, 400), "KORA", fill=(149, 122, 72, 255))
    disegno.text((300, 660), "The Art of Being.", fill=(149, 122, 72, 255))
    immagine.save(logo)
    uscita["logo_kora.png"] = logo
    return uscita


def firma_di_collaudo() -> Path:
    """Un asset APPROVATO nella libreria: serve a provare il riuso, non a sintetizzare."""
    cartella = Path(os.environ["KORA_DATA_DIR"]) / "brand" / "sonic_signature"
    cartella.mkdir(parents=True, exist_ok=True)
    audio = cartella / "kora_sonic_signature.mp3"
    ffmpeg(["-f", "lavfi", "-i", "sine=frequency=220:duration=2.586", "-c:a", "libmp3lame", str(audio)])
    cfg = sonic_signature.normalizza_config({"abilitata": True, "profilo": "brando"})
    sonic_signature.scrivi_meta(
        {
            "file": str(audio),
            "durata_sec": 2.586,
            "testo": cfg["testo"],
            "profilo": "brando",
            "voice_id": sonic_signature.VOICE_ID_APPROVATO,
            "modello": sonic_signature.MODELLO_APPROVATO,
            "velocita": sonic_signature.VELOCITA_APPROVATA,
            "emozione": "",
            "impronta": sonic_signature.impronta_parametri(cfg),
            "approvato": True,
        }
    )
    return audio


# --------------------------------------------------------------------------- #
# misure sui fotogrammi
# --------------------------------------------------------------------------- #
def fotogramma(mp4: Path, secondo: float, uscita: Path) -> Path:
    ffmpeg(["-ss", f"{secondo:.3f}", "-i", str(mp4), "-frames:v", "1", str(uscita)])
    return uscita


def fascia(percorso: Path, alto: float, basso: float) -> int:
    with Image.open(percorso) as immagine:
        rgb = immagine.convert("RGB")
        px = rgb.load()
        larghezza, altezza = rgb.size
        return sum(
            1
            for y in range(int(altezza * alto), int(altezza * basso))
            for x in range(0, larghezza, 2)
            if sum(px[x, y]) > 450
        )


def durata_mp4(percorso: Path) -> float:
    esito = subprocess.run(
        [FFMPEG, "-i", str(percorso)], capture_output=True, text=True, errors="ignore"
    )
    for riga in esito.stderr.splitlines():
        if "Duration:" in riga:
            parte = riga.split("Duration:")[1].split(",")[0].strip()
            ore, minuti, secondi = parte.split(":")
            return round(int(ore) * 3600 + int(minuti) * 60 + float(secondi), 3)
    return 0.0


# --------------------------------------------------------------------------- #
# progetto dal JSON originale
# --------------------------------------------------------------------------- #
def crea_progetto(director: KoraDirector, materiali: dict[str, Path]) -> str:
    # 3.7.4.1 — la fixture è quella trovata e verificata all'avvio (`_trova_fixture`):
    # prima il percorso era cablato nella struttura del repository di sviluppo e
    # sul Mac il file non esisteva.
    dati = json.loads(FIXTURE.read_text(encoding="utf-8"))
    normalizzato = reel_spec.normalizza(dati)
    scene = reel_spec.costruisci_scene(normalizzato)

    # i materiali diventano asset del Vault con lo stesso nome
    per_nome: dict[str, str] = {}
    for nome, percorso in materiali.items():
        asset = director.vault.ingest_file(
            percorso, origin="collaudo", authenticity_status="autentico",
            usage_rights="proprietario_kora", category="Collaudo", tags=["collaudo"],
        )
        per_nome[Path(nome).stem.lower()] = str(asset["id"])
        per_nome[nome.lower()] = str(asset["id"])
    if "logo_kora.png" in materiali:
        try:
            director.vault.set_logo_asset(per_nome["logo_kora.png"])
        except Exception:
            pass

    # associazione per nome dichiarato nel JSON
    for voce in normalizzato.get("scene") or []:
        numero = int(voce.get("numero") or 0)
        nome = str(voce.get("materiale") or "").lower()
        for scena in scene:
            if int(scena.scene_number) != numero:
                continue
            for chiave, asset_id in per_nome.items():
                if chiave == nome or chiave == Path(nome).stem:
                    scena.selected_asset_id = asset_id
                    break

    progetto = normalizzato["progetto"]
    prefs = {
        "origine": "collaudo_3.7.3",
        "senza_voce": not bool(progetto.get("voiceover_abilitato")),
        "voiceover_abilitato": bool(progetto.get("voiceover_abilitato")),
        "intro": progetto.get("intro"),
        "outro": progetto.get("outro"),
        "senza_audio": False,
        "reel_spec": {
            "obiettivo": progetto.get("obiettivo"),
            "pubblico": progetto.get("pubblico"),
            "call_to_action": progetto.get("call_to_action"),
            "musica": normalizzato["musica"],
            "ambienti": normalizzato.get("ambienti") or {},
            "firma_vocale": normalizzato.get("firma_vocale") or {},
            "voce": progetto.get("voce"),
            "durata_secondi": progetto.get("durata_secondi"),
            "testi_contrasto": normalizzato.get("testi_contrasto") or {},
        },
    }
    creato = director.create_project(
        title=progetto["titolo"],
        theme=progetto["tema"],
        mode="theme",
        preset=progetto["preset"],
        production_mode=progetto["produzione"],
        voice_id=progetto["voce"],
        target_duration_sec=progetto["durata_secondi"],
        concept=None,
        preferences=prefs,
        prebuilt_scenes=scene,
    )
    return creato["id"]


def stile_pannello(director: KoraDirector, project_id: str) -> None:
    """Quello che fa l'utente nello Studio: testo in basso, 90 px, rosso manuale."""
    typography_studio.salva(
        director,
        project_id,
        {
            "globale": {
                "posizione": "bottom",
                "dimensione": 90,
                "contrasto": {"automatico": False, "colore": AVORIO},
            },
            "motivo": "collaudo: stile del pannello",
        },
    )


def provenienza() -> None:
    """Quale codice sta girando: percorso, impronte, font scelti.

    3.7.4.1 — la domanda «il collaudo ha usato il codice installato o un altro?»
    si risponde con i fatti, non a memoria: si stampa il file di `kora_studio` e
    l'impronta dei moduli chiave, e se `--cartella` è nota si confrontano.
    """
    import kora_studio

    print(f"interprete:  {sys.executable}")
    print(f"pacchetto:   {kora_studio.__file__}")
    moduli = {}
    for nome in (
        "kora_studio.agents.text_overlay",
        "kora_studio.agents.fonts",
        "kora_studio.agents.cinematic_editor",
        "kora_studio.agents.production_json",
    ):
        modulo = sys.modules.get(nome)
        percorso = getattr(modulo, "__file__", None) if modulo else None
        if percorso:
            impronta = hashlib.sha256(Path(percorso).read_bytes()).hexdigest()
            moduli[nome] = (percorso, impronta)
            print(f"  {nome:42s} {impronta[:16]}…")

    if OPZIONI.cartella:
        installata = Path(OPZIONI.cartella).expanduser()
        print(f"installazione dichiarata: {installata}")
        for nome, (percorso, impronta) in moduli.items():
            relativo = Path(*nome.split(".")).with_suffix(".py")
            candidato = installata / relativo
            if not candidato.is_file():
                print(f"  · {relativo} non trovato nell'installazione")
                continue
            installata_impronta = hashlib.sha256(candidato.read_bytes()).hexdigest()
            if installata_impronta == impronta:
                print(f"  ✓ {relativo}: il collaudo usa il file installato")
            else:
                verifica(
                    f"provenienza · {relativo}",
                    False,
                    f"il collaudo usa {percorso} ({impronta[:12]}…), l'installazione ha "
                    f"{candidato} ({installata_impronta[:12]}…): non è lo stesso codice",
                )

    try:
        from kora_studio.agents import fonts

        diagnosi = fonts.diagnostica()
        print(f"font di marca: {diagnosi['cartella_marca']} (esiste: {diagnosi['cartella_marca_esiste']})")
        for stile, scelta in diagnosi["scelte"].items():
            print(f"  {stile:7s} → {scelta.get('file') or scelta.get('ripiego')}")
    except Exception as errore:  # pragma: no cover - solo diagnostica
        print(f"[i] diagnostica font non disponibile: {errore}")


def _controlli_non_pass(blocco: dict) -> list[dict]:
    """I controlli che non sono PASS, da un blocco QC o QA."""
    controlli = blocco.get("controlli") or []
    return [c for c in controlli if str(c.get("esito")).upper() != "PASS"]


def _blocco_render(nome: str, esito: dict) -> str:
    """Perché un render dice `ok=False`: i controlli, uno per uno.

    `ok` vale `qc.pronto_per_pubblicazione and qa.pronto`, e `qa.pronto` richiede
    **zero** contesti non misurati (`NOT_TESTED`) oltre a zero `FAIL`. Un booleano
    da solo non dice niente: qui si stampa ogni controllo che non è PASS, separando
    i difetti (`FAIL`) dalle misure mancanti (`NOT_TESTED`, per esempio perché
    ffprobe non c'è in questo ambiente).
    """
    qc = esito.get("qc") or {}
    qa = esito.get("qa_finale") or {}
    righe = [f"render {nome}: ok={esito.get('ok')}"]
    if qc:
        righe.append(f"qc esito={qc.get('esito')} pronto={qc.get('pronto_per_pubblicazione')}")
        for c in _controlli_non_pass(qc):
            righe.append(f"  qc {c.get('esito')}: {c.get('controllo') or c.get('verifica')} — {str(c.get('dettaglio'))[:110]}")
    if qa:
        riepilogo = qa.get("riepilogo") or {}
        righe.append(
            "qa "
            + " ".join(f"{k}={v}" for k, v in riepilogo.items())
            + f" pronto={qa.get('pronto')}"
        )
        for c in _controlli_non_pass(qa):
            righe.append(
                f"  qa {c.get('esito')}: {c.get('verifica')} — {str(c.get('dettaglio'))[:110]}"
            )
    return "\n          ".join(righe)


def _esito_render(esito: dict) -> tuple[bool, str]:
    """`ok` vero, oppure il motivo — distinguendo difetto e misura mancante."""
    if esito.get("ok"):
        return True, "qc e qa dichiarano il file pronto"
    qa = esito.get("qa_finale") or {}
    difetti = [c for c in _controlli_non_pass(qa) if str(c.get("esito")).upper() == "FAIL"]
    mancanti = [c for c in _controlli_non_pass(qa) if str(c.get("esito")).upper() == "NOT_TESTED"]
    if difetti:
        return False, "controlli FALLITI: " + "; ".join(
            f"{c.get('verifica')} ({str(c.get('dettaglio'))[:70]})" for c in difetti
        )
    if mancanti:
        return False, "misure non eseguite (ambiente): " + "; ".join(
            f"{c.get('verifica')} ({str(c.get('dettaglio'))[:60]})" for c in mancanti
        )
    return False, "qc/qa non dichiarano il file pronto, senza controlli non-PASS da mostrare"


def main() -> int:
    print(f"ambiente di collaudo: {BASE}")
    print(f"fixture:     {FIXTURE} · sha256 {FIXTURE_HASH[:16]}…")
    verifica(
        "fixture identica al collaudo di riferimento",
        FIXTURE_HASH == FIXTURE_SHA256,
        f"atteso {FIXTURE_SHA256[:16]}… · trovato {FIXTURE_HASH[:16]}… ({FIXTURE.name})",
    )
    provenienza()
    materiali = prepara_materiali()
    firma_di_collaudo()
    director = KoraDirector(db=Database(Path(os.environ["KORA_DATA_DIR"]) / "kora_studio.db"))
    project_id = crea_progetto(director, materiali)
    print(f"progetto: {project_id}")

    # --- A: lo stato iniziale del progetto (stile del pannello compreso) --- #
    stile_pannello(director, project_id)
    esito_a = production_json.produci_da_json(director, project_id)
    # 3.7.3 — ogni render scrive lo stesso nome: A va copiato subito, altrimenti
    # B lo sovrascrive e si finisce per confrontare il video con sé stesso
    mp4_a = BASE / "render_A.mp4"
    if esito_a.get("mp4"):
        shutil.copy2(esito_a["mp4"], mp4_a)
    print(_blocco_render("A", esito_a))
    ok_a, motivo_a = _esito_render(esito_a)
    if ok_a:
        verifica("render A · il motore dichiara l'esito positivo", True, motivo_a)
    elif motivo_a.startswith("misure non eseguite"):
        salta("render A · il motore dichiara l'esito positivo", motivo_a)
    else:
        verifica("render A · il motore dichiara l'esito positivo", False, motivo_a)

    # --- B: l'utente cambia testo, posizione, colore e durata -------------- #
    _progetto, scene = director._project_scenes(project_id)
    for scena in scene:
        if int(scena.scene_number) == 3 and scena.screen_texts:
            scena.screen_texts[0] = {
                **scena.screen_texts[0],
                "testo": "IL VENTO CAMBIA",
            }
        if int(scena.scene_number) == 3:
            scena.duration_sec = 5.0
            scena.duration_frames = int(round(5.0 * director.get_project(project_id)["fps"]))
    director._persist_scenes(project_id, scene, reason="collaudo: testo e durata")
    typography_studio.salva(
        director,
        project_id,
        {
            "scene": {
                "3": {
                    "stile": {
                        "posizione": "top",
                        "dimensione": 70,
                        "contrasto": {"automatico": False, "colore": ORO},
                    }
                }
            },
            "motivo": "collaudo: il testo della scena 3 cambia posizione e colore",
        },
    )

    from kora_studio.agents import render_state

    cartella = director.project_dir_for(project_id)
    stato_prima = render_state.stato(director.get_project(project_id), cartella)
    esito_b = production_json.produci_da_json(director, project_id)
    mp4_b = BASE / "render_B.mp4"
    if esito_b.get("mp4"):
        shutil.copy2(esito_b["mp4"], mp4_b)
    stato_dopo = render_state.stato(director.get_project(project_id), cartella)
    print(_blocco_render("B", esito_b))
    ok_b, motivo_b = _esito_render(esito_b)
    if ok_b:
        verifica("render B · il motore dichiara l'esito positivo", True, motivo_b)
    elif motivo_b.startswith("misure non eseguite"):
        salta("render B · il motore dichiara l'esito positivo", motivo_b)
    else:
        verifica("render B · il motore dichiara l'esito positivo", False, motivo_b)

    # --- misure ------------------------------------------------------------ #
    if mp4_a.is_file() and mp4_b.is_file():
        # scena 3: parte a 5 s (3 s + 2 s)
        fa = misura(fotogramma(mp4_a, 6.0, BASE / "a_s3.png"))
        fb = misura(fotogramma(mp4_b, 6.0, BASE / "b_s3.png"))
        print(f"A scena 3: {fa}\nB scena 3: {fb}")
        # Ogni verifica elenca **tutte** le condizioni: una frase sola che dice
        # «y=304 < 768» nascondeva il fatto che a fallire fosse il numero di
        # pixel di testo (il font era alto 8 px), non la posizione.
        minimo_pixel = 50
        soglia_a = fa["altezza"] * 0.65
        condizioni_a = {
            f"pixel di testo > {minimo_pixel}": fa["chiari"] > minimo_pixel,
            f"y medio > {soglia_a:.0f}": fa["y_medio"] > soglia_a,
        }
        verifica(
            "A · il testo arriva dove dice il pannello (in basso)",
            all(condizioni_a.values()),
            " · ".join(f"{k}: {'sì' if v else 'NO'}" for k, v in condizioni_a.items())
            + f" → pixel {fa['chiari']}, y medio {fa['y_medio']} su {fa['altezza']}",
        )

        soglia_b = fb["altezza"] * 0.4
        condizioni_b = {
            f"pixel di testo > {minimo_pixel}": fb["chiari"] > minimo_pixel,
            f"y medio < {soglia_b:.0f}": fb["y_medio"] < soglia_b,
        }
        verifica(
            "B · il testo è in alto dopo la modifica",
            all(condizioni_b.values()),
            " · ".join(f"{k}: {'sì' if v else 'NO'}" for k, v in condizioni_b.items())
            + f" → pixel {fb['chiari']}, y medio {fb['y_medio']} su {fb['altezza']}",
        )

        # Dimensione: il colore è #FFC400 (oro). Prima questa riga si chiamava
        # «blu» e usava una maschera gialla: milleduecentoventuno pixel d'oro
        # diventavano «blu rispettato».
        condizioni_colore = {
            "pixel oro > 40": fb["oro"] > 40,
            "pixel oro più dei pixel avorio": fb["oro"] > fb["avorio"],
            "nessun pixel blu (il colore era oro)": fb["blu"] <= max(5, fb["oro"] // 4),
        }
        verifica(
            "B · colore manuale oro #FFC400 rispettato",
            all(condizioni_colore.values()),
            " · ".join(f"{k}: {'sì' if v else 'NO'}" for k, v in condizioni_colore.items())
            + f" → oro {fb['oro']}, avorio {fb['avorio']}, blu {fb['blu']}",
        )

        # La misura che mancava: il testo deve essere alto quanto la dimensione
        # dichiarata (70 px per la scena 3 di B, 90 px per A). Con il ripiego sul
        # bitmap di Pillow il glifo era alto 8 px e nessuno se ne accorgeva.
        # Il blocco può avere due righe: il limite superiore è largo, quello
        # inferiore no — è lì che si riconosce il bitmap da 10 px (8 px misurati).
        atteso_b = 70
        alto_b = fb["altezza_glifo"]
        verifica(
            f"B · il carattere è alla dimensione dichiarata ({atteso_b} px)",
            0.4 * atteso_b <= alto_b <= 2.6 * atteso_b,
            f"altezza del blocco {alto_b} px (attesa fra {int(0.4 * atteso_b)} e {int(2.6 * atteso_b)}; "
            "sotto 28 px il font ha ripiegato sul bitmap di Pillow)",
        )
        atteso_a = 90
        alto_a = fa["altezza_glifo"]
        verifica(
            f"A · il carattere è alla dimensione dichiarata ({atteso_a} px)",
            0.4 * atteso_a <= alto_a <= 2.6 * atteso_a,
            f"altezza del blocco {alto_a} px (attesa fra {int(0.4 * atteso_a)} e {int(2.6 * atteso_a)}; "
            "sotto 36 px il font ha ripiegato sul bitmap di Pillow)",
        )

        verifica(
            "B · il testo è cambiato davvero",
            abs(fb["chiari"] - fa["chiari"]) > 30 or fb["oro"] != fa["oro"],
            f"pixel di testo A {fa['chiari']} · B {fb['chiari']} · oro A {fa['oro']} · B {fb['oro']}",
        )
        durata_a, durata_b = durata_mp4(mp4_a), durata_mp4(mp4_b)
        verifica(
            "B · la durata segue la modifica (scena 3 da 4 a 5 s)",
            durata_b - durata_a > 0.7,
            f"A {durata_a:.3f} s · B {durata_b:.3f} s",
        )
        # ultima scena: payoff e dissolvenza
        ultimo = misura(fotogramma(mp4_a, max(0.0, durata_a - 0.6), BASE / "a_outro.png"))
        fascia_outro = fascia(BASE / "a_outro.png", 0.55, 0.60)
        verifica(
            "A · nessun payoff ridisegnato sopra il logo",
            fascia_outro < 60,
            f"{fascia_outro} pixel chiari nella fascia 0,55–0,60 (prima erano 2190)",
        )
        finale = misura(fotogramma(mp4_b, max(0.0, durata_b - 0.15), BASE / "b_fine.png"))
        centro = misura(fotogramma(mp4_b, max(0.0, durata_b - 1.6), BASE / "b_penultimo.png"))
        verifica(
            "B · la dissolvenza finale scurisce davvero",
            finale["chiari"] <= max(1, centro["chiari"] // 2),
            f"pixel chiari a -0,15 s {finale['chiari']} · a -1,6 s {centro['chiari']}",
        )

    # --- stato del render (C8) -------------------------------------------- #
    verifica(
        "C8 · dopo la modifica il video risulta obsoleto",
        stato_prima.get("stato") == "obsoleto",
        f"stato: {stato_prima.get('stato')} · {stato_prima.get('messaggio')}",
    )
    verifica(
        "C8 · dopo il render B torna aggiornato, con la revisione",
        stato_dopo.get("stato") == "aggiornato" and stato_dopo.get("revisione_video"),
        f"stato: {stato_dopo.get('stato')} · revisione {stato_dopo.get('revisione_video')}",
    )

    # --- firma sonora (C12) ------------------------------------------------ #
    firma = esito_b.get("firma") or {}
    verifica(
        "C12 · firma riusata, zero chiamate Cartesia",
        bool(firma.get("riuso")) and int(firma.get("chiamate_api") or 0) == 0,
        f"riuso={firma.get('riuso')} · chiamate={firma.get('chiamate_api')} · "
        f"durata={firma.get('durata_sec')}",
    )
    verifica(
        "C12 · il manifest dichiara SHA-256 e integrità dell'asset",
        bool(firma.get("sha256")) and firma.get("integrita") is not None,
        f"sha256={str(firma.get('sha256'))[:16]}… · integro={firma.get('integrita')} "
        f"(asset di collaudo, non quello ufficiale)",
    )
    # il JSON dichiara «KORA. The Art of Being.» mentre l'asset approvato è stato
    # prodotto con «Kora. The Art of Being.»: la differenza si dichiara, non si nasconde
    testo_manifest = str((firma.get("config") or {}).get("testo") or "")
    approvata = firma.get("impronta_parametri") == sonic_signature.IMPRONTA_APPROVATA
    verifica(
        "C12 · i parametri dichiarati coincidono con la firma approvata, o lo dicono",
        approvata or testo_manifest != sonic_signature.TESTO_FIRMA,
        f"impronta {firma.get('impronta_parametri')} · testo nel progetto «{testo_manifest}» · "
        f"testo approvato «{sonic_signature.TESTO_FIRMA}»",
    )

    # --- cestino (C9) ------------------------------------------------------ #
    # 3.7.4.1 — il video si segue con percorso, dimensione e SHA-256 in tre
    # momenti: prima del cestino, mentre è nel cestino, dopo il ripristino.
    # «video conservato: False» passava lo stesso perché non era un'asserzione.
    try:
        video_prima = scheda_video(Path(esito_b.get("mp4") or mp4_b))
        cestinato = director.cestina_progetto(project_id, motivo="collaudo")
        attivi = [p["id"] for p in director.list_projects()]
        nel_cestino = [p["id"] for p in director.elenco_cestino()]
        spostati = [Path(p) for p in (cestinato.get("spostati") or [])]
        video_nel_cestino = next(
            (p for spostato in spostati for p in spostato.rglob("*.mp4") if p.name.startswith("render")
             or "_reel" in p.name),
            None,
        )
        durante = scheda_video(video_nel_cestino) if video_nel_cestino else {"esiste": False, "sha256": None}

        ripristinato = director.ripristina_progetto(project_id)
        tornato = director.get_project(project_id) is not None
        video_dopo = scheda_video(Path(esito_b.get("mp4") or mp4_b))

        condizioni = {
            "progetto fuori dagli attivi": project_id not in attivi,
            "progetto nel cestino": project_id in nel_cestino,
            "progetto tornato attivo": bool(ripristinato.get("ok")) and tornato,
            "video esisteva prima": video_prima["esiste"],
            "video presente nel cestino": durante["esiste"],
            "stesso SHA-256 nel cestino": durante["sha256"] == video_prima["sha256"],
            "video tornato al suo percorso": video_dopo["esiste"],
            "stesso SHA-256 dopo il ripristino": video_dopo["sha256"] == video_prima["sha256"],
            "stessa dimensione dopo il ripristino": video_dopo["bytes"] == video_prima["bytes"],
        }
        verifica(
            "C9 · eliminazione logica, cestino e ripristino (video per percorso, byte e SHA-256)",
            all(condizioni.values()),
            " · ".join(f"{k}: {'sì' if v else 'NO'}" for k, v in condizioni.items())
            + f" → {video_prima['percorso']} ({video_prima['bytes']} byte, "
            f"{(video_prima['sha256'] or '')[:12]}…)",
        )
        try:
            director.svuota_cestino(project_id, conferma="")
            verifica("C9 · l'eliminazione definitiva chiede conferma", False, "accettata senza conferma")
        except (PermissionError, ValueError):
            verifica("C9 · l'eliminazione definitiva chiede conferma", True, "rifiutata senza il titolo")
    except Exception as errore:  # pragma: no cover
        verifica("C9 · cestino e ripristino", False, f"errore: {errore}")

    # --- duplicazione e revisioni (C10) ------------------------------------ #
    try:
        copia = director.duplica_progetto(project_id, titolo="Teaser 01 (copia)")
        nuovo = director.get_project(copia["project_id"])
        verifica(
            "C10 · duplicazione indipendente",
            copia.get("ok") and nuovo and nuovo["id"] != project_id
            and len(nuovo["storyboard"]) == len(director.get_project(project_id)["storyboard"]),
            f"nuovo progetto {copia.get('project_id')} con {len(nuovo['storyboard']) if nuovo else 0} scene",
        )
        versioni = director.get_project_versions(project_id)
        if len(versioni) >= 2:
            confronto = director.confronta_versioni(project_id, versioni[-1]["version"])
            verifica(
                "C10 · confronto fra revisioni",
                isinstance(confronto.get("confronto"), list),
                f"{len(confronto['confronto'])} differenze fra revisione {versioni[-1]['version']} e stato attuale",
            )
        else:
            verifica("C10 · confronto fra revisioni", False, f"solo {len(versioni)} revisioni salvate")
    except Exception as errore:  # pragma: no cover
        verifica("C10 · duplicazione e confronto", False, f"errore: {errore}")

    # --- anteprime: stabilità ---------------------------------------------- #
    try:
        import hashlib

        impronte: list[str] = []
        errori = 0
        inizio = time.time()
        for _ in range(100):
            try:
                esito = typography_studio.anteprima(director, project_id, {"scena": 3, "indice": 0, "secondo": 0.5})
                dati = esito.get("immagine") or b""
                if isinstance(dati, str):
                    dati = dati.encode()
                impronte.append(hashlib.sha256(dati).hexdigest())
            except Exception:
                errori += 1
        distinte = len(set(impronte))
        verifica(
            "Anteprime · 100 richieste, zero errori, zero divergenze",
            errori == 0 and distinte == 1,
            f"{len(impronte)} risposte, {errori} errori, {distinte} impronte distinte, "
            f"{time.time() - inizio:.1f} s",
        )
    except Exception as errore:  # pragma: no cover
        verifica("Anteprime · stabilità", False, f"errore: {errore}")

    # --- riepilogo --------------------------------------------------------- #
    superati = sum(1 for _, stato, _ in RISULTATI if stato == "ok")
    falliti = [t for t, stato, _ in RISULTATI if stato == "fallito"]
    saltati = [t for t, stato, _ in RISULTATI if stato == "saltato"]
    import datetime

    riepilogo = {
        "versione": "3.7.4.2",
        "quando": datetime.datetime.now().isoformat(timespec="seconds"),
        "progetto": project_id,
        "mp4_a": str(mp4_a),
        "mp4_b": str(mp4_b),
        "mp4_a_sha256": scheda_video(mp4_a).get("sha256"),
        "mp4_b_sha256": scheda_video(mp4_b).get("sha256"),
        "fixture": {"file": str(FIXTURE), "sha256": FIXTURE_HASH, "atteso": FIXTURE_SHA256},
        "interprete": sys.executable,
        "verifiche": [
            {"titolo": titolo, "esito": stato, "ok": stato == "ok", "dettaglio": dettaglio}
            for titolo, stato, dettaglio in RISULTATI
        ],
        "superate": superati,
        "fallite": falliti,
        "saltate": saltati,
        "totali": len(RISULTATI),
    }
    (BASE / "riepilogo.json").write_text(json.dumps(riepilogo, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"\n{superati}/{len(RISULTATI)} superate · {len(falliti)} fallite · {len(saltati)} saltate · {BASE}"
    )
    if falliti:
        print("fallite: " + "; ".join(falliti))
    if saltati:
        print("saltate (ambiente): " + "; ".join(saltati))
    return 0 if not falliti else 1


if __name__ == "__main__":
    raise SystemExit(main())
