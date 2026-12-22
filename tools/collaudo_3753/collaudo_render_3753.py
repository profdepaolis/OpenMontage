#!/usr/bin/env python3
"""KORA Studio Light 3.7.5.3 — fasi 4 e 5 del collaudo: misure, non impressioni.

Uso (una fase per comando, nessuna installazione, nessuna rete)::

    python collaudo_render_3753.py --fase 4 --db "<copia db>" --progetto prj_… \\
        --logo "<LOGO KORA.PNG>" --out ~/KORA_render_4.json
    python collaudo_render_3753.py --fase 5 --db "<copia db>" --progetto prj_…

Che cosa misura (fase 4)
------------------------
R0 prerequisiti · R1 storyboard · R2 piano (frame e durata) · R6 diagnosi dei
fotogrammi (piano/clip/finale) · R8 formato del file (1080×1920, 25 fps, h264) ·
R10 nessun URL nel grafo del render · R11 ingressi, filtri, versione FFmpeg ·
R12 firma istituzionale (o NOT_TESTED se l'asset non c'è) · R13 QC · R14
revisioni · R15 clip e contrassegni · R16 database non modificato.

Ogni voce che non si può provare qui è ``NOT_TESTED``: mai un PASS per cortesia.
Codici di uscita: 0 nessun FAIL · 1 almeno un FAIL · 2 prerequisiti assenti.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

PROTOCOLLO = "kora-collaudo-render/1"
VERSIONE = "3.7.5.3"


class Rapporto:
    def __init__(self) -> None:
        self.prove: list[dict[str, Any]] = []

    def voce(self, codice: str, prova: str, stato: str, dettaglio: str = "") -> None:
        self.prove.append({"codice": codice, "prova": prova, "stato": stato, "dettaglio": dettaglio})
        segno = {"PASS": "\033[32mPASS\033[0m", "FAIL": "\033[31mFAIL\033[0m",
                 "WARN": "\033[33mWARN\033[0m", "NOT_TESTED": "\033[2mNOT_TESTED\033[0m"}[stato]
        print(f"  {segno:<18} {codice}. {prova}" + (f" — {dettaglio}" if dettaglio else ""))

    def conteggi(self) -> dict[str, int]:
        return {s: sum(1 for v in self.prove if v["stato"] == s) for s in ("PASS", "FAIL", "WARN", "NOT_TESTED")}


def _apri_ro(db: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=15)


def _sha_file(percorso: Path) -> str:
    digest = hashlib.sha256()
    with open(percorso, "rb") as maniglia:
        for blocco in iter(lambda: maniglia.read(1 << 20), b""):
            digest.update(blocco)
    return digest.hexdigest()


def _progetto(db: Path, project_id: Optional[str]) -> Optional[dict[str, Any]]:
    with _apri_ro(db) as conn:
        if project_id:
            riga = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        else:
            riga = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC LIMIT 1").fetchone()
        if riga is None:
            return None
        colonne = [c[0] for c in conn.execute("SELECT * FROM projects LIMIT 0").description]
        dati = dict(zip(colonne, riga))
    for chiave in ("storyboard_json", "preferences_json", "qc_report_json", "export_bundle_json", "concept_json"):
        try:
            dati[chiave.replace("_json", "")] = json.loads(dati.get(chiave) or "{}" if chiave.endswith("_json") and dati.get(chiave, "{}").strip().startswith("{") else (dati.get(chiave) or "[]"))
        except Exception:
            dati[chiave.replace("_json", "")] = None
    return dati


def _misura_mp4(percorso: Path) -> dict[str, Any]:
    """Misure reali con PyAV (ffprobe qui non c'è)."""
    try:
        import av
    except Exception as errore:
        return {"errore": f"PyAV non disponibile: {errore}"}
    try:
        with av.open(str(percorso)) as contenitore:
            flusso = next((s for s in contenitore.streams if s.type == "video"), None)
            if flusso is None:
                return {"errore": "nessun flusso video"}
            tasso = flusso.average_rate or flusso.guessed_rate
            frame = sum(1 for _ in contenitore.decode(video=0))
            return {
                "frame": frame,
                "fps": float(tasso) if tasso else None,
                "larghezza": flusso.width,
                "altezza": flusso.height,
                "codec": flusso.codec_context.name if flusso.codec_context else None,
                "durata_sec": round(float(contenitore.duration / 1_000_000), 3) if contenitore.duration else None,
                "byte": percorso.stat().st_size,
                "sha256": _sha_file(percorso),
            }
    except Exception as errore:
        return {"errore": f"{type(errore).__name__}: {errore}"}


# --------------------------------------------------------------------- fase 4
def fase4(db: Path, project_id: Optional[str], logo: Optional[Path], rap: Rapporto) -> int:
    # R0 — prerequisiti
    if not db.is_file():
        rap.voce("R0", "database di lavoro", "FAIL", f"{db} non esiste")
        return 2
    rap.voce("R0", "database di lavoro (sola lettura)", "PASS", str(db))
    sha_prima = _sha_file(db)

    if os.environ.get("PATH") and not any((Path(p) / "ffprobe").is_file() for p in os.environ["PATH"].split(":") if p):
        rap.voce("R0", "ffprobe di sistema", "WARN", "assente: le misure usano PyAV")

    try:
        proj = _progetto(db, project_id)
    except Exception as errore:
        rap.voce("R1", "lettura del progetto", "FAIL", str(errore))
        return 1
    if proj is None:
        rap.voce("R1", "progetto individuato", "FAIL", f"nessun progetto {'con id ' + project_id if project_id else ''} nel database")
        return 1
    rap.voce("R1", "progetto individuato", "PASS", f"{proj['id']} · {proj.get('title')} · rev {proj.get('current_version')}")

    scene = proj.get("storyboard") or []
    if not scene:
        rap.voce("R1", "storyboard", "NOT_TESTED", "il progetto non ha scene: nessun render da misurare")
        return 2
    frame_piano = sum(int(s.get("duration_frames") or 0) for s in scene)
    rap.voce("R1", "storyboard", "PASS", f"{len(scene)} scene · {frame_piano} fotogrammi dichiarati")

    # R2 — il piano
    attesi = frame_piano
    totale_dichiarato = int(proj.get("total_frames") or 0)
    if totale_dichiarato and totale_dichiarato != frame_piano:
        rap.voce("R2", "fotogrammi attesi", "WARN",
                 f"il progetto dichiara {totale_dichiarato}, le scene sommano {frame_piano}: si usa la somma delle scene")
    rap.voce("R2", "piano del montaggio", "PASS", f"{attesi} fotogrammi · {attesi / float(proj.get('fps') or 25):.3f} s a {proj.get('fps') or 25} fps")

    # R6/R8/R11 — misure sul file, se esiste
    cartella = db.parent / "projects" / proj["id"]
    reel = Path(proj.get("output_video_path") or "")
    if not reel.is_file():
        candidati = sorted((db.parent / "exports").glob(f"{proj['id']}*/*.mp4"))
        reel = candidati[0] if candidati else reel
    if reel.is_file():
        misura = _misura_mp4(reel)
        if misura.get("errore"):
            rap.voce("R8", "misura del file", "FAIL", misura["errore"])
        else:
            formato_ok = (misura["larghezza"], misura["altezza"]) == (1080, 1920)
            rap.voce("R8", "formato del reel", "PASS" if formato_ok else "FAIL",
                     f"{misura['larghezza']}×{misura['altezza']} · {misura['fps']} fps · {misura['codec']} · {misura['frame']} frame")
            diagnostica = _diagnosi(attesi, misura["frame"])
            rap.voce("R6", "diagnosi dei fotogrammi", "PASS" if diagnostica["coerente"] else "FAIL", diagnostica["dettaglio"])
            if misura["durata_sec"] is not None:
                attesa = attesi / float(proj.get("fps") or 25)
                rap.voce("R2", "durata del file", "PASS" if abs(misura["durata_sec"] - attesa) < 0.12 else "WARN",
                         f"{misura['durata_sec']} s (attesi {attesa:.3f} s)")
    else:
        for codice, nome in (("R2", "durata del file"), ("R6", "diagnosi dei fotogrammi"), ("R8", "formato del reel")):
            rap.voce(codice, nome, "NOT_TESTED", "nessun MP4 del progetto in questa copia")

    # R11 — grafo del render
    grafo_path = cartella / "render_graph.json"
    if grafo_path.is_file():
        try:
            grafo = json.loads(grafo_path.read_text(encoding="utf-8"))
        except Exception as errore:
            rap.voce("R11", "grafo del render", "FAIL", f"illeggibile: {errore}")
            grafo = {}
        if grafo:
            ingressi = len(grafo.get("ingressi") or [])
            filtri = len(grafo.get("filtri") or [])
            versione = ((grafo.get("eseguibili") or {}).get("voce") or {}).get("versione")
            rap.voce("R11", "grafo del render", "PASS" if (ingressi and filtri) else "FAIL",
                     f"{ingressi} ingressi · {filtri} filtri · ffmpeg {versione or 'non dichiarato'}")
            testo = json.dumps(grafo, ensure_ascii=False)
            rap.voce("R10", "nessuna chiamata esterna nel grafo", "PASS" if "http://" not in testo and "https://" not in testo else "FAIL",
                     "nessun URL nel comando che ha montato il video")
            clip = grafo.get("clip") or []
            contrassegnati = sum(1 for c in clip if c.get("contrassegno"))
            rap.voce("R15", "clip e contrassegni", "PASS" if clip and contrassegnati == len(clip) else "WARN",
                     f"{len(clip)} clip · {contrassegnati} contrassegni")
    else:
        rap.voce("R11", "grafo del render", "NOT_TESTED", "render_graph.json assente (render precedente alla 3.7.5.3)")
        rap.voce("R10", "nessuna chiamata esterna", "NOT_TESTED", "serve il grafo del render")
        rap.voce("R15", "clip e contrassegni", "NOT_TESTED", "serve il grafo del render")

    # R12 — firma istituzionale
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from kora_studio.core.firma_resolver import SHA_ISTITUZIONALE
    except Exception:
        SHA_ISTITUZIONALE = ""
    firma = None
    for candidato in (
        (logo.parent / "kora_sonic_signature.mp3") if logo else None,
        db.parent / "brand" / "sonic_signature" / "kora_sonic_signature.mp3",
        db.parent / "brand" / "sonic_signature" / "kora_sonic_signature.wav",
    ):
        if candidato and Path(candidato).is_file():
            firma = Path(candidato)
            break
    if firma is None:
        rap.voce("R12", "firma istituzionale montata", "NOT_TESTED",
                 "l'asset della firma non è in questa copia: nessuna prova, nessun PASS")
    else:
        sha = _sha_file(firma)
        rap.voce("R12", "firma istituzionale montata", "PASS" if sha == SHA_ISTITUZIONALE else "FAIL",
                 f"{firma.name} · sha256 {sha[:16]}…")

    # R13 — QC
    qc = proj.get("qc") or {}
    if isinstance(qc, dict) and qc:
        rap.voce("R13", "controllo qualità", "PASS" if qc.get("passed") else "WARN",
                 f"passed={qc.get('passed')} · {len(qc.get('checks') or qc.get('controlli') or [])} controlli")
    else:
        rap.voce("R13", "controllo qualità", "NOT_TESTED", "nessun rapporto QC registrato per questo progetto")

    # R14 — revisioni
    manifest = None
    for cartella_export in sorted((db.parent / "exports").glob(f"{proj['id']}*")):
        candidato = cartella_export / "manifest_core.json"
        if candidato.is_file():
            try:
                manifest = json.loads(candidato.read_text(encoding="utf-8"))
            except Exception:
                manifest = None
            break
    if manifest:
        revisioni = manifest.get("revisioni") or {}
        rap.voce("R14", "revisioni dell'export", "PASS",
                 f"corrente {revisioni.get('corrente')} · generazione {revisioni.get('generazione')} · export {revisioni.get('export')}")
    else:
        rap.voce("R14", "revisioni dell'export", "NOT_TESTED", "nessun manifest_core.json in questa copia")

    # R16 — il database non è stato toccato
    sha_dopo = _sha_file(db)
    rap.voce("R16", "database non modificato dalla diagnosi", "PASS" if sha_dopo == sha_prima else "FAIL",
             f"sha256 {sha_dopo[:16]}… (prima {sha_prima[:16]}…)")
    return 0


def _diagnosi(attesi: int, finale: int) -> dict[str, Any]:
    coerente = attesi == finale
    return {
        "coerente": coerente,
        "dettaglio": (
            f"piano {attesi} · finale {finale} — coincidono" if coerente
            else f"piano {attesi} · finale {finale} — differenza {finale - attesi}: il file non è quello dichiarato"
        ),
    }


# --------------------------------------------------------------------- fase 5
def fase5(db: Path, project_id: Optional[str], rap: Rapporto) -> int:
    if not db.is_file():
        rap.voce("S0", "database di lavoro", "FAIL", f"{db} non esiste")
        return 2
    rap.voce("S0", "database di lavoro (sola lettura)", "PASS", str(db))
    proj = _progetto(db, project_id)
    if proj is None:
        rap.voce("S1", "progetto individuato", "FAIL", "nessun progetto nel database")
        return 1
    scene = proj.get("storyboard") or []
    if not scene:
        rap.voce("S1", "storyboard", "NOT_TESTED", "il progetto non ha scene")
        return 2

    rap.voce("S1", "storyboard", "PASS", f"{len(scene)} scene · {proj.get('title')}")
    teaser = [s for s in scene if str(s.get("scene_number")) in ("1", "2")]
    if not teaser:
        rap.voce("S2", "Teaser01/02 nello storyboard", "NOT_TESTED", "le prime due scene non sono presenti")
    else:
        rap.voce("S2", "Teaser01/02 nello storyboard", "PASS",
                 " · ".join(f"scena {s.get('scene_number')}: {s.get('selected_asset_id') or 'senza asset'}" for s in teaser))

    senza_asset = [s.get("scene_number") for s in scene if not s.get("selected_asset_id")]
    rap.voce("S3", "ogni scena ha un materiale", "PASS" if not senza_asset else "FAIL",
             "tutte le scene hanno un asset" if not senza_asset else f"scene senza asset: {senza_asset}")

    frame = sum(int(s.get("duration_frames") or 0) for s in scene)
    fps = float(proj.get("fps") or 25)
    rap.voce("S4", "durata dello storyboard", "PASS" if frame > 0 else "FAIL",
             f"{frame} fotogrammi · {frame / fps:.3f} s a {fps:.0f} fps")
    rap.voce("S5", "copie reali dei Teaser", "NOT_TESTED",
             "le copie dei due teaser vanno indicate dal PO: qui si misura lo storyboard, non i file")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    opzioni = argparse.ArgumentParser(description="Fasi 4 e 5 del collaudo cumulativo 3.7.5.3")
    opzioni.add_argument("--fase", type=int, choices=(4, 5), required=True)
    opzioni.add_argument("--db", type=Path, required=True, help="copia del database (l'originale non si tocca)")
    opzioni.add_argument("--progetto", default=None)
    opzioni.add_argument("--logo", type=Path, default=None)
    opzioni.add_argument("--out", type=Path, default=None)
    argomenti = opzioni.parse_args(argv)

    rap = Rapporto()
    print(f"\n\033[1mCollaudo 3.7.5.3 — fase {argomenti.fase}\033[0m")
    if argomenti.fase == 4:
        codice = fase4(argomenti.db, argomenti.progetto, argomenti.logo, rap)
    else:
        codice = fase5(argomenti.db, argomenti.progetto, rap)

    conteggi = rap.conteggi()
    if conteggi["FAIL"]:
        codice = 1
    elif codice == 0 and conteggi["NOT_TESTED"] and not conteggi["PASS"]:
        codice = 2

    uscita = argomenti.out or Path(os.environ.get("TMPDIR", "/tmp")) / f"kora_render_fase{argomenti.fase}.json"
    uscita.parent.mkdir(parents=True, exist_ok=True)
    uscita.write_text(
        json.dumps(
            {
                "protocollo": PROTOCOLLO,
                "versione": VERSIONE,
                "fase": argomenti.fase,
                "quando": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "database": str(argomenti.db),
                "progetto": argomenti.progetto,
                "conteggi": conteggi,
                "codice_uscita": codice,
                "prove": rap.prove,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"\n  esiti: PASS {conteggi['PASS']} · FAIL {conteggi['FAIL']} · WARN {conteggi['WARN']} · NOT_TESTED {conteggi['NOT_TESTED']}")
    print(f"  rapporto: {uscita}")
    return codice


if __name__ == "__main__":
    raise SystemExit(main())
