"""3.7.5 — il compositore unico: dal piano ai filtri di FFmpeg.

Anteprima e MP4 non hanno più due modi di disegnare i testi. Entrambi chiedono a
questo modulo la stessa lista di segmenti (PNG + tempi + animazione) costruita
dal Piano Effettivo di Composizione, e la montano con la stessa funzione di
filtri. Le uniche differenze ammesse sono la risoluzione e la qualità tecnica.
"""

from __future__ import annotations

import hashlib
import types
from pathlib import Path
from typing import Any, Optional

from kora_studio.agents import text_overlay


def _automatico(stile: dict[str, Any]) -> bool:
    contrasto = stile.get("contrasto") if isinstance(stile.get("contrasto"), dict) else {}
    if "automatico" in contrasto and contrasto.get("automatico") is not None:
        return bool(contrasto.get("automatico"))
    return bool((stile.get("contrasto") or {}).get("automatico", True))


def _shim_scena(scena_piano: dict[str, Any], testo: Optional[dict[str, Any]] = None) -> Any:
    return types.SimpleNamespace(
        scene_number=int(scena_piano.get("numero") or 0),
        scene_uid=scena_piano.get("uid"),
        start_sec=float(scena_piano.get("inizio") or 0.0),
        end_sec=float(scena_piano.get("fine") or 0.0),
        duration_sec=float(scena_piano.get("durata") or 0.0),
        is_outro=bool(scena_piano.get("is_outro")),
        subtitle_text=str((scena_piano.get("sottotitoli") or {}).get("testo") or ""),
        caption_style=(scena_piano.get("sottotitoli") or {}).get("stile"),
        caption_overrides=dict((scena_piano.get("sottotitoli") or {}).get("caption_overrides") or {}),
        screen_texts=[testo] if testo else [],
        trim_in_sec=scena_piano.get("trim_in_sec") or 0.0,
        selected_asset_id=scena_piano.get("selected_asset_id"),
    )


def _chiave_scena_piano(scena_piano: dict[str, Any]) -> str:
    from kora_studio.agents import typography

    return typography.chiave_scena(
        int(scena_piano.get("numero") or 0), scena_piano.get("uid") or None
    )


