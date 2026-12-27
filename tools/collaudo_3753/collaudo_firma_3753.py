#!/usr/bin/env python3
"""Collaudo della firma 3.7.5.3 — **livello A**: fixture sintetica isolata.

MAC-01 · Perché questo strumento esiste
---------------------------------------
`collaudo_firma_3752.py` costruisce un WAV sintetico e lo dichiara «firma
istituzionale approvata» nel meta del brand finto. Dalla 3.7.5.3 il resolver
canonico non si fida più del meta: ricalcola l'hash del file e lo confronta con
`SHA_ISTITUZIONALE` (`d7d6ebae…52b2`). Il WAV sintetico ha un hash diverso
(`f665dfab…`), quindi la firma risulta **alterata** e non si monta: è la causa
delle tre prove fallite (1, 9, 11) del collaudo reale sulla RC2.

Questo strumento esegue **le stesse diciannove prove** del collaudo 3.7.5.2, in
un ambiente isolato, con **una sola differenza dichiarata**: per la durata della
prova la costante attesa dell'asset istituzionale viene sostituita, **solo in
memoria e solo dentro questo processo**, con l'impronta della fixture. Il codice
di produzione non viene modificato di una riga, e al termine la costante è
ripristinata e verificata.

Che cosa dimostra: che le tre prove fallivano per **incompatibilità di fixture**
e non per un difetto del motore. Che cosa non dimostra: che l'asset autentico
si monti — quello è il livello B (`collaudo_asset_autentico_3753.py`), che senza
l'MP3 approvato dichiara `NOT_TESTED`.

Uso::

    .venv/bin/python collaudo_firma_3753.py --cartella . [--out rapporto.json]

Codici di uscita (contratto MAC-03): 0 tutte PASS · 2 PASS con WARN · 1 FAIL ·
3 prerequisito assente (la baseline non contiene kora_studio.core: il collaudo
si esegue DOPO l'aggiornamento). Il 3 non è un FAIL dell'installazione e non
è un PASS: il rapporto lo dichiara NOT_TESTED. Mai un traceback come esito.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import shutil
import sys
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

#: 3.7.5.3 RC5.3 — codice di uscita per prerequisito non soddisfatto (baseline
#: senza kora_studio.core). Un FAIL resta 1, un PASS resta 0: un «ambiente non
#: ancora pronto» non è un fallimento dell'installazione, ma non è nemmeno un
#: PASS travestito.
ESITO_PREREQUISITO = 3

PROTOCOLLO = "kora-collaudo-firma/3"
#: dichiarata qui perché l'installer la scrive nel log accanto a percorso e
#: SHA-256 dello strumento eseguito (RC4): è la versione che si sta provando.
VERSIONE_STRUMENTO = "3.7.5.3"
LIVELLO = "A"
STRUMENTO_3752 = "collaudo_firma_3752.py"


def strumento_3752(nome: str) -> Path | None:
    """Il 3.7.5.2 sta accanto (pacchetto piatto) oppure in tools/collaudo_3752 (repo)."""
    qui = Path(__file__).resolve().parent
    for candidato in (qui / nome, qui.parent / "collaudo_3752" / nome):
        if candidato.is_file():
            return candidato
    return None


def sha256_file(percorso: Path) -> str:
    impronta = hashlib.sha256()
    with percorso.open("rb") as file:
        for blocco in iter(lambda: file.read(1 << 20), b""):
            impronta.update(blocco)
    return impronta.hexdigest()


def carica_modulo(percorso: Path, nome: str) -> Any:
    specifica = importlib.util.spec_from_file_location(nome, percorso)
    if specifica is None or specifica.loader is None:  # pragma: no cover - difesa
        raise RuntimeError(f"impossibile caricare {percorso}")
    modulo = importlib.util.module_from_spec(specifica)
    specifica.loader.exec_module(modulo)
    return modulo


@contextmanager
def costante_sostituita(vecchia: str, nuova: str) -> Iterator[dict]:
    """Sostituisce la costante attesa **in memoria**, e la rimette com'era."""

    from kora_studio.agents import sonic_signature
    from kora_studio.core import firma_resolver

    punti = {
        "kora_studio.core.firma_resolver.SHA_ISTITUZIONALE": (firma_resolver, "SHA_ISTITUZIONALE"),
        "kora_studio.agents.sonic_signature.SHA256_UFFICIALE": (sonic_signature, "SHA256_UFFICIALE"),
    }
    salvati = {}
    for etichetta, (modulo, attributo) in punti.items():
        salvati[etichetta] = getattr(modulo, attributo)
        setattr(modulo, attributo, nuova)
    try:
        yield {
            "originale": vecchia,
            "sostituto": nuova,
            "punti": sorted(salvati),
            "durata": "solo questo processo, solo durante la prova",
            "codice_di_produzione_modificato": False,
        }
    finally:
        for etichetta, valore in salvati.items():
            modulo, attributo = punti[etichetta]
            setattr(modulo, attributo, valore)
        # la costante deve tornare esattamente quella di prima
        for etichetta, valore in salvati.items():
            modulo, attributo = punti[etichetta]
            if getattr(modulo, attributo) != valore:  # pragma: no cover - difesa
                raise RuntimeError(f"costante non ripristinata: {etichetta}")


