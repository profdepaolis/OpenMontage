"""F0.2 — Un solo resolver per le firme sonore, con l'istituzionale protetto.

Che cosa risolve
----------------
Nella baseline ``firma.decisione`` decide *se* montare la firma ma l'asset che finisce nel
mix è **sempre** ``sonic_signature.asset_attuale()``: ``firma_id`` viene trasportato e non
usato (``firma.py:272``). In più ``sonic_signature.approva_variante`` **promuove** la
variante ad asset ufficiale, salvando il precedente accanto.

Questo modulo è l'unico punto che risponde a «quale file suona, con quale versione, con quale
hash». Regole:

* **ID esplicito** → si cerca in libreria per ``id`` e ``versione``; l'hash viene **ricalcolato
  dal file** e confrontato con quello dichiarato.
* **ID assente o corrotto** → **blocco** con motivo e tre rimedi. Mai una firma diversa
  montata per errore (D10 v2.1).
* **Nessuna scelta esplicita** (legacy) → comportamento conservativo: snapshot del progetto,
  poi predefinita del brand, poi istituzionale approvata. È la compatibilità che il mandato
  chiede, e resta distinta dal caso «ID scelto e sparito».
* **Istituzionale** → hash atteso ``d7d6ebae…52b2``; qualsiasi differenza è un allarme di
  integrità che blocca il montaggio. L'asset non è mai destinazione di scrittura.
* **Promozione ad ufficiale** → vietata (Q3). ``puo_promuovere`` dice sempre no;
  ``promuovi_ad_ufficiale`` non scrive nulla e restituisce il divieto.

Cosa non fa: nessuna sintesi, nessuna chiamata a servizi a consumo, nessuna rigenerazione.
``SINTESI_ABILITATA`` resta ``False`` e questo modulo non lo tocca.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Optional

from kora_studio.core.manifest_export import sha_file

PROTOCOLLO = "kora-firma-resolver/1"

ID_ISTITUZIONALE = "istituzionale"

#: Impronta dell'asset ufficiale approvato (verbale 3.7.5.2). Costante, non configurabile.
SHA_ISTITUZIONALE = (
    "d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2"
)

STATI = ("attiva", "spenta", "non_specificata")

#: I tre rimedi che l'interfaccia deve offrire quando un blocco scatta.
RIMEDI: dict[str, tuple[str, ...]] = {
    "firma_non_disponibile": (
        "ripristina l'asset della firma scelta",
        "seleziona un'altra firma approvata",
        "disattiva la firma per questo Reel",
    ),
    "firma_non_approvata": (
        "ascolta e approva la firma in libreria",
        "seleziona un'altra firma approvata",
        "disattiva la firma per questo Reel",
    ),
    "asset_alterato": (
        "ripristina il file originale della firma",
        "importa di nuovo l'asset e verifica l'hash",
        "seleziona un'altra firma approvata",
    ),
    "istituzionale_alterato": (
        "ripristina l'asset istituzionale dal backup verificato",
        "non montare la firma finché l'integrità non è ripristinata",
        "segnala l'anomalia al Product Owner",
    ),
}


# --------------------------------------------------------------------------- #
# lettura dell'ambiente (sola lettura)
# --------------------------------------------------------------------------- #


def _base_brand(base: Optional[Path]) -> Path:
    if base is not None:
        return Path(base)
    from kora_studio.config import DATA_DIR

    return Path(DATA_DIR) / "brand"


def verifica_istituzionale(base: Optional[Path] = None) -> dict[str, Any]:
    """L'asset ufficiale è quello approvato? Hash ricalcolato dal file, non dalla libreria."""
    from kora_studio.agents import sonic_signature

    cartella = _base_brand(base) / "sonic_signature"
    asset = sonic_signature.asset_attuale(cartella)
    meta = sonic_signature.leggi_meta(cartella)
    percorso = Path(str((asset or {}).get("file") or ""))
    esiste = bool(percorso and percorso.is_file())
    effettivo = sha_file(percorso) if esiste else None
    dichiarato = str((meta or {}).get("sha256") or (asset or {}).get("sha256") or "") or None
    integro = bool(esiste and effettivo == SHA_ISTITUZIONALE)
    return {
        "protocollo": PROTOCOLLO,
        "file": str(percorso) if percorso else None,
        "esiste": esiste,
        "sha256_atteso": SHA_ISTITUZIONALE,
        "sha256_dichiarato": dichiarato,
        "sha256_effettivo": effettivo,
        "approvato": bool((asset or {}).get("approvato")),
        "durata_sec": (asset or {}).get("durata_sec"),
        "integro": integro,
        "motivo": None
        if integro
        else (
            "asset istituzionale assente da questo ambiente"
            if not esiste
            else "SHA-256 diverso da quello approvato: integrità non verificata"
        ),
    }


