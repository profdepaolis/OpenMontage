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

#: Versione dello schema: un manifest senza versione riconosciuta non è verificabile.
VERSIONE_SCHEMA = 1
REVISIONI_OBBLIGATORIE = ("corrente", "generazione", "export")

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


def _contenuto_snapshot(
    *,
    revisioni: Mapping[str, Any],
    impronte_nodi: Mapping[str, Any],
    impronta_render: Optional[str],
    asset: list[Mapping[str, Any]],
    misure: Mapping[str, Any],
) -> dict[str, Any]:
    """Il contenuto che si congela nel manifest: da qui nasce ``impronta_snapshot``.

    Congela le **impronte**, le revisioni e gli **hash degli asset consumati**: è il
    ritratto di ciò che l'export ha davvero usato, non di ciò che il progetto dice oggi.
    """
    return {
        "protocollo": PROTOCOLLO,
        "versione_schema": VERSIONE_SCHEMA,
        "revisioni": {k: revisioni.get(k) for k in REVISIONI_OBBLIGATORIE},
        "impronte": dict(impronte_nodi),
        "impronta_render": impronta_render,
        "asset": [
            {campo: voce.get(campo) for campo in ("file", "ruolo", "sha256", "dimensione")}
            for voce in asset
        ],
        "misure": dict(misure),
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
    eseguibili: bool = True,
) -> dict[str, Any]:
    """Costruisce il manifest di un export e **congela** lo snapshot di generazione.

    ``revisioni`` deve portare tre valori distinti: ``corrente``, ``generazione``,
    ``export``. Se coincidono va bene: sono comunque tre campi, e il punto è non
    confonderli quando divergono.
    """
    from kora_studio.core.impronte import impronta as _impronta

    percorso = Path(export_file)
    esiste = percorso.is_file()
    voci_asset = [_asset_voce(a) for a in asset]
    nodi = impronte.get("nodi", impronte) if isinstance(impronte, Mapping) else {}
    impronte_nodi = {
        nome: (voce.get("impronta") if isinstance(voce, Mapping) else voce)
        for nome, voce in dict(nodi).items()
    }
    render = impronta_render or str(impronte_nodi.get("render") or "")
    revisioni_pulite = {k: _intero(revisioni.get(k)) for k in REVISIONI_OBBLIGATORIE}
    misure_pulite = dict(misure or {})
    snapshot = _contenuto_snapshot(
        revisioni=revisioni_pulite,
        impronte_nodi=impronte_nodi,
        impronta_render=render,
        asset=voci_asset,
        misure=misure_pulite,
    )
    return {
        "protocollo": PROTOCOLLO,
        "versione_schema": VERSIONE_SCHEMA,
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
        "snapshot": snapshot,
        "impronta_snapshot": _impronta(snapshot),
        "asset": voci_asset,
        # 3.7.5.3 — A-RC4-11: il blocco è **aggiuntivo**, non sostituisce niente e non
        # tocca i campi obbligatori: un manifest vecchio resta valido con un avviso.
        "eseguibili": _blocco_eseguibili() if eseguibili else None,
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
    """Verifica **severa** di un manifest (Fase 0-bis, V10).

    Un manifest è valido solo se: dichiara protocollo e versione di schema riconosciuti;
    identifica le **tre revisioni**; dichiara l'hash dell'export e lo stesso hash si
    ritrova nel file; ogni asset dichiara un hash e quel file, oggi, ha quell'hash; lo
    snapshot congelato corrisponde all'impronta dichiarata.

    Non riscrive nulla: un manifest storico resta com'è, e ``storico_valido`` dice se
    era valido quando è stato scritto e ancora adesso.
    """
    errori: list[str] = []
    avvisi: list[str] = []

    for campo in CAMPI_OBBLIGATORI:
        if campo not in manifest:
            errori.append(f"campo obbligatorio assente: {campo}")

    if manifest.get("protocollo") != PROTOCOLLO:
        errori.append(f"protocollo assente o non riconosciuto: {manifest.get('protocollo')!r}")
    if _intero(manifest.get("versione_schema")) != VERSIONE_SCHEMA:
        errori.append(
            f"versione di schema assente o non supportata: {manifest.get('versione_schema')!r} "
            f"(attesa {VERSIONE_SCHEMA})"
        )

    revisioni = manifest.get("revisioni")
    if not isinstance(revisioni, Mapping):
        errori.append("revisioni assenti")
        revisioni = {}
    for chiave in REVISIONI_OBBLIGATORIE:
        if _intero(revisioni.get(chiave)) is None:
            errori.append(f"revisione non identificata: {chiave}")

    export = manifest.get("export") or {}
    dichiarato_export = str(export.get("sha256") or "").strip().lower()
    if not export.get("file"):
        errori.append("export.file assente")
    else:
        percorso = Path(str(export["file"]))
        if not percorso.is_file():
            errori.append(f"export non trovato: {percorso}")
        else:
            if export.get("dimensione") and percorso.stat().st_size != export.get("dimensione"):
                avvisi.append("dimensione dell'export diversa da quella dichiarata")
            if not _sha_valido(dichiarato_export):
                errori.append("export senza SHA-256 valido dichiarato")
            else:
                effettivo = sha_file(percorso)
                if effettivo != dichiarato_export:
                    errori.append("SHA-256 dell'export diverso da quello dichiarato")

    asset_esiti = []
    for voce in manifest.get("asset") or []:
        if not isinstance(voce, Mapping):
            continue
        percorso = Path(str(voce.get("file") or ""))
        dichiarato = str(voce.get("sha256") or "").strip().lower()
        esito = {
            "file": str(percorso) if voce.get("file") else None,
            "ruolo": voce.get("ruolo"),
            "ok": True,
            "motivo": None,
        }
        if not voce.get("file"):
            esito.update(ok=False, motivo="asset senza percorso")
        elif not _sha_valido(dichiarato):
            esito.update(ok=False, motivo="asset senza SHA-256 dichiarato: non verificabile")
        elif not percorso.is_file():
            esito.update(ok=False, motivo="file assente")
        elif verifica_asset:
            effettivo = sha_file(percorso)
            if effettivo != dichiarato:
                esito.update(ok=False, motivo="SHA-256 diverso: asset cambiato dopo l'export")
            esito["sha256_effettivo"] = effettivo
        asset_esiti.append(esito)
        if not esito["ok"]:
            errori.append(f"asset {esito['ruolo'] or ''} {esito['file']}: {esito['motivo']}")

    # lo snapshot congelato deve corrispondere a sé stesso: se qualcuno lo modifica,
    # l'impronta non torna più (V10: nessuna riscrittura silenziosa della storia)
    snapshot = manifest.get("snapshot")
    impronta_dichiarata = str(manifest.get("impronta_snapshot") or "").strip().lower()
    if not isinstance(snapshot, Mapping):
        errori.append("snapshot di generazione assente")
    elif not _sha_valido(impronta_dichiarata):
        errori.append("impronta_snapshot assente: lo snapshot non è verificabile")
    else:
        from kora_studio.core.impronte import impronta as _impronta

        if _impronta(snapshot) != impronta_dichiarata:
            errori.append("impronta_snapshot diversa dallo snapshot: manifest modificato dopo la scrittura")

    # A-RC4-11 — gli eseguibili sono un avviso, mai un errore: un render prodotto con
    # un altro binario è dichiarato (e resta storia), non riscritto.
    esito_eseguibili = _verifica_eseguibili(manifest.get("eseguibili"))
    if esito_eseguibili["stato"] == "assente":
        avvisi.append(
            "il manifest non dichiara gli eseguibili: non si può dire con quale FFmpeg è stato prodotto"
        )
    else:
        avvisi.extend(esito_eseguibili.get("avvisi") or [])

    return {
        "ok": not errori,
        "errori": errori,
        "avvisi": avvisi,
        "asset": asset_esiti,
        "asset_verificati": len(asset_esiti),
        "eseguibili": esito_eseguibili,
        "storico_valido": not errori,
        "schema": VERSIONE_SCHEMA,
    }


def _blocco_eseguibili() -> dict[str, Any]:
    """Import differito: il core non deve dipendere dagli eseguibili all'import."""
    from kora_studio.core.eseguibili import blocco_eseguibili

    return blocco_eseguibili()


def _verifica_eseguibili(blocco: Any) -> dict[str, Any]:
    from kora_studio.core.eseguibili import verifica_blocco

    return verifica_blocco(blocco)


def _sha_valido(valore: str) -> bool:
    """Un hash dichiarato deve essere un SHA-256 esadecimale, non una stringa qualsiasi."""
    return isinstance(valore, str) and len(valore) == 64 and all(
        carattere in "0123456789abcdef" for carattere in valore
    )


def stato(
    manifest: Mapping[str, Any],
    impronta_render_attuale: Optional[str],
) -> dict[str, Any]:
    """``fresco``, ``obsoleto`` o ``sconosciuto`` — e se il manifest è integro.

    Non rigenera nulla e non crea revisioni: confronta due impronte. Un manifest
    **obsoleto** ma integro è ``storico_valido``: resta com'è, non si riscrive (V10).
    """
    dichiarata = str(manifest.get("impronta_render") or "")
    attuale = str(impronta_render_attuale or "")
    esito = verifica(manifest, verifica_asset=False)
    base = {
        "integro": bool(esito["ok"]),
        "errori_integrita": esito["errori"],
        "impronta_render_dichiarata": dichiarata or None,
    }
    if not dichiarata:
        return {"stato": "sconosciuto", "motivo": "il manifest non dichiara l'impronta del render", **base}
    if not attuale:
        return {"stato": "sconosciuto", "motivo": "impronta del render non disponibile", **base}
    if dichiarata == attuale:
        return {"stato": "fresco", "motivo": "l'impronta del render corrisponde all'export", **base}
    revisioni = manifest.get("revisioni") or {}
    return {
        "stato": "obsoleto",
        "motivo": "il progetto è cambiato dopo l'export: il manifest resta valido come storia",
        "revisione_export": revisioni.get("export"),
        "storico_valido": bool(esito["ok"]),
        **base,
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
