"""F0.1 — Impronte per nodo, invalidazione selettiva e propagazione.

Perché esiste
-------------
Nella baseline l'impronta del Reel è **un solo hash** (``render_state.impronta_progetto``):
basta una virgola in un testo perché tutto il progetto risulti «da rifare», e nello stesso
tempo un MP4 può restare «aggiornato» quando è cambiato solo l'audio. Questo modulo costruisce
il grafo dei nodi con dipendenze dichiarate e risponde a tre domande distinte:

1. **quale** nodo è cambiato (``invalidati``);
2. **quali prodotti** vanno rifatti per conseguenza (``prodotti_da_rifare``);
3. **serve una revisione nuova?** (``revisione_necessaria``) — e la risposta è «no»
   quando non è cambiato nulla, come chiede F0.1.

Confini
-------
Non calcola pixel, non scrive file, non tocca il database, non importa agenti pesanti:
riceve i dati già raccolti e restituisce strutture pure e serializzabili. Le dipendenze
sono dichiarate una volta sola in :data:`DIPENDENZE`, così un cambio futuro del grafo è
un cambio in un punto.

Protocollo
----------
``kora-impronte/1``. Ogni nodo porta due impronte: ``impronta_payload`` (il proprio
contenuto) e ``impronta`` (contenuto + impronte delle dipendenze). La seconda è quella che
decide «fresco / da rifare»; la prima serve a distinguere la **causa** dalla conseguenza.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Iterable, Mapping, Optional

PROTOCOLLO = "kora-impronte/1"

#: Ordine topologico: ogni nodo dipende solo da nodi che lo precedono.
NODI: tuple[str, ...] = (
    "testi",
    "video",
    "audio",
    "piano",
    "anteprima",
    "mix",
    "render",
    "export",
)

#: Dipendenze dichiarate. È l'unico posto in cui il grafo è scritto.
DIPENDENZE: dict[str, tuple[str, ...]] = {
    "testi": (),
    "video": (),
    "audio": (),
    "piano": ("testi", "video", "audio"),
    "anteprima": ("piano", "video", "audio"),
    "mix": ("audio",),
    "render": ("piano", "mix"),
    "export": ("render",),
}

#: Che cosa va rifatto, in parole, quando un nodo cambia (per GUI e rapporti).
PRODOTTI: dict[str, tuple[str, ...]] = {
    "testi": ("piano", "anteprima", "render", "export"),
    "video": ("piano", "anteprima", "render", "export"),
    "audio": ("piano", "anteprima", "mix", "render", "export"),
    "piano": ("anteprima", "render", "export"),
    "anteprima": ("anteprima",),
    "mix": ("render", "export"),
    "render": ("export",),
    "export": (),
}


# --------------------------------------------------------------------------- #
# canonicalizzazione e impronta
# --------------------------------------------------------------------------- #


def canonico(dati: Any) -> str:
    """Rappresentazione canonica: chiavi ordinate, nessuno spazio inutile.

    È la stessa forma usata da ``render_state`` e da ``testi``: due moduli che
    calcolano un hash devono produrre lo stesso hash per gli stessi dati.
    """
    return json.dumps(
        dati, ensure_ascii=False, sort_keys=True, default=str, separators=(",", ":")
    )


def impronta(dati: Any) -> str:
    """SHA-256 della rappresentazione canonica."""
    return hashlib.sha256(canonico(dati).encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- #
# nodi di base: i dati entrano già raccolti
# --------------------------------------------------------------------------- #


def nodo_testi(elementi: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Payload del nodo ``testi``: gli elementi canonici (F0.4), non i pixel."""
    return {"elementi": [dict(e) for e in elementi]}