def _libreria(base: Optional[Path]) -> dict[str, Any]:
    from kora_studio.agents import signature_library

    try:
        return signature_library.elenca(base)
    except Exception as errore:  # pragma: no cover - difesa: la libreria non deve fermare il render
        return {"firme": [], "predefinita": None, "errore": str(errore)}


def _voce(firme: list[Any], firma_id: str) -> Optional[dict[str, Any]]:
    for voce in firme:
        if isinstance(voce, Mapping) and str(voce.get("id")) == firma_id:
            return dict(voce)
    return None


def _versione(voce: Mapping[str, Any], versione: Optional[int]) -> dict[str, Any]:
    """Estrae la versione richiesta: supporta voci con storico e voci a versione unica."""
    storico = [v for v in (voce.get("versioni") or []) if isinstance(v, Mapping)]
    if storico:
        ordinato = sorted(storico, key=lambda v: int(v.get("versione") or 0))
        if versione is None:
            scelta = ordinato[-1]
        else:
            trovate = [v for v in ordinato if int(v.get("versione") or 0) == int(versione)]
            if not trovate:
                return {
                    "trovata": False,
                    "versione": None,
                    "sha256": None,
                    "file": None,
                    "durata_sec": None,
                    "disponibili": [int(v.get("versione") or 0) for v in ordinato],
                }
            scelta = trovate[0]
        return {
            "trovata": True,
            "versione": int(scelta.get("versione") or 1),
            "sha256": scelta.get("sha256"),
            "file": scelta.get("file") or voce.get("file"),
            "durata_sec": scelta.get("durata_sec") or voce.get("durata_sec"),
            "disponibili": [int(v.get("versione") or 0) for v in ordinato],
        }
    numero = int(voce.get("versione") or 1)
    return {
        "trovata": versione is None or int(versione) == numero,
        "versione": numero,
        "sha256": voce.get("sha256"),
        "file": voce.get("file"),
        "durata_sec": voce.get("durata_sec"),
        "disponibili": [numero],
    }


# --------------------------------------------------------------------------- #
# normalizzazione della decisione in ingresso
# --------------------------------------------------------------------------- #


def normalizza_decisione(decisione: Optional[Mapping[str, Any]]) -> dict[str, Any]:
    """Accetta sia l'uscita di ``firma.decisione()`` sia un blocco compatto.

    Non inventa stato: ciò che non è dichiarato resta ``non_specificata``, che è
    diverso da «spenta» (D6: stato mancante ≠ disattivato).
    """
    dati = dict(decisione or {})
    firma = dati.get("firma") if isinstance(dati.get("firma"), dict) else {}
    config = dati.get("config") if isinstance(dati.get("config"), dict) else {}

    grezzo = str(dati.get("stato") or config.get("stato") or "").strip().lower()
    if grezzo in ("spenta", "spento", "disattivata", "off", "no"):
        stato = "spenta"
    elif grezzo in ("attiva", "attivo", "accesa", "on", "sì", "si"):
        stato = "attiva"
    elif isinstance(dati.get("abilitata"), bool):
        stato = "attiva" if dati["abilitata"] else "spenta"
    elif isinstance(config.get("abilitata"), bool):
        stato = "attiva" if config["abilitata"] else "spenta"
    else:
        stato = "non_specificata"

    firma_id = (
        dati.get("firma_id")
        or firma.get("id")
        or config.get("firma_id")
        or None
    )
    versione = dati.get("versione") or firma.get("versione") or config.get("versione")
    try:
        versione = int(versione) if versione is not None else None
    except (TypeError, ValueError):
        versione = None
    return {
        "stato": stato,
        "firma_id": str(firma_id) if firma_id else None,
        "versione": versione,
        "origine": dati.get("origine"),
        "posizione": config.get("posizione") or dati.get("posizione"),
        "volume": config.get("volume") or dati.get("volume"),
        "ducking": config.get("ducking"),
        "snapshot": dati.get("snapshot") if isinstance(dati.get("snapshot"), dict) else None,
    }


