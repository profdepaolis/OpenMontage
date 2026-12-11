#!/usr/bin/env python3
"""Prova vera di Cartesia: una frase, un MP3, i dettagli della risposta.

Serve a capire in dieci secondi se la chiave funziona e se la voce è quella giusta,
senza passare dalla produzione di un reel.

    python3 tools/prova_cartesia.py
    python3 tools/prova_cartesia.py "Il mare, piano." --speed 1.05
    python3 tools/prova_cartesia.py --voice c8403b5c-6465-4396-9065-a440d376528a --out /tmp/voce.mp3

La chiave viene da `CARTESIA_API_KEY` oppure dal database dell'app (Provider AI).
Nessuna chiave viene stampata: solo i primi 4 caratteri, per capire se è quella giusta.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

TESTO_DEFAULT = (
    "C'è una cura che si vede solo da vicino: la luce radente sull'orizzonte, "
    "il rumore delle onde che si ritira."
)


def chiave_da_app() -> str:
    """Legge la chiave salvata in Provider AI (database dell'app), se c'è."""
    try:
        from kora_studio.db.database import Database
        from kora_studio.providers.registry import ProviderManager
        from kora_studio.vault.secret_vault import SecretVault

        db = Database()
        gestore = ProviderManager(db, SecretVault())
        gestore.ensure_seeded()
        return gestore.get_decrypted_key("cartesia_api") or ""
    except Exception:
        return ""


def durata_mp3(percorso: Path) -> str:
    try:
        from kora_studio.media_tools import probe_media

        dati = probe_media(percorso)
        return f"{float(dati['format'].get('duration', 0) or 0):.2f} s"
    except Exception:
        return "non misurabile (ffprobe/PyAV assente)"


def main() -> int:
    parser = argparse.ArgumentParser(description="Prova reale della voce Cartesia")
    parser.add_argument("testo", nargs="?", default=TESTO_DEFAULT)
    parser.add_argument("--voice", default="", help="voice id Cartesia (default: voce italiana KORA)")
    parser.add_argument("--model", default="", help="sonic-3 (default) o sonic-2")
    parser.add_argument("--speed", type=float, default=None, help="0.6–1.5 (default: 1.0)")
    parser.add_argument("--out", default="", help="dove salvare l'MP3")
    args = parser.parse_args()

    from kora_studio.agents import cartesia_tts as C

    if args.model:
        os.environ["KORA_CARTESIA_MODEL"] = args.model
    if args.speed is not None:
        os.environ["KORA_CARTESIA_SPEED"] = str(args.speed)

    chiave = (os.environ.get("CARTESIA_API_KEY") or "").strip() or chiave_da_app()
    pronto, motivo = C.disponibile(chiave)
    voce = args.voice or C.voce_per_profilo("brando")
    uscita = Path(args.out).expanduser() if args.out else RADICE / "prova_cartesia.mp3"

    print("→ prova Cartesia")
    print(f"  modello : {C.modello()}")
    print(f"  voce    : {voce} (genere dichiarato: {C.genere_voce('brando') or 'non dichiarato'})")
    print(f"  velocità: {C.velocita():.2f}")
    print(f"  chiave  : {'impostata (' + chiave[:4] + '…, ' + str(len(chiave)) + ' caratteri)' if chiave else 'ASSENTE'}")
    if not pronto:
        print(f"\nKO · {motivo}")
        print("     In alternativa: export CARTESIA_API_KEY='...' e rilancia questo comando.")
        return 2

    print(f"  frase   : {args.testo.strip()[:90]}{'…' if len(args.testo) > 90 else ''}")
    try:
        C.sintetizza(chiave, args.testo, uscita, voice_id=voce, language="it")
    except C.CartesiaNonDisponibile as exc:
        print(f"\nKO · {exc}")
        print("     Se dice 401/403 la chiave non è valida; se dice 400 incolla il messaggio: è il payload.")
        return 3

    print(f"\nOK · audio scritto in {uscita}")
    print(f"     dimensione: {uscita.stat().st_size} byte")
    print(f"     durata: {durata_mp3(uscita)}")
    print(f"     stampa:     afplay \"{uscita}\"")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
