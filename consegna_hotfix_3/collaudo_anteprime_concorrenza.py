#!/usr/bin/env python3
"""KORA Studio 3.7.2-hotfix.3 — collaudo di concorrenza delle anteprime.

Colpisce l'endpoint reale (`POST /api/tipografia/{id}/anteprima`) con molte
richieste sovrapposte e controlla **ogni** risposta:

* HTTP 200 e `ok: true`;
* immagine JPEG base64 decodificabile, con almeno due dimensioni non nulle;
* nessun PNG corrotto (le risposte in errore non devono contenere
  «broken PNG», «truncated», «image file is truncated»).

Sequenze provate: 1, 2, 5 e 10 richieste contemporanee; stessa scena; cambi
rapidi di scena; istanti diversi dello stesso materiale. Totale ≥ 100 richieste.

Non modifica nulla: legge e chiede anteprime. Nessuna chiamata a Cartesia.

Uso:
    python3 collaudo_anteprime_concorrenza.py --progetto prj_0302128027 --scene 5,6,7,3
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
from typing import Any

FRASI_ROTTE = ("broken png", "truncated", "not a valid png", "cannot identify image")


def chiama(base: str, progetto: str, corpo: dict[str, Any], timeout: float = 180.0):
    richiesta = urllib.request.Request(
        f"{base}/api/tipografia/{progetto}/anteprima",
        data=json.dumps(corpo).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    inizio = time.perf_counter()
    try:
        with urllib.request.urlopen(richiesta, timeout=timeout) as risposta:
            dati = json.loads(risposta.read().decode("utf-8") or "{}")
            return risposta.status, dati, time.perf_counter() - inizio
    except urllib.error.HTTPError as errore:
        try:
            corpo_errore = json.loads(errore.read().decode("utf-8") or "{}")
        except Exception:
            corpo_errore = {"detail": "<non JSON>"}
        return errore.code, corpo_errore, time.perf_counter() - inizio
    except Exception as errore:  # rete, timeout, connessione chiusa
        return 0, {"detail": f"{type(errore).__name__}: {errore}"}, time.perf_counter() - inizio


def valida(codice: int, dati: dict[str, Any]) -> tuple[bool, str, str]:
    if codice != 200:
        return False, f"HTTP {codice}: {str(dati.get('detail') or dati)[:120]}", ""
    if not dati.get("ok"):
        motivo = str(dati.get("motivo") or "")
        return False, f"ok=false: {motivo[:120]}", ""
    immagine = str(dati.get("immagine") or "")
    if not immagine.startswith("data:image"):
        return False, "immagine assente nella risposta", ""
    try:
        from PIL import Image

        grezzo = base64.b64decode(immagine.split(",", 1)[1])
        with Image.open(io.BytesIO(grezzo)) as foto:
            foto.load()
            if foto.size[0] < 2 or foto.size[1] < 2:
                return False, f"immagine degenere {foto.size}", ""
            # impronta dei pixel: serve a dimostrare che due richieste con gli
            # stessi parametri danno **la stessa** immagine, anche in concorrenza
            impronta = hashlib.sha256(
                f"{foto.size}".encode() + foto.convert("RGB").tobytes()
            ).hexdigest()[:16]
    except ModuleNotFoundError:
        # senza Pillow si controlla la struttura del file: intestazione e chiusura
        # di un JPEG/PNG completo. Un'immagine troncata non ha il terminatore.
        try:
            grezzo = base64.b64decode(immagine.split(",", 1)[1])
        except Exception as errore:  # noqa: BLE001
            return False, f"base64 illeggibile: {errore}", ""
        completo = (
            (grezzo.startswith(b"\xff\xd8") and grezzo.rstrip(b"\x00").endswith(b"\xff\xd9"))
            or (grezzo.startswith(b"\x89PNG\r\n\x1a\n") and b"IEND" in grezzo[-64:])
        )
        if not completo:
            return False, f"immagine troncata ({len(grezzo)} byte)", ""
        impronta = hashlib.sha256(grezzo).hexdigest()[:16]
    except Exception as errore:
        testo = f"{type(errore).__name__}: {errore}".lower()
        if any(frase in testo for frase in FRASI_ROTTE):
            return False, f"PNG/JPEG corrotto: {errore}", ""
        return False, f"immagine non decodificabile: {errore}", ""
    return True, "", impronta


def esegui_gruppo(
    base: str, progetto: str, lavori: list[dict[str, Any]], concorrenza: int
) -> list[dict[str, Any]]:
    risultati: list[dict[str, Any]] = []
    blocco = threading.Lock()
    code: list[threading.Thread] = []
    # ogni thread prende una fetta dei lavori: la sovrapposizione è reale
    fette = [lavori[i::concorrenza] for i in range(concorrenza)]
    for fetta in fette:
        def lavora(fetta=fetta) -> None:
            for corpo in fetta:
                codice, dati, durata = chiama(base, progetto, corpo)
                ok, motivo, impronta = valida(codice, dati)
                with blocco:
                    risultati.append(
                        {
                            "ok": ok,
                            "motivo": motivo,
                            "impronta": impronta,
                            "chiave": corpo.get("_chiave"),
                            "durata": round(durata, 3),
                            "scena": corpo.get("scena"),
                            "secondo": corpo.get("secondo"),
                        }
                    )

        thread = threading.Thread(target=lavora)
        thread.start()
        code.append(thread)
    for thread in code:
        thread.join()
    return risultati


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collaudo concorrenza anteprime KORA")
    parser.add_argument("--base", default="http://127.0.0.1:8020")
    parser.add_argument("--progetto", default="prj_0302128027")
    parser.add_argument("--scene", default="3,5,6,7")
    parser.add_argument("--richieste", type=int, default=100)
    parser.add_argument("--concorrenze", default="1,2,5,10")
    args = parser.parse_args(argv)

    base = args.base.rstrip("/")
    try:
        import PIL  # noqa: F401

        print(f"verifica immagini: Pillow {PIL.__version__}")
    except ModuleNotFoundError:
        print("verifica immagini: senza Pillow (solo struttura JPEG/PNG)")
    scene = [int(voce) for voce in args.scene.split(",") if voce.strip()]
    concorrenze = [int(voce) for voce in args.concorrenze.split(",") if voce.strip()]

    try:
        with urllib.request.urlopen(f"{base}/api/versione", timeout=10) as risposta:
            versione = json.loads(risposta.read().decode("utf-8") or "{}")
        print(f"backend: {versione.get('versione')} · hotfix {versione.get('hotfix')} · "
              f"PID {versione.get('pid')}")
    except Exception as errore:
        print(f"ERRORE: backend non raggiungibile su {base}: {errore}")
        return 2

    stili = [
        {"posizione": "top", "dimensione": 90, "contrasto": {"automatico": False, "colore": "#E01010"}},
        {"posizione": "center", "dimensione": 60, "contrasto": {"automatico": True, "colore": None}},
        {"posizione": "bottom", "dimensione": 72, "contrasto": {"automatico": False, "colore": "#C9A227"}},
        {"posizione": "top_left", "dimensione": 54, "contrasto": {"automatico": True, "colore": None}},
    ]
    istanti = [0.2, 1.0, 2.4, 3.6]

    # ogni lavoro ha una chiave ripetuta fra i gruppi: così possiamo verificare
    # che la stessa richiesta dia sempre la stessa immagine (nessuna regressione
    # geometrica o cromatica) anche sotto concorrenza
    varianti: list[dict[str, Any]] = []
    for scena in scene:
        for secondo in istanti:
            for indice_stile, stile in enumerate(stili):
                varianti.append(
                    {
                        "scena": scena,
                        "indice": 0,
                        "secondo": secondo,
                        "override_testo": stile,
                        "_chiave": f"s{scena}-t{secondo}-st{indice_stile}",
                    }
                )
    lavori: list[dict[str, Any]] = []
    for indice in range(args.richieste):
        modello = varianti[indice % len(varianti)]
        lavori.append({k: v for k, v in modello.items() if not k.startswith("_")} | {"_chiave": modello["_chiave"]})

    tutti: list[dict[str, Any]] = []
    fallimenti_gravi = 0
    riferimenti: dict[str, str] = {}
    divergenze: list[str] = []
    for concorrenza in concorrenze:
        quanti = max(concorrenza, args.richieste // len(concorrenze))
        gruppo = lavori[:quanti]
        inizio = time.perf_counter()
        risultati = esegui_gruppo(base, args.progetto, gruppo, concorrenza)
        durata = time.perf_counter() - inizio
        errori = [r for r in risultati if not r["ok"]]
        tempi = [r["durata"] for r in risultati]
        corrotte = [r for r in errori if "corrotto" in r["motivo"].lower()]
        print(
            f"concorrenza {concorrenza:>2} · {len(risultati):>3} richieste in {durata:5.1f}s · "
            f"errori {len(errori)} · immagini corrotte {len(corrotte)} · "
            f"mediana {statistics.median(tempi):.2f}s · p95 {sorted(tempi)[max(0, int(len(tempi) * 0.95) - 1)]:.2f}s"
        )
        for errore in errori[:5]:
            print(f"    · scena {errore['scena']} istante {errore['secondo']}: {errore['motivo']}")

        # stessa richiesta → stessa immagine. La prima volta si registra il
        # riferimento, poi ogni ripetizione deve coincidere pixel per pixel.
        for esito in risultati:
            if not esito["ok"] or not esito["impronta"]:
                continue
            chiave = str(esito["chiave"])
            atteso = riferimenti.setdefault(chiave, esito["impronta"])
            if esito["impronta"] != atteso:
                divergenze.append(chiave)
        tutti.extend(risultati)
        fallimenti_gravi += len(corrotte)

    errori_totali = [r for r in tutti if not r["ok"]]
    uniche = len(riferimenti)
    print()
    print(f"varianti distinte verificate: {uniche}")
    print(f"immagini diverse a parità di richiesta: {len(divergenze)}"
          + (f" ({sorted(set(divergenze))[:4]})" if divergenze else ""))
    print(f"TOTALE: {len(tutti)} richieste · {len(tutti) - len(errori_totali)} valide · "
          f"{len(errori_totali)} in errore · {fallimenti_gravi} PNG corrotti")
    if errori_totali or divergenze or fallimenti_gravi:
        print("ESITO: NON SUPERATO")
        return 4
    print("ESITO: SUPERATO — zero errori, zero PNG corrotti, nessuna divergenza geometrica o cromatica")
    return 0


if __name__ == "__main__":
    sys.exit(main())
