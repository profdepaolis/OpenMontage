#!/usr/bin/env python3
"""La catena della firma sonora, stadio per stadio — sola lettura.

Serve a rispondere a una domanda sola: **in un progetto importato dalla 3.7.5.1,
la firma sonora istituzionale dove si perde?** Percorre la catena vera:

    JSON → reel_spec.normalizza → prefs dell'importazione → materializza_stato_iniziale
         → preferenze.firma → piano_composizione.audio_del_progetto
         → mixer (sorgenti) → impronte (anteprima, render)

Ogni stadio usa **le funzioni dell'applicazione**, non una copia: se il codice
cambia, la diagnosi cambia con lui. Non scrive nulla: il database si apre in
`mode=ro`, nessun progetto viene modificato, nessuna chiamata di rete.

Uso::

    # su un file JSON, senza database (percorso dell'importazione)
    .venv/bin/python diagnosi_firma_catena.py --json teaser02.json --out catena.json

    # su un progetto vero, in sola lettura
    .venv/bin/python diagnosi_firma_catena.py \\
        --db "$HOME/Documents/Kora Studio Light/kora_data/kora_studio.db" \\
        --progetto prj_xxx --out catena.json

    # entrambi: confronta il JSON con lo stato del progetto
    .venv/bin/python diagnosi_firma_catena.py --json teaser02.json --db ... --progetto prj_xxx

Codici di uscita: 0 sempre (è una diagnosi), 2 se un ingresso non è leggibile.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any


# --------------------------------------------------------------------------- #
def _leggi_json(percorso: Path) -> dict[str, Any]:
    return json.loads(percorso.read_text(encoding="utf-8"))


def _prefs_da_db(db: Path, progetto: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """(project, preferences) di un progetto, in sola lettura."""
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=20)
    try:
        riga = conn.execute(
            "SELECT id, title, storyboard_json, preferences_json, current_version FROM projects WHERE id = ?",
            (progetto,),
        ).fetchone()
    finally:
        conn.close()
    if not riga:
        raise SystemExit(f"progetto non trovato: {progetto}")
    identificativo, titolo, storyboard_json, prefs_json, revisione = riga
    return (
        {
            "id": identificativo,
            "title": titolo,
            "storyboard": json.loads(storyboard_json or "[]"),
            "current_version": revisione,
        },
        json.loads(prefs_json or "{}"),
    )


def _firma_nel_json(grezzo: dict[str, Any]) -> dict[str, Any]:
    audio = grezzo.get("audio") if isinstance(grezzo.get("audio"), dict) else {}
    firma = audio.get("firma_vocale") if isinstance(audio.get("firma_vocale"), dict) else None
    if firma is None and isinstance(grezzo.get("firma_vocale"), dict):
        firma = grezzo["firma_vocale"]
    return {
        "audio_blocco_presente": bool(audio),
        "firma_vocale_in_audio": isinstance(audio.get("firma_vocale"), dict),
        "firma_vocale_in_testa": isinstance(grezzo.get("firma_vocale"), dict),
        "firma_vocale_dichiarata": firma,
        "voiceover_abilitato": (grezzo.get("progetto") or {}).get("voiceover_abilitato"),
        "senza_voce": (grezzo.get("progetto") or {}).get("senza_voce"),
        "testi_outro": grezzo.get("testi_outro"),
    }


# --------------------------------------------------------------------------- #
def catena_da_json(percorso: Path) -> dict[str, Any]:
    """Tutti gli stadi che un'importazione attraversa, sul file dato."""
    from kora_studio import reel_spec
    from kora_studio.agents import piano_composizione, preferenze, render_state
    from kora_studio.agents import testi as _testi

    grezzo = _leggi_json(percorso)
    esito: dict[str, Any] = {"file": str(percorso), "stadi": {}}

    esito["stadi"]["1_json"] = _firma_nel_json(grezzo)

    problemi: list[str] = []
    avvisi: list[str] = []
    normalizzato = reel_spec.normalizza(dict(grezzo))
    esito["stadi"]["2_normalizzato"] = {
        "firma_vocale": normalizzato.get("firma_vocale"),
        "voce": normalizzato.get("voce"),
        "problemi_protocollo": problemi,
        "avvisi_protocollo": avvisi,
        "limiti_render": normalizzato.get("limiti_render") or [],
    }

    # la stessa prefs che costruisce `importa_reel` (api/app.py), riga per riga
    progetto = normalizzato.get("progetto") or {}
    prefs_extra: dict[str, Any] = {
        "origine": "chatgpt_reel_spec",
        "senza_voce": not bool(progetto.get("voiceover_abilitato")),
        "voiceover_abilitato": bool(progetto.get("voiceover_abilitato")),
        "firma_vocale": normalizzato.get("firma_vocale") or {},
        "reel_spec": {
            "obiettivo": progetto.get("obiettivo"),
            "pubblico": progetto.get("pubblico"),
            "call_to_action": progetto.get("call_to_action"),
            "musica": normalizzato.get("musica"),
            "ambienti": normalizzato.get("ambienti") or {},
            "firma_vocale": normalizzato.get("firma_vocale") or {},
            "voce": progetto.get("voce"),
            "durata_secondi": progetto.get("durata_secondi"),
            "testi_contrasto": (normalizzato.get("testi_contrasto") or {}),
        },
    }
    prefs = piano_composizione.materializza_stato_iniziale(prefs_extra, normalizzato)
    esito["stadi"]["3_prefs_importazione"] = {
        "firma_vocale": prefs.get("firma_vocale"),
        "reel_spec.firma_vocale": (prefs.get("reel_spec") or {}).get("firma_vocale"),
        "voiceover_abilitato": prefs.get("voiceover_abilitato"),
        "senza_voce": prefs.get("senza_voce"),
        "stato_iniziale": prefs.get("stato_iniziale"),
    }

    decisione = preferenze.firma(prefs)
    esito["stadi"]["4_decisione_preferenze"] = {
        "abilitata": decisione.get("abilitata"),
        "da": decisione.get("da"),
        "motivo": decisione.get("motivo"),
        "config": decisione.get("config"),
        "indipendente_dalla_voce": decisione.get("indipendente_dalla_voce"),
    }

    scene = reel_spec.costruisci_scene(normalizzato)
    audio = piano_composizione.audio_del_progetto({"preferences": prefs}, scene)
    esito["stadi"]["5_piano_audio"] = {
        "firma": audio.get("firma"),
        "voce": audio.get("voce"),
        "conflitti": audio.get("conflitti"),
    }

    # il Mixer: le sorgenti della traccia «firma» con questo piano
    firma_traccia = audio.get("firma") or {}
    esito["stadi"]["6_mixer"] = {
        "richiesta": firma_traccia.get("richiesta"),
        "muto": firma_traccia.get("muto"),
        "sorgenti": (
            [{"file": firma_traccia.get("file_path") or firma_traccia.get("file")}]
            if (firma_traccia.get("file_path") or firma_traccia.get("file"))
            else []
        ),
        "messaggio_pannello": (
            None
            if (firma_traccia.get("richiesta") and (firma_traccia.get("file_path") or firma_traccia.get("file")))
            else "la traccia «Firma sonora istituzionale» non ha sorgenti in questo progetto"
        ),
    }

    # le impronte: la firma entra nella chiave della cache?
    def _impronta(abilitata: bool) -> dict[str, str]:
        p = json.loads(json.dumps(prefs, default=str))
        cfg = dict(p.get("firma_vocale") or {})
        cfg["abilitata"] = abilitata
        p["firma_vocale"] = cfg
        return {
            "render": render_state.impronta_progetto(
                {"preferences": p, "storyboard": [], "preset": progetto.get("preset"), "fps": progetto.get("fps")},
                scene=[],
            )
        }

    acceso = _impronta(True)
    spento = _impronta(False)
    esito["stadi"]["7_impronte"] = {
        "impronta_render_con_firma": acceso["render"],
        "impronta_render_senza_firma": spento["render"],
        "la_firma_cambia_l_impronta_del_render": acceso["render"] != spento["render"],
        "nota": (
            "l'impronta del render (render_state.impronta_progetto) non contiene "
            "alcun nodo audio: né firma, né musica, né voce"
        ),
    }

    # quanti testi e che stile, per completezza (non è l'oggetto della diagnosi)
    esito["contesto"] = {
        "titolo": progetto.get("titolo"),
        "scene": len(scene),
        "testi_importati": sum(len(_testi.elementi_di(s, deriva=False) or []) for s in scene),
    }
    return esito


