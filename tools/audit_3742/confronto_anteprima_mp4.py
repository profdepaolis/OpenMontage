"""3.7.4.2 — anteprima e MP4 devono mostrare la stessa cosa.

Il pannello promette quello che il montaggio fa: qui si prende lo **stesso**
testo, con lo **stesso** stile manuale, si guarda l'anteprima dell'API e si
guarda il fotogramma di un MP4 costruito con il livello di testo che il
montaggio produce (`text_overlay.segmenti_testo`, la funzione del render), unito
al fondo con FFmpeg esattamente come fa il render.

Si misurano i pixel, non le intenzioni: nessun velo scuro dietro al testo,
lo stesso colore dichiarato, la stessa decisione.

Uso:

    .venv/bin/python tools/audit_3742/confronto_anteprima_mp4.py [cartella]
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RADICE))

USCITA = Path(sys.argv[1]) if len(sys.argv) > 1 else RADICE / "consegna_3.7.4.2" / "evidenze"
BASE = Path(tempfile.mkdtemp(prefix="kora_3742_confronto_"))
os.environ["KORA_DATA_DIR"] = str(BASE / "kora_data")
(BASE / "kora_data").mkdir(parents=True, exist_ok=True)

import base64  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

FIXTURE = RADICE / "tools" / "audit_3723" / "teaser01_originale.json"
COLORE_MANUALE = "#FFC400"


def _ffmpeg() -> str:
    from kora_studio.media_tools import find_ffmpeg

    eseguibile = find_ffmpeg()
    if not eseguibile:
        raise SystemExit("ffmpeg non disponibile: confronto impossibile su questa macchina")
    return eseguibile


def _progetto(client: TestClient) -> tuple[str, Any, Path]:
    from kora_studio import reel_spec
    from kora_studio.agents.director import KoraDirector
    from kora_studio.db.database import Database

    normalizzato = reel_spec.normalizza(json.loads(FIXTURE.read_text(encoding="utf-8")))
    director = KoraDirector(db=Database(BASE / "kora_data" / "kora_studio.db"))
    pid = director.create_project(
        title="Teaser 01 · Il vento",
        theme=normalizzato["progetto"]["tema"],
        mode="theme",
        preset=normalizzato["progetto"]["preset"],
        production_mode=normalizzato["progetto"]["produzione"],
        voice_id=normalizzato["progetto"]["voce"],
        target_duration_sec=normalizzato["progetto"]["durata_secondi"],
        concept=None,
        preferences={
            "origine": "confronto_anteprima_mp4_3.7.4.2",
            "senza_voce": True,
            "senza_audio": True,
            "reel_spec": {"testi_contrasto": normalizzato.get("testi_contrasto") or {}},
        },
        prebuilt_scenes=reel_spec.costruisci_scene(normalizzato),
    )["id"]

    chiaro = BASE / "kora_data" / "fondo_chiaro.png"
    Image.new("RGB", (1080, 1920), (238, 232, 220)).save(chiaro)
    asset = director.vault.ingest_file(
        chiaro, origin="collaudo", category="Collaudo", tags=["collaudo"]
    )
    _proj, scene = director._project_scenes(pid)
    for scena in scene:
        if int(scena.scene_number) == 3:
            scena.selected_asset_id = str(asset["id"])
    director._persist_scenes(pid, scene, "confronto 3.7.4.2")
    return pid, director, chiaro


def _misure(percorso: Path, box: dict, scala: float) -> dict:
    """Quello che si vede: colore del testo e presenza di un velo scuro."""
    with Image.open(percorso) as immagine:
        rgb = immagine.convert("RGB")
        larghezza, altezza = rgb.size
        x0 = int(box["x"] * scala)
        x1 = min(larghezza - 1, int((box["x"] + box["larghezza"]) * scala))
        y0 = int(box["y"] * scala)
        y1 = min(altezza - 1, int((box["y"] + box["altezza"]) * scala))
        dentro = rgb.crop((max(0, x0), max(0, y0), max(1, x1), max(1, y1)))
        pixel = list(dentro.getdata())
        # una fascia appena sotto il blocco: lì ci sarebbe il velo, non le lettere
        fascia_y = min(altezza - 1, y1 + max(2, int(20 * scala)))
        fascia = [rgb.getpixel((x, fascia_y)) for x in range(0, larghezza, max(1, larghezza // 40))]
    oro = sum(1 for p in pixel if p[0] > 200 and 140 < p[1] < 225 and p[2] < 90)
    scuri = sum(1 for p in pixel if sum(p) < 200)
    fascia_scura = sum(1 for p in fascia if sum(p) < 260)
    return {
        "dimensione": [larghezza, altezza],
        "pixel_testo": len(pixel),
        "pixel_oro": oro,
        "quota_oro": round(oro / max(1, len(pixel)), 4),
        "pixel_scuri_nel_testo": scuri,
        "fascia_sotto_il_testo": fascia_y,
        "pixel_scuri_nella_fascia": fascia_scura,
        "fascia_campioni": len(fascia),
    }


def main() -> int:
    from kora_studio.agents import text_overlay, typography
    from kora_studio.api.app import create_app

    USCITA.mkdir(parents=True, exist_ok=True)
    ffmpeg = _ffmpeg()
    client = TestClient(
        create_app(db_path=BASE / "kora_data" / "kora_studio.db", auto_seed=False),
        headers={"X-Kora-Local": "1"},
    )
    pid, director, fondo = _progetto(client)

    # uno stile manuale, scelto come lo sceglierebbe una persona nel pannello
    client.put(
        f"/api/tipografia/{pid}",
        json={
            "globale": {"dimensione": 70, "posizione": "center", "x": 0, "y": 0},
            "contrasto": {
                "automatico": False,
                "colore": COLORE_MANUALE,
                "rapporto_minimo": 4.5,
                "correzioni_automatiche": False,
            },
            "motivo": "confronto anteprima/MP4",
        },
    )

    # ---------------------------------------------------------------- anteprima
    anteprima = client.post(
        f"/api/tipografia/{pid}/anteprima",
        json={"scena": 3, "indice": 0, "override_testo": {}, "secondo": 0.5},
    ).json()
    if not anteprima.get("ok"):
        raise SystemExit(f"anteprima non disponibile: {anteprima}")
    (USCITA / "anteprima_manuale.jpg").write_bytes(
        base64.b64decode(anteprima["immagine"].split(",", 1)[1])
    )
    box = anteprima["box"]

    # ------------------------------------------------------------------- MP4
    clip = BASE / "clip.mp4"
    subprocess.run(
        [
            ffmpeg, "-y", "-loglevel", "error", "-loop", "1", "-i", str(fondo),
            "-t", "3", "-vf", "scale=1080:1920", "-r", "25", "-pix_fmt", "yuv420p", str(clip),
        ],
        check=True,
    )
    prefs = director.get_project(pid).get("preferences") or {}
    _proj, scene = director._project_scenes(pid)
    cartella = BASE / "overlay"
    cartella.mkdir()
    segmenti = text_overlay.segmenti_testo(
        scene, cartella, sorgenti={3: clip}, tipografia=typography.leggi_impianto(prefs)
    )
    segmento = next((s for s in segmenti if s["scene_number"] == 3), None)
    if segmento is None:
        raise SystemExit("nessun segmento di testo per la scena 3: il montaggio non disegnerebbe nulla")

    video = USCITA / "scena3_manuale.mp4"
    subprocess.run(
        [
            ffmpeg, "-y", "-loglevel", "error", "-i", str(clip), "-i", str(segmento["png"]),
            "-filter_complex",
            "[1:v]format=rgba[t];[0:v][t]overlay=0:0:format=auto[v]",
            "-map", "[v]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast",
            "-crf", "20", str(video),
        ],
        check=True,
    )
    fotogramma = USCITA / "mp4_fotogramma.png"
    subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-ss", "1.0", "-i", str(video), "-frames:v", "1", str(fotogramma)],
        check=True,
    )

    # ------------------------------------------------------------- confronto
    m_anteprima = _misure(USCITA / "anteprima_manuale.jpg", box, 540 / 1080)
    m_mp4 = _misure(fotogramma, box, 1.0)
    decisione_anteprima = anteprima["contrasto"]
    decisione_render = segmento["contrasto"]

    confronto = {
        "versione": "3.7.4.2",
        "progetto": "Teaser 01 · Il vento",
        "colore_scelto": COLORE_MANUALE,
        "png_del_render": str(Path(segmento["png"]).name),
        "decisione_anteprima": {
            k: decisione_anteprima.get(k)
            for k in ("manuale", "correzioni_automatiche", "colore_hex", "intervento", "strategia")
        },
        "decisione_render": {
            k: decisione_render.get(k)
            for k in ("manuale", "correzioni_automatiche", "colore_hex", "intervento", "strategia")
        },
        "sfondo_attivo_anteprima": (decisione_anteprima.get("sfondo") or {}).get("attivo"),
        "sfondo_attivo_render": (decisione_render.get("sfondo") or {}).get("attivo"),
        "misure_anteprima": m_anteprima,
        "misure_mp4": m_mp4,
    }
    confronto["uguali"] = {
        "colore": confronto["decisione_anteprima"]["colore_hex"] == confronto["decisione_render"]["colore_hex"],
        "manuale": confronto["decisione_anteprima"]["manuale"] == confronto["decisione_render"]["manuale"],
        "correzioni": confronto["decisione_anteprima"]["correzioni_automatiche"]
        == confronto["decisione_render"]["correzioni_automatiche"],
        "senza_velo_in_entrambi": not confronto["sfondo_attivo_anteprima"] and not confronto["sfondo_attivo_render"],
        "oro_in_entrambi": m_anteprima["quota_oro"] > 0.02 and m_mp4["quota_oro"] > 0.02,
        "fascia_pulita_in_entrambi": m_anteprima["pixel_scuri_nella_fascia"] == 0
        and m_mp4["pixel_scuri_nella_fascia"] == 0,
    }
    # com'era prima della correzione: stesse scelte, ma il motore libero di
    # aggiungere il velo (è ciò che la 3.7.4.1 faceva **sempre**, perché il
    # `contrasto.automatico: true` copiato nei testi scavalcava il pannello)
    prima = client.post(
        f"/api/tipografia/{pid}/anteprima",
        json={
            "scena": 3,
            "indice": 0,
            "override_testo": {
                "contrasto": {
                    "automatico": False,
                    "colore": COLORE_MANUALE,
                    "correzioni_automatiche": True,
                }
            },
            "secondo": 0.5,
        },
    ).json()
    if prima.get("ok"):
        (USCITA / "prima_velo_imposto.jpg").write_bytes(
            base64.b64decode(prima["immagine"].split(",", 1)[1])
        )
        misure_prima = _misure(USCITA / "prima_velo_imposto.jpg", prima["box"], 540 / 1080)
        confronto["prima_della_correzione"] = {
            "nota": "correzioni automatiche accese: il motore aggiunge il velo (comportamento imposto dalla 3.7.4.1)",
            "sfondo_attivo": (prima["contrasto"].get("sfondo") or {}).get("attivo"),
            "intervento": prima["contrasto"].get("intervento"),
            "pixel_scuri_nella_fascia": misure_prima["pixel_scuri_nella_fascia"],
        }

    # tavola unica: anteprima, fotogramma dell'MP4, com'era prima
    try:
        from kora_studio.agents import fonts as _fonts

        font = _fonts.carica_font(30, sans=True)
        riquadri = [
            ("Anteprima del pannello", USCITA / "anteprima_manuale.jpg"),
            ("Fotogramma dell'MP4", fotogramma),
        ]
        if (USCITA / "prima_velo_imposto.jpg").is_file():
            riquadri.append(("3.7.4.1 · velo imposto", USCITA / "prima_velo_imposto.jpg"))
        larghezza_cella, altezza_cella = 360, 640
        tavola = Image.new("RGB", (larghezza_cella * len(riquadri), altezza_cella + 44), (250, 247, 241))
        from PIL import ImageDraw

        disegno = ImageDraw.Draw(tavola)
        for posizione, (titolo, percorso) in enumerate(riquadri):
            with Image.open(percorso) as immagine:
                cella = immagine.convert("RGB").resize((larghezza_cella, altezza_cella))
            tavola.paste(cella, (posizione * larghezza_cella, 44))
            disegno.text((posizione * larghezza_cella + 12, 12), titolo, fill=(29, 27, 24), font=font)
        tavola.save(USCITA / "confronto_visuale.png")
        confronto["tavola"] = "confronto_visuale.png"
    except Exception as errore:  # la tavola è un di più: se manca, il confronto resta
        confronto["tavola"] = f"non prodotta: {errore}"

    confronto["ok"] = all(confronto["uguali"].values())
    (USCITA / "confronto_anteprima_mp4.json").write_text(
        json.dumps(confronto, ensure_ascii=False, indent=1), encoding="utf-8"
    )

    print(json.dumps(confronto, ensure_ascii=False, indent=1))
    print()
    print("anteprima:", "OK" if confronto["ok"] else "NO", "·", USCITA)
    return 0 if confronto["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
