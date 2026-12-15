#!/usr/bin/env python3
"""Riproduzione del difetto delle anteprime (3.7.2-hotfix.3) e prova della correzione.

Non richiede il codice KORA: costruisce in una cartella temporanea un modulo con
la **stessa forma** del punto incriminato (`typography_studio.py`), ci applica la
patch reale (`patch_anteprime_stabili.py`) e poi mette a confronto i due
comportamenti sotto concorrenza:

* PRIMA — scrive il fotogramma condiviso e lo rilegge subito (3.7.2);
* DOPO  — file per richiesta, validazione e `os.replace` (hotfix.3).

L'estrazione è simulata da uno scrittore lento che procede a blocchi, come fa
FFmpeg: è esattamente la finestra in cui il vecchio codice leggeva un PNG a metà.

Uso:
    pip install pillow
    python3 tools/prova_anteprime_riproduzione.py [--giri 12] [--thread 10]
"""

from __future__ import annotations

import argparse
import importlib.util
import io
import sys
import tempfile
import threading
import time
from pathlib import Path

MODULO_FINTO = '''"""modulo finto con la stessa forma del sorgente"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

LARGHEZZA, ALTEZZA = 1080, 1920


def _fotogramma_scena(asset: dict[str, Any], secondo: float, uscita: Path) -> Optional[Path]:
    uscita.parent.mkdir(parents=True, exist_ok=True)
    uscita.write_bytes(b"\\x89PNG fake")
    return uscita


def componi(project_id: str, numero: int, asset: dict[str, Any], cache: Path) -> Any:
    from PIL import Image

    trim = 0.0
    secondo = 1.5
    fotogramma = cache / f"frame_{project_id}_{numero}.png"
    estratto = _fotogramma_scena(asset, trim + secondo, fotogramma) if asset else None
    try:
        if estratto and Path(estratto).is_file():
            base = Image.open(estratto).convert("RGBA")
        else:
            base = Image.new("RGBA", (LARGHEZZA, ALTEZZA), (12, 12, 12, 255))
        return base
    except Exception:
        raise
'''


def scrivi_come_ffmpeg(asset, secondo, uscita: Path, ritardo: float = 0.004) -> Path:
    """PNG scritto a blocchi con pausa: chi legge a metà trova un file troncato."""
    from PIL import Image

    tampone = io.BytesIO()
    Image.new("RGB", (1920, 1080), (40, 60, 80)).save(tampone, format="PNG")
    dati = tampone.getvalue()
    passo = max(1, len(dati) // 24)
    uscita.parent.mkdir(parents=True, exist_ok=True)
    with open(uscita, "wb") as maniglia:
        for inizio in range(0, len(dati), passo):
            maniglia.write(dati[inizio : inizio + passo])
            maniglia.flush()
            time.sleep(ritardo)
    return uscita


def carica(percorso: Path):
    specifica = importlib.util.spec_from_file_location("ts_prova", percorso)
    modulo = importlib.util.module_from_spec(specifica)
    specifica.loader.exec_module(modulo)
    modulo._fotogramma_scena = scrivi_come_ffmpeg
    return modulo


def martella(funzione, nome: str, cartella: Path, giri: int, thread_n: int) -> tuple[int, int]:
    errori: list[str] = []
    riusciti = 0
    blocco = threading.Lock()

    def lavora(indice: int) -> None:
        nonlocal riusciti
        for _ in range(giri):
            try:
                funzione(cartella / f"frame_prj_{indice % 3}.png")
                with blocco:
                    riusciti += 1
            except Exception as errore:  # noqa: BLE001 — è quello che vogliamo contare
                with blocco:
                    errori.append(f"{type(errore).__name__}: {errore}")

    inizio = time.perf_counter()
    fili = [threading.Thread(target=lavora, args=(i,)) for i in range(thread_n)]
    for filo in fili:
        filo.start()
    for filo in fili:
        filo.join()
    durata = time.perf_counter() - inizio
    print(f"{nome}: {riusciti} letture ok · {len(errori)} errori · {durata:.1f}s")
    for errore in errori[:4]:
        print(f"    · {errore[:110]}")
    return riusciti, len(errori)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Riproduzione concorrenza anteprime")
    parser.add_argument("--giri", type=int, default=12)
    parser.add_argument("--thread", type=int, default=10)
    args = parser.parse_args(argv)

    try:
        import PIL  # noqa: F401
    except ImportError:
        print("serve Pillow:  pip install pillow")
        return 2

    from PIL import Image

    radice = Path(tempfile.mkdtemp(prefix="prova_anteprime_"))
    modulo_path = radice / "kora_studio" / "agents" / "typography_studio.py"
    modulo_path.parent.mkdir(parents=True, exist_ok=True)
    modulo_path.write_text(MODULO_FINTO, encoding="utf-8")
    cache = radice / "cache"

    # applica la patch reale
    patch = Path(__file__).with_name("patch_anteprime_stabili.py")
    specifica = importlib.util.spec_from_file_location("patch", patch)
    strumento = importlib.util.module_from_spec(specifica)
    specifica.loader.exec_module(strumento)
    testo = modulo_path.read_text(encoding="utf-8")
    rapporto = strumento.analizza(testo)
    assert rapporto["lettura"] == 1 and rapporto["estratto"] == 1, rapporto
    modulo_path.write_text(strumento.applica(testo, rapporto), encoding="utf-8")

    patched = carica(modulo_path)
    originale_sorgente = MODULO_FINTO
    originale_path = radice / "originale.py"
    originale_path.write_text(originale_sorgente, encoding="utf-8")
    originale = carica(originale_path)

    def vecchio(condiviso: Path):
        originale._fotogramma_scena(None, 0.0, condiviso)
        if condiviso.is_file():
            return Image.open(condiviso).convert("RGBA")
        return Image.new("RGBA", (1080, 1920))

    def nuovo(condiviso: Path):
        percorso = patched._fotogramma_atomico({}, 0.0, condiviso)
        return patched._base_sicura(percorso)

    for residuo in cache.glob("*"):
        residuo.unlink()
    letti_prima, errori_prima = martella(vecchio, "PRIMA (3.7.2)", cache, args.giri, args.thread)
    for residuo in cache.glob("*"):
        residuo.unlink()
    letti_dopo, errori_dopo = martella(nuovo, "DOPO (hotfix.3)", cache, args.giri, args.thread)
    temporanei = list(cache.glob(".tmp_*"))

    strutturale = all(
        voce in modulo_path.read_text(encoding="utf-8")
        for voce in ("_fotogramma_atomico", "_base_sicura", "os.replace")
    )
    print()
    print(f"file temporanei rimasti nella cache: {len(temporanei)}")
    print(f"correzione presente nel modulo: {strutturale}")
    import re
    attivo = re.search(r"LOAD_TRUNCATED_IMAGES\s*=\s*True", modulo_path.read_text(encoding="utf-8"))
    print(f"LOAD_TRUNCATED_IMAGES=True presente: {bool(attivo)}")
    if errori_prima == 0:
        print("nota: questa esecuzione non ha colto la corsa; ripeti con --giri più alto")
    if errori_dopo == 0 and not temporanei and strutturale:
        print(f"ESITO: SUPERATO — prima {errori_prima} errori, dopo 0 (su {letti_dopo} letture)")
        return 0
    print(f"ESITO: NON SUPERATO — dopo {errori_dopo} errori")
    return 4


if __name__ == "__main__":
    sys.exit(main())
