#!/usr/bin/env python3
"""3.7.5 — la dissolvenza finale si misura sul grafo FFmpeg, non a parole.

La 3.7.4.3-bis aveva misurato che una dissolvenza dichiarata `0` tornava `0,5`:
`render_state.opzioni_outro` usava `or 0.5`, e lo zero — che è una scelta — non
sopravviveva. Qui si producono due grafi reali per lo stesso progetto:

* `dissolvenza_finale_sec = 0`  → nessun `fade=t=out`;
* `dissolvenza_finale_sec = 0.5` → un `fade=t=out` **dopo** l'ultimo overlay.

    KORA_DATA_DIR=… python tools/audit_375/misura_dissolvenza_375.py \
        --progetto prj_… --out evidenze/misure_dissolvenza_375.json

Nessuna chiamata di rete: i clip sono già in cache, si cattura il comando.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]


def cattura(progetto: str, secondi: float, dissolvenza: float) -> dict:
    if str(RADICE) not in sys.path:
        sys.path.insert(0, str(RADICE))
    from kora_studio.agents import cinematic_editor, piano_composizione
    from kora_studio.agents.director import KoraDirector
    from kora_studio.db.database import Database

    catturati: list[list[str]] = []

    def finto_run_ffmpeg(comando, *argomenti, **opzioni):
        catturati.append([str(c) for c in comando])
        return None

    originale = cinematic_editor.run_ffmpeg
    cinematic_editor.run_ffmpeg = finto_run_ffmpeg
    try:
        director = KoraDirector(db=Database())
        proj = director.get_project(progetto)
        scene = director._project_scenes(progetto)[1]
        prefs = dict(proj.get("preferences") or {})
        prefs["outro_testi"] = {
            **(prefs.get("outro_testi") or {}),
            "dissolvenza_finale_sec": dissolvenza,
            "payoff": "",
            "footer": "",
        }
        proj = {**proj, "preferences": prefs}
        argomenti = director.argomenti_testi(proj, scene)
        director.preview_renderer.render(
            project_id=progetto,
            title=proj.get("title") or "",
            scenes=scene,
            preset=proj.get("preset") or "cinematic_identity",
            project_dir=Path(os.environ["KORA_DATA_DIR"]) / "projects" / progetto,
            force=True,
            **argomenti,
        )
    finally:
        cinematic_editor.run_ffmpeg = originale

    comando = catturati[-1] if catturati else []
    grafo = ""
    if "-filter_complex" in comando:
        grafo = comando[comando.index("-filter_complex") + 1]
    fade = re.findall(r"fade=t=out:st=([0-9.]+):d=([0-9.]+)", grafo)
    overlay = [i for i, parte in enumerate(grafo.split(";")) if "overlay=" in parte]
    posizioni = {parte.split(";")[0]: None for parte in []}
    indici = {}
    for indice, parte in enumerate(grafo.split(";")):
        if "overlay=" in parte:
            indici[indice] = parte[:40]
    return {
        "dissolvenza_richiesta": dissolvenza,
        "comando_catturato": bool(comando),
        "fade": [{"st": float(st), "d": float(d)} for st, d in fade],
        "overlay_nel_grafo": len(overlay),
        "indice_primo_overlay": min(overlay) if overlay else None,
        "indice_fade": (
            next(
                (i for i, parte in enumerate(grafo.split(";")) if "fade=t=out" in parte),
                None,
            )
        ),
        "grafo": grafo,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Misura della dissolvenza finale (3.7.5)")
    parser.add_argument("--progetto", required=True)
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    zero = cattura(args.progetto, 0.0, 0.0)
    mezzo = cattura(args.progetto, 0.0, 0.5)
    esito = {
        "progetto": args.progetto,
        "con_zero": {k: v for k, v in zero.items() if k != "grafo"},
        "con_mezzo": {k: v for k, v in mezzo.items() if k != "grafo"},
        "zero_resta_zero": zero["fade"] == [],
        "mezzo_applicato": len(mezzo["fade"]) == 1 and abs(mezzo["fade"][0]["d"] - 0.5) < 1e-6,
        "fade_dopo_i_testi": (
            mezzo["indice_fade"] is not None
            and mezzo["indice_primo_overlay"] is not None
            and mezzo["indice_fade"] > mezzo["indice_primo_overlay"]
        ),
    }
    testo = json.dumps(esito, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(testo, encoding="utf-8")
    print(testo)
    return 0 if (esito["zero_resta_zero"] and esito["mezzo_applicato"] and esito["fade_dopo_i_testi"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
