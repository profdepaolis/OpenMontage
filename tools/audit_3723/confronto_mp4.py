#!/usr/bin/env python3
"""KORA Studio — audit 3.7.3: confronto fra anteprima e MP4 realmente esportato.

Renderizza un Reel vero con FFmpeg (due scene + chiusura), poi misura **dove**
finisce il testo colorato nei fotogrammi del video e lo confronta con la posizione
che il Typography Studio mostra in anteprima per la stessa scena.

    python3 tools/audit_3723/confronto_mp4.py

Non chiama Cartesia, non usa la rete, non tocca l'installazione.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
if str(RADICE) not in sys.path:
    sys.path.insert(0, str(RADICE))

BASE = Path(tempfile.mkdtemp(prefix="kora_mp4_"))
os.environ["KORA_DATA_DIR"] = str(BASE / "kora_data")
os.environ.pop("CARTESIA_API_KEY", None)

from PIL import Image  # noqa: E402

from kora_studio.agents import typography, typography_studio  # noqa: E402
from kora_studio.agents.director import KoraDirector  # noqa: E402
from kora_studio.db.database import Database  # noqa: E402
from kora_studio.db.models import StoryboardScene  # noqa: E402
from kora_studio.media_tools import find_ffmpeg  # noqa: E402

ROSSO = "#E01010"
LARG, ALT = 1080, 1920


def scena(numero: int, durata: float, testo: str, asset: str, *, outro: bool = False) -> StoryboardScene:
    frame = int(round(durata * 25))
    return StoryboardScene(
        scene_number=numero, start_frame=0, end_frame=frame, duration_frames=frame,
        start_sec=0.0, end_sec=round(durata, 3), duration_sec=round(durata, 3),
        narrative_goal="audit", is_outro=outro, asset_mode="outro" if outro else "original",
        selected_asset_id=asset, camera_motion="none", transition="none",
        screen_texts=[{"testo": testo, "inizio": 0.2, "fine": round(durata - 0.2, 3),
                       "ruolo": "editoriale", "posizione": "center"}] if testo else [],
        voiceover_enabled=False, scene_uid=f"mp4{numero:02d}",
    )


def inchiostro(percorso: Path) -> tuple[int, int]:
    """(pixel di testo, y medio) — qualunque colore chiaro su fondo scuro."""
    with Image.open(percorso) as img:
        rgb = img.convert("RGB")
        larghezza, altezza = rgb.size
        dati = rgb.load()
        conta, somma = 0, 0
        for y in range(0, altezza, 2):
            for x in range(0, larghezza, 2):
                r, g, b = dati[x, y]
                if (r + g + b) > 380:
                    conta += 1
                    somma += y
    return conta, int(somma / conta) if conta else -1


def rosso_y(percorso: Path, scala: float = 1.0) -> tuple[int, int]:
    """(pixel rossi, y medio) — il rosso non esiste nei materiali di prova."""
    with Image.open(percorso) as img:
        rgb = img.convert("RGB")
        larghezza, altezza = rgb.size
        dati = rgb.load()
        conta, somma = 0, 0
        for y in range(0, altezza, 2):
            for x in range(0, larghezza, 2):
                r, g, b = dati[x, y]
                if r > 150 and g < 90 and b < 90:
                    conta += 1
                    somma += y
    return conta, int(somma / conta) if conta else -1


def fotogramma(video: Path, istante: float, uscita: Path) -> Path:
    ff = find_ffmpeg()
    subprocess.run(
        [ff, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{istante:.3f}",
         "-i", str(video), "-frames:v", "1", str(uscita)],
        check=True, capture_output=True, timeout=120,
    )
    return uscita


def silenzio(percorso: Path, durata: float) -> Path:
    ff = find_ffmpeg()
    subprocess.run(
        [ff, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
         "-i", f"anullsrc=r=48000:cl=stereo", "-t", f"{durata:.3f}", str(percorso)],
        check=True, capture_output=True, timeout=120,
    )
    return percorso


def main() -> int:
    if not find_ffmpeg():
        print("FFmpeg non disponibile: impossibile fare il confronto")
        return 2

    db = Database(BASE / "kora_data" / "kora_studio.db")
    director = KoraDirector(db=db)
    for indice, colore in enumerate([(22, 48, 74), (60, 32, 24)]):
        percorso = BASE / f"fondo_{indice}.png"
        Image.new("RGB", (LARG, ALT), colore).save(percorso)
        director.vault.ingest_file(percorso, origin="audit", authenticity_status="autentico",
                                   usage_rights="proprietario_kora", category="Mare", tags=["audit"])
    logo = RADICE / "assets" / "kora" / "logo" / "LOGO KORA.PNG"
    if logo.is_file():
        director.vault.ingest_file(logo, origin="audit", authenticity_status="autentico",
                                   usage_rights="proprietario_kora", category="Logo", tags=["logo"])
    materiali = [a["id"] for a in director.vault.list_assets() if "fondo_" in str(a.get("filename"))]
    materiale = materiali[0]

    # stile salvato nel pannello: testo in basso, rosso manuale, 90 px
    impianto = {
        "globale": {},
        "scene": {"2": {"stile": {"posizione": "bottom", "dimensione": 90,
                                  "contrasto": {"automatico": False, "colore": ROSSO}}}},
        "preset_attivo": None,
    }

    scene = [
        scena(1, 2.0, "Apertura", materiale),
        scena(2, 2.5, "PROVA ROSSO", materiale),
        scena(3, 2.0, "", materiale, outro=True),
    ]
    cursore = 0.0
    for s in scene:
        s.start_sec = round(cursore, 3)
        s.end_sec = round(cursore + s.duration_sec, 3)
        cursore = s.end_sec
    totale = cursore

    progetto = director.create_project(
        title="Audit 3.7.3", theme="audit", mode="theme", preset="cinematic_identity",
        production_mode="MANUALE", voice_id="brando", target_duration_sec=totale,
        concept=None, preferences={"senza_audio": True, "senza_voce": True, "tipografia": impianto},
        prebuilt_scenes=scene,
    )
    pid = progetto["id"]
    cartella = director.project_dir_for(pid)
    cartella.mkdir(parents=True, exist_ok=True)
    mix = silenzio(BASE / "silenzio.wav", totale + 1)

    # --- A) anteprima: dove il pannello mostra il testo ---------------------
    anteprima = typography_studio.anteprima(director, pid, {"scena": 2, "indice": 0, "secondo": 0.5})
    immagine_anteprima = BASE / "anteprima.jpg"
    import base64

    immagine_anteprima.write_bytes(base64.b64decode(anteprima["immagine"].split(",", 1)[1]))
    box_anteprima = anteprima.get("box") or {}
    print(f"anteprima · il pannello dichiara posizione «{anteprima['stile'].get('posizione')}» "
          f"(provenienza {anteprima['provenienza'].get('posizione')}) · box y={box_anteprima.get('y')}")
    px_a, y_a = rosso_y(immagine_anteprima)
    ink_a, yink_a = inchiostro(immagine_anteprima)
    print(f"anteprima · scena 2 · rossi {px_a} px · inchiostro {ink_a} px · y medio {y_a * 2} "
          f"· y inchiostro {yink_a * 2} (su 1920)")

    # --- B) MP4 con le scene consegnate al renderer ------------------------
    video_a = cartella / "audit_A.mp4"
    esito_a = director.editor.render_reel(
        project_id=pid, title="Audit A", scenes=list(scene), preset="cinematic_identity",
        project_dir=cartella, audio_mix_path=mix, output_mp4=video_a,
        include_subtitles=False, fps=25, screen_texts=True,
        tipografia=impianto, contrasto_auto=True,
    )
    istante_scena2 = scene[1].start_sec + 0.6
    frame_a = fotogramma(video_a, istante_scena2, BASE / "frame_A_scena2.png")
    px_b, y_b = rosso_y(frame_a)
    ink_b, yink_b = inchiostro(frame_a)
    print(f"MP4 A · scena 2 · rossi {px_b} px · inchiostro {ink_b} px · y medio {y_b} "
          f"· y inchiostro {yink_b} · testi disegnati {esito_a.get('screen_texts_rendered')}")

    # --- C) MP4 con un'intro dichiarata nel JSON: i numeri slittano --------
    from kora_studio.agents.production_json import _componi_timeline

    elenco, _ = _componi_timeline(
        [scena(1, 2.0, "Apertura", materiale), scena(2, 2.5, "PROVA ROSSO", materiale),
         scena(3, 2.0, "", materiale, outro=True)],
        {"tipo": "logo", "durata_secondi": 1.5}, {}, vault=director.vault, fps=25,
    )
    for s in elenco:
        s.selected_asset_id = s.selected_asset_id or materiale
    video_c = cartella / "audit_C.mp4"
    esito_c = director.editor.render_reel(
        project_id=pid, title="Audit C", scenes=elenco, preset="cinematic_identity",
        project_dir=cartella, audio_mix_path=mix, output_mp4=video_c,
        include_subtitles=False, fps=25, screen_texts=True,
        tipografia=impianto, contrasto_auto=True,
    )
    bersaglio = next(s for s in elenco if any("PROVA ROSSO" in str(t.get("testo")) for t in (s.screen_texts or [])))
    istante_c = bersaglio.start_sec + 0.6
    frame_c = fotogramma(video_c, istante_c, BASE / "frame_C_scena.png")
    px_c, y_c = rosso_y(frame_c)
    ink_c, yink_c = inchiostro(frame_c)
    print(f"MP4 C · stessa scena dopo intro · rossi {px_c} px · inchiostro {ink_c} px · y medio {y_c} "
          f"· y inchiostro {yink_c} · testi disegnati {esito_c.get('screen_texts_rendered')}")

    # --- verdetto -----------------------------------------------------------
    print()
    esito = []
    atteso_bottom = int(ALT * 0.82) - 40  # ~1534: dove dovrebbe stare «bottom»
    esito.append((
        "la geometria salvata nel pannello arriva al disegno",
        bool(box_anteprima.get("y") is not None and int(box_anteprima["y"]) < atteso_bottom - 200),
        f"il pannello dice «{anteprima['stile'].get('posizione')}» (y atteso ≈{atteso_bottom}) "
        f"ma il box è a y={box_anteprima.get('y')} — il disegno usa la posizione del testo, non quella risolta",
    ))
    esito.append((
        "il colore manuale del pannello arriva al video",
        not (px_b > max(20, px_a // 4)),
        f"anteprima {px_a} px rossi · MP4 {px_b} px rossi "
        "(il render decide il contrasto dal reel_spec, non dallo stile salvato)",
    ))
    esito.append((
        "l'intro dichiarata nel JSON non cambia l'identità delle scene",
        bersaglio.scene_number != 2,
        f"la scena del testo salvato era la 2, nel render è la {bersaglio.scene_number}: "
        f"gli stili sono indicizzati per numero, quindi non la trovano più",
    ))

    for titolo, difetto, dettaglio in esito:
        stato = "DIFETTO CONFERMATO" if difetto else "CORRETTO"
        print(f"[{stato}] {titolo}\n    {dettaglio}")

    riepilogo = {
        "ambiente": str(BASE),
        "anteprima": {"rossi": px_a, "y": y_a * 2, "y_inchiostro": yink_a * 2,
                      "posizione_dichiarata": anteprima["stile"].get("posizione"),
                      "box_y": box_anteprima.get("y")},
        "mp4_a": {"file": str(video_a), "rossi": px_b, "y": y_b, "y_inchiostro": yink_b,
                  "testi": esito_a.get("screen_texts_rendered")},
        "mp4_c": {"file": str(video_c), "rossi": px_c, "y": y_c, "y_inchiostro": yink_c,
                  "testi": esito_c.get("screen_texts_rendered"),
                  "scena_usata": bersaglio.scene_number, "istanza": istante_c},
    }
    (BASE / "riepilogo.json").write_text(json.dumps(riepilogo, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nfotogrammi e video in {BASE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