# --------------------------------------------------------------------------- #
# risoluzione
# --------------------------------------------------------------------------- #


def _blocco(codice: str, messaggio: str, **extra: Any) -> dict[str, Any]:
    return {
        "codice": codice,
        "messaggio": messaggio,
        "rimedi": list(RIMEDI.get(codice, ())),
        **extra,
    }


def risolvi(
    decisione: Optional[Mapping[str, Any]],
    *,
    base: Optional[Path] = None,
    verifica_hash: bool = True,
) -> dict[str, Any]:
    """Risolve la decisione in un asset **effettivo**, o in un blocco esplicito.

    Il risultato è ciò che mixer, anteprima, render, manifest e QC devono usare: nessuno
    ricalcola la scelta per conto proprio.
    """
    pulita = normalizza_decisione(decisione)
    stato = pulita["stato"]
    istituzionale = verifica_istituzionale(base)
    libreria = _libreria(base)
    firme = list(libreria.get("firme") or [])

    esito: dict[str, Any] = {
        "protocollo": PROTOCOLLO,
        "stato": stato,
        "origine": pulita["origine"],
        "firma_id": pulita["firma_id"],
        "versione": pulita["versione"],
        "montabile": False,
        "bloccato": False,
        "blocco": None,
        "file": None,
        "durata_sec": None,
        "sha256_atteso": None,
        "sha256_effettivo": None,
        "posizione": pulita["posizione"],
        "volume": pulita["volume"],
        "ducking": pulita["ducking"],
        "istituzionale": istituzionale,
        "motivo": None,
        "chiamate_api": 0,
        "rigenera": False,
    }

    if stato == "spenta":
        esito["motivo"] = "firma disattivata esplicitamente dal progetto: non si monta nulla"
        return esito

    # da qui in poi si monta qualcosa: decidi *quale*
    origine = pulita["origine"] or ""
    firma_id = pulita["firma_id"]
    versione = pulita["versione"]

    if stato == "non_specificata":
        snapshot = pulita["snapshot"]
        if snapshot and snapshot.get("firma_id"):
            firma_id = str(snapshot["firma_id"])
            versione = snapshot.get("versione")
            origine = origine or "snapshot"
        else:
            predefinita = libreria.get("predefinita")
            if predefinita:
                firma_id = str(predefinita)
                origine = origine or "predefinita"
        if not firma_id:
            # nessuna scelta e nessuna predefinita: se l'istituzionale è integro è lui,
            # altrimenti non si monta niente (mai una firma «simile»)
            if istituzionale["integro"]:
                firma_id = ID_ISTITUZIONALE
                origine = origine or "istituzionale"
            else:
                esito.update(
                    bloccato=True,
                    blocco=_blocco(
                        "firma_non_disponibile",
                        "nessuna firma scelta e nessun asset istituzionale integro: il montaggio si blocca",
                    ),
                    motivo="nessuna firma disponibile",
                )
                return esito

    firma_id = str(firma_id)
    voce = _voce(firme, firma_id)

    if voce is None:
        # compatibilità conservativa: un progetto *legacy* già referenziato all'istituzionale
        # senza scelta esplicita resta dov'è; un ID **scelto** e sparito invece blocca.
        if firma_id == ID_ISTITUZIONALE and stato == "non_specificata" and istituzionale["integro"]:
            voce = None  # si usa l'istituzionale verificato, più sotto
        else:
            esito.update(
                firma_id=firma_id,
                bloccato=True,
                blocco=_blocco(
                    "firma_non_disponibile",
                    f"la firma «{firma_id}» è stata scelta ma non è in libreria",
                    firma_id=firma_id,
                ),
                motivo="firma scelta non disponibile: nessun ripiego silenzioso",
            )
            return esito

    if voce is None:  # istituzionale senza voce di libreria
        if not istituzionale["integro"]:
            esito.update(
                bloccato=True,
                blocco=_blocco(
                    "istituzionale_alterato",
                    "l'asset istituzionale non corrisponde all'impronta approvata",
                ),
                motivo="integrità dell'asset istituzionale non verificata",
            )
            return esito
        esito.update(
            firma_id=ID_ISTITUZIONALE,
            versione=1,
            file=istituzionale["file"],
            durata_sec=istituzionale["durata_sec"],
            sha256_atteso=SHA_ISTITUZIONALE,
            sha256_effettivo=istituzionale["sha256_effettivo"],
            montabile=True,
            origine=origine or "istituzionale",
            motivo="firma istituzionale approvata (zero chiamate)",
        )
        esito["impronta_firma"] = _impronta_firma(esito)
        return esito

    estratta = _versione(voce, versione)
    if not estratta["trovata"]:
        esito.update(
            firma_id=firma_id,
            bloccato=True,
            blocco=_blocco(
                "firma_non_disponibile",
                f"la versione {versione} della firma «{firma_id}» non esiste "
                f"(disponibili: {estratta['disponibili']})",
                firma_id=firma_id,
                versione=versione,
                disponibili=estratta["disponibili"],
            ),
            motivo="versione scelta non disponibile",
        )
        return esito

    file_firma = Path(str(estratta.get("file") or "")) if estratta.get("file") else None
    if firma_id == ID_ISTITUZIONALE:
        # l'istituzionale passa sempre dal controllo di integrità forte
        if not istituzionale["integro"]:
            esito.update(
                firma_id=firma_id,
                versione=estratta["versione"],
                bloccato=True,
                blocco=_blocco(
                    "istituzionale_alterato",
                    "l'asset istituzionale non corrisponde all'impronta approvata",
                ),
                motivo="integrità dell'asset istituzionale non verificata",
            )
            return esito
        file_firma = Path(istituzionale["file"]) if istituzionale["file"] else file_firma

    if not file_firma or not file_firma.is_file():
        esito.update(
            firma_id=firma_id,
            versione=estratta["versione"],
            bloccato=True,
            blocco=_blocco(
                "firma_non_disponibile",
                f"il file della firma «{firma_id}» v{estratta['versione']} non è leggibile",
                firma_id=firma_id,
            ),
            motivo="file della firma assente",
        )
        return esito

    effettivo = sha_file(file_firma) if verifica_hash else None
    atteso = str(estratta.get("sha256") or "") or None
    if verifica_hash and atteso and effettivo != atteso:
        esito.update(
            firma_id=firma_id,
            versione=estratta["versione"],
            file=str(file_firma),
            sha256_atteso=atteso,
            sha256_effettivo=effettivo,
            bloccato=True,
            blocco=_blocco(
                "asset_alterato",
                f"il file della firma «{firma_id}» non corrisponde all'hash registrato",
                firma_id=firma_id,
            ),
            motivo="asset della firma alterato dopo l'approvazione",
        )
        return esito

    if not bool(voce.get("approvata", True)):
        esito.update(
            firma_id=firma_id,
            versione=estratta["versione"],
            file=str(file_firma),
            sha256_atteso=atteso,
            sha256_effettivo=effettivo,
            bloccato=True,
            blocco=_blocco(
                "firma_non_approvata",
                f"la firma «{firma_id}» non è ancora approvata in libreria",
                firma_id=firma_id,
            ),
            motivo="firma non approvata",
        )
        return esito

    esito.update(
        firma_id=firma_id,
        versione=estratta["versione"],
        file=str(file_firma),
        durata_sec=estratta.get("durata_sec") or voce.get("durata_sec"),
        sha256_atteso=atteso,
        sha256_effettivo=effettivo,
        montabile=True,
        origine=origine or "progetto",
        motivo=f"firma «{firma_id}» v{estratta['versione']} risolta e verificata (zero chiamate)",
    )
    esito["impronta_firma"] = _impronta_firma(esito)
    return esito