def segmenti_scena(
    piano: dict[str, Any],
    scena_piano: dict[str, Any],
    *,
    out_dir: Path,
    larghezza: int,
    altezza: int,
    fps: int = 25,
    sorgenti: Optional[dict[int, Any]] = None,
) -> list[dict[str, Any]]:
    """I segmenti di una scena: prima i sottotitoli, poi i testi (ordine di sovrapposizione)."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    numero = int(scena_piano.get("numero") or 0)
    segmenti: list[dict[str, Any]] = []

    # --- canale sottotitoli (motore dedicato) ------------------------------- #
    canale = scena_piano.get("sottotitoli") or {}
    if canale.get("attivo"):
        from kora_studio.agents.hyperframes_captions import build_caption_segments_for_scene

        shim = _shim_scena(scena_piano)
        segs = build_caption_segments_for_scene(
            scene=shim,
            caption_style=str(canale.get("stile") or "serif_ivory"),
            sub_dir=out_dir / "sottotitoli",
            width=larghezza,
            height=altezza,
            overrides=canale.get("caption_overrides") or None,
        )
        for indice, seg in enumerate(segs):
            segmenti.append(
                {
                    **seg,
                    "scene_number": numero,
                    "ruolo": "sottotitolo",
                    "elemento_id": f"cap:{scena_piano.get('uid') or numero}:{indice}",
                    "motore": "hyperframes_captions",
                    "animazione_ingresso": seg.get("animazione_ingresso") or "fade_in",
                    "animazione_uscita": seg.get("animazione_uscita") or "fade_out",
                    "durata_animazione": float(seg.get("durata_animazione") or 0.45),
                    "durata_sec": max(0.1, float(seg.get("end_sec", 0)) - float(seg.get("start_sec", 0))),
                    "testo": canale.get("testo"),
                }
            )

    # --- elementi tipografici ---------------------------------------------- #
    for elemento in scena_piano.get("elementi") or []:
        if not elemento.get("disegnabile"):
            continue
        shim = _shim_scena(
            scena_piano,
            {
                "testo": elemento.get("testo"),
                "inizio": elemento.get("inizio"),
                "fine": elemento.get("fine"),
                "ruolo": elemento.get("ruolo"),
            },
        )
        chiave = _chiave_scena_piano(scena_piano)
        impianto = {
            "globale": {},
            "scene": {chiave: {"testi": {"0": dict(elemento.get("stile") or {})}}},
        }
        segs = text_overlay.segmenti_testo(
            [shim],
            out_dir / "elementi",
            larghezza=larghezza,
            altezza=altezza,
            fps=fps,
            sorgenti=sorgenti or {},
            contrasto_auto=_automatico(elemento.get("stile") or {}),
            rapporto_minimo=float(
                ((elemento.get("stile") or {}).get("contrasto") or {}).get("rapporto_minimo") or 4.5
            ),
            tipografia=impianto,
        )
        for seg in segs:
            segmenti.append(
                {
                    **seg,
                    "ruolo": elemento.get("ruolo"),
                    "elemento_id": elemento.get("id"),
                    "motore": "tipografia",
                    "motore_dichiarato": "tipografia",
                }
            )
    return segmenti


def segmenti_piano(
    piano: dict[str, Any],
    *,
    out_dir: Path,
    larghezza: int,
    altezza: int,
    fps: int = 25,
    sorgenti: Optional[dict[int, Any]] = None,
) -> dict[int, list[dict[str, Any]]]:
    """Tutti i segmenti del piano, per numero di scena."""
    risultato: dict[int, list[dict[str, Any]]] = {}
    for scena_piano in (piano or {}).get("scene") or []:
        numero = int(scena_piano.get("numero") or 0)
        risultato[numero] = segmenti_scena(
            piano,
            scena_piano,
            out_dir=Path(out_dir) / f"s{numero:02d}",
            larghezza=larghezza,
            altezza=altezza,
            fps=fps,
            sorgenti=sorgenti,
        )
    return risultato


def aggiungi_overlay(
    filter_parts: list[str],
    inputs: list[str],
    cur: str,
    next_idx: int,
    segmenti: list[dict[str, Any]],
    *,
    etichetta: str,
) -> tuple[str, int]:
    """Aggiunge al grafo FFmpeg i segmenti, con la dissolvenza dichiarata.

    È l'unico punto in cui un testo diventa un filtro: anteprima e MP4 passano
    di qui, quindi non possono divergere.
    """
    for indice, segmento in enumerate(segmenti):
        inputs.extend(
            [
                "-framerate",
                "25",
                "-loop",
                "1",
                "-t",
                f"{max(0.2, float(segmento['durata_sec'])):.4f}",
                "-i",
                str(segmento["png"]),
            ]
        )
        filtri = text_overlay.filtri_overlay(segmento, next_idx, indice)
        filter_parts.append(filtri["sorgente"])
        uscita = f"[{etichetta}{indice}]"
        filter_parts.append(
            f"{cur}{filtri['etichetta']}overlay=x=0:y={filtri['y']}:"
            f"eof_action=pass:repeatlast=0{uscita}"
        )
        cur = uscita
        next_idx += 1
    return cur, next_idx


def piano_hash(segmenti: list[dict[str, Any]]) -> str:
    """Impronta dei segmenti disegnati: serve al manifest e alle verifiche."""
    import json

    return hashlib.sha256(
        json.dumps(
            [
                {
                    "scena": s.get("scene_number"),
                    "id": s.get("elemento_id"),
                    "ruolo": s.get("ruolo"),
                    "start": round(float(s.get("start_sec") or 0), 3),
                    "end": round(float(s.get("end_sec") or 0), 3),
                    "testo": s.get("testo"),
                }
                for s in segmenti
            ],
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()[:16]
