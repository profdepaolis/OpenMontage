"""3.7.5.2 — libreria delle firme sonore: l'architettura, non ancora il modulo.

Il mandato 3.7.5.2 chiede di predisporre il «Sonic Signature Studio» senza
svilupparlo. Qui c'è quindi **solo** ciò che serve perché il resto possa
nascere senza rifare le fondamenta:

* ogni firma ha un **identificativo stabile**, un SHA-256 e un file proprio
  (`kora_data/brand/signature/<id>/`), e la libreria sa elencarle
  (`libreria.json`);
* la firma **istituzionale** entra in libreria come `istituzionale` e punta
  all'asset già approvato: non viene copiata, spostata, rinominata né riscritta.
  Canonica resta `kora_data/brand/sonic_signature/`;
* l'**importazione** di un file esterno è un atto esplicito e conservativo:
  copia nella libreria, calcola il SHA-256, non sovrascrive mai un id esistente;
* la **sintesi** non c'è. `pianifica_sintesi` dice quanto costerebbe e cosa
  servirebbe; `sintetizza` rifiuta finché non esiste il modulo e una richiesta
  esplicita dell'utente (`conferma=True` + `SINTESI_ABILITATA`). Nessuna funzione
  di questo file apre una connessione.

Le versioni precedenti di una firma si conservano in
`brand/signature/<id>/versioni/<n>/` e non vengono mai sovrascritte.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from kora_studio.config import DATA_DIR

PROTOCOLLO = "kora-signature-library/1"

#: la sintesi resta spenta in questa versione: architettura, non modulo
SINTESI_ABILITATA = False

#: estensioni accettate in importazione (stesse del motore vocale)
ESTENSIONI = (".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus")


def _ora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha_file(percorso: Path) -> str:
    lettore = hashlib.sha256()
    with open(percorso, "rb") as manico:
        for blocco in iter(lambda: manico.read(1 << 20), b""):
            lettore.update(blocco)
    return lettore.hexdigest()


def cartella(base: Optional[Path] = None) -> Path:
    """`base` è la cartella del **brand**: la libreria vive in `<brand>/signature`."""
    radice = Path(base) if base else Path(DATA_DIR) / "brand"
    percorso = radice / "signature"
    percorso.mkdir(parents=True, exist_ok=True)
    return percorso


def percorso_libreria(base: Optional[Path] = None) -> Path:
    return cartella(base) / "libreria.json"


def _leggi_indice(base: Optional[Path] = None) -> dict[str, Any]:
    percorso = percorso_libreria(base)
    if not percorso.is_file():
        return {"protocollo": PROTOCOLLO, "firme": [], "predefinita": None}
    try:
        dati = json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"protocollo": PROTOCOLLO, "firme": [], "predefinita": None}
    if not isinstance(dati, dict):
        return {"protocollo": PROTOCOLLO, "firme": [], "predefinita": None}
    dati.setdefault("protocollo", PROTOCOLLO)
    dati.setdefault("firme", [])
    dati.setdefault("predefinita", None)
    return dati


def _scrivi_indice(dati: dict[str, Any], base: Optional[Path] = None) -> dict[str, Any]:
    percorso = percorso_libreria(base)
    percorso.write_text(json.dumps(dati, ensure_ascii=False, indent=2), encoding="utf-8")
    return dati


def _istituzionale(base: Optional[Path] = None) -> Optional[dict[str, Any]]:
    """La firma istituzionale **vista** dalla libreria: un riferimento, non una copia."""
    from kora_studio.agents import sonic_signature

    cartella_asset = (Path(base) if base else Path(DATA_DIR) / "brand") / "sonic_signature"
    asset = sonic_signature.asset_attuale(cartella_asset)
    meta = sonic_signature.leggi_meta(cartella_asset)
    if not asset:
        return None
    return {
        "id": "istituzionale",
        "nome": "Firma istituzionale KORA",
        "testo": meta.get("testo") or sonic_signature.TESTO_FIRMA,
        "profilo": meta.get("profilo"),
        "velocita": meta.get("velocita"),
        "emozione": meta.get("emozione"),
        "durata_sec": asset.get("durata_sec"),
        "sha256": meta.get("sha256"),
        "file": asset.get("file"),
        "approvata": bool(asset.get("approvato")),
        "origine": "istituzionale",
        "riferimento": "brand/sonic_signature",
        "impronta_parametri": meta.get("impronta"),
        "modificabile": False,
        "nota": "l'asset ufficiale non si sposta e non si riscrive: la libreria lo cita",
    }


def elenca(base: Optional[Path] = None) -> dict[str, Any]:
    """Tutte le firme disponibili: l'istituzionale (se approvata) e quelle importate."""
    dati = _leggi_indice(base)
    voci = [v for v in dati["firme"] if isinstance(v, dict) and v.get("id")]
    istituzionale = _istituzionale(base)
    if istituzionale and not any(v["id"] == "istituzionale" for v in voci):
        voci.insert(0, istituzionale)
    for voce in voci:
        if voce.get("id") == "istituzionale" and istituzionale:
            voce.update(istituzionale)
        percorso = Path(str(voce.get("file") or ""))
        voce["esiste"] = bool(voce.get("file")) and percorso.is_file()
    predefinita = dati.get("predefinita") or ("istituzionale" if istituzionale else None)
    if predefinita and not any(v["id"] == predefinita for v in voci):
        predefinita = voci[0]["id"] if voci else None
    return {
        "protocollo": PROTOCOLLO,
        "libreria": str(cartella(base)),
        "firme": voci,
        "predefinita": predefinita,
        "sintesi_abilitata": SINTESI_ABILITATA,
        "conteggio": len(voci),
    }


