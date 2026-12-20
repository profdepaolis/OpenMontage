"""F0.4 — Contratto canonico degli elementi testuali.

Perché esiste
-------------
Nella baseline un elemento testuale è un dizionario con campi piatti
(``testo``, ``inizio``, ``fine``, ``stile``, ``origine``) che convive con campi annidati
in arrivo dal JSON, con i preset di ``typography`` e con le sovrascritture manuali. Tre
moduli (``testi``, ``typography``, ``piano_composizione``) lo interpretano ciascuno a modo
proprio: da qui il rischio di **doppio rendering** della stessa scritta.

Questo modulo definisce **un** contratto, versionato, con:

* schema esplicito: contenuto, ruolo, stile, geometria, timing, motion, engine, template,
  provenienza per campo;
* **precedenze per campo e per presenza**: manuale > esplicito del JSON > preset/ruolo >
  default. ``0``, ``false`` e ``""`` sono valori, non assenze;
* compatibilità con il formato legacy: lettura dei campi piatti, scrittura nella stessa
  forma, conflitti **dichiarati** quando piatto e annidato dicono cose diverse;
* **un solo responsabile del rendering** per elemento: ``engine`` è un valore singolo, e
  un motore non disponibile produce un fallback **esplicito**, non silenzioso.

Non disegna nulla e non importa il motore nativo: il renderer resta quello della baseline
(``hyperframes_captions`` / ``text_overlay``), scelto dall'``engine`` dichiarato.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping, Optional, Sequence

PROTOCOLLO = "kora-elemento-testo/1"
VERSIONE_SCHEMA = 1

ENGINE_AMMESSI = ("nativo", "hyperframes")

#: Ruoli già usati dalla baseline (``testi.RUOLI``): vanno preservati.
RUOLI_LEGACY = ("titolo", "editoriale", "cta", "nota", "payoff")

#: Ruoli ammessi dal contratto (sovrainsieme di quelli legacy).
RUOLI = RUOLI_LEGACY + (
    "data",
    "lower_third",
    "brand_signature",
    "sottotitolo",
    "altro",
)

#: Alias piatti del formato legacy → percorso canonico.
ALIAS_PIATTI = {
    "testo": "contenuto",
    "inizio": "timing.in",
    "fine": "timing.out",
}

#: Default dichiarati. Non sono «invenzioni»: sono la base della piramide di precedenza
#: e ognuno compare nella provenienza del campo che lo usa.
DEFAULT: dict[str, Any] = {
    "ruolo": "editoriale",
    "contenuto": "",
    "attivo": True,
    "geometria": {
        "x": 0.5,
        "y": 0.5,
        "ancora": "center",
        "rotazione": 0.0,
        "larghezza_max": 0.82,
        "allineamento": "center",
        "ordine": 0,
        "safe_area": True,
    },
    "timing": {"in": 0.0, "out": 1.0, "riferimento": "scena"},
    "motion": {
        "ingresso": "fade",
        "uscita": "fade",
        "per": "elemento",
        "easing": "easeOutCubic",
    },
    "engine": "nativo",
    "template": None,
}

#: Campi che un elemento può portare senza essere «ignorato».
CAMPI_NOTI = frozenset(
    {
        "protocollo",
        "versione_schema",
        "id",
        "scena",
        "ruolo",
        "contenuto",
        "testo",
        "attivo",
        "stile",
        "geometria",
        "timing",
        "motion",
        "engine",
        "template",
        "provenienza",
        "origine",
        "stile_origine",
        "inizio",
        "fine",
        "stato",
        "indice",
        # chiavi di geometria che la baseline tiene dentro ``stile``
        "x",
        "y",
        "ancora",
        "rotazione",
        "larghezza_max",
        "allineamento",
        "ordine",
        "safe_area",
    }
)

#: Chiavi di geometria leggibili anche dentro ``stile`` (compatibilità baseline).
_GEOMETRIA_IN_STILE = (
    "x",
    "y",
    "ancora",
    "rotazione",
    "larghezza_max",
    "allineamento",
    "ordine",
    "safe_area",
)


# --------------------------------------------------------------------------- #
# utilità di presenza e di accesso
# --------------------------------------------------------------------------- #


def presente(dati: Optional[Mapping[str, Any]], chiave: str) -> bool:
    """Un campo è presente se esiste e non è ``None``.

    ``0``, ``False`` e ``""`` sono **valori**: non significano «mancante». È la regola
    che il documento ufficiale chiama «per campo e per presenza».
    """
    if not isinstance(dati, Mapping):
        return False
    return chiave in dati and dati[chiave] is not None


def _leggi(dati: Any, percorso: str) -> tuple[bool, Any]:
    corrente: Any = dati
    for pezzo in percorso.split("."):
        if not isinstance(corrente, Mapping) or pezzo not in corrente:
            return False, None
        corrente = corrente[pezzo]
    if corrente is None:
        return False, None
    return True, corrente


def _scrivi(dati: dict[str, Any], percorso: str, valore: Any) -> None:
    pezzi = percorso.split(".")
    corrente = dati
    for pezzo in pezzi[:-1]:
        successivo = corrente.get(pezzo)
        if not isinstance(successivo, dict):
            successivo = {}
            corrente[pezzo] = successivo
        corrente = successivo
    corrente[pezzi[-1]] = valore


def _appiattisci(dati: Any, prefisso: str = "") -> dict[str, Any]:
    """Da dizionario annidato a ``{"timing.in": 1.2, ...}``."""
    piatto: dict[str, Any] = {}
    if not isinstance(dati, Mapping):
        return piatto
    for chiave, valore in dati.items():
        percorso = f"{prefisso}{chiave}"
        if isinstance(valore, Mapping):
            piatto.update(_appiattisci(valore, f"{percorso}."))
        else:
            piatto[percorso] = valore
    return piatto


def _normalizza_id(
    elemento: Mapping[str, Any],
    *,
    scena: Optional[int],
    scene_uid: Optional[str],
    usati: Optional[set[str]],
) -> str:
    """Identificativo stabile: se c'è si conserva, altrimenti si usa lo schema della baseline."""
    grezzo = str(elemento.get("id") or "").strip()
    if grezzo:
        return grezzo
    from kora_studio.agents import testi as modulo_testi

    riferimento = scene_uid or (f"scena{int(scena):04d}" if scena is not None else None)
    return modulo_testi.nuovo_id(riferimento, usati or set())


