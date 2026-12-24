#!/usr/bin/env python3
"""Audit diagnostico pre-rollback per le evidenze RC5.1 già presenti.

Questo comando NON rende, NON reinstalla, NON esegue rollback e NON chiama
provider esterni. Legge il render JSON, copia i database con SQLite backup e
avvia soltanto l'analizzatore per stadi e, se presenti, la diagnostica firma.

Esempi dei campi attesi nel render JSON: ``progetto_originale``,
``contesto.copia``, ``contesto.job.id`` e, facoltativo, ``contesto.output_video_path``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

PROTOCOLLO = "kora-audit-pre-rollback/1"
STRUMENTI = Path(__file__).resolve().parent
NOME_CREDENZIALE = re.compile(
    r"(?:API[_-]?KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|ACCESS[_-]?KEY|"
    r"MASTER[_-]?KEY|PRIVATE[_-]?KEY|SESSION[_-]?KEY|SIGNING[_-]?KEY|ENCRYPTION[_-]?KEY)",
    re.I,
)


class Esiti:
    def __init__(self) -> None:
        self.voci: list[dict] = []

    def aggiungi(self, stato: str, prova: str, dettaglio: str = "", fonte: str = "") -> None:
        self.voci.append({"stato": stato, "prova": prova, "dettaglio": dettaglio, "fonte": fonte})
        print(f"  {stato} {prova}{' — ' + dettaglio if dettaglio else ''}")

    def conteggi(self) -> dict:
        return {
            stato: sum(voce["stato"] == stato for voce in self.voci)
            for stato in ("PASS", "FAIL", "WARN", "NOT_TESTED")
        }


def sha256(percorso: Path) -> str:
    impronta = hashlib.sha256()
    with percorso.open("rb") as maniglia:
        for blocco in iter(lambda: maniglia.read(1 << 20), b""):
            impronta.update(blocco)
    return impronta.hexdigest()


def impronte_db(percorso: Path) -> dict:
    """Impronte main/WAL/SHM: il DB principale da solo non sarebbe sufficiente."""
    risultato = {}
    for suffisso in ("", "-wal", "-shm"):
        candidato = Path(str(percorso) + suffisso)
        if candidato.is_file():
            risultato[candidato.name] = sha256(candidato)
    return risultato


def _copia_db(sorgente: Path, destinazione: Path, sidecar: Path) -> dict:
    """Copia coerente tramite l'API SQLite, senza aprire il sorgente in scrittura."""
    if not sorgente.is_file():
        raise FileNotFoundError(str(sorgente))
    destinazione.parent.mkdir(parents=True, exist_ok=True)
    sidecar.mkdir(parents=True, exist_ok=True)
    if destinazione.exists():
        destinazione.unlink()
    uri = f"file:{sorgente.resolve()}?mode=ro"
    origine = sqlite3.connect(uri, uri=True, timeout=30)
    copia = sqlite3.connect(str(destinazione), timeout=30)
    try:
        integrita = origine.execute("PRAGMA integrity_check").fetchone()[0]
        origine.backup(copia)
        integrita_copia = copia.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        copia.close()
        origine.close()
    sidecar_copiati = []
    for suffisso in ("-wal", "-shm"):
        candidato = Path(str(sorgente) + suffisso)
        if candidato.is_file():
            destino = sidecar / candidato.name
            shutil.copy2(candidato, destino)
            sidecar_copiati.append(str(destino))
    return {
        "file": str(destinazione), "integrita": integrita_copia,
        "integrita_sorgente": integrita, "sidecar": sidecar_copiati,
    }


def _leggi_progetto(db: Path, progetto: str) -> dict | None:
    connessione = sqlite3.connect(f"file:{db.resolve()}?mode=ro", uri=True, timeout=30)
    connessione.row_factory = sqlite3.Row
    try:
        riga = connessione.execute("SELECT * FROM projects WHERE id = ?", (progetto,)).fetchone()
        return dict(riga) if riga else None
    finally:
        connessione.close()


