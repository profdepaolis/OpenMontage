#!/usr/bin/env python3
"""Elenco verificabile delle evidenze RC3 — 3.7.5.3.

Genera `11_EVIDENZE_RC3.md`: per ogni file in `rc3/evidenze/` una riga con
dimensione, SHA-256 e che cosa dimostra. Serve a due cose:

1. chi riceve il deposito può verificare che l'evidenza che legge è quella che il
   rapporto cita (`shasum -a 256 <file>` e confronto con la tabella);
2. quando un'evidenza viene rigenerata, la tabella si rigenera con lei: nessuna
   impronta scritta a mano che invecchia.

Uso:

    python tools/collaudo_3753/elenca_evidenze.py [--cartella DIR] [--out FILE]

Il file generato non elenca sé stesso (autoreferenzialità: il suo SHA-256
cambierebbe a ogni scrittura).
"""

from __future__ import annotations

import argparse
import hashlib
from datetime import date
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
CARTELLA_PREDEFINITA = RADICE / "master_roadmap_v2/fase0ter_moduloA/rc3/evidenze"
USCITA_PREDEFINITA = CARTELLA_PREDEFINITA.parent / "11_EVIDENZE_RC3.md"

#: che cosa dimostra ogni evidenza (per nome di file)
DESCRIZIONI = {
    "01_riproduzione_rc2.json": "riproduzione dei FAIL della RC2 sull'installazione 3.7.5.3 corretta: 16 PASS · 3 FAIL · 0 WARN",
    "02_livelloA.json": "firma, livello A: 19/19 PASS, costante sostituita solo nel processo di prova",
    "02_livelloA.log": "log integrale del livello A",
    "03_livelloB_not_tested.json": "firma, livello B senza l'asset autentico: NOT_TESTED, exit 2 (non è un PASS)",
    "03bis_livelloB_asset_diverso.json": "firma, livello B con un asset diverso da quello approvato: FAIL B0, exit 1, nessun montaggio",
    "04_installazione_3753.json": "collaudo dell'installazione 3.7.5.3 con attesa di versione esplicita",
    "04_installazione_3753.log": "log del collaudo dell'installazione",
    "05_mac03_ab_applica.md": "MAC-03 A/B: `--applica` esce 0 prima della correzione, 1 dopo, con gli stessi conteggi",
    "06_tipografia_classificazione.json": "MAC-06: classificazione dei tre progetti storici su fixture sintetica, nessuno da reimportare",
    "07_pytest_rc3.xml": "JUnit delle 16 prove nuove della RC3 (13 MAC + 3 tipografia), tutte PASS",
    "08_prova_copia_isolata_rc3.json": "installer e rollback su copia isolata: 19 controlli, 19 PASS",
    "08_prova_copia_isolata_rc3.log": "log della prova su copia isolata",
    "09_verifiche_pacchetto.json": "verifica del pacchetto contro l'albero del commit: manifest, SHA256SUMS, file identici/diversi/assenti",
    "10_confronto_due_build.json": "confronto delle due build RC3 per SHA-256 delle voci: 1031 identiche, 1 diversa (il manifest), verdetto `solo_manifest`",
    "10_confronto_due_build.md": "versione leggibile del confronto: perché le impronte degli archivi differiscono e che cosa si confronta al loro posto",
    "10bis_ricostruzione_vs_ufficiale.json": "ricostruzione della build dal commit contro il pacchetto ufficiale: 1032 voci identiche (l'impronta dell'archivio non è deterministica, il contenuto sì)",
    "12_pre_pytest_389a6c7_antenato.xml": "JUnit PRE: `tests/kora_studio` sull'albero di partenza (986 prove)",
    "12_post_pytest_389a6c7.xml": "JUnit POST definitivo: `tests/kora_studio` sull'albero corretto (1002 prove)",
    "12_confronto_per_identita.json": "confronto per identità PRE/POST: prove comuni, nuove, cambiate, sparite; una regressione trovata e corretta",
}


def sha256(percorso: Path) -> str:
    impronta = hashlib.sha256()
    with percorso.open("rb") as file:
        for blocco in iter(lambda: file.read(1 << 20), b""):
            impronta.update(blocco)
    return impronta.hexdigest()


def genera(cartella: Path, uscita: Path, data: str) -> Path:
    file_evidenze = sorted(
        percorso
        for percorso in cartella.iterdir()
        if percorso.is_file() and percorso.resolve() != uscita.resolve()
    )
    righe = [
        "# 11 — Evidenze RC3, elenco verificabile",
        "",
        f"Generato da `tools/collaudo_3753/elenca_evidenze.py` il {data} "
        f"· cartella `rc3/evidenze/` · **{len(file_evidenze)} file**.",
        "",
        "Ogni riga si verifica con `shasum -a 256 <file>` dalla cartella `rc3/evidenze/`: "
        "l'impronta deve coincidere con quella in tabella.",
        "",
        "| file | byte | SHA-256 | che cosa dimostra |",
        "|---|---|---|---|",
    ]
    for percorso in file_evidenze:
        descrizione = DESCRIZIONI.get(percorso.name, "—")
        dimensione = f"{percorso.stat().st_size:,}".replace(",", ".")
        righe.append(
            f"| `{percorso.name}` | {dimensione} | `{sha256(percorso)}` | {descrizione} |"
        )
    righe += [
        "",
        "Questo documento non elenca sé stesso: un file non può contenere la propria impronta.",
        "Le cifre ufficiali del pacchetto (dimensione, SHA-256, commit) stanno in",
        "`consegna_3.7.5.3/LINK_DRIVE_RC3.md` e nel file `.sha256` accanto al pacchetto.",
        "",
    ]
    uscita.write_text("\n".join(righe), encoding="utf-8")
    return uscita


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Elenco verificabile delle evidenze RC3")
    parser.add_argument("--cartella", type=Path, default=CARTELLA_PREDEFINITA)
    parser.add_argument("--out", type=Path, default=USCITA_PREDEFINITA)
    parser.add_argument(
        "--data",
        default=date.today().isoformat(),
        help="data da scrivere nell'intestazione (default: oggi secondo la macchina)",
    )
    args = parser.parse_args(argv)

    if not args.cartella.is_dir():
        print(f"cartella assente: {args.cartella}")
        return 2
    uscita = genera(args.cartella, args.out, args.data)
    print(f"scritto: {uscita} · {uscita.stat().st_size} byte")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(__import__("sys").argv[1:]))