# --------------------------------------------------------------------------- #
# normalizzazione con precedenze
# --------------------------------------------------------------------------- #


def _fonte_per_campo(
    *,
    manuale: Optional[Mapping[str, Any]],
    esplicito: Mapping[str, Any],
    preset: Optional[Mapping[str, Any]],
) -> dict[str, tuple[str, Any]]:
    """Per ogni campo: la prima fonte presente, con il suo nome.

    Ordine: **manuale > esplicito del JSON > preset/ruolo > default**.
    """
    piatto_manuale = _appiattisci(manuale or {})
    piatto_esplicito = _appiattisci(esplicito or {})
    piatto_preset = _appiattisci(preset or {})
    campi = set(piatto_manuale) | set(piatto_esplicito) | set(piatto_preset)
    # i default hanno una forma propria, non annidata
    for percorso in _percorsi_default():
        campi.add(percorso)
    scelte: dict[str, tuple[str, Any]] = {}
    for campo in sorted(campi):
        for fonte, sorgente in (
            ("manuale", piatto_manuale),
            ("json", piatto_esplicito),
            ("preset", piatto_preset),
        ):
            if campo in sorgente and sorgente[campo] is not None:
                scelte[campo] = (fonte, sorgente[campo])
                break
        else:
            ok, valore = _leggi(DEFAULT, campo)
            if ok:
                scelte[campo] = ("default", valore)
    return scelte