def leggi(firma_id: str, base: Optional[Path] = None) -> Optional[dict[str, Any]]:
    for voce in elenca(base)["firme"]:
        if voce.get("id") == firma_id:
            return voce
    return None


def imposta_predefinita(firma_id: str, base: Optional[Path] = None) -> dict[str, Any]:
    """La firma che i nuovi Reel montano quando nessuno dichiara nulla."""
    voce = leggi(firma_id, base)
    if not voce:
        return {"ok": False, "motivo": f"firma sconosciuta: {firma_id}"}
    if not voce.get("approvata"):
        return {
            "ok": False,
            "motivo": "una firma non approvata non può essere la predefinita del brand",
        }
    dati = _leggi_indice(base)
    dati["predefinita"] = firma_id
    _scrivi_indice(dati, base)
    return {"ok": True, "predefinita": firma_id, "firma": voce}


def _slug(nome: str) -> str:
    pulito = re.sub(r"[^a-z0-9]+", "-", (nome or "").strip().lower()).strip("-")
    return pulito or "firma"


def prossimo_id(nome: str, base: Optional[Path] = None) -> str:
    dati = _leggi_indice(base)
    esistenti = {str(v.get("id")) for v in dati["firme"] if isinstance(v, dict)}
    esistenti.add("istituzionale")
    base_id = _slug(nome)
    if base_id not in esistenti:
        return base_id
    numero = 2
    while f"{base_id}-{numero}" in esistenti:
        numero += 1
    return f"{base_id}-{numero}"