def nodo_video(scene: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Payload del nodo ``video``: scene, clip, trim, inquadratura, transizioni."""
    return {"scene": [dict(s) for s in scene]}


def nodo_audio(
    firma: Optional[Mapping[str, Any]] = None,
    *,
    voiceover: Optional[Mapping[str, Any]] = None,
    musica: Optional[Mapping[str, Any]] = None,
    ambienti: Optional[Mapping[str, Any]] = None,
) -> dict[str, Any]:
    """Payload del nodo ``audio``.

    La firma entra con **asset effettivo e hash** (F0.2): se cambia il file scelto,
    cambia l'impronta; se cambia solo il nome mostrato, non cambia.
    """
    return {
        "firma": dict(firma or {}),
        "voiceover": dict(voiceover or {}),
        "musica": dict(musica or {}),
        "ambienti": dict(ambienti or {}),
    }


# --------------------------------------------------------------------------- #
# calcolo del grafo
# --------------------------------------------------------------------------- #


def calcola(
    nodi_base: Mapping[str, Any],
    *,
    extra: Optional[Mapping[str, Any]] = None,
) -> dict[str, Any]:
    """Calcola le impronte di tutti i nodi.

    ``nodi_base`` porta i payload dei nodi che hanno un contenuto proprio
    (``testi``, ``video``, ``audio``); ``extra`` può aggiungere il payload di un
    nodo derivato (per esempio le opzioni del piano) senza fingerlo obbligatorio.
    """
    extra = extra or {}
    risultato: dict[str, dict[str, Any]] = {}
    for nome in NODI:
        dipendenze = DIPENDENZE[nome]
        payload = nodi_base.get(nome, extra.get(nome))
        if payload is None and dipendenze:
            # un nodo derivato senza payload proprio: il suo contenuto è la sua posizione
            payload = {"derivato_da": list(dipendenze)}
        impronta_payload = impronta(payload if payload is not None else {})
        impronte_dipendenze = {
            d: risultato[d]["impronta"] for d in dipendenze if d in risultato
        }
        risultato[nome] = {
            "impronta": impronta(
                {"payload": impronta_payload, "dipendenze": impronte_dipendenze}
            ),
            "impronta_payload": impronta_payload,
            "dipende_da": list(dipendenze),
        }
    return {
        "protocollo": PROTOCOLLO,
        "nodi": risultato,
        # impronta complessiva: cambia se cambia un nodo qualsiasi (compatibile con
        # il vecchio «un solo hash», ma ora si sa anche *quale* nodo)
        "impronta_progetto": impronta({n: v["impronta"] for n, v in risultato.items()}),
    }


def _nodi(dati: Mapping[str, Any]) -> Mapping[str, Any]:
    """Accetta sia il risultato completo di :func:`calcola` sia il solo ``nodi``."""
    if "nodi" in dati and isinstance(dati["nodi"], Mapping):
        return dati["nodi"]
    return dati


def invalidati(
    precedenti: Mapping[str, Any],
    attuali: Mapping[str, Any],
) -> dict[str, Any]:
    """Confronta due stati e distingue causa e conseguenza.

    * ``diretti`` — nodi il cui **contenuto** è cambiato;
    * ``propagati`` — nodi la cui impronta è cambiata perché dipendono da un diretto;
    * ``tutti`` — l'insieme effettivo dei prodotti da rifare;
    * ``invariati`` — tutto il resto (e se è pieno, non serve una revisione).
    """
    prima = _nodi(precedenti)
    dopo = _nodi(attuali)
    diretti: list[str] = []
    propagati: list[str] = []
    invariati: list[str] = []
    for nome in NODI:
        if nome not in dopo:
            continue
        if nome not in prima:
            diretti.append(nome)
            continue
        if prima[nome].get("impronta_payload") != dopo[nome].get("impronta_payload"):
            diretti.append(nome)
        elif prima[nome].get("impronta") != dopo[nome].get("impronta"):
            propagati.append(nome)
        else:
            invariati.append(nome)
    tutti = [n for n in NODI if n in diretti or n in propagati]
    return {
        "diretti": diretti,
        "propagati": propagati,
        "tutti": tutti,
        "invariati": invariati,
        "prodotti": prodotti_da_rifare(tutti),
    }


def prodotti_da_rifare(nodi: Iterable[str]) -> list[str]:
    """I prodotti finali toccati dai nodi indicati, in ordine canonico."""
    toccati: set[str] = set()
    for nome in nodi:
        toccati.update(PRODOTTI.get(nome, ()))
        toccati.add(nome)
    return [n for n in NODI if n in toccati]


def revisione_necessaria(
    precedenti: Optional[Mapping[str, Any]],
    attuali: Mapping[str, Any],
) -> dict[str, Any]:
    """Serve una revisione nuova?

    Nel progetto esiste un solo criterio sano: **una revisione nasce solo se cambia
    qualcosa che il render usa**. Aprire, guardare, diagnosticare o salvare senza
    modifiche non creano revisioni (F0.1, «nessuna nuova revisione per operazioni
    prive di modifiche»).
    """
    if not precedenti:
        return {
            "nuova": True,
            "motivo": "primo stato registrato per questo progetto",
            "nodi": [],
            "prodotti": [],
        }
    differenze = invalidati(precedenti, attuali)
    if not differenze["tutti"]:
        return {
            "nuova": False,
            "motivo": "impronte identiche: salvataggio, apertura o diagnosi non cambiano nulla",
            "nodi": [],
            "prodotti": [],
        }
    return {
        "nuova": True,
        "motivo": "sono cambiati: " + ", ".join(differenze["diretti"] or differenze["tutti"]),
        "nodi": differenze["tutti"],
        "prodotti": differenze["prodotti"],
    }


def panoramica() -> dict[str, Any]:
    """Il grafo in forma leggibile: serve a documentazione, GUI e rapporti."""
    return {
        "protocollo": PROTOCOLLO,
        "nodi": {
            nome: {
                "dipende_da": list(DIPENDENZE[nome]),
                "se_cambia_si_rifanno": list(PRODOTTI[nome]),
            }
            for nome in NODI
        },
    }


def nodi_da_progetto(
    project: Mapping[str, Any],
    *,
    elementi: Optional[Iterable[Mapping[str, Any]]] = None,
    firma: Optional[Mapping[str, Any]] = None,
    voiceover: Optional[Mapping[str, Any]] = None,
    musica: Optional[Mapping[str, Any]] = None,
    ambienti: Optional[Mapping[str, Any]] = None,
) -> dict[str, Any]:
    """Costruisce i tre payload di base a partire da un progetto (sola lettura).

    Non interpreta il progetto al posto della timeline (F0.3): prende le scene così
    come sono dichiarate e gli elementi già normalizzati da F0.4. Se gli elementi non
    sono forniti, li ricava dai testi di scena senza riscriverli.
    """
    scene = []
    testi = []
    for scena in project.get("storyboard") or []:
        if not isinstance(scena, Mapping):
            continue
        numero = int(scena.get("scene_number") or scena.get("numero") or 0)
        scene.append(
            {
                "numero": numero,
                "uid": scena.get("scene_uid") or scena.get("uid"),
                "durata_sec": scena.get("duration_sec") or scena.get("durata_sec"),
                "asset": scena.get("selected_asset_id") or scena.get("asset"),
                "asset_mode": scena.get("asset_mode"),
                "trim_in": scena.get("trim_in_sec"),
                "trim_out": scena.get("trim_out_sec"),
                "movimento": scena.get("camera_motion"),
                "transizione": scena.get("transition"),
                "outro": bool(scena.get("is_outro")),
            }
        )
        if elementi is None:
            for indice, testo in enumerate(scena.get("screen_texts") or []):
                if not isinstance(testo, Mapping):
                    continue
                testi.append(
                    {
                        "id": testo.get("id") or f"legacy_{numero}_{indice}",
                        "scena": numero,
                        "ruolo": testo.get("ruolo"),
                        "testo": testo.get("testo"),
                        "inizio": testo.get("inizio"),
                        "fine": testo.get("fine"),
                        "stile": testo.get("stile"),
                    }
                )
    if elementi is not None:
        testi = [dict(e) for e in elementi]
    return {
        "testi": nodo_testi(testi),
        "video": nodo_video(scene),
        "audio": nodo_audio(
            firma,
            voiceover=voiceover,
            musica=musica,
            ambienti=ambienti,
        ),
    }