def _json(path: Path) -> dict:
    try:
        dati = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}
    return dati if isinstance(dati, dict) else {}


def _contesto_pubblico(contesto: dict) -> dict:
    """Conserva solo campi necessari alle letture, mai messaggi o segreti."""
    consentiti = {
        "copia", "progetto_copia", "progetto_originale", "cartella_progetto",
        "output_video_path", "mp4", "db", "db_originale", "installazione",
        "installazione_originale",
    }
    pubblico = {chiave: contesto[chiave] for chiave in consentiti if chiave in contesto}
    misure = contesto.get("misure")
    if isinstance(misure, dict):
        campi = {
            "file", "byte", "fotogrammi", "fps", "durata_video", "durata_audio",
            "larghezza", "altezza", "video_stream", "audio_stream", "codec_video", "codec_audio",
        }
        pubblico["misure"] = {chiave: misure[chiave] for chiave in campi if chiave in misure}
    return pubblico


def _identita_render(dati: dict, progetto: str, job: str, canonico: str) -> dict:
    contesto = dati.get("contesto") if isinstance(dati.get("contesto"), dict) else {}
    originale = dati.get("progetto_originale") or contesto.get("progetto_originale") or ""
    duplicato = (
        contesto.get("copia") or contesto.get("progetto_copia")
        or dati.get("progetto_copia") or dati.get("duplicato") or ""
    )
    lavoro = contesto.get("job") if isinstance(contesto.get("job"), dict) else {}
    if not lavoro and isinstance(dati.get("job"), dict):
        lavoro = dati["job"]
    job_id = lavoro.get("id") or dati.get("job_id") or ""
    lavoro_pubblico = {
        chiave: lavoro[chiave]
        for chiave in ("id", "state", "intervention_reason", "rilevato_nel_json")
        if chiave in lavoro
    }
    return {
        "originale": str(originale), "duplicato": str(duplicato),
        "job": lavoro_pubblico, "job_id": str(job_id), "contesto": _contesto_pubblico(contesto),
        "identita_coerente": bool(
            originale == canonico
            and duplicato == progetto
            and job_id == job
        ),
    }


def _ambiente_diagnostico() -> dict:
    ambiente = {
        chiave: valore for chiave, valore in os.environ.items()
        if not NOME_CREDENZIALE.search(chiave)
    }
    ambiente["KORA_COLLAUDO_OFFLINE"] = "1"
    for variabile in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        ambiente[variabile] = "http://127.0.0.1:9"
    ambiente["NO_PROXY"] = "127.0.0.1,localhost"
    return ambiente


def _esegui(comando: list[str], log: Path) -> tuple[int, dict]:
    try:
        processo = subprocess.run(
            comando, capture_output=True, text=True, timeout=600,
            env=_ambiente_diagnostico(), cwd=str(log.parent),
        )
        codice = processo.returncode
        stdout, stderr = processo.stdout or "", processo.stderr or ""
    except (OSError, subprocess.SubprocessError) as errore:
        codice = 127
        stdout, stderr = "", type(errore).__name__
    log.write_text(stdout + stderr, encoding="utf-8")
    return codice, {"stdout": stdout, "stderr": stderr}


def _aggiungi_report(esiti: Esiti, report: dict, prefisso: str) -> None:
    prove = report.get("prove") if isinstance(report.get("prove"), list) else []
    for voce in prove:
        if not isinstance(voce, dict):
            continue
        stato = voce.get("stato")
        if stato not in {"PASS", "FAIL", "WARN", "NOT_TESTED"}:
            continue
        esiti.aggiungi(
            stato, f"{prefisso} · {voce.get('prova', 'prova')}",
            str(voce.get("dettaglio", "")), str(voce.get("fonte", "")),
        )