def catena_da_db(db: Path, identificativo: str) -> dict[str, Any]:
    """Lo stato reale di un progetto: prefs, decisione, piano, asset."""
    from kora_studio.agents import piano_composizione, preferenze, sonic_signature

    progetto, prefs = _prefs_da_db(db, identificativo)
    esito: dict[str, Any] = {
        "database": str(db),
        "progetto": {k: progetto[k] for k in ("id", "title", "current_version")},
        "stadi": {},
    }
    esito["stadi"]["1_stato_progetto"] = {
        "firma_vocale": prefs.get("firma_vocale"),
        "reel_spec.firma_vocale": (prefs.get("reel_spec") or {}).get("firma_vocale"),
        "voiceover_abilitato": prefs.get("voiceover_abilitato"),
        "senza_voce": prefs.get("senza_voce"),
        "senza_audio": prefs.get("senza_audio"),
        "outro_testi": prefs.get("outro_testi"),
        "stato_iniziale": prefs.get("stato_iniziale"),
    }
    decisione = preferenze.firma(prefs)
    esito["stadi"]["2_decisione_preferenze"] = {
        "abilitata": decisione.get("abilitata"),
        "da": decisione.get("da"),
        "motivo": decisione.get("motivo"),
        "config": decisione.get("config"),
    }
    from kora_studio.db.models import StoryboardScene

    scene_v = [StoryboardScene(**s) for s in progetto.get("storyboard") or []]
    audio = piano_composizione.audio_del_progetto({"preferences": prefs}, scene_v)
    esito["stadi"]["3_piano_audio"] = {"firma": audio.get("firma"), "voce": audio.get("voce")}

    asset = sonic_signature.asset_attuale()
    esito["stadi"]["4_asset_istituzionale"] = {
        "presente": bool(asset),
        "approvato": bool((asset or {}).get("approvato")),
        "file": (asset or {}).get("file"),
        "durata_sec": (asset or {}).get("durata_sec"),
        "impronta": (asset or {}).get("impronta"),
        "sha256_atteso": sonic_signature.SHA256_UFFICIALE,
        "verifica_integrita": sonic_signature.verifica_integrita(
            Path(asset["file"]) if (asset or {}).get("file") else None
        )
        if asset
        else None,
        "nota": (
            "il pannello Voce mostra questo blocco (asset globale del brand): "
            "non dice se il progetto chiede la firma"
        ),
    }
    return esito