def _percorsi_default() -> list[str]:
    return list(_appiattisci(DEFAULT).keys())


def normalizza(
    elemento: Optional[Mapping[str, Any]] = None,
    *,
    scena: Optional[int] = None,
    scene_uid: Optional[str] = None,
    ruolo_default: Optional[str] = None,
    durata_scena: Optional[float] = None,
    preset: Optional[Mapping[str, Any]] = None,
    manuale: Optional[Mapping[str, Any]] = None,
    usati: Optional[set[str]] = None,
) -> dict[str, Any]:
    """Porta un elemento (legacy o canonico) al contratto ``kora-elemento-testo/1``.

    Non modifica l'ingresso. Restituisce ``provenienza`` per **ogni** campo usato.
    """
    grezzo = dict(elemento or {})
    # gli alias piatti diventano canonici solo se il campo annidato non esiste:
    # se esistono entrambi, li segnala ``importa`` e qui vince l'annidato.
    for piatto, canonico in ALIAS_PIATTI.items():
        if piatto in grezzo and canonical_present(grezzo, canonico) is False:
            _scrivi(grezzo, canonico, grezzo[piatto])
            grezzo.pop(piatto, None)

    # geometria dichiarata dentro lo stile (forma usata dalla baseline)
    stile = grezzo.get("stile") if isinstance(grezzo.get("stile"), dict) else {}
    geometria = grezzo.get("geometria") if isinstance(grezzo.get("geometria"), dict) else {}
    for chiave in _GEOMETRIA_IN_STILE:
        if chiave in stile and chiave not in geometria:
            geometria = {**geometria, chiave: stile[chiave]}
    if geometria:
        grezzo["geometria"] = geometria

    if durata_scena is not None:
        ok_out, _ = _leggi(grezzo, "timing.out")
        if not ok_out:
            _scrivi(grezzo, "timing.out", round(float(durata_scena), 4))

    if ruolo_default and not presente(grezzo, "ruolo"):
        grezzo["ruolo"] = ruolo_default

    if scena is not None and not presente(grezzo, "scena"):
        grezzo["scena"] = int(scena)

    scelte = _fonte_per_campo(manuale=manuale, esplicito=grezzo, preset=preset)

    risultato: dict[str, Any] = {
        "protocollo": PROTOCOLLO,
        "versione_schema": VERSIONE_SCHEMA,
        "id": _normalizza_id(grezzo, scena=scena, scene_uid=scene_uid, usati=usati),
        "scena": int(scena) if scena is not None else grezzo.get("scena"),
        "stile": dict(grezzo.get("stile") or {}),
        "provenienza": {},
    }
    for campo, (fonte, valore) in scelte.items():
        if campo.startswith("stile."):
            # lo stile non si sovrascrive a pezzi: si conserva com'è, con la sua provenienza
            risultato["provenienza"][campo] = fonte
            continue
        _scrivi(risultato, campo, valore)
        risultato["provenienza"][campo] = fonte

    # lo stile: provenienza complessiva dichiarata
    if risultato["stile"]:
        risultato["provenienza"].setdefault(
            "stile",
            "manuale" if (manuale or {}).get("stile") else "json",
        )

    # campi di servizio preservati (li usa la baseline: non si buttano)
    for campo in ("origine", "stile_origine", "stato"):
        if campo in grezzo:
            risultato[campo] = grezzo[campo]

    # normalizzazioni dichiarate
    risultato["ruolo"] = _ruolo(risultato.get("ruolo"))
    risultato["contenuto"] = str(risultato.get("contenuto") or "")
    risultato["attivo"] = bool(risultato.get("attivo", True))
    risultato["engine"] = _engine(risultato.get("engine"))
    timing = risultato.setdefault("timing", {})
    try:
        inizio = float(timing.get("in") or 0.0)
    except (TypeError, ValueError):
        inizio = 0.0
    try:
        fine = float(timing.get("out") or 0.0)
    except (TypeError, ValueError):
        fine = 0.0
    if durata_scena is not None:
        massimo = float(durata_scena)
        if fine > massimo:
            fine = massimo
            risultato["provenienza"].setdefault("timing.out", "default")
    if fine <= inizio:
        fine = round(inizio + 1.0, 4)
        risultato["provenienza"]["timing.out"] = risultato["provenienza"].get("timing.out", "default")
    timing["in"] = round(inizio, 4)
    timing["out"] = round(fine, 4)
    timing["riferimento"] = str(timing.get("riferimento") or "scena")
    if timing["riferimento"] not in ("scena", "assoluto"):
        timing["riferimento"] = "scena"
    return risultato