def _scegli_mp4(argomenti, contesto_render: dict, cartella: Path, workdir: Path) -> tuple[Path | None, str]:
    if argomenti.mp4:
        return Path(argomenti.mp4).expanduser(), "opzione esplicita"
    misure = contesto_render.get("misure") if isinstance(contesto_render.get("misure"), dict) else {}
    dichiarato = (
        contesto_render.get("output_video_path") or misure.get("file")
        or contesto_render.get("mp4") or ""
    )
    if dichiarato:
        return Path(str(dichiarato)).expanduser(), "percorso dichiarato nel render JSON"
    if cartella.is_dir():
        candidati = sorted(p for p in cartella.glob("*.mp4") if p.is_file())
        if len(candidati) == 1:
            return candidati[0], "unico MP4 nella cartella del progetto"
    return workdir / "nessun_mp4_dichiarato.mp4", "nessun MP4 univocamente disponibile"


def _trova_asset(argomenti, installazione: Path, cartella: Path) -> Path | None:
    if argomenti.asset_firma:
        asset = Path(argomenti.asset_firma).expanduser()
        return asset if asset.is_file() else None
    candidati = []
    for base in (cartella, installazione / "kora_data"):
        if not base.is_dir():
            continue
        for percorso in base.rglob("*"):
            if not percorso.is_file() or percorso.suffix.lower() not in (".mp3", ".wav", ".m4a"):
                continue
            if any(parola in percorso.name.lower() for parola in ("firma", "signature", "sonic_signature")):
                candidati.append(percorso)
    return candidati[0] if len(candidati) == 1 else None


def _controlla_bash(args, python: str, workdir: Path, esiti: Esiti, contesto: dict) -> None:
    if not args.cartella_bash:
        return
    rapporto = workdir / "bash32.json"
    cartella_bash = Path(args.cartella_bash).expanduser().resolve()
    codice, risultato = _esegui(
        [python, str(STRUMENTI / "verifica_bash32_3753.py"), "--cartella", str(cartella_bash), "--json"],
        workdir / "log" / "bash32.log",
    )
    try:
        dati = json.loads(risultato["stdout"])
    except (ValueError, TypeError):
        dati = {}
    valido = isinstance(dati, dict) and isinstance(dati.get("file"), int) and dati["file"] > 0 and isinstance(dati.get("violazioni"), list)
    if codice == 0 and valido and not dati["violazioni"]:
        esiti.aggiungi("PASS", "Bash 3.2", f"{dati['file']} script · 0 violazioni", "verifica_bash32_3753.py")
    elif valido and dati["violazioni"]:
        esiti.aggiungi("FAIL", "Bash 3.2", str(dati["violazioni"]), "verifica_bash32_3753.py")
    else:
        esiti.aggiungi("NOT_TESTED", "Bash 3.2", f"strumento non concluso: exit {codice}", "verifica_bash32_3753.py")
    rapporto.write_text(json.dumps(dati, ensure_ascii=False), encoding="utf-8")
    contesto["rapporti"]["bash32"] = str(rapporto)