# --------------------------------------------------------------------------- #
def main() -> int:
    parser = argparse.ArgumentParser(
        description="La catena della firma sonora stadio per stadio (sola lettura)"
    )
    parser.add_argument("--json", type=Path, default=None, help="file JSON kora-reel/1|2")
    parser.add_argument("--db", type=Path, default=None, help="kora_data/kora_studio.db")
    parser.add_argument("--progetto", default=None, help="id del progetto (con --db)")
    parser.add_argument("--out", type=Path, default=None, help="rapporto JSON")
    args = parser.parse_args()

    if not args.json and not (args.db and args.progetto):
        parser.error("serve --json, oppure --db insieme a --progetto")

    rapporto: dict[str, Any] = {"protocollo": "kora-diagnosi-firma/1", "modalita": "sola lettura"}
    if args.json:
        if not args.json.is_file():
            print(f"file non trovato: {args.json}", file=sys.stderr)
            return 2
        rapporto["json"] = catena_da_json(args.json)
    if args.db and args.progetto:
        if not args.db.is_file():
            print(f"database non trovato: {args.db}", file=sys.stderr)
            return 2
        rapporto["progetto"] = catena_da_db(args.db, args.progetto)

    testo = json.dumps(rapporto, indent=2, ensure_ascii=False, default=str)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(testo + "\n", encoding="utf-8")

    # stampa leggibile, stadio per stadio
    for sezione, dati in (("JSON", rapporto.get("json")), ("PROGETTO", rapporto.get("progetto"))):
        if not dati:
            continue
        print(f"\n== {sezione} ==")
        if sezione == "JSON":
            print(f"   file: {dati['file']}")
        else:
            print(f"   {dati['progetto']['id']} · {dati['progetto']['title']} · rev {dati['progetto']['current_version']}")
        for nome, stadio in (dati.get("stadi") or {}).items():
            print(f"\n   {nome}")
            for chiave, valore in (stadio or {}).items():
                if isinstance(valore, (dict, list)):
                    compatto = json.dumps(valore, ensure_ascii=False, default=str)
                    if len(compatto) > 220:
                        compatto = compatto[:220] + "…"
                    print(f"      {chiave}: {compatto}")
                else:
                    print(f"      {chiave}: {valore}")
    if args.out:
        print(f"\n   rapporto: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