def registra_importazione(
    percorso: Path,
    *,
    nome: str = "",
    firma_id: Optional[str] = None,
    testo: str = "",
    approvata: bool = False,
    base: Optional[Path] = None,
    durata_sec: Optional[float] = None,
    conserva_originale: bool = True,
) -> dict[str, Any]:
    """Porta nella libreria un file audio esterno. Mai sopra un id esistente."""
    sorgente = Path(percorso)
    if not sorgente.is_file():
        return {"ok": False, "motivo": f"file non trovato: {sorgente}"}
    if sorgente.suffix.lower() not in ESTENSIONI:
        return {
            "ok": False,
            "motivo": f"estensione non ammessa: {sorgente.suffix} (ammesse: {', '.join(ESTENSIONI)})",
        }
    identificativo = firma_id or prossimo_id(nome or sorgente.stem, base)
    if identificativo == "istituzionale":
        return {
            "ok": False,
            "motivo": "l'id «istituzionale» è riservato all'asset approvato: non si sostituisce",
        }
    dati = _leggi_indice(base)
    if any(str(v.get("id")) == identificativo for v in dati["firme"] if isinstance(v, dict)):
        return {"ok": False, "motivo": f"esiste già una firma con id «{identificativo}»"}
    cartella_firma = cartella(base) / identificativo
    cartella_firma.mkdir(parents=True, exist_ok=True)
    destinazione = cartella_firma / f"audio{sorgente.suffix.lower()}"
    if conserva_originale:
        shutil.copy2(sorgente, destinazione)
    else:
        shutil.move(str(sorgente), destinazione)
    sha = _sha_file(destinazione)
    voce = {
        "id": identificativo,
        "nome": nome or sorgente.stem,
        "testo": testo,
        "profilo": None,
        "velocita": None,
        "emozione": None,
        "durata_sec": durata_sec,
        "sha256": sha,
        "file": str(destinazione),
        "approvata": bool(approvata),
        "origine": "importazione",
        "creata_il": _ora(),
        "versione": 1,
        "modificabile": True,
    }
    (cartella_firma / "meta.json").write_text(
        json.dumps(voce, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    dati["firme"].append(voce)
    _scrivi_indice(dati, base)
    return {"ok": True, "firma": voce, "libreria": str(cartella(base))}


def archivia(firma_id: str, base: Optional[Path] = None) -> dict[str, Any]:
    """Conserva la versione corrente e la marca come storica: nessuna cancellazione."""
    voce = leggi(firma_id, base)
    if not voce:
        return {"ok": False, "motivo": f"firma sconosciuta: {firma_id}"}
    if voce.get("id") == "istituzionale":
        return {
            "ok": False,
            "motivo": "la firma istituzionale non si archivia: resta l'asset ufficiale",
        }
    dati = _leggi_indice(base)
    for indice, corrente in enumerate(dati["firme"]):
        if corrente.get("id") != firma_id:
            continue
        versioni = corrente.get("versioni") or []
        versioni.append(
            {
                "versione": int(corrente.get("versione") or 1),
                "sha256": corrente.get("sha256"),
                "file": corrente.get("file"),
                "archiviata_il": _ora(),
            }
        )
        dati["firme"][indice] = {**corrente, "versioni": versioni, "archiviata": True}
        _scrivi_indice(dati, base)
        return {"ok": True, "firma": dati["firme"][indice], "versioni": len(versioni)}
    return {"ok": False, "motivo": f"firma non trovata nell'indice: {firma_id}"}


# --------------------------------------------------------------------------- #
# Sonic Signature Studio — il progetto, non il modulo
# --------------------------------------------------------------------------- #
def capacita() -> dict[str, Any]:
    """Che cosa il Studio dovrà poter fare, e che cosa è già pronto."""
    return {
        "protocollo": PROTOCOLLO,
        "pronto": [
            "identificativo stabile per firma",
            "SHA-256 di ogni asset",
            "libreria con elenco e predefinita",
            "importazione di file esterni senza sovrascritture",
            "versioni conservate",
            "firma istituzionale intoccabile",
            "scelta per singolo Reel (stato attiva/disattivata)",
            "posizione: intro, outro, fine Reel, secondo dichiarato",
        ],
        "da_sviluppare": [
            "sintesi con testo libero (stesso motore del Voice Director)",
            "scelta voce, velocità e interpretazione nella sintesi",
            "varianti multiple da ascoltare prima dell'approvazione",
            "approvazione e archiviazione dal pannello",
            "anteprima audio nel browser con confronto",
        ],
        "sintesi_abilitata": SINTESI_ABILITATA,
        "regola": "nessuna sintesi senza richiesta esplicita dell'utente e stima dei crediti mostrata prima",
    }


def pianifica_sintesi(config: dict[str, Any]) -> dict[str, Any]:
    """Che cosa servirebbe per sintetizzare: nessuna chiamata, solo il conto."""
    from kora_studio.agents import sonic_signature

    testo = str((config or {}).get("testo") or "").strip()
    profilo = str((config or {}).get("profilo") or "brando").strip().lower()
    risoluzione = sonic_signature.risolvi_profilo(profilo)
    caratteri = len(testo)
    # ~15 caratteri al secondo su parlato italiano a velocità 1.0
    durata_stimata = round(caratteri / 15.0, 2) if caratteri else 0.0
    return {
        "protocollo": PROTOCOLLO,
        "ok": bool(testo) and bool(risoluzione.get("voice_id")),
        "testo": testo,
        "profilo": profilo,
        "voce": risoluzione.get("voice_id"),
        "caratteri": caratteri,
        "durata_stimata_sec": durata_stimata,
        "chiamate_previste": 1 if testo and risoluzione.get("voice_id") else 0,
        "crediti": {
            "stima": None,
            "nota": "il costo lo dichiara il motore al momento della richiesta: qui non si spende",
        },
        "richiede_conferma": True,
        "sintesi_abilitata": SINTESI_ABILITATA,
        "motivo": (
            "la sintesi arriverà con il Sonic Signature Studio: in questa versione "
            "l'architettura è pronta e nessuna chiamata parte da sola"
            if not SINTESI_ABILITATA
            else ""
        ),
    }


def sintetizza(
    config: dict[str, Any],
    *,
    conferma: bool = False,
    client: Any = None,
    base: Optional[Path] = None,
) -> dict[str, Any]:
    """Rifiuta, per ora, e dice perché. Il modulo nascerà con il Sonic Signature Studio."""
    piano = pianifica_sintesi(config)
    if not SINTESI_ABILITATA:
        return {
            "ok": False,
            "chiamate_api": 0,
            "piano": piano,
            "motivo": (
                "sintesi non disponibile in questa versione: l'architettura della libreria "
                "è pronta, il modulo di sintesi arriva con il Sonic Signature Studio"
            ),
        }
    if not conferma:
        return {
            "ok": False,
            "chiamate_api": 0,
            "piano": piano,
            "motivo": "la sintesi richiede una conferma esplicita dell'utente",
        }
    return {
        "ok": False,
        "chiamate_api": 0,
        "piano": piano,
        "motivo": "modulo di sintesi non ancora collegato",
    }
