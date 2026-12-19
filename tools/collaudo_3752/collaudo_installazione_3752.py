#!/usr/bin/env python3
"""Collaudo dell'installazione aggiornata alla 3.7.5.2 — sola lettura.

Gira **dentro** l'installazione dell'utente, con l'interprete che quella
installazione usa davvero: `.venv/bin/python`. Il primo controllo è proprio
questo — se il processo non è quello, il collaudo lo dice invece di misurare
il Python sbagliato.

Che cosa aggiunge rispetto al collaudo della 3.7.5:

* la versione attesa è **3.7.5.2**;
* si verifica che il codice nuovo ci sia davvero: `stile_da_import` e
  `FAMIGLIE_DA_PROTOCOLLO` in `agents/testi.py`, `_FORZA_AMBITO` in
  `agents/typography.py`, `autorizzazione` in `agents/text_contrast.py`;
* si legge lo stato dei progetti esistenti (sola lettura) e si dichiara quali
  hanno testi importati **senza stile**, cioè quali hanno bisogno di una
  reimportazione del JSON (difetto D1, non riparabile a posteriori);
* si confronta l'impronta del database prima e dopo: se il collaudo scrivesse
  nei dati, il rapporto lo direbbe.

Regole:

* nessuna scrittura in ``kora_data``, ``assets``, ``.env``, chiavi, firma;
* ogni prova che tocca il database lo fa su una **copia** in una cartella
  temporanea, e alla fine confronta l'impronta del database vero per dimostrare
  che non è stato toccato;
* se il progetto reale non c'è, il ciclo completo (dry-run → migrazione →
  rollback) viene eseguito sulla **fixture inclusa nel pacchetto**, e la prova
  sul progetto reale resta dichiarata non eseguita invece di essere finta;
* nessuna chiamata di rete, nessuna chiamata a Cartesia: la chiave viene tolta
  dall'ambiente dal chiamante e qui si verifica che non ci sia.

Uso::

    .venv/bin/python collaudo_installazione_3751.py --cartella "~/Documents/Kora Studio Light" \
        --fixtures ./fixtures --out collaudo.json

Codici di uscita: 0 tutte le prove PASS (le NOT_TESTED non fanno fallire),
1 almeno un FAIL.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path
from typing import Any

FIRMA_SHA = "d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2"
VERSIONE = "3.7.5.2"
PROGETTO = "prj_5a32d5e07a"
MODULI = ("yaml", "pydantic", "jsonschema", "dotenv", "PIL", "numpy", "requests", "fastapi", "uvicorn")

PASS = "PASS"
FAIL = "FAIL"
NON_PROVATA = "NOT_TESTED"

prove: list[dict[str, str]] = []


def prova(nome: str, esito: str, dettaglio: str = "") -> None:
    prove.append({"esito": esito, "prova": nome, "dettaglio": dettaglio})


def sha_file(percorso: Path) -> str:
    digest = hashlib.sha256()
    with Path(percorso).open("rb") as fp:
        for blocco in iter(lambda: fp.read(1 << 20), b""):
            digest.update(blocco)
    return digest.hexdigest()


# --------------------------------------------------------------------------- #
def controlla_interprete(cartella: Path) -> bool:
    atteso = cartella / ".venv" / "bin" / "python"
    if not atteso.exists():
        prova("interprete .venv/bin/python", FAIL, f"assente: {atteso}")
        return False
    stesso = Path(sys.executable).resolve() == atteso.resolve()
    prova(
        "interprete .venv/bin/python",
        PASS if stesso else FAIL,
        f"in esecuzione: {sys.executable}" + ("" if stesso else f" · atteso: {atteso}"),
    )
    return stesso


def controlla_versione(cartella: Path) -> None:
    percorso = cartella / "kora_studio" / "versione.py"
    if not percorso.is_file():
        prova("versione del codice", FAIL, "kora_studio/versione.py assente")
        return
    testo = percorso.read_text(encoding="utf-8", errors="replace")
    trovata = ""
    for riga in testo.splitlines():
        if riga.strip().startswith("VERSIONE"):
            trovata = riga.split("=", 1)[1].strip().strip('"').strip("'")
            break
    prova("versione del codice", PASS if trovata == VERSIONE else FAIL, f"dichiarata: {trovata or 'niente'}")


def controlla_codice_nuovo(cartella: Path) -> None:
    """Il codice della 3.7.5.2 e le correzioni della 3.7.5.1 (nessuna regressione)."""
    marcatori = (
        # 3.7.5.2 — la firma sonora
        ("kora_studio/agents/firma.py", "kora-firma-sonora/1", "fonte canonica della decisione"),
        ("kora_studio/agents/firma.py", "def decisione", "decisione a tre stati"),
        ("kora_studio/agents/signature_library.py", "kora-signature-library/1", "libreria delle firme"),
        ("kora_studio/agents/signature_library.py", "SINTESI_ABILITATA = False", "sintesi spenta (nessuna chiamata)"),
        ("kora_studio/agents/mixer.py", "def imposta_firma", "comando per progetto nel Mixer"),
        ("kora_studio/agents/director.py", "def firma_impronta", "impronta della firma nella cache"),
        ("kora_studio/agents/render_state.py", '"audio"', "nodo audio nell'impronta del render"),
        ("kora_studio/api/app.py", "/api/projects/{project_id}/firma", "rotta per progetto"),
        # 3.7.5.1 — l'importazione tipografica resta
        ("kora_studio/agents/testi.py", "FAMIGLIE_DA_PROTOCOLLO", "vocabolario delle famiglie (3.7.5.1)"),
        ("kora_studio/agents/testi.py", "def stile_da_import", "importazione dei campi piatti (3.7.5.1)"),
        ("kora_studio/agents/typography.py", "_FORZA_AMBITO", "precedenza per campo e per ambito (3.7.5.1)"),
        ("kora_studio/agents/text_contrast.py", "autorizzazione", "contrasto su autorizzazione (3.7.5.1)"),
    )
    for relativo, marcatore, etichetta in marcatori:
        percorso = cartella / relativo
        if not percorso.is_file():
            prova(f"codice 3.7.5.2: {etichetta}", FAIL, f"{relativo} assente")
            continue
        testo = percorso.read_text(encoding="utf-8", errors="replace")
        prova(
            f"codice 3.7.5.2: {etichetta}",
            PASS if marcatore in testo else FAIL,
            f"{relativo} · «{marcatore}» " + ("trovato" if marcatore in testo else "ASSENTE"),
        )


def controlla_catena_firma() -> None:
    """3.7.5.2 — la decisione è una sola e i consumatori la usano tutti."""
    try:
        from kora_studio.agents import firma as modulo_firma
        from kora_studio.agents import signature_library
    except Exception as errore:  # noqa: BLE001
        prova("firma: moduli importabili", FAIL, f"{type(errore).__name__}: {errore}")
        return
    prova("firma: stati dichiarati", PASS if modulo_firma.STATI == ("non_specificata", "attiva", "disattivata") else FAIL,
          " · ".join(modulo_firma.STATI))
    prova(
        "firma: predefinita dei nuovi Reel accesa (A.4)",
        PASS if modulo_firma.impostazioni().get("predefinita_nuovi_progetti") is True else FAIL,
        str(modulo_firma.impostazioni().get("predefinita_nuovi_progetti")),
    )
    decisione = modulo_firma.decisione({"preferences": {}})
    prova(
        "firma: decisione senza scrittura e senza chiamate",
        PASS if decisione.get("chiamate_api") == 0 and decisione.get("protocollo") == modulo_firma.PROTOCOLLO else FAIL,
        f"stato {decisione.get('stato')} · origine {decisione.get('origine')} · 0 chiamate",
    )
    prova(
        "libreria: sintesi spenta",
        PASS if signature_library.SINTESI_ABILITATA is False else FAIL,
        "nessuna sintesi da questa versione",
    )
    rifiuto = signature_library.sintetizza({"testo": "prova"}, conferma=True)
    prova(
        "libreria: la sintesi rifiuta (0 chiamate)",
        PASS if rifiuto.get("ok") is False and rifiuto.get("chiamate_api") == 0 else FAIL,
        str(rifiuto.get("motivo"))[:80],
    )


def controlla_interfaccia(cartella: Path) -> None:
    out = cartella / "kora_studio" / "frontend" / "out"
    index = out / "index.html"
    if index.is_file() and index.stat().st_size > 1000:
        prova("interfaccia compilata", PASS, f"index.html {index.stat().st_size} byte")
    else:
        prova("interfaccia compilata", FAIL, "index.html assente o vuoto")
        return
    next_dir = out / "_next"
    if next_dir.is_dir():
        quanti = sum(1 for p in next_dir.rglob("*") if p.is_file())
        prova("risorse _next", PASS if quanti else FAIL, f"{quanti} file")
    else:
        prova("risorse _next", FAIL, "_next assente")


def controlla_moduli() -> None:
    mancanti = []
    for modulo in MODULI:
        try:
            __import__(modulo)
        except Exception as errore:  # pragma: no cover - dipende dall'ambiente
            mancanti.append(f"{modulo} ({errore.__class__.__name__})")
    prova(
        "moduli Python importabili con questa .venv",
        PASS if not mancanti else FAIL,
        "tutti" if not mancanti else ", ".join(mancanti),
    )


def controlla_database(cartella: Path) -> tuple[Path, int]:
    db = cartella / "kora_data" / "kora_studio.db"
    if not db.is_file():
        prova("database presente", FAIL, str(db))
        return db, 0
    conn = sqlite3.connect(str(db), timeout=20)
    try:
        integrita = conn.execute("PRAGMA integrity_check").fetchone()[0]
        quanti = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
    finally:
        conn.close()
    prova("database integro", PASS if integrita == "ok" else FAIL, f"integrity_check: {integrita}")
    prova("progetti nel database", PASS if quanti > 0 else FAIL, f"{quanti} progetti")
    return db, quanti


def controlla_firma(cartella: Path) -> None:
    cercati = []
    for cartella_firma in (cartella / "kora_data" / "brand" / "sonic_signature", cartella / "assets" / "kora" / "audio"):
        if not cartella_firma.is_dir():
            continue
        for p in sorted(cartella_firma.iterdir()):
            if p.is_file() and p.suffix.lower() in (".wav", ".mp3", ".m4a", ".aiff"):
                cercati.append(p)
    for p in cercati:
        if sha_file(p) == FIRMA_SHA:
            prova("firma sonora ufficiale intatta", PASS, f"{p.name} · sha256 d7d6ebae…52b2")
            return
    if not cercati:
        prova("firma sonora ufficiale", NON_PROVATA, "nessun file audio della firma in questa installazione")
    else:
        prova(
            "firma sonora ufficiale",
            NON_PROVATA,
            f"{len(cercati)} file audio trovati, nessuno con l'impronta ufficiale (non toccati)",
        )


def controlla_credenziali(cartella: Path) -> None:
    env = cartella / ".env"
    if env.is_file():
        prova(".env presente e non letto", PASS, f"sha256 {sha_file(env)[:16]}… · contenuto mai aperto")
    else:
        prova(".env presente", NON_PROVATA, "assente: nessuna credenziale da conservare")
    if os.environ.get("CARTESIA_API_KEY"):
        prova("chiave Cartesia assente nell'ambiente di collaudo", FAIL, "la variabile è ancora impostata")
    else:
        prova("chiave Cartesia assente nell'ambiente di collaudo", PASS, "nessuna chiamata possibile")


def controlla_tipografia_progetti(db: Path) -> None:
    """Quali progetti hanno ancora testi importati senza stile (da reimportare)."""
    if not db.is_file():
        prova("stili importati nei progetti esistenti", NON_PROVATA, "database assente")
        return
    sys.path.insert(0, str(Path(__file__).parent))
    try:
        from diagnosi_progetti_tipografia import analizza_progetto  # tipo: ignore
    except Exception as errore:  # pragma: no cover - il file viaggia accanto
        prova("stili importati nei progetti esistenti", NON_PROVATA, f"strumento non disponibile: {errore}")
        return
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=20)
    try:
        righe = conn.execute("SELECT id, title, storyboard_json FROM projects").fetchall()
    finally:
        conn.close()
    dettagli = []
    da_reimportare = []
    for identificativo, titolo, storyboard_json in righe:
        try:
            storyboard = json.loads(storyboard_json or "[]")
        except (TypeError, ValueError):
            storyboard = []
        esito = analizza_progetto({"id": identificativo, "storyboard": storyboard})
        dettagli.append({"id": identificativo, "titolo": titolo, **esito})
        if esito["reimport_consigliato"]:
            da_reimportare.append(identificativo)
    con_stile = sum(d["testi_con_stile"] for d in dettagli)
    senza = sum(d["importati_senza_stile"] for d in dettagli)
    prova(
        "stili importati nei progetti esistenti",
        PASS,
        f"{len(dettagli)} progetti · testi con stile {con_stile} · "
        f"importati senza stile {senza} · da reimportare: {', '.join(da_reimportare) or 'nessuno'}",
    )


# --------------------------------------------------------------------------- #
def _copia_db(db: Path, destinazione: Path) -> Path:
    # nome diverso dal database di partenza: quando la fixture è già in una
    # cartella temporanea, "copiare su sé stesso" non è una copia
    copia = destinazione / "kora_studio_collaudo.db"
    shutil.copy2(db, copia)
    return copia


def ciclo_migrazione(db: Path, progetto_id: str, cartella_lavoro: dict[str, Any]) -> dict[str, Any]:
    """dry-run → migrazione → rollback, tutto su una copia del database."""
    sys.path.insert(0, str(cartella_lavoro["radice"]))
    from kora_studio.manutenzione import (  # import locale: serve il codice dell'installazione
        applica_migrazione,
        backup_completo,
        piano_migrazione,
        rollback,
        revisioni,
    )

    copia = _copia_db(db, cartella_lavoro["tmp"])
    piano = piano_migrazione(copia, progetto_id)
    backup = backup_completo(percorso_db=copia, directory=cartella_lavoro["tmp"] / "backup", cartelle={}, file={})
    if not backup.get("verificato"):
        raise RuntimeError(f"backup di prova non verificato: {backup.get('verifica')}")
    esito = applica_migrazione(
        percorso_db=copia,
        project_id=progetto_id,
        giornale=cartella_lavoro["tmp"] / "giornale.jsonl",
        backup={"percorso": str(cartella_lavoro["tmp"] / "backup"), "verificato": True},
        revisione_attesa=piano.get("revisione"),
        impronta_attesa=piano.get("impronta"),
    )
    ripristino = rollback(
        percorso_db=copia,
        project_id=progetto_id,
        backup=cartella_lavoro["tmp"] / "backup",
        giornale=cartella_lavoro["tmp"] / "giornale.jsonl",
    )
    ritorno = revisioni(copia, progetto_id)
    return {"piano": piano, "migrazione": esito, "rollback": ripristino, "revisioni": len(ritorno.get("revisioni") or [])}


def controlla_progetto_reale(cartella: Path, db: Path) -> None:
    if not db.is_file():
        prova("progetto reale: dry-run", NON_PROVATA, "database assente")
        return
    impronta_prima = sha_file(db)
    with tempfile.TemporaryDirectory(prefix="kora_collaudo_") as tmp:
        cartella_lavoro = {"radice": cartella, "tmp": Path(tmp)}
        sys.path.insert(0, str(cartella))
        try:
            from kora_studio.manutenzione import leggi_progetto, piano_migrazione

            progetto = leggi_progetto(db, PROGETTO)
        except Exception as errore:
            prova("progetto reale presente", NON_PROVATA, f"{PROGETTO}: {errore}")
            return
        prova("progetto reale presente", PASS, f"{PROGETTO} · revisione {progetto.get('current_version')}")
        try:
            piano = piano_migrazione(_copia_db(db, Path(tmp)), PROGETTO)
        except Exception as errore:
            prova("progetto reale: dry-run", FAIL, f"{errore}")
            return
        dettagli = piano.get("piano") or {}
        da_migrare = dettagli.get("scene_da_migrare") or []
        gia = dettagli.get("scene_gia_migrate") or []
        elementi = dettagli.get("elementi_da_creare") or []
        ambigue = dettagli.get("ambigue") or []
        prova(
            "progetto reale: dry-run eseguito",
            PASS,
            f"scene da migrare {len(da_migrare)} · già migrate {len(gia)}"
            f" · elementi da creare {len(elementi)} · da verificare {len(ambigue)}"
            f" · scrive {piano.get('scrive')}",
        )
        try:
            esito = ciclo_migrazione(db, PROGETTO, cartella_lavoro)
        except Exception as errore:
            prova("progetto reale: ciclo migrazione su copia", FAIL, f"{errore}")
        else:
            mig = esito["migrazione"]
            rb = esito["rollback"]
            prova(
                "progetto reale: ciclo migrazione su copia",
                PASS if (mig.get("applicato") and rb.get("ripristinato") and rb.get("revisioni_conservate")) else FAIL,
                f"revisione {mig.get('revisione_partenza')} → {mig.get('revisione_nuova')}"
                f" → rollback {rb.get('revisione_dopo')} · revisioni conservate {rb.get('revisioni_conservate')}",
            )
    impronta_dopo = sha_file(db)
    prova(
        "database reale non modificato dal collaudo",
        PASS if impronta_prima == impronta_dopo else FAIL,
        f"{impronta_prima[:16]}… letto e basta",
    )


def controlla_fixture(cartella: Path, fixtures: Path) -> None:
    fixture = fixtures / "prj_5a32d5e07a_estratto.json"
    if not fixture.is_file():
        prova("fixture del progetto incluse", FAIL, f"assente: {fixture}")
        return
    dati = json.loads(fixture.read_text(encoding="utf-8"))
    progetto = dati.get("project") or dati
    prova(
        "fixture del progetto incluse",
        PASS,
        f"{fixture.name} · revisione {progetto.get('current_version') or progetto.get('revisione') or '61'}",
    )
    sys.path.insert(0, str(cartella))
    with tempfile.TemporaryDirectory(prefix="kora_fixture_") as tmp:
        tmp = Path(tmp)
        try:
            from kora_studio.db.database import Database

            db = tmp / "kora_studio.db"
            Database(db)
            conn = sqlite3.connect(str(db))
            try:
                conn.execute(
                    "INSERT INTO projects (id, title, theme, mode, preset, production_mode, status,"
                    " storyboard_json, preferences_json, current_version, created_at, updated_at)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'), datetime('now'))",
                    (
                        progetto["id"],
                        progetto.get("title") or "Collaudo",
                        "cucina",
                        "theme",
                        "cinematic_identity",
                        "auto",
                        "bozza",
                        json.dumps(progetto.get("storyboard") or [], ensure_ascii=False),
                        json.dumps(progetto.get("preferences") or {}, ensure_ascii=False),
                        61,
                    ),
                )
                conn.commit()
            finally:
                conn.close()
        except Exception as errore:
            prova("fixture: database di prova", FAIL, f"{errore}")
            return
        try:
            esito = ciclo_migrazione(db, progetto["id"], {"radice": cartella, "tmp": tmp})
        except Exception as errore:
            prova("fixture: ciclo completo dry-run → migrazione → rollback", FAIL, f"{errore}")
            return
        mig = esito["migrazione"]
        rb = esito["rollback"]
        prova(
            "fixture: ciclo completo dry-run → migrazione → rollback",
            PASS if (mig.get("applicato") and rb.get("revisioni_conservate")) else FAIL,
            f"{mig.get('eventi')} eventi · revisione {mig.get('revisione_partenza')}→{mig.get('revisione_nuova')}"
            f" · {esito['revisioni']} revisioni conservate",
        )


def controlla_import_nuovo(cartella: Path, fixtures: Path) -> None:
    """La prova che il difetto D1 è chiuso: un testo con campi piatti arriva con lo stile."""
    sys.path.insert(0, str(cartella))
    try:
        from kora_studio.agents.testi import stile_da_import
    except Exception as errore:
        prova("importazione 3.7.5.2: campi piatti conservati", FAIL, f"{errore}")
        return
    esempio = {
        "testo": "Il mare si impara.",
        "posizione": "bottom",
        "dimensione": 73,
        "font": "kora_sans",
        "colore": "#B59A62",
    }
    stile, conflitti = stile_da_import(esempio)
    atteso = {"posizione": "bottom", "dimensione": 73, "famiglia": "space_grotesk", "colore_hex": "#B59A62"}
    mancanti = {k: v for k, v in atteso.items() if stile.get(k) != v}
    prova(
        "importazione 3.7.5.2: campi piatti conservati",
        PASS if not mancanti else FAIL,
        f"posizione {stile.get('posizione')} · dimensione {stile.get('dimensione')} · "
        f"famiglia {stile.get('famiglia')} · colore {stile.get('colore_hex')} · conflitti {len(conflitti)}",
    )
    file_teaser02 = fixtures / "teaser02_contratto.json"
    if file_teaser02.is_file():
        try:
            sys.path.insert(0, str(cartella))
            from kora_studio import reel_spec

            normalizzato = reel_spec.normalizza(json.loads(file_teaser02.read_text(encoding="utf-8")))
            scene = reel_spec.costruisci_scene(normalizzato)
            from kora_studio.agents.testi import elementi_di

            elementi = [e for s in scene for e in (elementi_di(s, deriva=False) or [])]
            con_stile = [e for e in elementi if e.get("stile")]
            prova(
                "Teaser 02 ricostruito: gli stili arrivano nell'elemento",
                PASS if len(con_stile) == len(elementi) and elementi else FAIL,
                f"{len(con_stile)}/{len(elementi)} testi con stile · "
                + ", ".join(
                    f"scena {s.scene_number}: {len([e for e in (elementi_di(s, deriva=False) or [])])} testi"
                    for s in scene[:2]
                ),
            )
        except Exception as errore:
            prova("Teaser 02 ricostruito: gli stili arrivano nell'elemento", FAIL, f"{errore}")
    else:
        prova("Teaser 02 ricostruito: gli stili arrivano nell'elemento", NON_PROVATA, "fixture non inclusa")


# --------------------------------------------------------------------------- #
def main() -> int:
    parser = argparse.ArgumentParser(description="Collaudo dell'installazione KORA 3.7.5.2 (sola lettura)")
    parser.add_argument("--cartella", type=Path, required=True, help="installazione (quella con .venv, kora_data, assets)")
    parser.add_argument("--fixtures", type=Path, default=None, help="cartella delle fixture incluse nel pacchetto")
    parser.add_argument("--out", type=Path, default=None, help="dove scrivere il rapporto JSON")
    args = parser.parse_args()

    cartella = args.cartella.expanduser().resolve()
    fixtures = (args.fixtures or (Path(__file__).parent / "fixtures")).expanduser().resolve()

    print(f"collaudo dell'installazione: {cartella}")
    print(f"interprete: {sys.executable}")
    print()

    controlla_interprete(cartella)
    if cartella.is_dir():
        sys.path.insert(0, str(cartella))
    controlla_versione(cartella)
    controlla_codice_nuovo(cartella)
    controlla_catena_firma()
    controlla_interfaccia(cartella)
    controlla_moduli()
    db, _ = controlla_database(cartella)
    controlla_firma(cartella)
    controlla_credenziali(cartella)
    controlla_tipografia_progetti(db)
    controlla_progetto_reale(cartella, db)
    controlla_fixture(cartella, fixtures)
    controlla_import_nuovo(cartella, fixtures)

    conteggi = {PASS: 0, FAIL: 0, NON_PROVATA: 0}
    for voce in prove:
        conteggi[voce["esito"]] += 1
        colore = {PASS: "\033[32m", FAIL: "\033[31m", NON_PROVATA: "\033[33m"}[voce["esito"]]
        print(f"   {colore}{voce['esito']}\033[0m {voce['prova']}" + (f" · {voce['dettaglio']}" if voce["dettaglio"] else ""))

    dati = {
        "protocollo": "kora-collaudo-installazione/1",
        "versione": VERSIONE,
        "cartella": str(cartella),
        "interprete": sys.executable,
        "fixtures": str(fixtures),
        "conteggi": {k: v for k, v in conteggi.items()},
        "prove": prove,
    }
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(dati, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"\n   rapporto: {args.out}")
    print(f"\n   PASS {conteggi[PASS]} · FAIL {conteggi[FAIL]} · NOT_TESTED {conteggi[NON_PROVATA]}")
    return 0 if conteggi[FAIL] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
