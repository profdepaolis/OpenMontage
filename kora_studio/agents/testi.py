"""3.7.5 — gli elementi di testo: una sola rappresentazione, con identità.

Prima della 3.7.5 lo stesso testo poteva vivere in tre campi della stessa scena
(`title_text`, `subtitle_text`, `screen_texts[]`) e ogni percorso ne disegnava
un sottoinsieme diverso: l'anteprima il titolo, la produzione i sottotitoli, il
pannello i testi editoriali. Da qui le doppie scritte del progetto reale.

Qui c'è una sola forma:

    {
      "id": "el:8ecfe606:0",       stabile, mai riusato
      "ruolo": "editoriale",       titolo | editoriale | cta | nota | payoff
      "testo": "…",
      "inizio": 0.0, "fine": 4.0,  secondi relativi alla scena
      "attivo": true,              false = eliminato ma conservato
      "origine": {"fonte": …, "campo_originale": …, "revisione": …},
      "stile": {…}                 solo ciò che l'elemento dichiara
    }

I sottotitoli **non** sono elementi: restano il canale del parlato, con il loro
motore e i loro tempi (decisione 2 della validazione 3.7.4.3-bis). Il canale è
descritto nel piano di composizione, accanto agli elementi.

Regole di unificazione (decisione 1):

* un titolo legacy **identico** a un testo editoriale (uguaglianza normalizzata)
  non crea un secondo elemento: si annota sulla provenienza del primo;
* un titolo legacy **diverso** resta un elemento autonomo, ruolo `titolo`,
  `stato: "da_verificare"`: è modificabile dallo Studio e non viene mai perso;
* nessuna eliminazione implicita: `elimina()` mette `attivo: False`.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from typing import Any, Optional

#: ruoli disegnati dal motore tipografico
RUOLI = ("titolo", "editoriale", "cta", "nota", "payoff")
#: ruoli che il motore tipografico può disegnare
RUOLI_DISEGNABILI = ("titolo", "editoriale", "cta", "nota", "payoff")
#: ruoli che appartengono al canale dei sottotitoli (motore dedicato)
RUOLI_CANALE_SOTTOTITOLI = ("sottotitolo",)

_FONTI = (
    "import", "import_unificato", "titolo_legacy", "sottotitolo_parlato",
    "utente", "migrazione", "studio", "chiusura", "titolo_grafico",
)


def normalizza_contenuto(testo: Any) -> str:
    """La forma con cui si decide «è lo stesso testo?» — non quella da disegnare."""
    if testo is None:
        return ""
    s = unicodedata.normalize("NFKC", str(testo))
    s = s.replace("\u00a0", " ").replace("’", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"\s+", " ", s).strip().casefold()
    s = re.sub(r"[\s.!?·,;:—–-]+$", "", s)
    return s


def _sha(dati: Any) -> str:
    return hashlib.sha256(
        json.dumps(dati, ensure_ascii=False, sort_keys=True, default=str, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _uid8(scene_uid: Optional[str]) -> str:
    pulito = re.sub(r"[^0-9a-fA-F]", "", str(scene_uid or ""))[:8].lower()
    return pulito or "scena000"


def nuovo_id(scene_uid: Optional[str], usati: Optional[set[str]] = None) -> str:
    """Un identificativo che non è mai stato usato in questa scena."""
    usati = usati or set()
    prefisso = f"el:{_uid8(scene_uid)}:"
    progressivo = 0
    while f"{prefisso}{progressivo}" in usati:
        progressivo += 1
    return f"{prefisso}{progressivo}"


def _ruolo(valore: Any, indice: int, testo: Optional[dict[str, Any]] = None) -> str:
    ruolo = str(valore or "").strip().lower()
    if ruolo in RUOLI:
        return ruolo
    if isinstance(testo, dict):
        dichiarato = str(testo.get("ruolo") or "").strip().lower()
        if dichiarato in RUOLI:
            return dichiarato
        posizione = str(testo.get("posizione") or "").lower()
        if posizione.startswith("bottom") and indice > 0:
            return "nota"
    return "editoriale"


def normalizza_elemento(
    elemento: Optional[dict[str, Any]],
    *,
    scene_uid: Optional[str],
    indice: int,
    durata_scena: float,
    usati: Optional[set[str]] = None,
) -> dict[str, Any]:
    """Valida un elemento senza inventare nulla che non sia un default dichiarato."""
    elemento = dict(elemento or {})
    usati = set(usati or set())
    identificativo = str(elemento.get("id") or "").strip()
    if not identificativo or identificativo in usati:
        identificativo = nuovo_id(scene_uid, usati)

    attivo = elemento.get("attivo", True)
    if not isinstance(attivo, bool):
        attivo = str(attivo).strip().lower() not in ("false", "0", "no", "off")

    inizio = _numero(elemento.get("inizio"), 0.0, minimo=0.0)
    fine = _numero(elemento.get("fine"), durata_scena, minimo=0.0)
    if fine is None or fine <= inizio:
        fine = round(min(durata_scena, inizio + 1.0), 3)

    origine = elemento.get("origine") if isinstance(elemento.get("origine"), dict) else {}
    fonte = str(origine.get("fonte") or elemento.get("fonte") or "utente").strip().lower()
    if fonte not in _FONTI:
        fonte = "utente"
    pulita = {
        "id": identificativo,
        "ruolo": _ruolo(elemento.get("ruolo"), indice, elemento),
        "testo": str(elemento.get("testo") or "").strip(),
        "inizio": round(inizio, 3),
        "fine": round(min(fine, max(durata_scena, 0.001)), 3),
        "attivo": bool(attivo),
        "origine": {
            "fonte": fonte,
            "campo_originale": origine.get("campo_originale"),
            "revisione": origine.get("revisione"),
            "nota": origine.get("nota"),
            # 3.7.5.1 — se lo stile era dichiarato in due forme (piatta e
            # annidata), l'elemento conserva quale ha vinto: nulla si risolve
            # in silenzio
            **({"conflitti": dict(origine["conflitti"])} if origine.get("conflitti") else {}),
        },
        "stile": dict(elemento.get("stile") or {}),
        # 3.7.5 — da dove viene lo stile: quello **importato** dal JSON è un
        # valore di partenza (la scena e il progetto possono correggerlo), quello
        # scelto dopo (Studio, chiusura) è una decisione e vince su tutto.
        "stile_origine": str(
            elemento.get("stile_origine")
            or ("import" if fonte in ("import", "import_unificato", "titolo_legacy") else "utente")
        ),
    }
    stato = origine.get("stato") or elemento.get("stato")
    if stato:
        pulita["stato"] = str(stato)
    return pulita


def _numero(valore: Any, default: Optional[float], *, minimo: float = 0.0) -> float:
    if valore is None or valore == "":
        return float(default if default is not None else minimo)
    try:
        return max(minimo, float(valore))
    except (TypeError, ValueError):
        return float(default if default is not None else minimo)


# --------------------------------------------------------------------------- #
# lettura della scena: elementi nuovi, oppure derivati dai campi di ieri
# --------------------------------------------------------------------------- #
def _da_testi_schermo(scena: Any, usati: set[str]) -> list[dict[str, Any]]:
    durata = float(getattr(scena, "duration_sec", 0) or 0)
    elementi = []
    for indice, testo in enumerate(getattr(scena, "screen_texts", None) or []):
        if not isinstance(testo, dict):
            continue
        elemento = normalizza_elemento(
            {
                "testo": testo.get("testo"),
                "inizio": testo.get("inizio"),
                "fine": testo.get("fine"),
                "ruolo": _ruolo(testo.get("ruolo"), indice, testo),
                "stile": {
                    k: v
                    for k, v in testo.items()
                    if k not in ("testo", "inizio", "fine", "ruolo", "stile", "attivo", "id")
                    and not isinstance(v, (dict, list))
                },
                "attivo": testo.get("attivo", True),
                "origine": {
                    "fonte": str(testo.get("origine") or "import"),
                    "campo_originale": "screen_texts",
                    "revisione": testo.get("revisione"),
                },
            },
            scene_uid=getattr(scena, "scene_uid", None),
            indice=indice,
            durata_scena=durata,
            usati=usati,
        )
        if isinstance(testo.get("stile"), dict) and testo["stile"]:
            elemento["stile"] = {**elemento["stile"], **testo["stile"]}
        usati.add(elemento["id"])
        elementi.append(elemento)
    return elementi


def _da_titolo_legacy(scena: Any, elementi: list[dict[str, Any]], usati: set[str]) -> Optional[dict[str, Any]]:
    """Il titolo legacy diventa un elemento, oppure si fonde con quello identico."""
    titolo = str(getattr(scena, "title_text", "") or "").strip()
    if not titolo:
        return None
    normalizzato = normalizza_contenuto(titolo)
    for elemento in elementi:
        if normalizza_contenuto(elemento.get("testo")) == normalizzato:
            origine = dict(elemento.get("origine") or {})
            campo = origine.get("campo_originale") or ""
            origine["campo_originale"] = (
                "title_text+screen_texts" if "screen_texts" in campo else "title_text"
            )
            if origine.get("fonte") in ("import", "titolo_legacy"):
                origine["fonte"] = "import_unificato"
            origine["nota"] = origine.get("nota") or (
                "il titolo legacy coincideva con questo testo: un solo elemento"
            )
            elemento["origine"] = origine
            return None
    elemento = normalizza_elemento(
        {
            "testo": titolo,
            "inizio": 0.0,
            "fine": float(getattr(scena, "duration_sec", 0) or 0),
            "ruolo": "titolo",
            "origine": {"fonte": "titolo_legacy", "campo_originale": "title_text", "stato": "da_verificare"},
        },
        scene_uid=getattr(scena, "scene_uid", None),
        indice=len(elementi),
        durata_scena=float(getattr(scena, "duration_sec", 0) or 0),
        usati=usati,
    )
    usati.add(elemento["id"])
    return elemento


def elementi_di(scena: Any, *, deriva: bool = True) -> list[dict[str, Any]]:
    """Gli elementi della scena: quelli salvati, altrimenti derivati dai campi legacy.

    `deriva=False` restituisce solo ciò che è stato scritto: serve alla
    migrazione, che deve sapere che cosa c'è davvero nel progetto.
    """
    salvati = getattr(scena, "elementi", None) or []
    if salvati:
        durata = float(getattr(scena, "duration_sec", 0) or 0)
        usati: set[str] = set()
        elementi = []
        for indice, elemento in enumerate(salvati):
            if not isinstance(elemento, dict):
                continue
            pulito = normalizza_elemento(
                elemento,
                scene_uid=getattr(scena, "scene_uid", None),
                indice=indice,
                durata_scena=durata,
                usati=usati,
            )
            usati.add(pulito["id"])
            elementi.append(pulito)
        return elementi
    if not deriva:
        return []
    usati = set()
    elementi = _da_testi_schermo(scena, usati)
    titolo = _da_titolo_legacy(scena, elementi, usati)
    if titolo is not None:
        elementi.append(titolo)
    return elementi


def scrivi_elementi(scena: Any, elementi: list[dict[str, Any]]) -> None:
    """Scrive gli elementi sulla scena, con lo specchio `screen_texts` per il resto del codice."""
    durata = float(getattr(scena, "duration_sec", 0) or 0)
    usati: set[str] = set()
    puliti: list[dict[str, Any]] = []
    for indice, elemento in enumerate(elementi or []):
        if not isinstance(elemento, dict):
            continue
        pulito = normalizza_elemento(
            elemento,
            scene_uid=getattr(scena, "scene_uid", None),
            indice=indice,
            durata_scena=durata,
            usati=usati,
        )
        usati.add(pulito["id"])
        puliti.append(pulito)

    scena.elementi = puliti
    scena.screen_texts = [
        {
            "testo": e["testo"],
            "inizio": e["inizio"],
            "fine": e["fine"],
            "ruolo": e["ruolo"],
            "elemento_id": e["id"],
            # 3.7.5.3 — la provenienza viaggia anche con lo specchio. Senza questa
            # riga una scelta importata rientrava dal salvataggio senza `stile_origine`
            # e il motore la trattava come scelta manuale a livello di elemento,
            # scavalcando il pannello/progetto (il difetto della 3.7.4.1 che
            # ricompariva dopo un giro dal database).
            **({"stile_origine": e["stile_origine"]} if e.get("stile_origine") else {}),
            # lo stile viaggia anche annidato: chi legge `screen_texts` come faceva
            # prima (pannello, test, strumenti) ritrova gli stessi campi
            "stile": dict(e.get("stile") or {}),
            **({"attivo": False} if not e["attivo"] else {}),
        }
        for e in puliti
        if e["ruolo"] in RUOLI
    ]
    # il campo legacy non è più una sorgente: se gli elementi lo coprono, si archivia
    titolo = str(getattr(scena, "title_text", "") or "").strip()
    if puliti and titolo:
        coperto = any(e["ruolo"] == "titolo" for e in puliti) or any(
            normalizza_contenuto(e["testo"]) == normalizza_contenuto(titolo) for e in puliti
        )
        if coperto:
            legacy = dict(getattr(scena, "testi_legacy", None) or {})
            legacy["title_text"] = titolo
            scena.testi_legacy = legacy
            scena.title_text = None


def elimina(elementi: list[dict[str, Any]], identificativo: str) -> list[dict[str, Any]]:
    """L'eliminazione è uno stato, non una perdita: `attivo: False`."""
    risultato = []
    for elemento in elementi:
        voce = dict(elemento)
        if voce.get("id") == identificativo:
            voce["attivo"] = False
        risultato.append(voce)
    return risultato


