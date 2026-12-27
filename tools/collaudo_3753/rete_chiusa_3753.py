#!/usr/bin/env python3
"""Verifica diagnostica della rete, senza considerare i proxy come una prova.

Il strumento non chiama provider esterni. Con ``--sonde`` su macOS usa soltanto
un server HTTP locale di controllo e la stessa sonda dentro ``sandbox-exec``.
Senza sonde, o su un sistema diverso da macOS, dichiara ``NOT_TESTED``.

Uso:
    python3 rete_chiusa_3753.py --installazione DIR [--sonde] --out FILE

Codici: 0 PASS · 1 FAIL · 2 NOT_TESTED/uso errato.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PROTOCOLLO = "kora-rete-chiusa/1"


class Esiti:
    def __init__(self) -> None:
        self.voci: list[dict] = []

    def aggiungi(self, stato: str, prova: str, dettaglio: str = "") -> None:
        self.voci.append({"stato": stato, "prova": prova, "dettaglio": dettaglio})
        print(f"  {stato} {prova}{' — ' + dettaglio if dettaglio else ''}")

    def conteggi(self) -> dict:
        return {
            stato: sum(voce["stato"] == stato for voce in self.voci)
            for stato in ("PASS", "FAIL", "WARN", "NOT_TESTED")
        }


def evalua_report(dati: object, installazione: Path | None = None) -> tuple[str, str]:
    """Un report è PASS solo con sonde complete, non con un flag o un proxy."""
    if not isinstance(dati, dict):
        return "NOT_TESTED", "rapporto non valido"
    if installazione is not None:
        dichiarato = dati.get("installazione")
        if not dichiarato or Path(str(dichiarato)).expanduser().resolve() != installazione.expanduser().resolve():
            return "NOT_TESTED", "il rapporto appartiene a un'altra installazione"
    prove = dati.get("prove") if isinstance(dati.get("prove"), list) else []
    stati = {
        voce.get("stato") for voce in prove
        if isinstance(voce, dict) and voce.get("stato") in {"PASS", "FAIL", "WARN", "NOT_TESTED"}
    }
    conteggi = dati.get("conteggi") if isinstance(dati.get("conteggi"), dict) else {}
    if "FAIL" in stati or conteggi.get("FAIL") or dati.get("codice_uscita") == 1:
        return "FAIL", "almeno una sonda ha fallito"
    if "NOT_TESTED" in stati or conteggi.get("NOT_TESTED") or dati.get("codice_uscita") == 2:
        return "NOT_TESTED", "almeno una sonda non è stata eseguita"
    if dati.get("sufficiente") is not True or dati.get("codice_uscita") != 0:
        return "NOT_TESTED", "il controllo locale e la sonda sandbox non sono entrambi sufficienti"
    pass_rete = [
        voce for voce in prove
        if isinstance(voce, dict) and voce.get("stato") == "PASS"
        and "rete" in str(voce.get("prova", "")).lower()
    ]
    if not pass_rete:
        return "NOT_TESTED", "nessuna prova di blocco della rete superata"
    return "PASS", f"{len(pass_rete)} prova/e di rete superata/e"


def _ambiente_senza_credenziali() -> tuple[dict, list[str]]:
    """Sottoprocesso senza credenziali né proxy: la prova è quella che vede.

    PYTHONPATH viene tolto anch'esso: la sonda importa solo moduli di libreria
    standard e deve comportarsi in modo deterministico. Restituisce anche i
    NOMI delle variabili rimosse (mai i valori) per il rapporto.
    """
    parole = ("API_KEY", "TOKEN", "SECRET", "PASSWORD", "MASTER_KEY", "PRIVATE_KEY")
    rimosse = [
        chiave for chiave in os.environ
        if any(parola in chiave.upper() for parola in parole)
    ]
    ambiente = {
        chiave: valore for chiave, valore in os.environ.items()
        if not any(parola in chiave.upper() for parola in parole) and chiave != "PYTHONPATH"
    }
    for variabile in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
        if variabile in ambiente:
            rimosse.append(variabile)
            ambiente.pop(variabile)
    if "PYTHONPATH" in os.environ:
        rimosse.append("PYTHONPATH")
    ambiente["KORA_COLLAUDO_OFFLINE"] = "1"
    return ambiente, sorted(set(rimosse))


def _richiesta_locale(url: str) -> bool:
    """Controllo fuori sandbox: solo 127.0.0.1, mai un provider esterno."""
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(url, timeout=3) as risposta:
            return risposta.status == 200 and risposta.read(16) == b"KORA_OK"
    except Exception:
        return False


_SONDA_SCRIPT = (
    "import sys, urllib.request\n"
    "op = urllib.request.build_opener(urllib.request.ProxyHandler({}))\n"
    "try:\n"
    "    with op.open(sys.argv[1], timeout=3) as risposta:\n"
    "        if risposta.read(16) != b'KORA_OK':\n"
    "            sys.exit(43)\n"
    "except Exception:\n"
    "    sys.exit(42)\n"
)

#: profili tentati in ordine; il primo che dà un esito INTERPRETABILE vince.
_PROFILI = [
    # minimo: nega tutto il traffico di rete, lascia il resto di default
    "(version 1) (deny network*)",
    # equivalente con allow default esplicito
    "(version 1) (allow default) (deny network*)",
    # variante con le singole operazioni di rete
    "(version 1) (allow default) (deny network-outbound) (deny network-inbound) (deny network-bind) (deny network-remote-connected)",
]


def _esegui_sonda(eseguibile: str, profilo: str, url: str, ambiente: dict) -> dict:
    """Un tentativo, descritto per intero: exit code e stderr completi."""
    try:
        processo = subprocess.run(
            ["sandbox-exec", "-p", profilo, eseguibile, "-c", _SONDA_SCRIPT, url],
            capture_output=True, text=True, timeout=15, env=ambiente,
        )
    except (OSError, subprocess.SubprocessError) as errore:
        return {"profilo": profilo, "exit": None, "stderr": f"sandbox-exec non eseguibile: {errore}",
                "stdout": "", "risultato": "non_eseguibile"}
    stderr = (processo.stderr or "").strip().replace("\n", " | ")
    if len(stderr) > 400:
        stderr = stderr[:400] + "…"
    if processo.returncode == 0:
        esito = "aperto"
    elif processo.returncode == 42:
        esito = "blocked"
    else:
        esito = "errore"
    return {"profilo": profilo, "exit": processo.returncode,
            "stderr": stderr or "(stderr vuoto)", "stdout": (processo.stdout or "").strip()[:200],
            "risultato": esito}


def _richiesta_sandbox(executable: str, url: str) -> tuple[str, str, list[dict], list[str]]:
    """blocked/aperto/errore + TUTTI i tentativi, con evidenza, mai un esito opaco.

    Se il primo profilo fallisce con un exit code non interpretabile (es. 71 =
    EX_OSERR: sandbox non applicabile dal contesto di esecuzione), si prova una
    sonda con profilo permissivo per capire se sandbox-exec funziona affatto
    su questa macchina. Esito «blocked» mostrato solo con prova positiva.
    """
    ambiente, rimosse = _ambiente_senza_credenziali()
    tentativi: list[dict] = []

    # tentativo 0: profilo permissivo banale — discrimina «sandbox-exec rotto»
    # da «il profilo deny è il problema»
    banale = _esegui_sonda(executable, "(version 1) (allow default)", url, ambiente)
    tentativi.append(banale)
    if banale["risultato"] == "non_eseguibile":
        return ("errore",
                f"sandbox-exec non disponibile o non eseguibile: {banale['stderr']}",
                tentativi, rimosse)
    if banale["risultato"] == "errore":
        # neppure un profilo che permette tutto riesce ad avviare il processo:
        # sandbox-exec non è applicabile in questo contesto (es. EX_OSERR).
        return ("errore",
                ("sandbox-exec non è applicabile in questo contesto di esecuzione: "
                 f"il profilo permissivo `(version 1) (allow default)` esce con {banale['exit']} "
                 f"({banale['stderr']}); l'isolamento di rete non è dimostrabile qui e non "
                 "viene dichiarato PASS"),
                tentativi, rimosse)

    for profilo in _PROFILI:
        tentativo = _esegui_sonda(executable, profilo, url, ambiente)
        tentativi.append(tentativo)
        if tentativo["risultato"] == "blocked":
            return "blocked", (f"la sonda sandbox non ha raggiunto il controllo locale "
                               f"(profilo `{profilo}`)"), tentativi, rimosse
        if tentativo["risultato"] == "aperto":
            return "aperto", (f"la sonda sandbox ha raggiunto il controllo locale: "
                              f"il profilo `{profilo}` NON blocca la rete"), tentativi, rimosse
        # errore non interpretabile: prova il prossimo profilo
    dettaglio = (
        "nessun profilo ha prodotto un esito interpretabile; ultimo tentativo: "
        f"exit {tentativi[-1]['exit']} · {tentativi[-1]['stderr']}"
    )
    return "errore", dettaglio, tentativi, rimosse


def esegui_sonde(installazione: Path, interprete: str) -> dict:
    """Confronta un controllo locale fuori sandbox con la stessa richiesta sandbox."""
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - API http.server
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"KORA_OK")

        def log_message(self, *_args) -> None:
            return

    try:
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    except OSError as errore:
        return {"sufficiente": False, "errore": f"server locale non avviabile: {errore}"}
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}/"
    try:
        controllo = _richiesta_locale(url)
        if not controllo:
            return {"sufficiente": False, "controllo": False, "motivo": "controllo locale fuori sandbox non riuscito"}
        stato, dettaglio, tentativi, rimosse = _richiesta_sandbox(interprete, url)
        return {
            "sufficiente": stato == "blocked",
            "controllo": True,
            "sandbox": stato,
            "dettaglio": dettaglio,
            "tentativi": tentativi,
            "variabili_rimosse": rimosse,
            "installazione": str(installazione),
        }
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verifica diagnostica della rete (RC5.2)")
    parser.add_argument("--installazione", required=True)
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--sonde", action="store_true", help="esegue solo sonde locali su macOS")
    parser.add_argument("--out", default="")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    installazione = Path(args.installazione).expanduser().resolve()
    esiti = Esiti()
    contesto = {
        "installazione": str(installazione),
        "meccanismo": "sandbox-exec" if args.sonde and sys.platform == "darwin" else None,
        "sufficiente": False,
        "proxy_presente": [k for k in ("HTTP_PROXY", "HTTPS_PROXY") if os.environ.get(k)],
        # C03 — nota su ciò che il meccanismo fa e non fa:
        "nota_meccanismo": (
            "il blocco di rete viene dimostrato solo dentro un processo sonda; il backend "
            "di KORA resta fuori dalla sandbox e usa 127.0.0.1: nessuna regola permanente "
            "viene installata nel sistema; PASS solo con prova positiva"
        ),
    }
    if not installazione.is_dir():
        esiti.aggiungi("NOT_TESTED", "Installazione", f"{installazione} non esiste")
    elif not args.sonde:
        esiti.aggiungi(
            "NOT_TESTED", "Sonde di rete",
            "non richieste: HTTP_PROXY/HTTPS_PROXY e KORA_COLLAUDO_OFFLINE non dimostrano il blocco",
        )
    elif sys.platform != "darwin":
        esiti.aggiungi("NOT_TESTED", "Sonde di rete", "le sonde sandbox sono disponibili solo su macOS")
    elif not shutil_which("sandbox-exec"):
        esiti.aggiungi("NOT_TESTED", "Sonde di rete", "sandbox-exec non disponibile")
    else:
        sonde = esegui_sonde(installazione, args.python)
        contesto.update(sonde)
        if sonde.get("controllo") is not True:
            esiti.aggiungi("NOT_TESTED", "Controllo locale", sonde.get("motivo", "controllo non riuscito"))
        elif sonde.get("sandbox") == "blocked":
            esiti.aggiungi("PASS", "Blocco della rete con sandbox-exec", sonde.get("dettaglio", ""))
            contesto["sufficiente"] = True
        elif sonde.get("sandbox") == "aperto":
            esiti.aggiungi("FAIL", "Rete ancora raggiungibile", sonde.get("dettaglio", ""))
        else:
            esiti.aggiungi("NOT_TESTED", "Sonda sandbox", sonde.get("dettaglio", "esito non disponibile"))

    conteggi = esiti.conteggi()
    if conteggi["FAIL"]:
        codice = 1
    elif conteggi["NOT_TESTED"] or not contesto["sufficiente"]:
        codice = 2
    else:
        codice = 0
    rapporto = {
        "protocollo": PROTOCOLLO,
        "installazione": str(installazione),
        "sufficiente": contesto["sufficiente"],
        "codice_uscita": codice,
        "conteggi": conteggi,
        "contesto": contesto,
        "diagnostica": {
            "interprete_sonda": str(args.python),
            "sandbox_eseguibile": shutil_which("sandbox-exec") or None,
            # evidenza integrale di ogni tentativo (profilo, exit code, stderr)
            "tentativi": contesto.get("tentativi") or [],
            "variabili_rimosse": contesto.get("variabili_rimosse") or [],
        },
        "prove": esiti.voci,
    }
    uscita = Path(args.out).expanduser() if args.out else Path("/tmp/kora_rete_chiusa.json")
    uscita.parent.mkdir(parents=True, exist_ok=True)
    uscita.write_text(json.dumps(rapporto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(rapporto, ensure_ascii=False, indent=2))
    print(f"  esiti: {conteggi}\n  rapporto: {uscita}")
    return codice


def shutil_which(nome: str) -> str:
    # Import locale per mantenere il modulo leggero nei test dei report.
    import shutil
    return shutil.which(nome) or ""


if __name__ == "__main__":
    sys.exit(main())
