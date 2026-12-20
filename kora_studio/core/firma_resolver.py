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
    "hash_mancante": (
        "reimporta l'asset: senza hash dichiarato non si può verificare",
        "seleziona una firma approvata con hash registrato",
        "disattiva la firma per questo Reel",
    ),
    "legacy_da_verificare": (
        "apri il progetto e scegli esplicitamente la firma",
        "conferma la predefinita della libreria per questo Reel",
        "disattiva la firma: il progetto resta senza firma finché non decidi",
    ),
}


# --------------------------------------------------------------------------- #
# lettura dell'ambiente (sola lettura)
# --------------------------------------------------------------------------- #


def _cartella_firma(base: Optional[Path]) -> Path:
    """La cartella che contiene ``meta.json`` e l'asset, da qualunque forma arrivi.

    Tre casi, tutti legittimi:

    * ``None`` → ``DATA_DIR/brand/sonic_signature`` (installazione reale);
    * la cartella **della firma** (``…/brand/sonic_signature`` o una cartella di
      collaudo con ``meta.json``) → così com'è;
    * la **brand dir** → ``brand/sonic_signature``.

    Serve perché la facciata storica ``sonic_signature.risolvi_per_reel`` passa la
    cartella della firma e ``signature_library`` passa la brand dir (Fase 0-ter).
    """
    from kora_studio.agents import sonic_signature

    if base is None:
        radice = getattr(sonic_signature, "DATA_DIR", None)
        if radice is None:  # pragma: no cover - difesa
            from kora_studio.config import DATA_DIR as radice
        return Path(radice) / "brand" / "sonic_signature"
    percorso = Path(base)
    if percorso.name == "sonic_signature" or (percorso / "meta.json").is_file():
        return percorso
    return percorso / "sonic_signature"


def _base_brand(base: Optional[Path]) -> Path:
    """La brand dir, da qualunque forma arrivi la base.

    3.7.5.3 (Fase 0-ter) — la facciata storica ``sonic_signature.risolvi_per_reel``
    passa la cartella **della firma** (``…/brand/sonic_signature``), non la brand dir:
    qui si normalizza una volta sola, così i consumatori possono continuare a passare
    ciò che passavano. Senza base si usa la radice del modulo ``sonic_signature``,
    che è la stessa dell'installazione ma anche quella che i collaudi isolano.
    """
    from kora_studio.agents import sonic_signature

    if base is not None:
        percorso = Path(base)
        if percorso.name == "sonic_signature" or (percorso / "meta.json").is_file():
            percorso = percorso.parent
        return percorso
    radice = getattr(sonic_signature, "DATA_DIR", None)
    if radice is None:  # pragma: no cover - difesa
        from kora_studio.config import DATA_DIR as radice
    return Path(radice) / "brand"


def verifica_istituzionale(base: Optional[Path] = None) -> dict[str, Any]:
    """L'asset ufficiale è quello approvato? Hash ricalcolato dal file, non dalla libreria."""
    from kora_studio.agents import sonic_signature

    cartella = _cartella_firma(base)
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


def _presente(dati: Any, chiave: str) -> bool:
    """Presenza vera: ``0`` e ``False`` sono valori, non assenze (V06)."""
    return isinstance(dati, Mapping) and chiave in dati and dati[chiave] is not None


def _primo(sorgenti: Sequence[Mapping[str, Any]], chiavi: Sequence[str]) -> Any:
    """Il primo valore **presente** fra le chiavi indicate, nell'ordine dato."""
    for sorgente in sorgenti:
        for chiave in chiavi:
            if _presente(sorgente, chiave):
                return sorgente[chiave]
    return None