def canonical_present(dati: Mapping[str, Any], percorso: str) -> bool:
    ok, _ = _leggi(dati, percorso)
    return ok


def _ruolo(valore: Any) -> str:
    ruolo = str(valore or "").strip().lower()
    return ruolo if ruolo in RUOLI else "editoriale"


def _engine(valore: Any) -> str:
    motore = str(valore or "nativo").strip().lower()
    return motore if motore in ENGINE_AMMESSI else "nativo"


# --------------------------------------------------------------------------- #
# import: piatto, annidato, conflitti dichiarati
# --------------------------------------------------------------------------- #


def importa(
    dati: Any,
    *,
    scena: Optional[int] = None,
    durata_scena: Optional[float] = None,
    manuale: Optional[Mapping[str, Any]] = None,
) -> dict[str, Any]:
    """Importa uno o più elementi, dichiarando forma, conflitti e chiavi ignorate.

    Accetta: un elemento, una lista di elementi, oppure ``{"elementi": [...]}``.
    """
    if isinstance(dati, Mapping) and "elementi" in dati and isinstance(dati["elementi"], Sequence):
        grezzi = [e for e in dati["elementi"] if isinstance(e, Mapping)]
    elif isinstance(dati, Sequence) and not isinstance(dati, (str, bytes)):
        grezzi = [e for e in dati if isinstance(e, Mapping)]
    elif isinstance(dati, Mapping):
        grezzi = [dati]
    else:
        return {
            "protocollo": PROTOCOLLO,
            "elementi": [],
            "conflitti": [],
            "ignorate": [{"motivo": "formato non riconosciuto", "tipo": type(dati).__name__}],
            "forma": "sconosciuta",
        }

    conflitti: list[dict[str, Any]] = []
    ignorate: list[dict[str, Any]] = []
    forme: set[str] = set()
    elementi: list[dict[str, Any]] = []
    usati: set[str] = set()

    for indice, grezzo in enumerate(grezzi):
        forme.add(_forma(grezzo))
        for piatto, canonico in ALIAS_PIATTI.items():
            if piatto in grezzo:
                ok, annidato = _leggi(grezzo, canonico)
                if ok and annidato != grezzo[piatto]:
                    conflitti.append(
                        {
                            "indice": indice,
                            "id": grezzo.get("id"),
                            "campo": canonico,
                            "valore_piatto": grezzo[piatto],
                            "valore_annidato": annidato,
                            "vince": "annidato",
                            "motivo": "precedenza dichiarata: la forma annidata è quella canonica",
                        }
                    )
        for chiave in grezzo:
            if chiave not in CAMPI_NOTI:
                ignorate.append({"indice": indice, "id": grezzo.get("id"), "chiave": chiave})
        normalizzato = normalizza(
            grezzo,
            scena=scena if scena is not None else _scena_da(grezzo),
            durata_scena=durata_scena,
            manuale=manuale,
            usati=usati,
        )
        usati.add(normalizzato["id"])
        elementi.append(normalizzato)

    return {
        "protocollo": PROTOCOLLO,
        "versione_schema": VERSIONE_SCHEMA,
        "elementi": elementi,
        "conflitti": conflitti,
        "ignorate": ignorate,
        "forma": "+".join(sorted(forme)),
        "conteggio": len(elementi),
    }


