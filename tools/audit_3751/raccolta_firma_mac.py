#!/usr/bin/env python3
"""Raccoglie i dati reali della firma sonora su un Mac, **senza scrivere niente**.

Serve alla diagnosi del difetto «la firma c'è nel brand ma non nell'MP4»:
legge il database in sola lettura (`mode=ro`, nessuna migrazione, nessun file
creato), l'asset del brand e gli artefatti delle cartelle dei progetti, e
stampa un rapporto in JSON più una sintesi leggibile.

Non importa `kora_studio`: nessuna funzione dell'applicazione viene eseguita,
quindi il comando funziona su qualunque versione installata e non può né
sintetizzare voci né toccare i progetti.

Uso (dalla cartella dell'applicazione, macOS Intel)::

    .venv/bin/python tools/audit_3751/raccolta_firma_mac.py
    .venv/bin/python tools/audit_3751/raccolta_firma_mac.py --out ~/Desktop/firma_mac.json

Il percorso dei dati è `kora_data` accanto all'applicazione, salvo
`KORA_DATA_DIR` / `--data`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

RADICE = Path(__file__).resolve().parents[2]
SHA_FIRMA_APPROVATA = "d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2"


def _sha256(percorso: Path) -> str | None:
    if not percorso.is_file():
        return None
    lettore = hashlib.sha256()
    with open(percorso, "rb") as manico:
        for blocco in iter(lambda: manico.read(1 << 20), b""):
            lettore.update(blocco)
    return lettore.hexdigest()


def _json(percorso: Path) -> Any:
    try:
        return json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _versione_app() -> str | None:
    testo = ""
    try:
        testo = (RADICE / "kora_studio" / "versione.py").read_text(encoding="utf-8")
    except OSError:
        return None
    trovato = re.search(r'^VERSIONE\s*=\s*"([^"]+)"', testo, re.MULTILINE)
    return trovato.group(1) if trovato else None


def _file_info(percorso: Path) -> dict[str, Any]:
    if not percorso.is_file():
        return {"esiste": False, "percorso": str(percorso)}
    stato = percorso.stat()
    return {
        "esiste": True,
        "percorso": str(percorso),
        "byte": stato.st_size,
        "modificato": datetime.fromtimestamp(stato.st_mtime).isoformat(timespec="seconds"),
    }


def brand(dati: Path) -> dict[str, Any]:
    cartella = dati / "brand" / "sonic_signature"
    meta = _json(cartella / "meta.json") or {}
    config = _json(dati / "brand" / "identita_sonora.json") or {}
    file_asset = Path(str(meta.get("file") or "")) if meta.get("file") else None
    sha = _sha256(file_asset) if file_asset else None
    return {
        "cartella": str(cartella),
        "identita_sonora": config,
        "meta": meta,
        "asset": _file_info(file_asset) if file_asset else {"esiste": False, "percorso": None},
        "sha256_calcolato": sha,
        "sha256_atteso": SHA_FIRMA_APPROVATA,
        "integro": bool(sha) and sha == SHA_FIRMA_APPROVATA,
        "durata_sec": meta.get("durata_sec"),
        "approvato": bool(meta.get("approvato")),
        "testo": meta.get("testo"),
    }


def _firma_da_prefs(prefs: dict[str, Any]) -> dict[str, Any]:
    progetto_firma = prefs.get("firma_vocale")
    reel = prefs.get("reel_spec") if isinstance(prefs.get("reel_spec"), dict) else {}
    reel_firma = reel.get("firma_vocale") if isinstance(reel.get("firma_vocale"), dict) else None
    mixer = prefs.get("mixer") if isinstance(prefs.get("mixer"), dict) else {}
    traccia = ((mixer.get("tracce") or {}).get("firma") or {}) if isinstance(mixer, dict) else {}

    def _riassunto(blocco: dict[str, Any] | None) -> Any:
        if not isinstance(blocco, dict):
            return None
        return {
            "abilitata": blocco.get("abilitata"),
            "profilo": blocco.get("profilo"),
            "testo": blocco.get("testo"),
            "usa_asset_approvato": blocco.get("usa_asset_approvato"),
            "posizione": blocco.get("posizione"),
            "volume": blocco.get("volume"),
            "velocita": blocco.get("velocita"),
            "ingresso_secondi": blocco.get("ingresso_secondi"),
            "ducking_musica": blocco.get("ducking_musica"),
        }

    return {
        "preferences.firma_vocale": _riassunto(progetto_firma),
        "preferences.firma_vocale_presente": isinstance(progetto_firma, dict),
        "preferences.reel_spec.firma_vocale": _riassunto(reel_firma),
        "mixer.tracce.firma": {
            "volume": traccia.get("volume"),
            "muto": traccia.get("muto"),
        }
        if traccia
        else None,
    }


def _piano_audio_firma(piano: Any) -> Any:
    if not isinstance(piano, dict):
        return None
    firma = piano.get("firma")
    if not isinstance(firma, dict):
        return {"presente": False}
    return {
        "presente": True,
        "richiesta": firma.get("richiesta"),
        "montabile": firma.get("montabile"),
        "file": firma.get("file") or firma.get("file_path"),
        "motivo": firma.get("motivo"),
        "start_sec": firma.get("start_sec"),
        "durata_sec": firma.get("durata_sec"),
    }


def progetti(dati: Path) -> dict[str, Any]:
    db = dati / "kora_studio.db"
    if not db.is_file():
        return {"errore": f"database non trovato: {db}", "elenco": []}
    uri = f"file:{db}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=10.0)
    conn.row_factory = sqlite3.Row
    elenco: list[dict[str, Any]] = []
    try:
        righe = conn.execute(
            "SELECT id, title, current_version, status, created_at, updated_at,"
            " output_video_path, preferences_json, audio_plan_json"
            " FROM projects ORDER BY updated_at DESC"
        ).fetchall()
        for riga in righe:
            prefs = _json_str(riga["preferences_json"])
            piano = _json_str(riga["audio_plan_json"])
            cartella = dati / "projects" / str(riga["id"])
            mp4 = _file_info(Path(str(riga["output_video_path"]))) if riga["output_video_path"] else None
            elenco.append(
                {
                    "id": riga["id"],
                    "titolo": riga["title"],
                    "revisione": riga["current_version"],
                    "stato": riga["status"],
                    "creato": riga["created_at"],
                    "aggiornato": riga["updated_at"],
                    "voiceover_abilitato": prefs.get("voiceover_abilitato"),
                    "senza_voce": prefs.get("senza_voce"),
                    "senza_audio": prefs.get("senza_audio"),
                    "origine": prefs.get("origine"),
                    "stato_iniziale": prefs.get("stato_iniziale"),
                    "chiavi_preferenze": sorted(prefs.keys()),
                    "firma": _firma_da_prefs(prefs),
                    "piano_audio_firma": _piano_audio_firma(piano),
                    "mp4": mp4,
                    "artefatti": {
                        "audio_mix.wav": _file_info(cartella / "audio_mix.wav"),
                        "audio_mix.json": _file_info(cartella / "audio_mix.json"),
                        "render_manifest.json": _file_info(cartella / "render_manifest.json"),
                        "preview": _file_info(cartella / "preview" / "preview.mp4"),
                    },
                    "audio_mix_sidecar": _json(cartella / "audio_mix.json"),
                    "render_manifest": _json(cartella / "render_manifest.json"),
                }
            )
    finally:
        conn.close()
    return {"database": str(db), "elenco": elenco}


def _json_str(testo: Any) -> dict[str, Any]:
    if isinstance(testo, dict):
        return testo
    try:
        valore = json.loads(str(testo or "{}"))
    except json.JSONDecodeError:
        return {}
    return valore if isinstance(valore, dict) else {}


def sintesi(rapporto: dict[str, Any]) -> str:
    righe: list[str] = []
    versione = rapporto.get("versione_app") or "?"
    righe.append(f"KORA Studio {versione} — dati: {rapporto['dati']}")
    marchio = rapporto["brand"]
    righe.append(
        "Brand: asset "
        + ("presente" if marchio["asset"].get("esiste") else "ASSENTE")
        + f", approvato={marchio['approvato']}, durata={marchio['durata_sec']} s, "
        + f"integra={marchio['integro']}"
    )
    for progetto in rapporto["progetti"].get("elenco", []):
        firma = progetto["firma"]
        pf = firma["preferences.firma_vocale"]
        rf = firma["preferences.reel_spec.firma_vocale"]
        audio = progetto["piano_audio_firma"] or {}
        righe.append("")
        righe.append(f"· {progetto['titolo']} — {progetto['id']} (rev. {progetto['revisione']})")
        righe.append(f"   origine: {progetto.get('origine')} · voiceover: {progetto.get('voiceover_abilitato')}")
        righe.append(
            "   preferences.firma_vocale: "
            + ("assente" if not pf else f"abilitata={pf.get('abilitata')} volume={pf.get('volume')} velocità={pf.get('velocita')}")
        )
        righe.append(
            "   reel_spec.firma_vocale: "
            + ("assente" if not rf else f"abilitata={rf.get('abilitata')}")
        )
        righe.append(
            "   piano audio salvato: "
            + (
                "nessuna firma nel piano"
                if not audio.get("presente")
                else f"richiesta={audio.get('richiesta')} montabile={audio.get('montabile')} start={audio.get('start_sec')} s"
            )
        )
        mp4 = progetto.get("mp4") or {}
        mix = (progetto.get("artefatti") or {}).get("audio_mix.wav") or {}
        righe.append(
            "   MP4: "
            + (f"{mp4.get('byte')} B, {mp4.get('modificato')}" if mp4.get("esiste") else "assente")
            + " · mix: "
            + (f"{mix.get('byte')} B, {mix.get('modificato')}" if mix.get("esiste") else "assente")
        )
    return "\n".join(righe)


def main() -> int:
    parser = argparse.ArgumentParser(description="Raccolta in sola lettura della firma sonora (Mac)")
    parser.add_argument("--data", default=os.environ.get("KORA_DATA_DIR") or str(RADICE / "kora_data"))
    parser.add_argument("--out", default=None, help="file JSON da scrivere (facoltativo)")
    parser.add_argument("--json", action="store_true", help="stampa solo il JSON")
    args = parser.parse_args()

    dati = Path(args.data).expanduser().resolve()
    rapporto = {
        "protocollo": "kora-raccolta-firma/1",
        "modalita": "sola lettura: sqlite mode=ro, nessun file modificato, nessuna chiamata di rete",
        "quando": datetime.now().astimezone().isoformat(timespec="seconds"),
        "dati": str(dati),
        "versione_app": _versione_app(),
        "brand": brand(dati),
        "progetti": progetti(dati),
    }
    testo = json.dumps(rapporto, indent=2, ensure_ascii=False, default=str)
    if args.out:
        destinazione = Path(args.out).expanduser()
        destinazione.parent.mkdir(parents=True, exist_ok=True)
        destinazione.write_text(testo + "\n", encoding="utf-8")
    if args.json:
        print(testo)
    else:
        print(sintesi(rapporto))
        if args.out:
            print(f"\n   rapporto: {destinazione}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