def attivi(elementi: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [e for e in elementi if e.get("attivo", True) and str(e.get("testo") or "").strip()]


def disegnabili(elementi: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [e for e in attivi(elementi) if e.get("ruolo") in RUOLI_DISEGNABILI]


def duplicati(elementi: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """Coppie di elementi con lo stesso contenuto: non devono esistere, e si dichiarano."""
    visti: dict[str, str] = {}
    coppie: list[tuple[str, str]] = []
    for elemento in attivi(elementi):
        chiave = normalizza_contenuto(elemento.get("testo"))
        if not chiave:
            continue
        if chiave in visti:
            coppie.append((visti[chiave], str(elemento.get("id"))))
        else:
            visti[chiave] = str(elemento.get("id"))
    return coppie


def impronta(elementi: list[dict[str, Any]]) -> str:
    return _sha(
        [
            {
                "id": e.get("id"),
                "ruolo": e.get("ruolo"),
                "testo": e.get("testo"),
                "inizio": e.get("inizio"),
                "fine": e.get("fine"),
                "attivo": e.get("attivo", True),
                "stile": e.get("stile") or {},
            }
            for e in elementi or []
        ]
    )


#: i campi di stile che un testo importato può dichiarare.
#:
#: 3.7.5.1 — l'elenco è esplicito e sta qui una volta sola: prima `da_import`
#: leggeva solo il blocco annidato `stile`, mentre il protocollo scrive i campi
#: **piatti** (`posizione`, `dimensione`, …). Il risultato era un elemento con
#: `stile: {}` e i default di ruolo al posto dei valori dichiarati. Diagnosi:
#: `consegna_3.7.5/10_AUDIT_IMPORTAZIONE_TIPOGRAFIA.md`.
CAMPI_STILE_IMPORT: tuple[str, ...] = (
    "famiglia", "font", "dimensione", "peso", "colore", "colore_hex", "opacita",
    "posizione", "allineamento", "interlinea", "spaziatura", "larghezza_massima",
    "gestione_righe", "animazione_ingresso", "animazione_uscita", "durata_animazione",
    "ombra", "contorno", "gradiente", "sfondo", "contrasto",
)

#: 3.7.5.1 — i nomi di famiglia del protocollo `kora-reel/2` e quelli del motore
#: tipografico. Sono due vocabolari diversi per la stessa cosa: qui si traducono.
FAMIGLIE_DA_PROTOCOLLO: dict[str, str] = {
    "kora_sans": "space_grotesk",
    "sans": "space_grotesk",
    "grotesk": "space_grotesk",
    "space_grotesk": "space_grotesk",
    "kora_serif": "brand_default",
    "serif": "brand_default",
    "brand_default": "brand_default",
    "playfair": "playfair",
    "kora_serif_italic": "playfair",
    "serif_italic": "playfair",
}

#: i campi che appartengono all'elemento, non allo stile: non vanno copiati
_CAMPI_NON_STILE = frozenset(
    {"testo", "text", "inizio", "fine", "ruolo", "stile", "attivo", "id",
     "origine", "stile_origine", "elemento_id", "stato"}
)


def stile_da_import(testo: Optional[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Lo stile dichiarato da un testo importato: piatti **e** annidati.

    Regola di risoluzione dei conflitti, deterministica e dichiarata:

    1. il blocco annidato `testo["stile"]` è la forma canonica dell'elemento;
    2. i campi **piatti** (`testo["dimensione"]`, `testo["posizione"]`, …) sono la
       forma che il protocollo `kora-reel/2` valida: se la stessa chiave compare
       in entrambe le forme, **vince il campo piatto**;
    3. il blocco `contrasto` in testa al testo si fonde con quello annidato,
       campo per campo, e vince quello in testa (è quello che il protocollo
       normalizza e limita).

    Restituisce `(stile, conflitti)` dove `conflitti` elenca, per ogni chiave
    dichiarata in due forme, quale ha vinto — così nulla si risolve in silenzio.
    """
    testo = testo or {}
    annidato = testo.get("stile") if isinstance(testo.get("stile"), dict) else {}
    piatto = {
        chiave: valore
        for chiave, valore in testo.items()
        if chiave in CAMPI_STILE_IMPORT
        and chiave != "contrasto"
        and chiave not in _CAMPI_NON_STILE
        and valore is not None
        and not isinstance(valore, (dict, list))
    }
    stile: dict[str, Any] = {
        chiave: valore
        for chiave, valore in annidato.items()
        if chiave in CAMPI_STILE_IMPORT and valore is not None
    }
    conflitti: dict[str, Any] = {}
    for chiave, valore in piatto.items():
        if chiave in stile and stile[chiave] != valore:
            conflitti[chiave] = {"vince": "piatto", "piatto": valore, "annidato": stile[chiave]}
        stile[chiave] = valore

    # contrasto: il blocco in testa al testo è quello validato dal protocollo
    contrasto_annidato = stile.get("contrasto") if isinstance(stile.get("contrasto"), dict) else {}
    contrasto_piatto = testo.get("contrasto") if isinstance(testo.get("contrasto"), dict) else {}
    if contrasto_annidato or contrasto_piatto:
        unito = {**contrasto_annidato}
        for chiave, valore in contrasto_piatto.items():
            if chiave in unito and unito[chiave] != valore and isinstance(unito[chiave], dict) is False:
                conflitti[f"contrasto.{chiave}"] = {
                    "vince": "testo", "testo": valore, "stile": unito[chiave],
                }
            unito[chiave] = valore
        stile["contrasto"] = unito

    # nomi canonici: `font` è `famiglia`, `colore` è `colore_hex` (le stesse
    # equivalenze che `typography._campi_testo_piatto` applica ai campi piatti)
    if "font" in stile and "famiglia" not in stile:
        stile["famiglia"] = stile.pop("font")
    if "colore" in stile and "colore_hex" not in stile:
        stile["colore_hex"] = stile.pop("colore")
    # 3.7.5.1 — il protocollo e il motore tipografico usano due vocabolari per
    # la famiglia: `kora_sans`/`kora_serif` (file) e `space_grotesk`/`playfair`
    # (pannello e disegnatore). Senza questa traduzione `kora_sans` diventava
    # «famiglia sconosciuta» e il testo usciva in Playfair: il valore c'era, ma
    # non arrivava ai pixel.
    famiglia = stile.get("famiglia")
    if isinstance(famiglia, str):
        chiave = famiglia.strip().lower()
        if chiave in FAMIGLIE_DA_PROTOCOLLO:
            stile["famiglia"] = FAMIGLIE_DA_PROTOCOLLO[chiave]

    return stile, conflitti


def da_import(testi_schermo: list[dict[str, Any]], *, scene_uid: Optional[str], durata_scena: float) -> list[dict[str, Any]]:
    """Gli elementi che nascono dall'importazione: nessuna copia in `title_text`.

    3.7.5.1 — lo stile dichiarato dal JSON (piatto o annidato) entra
    nell'elemento, con `stile_origine: "import"`: resta un valore di partenza,
    che il pannello può correggere, ma **non si perde più**.
    """
    usati: set[str] = set()
    elementi: list[dict[str, Any]] = []
    for indice, testo in enumerate(testi_schermo or []):
        if not isinstance(testo, dict):
            continue
        stile, conflitti = stile_da_import(testo)
        origine = {"fonte": "import", "campo_originale": "testi_schermo"}
        if conflitti:
            origine["conflitti"] = conflitti
        elemento = normalizza_elemento(
            {
                "testo": testo.get("testo"),
                "inizio": testo.get("inizio"),
                "fine": testo.get("fine"),
                "ruolo": _ruolo(testo.get("ruolo"), indice, testo),
                "stile": stile,
                "stile_origine": "import",
                "origine": origine,
            },
            scene_uid=scene_uid,
            indice=indice,
            durata_scena=durata_scena,
            usati=usati,
        )
        usati.add(elemento["id"])
        elementi.append(elemento)
    return elementi


def da_patch_schermo(scena: Any, voci: list[Any]) -> list[dict[str, Any]]:
    """Gli elementi corrispondenti a un `screen_texts` inviato dall'interfaccia.

    L'id, quando c'è, si conserva (è l'identità che il pannello ha in mano); gli
    elementi che spariscono dal patch **non** vengono cancellati: restano in
    elenco con `attivo: False`, così nessun contenuto intenzionale si perde.
    """
    esistenti = elementi_di(scena, deriva=False)
    per_id = {str(e.get("id")): e for e in esistenti}
    usati = set(per_id)
    durata = float(getattr(scena, "duration_sec", 0) or 0)
    nuovi: list[dict[str, Any]] = []
    for indice, voce in enumerate(voci or []):
        if not isinstance(voce, dict):
            continue
        identificativo = str(voce.get("id") or "").strip()
        base = per_id.get(identificativo) if identificativo else None
        elemento = normalizza_elemento(
            {**(base or {}), **voce, "id": identificativo or None},
            scene_uid=getattr(scena, "scene_uid", None),
            indice=indice,
            durata_scena=durata,
            usati=usati - ({identificativo} if identificativo else set()),
        )
        usati.add(elemento["id"])
        nuovi.append(elemento)
    rimasti = {str(e.get("id")) for e in nuovi}
    for elemento in esistenti:
        if str(elemento.get("id")) not in rimasti:
            nuovi.append({**elemento, "attivo": False})
    return nuovi