def _impronta_firma(esito: Mapping[str, Any]) -> str:
    """L'impronta che entra nel nodo audio: asset effettivo, non nome mostrato (F0.1)."""
    from kora_studio.core.impronte import impronta

    return impronta(
        {
            "firma_id": esito.get("firma_id"),
            "versione": esito.get("versione"),
            "sha256": esito.get("sha256_atteso") or esito.get("sha256_effettivo"),
            "file": esito.get("file"),
            "durata_sec": esito.get("durata_sec"),
            "posizione": esito.get("posizione"),
            "volume": esito.get("volume"),
            "ducking": esito.get("ducking"),
            "montabile": esito.get("montabile"),
        }
    )


# --------------------------------------------------------------------------- #
# protezione dell'istituzionale e divieto di promozione (Q3)
# --------------------------------------------------------------------------- #


def puo_promuovere(base: Optional[Path] = None) -> dict[str, Any]:
    """La promozione ad asset ufficiale è vietata (Q3). Nessuna eccezione implicita."""
    return {
        "consentito": False,
        "motivo": (
            "Q3 (mandato v2.1): la firma istituzionale non è sostituibile nel flusso "
            "ordinario. Le nuove firme sono asset indipendenti e versionati in libreria."
        ),
        "richiede": "decisione straordinaria del Product Owner, non prevista dalla Fase 0",
    }