def _scena_da(grezzo: Mapping[str, Any]) -> Optional[int]:
    valore = grezzo.get("scena")
    if valore is None:
        return None
    try:
        return int(valore)
    except (TypeError, ValueError):
        return None


def _forma(grezzo: Mapping[str, Any]) -> str:
    annidata = any(
        isinstance(grezzo.get(k), Mapping) for k in ("timing", "geometria", "motion")
    ) or "contenuto" in grezzo
    piatta = any(k in grezzo for k in ALIAS_PIATTI)
    if annidata and piatta:
        return "mista"
    return "annidata" if annidata else "piatta"


def normalizza_molti(
    elementi: Iterable[Mapping[str, Any]],
    *,
    scena: Optional[int] = None,
    scene_uid: Optional[str] = None,
    durata_scena: Optional[float] = None,
) -> list[dict[str, Any]]:
    usati: set[str] = set()
    risultato: list[dict[str, Any]] = []
    for elemento in elementi:
        normalizzato = normalizza(
            elemento,
            scena=scena if scena is not None else _scena_da(elemento),
            scene_uid=scene_uid,
            durata_scena=durata_scena,
            usati=usati,
        )
        usati.add(normalizzato["id"])
        risultato.append(normalizzato)
    return risultato


# --------------------------------------------------------------------------- #
# compatibilità con il formato legacy
# --------------------------------------------------------------------------- #


def verso_legacy(elemento: Mapping[str, Any]) -> dict[str, Any]:
    """La forma che ``testi.normalizza_elemento`` sa rileggere, senza perdere nulla."""
    timing = elemento.get("timing") or {}
    legacy = {
        "id": elemento.get("id"),
        "ruolo": elemento.get("ruolo"),
        "testo": elemento.get("contenuto", ""),
        "inizio": timing.get("in", 0.0),
        "fine": timing.get("out", 0.0),
        "attivo": bool(elemento.get("attivo", True)),
        "stile": dict(elemento.get("stile") or {}),
        "stile_origine": elemento.get("stile_origine") or "utente",
        # campi propri del contratto: conservati accanto, così il giro è senza perdite
        "engine": elemento.get("engine"),
        "geometria": dict(elemento.get("geometria") or {}),
        "motion": dict(elemento.get("motion") or {}),
        "riferimento": timing.get("riferimento"),
        "provenienza": dict(elemento.get("provenienza") or {}),
    }
    if elemento.get("origine") is not None:
        legacy["origine"] = elemento["origine"]
    if elemento.get("template") is not None:
        legacy["template"] = elemento["template"]
    return legacy


def da_legacy(
    elemento: Mapping[str, Any],
    *,
    scena: Optional[int] = None,
    durata_scena: Optional[float] = None,
) -> dict[str, Any]:
    """Alias esplicito: un elemento della baseline entra nel contratto canonico."""
    return normalizza(elemento, scena=scena, durata_scena=durata_scena)


def valida(elemento: Mapping[str, Any]) -> dict[str, Any]:
    """Controlli sul singolo elemento. Non corregge: dichiara."""
    errori: list[str] = []
    avvisi: list[str] = []
    if elemento.get("protocollo") != PROTOCOLLO:
        errori.append(f"protocollo inatteso: {elemento.get('protocollo')!r}")
    if not str(elemento.get("id") or "").strip():
        errori.append("id assente")
    if elemento.get("ruolo") not in RUOLI:
        errori.append(f"ruolo non ammesso: {elemento.get('ruolo')!r}")
    if elemento.get("engine") not in ENGINE_AMMESSI:
        errori.append(f"engine non ammesso: {elemento.get('engine')!r}")
    timing = elemento.get("timing") or {}
    try:
        inizio = float(timing.get("in"))
        fine = float(timing.get("out"))
    except (TypeError, ValueError):
        errori.append("timing non numerico")
    else:
        if fine <= inizio:
            errori.append("timing: fine non successiva all'inizio")
    if not str(elemento.get("contenuto") or "").strip():
        avvisi.append("contenuto vuoto: l'elemento esiste ma non disegna testo")
    geometria = elemento.get("geometria") or {}
    for chiave in ("x", "y"):
        valore = geometria.get(chiave)
        if isinstance(valore, (int, float)) and not 0.0 <= float(valore) <= 1.0:
            avvisi.append(f"geometria.{chiave} fuori dall'intervallo 0–1")
    return {"ok": not errori, "errori": errori, "avvisi": avvisi}


