#!/usr/bin/env python3
"""Confronto esplicito fra due diagnosi — 3.7.5.3, Modulo A (A.2).

Il confronto della 3.7.5.2 diceva solo «identici» o «diversi» sui progetti: i campi
non confrontabili non erano dichiarati, e un campo cambiato non si sapeva quale
fosse. Qui ogni campo ha un verdetto:

    identico | cambiato | non_confrontabile(motivo)

Uso:

    python tools/collaudo_3753/confronta_rapporti.py prima.json dopo.json [--out out.json]

Codici di uscita: 0 = identici · 1 = diversi (campo confrontabile cambiato) ·
2 = rapporto illeggibile.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

#: versione dello strumento, dichiarata nel log dell'installer (RC4)
VERSIONE_STRUMENTO = "3.7.5.3"

#: i campi per progetto che si possono confrontare davvero
CAMPI_CONFRONTABILI = (
    "testi",
    "testi_con_stile",
    "testi_senza_stile",
    "importati_senza_stile",
    "testi_dichiarati_non_canonici",
    "stili_origine",
)

#: i campi che non si confrontano, con il motivo dichiarato
NON_CONFRONTABILI = {
    "sha256_database_prima": "impronta del database: cambia per la sola apertura in scrittura",
    "sha256_database_dopo": "impronta del database al termine della diagnosi",
    "integrity_check": "verifica di integrità eseguita in un momento diverso",
    "strumento_sha256": "lo strumento può essere diverso fra «prima» e «dopo», ed è dichiarato",
    "interprete": "l'interprete può cambiare fra i due momenti",
    "sequenza": "l'ordine dei progetti non è significativo",
}


def _campo(voce: dict[str, Any], nome: str) -> Any:
    valore = voce.get(nome)
    if isinstance(valore, list):
        return sorted(str(v) for v in valore)
    return valore


def confronta(prima: dict[str, Any], dopo: dict[str, Any]) -> dict[str, Any]:
    progetti_prima = {str(p.get("id")): p for p in (prima.get("progetti") or [])}
    progetti_dopo = {str(p.get("id")): p for p in (dopo.get("progetti") or [])}
    esiti: list[dict[str, Any]] = []
    for identificativo in sorted(set(progetti_prima) | set(progetti_dopo)):
        a = progetti_prima.get(identificativo)
        b = progetti_dopo.get(identificativo)
        if a is None or b is None:
            esiti.append(
                {
                    "progetto": identificativo,
                    "campo": "progetto",
                    "esito": "cambiato",
                    "dettaglio": "presente solo in " + ("«dopo»" if a is None else "«prima»"),
                }
            )
            continue
        for campo in CAMPI_CONFRONTABILI:
            if campo not in a and campo not in b:
                continue
            if _campo(a, campo) == _campo(b, campo):
                esiti.append({"progetto": identificativo, "campo": campo, "esito": "identico"})
            else:
                esiti.append(
                    {
                        "progetto": identificativo,
                        "campo": campo,
                        "esito": "cambiato",
                        "prima": _campo(a, campo),
                        "dopo": _campo(b, campo),
                    }
                )
        for campo, motivo in NON_CONFRONTABILI.items():
            if campo in a or campo in b:
                esiti.append(
                    {
                        "progetto": identificativo,
                        "campo": campo,
                        "esito": "non_confrontabile",
                        "motivo": motivo,
                    }
                )

    cambiati = [e for e in esiti if e["esito"] == "cambiato"]
    return {
        "protocollo": "kora-confronto-diagnosi/1",
        "regola": "un campo è «cambiato» solo se è confrontabile e i valori differiscono",
        "campi_confrontabili": list(CAMPI_CONFRONTABILI),
        "campi_non_confrontabili": dict(NON_CONFRONTABILI),
        "progetti_prima": len(progetti_prima),
        "progetti_dopo": len(progetti_dopo),
        "esiti": esiti,
        "cambiati": len(cambiati),
        "verdetto": "identici" if not cambiati else "diversi",
        "verdetto_tipografia": (dopo.get("riepilogo") or {}).get("verdetto"),
        # la regola di riferimento è quella della diagnosi 3.7.5.3 (MAC-06):
        # non basta «esistono testi senza stile», serve una perdita effettiva
        "regola_da_reimportare": (dopo.get("riepilogo") or {}).get("regola_da_reimportare")
        or "perdita_effettiva > 0",
        "diagnosi_prima": {
            k: prima.get(k) for k in ("versione_diagnosi", "strumento_sha256", "interprete", "cartella_codice")
        },
        "diagnosi_dopo": {
            k: dopo.get(k) for k in ("versione_diagnosi", "strumento_sha256", "interprete", "cartella_codice")
        },
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Confronto esplicito di due diagnosi (sola lettura)")
    parser.add_argument("prima", type=Path)
    parser.add_argument("dopo", type=Path)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv[1:])
    try:
        prima = json.loads(args.prima.read_text(encoding="utf-8"))
        dopo = json.loads(args.dopo.read_text(encoding="utf-8"))
    except Exception as errore:
        print(f"rapporto non leggibile: {errore}", file=sys.stderr)
        return 2
    esito = confronta(prima, dopo)
    testo = json.dumps(esito, ensure_ascii=False, indent=2)
    if args.out:
        args.out.write_text(testo, encoding="utf-8")
    print(esito["verdetto"])
    for voce in esito["esiti"]:
        if voce["esito"] == "cambiato":
            print(f"  cambiato: {voce['progetto']} · {voce['campo']}")
    return 0 if esito["verdetto"] == "identici" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
