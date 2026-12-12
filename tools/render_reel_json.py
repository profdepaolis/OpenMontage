#!/usr/bin/env python3
"""3.7.0 — produzione completa di un Reel `kora-reel/1|2` da riga di comando.

Serve al collaudo e all'automazione: importa il JSON, riconosce i materiali,
esegue il preflight, monta, fa l'audio, renderizza, controlla ed esporta.
Nessun agente creativo viene chiamato: KORA fa il motore, non l'autore.

Esempio:
    python3 tools/render_reel_json.py \\
        --json google_drive/KORA_Teaser_01_Il_Vento_v2_FOTO.json \\
        --materiali /percorso/materiali \\
        --data-dir /tmp/kora_collaudo \\
        --report /tmp/report.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Produzione Reel da JSON (modalità motore)")
    parser.add_argument("--json", required=True, help="file kora-reel/2 (o /1)")
    parser.add_argument("--materiali", default="", help="cartella dei materiali (facoltativa)")
    parser.add_argument("--data-dir", default="", help="cartella dati KORA (default: temporanea)")
    parser.add_argument("--sottotitoli", action="store_true", help="aggiunge i sottotitoli")
    parser.add_argument("--report", default="", help="dove scrivere il report JSON")
    args = parser.parse_args()

    data_dir = Path(args.data_dir or tempfile.mkdtemp(prefix="kora_reel_"))
    data_dir.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    os.environ["KORA_DATA_DIR"] = str(data_dir)
    os.environ.setdefault("KORA_DB_PATH", str(data_dir / "kora_studio.db"))

    from fastapi.testclient import TestClient

    from kora_studio.api.app import app

    client = TestClient(app, client=("127.0.0.1", 50000))
    dati = json.loads(Path(args.json).read_text(encoding="utf-8"))
    corpo: dict = {"reel": dati}
    if args.materiali:
        corpo["cartella_materiali"] = args.materiali

    importazione = client.post("/api/reel/importa", json=corpo)
    if importazione.status_code >= 400:
        print(json.dumps(importazione.json(), ensure_ascii=False, indent=2))
        return 2
    progetto = importazione.json()["progetto"]
    print(f"progetto: {progetto}")

    pre = client.post(f"/api/reel/{progetto}/preflight")
    print("preflight:", pre.status_code)
    if pre.status_code >= 400:
        print(json.dumps(pre.json(), ensure_ascii=False, indent=2))
        return 3

    produzione = client.post(
        f"/api/reel/{progetto}/produzione", json={"include_subtitles": bool(args.sottotitoli)}
    )
    esito = produzione.json()
    if produzione.status_code >= 400:
        print(json.dumps(esito, ensure_ascii=False, indent=2))
        return 4

    riepilogo = {
        "progetto": progetto,
        "importazione": importazione.json(),
        "preflight": pre.json(),
        "produzione": esito,
    }
    if args.report:
        Path(args.report).write_text(json.dumps(riepilogo, ensure_ascii=False, indent=2), encoding="utf-8")
    stampa = {
        "mp4": esito.get("mp4"),
        "ok": esito.get("ok"),
        "durata": (esito.get("qc") or {}).get("durata_sec"),
        "qc_esito": (esito.get("qc") or {}).get("esito"),
        "testi_disegnati": esito.get("screen_texts_rendered"),
        "audio": (esito.get("audio") or {}).get("stato"),
    }
    print(json.dumps(stampa, ensure_ascii=False, indent=2))
    return 0 if esito.get("ok") else 5


if __name__ == "__main__":
    sys.exit(main())
