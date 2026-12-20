"""F0.1 — Manifest di export: che cosa contiene davvero quel file.

Perché esiste
-------------
Nella baseline un export è un MP4 con una data; la revisione mostrata in interfaccia è
quella **corrente** del progetto, non quella congelata nel file. Da qui l'anomalia A.4:
l'utente crede di guardare un video e ne guarda un altro. Peggio, il manifest non dice
quali asset sono stati usati, quindi non si può dimostrare che la firma montata fosse
quella scelta.

Questo modulo produce un manifest verificabile:

* **tre revisioni distinte** — corrente al momento dell'export, di generazione, dell'export;
* **impronte per nodo** (F0.1) e impronta del render;
* **gli asset effettivamente usati**, con SHA-256 calcolato al momento dell'export;
* **lo stato** ``fresco`` / ``obsoleto``, calcolato confrontando l'impronta del render
  con quella attuale, senza rigenerare nulla.

Confini: legge file, calcola hash, scrive **solo** il manifest che gli viene chiesto.
Non tocca progetti, database, revisioni o asset.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Union

PROTOCOLLO = "kora-export-manifest/1"

#: Campi che il manifest deve avere per essere considerato completo.
CAMPI_OBBLIGATORI = (
    "protocollo",
    "export",
    "revisioni",
    "impronte",
    "asset",
)

Percorso = Union[str, Path]


def sha_file(percorso: Percorso, *, blocco: int = 1024 * 1024) -> str:
    """SHA-256 di un file, letto a blocchi (un MP4 da 500 MB non entra in memoria)."""
    digest = hashlib.sha256()
    with open(percorso, "rb") as maniglia:
        while True:
            pezzo = maniglia.read(blocco)
            if not pezzo:
                break
            digest.update(pezzo)
    return digest.hexdigest()


def _adesso(adesso: Optional[datetime] = None) -> str:
    momento = adesso or datetime.now(timezone.utc)
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    return momento.astimezone(timezone.utc).isoformat(timespec="seconds")


def _asset_voce(asset: Union[Percorso, Mapping[str, Any]]) -> dict[str, Any]:
    """Normalizza un asset dichiarato:file, ruolo, hash, dimensione, esistenza."""
    if isinstance(asset, Mapping):
        file = asset.get("file") or asset.get("percorso")
        ruolo = asset.get("ruolo")
        dichiarato = asset.get("sha256")
    else:
        file, ruolo, dichiarato = asset, None, None
    percorso = Path(str(file)) if file else None
    esiste = bool(percorso and percorso.is_file())
    calcolato = sha_file(percorso) if esiste and percorso is not None else None
    return {
        "file": str(percorso) if percorso else None,
        "ruolo": ruolo,
        "sha256": calcolato or dichiarato,
        "sha256_dichiarato": dichiarato,
        "sha256_calcolato": calcolato,
        "dimensione": percorso.stat().st_size if esiste and percorso else None,
        "esiste": esiste,
    }


def costruisci(
    *,
    export_file: Percorso,
    revisioni: Mapping[str, Any],
    impronte: Mapping[str, Any],
    asset: Iterable[Union[Percorso, Mapping[str, Any]]] = (),
    impronta_render: Optional[str] = None,
    misure: Optional[Mapping[str, Any]] = None,
    note: Optional[str] = None,
    adesso: Optional[datetime] = None,
    calcola_hash_export: bool = True,
) -> dict[str, Any]:
    """Costruisce il manifest di un export.

    ``revisioni`` deve portare tre valori distinti: ``corrente``, ``generazione``,
    ``export``. Se coincidono va bene: sono comunque tre campi, e il punto è non
    confonderli quando divergono.
    """
    percorso = Path(export_file)
    esiste = percorso.is_file()
    voci_asset = [_asset_voce(a) for a in asset]
    nodi = impronte.get("nodi", impronte) if isinstance(impronte, Mapping) else {}
    impronte_nodi = {
        nome: (voce.get("impronta") if isinstance(voce, Mapping) else voce)
        for nome, voce in dict(nodi).items()
    }
    render = impronta_render or str(impronte_nodi.get("render") or "")
    revisioni_pulite = {
        "corrente": _intero(revisioni.get("corrente")),
        "generazione": _intero(revisioni.get("generazione")),
        "export": _intero(revisioni.get("export")),
    }
    misure_pulite = dict(misure or {})
    return {
        "protocollo": PROTOCOLLO,
        "creato_il": _adesso(adesso),
        "export": {
            "file": str(percorso),
            "nome": percorso.name,
            "sha256": sha_file(percorso) if (esiste and calcola_hash_export) else None,
            "dimensione": percorso.stat().st_size if esiste else None,
            "esiste": esiste,
        },
        "revisioni": revisioni_pulite,
        "revisioni_distinte": len(set(v for v in revisioni_pulite.values() if v is not None)) > 1,
        "impronte": impronte_nodi,
        "impronta_progetto": impronte.get("impronta_progetto") if isinstance(impronte, Mapping) else None,
        "impronta_render": render,
        "asset": voci_asset,
        "misure": misure_pulite,
        "misure_dichiarate": sorted(misure_pulite.keys()),
        "note": note,
        "limiti": [] if misure_pulite else ["nessuna misura tecnica dichiarata: il manifest non la inventa"],
    }


def _intero(valore: Any) -> Optional[int]:
    if valore is None:
        return None
    try:
        return int(valore)
    except (TypeError, ValueError):
        return None


def scrivi(manifest: Mapping[str, Any], percorso: Percorso) -> dict[str, Any]:
    """Scrive il manifest in JSON e restituisce il suo SHA-256 (per SHA256SUMS)."""
    destinazione = Path(percorso)
    destinazione.parent.mkdir(parents=True, exist_ok=True)
    testo = json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True)
    destinazione.write_text(testo, encoding="utf-8")
    return {
        "percorso": str(destinazione),
        "sha256": hashlib.sha256(testo.encode("utf-8")).hexdigest(),
        "dimensione": destinazione.stat().st_size,
    }


def leggi(percorso: Percorso) -> dict[str, Any]:
    """Legge un manifest; in caso di file illeggibile restituisce il motivo, non un'eccezione."""
    sorgente = Path(percorso)
    if not sorgente.is_file():
        return {"protocollo": PROTOCOLLO, "errore": f"manifest assente: {sorgente}"}
    try:
        dati = json.loads(sorgente.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as errore:
        return {"protocollo": PROTOCOLLO, "errore": f"manifest illeggibile: {errore}"}
    if not isinstance(dati, dict):
        return {"protocollo": PROTOCOLLO, "errore": "manifest non è un oggetto JSON"}
    return dati


def verifica(
    manifest: Mapping[str, Any],
    *,
    verifica_asset: bool = True,
) -> dict[str, Any]:
    """Il manifest è coerente con i file che dichiara?

    Controlla: campi obbligatori, esistenza e hash dell'export, hash di **ogni** asset
    usato. Un asset modificato dopo l'export rende il manifest non valido: è il modo
    per accorgersi che «la firma montata» non è più quella dichiarata.
    """
    errori: list[str] = []
    avvisi: list[str] = []
    for campo in CAMPI_OBBLIGATORI:
        if campo not in manifest:
            errori.append(f"campo obbligatorio assente: {campo}")

    export = manifest.get("export") or {}
    if not export.get("file"):
        errori.append("export.file assente")
    else:
        percorso = Path(str(export["file"]))
        if not percorso.is_file():
            errori.append(f"export non trovato: {percorso}")
        else:
            if export.get("dimensione") and percorso.stat().st_size != export.get("dimensione"):
                avvisi.append("dimensione dell'export diversa da quella dichiarata")
            if export.get("sha256"):
                effettivo = sha_file(percorso)
                if effettivo != export.get("sha256"):
                    errori.append("SHA-256 dell'export diverso da quello dichiarato")
            else:
                avvisi.append("export senza SHA-256 dichiarato")

    asset_esiti = []
    for voce in manifest.get("asset") or []:
        if not isinstance(voce, Mapping):
            continue
        percorso = Path(str(voce.get("file") or ""))
        esito = {
            "file": str(percorso) if voce.get("file") else None,
            "ruolo": voce.get("ruolo"),
            "ok": True,
            "motivo": None,
        }
        if not voce.get("file"):
            esito.update(ok=False, motivo="asset senza percorso")
        elif not percorso.is_file():
            esito.update(ok=False, motivo="file assente")
        elif verifica_asset and voce.get("sha256"):
            effettivo = sha_file(percorso)
            if effettivo != voce.get("sha256"):
                esito.update(ok=False, motivo="SHA-256 diverso: asset cambiato dopo l'export")
        asset_esiti.append(esito)
        if not esito["ok"]:
            errori.append(f"asset {esito['ruolo'] or ''} {esito['file']}: {esito['motivo']}")

    revisioni = manifest.get("revisioni") or {}
    if revisioni and not all(k in revisioni for k in ("corrente", "generazione", "export")):
        errori.append("revisioni: servono corrente, generazione ed export")

    return {
        "ok": not errori,
        "errori": errori,
        "avvisi": avvisi,
        "asset": asset_esiti,
        "asset_verificati": len(asset_esiti),
    }


def stato(
    manifest: Mapping[str, Any],
    impronta_render_attuale: Optional[str],
) -> dict[str, Any]:
    """``fresco`` o ``obsoleto``: l'export corrisponde ancora al render del progetto?

    Non rigenera nulla e non crea revisioni: confronta due impronte.
    """
    dichiarata = str(manifest.get("impronta_render") or "")
    attuale = str(impronta_render_attuale or "")
    if not dichiarata:
        return {"stato": "sconosciuto", "motivo": "il manifest non dichiara l'impronta del render"}
    if not attuale:
        return {"stato": "sconosciuto", "motivo": "impronta del render non disponibile"}
    if dichiarata == attuale:
        return {"stato": "fresco", "motivo": "l'impronta del render corrisponde all'export"}
    revisioni = manifest.get("revisioni") or {}
    return {
        "stato": "obsoleto",
        "motivo": "il progetto è cambiato dopo l'export",
        "revisione_export": revisioni.get("export"),
    }


def riepilogo(manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Versione compatta per l'interfaccia: tre revisioni, stato, asset mancanti."""
    revisioni = manifest.get("revisioni") or {}
    return {
        "protocollo": manifest.get("protocollo", PROTOCOLLO),
        "creato_il": manifest.get("creato_il"),
        "revisioni": {
            "corrente": revisioni.get("corrente"),
            "generazione": revisioni.get("generazione"),
            "export": revisioni.get("export"),
            "distinte": bool(manifest.get("revisioni_distinte")),
        },
        "export": manifest.get("export"),
        "asset_mancanti": [
            voce.get("file")
            for voce in (manifest.get("asset") or [])
            if isinstance(voce, Mapping) and voce.get("file") and not voce.get("esiste", True)
        ],
        "misure": manifest.get("misure") or {},
        "limiti": manifest.get("limiti") or [],
    }