# --------------------------------------------------------------------------- #
# un solo responsabile del rendering per elemento
# --------------------------------------------------------------------------- #


def engine_effettivo(
    elemento: Mapping[str, Any],
    *,
    disponibili: Sequence[str] = ("nativo",),
) -> dict[str, Any]:
    """Chi disegna questo elemento — e se c'è un fallback, perché.

    Il motore esterno non è obbligatorio (Q1/B13): se l'elemento lo richiede e non è
    disponibile, si torna al nativo **dichiarandolo**.
    """
    richiesto = _engine(elemento.get("engine"))
    if richiesto in disponibili:
        return {"engine": richiesto, "richiesto": richiesto, "fallback": False, "motivo": None}
    return {
        "engine": "nativo",
        "richiesto": richiesto,
        "fallback": True,
        "motivo": (
            f"il motore «{richiesto}» non è disponibile in questo ambiente: "
            "l'elemento viene disegnato dal motore nativo e la scelta è dichiarata"
        ),
    }


def disegnatori(
    elementi: Iterable[Mapping[str, Any]],
    *,
    disponibili: Sequence[str] = ("nativo",),
) -> list[dict[str, Any]]:
    """Un record per elemento: **un** disegnatore, mai due."""
    return [
        {
            "id": elemento.get("id"),
            **engine_effettivo(elemento, disponibili=disponibili),
        }
        for elemento in elementi
    ]


def verifica_unico_disegnatore(
    elementi: Iterable[Mapping[str, Any]],
    *,
    disponibili: Sequence[str] = ("nativo",),
) -> dict[str, Any]:
    """Verifica che nessun elemento abbia due responsabili del disegno."""
    elenco = list(elementi)
    per_elemento = disegnatori(elenco, disponibili=disponibili)
    motori_per_id: dict[str, set[str]] = {}
    for voce in per_elemento:
        motori_per_id.setdefault(str(voce.get("id")), set()).add(str(voce.get("engine")))
    doppioni = [ident for ident, motori in motori_per_id.items() if len(motori) > 1]
    return {
        "ok": not doppioni,
        "elementi": len(elenco),
        "disegnatori": per_elemento,
        "doppioni": doppioni,
        "fallback": [v for v in per_elemento if v.get("fallback")],
    }


def schema() -> dict[str, Any]:
    """Lo schema in forma dichiarativa: serve a documentazione, validazione e GUI."""
    return {
        "protocollo": PROTOCOLLO,
        "versione_schema": VERSIONE_SCHEMA,
        "campi": {
            "id": "stringa stabile, conservata se presente",
            "scena": "intero o null",
            "ruolo": list(RUOLI),
            "contenuto": "stringa (può essere vuota: l'elemento resta dichiarato)",
            "attivo": "booleano",
            "stile": "dizionario della baseline, conservato integralmente",
            "geometria": sorted(DEFAULT["geometria"].keys()),
            "timing": {
                "in": "secondi dall'inizio della scena, o assoluti se riferimento=assoluto",
                "out": "secondi",
                "riferimento": ["scena", "assoluto"],
            },
            "motion": sorted(DEFAULT["motion"].keys()),
            "engine": list(ENGINE_AMMESSI),
            "template": "null oppure {id, versione, override}",
            "provenienza": "per campo: manuale | json | preset | default",
        },
        "precedenza": ["manuale", "json", "preset", "default"],
        "alias_piatti": dict(ALIAS_PIATTI),
        "un_solo_disegnatore": True,
    }