def impronta_fixture(strumento: Any) -> str:
    """L'hash del WAV sintetico che lo strumento 3.7.5.2 scrive davvero."""

    with tempfile.TemporaryDirectory(prefix="fixture_firma_3753_") as cartella:
        modello = Path(cartella) / "kora_sonic_signature.wav"
        strumento.scrivi_wav(modello)
        return sha256_file(modello)


def _diagnostica(radice: Path) -> dict:
    """Il perché dell'import, dichiarato: interprete, cwd, sys.path, cerca-trova."""
    import os
    import platform
    try:
        versione = platform.python_version()
    except Exception:  # pragma: no cover - la diagnostica non deve fallire
        versione = "sconosciuta"
    attesi = [
        "kora_studio/core/__init__.py",
        "kora_studio/core/firma_resolver.py",
        "kora_studio/agents/sonic_signature.py",
    ]
    presenza = {rel: (radice / rel).is_file() for rel in attesi}
    return {
        "interprete": sys.executable,
        "interprete_versione": versione,
        "cwd": os.getcwd(),
        "sys_path": list(sys.path),
        "radice": str(radice),
        "presenza_file_attesi": presenza,
        "sys_path_contiene_radice": str(radice) in sys.path,
    }


def main(argv: list[str] | None = None) -> int:
    argomenti = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(description="Collaudo firma 3.7.5.3 — livello A (fixture sintetica isolata)")
    parser.add_argument("--cartella", type=Path, required=True, help="installazione da collaudare")
    parser.add_argument("--out", type=Path, default=None, help="rapporto JSON (default: accanto alla cartella)")
    opzioni = parser.parse_args(argomenti)

    radice = opzioni.cartella.expanduser().resolve()
    uscita = (opzioni.out or (Path(tempfile.gettempdir()) / "collaudo_firma_3753.json")).expanduser()
    percorso_3752 = strumento_3752(STRUMENTO_3752)
    if percorso_3752 is None:
        print(f"strumento 3.7.5.2 assente accanto a {Path(__file__).name}", file=sys.stderr)
        return 1
    strumento = carica_modulo(str(percorso_3752), "collaudo_firma_3752_per_3753")

    if str(radice) not in sys.path:
        sys.path.insert(0, str(radice))
    try:
        from kora_studio.core import firma_resolver

        attesa_vera = firma_resolver.SHA_ISTITUZIONALE
    except ImportError as errore:
        # C01 — la verifica PRELIMINARE gira sulla baseline 3.7.5.2, che non
        # contiene kora_studio.core: non è un FAIL dell'installazione, è un
        # prerequisito assente. L'evidenza la scrive lo strumento, senza crash
        # e senza PASS travestiti: exit 3 + rapporto NOT_TESTED.
        rapporto = {
            "protocollo": PROTOCOLLO,
            "livello": LIVELLO,
            "versione": VERSIONE_STRUMENTO,
            "quando": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "installazione": str(radice),
            "strumento": Path(__file__).name,
            "esito": "NOT_TESTED",
            "codice_uscita": ESITO_PREREQUISITO,
            "esito_motivo": "prerequisito assente: kora_studio.core non importabile da questa installazione",
            "dettaglio_errore": f"{type(errore).__name__}: {errore}",
            "diagnostica": _diagnostica(radice),
            "sostituzione_costante": None,
            "costante_ripristinata": None,
            "prove_totali": 1,
            "conteggi": {"PASS": 0, "FAIL": 0, "WARN": 0, "NOT_TESTED": 1},
            "prove": [
                {
                    "prova": "prerequisito kora_studio.core",
                    "esito": "NOT_TESTED",
                    "dettaglio": (
                        f"{type(errore).__name__}: {errore} — il collaudo livello A "
                        "si esegue dopo la sostituzione del codice, sulla 3.7.5.3 "
                        "appena installata; sulla baseline non è eseguibile e non si "
                        "finge superato"
                    ),
                }
            ],
            "nota": (
                "installazione senza kora_studio.core (baseline 3.7.5.2): il collaudo "
                "livello A non è eseguibile qui. Eseguirlo DOPO --applica, sulla copia "
                "aggiornata; lì un fallimento dell'import è un FAIL autentico."
            ),
        }
        uscita.parent.mkdir(parents=True, exist_ok=True)
        uscita.write_text(json.dumps(rapporto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("NOT_TESTED: kora_studio.core non importabile da questa installazione (atteso sulla baseline 3.7.5.2)", file=sys.stderr)
        print(f"rapporto: {uscita}", file=sys.stderr)
        return ESITO_PREREQUISITO
    except Exception as errore:
        # Un errore autentico (codice corrotto, firma_resolver illeggibile) non
        # va travestito da NOT_TESTED: FAIL esplicito, con la traccia integrale.
        import traceback

        traceback.print_exc()
        rapporto = {
            "protocollo": PROTOCOLLO,
            "livello": LIVELLO,
            "versione": VERSIONE_STRUMENTO,
            "quando": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "installazione": str(radice),
            "strumento": Path(__file__).name,
            "esito": "FAIL",
            "codice_uscita": 1,
            "esito_motivo": f"import di kora_studio.core fallito con {type(errore).__name__}",
            "dettaglio_errore": f"{type(errore).__name__}: {errore}",
            "diagnostica": _diagnostica(radice),
            "sostituzione_costante": None,
            "costante_ripristinata": None,
            "prove_totali": 1,
            "conteggi": {"PASS": 0, "FAIL": 1, "WARN": 0, "NOT_TESTED": 0},
            "prove": [
                {
                    "prova": "prerequisito kora_studio.core",
                    "esito": "FAIL",
                    "dettaglio": f"{type(errore).__name__}: {errore}",
                }
            ],
            "nota": "errore autentico durante l'import: vedere il log integrale accanto a questo rapporto",
        }
        uscita.parent.mkdir(parents=True, exist_ok=True)
        uscita.write_text(json.dumps(rapporto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 1
    fixture_sha = impronta_fixture(strumento)
    if fixture_sha == attesa_vera:  # pragma: no cover - difesa: la fixture cambierebbe senso
        print("la fixture coincide con l'asset approvato: livello A non applicabile", file=sys.stderr)
        return 1

    rapporto_3752 = Path(tempfile.mkdtemp(prefix="rapporto_3752_")) / "firma_3752.json"
    print("collaudo firma 3.7.5.3 · livello A (fixture sintetica isolata)")
    print(f"costante attesa sostituita in memoria: {attesa_vera[:16]}… → {fixture_sha[:16]}…")
    print()

    sostituzione: dict[str, Any]
    with costante_sostituita(attesa_vera, fixture_sha) as sostituzione:
        codice_3752 = strumento.main(["--cartella", str(radice), "--out", str(rapporto_3752)])

    dati_3752 = json.loads(rapporto_3752.read_text(encoding="utf-8")) if rapporto_3752.is_file() else {}
    prove = dati_3752.get("prove") or []
    conteggi = {
        "PASS": sum(1 for v in prove if v.get("esito") == "PASS"),
        "FAIL": sum(1 for v in prove if v.get("esito") == "FAIL"),
        "WARN": sum(1 for v in prove if v.get("esito") == "WARN"),
        "NOT_TESTED": sum(1 for v in prove if v.get("esito") == "NOT_TESTED"),
    }
    if not prove:  # lo strumento non ha prodotto un rapporto: è un FAIL, non un silenzio
        conteggi["FAIL"] += 1
        prove = [{"prova": "rapporto del collaudo 3.7.5.2", "esito": "FAIL", "dettaglio": "nessun rapporto prodotto"}]

    # la costante è tornata al suo valore: lo si dichiara nel rapporto, non si presume
    dopo = firma_resolver.SHA_ISTITUZIONALE
    ripristino_ok = dopo == attesa_vera

    esito = "FAIL" if conteggi["FAIL"] else ("WARN" if conteggi["WARN"] or not ripristino_ok else "PASS")
    codice = 1 if conteggi["FAIL"] or not ripristino_ok else (2 if conteggi["WARN"] else 0)

    rapporto = {
        "protocollo": PROTOCOLLO,
        "livello": LIVELLO,
        "versione": "3.7.5.3",
        "quando": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "installazione": str(radice),
        "interprete": sys.executable,
        "strumento": Path(__file__).name,
        "strumento_3752": str(percorso_3752),
        "diagnostica": _diagnostica(radice),
        "sostituzione_costante": sostituzione,
        "costante_ripristinata": ripristino_ok,
        "prove_totali": len(prove),
        "conteggi": conteggi,
        "codice_uscita": codice,
        "esito": esito,
        "prove": prove,
        "nota": (
            "le diciannove prove sono quelle del collaudo 3.7.5.2: qui la fixture sintetica è "
            "coerente con la costante attesa solo per la durata del processo, quindi il valore "
            "delle prove è «il motore funziona quando la fixture è coerente». Il montaggio "
            "dell'asset autentico è il livello B."
        ),
    }
    uscita.parent.mkdir(parents=True, exist_ok=True)
    uscita.write_text(json.dumps(rapporto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print()
    print(
        "esiti: %d PASS · %d FAIL · %d WARN (%d prove) · costante ripristinata: %s"
        % (conteggi["PASS"], conteggi["FAIL"], conteggi["WARN"], len(prove), "sì" if ripristino_ok else "NO")
    )
    print(f"rapporto: {uscita}")
    shutil.rmtree(rapporto_3752.parent, ignore_errors=True)
    return codice


if __name__ == "__main__":
    raise SystemExit(main())
