#!/usr/bin/env python3
"""Confronto per identità di due rapporti JUnit — 3.7.5.3 RC3.

Il confronto per sola cifra («prima 226 FAIL, dopo 194 FAIL») dice poco: i
conteggi totali dipendono dall'ambiente (FFmpeg, `node`, raccolta) e non
dimostrano che una correzione non abbia rotto altro. Qui ogni prova ha un'identità
— `classe::nome` — e un esito, e ogni identità ha un verdetto:

    stesso_esito | esito_cambiato | solo_prima | solo_dopo

Uso:

    python tools/collaudo_3753/confronta_junit.py PRE.xml POST.xml [--out out.json] \
        [--escludi "test_un_progetto_in_produzione_non_si_puo_cestinare"]

`--escludi TESTO` (ripetibile) toglie dal giudizio le prove dichiarate instabili —
per esempio quella che dipende dallo stato condiviso del cestino. Le prove escluse
restano contate nell'elenco `esclusi`, con il loro esito: non spariscono.

Codici di uscita: 0 = nessuna prova sparita e nessun esito peggiorato ·
1 = prove sparite o esiti peggiorati · 2 = rapporto illeggibile.
"""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ESITI = ("passato", "saltato", "fallito", "errore")


def esito_del_caso(caso: ET.Element) -> str:
    """Esito di un `<testcase>`: errore > fallito > saltato > passato."""
    if caso.find("error") is not None:
        return "errore"
    if caso.find("failure") is not None:
        return "fallito"
    if caso.find("skipped") is not None:
        return "saltato"
    return "passato"


def leggi(percorso: Path) -> dict[str, str]:
    """Mappa `classe::nome` → esito, più il conteggio degli esiti."""
    radice = ET.parse(percorso).getroot()
    casi: dict[str, str] = {}
    for caso in radice.iter("testcase"):
        classe = caso.get("classname") or ""
        nome = caso.get("name") or ""
        chiave = f"{classe}::{nome}" if classe else nome
        # una classe può contenere lo stesso nome due volte (parametrizzati):
        # la seconda occorrenza prende un suffisso, così nessuna prova si perde
        if chiave in casi:
            indice = 2
            while f"{chiave} #{indice}" in casi:
                indice += 1
            chiave = f"{chiave} #{indice}"
        casi[chiave] = esito_del_caso(caso)
    return casi


def conta(esiti: dict[str, str]) -> dict[str, int]:
    conteggi = {esito: 0 for esito in ESITI}
    for esito in esiti.values():
        conteggi[esito] += 1
    conteggi["totale"] = len(esiti)
    return conteggi


def confronta(prima: dict[str, str], dopo: dict[str, str], esclusi: tuple[str, ...] = ()) -> dict:
    def esclusa(chiave: str) -> bool:
        return any(testo in chiave for testo in esclusi)

    elenco_esclusi = sorted(
        [
            {"prova": chiave, "prima": prima.get(chiave), "dopo": dopo.get(chiave)}
            for chiave in set(prima) | set(dopo)
            if esclusa(chiave)
        ],
        key=lambda voce: voce["prova"],
    )
    comuni = [c for c in sorted(set(prima) & set(dopo)) if not esclusa(c)]
    solo_prima = [c for c in sorted(set(prima) - set(dopo)) if not esclusa(c)]
    solo_dopo = [c for c in sorted(set(dopo) - set(prima)) if not esclusa(c)]

    cambiati = [
        {"prova": chiave, "prima": prima[chiave], "dopo": dopo[chiave]}
        for chiave in comuni
        if prima[chiave] != dopo[chiave]
    ]

    ordine = {esito: posizione for posizione, esito in enumerate(ESITI)}
    peggiorati = [
        voce for voce in cambiati if ordine[voce["dopo"]] > ordine[voce["prima"]]
    ]
    migliorati = [
        voce for voce in cambiati if ordine[voce["dopo"]] < ordine[voce["prima"]]
    ]

    if not solo_prima and not peggiorati:
        verdetto = "identita_conservata"
    elif peggiorati or solo_prima:
        verdetto = "regressione"
    else:
        verdetto = "solo_miglioramenti"

    return {
        "protocollo": "kora-confronto-junit/1",
        "quando": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "conteggi": {
            "prima": conta(prima),
            "dopo": conta(dopo),
            "comuni": len(comuni),
            "cambiati": len(cambiati),
            "peggiorati": len(peggiorati),
            "migliorati": len(migliorati),
            "solo_prima": len(solo_prima),
            "solo_dopo": len(solo_dopo),
        },
        "cambiati": cambiati,
        "solo_prima": solo_prima,
        "solo_dopo": solo_dopo,
        "esclusi": elenco_esclusi,
        "verdetto": verdetto,
        "nota": (
            "confronto per identità (classe::nome): i conteggi totali dipendono "
            "dall'ambiente e non sono usati come prova"
        ),
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Confronto per identità di due rapporti JUnit")
    parser.add_argument("prima", type=Path)
    parser.add_argument("dopo", type=Path)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument(
        "--escludi",
        action="append",
        default=[],
        metavar="TESTO",
        help="prova dichiarata instabile: fuori dal giudizio, ma elencata",
    )
    args = parser.parse_args(argv)

    try:
        prima = leggi(args.prima)
        dopo = leggi(args.dopo)
    except (OSError, ET.ParseError) as errore:
        print(f"rapporto illeggibile: {errore}", file=sys.stderr)
        return 2

    risultato = confronta(prima, dopo, tuple(args.escludi))
    c = risultato["conteggi"]
    print(f"prima:  {args.prima.name} · {c['prima']['totale']} prove · {c['prima']}")
    print(f"dopo:   {args.dopo.name} · {c['dopo']['totale']} prove · {c['dopo']}")
    print(f"  comuni            {c['comuni']}")
    print(f"  esiti cambiati    {c['cambiati']} (peggiorati {c['peggiorati']}, migliorati {c['migliorati']})")
    print(f"  solo nella prima  {c['solo_prima']}")
    print(f"  solo nella dopo   {c['solo_dopo']}")
    for voce in risultato["cambiati"]:
        print(f"    · {voce['prova']}: {voce['prima']} → {voce['dopo']}")
    for chiave in risultato["solo_prima"]:
        print(f"    − sparita: {chiave}")
    for chiave in risultato["solo_dopo"]:
        print(f"    + nuova: {chiave}")
    for voce in risultato["esclusi"]:
        print(f"    ~ esclusa (dichiarata instabile): {voce['prova']} [{voce['prima']} → {voce['dopo']}]")
    print(f"verdetto: {risultato['verdetto']}")

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            json.dumps(risultato, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    return 0 if risultato["verdetto"] != "regressione" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