def normalizza_decisione(decisione: Optional[Mapping[str, Any]]) -> dict[str, Any]:
    """Accetta sia l'uscita di ``firma.decisione()`` sia un blocco compatto.

    Regole (Fase 0-bis, V06):

    * uno ``stato`` dichiarato **vince** sempre sul booleano legacy ``abilitata``;
    * ``0`` e ``false`` sono valori: ``volume: 0`` resta zero, ``ducking_musica: false``
      resta falso;
    * i parametri di montaggio (posizione, punto, ingresso, volumi, ducking, dissolvenze)
      vengono **trasportati** così come sono, con i nomi canonici (V08).
    """
    dati = dict(decisione or {})
    firma = dati.get("firma") if isinstance(dati.get("firma"), dict) else {}
    config = dati.get("config") if isinstance(dati.get("config"), dict) else {}

    grezzo = str(_primo([dati, config], ("stato",)) or "").strip().lower()
    if grezzo in ("spenta", "spento", "disattivata", "off", "no", "disabilitata"):
        stato, stato_origine = "spenta", "esplicito"
    elif grezzo in ("attiva", "attivo", "accesa", "on", "sì", "si", "abilitata"):
        stato, stato_origine = "attiva", "esplicito"
    elif grezzo in ("non_specificata", "assente", "ereditata", "default"):
        stato, stato_origine = "non_specificata", "esplicito"
    elif _presente(dati, "abilitata") or _presente(dati, "abilitato"):
        valore = _primo([dati], ("abilitata", "abilitato"))
        stato, stato_origine = ("attiva" if valore else "spenta"), "abilitata"
    elif _presente(config, "abilitata") or _presente(config, "abilitato"):
        valore = _primo([config], ("abilitata", "abilitato"))
        stato, stato_origine = ("attiva" if valore else "spenta"), "abilitata"
    else:
        stato, stato_origine = "non_specificata", "assente"

    firma_id = _primo([dati, firma, config], ("firma_id", "id"))
    versione = _primo([dati, firma, config], ("versione",))
    try:
        versione = int(versione) if versione is not None else None
    except (TypeError, ValueError):
        versione = None

    def _numero(chiavi: Sequence[str], *sorgenti: Mapping[str, Any]) -> Any:
        valore = _primo(list(sorgenti), chiavi)
        if valore is None:
            return None
        try:
            return float(valore)
        except (TypeError, ValueError):
            return None

    posizione = _primo([config, dati], ("posizione",))
    punto_sec = _numero(("punto_sec", "secondo", "secondi"), config, dati)
    ingresso_sec = _numero(("ingresso_secondi", "ingresso_sec", "ingresso"), config, dati)
    volume = _numero(("volume",), config, dati)
    livello_ducking = _numero(("livello_ducking", "livello_inferiore", "ducking_livello"), config, dati)
    fade_in = _numero(("fade_in_sec", "dissolvenza_ingresso_sec"), config, dati)
    fade_out = _numero(("fade_out_sec", "dissolvenza_uscita_sec"), config, dati)
    dissolvenza_finale = _numero(("dissolvenza_finale_sec",), config, dati, dati.get("progetto") or {})
    ducking = _primo([config, dati], ("ducking_musica", "ducking"))
    if isinstance(ducking, Mapping):  # alcune versioni usano un blocco annidato
        livello_ducking = livello_ducking if livello_ducking is not None else _numero(
            ("livello", "livello_inferiore"), ducking
        )
        ducking = ducking.get("attivo", ducking.get("abilitato", True))

    return {
        "stato": stato,
        "stato_origine": stato_origine,
        "firma_id": str(firma_id) if firma_id else None,
        "versione": versione,
        "origine": dati.get("origine"),
        "posizione": str(posizione).strip().lower() if posizione else None,
        "punto_sec": punto_sec,
        "secondo": punto_sec,
        "ingresso_sec": ingresso_sec,
        "volume": volume,
        "ducking": ducking,
        "ducking_musica": ducking,
        "livello_ducking": livello_ducking,
        "fade_in_sec": fade_in,
        "fade_out_sec": fade_out,
        "dissolvenza_finale_sec": dissolvenza_finale,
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
    ricalcola la scelta per conto proprio. Regole della Fase 0-bis:

    * l'hash si verifica **sempre**: ``verifica_hash=False`` non è una scorciatoia e viene
      dichiarato come rifiutato (V07);
    * una firma senza hash dichiarato **non** è montabile (V07);
    * un progetto senza scelta e senza snapshot non eredita un default nuovo della
      libreria: si blocca e si chiede una decisione (V07, nessun retrofit);
    * i parametri di posizionamento escono normalizzati e vengono usati da tutti (V08).
    """
    pulita = normalizza_decisione(decisione)
    stato = pulita["stato"]
    istituzionale = verifica_istituzionale(base)
    libreria = _libreria(base)
    firme = list(libreria.get("firme") or [])

    esito: dict[str, Any] = {
        "protocollo": PROTOCOLLO,
        "stato": stato,
        "stato_origine": pulita["stato_origine"],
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
        "sha256_verificato": False,
        # parametri canonici di montaggio: una sola verità per timeline, mix e manifest
        "posizione": pulita["posizione"] or "outro",
        "punto_sec": pulita["punto_sec"],
        "secondo": pulita["punto_sec"],
        "ingresso_sec": pulita["ingresso_sec"],
        "volume": pulita["volume"],
        "ducking": pulita["ducking"],
        "ducking_musica": pulita["ducking_musica"],
        "livello_ducking": pulita["livello_ducking"],
        "fade_in_sec": pulita["fade_in_sec"],
        "fade_out_sec": pulita["fade_out_sec"],
        "dissolvenza_finale_sec": pulita["dissolvenza_finale_sec"],
        "istituzionale": istituzionale,
        "motivo": None,
        "chiamate_api": 0,
        "rigenera": False,
        "verifica_hash_richiesta": bool(verifica_hash),
        "bypass_rifiutato": not bool(verifica_hash),
    }
    if not verifica_hash:
        esito["nota_verifica"] = (
            "verifica_hash=False non è ammesso: l'hash è stato verificato comunque "
            "(V07: nessun bypass di verifica nel montaggio)"
        )

    if stato == "spenta":
        esito["motivo"] = "firma disattivata esplicitamente dal progetto: non si monta nulla"
        return esito

    origine = str(pulita["origine"] or "")
    firma_id = pulita["firma_id"]
    versione = pulita["versione"]

    if stato == "non_specificata":
        snapshot = pulita["snapshot"]
        if snapshot and snapshot.get("firma_id"):
            firma_id = str(snapshot["firma_id"])
            versione = snapshot.get("versione") if snapshot.get("versione") is not None else versione
            origine = origine or "snapshot"
        else:
            predefinita = libreria.get("predefinita")
            nuovo_reel = origine.strip().lower() in ("nuovo", "nuovo_reel", "creazione")
            if predefinita and (nuovo_reel or str(predefinita) == ID_ISTITUZIONALE):
                firma_id = str(predefinita)
                origine = origine or ("default_libreria" if nuovo_reel else "predefinita")
            elif predefinita:
                # un default nuovo non si applica a un progetto che non lo ha mai scelto
                esito.update(
                    firma_id=str(predefinita),
                    origine=origine or "predefinita",
                    bloccato=True,
                    blocco=_blocco(
                        "legacy_da_verificare",
                        "il progetto non dichiara la firma e la libreria ha una predefinita: "
                        "applicarla sarebbe un retrofit, serve una decisione esplicita",
                        predefinita=str(predefinita),
                    ),
                    motivo="progetto legacy ambiguo: nessun default applicato d'ufficio",
                )
                return esito
            elif istituzionale["integro"]:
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

    if firma_id == ID_ISTITUZIONALE:
        # 3.7.5.3 — l'asset istituzionale si risolve **dal meta e dall'hash**, non da
        # `libreria.json`: una voce di libreria vecchia senza sha256 non può bloccare
        # la firma ufficiale, e un asset alterato resta comunque non montabile.
        if not istituzionale["integro"]:
            esito.update(
                firma_id=ID_ISTITUZIONALE,
                versione=versione or 1,
                bloccato=True,
                blocco=_blocco(
                    "istituzionale_alterato",
                    "l'asset istituzionale non corrisponde all'impronta approvata"
                    if istituzionale["esiste"]
                    else "asset istituzionale assente: impossibile verificarlo",
                    sha256_atteso=SHA_ISTITUZIONALE,
                    sha256_effettivo=istituzionale["sha256_effettivo"],
                ),
                motivo="integrità dell'asset istituzionale non verificata",
                sha256_atteso=SHA_ISTITUZIONALE,
                sha256_effettivo=istituzionale["sha256_effettivo"],
            )
            return esito
        esito.update(
            firma_id=ID_ISTITUZIONALE,
            versione=versione or 1,
            file=istituzionale["file"],
            durata_sec=istituzionale["durata_sec"],
            sha256_atteso=SHA_ISTITUZIONALE,
            sha256_effettivo=istituzionale["sha256_effettivo"],
            sha256_verificato=True,
            montabile=True,
            origine=origine or "istituzionale",
            motivo=(
                "firma richiesta dal progetto: si monta l'asset approvato (zero chiamate)"
                if stato == "attiva"
                else "firma istituzionale approvata (zero chiamate)"
            ),
        )
        esito["impronta_firma"] = _impronta_firma(esito)
        return esito

    if voce is None:
        # 3.7.5.3 — l'asset istituzionale non vive in `libreria.json`: si risolve dal
        # meta e dall'hash. Se è integro si monta anche quando il progetto lo sceglie
        # esplicitamente; se è alterato il blocco resta (protezione invariata).
        if firma_id == ID_ISTITUZIONALE and istituzionale["integro"]:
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
            sha256_verificato=istituzionale["sha256_effettivo"] == SHA_ISTITUZIONALE,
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

    atteso = str(estratta.get("sha256") or "") or None
    if not atteso:
        esito.update(
            firma_id=firma_id,
            versione=estratta["versione"],
            file=str(file_firma),
            bloccato=True,
            blocco=_blocco(
                "hash_mancante",
                f"la firma «{firma_id}» non dichiara l'hash del file: impossibile verificare "
                "che sia quella approvata",
                firma_id=firma_id,
            ),
            motivo="hash atteso assente: nessun montaggio senza verifica",
        )
        return esito

    effettivo = sha_file(file_firma)
    if effettivo != atteso:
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
        sha256_verificato=effettivo == atteso,
        montabile=True,
        origine=origine or "progetto",
        motivo=f"firma «{firma_id}» v{estratta['versione']} risolta e verificata (zero chiamate)",
    )
    esito["impronta_firma"] = _impronta_firma(esito)
    return esito


def risolvi_per_reel(
    decisione_o_config: Optional[Mapping[str, Any]],
    *,
    base: Optional[Path] = None,
    client: Any = None,
) -> dict[str, Any]:
    """La firma da montare in un Reel — **unico** contratto per i consumatori operativi.

    Accetta la decisione di ``agents.firma.decisione()`` oppure il suo blocco ``config``
    (la forma storica). Restituisce la forma che mixer, director, piano di composizione,
    anteprima, render e QC già leggono (``file``, ``durata_sec``, ``montabile``, ``riuso``,
    ``testo``, ``motivo``, ``config``, ``chiamate_api``) **riempita dal resolver canonico**
    :func:`risolvi`: nessuna risoluzione parallela, nessun ripiego silenzioso.

    Non sintetizza mai. ``client`` è accettato per compatibilità e **ignorato**: la firma si
    riusa o non si monta, e l'ignoranza del client è dichiarata in ``sintesi: False``.
    """
    from kora_studio.agents import sonic_signature

    dati: dict[str, Any] = dict(decisione_o_config or {}) if isinstance(decisione_o_config, Mapping) else {}
    config: dict[str, Any] = {}
    if isinstance(dati.get("config"), Mapping):
        config = dict(dati["config"])  # type: ignore[arg-type]
    else:
        config = dict(dati)

    abilitata = dati.get("abilitata")
    if abilitata is None:
        abilitata = bool(config.get("abilitata"))
    stato_dichiarato = str(dati.get("stato") or "").strip().lower()
    if stato_dichiarato == "spenta":
        abilitata = False

    base_risposta: dict[str, Any] = {
        "protocollo": PROTOCOLLO,
        "contratto": "kora-firma-risoluzione/1",
        "richiesta": bool(abilitata),
        "montabile": False,
        "riuso": False,
        "file": None,
        "durata_sec": None,
        "testo": config.get("testo"),
        "config": config,
        "sintesi": False,
        "chiamate_api": 0,
        "client_ignorato": client is not None,
        "origine": dati.get("origine"),
    }
    if not abilitata:
        return {**base_risposta, "motivo": "firma disattivata", "bloccato": False, "blocco": None}

    firma_dichiarata = dati.get("firma") if isinstance(dati.get("firma"), Mapping) else {}
    firma_id = str(
        config.get("firma_id") or (firma_dichiarata or {}).get("id") or ID_ISTITUZIONALE
    )
    posizione = str(config.get("posizione") or "outro").strip().lower()
    punto = config.get("punto_sec")
    if punto is None and posizione in ("secondi", "secondo", "secondo_dichiarato"):
        punto = config.get("ingresso_secondi")
    ingresso = config.get("ingresso_sec", config.get("ingresso_secondi"))

    decisione_canonica: dict[str, Any] = {
        "stato": "attiva",
        "firma_id": firma_id,
        "versione": config.get("versione") or (firma_dichiarata or {}).get("versione"),
        "origine": dati.get("origine") or "progetto",
        "posizione": posizione,
        "punto_sec": punto,
        "ingresso_sec": ingresso,
        "volume": config.get("volume"),
        "ducking_musica": config.get("ducking_musica"),
        "livello_inferiore": config.get("livello_ducking", config.get("livello_inferiore")),
        "fade_in_sec": config.get("fade_in_sec"),
        "fade_out_sec": config.get("fade_out_sec"),
        "dissolvenza_finale_sec": config.get("dissolvenza_finale_sec"),
    }
    esito = risolvi(decisione_canonica, base=base)

    meta = {}
    try:
        meta = sonic_signature.leggi_meta(_cartella_firma(base)) or {}
    except Exception:  # descrittivo: un meta illeggibile non deve fermare il montaggio
        meta = {}
    impronta_richiesta = sonic_signature.impronta_parametri(config)
    istituzionale_presente = bool((esito.get("istituzionale") or {}).get("approvato"))
    parametri_diversi = bool(
        firma_id == ID_ISTITUZIONALE
        and istituzionale_presente
        and impronta_richiesta
        and impronta_richiesta != sonic_signature.IMPRONTA_APPROVATA
    )

    risposta = {
        **base_risposta,
        "montabile": bool(esito.get("montabile")),
        "riuso": bool(esito.get("montabile")),
        "file": esito.get("file"),
        "durata_sec": esito.get("durata_sec"),
        "testo": esito.get("testo") or meta.get("testo") or config.get("testo"),
        "motivo": esito.get("motivo"),
        "bloccato": bool(esito.get("bloccato")),
        "blocco": esito.get("blocco"),
        "firma_id": esito.get("firma_id") or firma_id,
        "versione": esito.get("versione"),
        "sha256": esito.get("sha256_verificato") and esito.get("sha256_effettivo") or None,
        "sha256_atteso": esito.get("sha256_atteso"),
        "sha256_effettivo": esito.get("sha256_effettivo"),
        "sha256_verificato": bool(esito.get("sha256_verificato")),
        "istituzionale": esito.get("istituzionale"),
        "posizione": esito.get("posizione"),
        "punto_sec": esito.get("punto_sec"),
        "ingresso_sec": esito.get("ingresso_sec"),
        "volume": esito.get("volume"),
        "ducking_musica": esito.get("ducking_musica"),
        "livello_ducking": esito.get("livello_ducking"),
        "fade_in_sec": esito.get("fade_in_sec"),
        "fade_out_sec": esito.get("fade_out_sec"),
        "impronta_richiesta": impronta_richiesta,
        "impronta_firma": esito.get("impronta_firma"),
        "parametri_diversi": parametri_diversi,
        "parametri_confrontabili": istituzionale_presente,
        "coerenza_brand": {
            "ok": (not parametri_diversi) if istituzionale_presente else None,
            "dichiarato": impronta_richiesta,
            "effettivo": sonic_signature.IMPRONTA_APPROVATA,
            "nota": (
                "asset istituzionale assente in questo ambiente: confronto non eseguibile"
                if not istituzionale_presente
                else (
                    "i parametri del progetto differiscono da quelli approvati: "
                    "si usa l'asset approvato, la differenza è dichiarata (nessun ricampionamento)"
                    if parametri_diversi
                    else "parametri coerenti con l'asset approvato"
                )
            ),
        },
    }
    return risposta


def _impronta_firma(esito: Mapping[str, Any]) -> str:
    """L'impronta che entra nel nodo audio: asset effettivo **e parametri** (F0.1, V09)."""
    from kora_studio.core.impronte import impronta

    return impronta(
        {
            "firma_id": esito.get("firma_id"),
            "versione": esito.get("versione"),
            "sha256": esito.get("sha256_atteso") or esito.get("sha256_effettivo"),
            "file": esito.get("file"),
            "durata_sec": esito.get("durata_sec"),
            "posizione": esito.get("posizione"),
            "punto_sec": esito.get("punto_sec"),
            "ingresso_sec": esito.get("ingresso_sec"),
            "volume": esito.get("volume"),
            "ducking_musica": esito.get("ducking_musica"),
            "livello_ducking": esito.get("livello_ducking"),
            "fade_in_sec": esito.get("fade_in_sec"),
            "fade_out_sec": esito.get("fade_out_sec"),
            "dissolvenza_finale_sec": esito.get("dissolvenza_finale_sec"),
        }
    )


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