def promuovi_ad_ufficiale(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
    """Non scrive nulla: risponde con il divieto. Esiste per rendere esplicito il rifiuto."""
    return {"ok": False, **puo_promuovere()}


def guardia_approvazione_legacy(ident: str, base: Optional[Path] = None) -> dict[str, Any]:
    """Perché ``sonic_signature.approva_variante`` non va più chiamata nel flusso normale.

    La funzione della baseline copia l'ufficiale in ``ufficiale_precedente_<data>.mp3`` e
    promuove la variante: è una sostituzione dell'asset istituzionale. F0.2 non la modifica
    (nessuna patch distruttiva nella Fase 0) ma la **affianca**: qui si spiega il divieto e
    si indica l'alternativa.
    """
    return {
        "consentito": False,
        "funzione": "kora_studio.agents.sonic_signature.approva_variante",
        "ident": ident,
        "motivo": (
            "promuoverebbe la variante ad asset ufficiale, sostituendo la firma istituzionale"
        ),
        "alternativa": "kora_studio.core.firma_resolver.approva_in_libreria",
        "garanzia": "con approva_in_libreria l'asset ufficiale non è mai destinazione di scrittura",
    }


def _momento() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def approva_in_libreria(
    variante_id: str,
    *,
    base: Optional[Path] = None,
    nome: Optional[str] = None,
) -> dict[str, Any]:
    """Registra una variante come **nuova firma approvata in libreria**.

    Non copia, non sposta e non riscrive l'asset ufficiale: aggiunge una voce a
    ``libreria.json`` che punta al file della variante, con SHA-256 ricalcolato.
    Restituisce anche lo stato dell'istituzionale **prima e dopo**: se cambia, è un errore.
    """
    from kora_studio.agents import signature_library, sonic_signature

    prima = verifica_istituzionale(base)
    # ATTENZIONE alle convenzioni dei moduli della baseline:
    #   signature_library vuole la cartella **brand**; sonic_signature vuole
    #   la cartella **sonic_signature**. Qui si passano entrambe correttamente.
    cartella_audio = _base_brand(base) / "sonic_signature"
    percorso = sonic_signature.percorso_variante(variante_id, cartella_audio)
    if percorso is None or not Path(percorso).is_file():
        return {"ok": False, "motivo": f"variante non trovata: {variante_id}"}
    file_variante = Path(percorso)
    sha = sha_file(file_variante)

    if prima["file"] and file_variante.resolve() == Path(str(prima["file"])).resolve():
        return {
            "ok": False,
            "motivo": "il file indicato è l'asset istituzionale: non si registra come nuova firma",
        }

    indice = signature_library._leggi_indice(base)  # struttura della libreria, sola lettura finora
    firme = [v for v in (indice.get("firme") or []) if isinstance(v, dict)]
    esistenti = {str(v.get("sha256")) for v in firme if v.get("sha256")}
    if sha in esistenti:
        return {
            "ok": False,
            "motivo": "esiste già una firma in libreria con lo stesso SHA-256",
            "sha256": sha,
        }

    meta = {}
    percorso_meta = sonic_signature.cartella_varianti(cartella_audio) / variante_id / "meta.json"
    if percorso_meta.is_file():
        try:
            meta = json.loads(percorso_meta.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            meta = {}

    base_nome = nome or variante_id
    nuovo_id = signature_library.prossimo_id(base_nome, base)
    voce = {
        "id": nuovo_id,
        "nome": base_nome,
        "versione": 1,
        "testo": meta.get("testo"),
        "profilo": meta.get("profilo"),
        "velocita": meta.get("velocita"),
        "emozione": meta.get("emozione"),
        "durata_sec": meta.get("durata_sec"),
        "sha256": sha,
        "file": str(file_variante),
        "approvata": True,
        "origine": "variante_locale",
        "derivata_da": variante_id,
        "creata_il": _momento(),
    }
    firme.append(voce)
    indice["firme"] = firme
    signature_library._scrivi_indice(indice, base)

    dopo = verifica_istituzionale(base)
    invariato = (
        prima.get("sha256_effettivo") == dopo.get("sha256_effettivo")
        and prima.get("file") == dopo.get("file")
    )
    return {
        "ok": True,
        "firma": voce,
        "istituzionale_prima": prima,
        "istituzionale_dopo": dopo,
        "istituzionale_invariato": invariato,
        "promozione": puo_promuovere(base),
    }


def capacita() -> dict[str, Any]:
    """Cosa questo resolver fa e non fa, in forma dichiarativa (per GUI e rapporti)."""
    from kora_studio.agents import signature_library

    return {
        "protocollo": PROTOCOLLO,
        "risolve_per": ["id", "versione", "sha256"],
        "blocca": list(RIMEDI.keys()),
        "promozione_ad_ufficiale": False,
        "sintesi_abilitata": bool(getattr(signature_library, "SINTESI_ABILITATA", False)),
        "chiamate_api": 0,
        "scrive": ["libreria.json (solo con approva_in_libreria)"],
        "non_scrive": [
            "asset istituzionale",
            "file delle varianti",
            "progetti",
            "database",
            "revisioni",
        ],
    }


def coerenza_costanti() -> dict[str, Any]:
    """L'hash atteso qui deve essere **lo stesso** che la baseline considera ufficiale.

    Due costanti uguali in due moduli sono una duplicazione accettabile solo se qualcuno
    la controlla: questo controllo esiste perché venga eseguito dai test di Fase 0.
    """
    from kora_studio.agents import sonic_signature

    atteso_baseline = str(getattr(sonic_signature, "SHA256_UFFICIALE", "") or "")
    return {
        "sha_istituzionale": SHA_ISTITUZIONALE,
        "sha_baseline": atteso_baseline,
        "coerenti": atteso_baseline == SHA_ISTITUZIONALE,
    }

