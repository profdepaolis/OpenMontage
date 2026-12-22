"""A-RC4-11 — quali eseguibili hanno prodotto quel render, e con quale versione.

Perché esiste
-------------
Nella baseline il manifest di export dichiarava gli **asset** ma non gli
**strumenti**: due render fatti con due FFmpeg diversi erano indistinguibili, e
l'utente non aveva modo di sapere se il video che guarda è stato prodotto dal
binario che crede. Peggio: un aggiornamento di sistema poteva cambiare FFmpeg
senza che nulla lo dicesse.

Questo modulo produce un blocco verificabile:

* per ogni eseguibile — ``percorso``, ``versione``, ``sha256``, ``origine``;
* l'**assenza dichiarata** (``presente: false`` + ``nota``) è un'informazione,
  non un errore: ``ffprobe`` non c'è su questa macchina e va scritto;
* ``verifica_blocco()`` confronta un blocco storico con lo stato di adesso e
  produce **avvisi**, mai una riscrittura.

Confini: legge file ed esegue ``<binario> -version``; non scarica nulla, non
aggiorna nulla, non installa nulla.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Optional

PROTOCOLLO = "kora-eseguibili/1"

#: Eseguibili tracciati nel manifest. L'ordine è quello con cui compaiono.
NOMI = ("ffmpeg", "ffprobe")

#: Quanto tempo si concede a un binario per dire la sua versione.
TIMEOUT_VERSIONE = 10

_versioni: dict[str, Optional[str]] = {}
_impronte: dict[str, Optional[str]] = {}


def _adesso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_file(percorso: Path, *, blocco: int = 1024 * 1024) -> str:
    """SHA-256 di un binario, letto a blocchi."""
    digest = hashlib.sha256()
    with open(percorso, "rb") as maniglia:
        while True:
            pezzo = maniglia.read(blocco)
            if not pezzo:
                break
            digest.update(pezzo)
    return digest.hexdigest()


def _percorso_dichiarato(nome: str) -> Optional[str]:
    """Il binario che il motore userebbe adesso, con la stessa logica del motore."""
    from kora_studio import media_tools

    if nome == "ffmpeg":
        return media_tools.find_ffmpeg()
    if nome == "ffprobe":
        return media_tools.find_ffprobe()
    trovato = shutil.which(nome)
    return trovato


def _origine(nome: str, percorso: Optional[str]) -> str:
    """Da dove viene questo binario: PATH, venv, imageio-ffmpeg, runtime, altrove."""
    if not percorso:
        return "assente"
    risolto = str(Path(percorso).resolve())
    if "imageio_ffmpeg" in risolto.replace("\\", "/"):
        return "imageio-ffmpeg"
    if risolto == str((Path(sys.executable).parent / nome).resolve()):
        return "venv"
    if risolto == str((Path(sys.executable).parent / f"{nome}.exe").resolve()):
        return "venv"
    if ".runtime" in risolto.replace("\\", "/"):
        return "runtime"
    nel_path = shutil.which(nome)
    if nel_path and str(Path(nel_path).resolve()) == risolto:
        return "PATH"
    return "esplicito"


def _versione(percorso: str) -> Optional[str]:
    """Prima riga di ``<binario> -version``, ripulita. ``None`` se non risponde.

    Un binario che non sa dire la sua versione resta tracciato (percorso e SHA-256
    ci sono): la versione mancante è un dato, non un motivo per inventarla.
    """
    if percorso in _versioni:
        return _versioni[percorso]
    valore: Optional[str] = None
    try:
        esito = subprocess.run(
            [percorso, "-version"],
            capture_output=True,
            text=True,
            timeout=TIMEOUT_VERSIONE,
        )
        prima = (esito.stdout or "").splitlines()
        if esito.returncode == 0 and prima:
            testo = prima[0].strip()
            # "ffmpeg version n9.0.2-17-g2a571b6068 Copyright ..." -> "n9.0.2-17-g2a571b6068"
            if " version " in testo:
                coda = testo.split(" version ", 1)[1]
                valore = coda.split()[0].strip() if coda.split() else None
            else:
                valore = testo
    except (OSError, subprocess.SubprocessError):
        valore = None
    _versioni[percorso] = valore
    return valore


def _sha(percorso: str) -> Optional[str]:
    if percorso in _impronte:
        return _impronte[percorso]
    valore: Optional[str] = None
    try:
        valore = sha256_file(Path(percorso))
    except OSError:
        valore = None
    _impronte[percorso] = valore
    return valore


def descrivi(nome: str, percorso: Optional[str] = None) -> dict[str, Any]:
    """Voce di un singolo eseguibile: presente, percorso, versione, sha256, origine."""
    trovato = percorso if percorso is not None else _percorso_dichiarato(nome)
    if not trovato or not Path(trovato).is_file():
        return {
            "nome": nome,
            "presente": False,
            "percorso": None,
            "versione": None,
            "sha256": None,
            "origine": "assente",
            "nota": "assente da questa installazione: nessuna versione da dichiarare",
        }
    return {
        "nome": nome,
        "presente": True,
        "percorso": str(Path(trovato).resolve()),
        "versione": _versione(trovato),
        "sha256": _sha(trovato),
        "origine": _origine(nome, trovato),
        "nota": "",
    }


def blocco_eseguibili(nomi: tuple[str, ...] = NOMI) -> dict[str, Any]:
    """Il blocco da scrivere nel manifest (render/export), con la data del rilevamento."""
    voci = {nome: descrivi(nome) for nome in nomi}
    mancanti = [nome for nome, voce in voci.items() if not voce["presente"]]
    return {
        "protocollo": PROTOCOLLO,
        "rilevati_il": _adesso(),
        "voci": voci,
        "mancanti": mancanti,
        "nota": (
            "gli eseguibili sono misurati al momento della scrittura: un'assenza dichiarata "
            "resta un'informazione, un binario diverso è un avviso e non una riscrittura"
        ),
    }


def verifica_blocco(blocco: Optional[Mapping[str, Any]]) -> dict[str, Any]:
    """Confronta un blocco storico con lo stato di adesso. Non riscrive nulla.

    Esiti possibili per voce: ``coerente`` (stesso binario e stesso SHA-256),
    ``assenza_ancora_vera`` (dichiarato assente e ancora assente — nessun avviso),
    ``comparso`` (dichiarato assente, adesso c'è), ``scomparso`` (dichiarato presente,
    adesso non c'è), ``diverso`` (stesso nome, binario o versione diversi).
    """
    if not isinstance(blocco, Mapping):
        return {
            "ok": False,
            "stato": "assente",
            "voci": {},
            "avvisi": [
                "il manifest non dichiara gli eseguibili: render prodotto prima di 3.7.5.3 "
                "oppure da uno strumento che non li registra"
            ],
        }

    dichiarate = blocco.get("voci") or {}
    if not isinstance(dichiarate, Mapping) or not dichiarate:
        return {
            "ok": False,
            "stato": "illeggibile",
            "voci": {},
            "avvisi": ["blocco eseguibili presente ma senza voci: non verificabile"],
        }

    voci: dict[str, Any] = {}
    avvisi: list[str] = []
    for nome, dichiarata in dict(dichiarate).items():
        if not isinstance(dichiarata, Mapping):
            avvisi.append(f"{nome}: voce illeggibile nel manifest")
            voci[nome] = {"stato": "illeggibile"}
            continue
        attuale = descrivi(nome, dichiarata.get("percorso"))
        era_presente = bool(dichiarata.get("presente"))
        e_presente = bool(attuale["presente"])
        dichiarato_sha = str(dichiarata.get("sha256") or "").strip().lower()
        if not era_presente and not e_presente:
            stato, motivo = "assenza_ancora_vera", "dichiarato assente e ancora assente"
        elif not era_presente and e_presente:
            stato, motivo = "comparso", "il manifest lo dichiarava assente: adesso c'è"
            avvisi.append(f"{nome}: comparso dopo la scrittura del manifest")
        elif era_presente and not e_presente:
            stato, motivo = "scomparso", "il manifest lo dichiarava presente: adesso non c'è"
            avvisi.append(f"{nome}: non più presente in questa installazione")
        elif dichiarato_sha and attuale["sha256"] != dichiarato_sha:
            stato, motivo = "diverso", "stesso nome, binario diverso (SHA-256)"
            avvisi.append(f"{nome}: binario diverso da quello registrato (non si riscrive il manifest)")
        elif dichiarata.get("versione") and attuale["versione"] != dichiarata.get("versione"):
            stato, motivo = "diverso", "stesso nome, versione diversa"
            avvisi.append(f"{nome}: versione diversa da quella registrata (non si riscrive il manifest)")
        else:
            stato, motivo = "coerente", "stesso binario e stessa versione"
        voci[nome] = {
            "stato": stato,
            "motivo": motivo,
            "dichiarato": {
                "percorso": dichiarata.get("percorso"),
                "versione": dichiarata.get("versione"),
                "sha256": dichiarato_sha or None,
                "presente": era_presente,
            },
            "attuale": {
                "percorso": attuale["percorso"],
                "versione": attuale["versione"],
                "sha256": attuale["sha256"],
                "presente": e_presente,
            },
        }

    for nome in NOMI:
        if nome not in voci:
            avvisi.append(f"{nome}: non dichiarato dal manifest")
    return {
        "ok": not avvisi,
        "stato": "verificato" if not avvisi else "con_avvisi",
        "voci": voci,
        "avvisi": avvisi,
        "riscritto": False,
    }
