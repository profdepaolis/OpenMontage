#!/usr/bin/env python3
"""Che cosa è rimasto degli stili importati nei progetti già in archivio.

Serve a rispondere a una domanda sola, in sola lettura: **un progetto importato
prima della 3.7.5.1 ha perso gli stili dichiarati nel JSON, e questo lo si può
vedere senza aprire il pannello?** La risposta sta nel progetto stesso:

* un testo importato dalla 3.7.5.1 in poi porta ``stile_origine: "import"`` **e**
  uno ``stile`` con dentro i campi dichiarati;
* un testo importato prima porta ``stile_origine: "import"`` e ``stile: {}``:
  il file era giusto, l'elemento canonico no (difetto D1 dell'audit
  ``consegna_3.7.5/10_AUDIT_IMPORTAZIONE_TIPOGRAFIA.md``).

Per quei testi lo stile **non è più nel progetto**: il JSON serve di nuovo.
Questo strumento lo dichiara progetto per progetto — non ripara, non riscrive,
non cancella: apre il database in ``mode=ro`` e stampa un rapporto.

Uso::

    .venv/bin/python diagnosi_progetti_tipografia.py \\
        --db "$HOME/Documents/Kora Studio Light/kora_data/kora_studio.db" \\
        --out ~/KORA_tipografia_progetti.json

Codici di uscita: 0 sempre (è una diagnosi, non una prova), 2 se il database non
si apre.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

#: versione dello strumento, dichiarata nel log dell'installer (RC4)
VERSIONE_STRUMENTO = "3.7.5.3"

#: campi che il protocollo `kora-reel/2` scrive piatti nel testo
CAMPI_STILE = (
    "famiglia", "font", "dimensione", "peso", "colore", "colore_hex", "opacita",
    "posizione", "allineamento", "interlinea", "spaziatura", "larghezza_massima",
    "gestione_righe", "animazione_ingresso", "animazione_uscita", "durata_animazione",
    "ombra", "contorno", "gradiente", "sfondo", "contrasto",
)

#: campi che sono dell'elemento, non dello stile
NON_STILE = frozenset(
    {"testo", "text", "inizio", "fine", "ruolo", "stile", "attivo", "id",
     "origine", "stile_origine", "elemento_id", "stato"}
)


def sha_file(percorso: Path) -> str:
    digest = hashlib.sha256()
    with percorso.open("rb") as fp:
        for blocco in iter(lambda: fp.read(1 << 20), b""):
            digest.update(blocco)
    return digest.hexdigest()


def _dichiarati(testo: dict[str, Any]) -> dict[str, Any]:
    """I campi di stile dichiarati in un testo, piatti o annidati (forma grezza)."""
    dichiarati: dict[str, Any] = {}
    annidato = testo.get("stile")
    if isinstance(annidato, dict):
        for chiave, valore in annidato.items():
            if chiave in CAMPI_STILE and valore is not None:
                dichiarati[chiave] = valore
    for chiave in CAMPI_STILE:
        if chiave in testo and chiave not in NON_STILE:
            valore = testo.get(chiave)
            if valore is not None and not isinstance(valore, (dict, list)):
                dichiarati[chiave] = valore
    return dichiarati


def analizza_progetto(progetto: dict[str, Any]) -> dict[str, Any]:
    storyboard = progetto.get("storyboard") or []
    testi: list[dict[str, Any]] = []
    for scena in storyboard if isinstance(storyboard, list) else []:
        if not isinstance(scena, dict):
            continue
        voci = scena.get("screen_texts")
        if not isinstance(voci, list):
            continue
        for voce in voci:
            if not isinstance(voce, dict):
                continue
            if voce.get("attivo") is False:
                continue
            stile = voce.get("stile") if isinstance(voce.get("stile"), dict) else {}
            dichiarati = _dichiarati(voce)
            canonico = bool(voce.get("stile_origine")) or str(voce.get("id") or "").startswith("el:")
            testi.append(
                {
                    "progetto": progetto.get("id"),
                    "scena": scena.get("scene_number"),
                    "testo": str(voce.get("testo") or "")[:80],
                    "canonico": canonico,
                    "stile_origine": voce.get("stile_origine"),
                    "campi_stile_elemento": sorted(stile),
                    "campi_dichiarati_grezzi": sorted(dichiarati),
                }
            )
    con_stile = [t for t in testi if t["campi_stile_elemento"]]
    # il segno del difetto: importato, canonico, senza stile
    persi = [
        t
        for t in testi
        if t["canonico"] and not t["campi_stile_elemento"] and t.get("stile_origine") == "import"
    ]
    grezzi_non_canonici = [
        t for t in testi if (not t["canonico"]) and t["campi_dichiarati_grezzi"]
    ]

    # 3.7.5.3 RC3 (MAC-06/§8) — la classificazione. Un progetto «da reimportare»
    # senza testi senza stile non dice niente: qui ogni testo senza stile prende
    # una delle quattro categorie, e il progetto eredita quella dominante.
    #   perdita_effettiva   — canonico, importato, stile vuoto: il difetto D1
    #   stile_ereditato     — forma grezza dichiarata: lo stile c'è, non è canonico
    #   assenza_intenzionale— nulla di dichiarato: non c'era stile da perdere
    #   non_verificabile    — canonico senza origine dichiarata: non si può dire
    for t in testi:
        if t["campi_stile_elemento"]:
            t["classificazione"] = "con_stile"
        elif t["canonico"] and t.get("stile_origine") == "import":
            t["classificazione"] = "perdita_effettiva"
        elif t["campi_dichiarati_grezzi"]:
            t["classificazione"] = "stile_ereditato"
        elif t["canonico"]:
            t["classificazione"] = "non_verificabile"
        else:
            t["classificazione"] = "assenza_intenzionale"

    senza_stile = [t for t in testi if not t["campi_stile_elemento"]]
    conta = {
        categoria: sum(1 for t in senza_stile if t["classificazione"] == categoria)
        for categoria in ("perdita_effettiva", "stile_ereditato", "assenza_intenzionale", "non_verificabile")
    }
    if senza_stile:
        dominante = max(conta.items(), key=lambda voce: (voce[1], voce[0]))[0]
    else:
        dominante = "con_stile"
    return {
        "classificazione_progetto": dominante,
        "classificazione_testi": conta,
        "classificazione_nota": {
            "con_stile": "tutti i testi hanno uno stile canonico",
            "perdita_effettiva": "testi canonici importati con stile vuoto: reimportare il JSON",
            "stile_ereditato": "lo stile è dichiarato in forma grezza: non è perso, non è canonico",
            "assenza_intenzionale": "nessuno stile dichiarato: non c'era niente da perdere",
            "non_verificabile": "testo canonico senza origine dichiarata: il dato non dice se lo stile c'era",
        }[dominante],
        "testi": len(testi),
        "testi_con_stile": len(con_stile),
        "testi_senza_stile": len(testi) - len(con_stile),
        "importati_senza_stile": len(persi),
        "testi_dichiarati_non_canonici": len(grezzi_non_canonici),
        # 3.7.5.3 (A.3) — una regola sola, scritta: si reimporta **solo** se ci sono
        # testi senza stile. Con zero testi senza stile il verdetto è «tipografia a
        # posto», non un avviso di reimportazione che spaventa senza motivo.
        "regola_da_reimportare": "perdita_effettiva > 0",
        "reimport_consigliato": conta["perdita_effettiva"] > 0,
        "verdetto_tipografia": (
            f"da reimportare: {conta['perdita_effettiva']} testi con perdita effettiva di stile"
            if conta["perdita_effettiva"] > 0
            else (
                "tipografia a posto (nessuna perdita effettiva)"
                if not senza_stile
                else "tipografia a posto: "
                + ", ".join(f"{n} {c.replace('_', ' ')}" for c, n in conta.items() if n)
            )
        ),
        "esempi_senza_stile": [
            {"scena": t["scena"], "testo": t["testo"]} for t in persi[:5]
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Diagnosi degli stili importati nei progetti esistenti (sola lettura)"
    )
    parser.add_argument("--db", type=Path, required=True, help="kora_data/kora_studio.db")
    parser.add_argument("--out", type=Path, default=None, help="rapporto JSON")
    parser.add_argument("--progetto", default=None, help="limita a un progetto")
    parser.add_argument("--cartella", type=Path, default=None, help="installazione (per leggere la versione del codice)")
    parser.add_argument("--json", type=Path, default=None, help="protocollo JSON dichiarato, da confrontare")
    args = parser.parse_args()

    db = args.db.expanduser()
    if not db.is_file():
        print(f"database non trovato: {db}", file=sys.stderr)
        return 2
    impronta_prima = sha_file(db)

    try:
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=20)
    except sqlite3.Error as errore:
        print(f"database non apribile: {errore}", file=sys.stderr)
        return 2

    try:
        integrita = conn.execute("PRAGMA integrity_check").fetchone()[0]
        righe = conn.execute(
            "SELECT id, title, storyboard_json, current_version FROM projects"
        ).fetchall()
    except sqlite3.Error as errore:
        conn.close()
        print(f"lettura non riuscita: {errore}", file=sys.stderr)
        return 2
    finally:
        try:
            conn.close()
        except sqlite3.Error:
            pass

    progetti: list[dict[str, Any]] = []
    for identificativo, titolo, storyboard_json, revisione in righe:
        if args.progetto and identificativo != args.progetto:
            continue
        try:
            storyboard = json.loads(storyboard_json or "[]")
        except (TypeError, ValueError):
            storyboard = []
        voce = {
            "id": identificativo,
            "titolo": titolo,
            "revisione": revisione,
            "scene": len(storyboard) if isinstance(storyboard, list) else 0,
        }
        voce.update(analizza_progetto({"id": identificativo, "storyboard": storyboard}))
        progetti.append(voce)

    versione_codice = None
    if args.cartella:
        try:
            sys.path.insert(0, str(args.cartella.expanduser()))
            from kora_studio.versione import VERSIONE  # type: ignore import-not-found

            versione_codice = VERSIONE
        except Exception:
            versione_codice = None
    if versione_codice is None:
        try:
            from kora_studio.versione import VERSIONE  # type: ignore import-not-found

            versione_codice = VERSIONE
        except Exception:
            versione_codice = None

    confronto: dict[str, Any] = {}
    if args.json:
        try:
            dati = json.loads(args.json.expanduser().read_text(encoding="utf-8"))
        except Exception as errore:
            confronto = {"errore": f"JSON non leggibile: {errore}"}
        else:
            scene = dati.get("scene") if isinstance(dati, dict) else None
            dichiarati: list[dict[str, Any]] = []
            for scena in scene if isinstance(scene, list) else []:
                for testo in (scena.get("testi") if isinstance(scena, dict) else None) or []:
                    if isinstance(testo, dict):
                        dichiarati.append(
                            {
                                "scena": scena.get("numero"),
                                "testo": str(testo.get("testo") or "")[:80],
                                "campi": sorted(_dichiarati(testo)),
                            }
                        )
            confronto = {
                "file": str(args.json),
                "testi_nel_file": len(dichiarati),
                "testi_con_campi_di_stile": sum(1 for d in dichiarati if d["campi"]),
                "dettaglio": dichiarati,
            }

    # 3.7.5.3 (A.1) — la diagnosi dichiara **chi** l'ha eseguita e **su quale codice**:
    # lo stesso strumento, preso dal pacchetto nuovo, gira in una cartella temporanea
    # in sola lettura. Se il rapporto non lo dichiara, non si può sapere che stato descrive.
    strumento = Path(__file__).resolve()
    try:
        strumento_sha = hashlib.sha256(strumento.read_bytes()).hexdigest()
    except Exception:
        strumento_sha = None

    rapporto = {
        "protocollo": "kora-diagnosi-tipografia/1",
        "modalita": "sola lettura (mode=ro): nessun progetto modificato, nessun file scritto nei dati",
        "versione_diagnosi": "3.7.5.3",
        "strumento_file": str(strumento),
        "strumento_sha256": strumento_sha,
        "interprete": sys.executable,
        "pythonpath_primo": (sys.path[0] if sys.path else None),
        "cartella_codice": str(args.cartella) if args.cartella else None,
        "versione_codice": versione_codice,
        "database": str(db),
        "integrity_check": integrita,
        "sha256_database_prima": impronta_prima,
        "sha256_database_dopo": sha_file(db),
        "progetti": progetti,
        "riepilogo": {
            "progetti": len(progetti),
            "regola_da_reimportare": "perdita_effettiva > 0",
            "testi_senza_stile": sum(p["testi_senza_stile"] for p in progetti),
            "classificazione": {
                categoria: sum(
                    (p.get("classificazione_testi") or {}).get(categoria, 0) for p in progetti
                )
                for categoria in ("perdita_effettiva", "stile_ereditato", "assenza_intenzionale", "non_verificabile")
            },
            "verdetto": (
                "da reimportare"
                if any(p["reimport_consigliato"] for p in progetti)
                else "tipografia a posto (nessuna perdita effettiva di stile)"
            ),
            "da_reimportare": [
                {
                    "id": p["id"],
                    "titolo": p["titolo"],
                    "importati_senza_stile": p["importati_senza_stile"],
                    "testi_dichiarati_non_canonici": p["testi_dichiarati_non_canonici"],
                    "classificazione": p["classificazione_progetto"],
                    "classificazione_testi": p["classificazione_testi"],
                }
                for p in progetti
                if p["reimport_consigliato"]
            ],
            "nota": (
                "il difetto D1 (importazione che perdeva lo stile) è corretto solo per le "
                "importazioni fatte dalla 3.7.5.1 in poi: un progetto importato prima "
                "conserva elementi con stile vuoto, e il JSON va reimportato per riavere "
                "gli stili dichiarati"
            ),
        },
        "confronto_json": confronto,
    }
    if rapporto["sha256_database_prima"] != rapporto["sha256_database_dopo"]:
        rapporto["avviso"] = "il database è cambiato durante la diagnosi: qualcosa scrive mentre si legge"

    testo = json.dumps(rapporto, indent=2, ensure_ascii=False)
    if args.out:
        destinazione = args.out.expanduser()
        destinazione.parent.mkdir(parents=True, exist_ok=True)
        destinazione.write_text(testo + "\n", encoding="utf-8")

    print(f"progetti: {len(progetti)} · database {impronta_prima[:16]}… (sola lettura)")
    for p in progetti:
        segno = "da reimportare" if p["reimport_consigliato"] else "non da reimportare"
        print(
            f"   · {p['id']} · {p['titolo']} · rev {p['revisione']} · "
            f"testi {p['testi']} (con stile {p['testi_con_stile']}, senza stile {p['testi_senza_stile']}) · "
            f"classificazione: {p['classificazione_progetto']} ({p['classificazione_nota']}) · {segno}"
        )
    if confronto:
        if confronto.get("errore"):
            print(f"   confronto JSON: {confronto['errore']}")
        else:
            print(
                f"   confronto JSON: {confronto['testi_nel_file']} testi dichiarati · "
                f"{confronto['testi_con_campi_di_stile']} con campi di stile"
            )
    if args.out:
        print(f"   rapporto: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
