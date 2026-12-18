#!/usr/bin/env python3
"""Collaudo 3.7.4.3 — l'intera pipeline dagli endpoint che usa l'interfaccia.

Il mandato chiede una verifica «attraverso gli stessi endpoint usati
dall'interfaccia reale»: questo script non chiama `director.*` per produrre, ma
apre l'applicazione FastAPI in processo e bussa alle stesse rotte che bussa il
pannello (`/api/reel/importa`, `/api/tipografia/{id}`, `/api/projects/{id}/preview`,
`/produce`, `/render-state`, `/revisioni`). Tutto avviene in una cartella
temporanea: nessun file del progetto reale viene toccato e nessuna chiamata a
pagamento viene fatta.

La ricostruzione parte dall'estratto fedele del progetto reale
`prj_5a32d5e07a` (revisione 61): sette scene, i quattro testi veri, gli override
tipografici 70/68/80/50 px, la firma sonora chiesta con la narrazione spenta.

Uso:
    python tools/audit_3743/collaudo_3743.py [--json <percorso>] [--tieni]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
FIXTURE = RADICE / "tests" / "kora_studio" / "fixtures" / "prj_5a32d5e07a_estratto.json"

#: la firma ufficiale: se l'asset non è questo, il collaudo lo dichiara
SHA_FIRMA_UFFICIALE = "d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2"


def _reel(estratto: dict) -> dict:
    """Il Reel ricostruito: stesse scene, stessi testi, stessa firma, stessa voce spenta."""
    progetto = estratto["project"]
    scene = []
    for scena in progetto["storyboard"]:
        testi = [
            {
                "testo": t["testo"],
                "inizio": float(t.get("inizio") or 0.0),
                "fine": float(t.get("fine") or scena["duration_sec"]),
            }
            for t in (scena.get("screen_texts") or [])
        ]
        voce = {
            "numero": scena["scene_number"],
            "durata_secondi": float(scena["duration_sec"]),
            "materiale": f"scena_{scena['scene_number']}.jpg",
            "inquadratura": "outro_logo" if scena.get("is_outro") else "campo_ampio",
            "movimento": "slow_push_in",
        }
        if testi:
            voce["testi_schermo"] = testi
        scene.append(voce)
    prefs = progetto["preferences"]
    firma = (prefs.get("reel_spec") or {}).get("firma_vocale") or {}
    return {
        "formato": "kora-reel/2",
        "progetto": {
            "titolo": "Collaudo 3.7.4.3 — Il vento",
            "tema": "Il vento anticipa una nuova esperienza KORA.",
            "preset": progetto.get("preset") or "KORA Cinematic Identity",
            # la voce è dichiarata come nel progetto reale, ma nessuna scena ha testo
            # parlato: `voiceover_abilitato` resta falso e la narrazione non parte
            "voce": "brando",
            "modalita": "GUIDATA",
            "durata_secondi": float(sum(s["duration_sec"] for s in progetto["storyboard"])),
            "obiettivo": (prefs.get("reel_spec") or {}).get("obiettivo")
            or "Verificare la pipeline di produzione.",
        },
        "audio": {
            "firma_vocale": firma,
            "musica": (prefs.get("reel_spec") or {}).get("musica") or {"volume": 0.17},
        },
        "scene": scene,
    }


def _overrides(estratto: dict) -> dict:
    """Gli override di scena del progetto reale, così come li ha salvati il pannello."""
    impianto = (estratto["project"]["preferences"].get("tipografia") or {})
    scene = impianto.get("scene") or {}
    return {chiave: {"stile": voce.get("stile") or {}} for chiave, voce in scene.items() if voce}


def _firma_finta(data_dir: Path) -> Path:
    """Un asset `approvato` locale: serve a provare il montaggio, non a sostituire la firma.

    Il file è un tono di 2,586 s generato da FFmpeg: nessuna sintesi vocale, nessuna
    chiamata a Cartesia. Il suo SHA-256 non è quello ufficiale, e la scheda di render
    deve dirlo (`integrita: false`): il collaudo verifica che il motore **non** spacci
    un file qualsiasi per la firma approvata.
    """
    from kora_studio.agents import sonic_signature
    from kora_studio.media_tools import run_ffmpeg

    cartella = sonic_signature.cartella()
    cartella.mkdir(parents=True, exist_ok=True)
    asset = cartella / "kora_sonic_signature.mp3"
    run_ffmpeg(
        [
            "-f", "lavfi", "-i", "sine=frequency=523:duration=2.586",
            "-ac", "2", "-ar", "48000", "-q:a", "4", "-y", str(asset),
        ],
        timeout=120,
    )
    sonic_signature.scrivi_meta(
        {
            "file": str(asset),
            "approvato": True,
            "durata_sec": 2.586,
            "impronta": "e55e558908a6f07250d065ee52a24dba",
            "voice_id": sonic_signature.VOICE_ID_APPROVATO,
            "modello": sonic_signature.MODELLO_APPROVATO,
            "testo": sonic_signature.TESTO_FIRMA,
            "nota": "asset di collaudo generato localmente: non è la firma ufficiale",
        }
    )
    return asset


def collaudo(tienilo: bool = False) -> dict:
    base = Path(tempfile.mkdtemp(prefix="collaudo3743_"))
    os.environ["KORA_DATA_DIR"] = str(base / "kora_data")
    os.environ["KORA_MASTER_KEY_PATH"] = str(base / ".kora_master.key")
    os.environ.setdefault("KORA_LOCAL_TRUST", "1")
    if str(RADICE) not in sys.path:
        sys.path.insert(0, str(RADICE))

    from fastapi.testclient import TestClient

    from kora_studio import __version__
    from kora_studio.api.app import create_app
    from kora_studio.config import DATA_DIR

    estratto = json.loads(FIXTURE.read_text(encoding="utf-8"))
    passi: list[dict] = []
    iniziato = datetime.now(timezone.utc)

    def passo(nome: str, esito: bool, dettaglio=None) -> None:
        passi.append({"passo": nome, "ok": bool(esito), "dettaglio": dettaglio})

    app = create_app(db_path=DATA_DIR / "kora_studio.db", auto_seed=False)
    client = TestClient(app, headers={"X-Kora-Local": "1"})

    # ---- materiali: immagini vere, una per scena -----------------------------
    materiali = base / "materiali"
    materiali.mkdir(parents=True)
    from PIL import Image

    for scena in estratto["project"]["storyboard"]:
        Image.new("RGB", (2160, 3840), (28 + 6 * scena["scene_number"], 74, 102)).save(
            materiali / f"scena_{scena['scene_number']}.jpg", quality=92
        )
    asset_firma = _firma_finta(DATA_DIR)

    # ---- 1. import dalla porta dell'interfaccia -----------------------------
    risposta = client.post(
        "/api/reel/importa",
        json={"reel": _reel(estratto), "cartella_materiali": str(materiali)},
    )
    if risposta.status_code != 200:
        return {
            "versione_motore": __version__,
            "ok": False,
            "passi": [{"passo": "import", "ok": False, "dettaglio": risposta.text[:800]}],
        }
    importato = risposta.json()
    pid = importato["progetto"]
    passo(
        "import del Reel",
        importato["scene"] == 7 and importato["media_mancanti"] == [],
        {"progetto": pid, "scene": importato["scene"], "media_importati": importato["media_importati"]},
    )

    # ---- 2. gli override del Typography Studio ------------------------------
    stato = client.get(f"/api/tipografia/{pid}").json()
    chiavi = {int(s["scene_number"]): s for s in stato["scene"]}
    from kora_studio.agents.typography_studio import chiave_di_scena

    overrides: dict[str, dict] = {}
    for numero, stile in ((3, 70), (5, 68), (6, 80), (7, 50)):
        scena = chiavi[numero]
        chiave = chiave_di_scena([scena], numero, scena["scene_uid"])
        voce_stile: dict = {
            "dimensione": stile,
            "posizione": "top" if numero == 3 else "bottom",
            "colore": "#B59A62" if numero == 7 else "#F7F3EA",
        }
        if numero == 7:
            # l'oro dell'outro è dichiarato **manuale**: se il contrasto restasse
            # automatico il motore sceglierebbe da sé il colore, com'è giusto
            voce_stile["contrasto"] = {"automatico": False, "colore": "#B59A62"}
        overrides[chiave] = {"stile": voce_stile}
    salvataggio = client.put(
        f"/api/tipografia/{pid}",
        json={"scene": overrides, "motivo": "override del progetto reale (70/68/80/50)"},
    )
    letto = client.get(f"/api/tipografia/{pid}").json()
    dimensioni = {
        int(s["scene_number"]): (s["testi"][0]["stile"]["dimensione"] if s["testi"] else None)
        for s in letto["scene"]
        if s["testi"]
    }
    passo(
        "override tipografici salvati e riletti dal pannello",
        salvataggio.status_code == 200
        and dimensioni == {3: 70.0, 5: 68.0, 6: 80.0, 7: 50.0},
        {"risposta": salvataggio.status_code, "dimensioni": dimensioni},
    )

    # ---- 3. anteprima: i testi si vedono, e la cache si invalida ------------
    prima = client.post(f"/api/projects/{pid}/preview")
    if prima.status_code != 200:
        passo("anteprima", False, prima.text[:800])
        return {"versione_motore": __version__, "ok": False, "passi": passi, "progetto": pid}
    manifest = prima.json()
    misure = [
        {
            "scene_number": t["scene_number"],
            "dimensione": t["dimensione"],
            "colore": t["colore"],
            "chiave_scena": t.get("chiave_scena"),
        }
        for t in manifest.get("screen_texts") or []
    ]
    attese = {3: 35.0, 5: 34.0, 6: 40.0, 7: 25.0}
    passo(
        "anteprima: i testi editoriali sono disegnati con gli override",
        manifest.get("screen_texts_rendered") == 4
        and {m["scene_number"]: m["dimensione"] for m in misure} == attese
        and any((m["colore"] or "").upper() == "#B59A62" for m in misure),
        {"misure": misure, "attese": attese},
    )

    ripetuta = client.post(f"/api/projects/{pid}/preview").json()
    passo(
        "anteprima: senza modifiche la cache regge",
        ripetuta.get("cache_hit") is True,
        {"cache_hit": ripetuta.get("cache_hit")},
    )
    client.put(
        f"/api/tipografia/{pid}",
        json={
            "scene": {chiave_di_scena([chiavi[3]], 3, chiavi[3]["scene_uid"]): {"stile": {"dimensione": 96}}},
            "motivo": "prova di invalidazione",
        },
    )
    dopo = client.post(f"/api/projects/{pid}/preview").json()
    dopo_3 = next((t["dimensione"] for t in dopo.get("screen_texts") or [] if t["scene_number"] == 3), None)
    passo(
        "anteprima: cambiando la tipografia la cache cade e il testo cambia",
        dopo.get("cache_hit") is False and dopo_3 == 48.0,
        {"cache_hit": dopo.get("cache_hit"), "scena3": dopo_3},
    )
    # si rimette il valore del progetto prima della produzione
    client.put(
        f"/api/tipografia/{pid}",
        json={
            "scene": {chiave_di_scena([chiavi[3]], 3, chiavi[3]["scene_uid"]): {"stile": {"dimensione": 70}}},
            "motivo": "ripristino 70 px",
        },
    )

    # ---- 4. produzione completa, dall'endpoint che usa il pulsante ----------
    produzione = client.post(
        f"/api/projects/{pid}/produce",
        json={"sync": True, "force": True, "include_subtitles": True},
    )
    if produzione.status_code != 200:
        passo("produzione", False, produzione.text[:1500])
        return {"versione_motore": __version__, "ok": False, "passi": passi, "progetto": pid}
    esito = produzione.json()
    lavoro = esito.get("job") or {}
    progetto_dopo = esito.get("project") or {}
    passo(
        "produzione: la pipeline arriva in fondo",
        str(lavoro.get("state") or "").strip().lower() == "completato"
        and str(progetto_dopo.get("status") or "") == "Completato"
        and not lavoro.get("error_message"),
        {
            "state": lavoro.get("state"),
            "passi": f"{(lavoro.get('completed_steps') or []).__len__()}/{lavoro.get('total_steps')}",
            "errore": lavoro.get("error_message"),
            "progetto_status": progetto_dopo.get("status"),
            "revisione": progetto_dopo.get("current_version"),
            "ultimo_log": (lavoro.get("logs") or [{}])[-1].get("message"),
        },
    )

    stato_render = client.get(f"/api/projects/{pid}/render-state").json()
    preferenze_render = stato_render.get("preferenze") or {}
    passo(
        "render-state: stato del video, preferenze e conflitti dichiarati",
        bool(stato_render.get("impronta_video"))
        and bool(stato_render.get("revisione_video"))
        and (preferenze_render.get("voce") is False)
        and (preferenze_render.get("firma") is True),
        {
            "stato": stato_render.get("stato"),
            "aggiornato": stato_render.get("aggiornato"),
            "revisione_video": stato_render.get("revisione_video"),
            "impronta_video": stato_render.get("impronta_video"),
            "preferenze": preferenze_render,
        },
    )

    revisioni = client.get(f"/api/projects/{pid}/revisioni").json()
    passo(
        "revisioni: il pannello vede revisione, impronta e firma",
        revisioni.get("ok") is True
        and (revisioni.get("video") or {}).get("revisione_progetto") is not None
        and (revisioni.get("video") or {}).get("impronta") is not None,
        {
            "versioni": [v.get("version") for v in revisioni.get("versioni") or []][:5],
            "video": revisioni.get("video"),
        },
    )

    # ---- 5. cosa c'è nell'esportazione --------------------------------------
    from kora_studio.config import EXPORTS_DIR, PROJECTS_DIR

    export_dir = Path(EXPORTS_DIR) / pid
    scheda_path = export_dir / f"{pid}_reel_final.revisione.json"
    scheda = json.loads(scheda_path.read_text(encoding="utf-8")) if scheda_path.is_file() else {}
    finale = export_dir / f"{pid}_reel_final.mp4"
    passo(
        "esportazione: la scheda dichiara revisione, versione e impronta",
        scheda.get("revisione") is not None
        and scheda.get("versione_motore") == __version__
        and bool(scheda.get("impronta_progetto"))
        and bool(scheda.get("sha256"))
        and scheda.get("sha256") == (hashlib.sha256(finale.read_bytes()).hexdigest() if finale.is_file() else None),
        {
            k: scheda.get(k)
            for k in ("revisione", "versione_motore", "impronta_progetto", "sha256", "esportato_il", "esportato_il_utc", "sottotitoli")
        },
    )

    dettaglio = client.get(f"/api/projects/{pid}").json()
    progetto_finale = dettaglio.get("project", dettaglio)
    piano = progetto_finale.get("audio_plan") or {}
    firma_piano = (piano.get("firma") or {}) if isinstance(piano, dict) else {}
    passo(
        "audio: la firma è nel piano anche con la narrazione spenta",
        bool(firma_piano) and (piano.get("voiceover") or {}).get("abilitato") is not True,
        {"firma": {k: firma_piano.get(k) for k in ("file_path", "start_sec", "volume", "sha256", "durata_sec")}},
    )

    manifest_render = {}
    render_manifest = Path(PROJECTS_DIR) / pid / "render_manifest.json"
    if render_manifest.is_file():
        manifest_render = json.loads(render_manifest.read_text(encoding="utf-8"))
    firma_render = manifest_render.get("firma") or {}
    tipografia_render = manifest_render.get("tipografia") or {}
    testi_video = tipografia_render.get("scene_con_override")
    passo(
        "render: il manifest dichiara revisione, impronta, tipografia e firma",
        bool(manifest_render.get("revisione"))
        and bool(manifest_render.get("impronta"))
        and bool(firma_render)
        and manifest_render.get("versione") == __version__,
        {
            "revisione": manifest_render.get("revisione"),
            "impronta": manifest_render.get("impronta"),
            "versione": manifest_render.get("versione"),
            "scene_con_override": testi_video,
            "firma": firma_render,
            "audio": manifest_render.get("audio"),
        },
    )

    # lo SHA dichiarato non è quello ufficiale: la scheda deve dirlo, non nasconderlo
    passo(
        "firma: l'asset di collaudo è dichiarato non integro (non è quello ufficiale)",
        firma_render.get("integrita") is False,
        {
            "sha256_calcolato": firma_render.get("sha256"),
            "sha256_atteso": SHA_FIRMA_UFFICIALE,
            "messaggio": firma_render.get("integrita_messaggio"),
        },
    )

    # ---- 6. i pixel del video finale ---------------------------------------
    # Non basta che il manifest dichiari 50 px: l'oro dell'outro deve stare nei
    # fotogrammi del file esportato.
    oro = {"ok": False, "motivo": "video non disponibile"}
    if finale.is_file():
        import subprocess

        fotogramma = base / "outro.png"
        subprocess.run(
            [
                os.environ.get("FFMPEG_BIN", "ffmpeg"), "-ss", "20.6", "-i", str(finale),
                "-frames:v", "1", "-y", str(fotogramma),
            ],
            check=False,
            capture_output=True,
            timeout=120,
        )
        if fotogramma.is_file():
            from PIL import Image as _Image

            immagine = _Image.open(fotogramma).convert("RGB")
            pixel = immagine.load()
            larghezza, altezza = immagine.size
            trovati = 0
            for y in range(0, altezza, 2):
                for x in range(0, larghezza, 2):
                    r, g, b = pixel[x, y]
                    if abs(r - 181) <= 12 and abs(g - 154) <= 12 and abs(b - 98) <= 12:
                        trovati += 1
            oro = {
                "ok": trovati > 0,
                "pixel_oro": trovati,
                "risoluzione": [larghezza, altezza],
                "atteso_rgb": [181, 154, 98],
                "nota": "conteggio su una maglia di 1 pixel ogni 2, tolleranza ±12",
            }
    passo("video finale: l'oro dell'outro è nei pixel, non solo nel manifest", oro["ok"], oro)

    concluso = datetime.now(timezone.utc)
    rapporto = {
        "versione_motore": __version__,
        "iniziato_il": iniziato.isoformat(timespec="seconds"),
        "concluso_il": concluso.isoformat(timespec="seconds"),
        "durata_sec": round((concluso - iniziato).total_seconds(), 1),
        "progetto": pid,
        "cartella_lavoro": str(base),
        "data_dir": str(DATA_DIR),
        "firma_di_collaudo": str(asset_firma),
        "ok": all(p["ok"] for p in passi),
        "passi": passi,
        "nota": (
            "collaudo in sandbox: la verifica sul Mac dell'utente resta da fare, "
            "e la firma montata qui è un tono di prova, non l'asset approvato"
        ),
    }
    if not tienilo:
        shutil.rmtree(base, ignore_errors=True)
    return rapporto


def main() -> int:
    parser = argparse.ArgumentParser(description="Collaudo end-to-end 3.7.4.3")
    parser.add_argument("--json", default="", help="dove scrivere il rapporto")
    parser.add_argument("--tieni", action="store_true", help="non cancellare la cartella di lavoro")
    argomenti = parser.parse_args()

    rapporto = collaudo(tienilo=argomenti.tieni)
    testo = json.dumps(rapporto, ensure_ascii=False, indent=2)
    if argomenti.json:
        Path(argomenti.json).parent.mkdir(parents=True, exist_ok=True)
        Path(argomenti.json).write_text(testo, encoding="utf-8")
        print(f"rapporto scritto in {argomenti.json}")
    else:
        print(testo)
    for passo_ in rapporto.get("passi", []):
        print(("OK   " if passo_["ok"] else "NO   ") + passo_["passo"])
    return 0 if rapporto.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