def _esegui_audit(args, esiti: Esiti, contesto: dict, workdir: Path) -> None:
    render_path = Path(args.render_json).expanduser()
    if not render_path.is_file():
        esiti.aggiungi("NOT_TESTED", "Evidenza del render", f"{render_path} assente")
        return
    render = _json(render_path)
    if not render:
        esiti.aggiungi("NOT_TESTED", "Evidenza del render", "JSON assente o non leggibile")
        return
    identita = _identita_render(render, args.progetto, args.job, args.progetto_canonico)
    contesto["identita"] = identita
    campi_identita = {
        "progetto_originale": identita["originale"],
        "progetto_duplicato": identita["duplicato"],
        "job": identita["job_id"],
    }
    mancanti = [nome for nome, valore in campi_identita.items() if not valore]
    if mancanti:
        esiti.aggiungi(
            "NOT_TESTED", "Identità progetto/job",
            "campi identità assenti: " + ", ".join(mancanti),
            str(render_path),
        )
        return
    if not identita["identita_coerente"]:
        esiti.aggiungi(
            "FAIL", "Identità progetto/job",
            f"attesi {args.progetto_canonico} → {args.progetto} / {args.job}; "
            f"letti {identita['originale']} → {identita['duplicato']} / {identita['job_id']}",
            str(render_path),
        )
        return
    esiti.aggiungi("PASS", "Identità progetto/job", f"{args.progetto_canonico} → {args.progetto} · {args.job}", str(render_path))

    installation = Path(args.installazione).expanduser().resolve()
    if not installation.is_dir():
        esiti.aggiungi("NOT_TESTED", "Cartella di analisi", f"{installation} non esiste")
        return
    db_sorgente = Path(args.db).expanduser().resolve()
    db_canonico_sorgente = Path(args.db_originale).expanduser().resolve() if args.db_originale else db_sorgente
    if not db_sorgente.is_file() or not db_canonico_sorgente.is_file():
        esiti.aggiungi("NOT_TESTED", "Database di evidenza", "una delle due sorgenti SQLite non esiste")
        return
    copie = workdir / "db"
    try:
        contesto["copia_db"] = _copia_db(db_sorgente, copie / "sessione.db", workdir / "sidecar" / "sessione")
        contesto["canonico_db"] = _copia_db(db_canonico_sorgente, copie / "originale.db", workdir / "sidecar" / "originale")
    except (OSError, sqlite3.Error) as errore:
        esiti.aggiungi("NOT_TESTED", "Backup SQLite", type(errore).__name__)
        return
    if contesto["copia_db"]["integrita"] != "ok" or contesto["canonico_db"]["integrita"] != "ok":
        esiti.aggiungi("FAIL", "Integrità dei backup SQLite", "integrity_check non ok")
        return
    esiti.aggiungi("PASS", "Backup SQLite delle evidenze", "copie coerenti; sorgenti aperte in sola lettura")

    contesto_render = identita["contesto"]
    cartella = (
        Path(args.cartella_progetto).expanduser() if args.cartella_progetto
        else Path(str(contesto_render.get("cartella_progetto") or installation / "kora_data" / "projects" / args.progetto))
    )
    mp4, fonte_mp4 = _scegli_mp4(args, contesto_render, cartella, workdir)
    contesto["mp4"] = {"file": str(mp4), "fonte": fonte_mp4, "presente": mp4.is_file()}
    if not mp4.is_file():
        esiti.aggiungi("NOT_TESTED", "MP4 dell'evidenza", f"{fonte_mp4}: {mp4}")

    analisi = workdir / "analisi_stadi.json"
    comando = [
        args.python,
        str(STRUMENTI / "analisi_stadi_3753.py"),
        "--installazione", str(installation),
        "--db", contesto["copia_db"]["file"],
        "--db-canonico", contesto["canonico_db"]["file"],
        "--progetto", args.progetto,
        "--progetto-canonico", args.progetto_canonico,
        "--render-json", str(render_path),
        "--cartella-progetto", str(cartella),
        "--mp4", str(mp4),
        "--out", str(analisi),
    ]
    codice, _ = _esegui(comando, workdir / "log" / "analisi_stadi.log")
    rapporto = _json(analisi)
    if not rapporto:
        esiti.aggiungi("NOT_TESTED", "Analisi per stadi", f"rapporto non prodotto: exit {codice}")
    else:
        _aggiungi_report(esiti, rapporto, "Analisi duplicato")
        contesto["rapporti"]["analisi_stadi"] = str(analisi)
        contesto["canonico"] = rapporto.get("contesto", {}).get("canonico", {})

    asset = _trova_asset(args, installation, cartella)
    if asset is None or not mp4.is_file():
        esiti.aggiungi("NOT_TESTED", "Firma udibile nel mix", "asset autentico o MP4 non disponibile")
    else:
        firma = workdir / "firma_diagnostica.json"
        codice, _ = _esegui(
            [args.python, str(STRUMENTI / "firma_diagnostica_3753.py"),
             "--asset", str(asset), "--mp4", str(mp4), "--progetto-cartella", str(cartella), "--out", str(firma)],
            workdir / "log" / "firma.log",
        )
        rapporto_firma = _json(firma)
        if rapporto_firma:
            _aggiungi_report(esiti, rapporto_firma, "Firma")
            contesto["rapporti"]["firma"] = str(firma)
        else:
            esiti.aggiungi("NOT_TESTED", "Firma udibile nel mix", f"rapporto non prodotto: exit {codice}")

    _controlla_bash(args, args.python, workdir, esiti, contesto)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit pre-rollback in sola lettura (RC5.2)")
    parser.add_argument("--installazione", required=True, help="cartella delle evidenze/installazione letta")
    parser.add_argument("--db", required=True, help="SQLite sorgente del duplicato, mai scritto")
    parser.add_argument("--db-originale", default="", help="SQLite canonico; default: stessa sorgente letta due volte")
    parser.add_argument("--render-json", required=True)
    parser.add_argument("--progetto", default="prj_62154ab84c")
    parser.add_argument("--job", default="job_6f0ec873a9")
    parser.add_argument("--progetto-canonico", default="prj_0614530f2c")
    parser.add_argument("--cartella-progetto", default="")
    parser.add_argument("--mp4", default="")
    parser.add_argument("--asset-firma", default="")
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--workdir", default="")
    parser.add_argument("--cartella-bash", default="")
    parser.add_argument("--out", default="")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if "/" in args.python:
        args.python = str(Path(args.python).expanduser().resolve())

    workdir = Path(args.workdir).expanduser().resolve() if args.workdir else Path(tempfile.mkdtemp(prefix="kora-audit-"))
    (workdir / "log").mkdir(parents=True, exist_ok=True)
    uscita = Path(args.out).expanduser() if args.out else workdir / "audit_pre_rollback.json"
    esiti = Esiti()
    sorgenti = [Path(args.db).expanduser().resolve()]
    if args.db_originale:
        sorgenti.append(Path(args.db_originale).expanduser().resolve())
    sorgenti = list(dict.fromkeys(sorgenti))
    prima = {str(path): impronte_db(path) for path in sorgenti if path.is_file()}
    contesto = {
        "workdir": str(workdir), "render_eseguito": False, "rollback_eseguito": False,
        "operazioni": ["lettura JSON", "backup SQLite", "analisi in sola lettura"],
        "rete": {"eseguita": False, "motivo": "nessuna sonda o provider esterno in questo comando"},
        "rapporti": {}, "impronte_originale_prima": prima,
    }

    def scrivi() -> int:
        conteggi = esiti.conteggi()
        if conteggi["FAIL"]:
            codice = 1
        elif conteggi["NOT_TESTED"]:
            codice = 2
        else:
            codice = 0
        rapporto = {
            "protocollo": PROTOCOLLO, "codice_uscita": codice, "conteggi": conteggi,
            "contesto": contesto, "prove": esiti.voci,
        }
        uscita.parent.mkdir(parents=True, exist_ok=True)
        uscita.write_text(json.dumps(rapporto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if args.json:
            print(json.dumps(rapporto, ensure_ascii=False, indent=2))
        print(f"  esiti: {conteggi}\n  rapporto: {uscita}")
        return codice

    try:
        _esegui_audit(args, esiti, contesto, workdir)
    except Exception as errore:  # noqa: BLE001 - il tipo, non il messaggio, entra nel report
        esiti.aggiungi("NOT_TESTED", "Audit non completato", type(errore).__name__)
    finally:
        for path in sorgenti:
            if not path.is_file():
                continue
            dopo = impronte_db(path)
            if prima.get(str(path)) == dopo:
                esiti.aggiungi("PASS", "Database originale invariato", path.name, "impronte main/WAL/SHM")
            else:
                esiti.aggiungi("FAIL", "Database originale modificato", path.name, "impronte main/WAL/SHM")
    return scrivi()


if __name__ == "__main__":
    sys.exit(main())
