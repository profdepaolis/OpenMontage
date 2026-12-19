"""3.7.2 — motore tipografico unico di KORA.

Un solo posto decide **come** appare un testo: ruolo editoriale, famiglia,
dimensione, peso, colore, opacità, interlinea, spaziatura, allineamento,
posizione, larghezza massima, gestione delle righe, ombra, contorno, gradiente,
sfondo, animazioni, safe area.

Gerarchia (dall'ultimo al primo, il più specifico vince):

    default di ruolo del brand
      → campi scritti nel testo importato (JSON `kora-reel/2`)
        → progetto  (`preferences_json["tipografia"]["globale"]`)
          → scena  (`…["scene"][n]["stile"]`)
            → elemento (`…["scene"][n]["testi"][i]`)

Il render (`text_overlay`), l'anteprima dello Studio (`typography_studio`) e il
QA (`qa_finale`) leggono **lo stesso** risultato: non esiste un secondo motore
tipografico che possa divergere dal video.

Scelte dichiarate:

* il ruolo `voiceover` non si disegna: è testo da pronunciare, non da mostrare;
  `risolvi()` lo segnala con `disegnabile: False`;
* i valori fuori scala vengono limitati, non accettati in silenzio: ogni limite
  è in `LIMITI` e l'ordine dei campi è quello del pannello;
* un campo assente **non** significa «zero»: si eredita dal livello superiore.
"""

from __future__ import annotations

import re

import json
import os
from pathlib import Path
from typing import Any, Optional

from kora_studio import config
from kora_studio.config import ASSETS_KORA_DIR

#: ruoli editoriali: ognuno ha una funzione, non solo una dimensione
# 3.7.5 — `payoff` e `nota` sono ruoli veri: la chiusura si governa campo per
# campo (posizione, dimensione, colore, durata, ingresso, uscita) e non è più
# testo inciso nel fotogramma.
RUOLI: tuple[str, ...] = ("editoriale", "sottotitolo", "titolo", "cta", "payoff", "nota", "voiceover")

#: ruoli che finiscono sullo schermo (il voiceover si pronuncia)
RUOLI_DISEGNABILI: tuple[str, ...] = ("editoriale", "sottotitolo", "titolo", "cta", "payoff", "nota")

#: limiti per campo: (minimo, massimo). Fuori da qui il valore viene riportato.
LIMITI: dict[str, tuple[float, float]] = {
    "dimensione": (18, 170),
    "peso": (100, 900),
    "opacita": (0.05, 1.0),
    "interlinea": (0.9, 2.4),
    "spaziatura": (-4.0, 24.0),
    "x": (-900.0, 900.0),
    "y": (-900.0, 900.0),
    "larghezza_massima": (0.30, 1.0),
    "rotazione": (-8.0, 8.0),
    # 3.7.4.2 — durata delle animazioni: era un campo senza limiti né controllo
    "durata_animazione": (0.0, 3.0),
}

#: animazioni ammesse (quelle che FFmpeg può fare davvero sul PNG di overlay)
ANIMAZIONI: tuple[str, ...] = (
    "nessuna",
    "fade_in",
    "dissolvenza_lenta",
    "slide_up",
    "slide_down",
    "slide_left",
    "slide_right",
)

POSIZIONI: tuple[str, ...] = (
    "top",
    "center",
    "bottom",
    "top_left",
    "top_right",
    "bottom_left",
    "bottom_right",
)

ALLINEAMENTI: tuple[str, ...] = ("left", "center", "right")

GESTIONE_RIGHE: tuple[str, ...] = ("automatica", "manuale")

#: famiglie disponibili: le due di marca, più una di ripiego dichiarata
FAMIGLIE: dict[str, str] = {
    "brand_default": "Playfair Display",
    "playfair": "Playfair Display",
    "space_grotesk": "Space Grotesk",
    "grotesk": "Space Grotesk",
}

#: margini di sicurezza 9:16 (px su 1080×1920) — l'area che Instagram non taglia
SAFE_AREA: dict[str, int] = {"sinistra": 96, "destra": 96, "alto": 220, "basso": 320}

#: stile di partenza per ruolo. Sono **default**, non presets: ogni campo si può
#: cambiare dallo Studio, e ogni campo ha un limite.
STILI_RUOLO: dict[str, dict[str, Any]] = {
    "titolo": {
        "famiglia": "brand_default",
        "dimensione": 92,
        "peso": 500,
        "colore": "#F7F3EA",
        "opacita": 1.0,
        "interlinea": 1.12,
        "spaziatura": 0.0,
        "allineamento": "center",
        "posizione": "center",
        "larghezza_massima": 0.86,
        "gestione_righe": "automatica",
        "animazione_ingresso": "fade_in",
        "animazione_uscita": "fade_out",
        "durata_animazione": 0.45,
    },
    "editoriale": {
        "famiglia": "brand_default",
        "dimensione": 60,
        "peso": 400,
        "colore": "#F7F3EA",
        "opacita": 1.0,
        "interlinea": 1.28,
        "spaziatura": 0.0,
        "allineamento": "center",
        "posizione": "center",
        "larghezza_massima": 0.84,
        "gestione_righe": "automatica",
        "animazione_ingresso": "fade_in",
        "animazione_uscita": "fade_out",
        "durata_animazione": 0.45,
    },
    "sottotitolo": {
        "famiglia": "space_grotesk",
        "dimensione": 38,
        "peso": 400,
        "colore": "#F7F3EA",
        "opacita": 0.95,
        "interlinea": 1.30,
        "spaziatura": 0.4,
        "allineamento": "center",
        "posizione": "bottom",
        "larghezza_massima": 0.88,
        "gestione_righe": "automatica",
        "animazione_ingresso": "fade_in",
        "animazione_uscita": "fade_out",
        "durata_animazione": 0.35,
    },
    "payoff": {
        # la firma di chiusura: corsivo del brand, sotto il logo, mai sopra
        "famiglia": "brand_default",
        "dimensione": 44,
        "peso": 400,
        "colore": "#F5F0E6",
        "opacita": 1.0,
        "interlinea": 1.18,
        "spaziatura": 0.6,
        "allineamento": "center",
        "posizione": "bottom",
        "y": -0.22,
        "larghezza_massima": 0.86,
        "gestione_righe": "automatica",
        "animazione_ingresso": "fade_in",
        "animazione_uscita": "fade_out",
        "durata_animazione": 0.5,
    },
    "nota": {
        "famiglia": "space_grotesk",
        "dimensione": 22,
        "peso": 400,
        "colore": "#B2A48A",
        "opacita": 1.0,
        "interlinea": 1.20,
        "spaziatura": 1.4,
        "allineamento": "center",
        "posizione": "bottom",
        "y": -0.15,
        "larghezza_massima": 0.80,
        "gestione_righe": "automatica",
        "animazione_ingresso": "fade_in",
        "animazione_uscita": "fade_out",
        "durata_animazione": 0.45,
    },
    "cta": {
        "famiglia": "space_grotesk",
        "dimensione": 44,
        "peso": 500,
        "colore": "#D6C39B",
        "opacita": 1.0,
        "interlinea": 1.20,
        "spaziatura": 1.6,
        "allineamento": "center",
        "posizione": "bottom",
        "larghezza_massima": 0.80,
        "gestione_righe": "automatica",
        "animazione_ingresso": "fade_in",
        "animazione_uscita": "fade_out",
        "durata_animazione": 0.45,
    },
    "voiceover": {
        "famiglia": "brand_default",
        "dimensione": 60,
        "peso": 400,
        "colore": "#F7F3EA",
        "opacita": 1.0,
        "interlinea": 1.28,
        "spaziatura": 0.0,
        "allineamento": "center",
        "posizione": "center",
        "larghezza_massima": 1.0,
        "gestione_righe": "automatica",
        "animazione_ingresso": "nessuna",
        "animazione_uscita": "nessuna",
        "durata_animazione": 0.0,
    },
}

#: campi che sono dizionari: si fondono, non si sostituiscono in blocco
ANNIDATE: tuple[str, ...] = ("ombra", "contorno", "gradiente", "sfondo", "contrasto")

#: campi che non si possono ereditare come scalari
NON_SCALARI: tuple[str, ...] = ("contrasto",)

#: modalità di scelta del colore: automatica (misurata, brand) o manuale (HEX)
MODALITA_COLORE: tuple[str, ...] = ("automatico", "manuale")

#: colori di marca proposti dal pannello; l'HEX libero resta **sempre** ammesso
PALETTE_MANUALE: tuple[dict[str, str], ...] = (
    {"nome": "Avorio", "hex": "#F7F3EA"},
    {"nome": "Blu Adriatico", "hex": "#224C66"},
    {"nome": "Ossidiana", "hex": "#12110F"},
    {"nome": "Oro KORA", "hex": "#9A8052"},
    {"nome": "Bianco", "hex": "#FFFFFF"},
)

#: intervallo ammesso per il rapporto minimo dichiarato (WCAG va da 1:1 a 21:1)
RAPPORTO_MINIMO_LIMITI: tuple[float, float] = (1.0, 21.0)

_HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def hex_valido(valore: Any) -> bool:
    """Vero solo per un colore `#RGB` o `#RRGGBB`."""
    return isinstance(valore, str) and bool(_HEX_RE.match(valore.strip()))


_HEX_SENZA_GRIDO = re.compile(r"^(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def normalizza_colore_libero(valore: Any) -> Optional[str]:
    """Il colore scritto a mano, anche senza `#`.

    3.7.4.3 — nel progetto reale la scena 7 dichiarava `colore: "B59A62"` (l'oro
    KORA, senza cancelletto) e `colore_hex: "#FAF7F2"`. Il motore non riconosceva
    «B59A62» come colore e ripiegava sull'avorio: l'oro scelto dall'utente non è
    mai arrivato ai pixel, e nessuno lo diceva. Qui il `#` mancante si aggiunge
    (la forma è inequivocabile), mentre una stringa che non è un colore resta
    scartata: il motore non inventa tinte.
    """
    if not isinstance(valore, str):
        return None
    testo = valore.strip()
    if not testo:
        return None
    if _HEX_SENZA_GRIDO.match(testo):
        testo = "#" + testo
    return normalizza_hex(testo)


def normalizza_hex(valore: Any) -> Optional[str]:
    """`#abc` → `#AABBCC`. Qualunque altra cosa → None (nessun colore inventato)."""
    if not hex_valido(valore):
        return None
    testo = str(valore).strip().upper()
    if len(testo) == 4:
        testo = "#" + "".join(c * 2 for c in testo[1:])
    return testo


#: campi di ogni rinforzo, con limiti e tipo. È lo **stesso** elenco che il
#: pannello mostra: un controllo che l'API non conosce sarebbe un pulsante finto.
RINFORZI: dict[str, dict[str, Any]] = {
    "ombra": {
        "etichetta": "Ombra",
        "booleani": ("attiva", "consentita"),
        "colori": ("colore",),
        "numeri": {"opacita": (0.0, 1.0), "offset": (-60.0, 60.0), "raggio": (0.0, 60.0)},
    },
    "contorno": {
        "etichetta": "Contorno",
        "booleani": ("attivo", "consentito"),
        "colori": ("colore",),
        "numeri": {"spessore": (0.0, 24.0), "opacita": (0.0, 1.0)},
    },
    "gradiente": {
        "etichetta": "Gradiente",
        "booleani": ("attivo", "consentito"),
        "colori": ("colore",),
        "numeri": {"opacita": (0.0, 1.0), "feather": (0.0, 300.0)},
    },
    "sfondo": {
        "etichetta": "Sfondo e scrim",
        "booleani": ("attivo", "consentito", "pieno"),
        "colori": ("colore",),
        "numeri": {
            "opacita": (0.0, 1.0),
            "raggio": (0.0, 120.0),
            "margine": (0.0, 200.0),
            "margine_verticale": (0.0, 200.0),
        },
    },
}


def normalizza_rinforzo(nome: str, valore: Any, base: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """Valida un rinforzo (ombra, contorno, gradiente, sfondo).

    Solo i campi dichiarati in `RINFORZI` sopravvivono, e i numeri vengono
    riportati nei limiti: il pannello non può scrivere un'opacità di 4 o un
    margine negativo che poi il disegnatore userebbe così com'è.
    """
    schema = RINFORZI.get(nome) or {}
    risultato: dict[str, Any] = dict(base or {})
    if isinstance(valore, bool):
        chiave = (schema.get("booleani") or ("attivo",))[0]
        valore = {chiave: valore}
    if not isinstance(valore, dict):
        return risultato
    for chiave, contenuto in valore.items():
        if contenuto is None:
            continue
        if chiave in (schema.get("booleani") or ()):
            risultato[chiave] = bool(contenuto)
            continue
        if chiave in (schema.get("colori") or ()):
            colore = normalizza_hex(contenuto)
            if colore:
                risultato[chiave] = colore
            elif isinstance(contenuto, str) and contenuto.strip().lower() == "auto":
                risultato[chiave] = "auto"
            continue
        limiti = (schema.get("numeri") or {}).get(chiave)
        if limiti:
            try:
                numero = float(contenuto)
            except (TypeError, ValueError):
                continue
            minimo, massimo = limiti
            risultato[chiave] = round(max(minimo, min(massimo, numero)), 3)
    return risultato


#: le strategie del motore, con il campo che le accende/spegne dal pannello
STRATEGIE_CONTROLLI: tuple[dict[str, str], ...] = (
    {"id": "ombra_adattiva", "strategia": "ombra", "campo": "ombra.consentita", "etichetta": "Ombra"},
    {"id": "contorno", "strategia": "contorno", "campo": "contorno.consentito", "etichetta": "Contorno"},
    {"id": "gradiente_locale", "strategia": "gradiente", "campo": "gradiente.consentito", "etichetta": "Gradiente localizzato"},
    {"id": "scrim_localizzato", "strategia": "sfondo", "campo": "sfondo.consentito", "etichetta": "Scrim localizzato"},
    {"id": "sfondo_semitrasparente", "strategia": "sfondo", "campo": "sfondo.consentito", "etichetta": "Sfondo semitrasparente"},
    {"id": "riposizionamento", "strategia": "riposizionamento", "campo": "consenti_riposizionamento", "etichetta": "Riposizionamento"},
)


def contrasto_predefinito() -> dict[str, Any]:
    """La modalità predefinita: colore scelto e misurato dal motore."""
    return {
        "automatico": True,
        "colore": None,
        "rapporto_minimo": 4.5,
        "consenti_riposizionamento": True,
        # 3.7.4.2 — in modalità manuale le correzioni automatiche sono SPENTE:
        # il motore può solo dichiarare il contrasto misurato. Il pannello può
        # riaccenderle esplicitamente con questo interruttore.
        "correzioni_automatiche": False,
    }


def normalizza_contrasto(
    richiesta: Optional[dict[str, Any]], base: Optional[dict[str, Any]] = None
) -> dict[str, Any]:
    """Valida la richiesta di contrasto (modalità, HEX manuale, soglia).

    Regole dichiarate:

    * `automatico: False` **deve** portare un `colore` valido, altrimenti si
      torna alla modalità automatica: un colore manuale illeggibile non deve
      diventare un colore inventato dal motore;
    * `colore` viene normalizzato in `#RRGGBB` maiuscolo; i rinforzi
      (`ombra`, `contorno`, `gradiente`, `sfondo`) passano al motore che li
      normalizza a sua volta.
    """
    risultato = dict(contrasto_predefinito())
    #: 3.7.5.1 — il controllo della leggibilità è una cosa, l'autorizzazione a
    #: **cambiare il visual** un'altra. `correzioni_automatiche` distingue:
    #:   esplicita → l'utente ha chiesto le correzioni automatiche;
    #:   negata    → l'utente le ha spente: il motore misura e segnala, non tocca;
    #:   ereditata → nessuno ha mai scelto (progetti di prima): si comporta come
    #:               oggi, così un progetto esistente non cambia aspetto.
    correzioni_dichiarate = False
    for strato in (base or {}, richiesta or {}):
        if not isinstance(strato, dict):
            continue
        if "_correzioni_dichiarate" in strato:
            # la dichiarazione è già registrata (impianto riletto dal database):
            # si conserva così com'è, senza dedurla dai default che il
            # normalizzatore ha scritto. Altrimenti, dopo un salvataggio, ogni
            # progetto diventerebbe «correzioni negate» e cambierebbe aspetto.
            correzioni_dichiarate = correzioni_dichiarate or bool(strato.get("_correzioni_dichiarate"))
        elif "correzioni_automatiche" in strato and strato.get("correzioni_automatiche") is not None:
            correzioni_dichiarate = True
        elif strato.get("autorizzazione") in ("esplicita", "negata"):
            correzioni_dichiarate = True

    for strato in (base or {}, richiesta or {}):
        if not isinstance(strato, dict):
            continue
        for chiave in ("automatico", "consenti_riposizionamento", "correzioni_automatiche"):
            if chiave in strato and strato[chiave] is not None:
                # 3.7.4.2 — il montaggio copia il contrasto di progetto dentro ogni
                # testo (`automatico: true`, nessun `colore`): quel «true» è un
                # default, non una scelta, e cancellava la modalità manuale
                # impostata nel pannello (il motore tornava a mettere lo scrim).
                # Una scelta deliberata dichiara `colore` (anche null) o
                # `correzioni_automatiche`.
                if (
                    chiave == "automatico"
                    and bool(strato[chiave])
                    and "colore" not in strato
                    and not strato.get("correzioni_automatiche")
                    and risultato.get("automatico") is False
                    and risultato.get("colore")
                ):
                    continue
                risultato[chiave] = bool(strato[chiave])
        if "colore" in strato:
            risultato["colore"] = normalizza_hex(strato.get("colore"))
        if "rapporto_minimo" in strato and strato["rapporto_minimo"] is not None:
            try:
                numero = float(strato["rapporto_minimo"])
            except (TypeError, ValueError):
                numero = 4.5
            minimo, massimo = RAPPORTO_MINIMO_LIMITI
            risultato["rapporto_minimo"] = round(min(massimo, max(minimo, numero)), 2)
        for chiave in ("ombra", "contorno", "gradiente", "sfondo"):
            if strato.get(chiave) is not None:
                risultato[chiave] = normalizza_rinforzo(chiave, strato[chiave], risultato.get(chiave))
        # le strategie si accendono e si spengono per nome, dal pannello
        if isinstance(strato.get("strategie"), dict):
            for voce in STRATEGIE_CONTROLLI:
                nome_strategia = voce["id"]
                if nome_strategia not in strato["strategie"]:
                    continue
                abilitata = bool(strato["strategie"][nome_strategia])
                campo = voce["campo"]
                if "." in campo:
                    rinforzo, sotto = campo.split(".", 1)
                    aggiornato = dict(risultato.get(rinforzo) or {})
                    aggiornato[sotto] = abilitata
                    risultato[rinforzo] = aggiornato
                else:
                    risultato[campo] = abilitata
    if not risultato["automatico"] and not risultato["colore"]:
        # manuale senza colore valido: non è manuale
        risultato["automatico"] = True
    if risultato["automatico"]:
        risultato["colore"] = None
    risultato["_correzioni_dichiarate"] = correzioni_dichiarate
    risultato["autorizzazione"] = (
        ("esplicita" if risultato.get("correzioni_automatiche") else "negata")
        if correzioni_dichiarate
        else "ereditata"
    )
    return risultato


def strategie_controllabili(contrasto: Optional[dict[str, Any]]) -> list[dict[str, Any]]:
    """Le strategie del motore con lo stato acceso/spento e il campo che le regge.

    3.7.4.2 — prima il pannello mostrava un elenco **informativo** («invasività
    2») e l'utente non poteva spegnere nulla: lo scrim imposto dal motore restava
    lì. Qui ogni riga dice anche quale campo dello stile la comanda, così il
    pannello può offrire un interruttore vero.
    """
    contrasto = contrasto or {}
    from kora_studio.agents import text_contrast

    stato_per_campo: dict[str, bool] = {
        "ombra.consentita": bool((contrasto.get("ombra") or {}).get("consentita", True)),
        "contorno.consentito": bool((contrasto.get("contorno") or {}).get("consentito", False)),
        "gradiente.consentito": bool((contrasto.get("gradiente") or {}).get("consentito", True)),
        "sfondo.consentito": bool((contrasto.get("sfondo") or {}).get("consentito", True)),
        "consenti_riposizionamento": bool(contrasto.get("consenti_riposizionamento", True)),
    }
    elenco: list[dict[str, Any]] = []
    for voce in text_contrast.elenco_strategie():
        controllo = next((c for c in STRATEGIE_CONTROLLI if c["id"] == voce["id"]), None)
        riga = dict(voce)
        riga["controllabile"] = controllo is not None
        if controllo:
            riga["campo"] = controllo["campo"]
            riga["abilitata"] = stato_per_campo.get(controllo["campo"], True)
            riga["attiva_ora"] = False
        else:
            riga["campo"] = None
            riga["abilitata"] = True
        elenco.append(riga)
    # il funzionamento reale: «abilitata» vuol dire «il motore può usarla»
    automatico = bool(contrasto.get("automatico", True))
    correzioni = bool(contrasto.get("correzioni_automatiche", False))
    for riga in elenco:
        riga["usabile_ora"] = bool(riga.get("abilitata")) and (automatico or correzioni)
        if riga["id"] in ("avorio_su_scuro", "blu_su_chiaro"):
            riga["usabile_ora"] = automatico
    return elenco


PRESET_BRAND: dict[str, dict[str, Any]] = {
    "Editoriale KORA": {
        "famiglia": "brand_default",
        "dimensione": 60,
        "peso": 400,
        "interlinea": 1.28,
        "spaziatura": 0.0,
        "allineamento": "center",
    },
    "Titolo ampio": {
        "famiglia": "brand_default",
        "dimensione": 96,
        "peso": 500,
        "interlinea": 1.10,
        "spaziatura": 0.0,
        "allineamento": "center",
    },
    "Didascalia tecnica": {
        "famiglia": "space_grotesk",
        "dimensione": 36,
        "peso": 400,
        "interlinea": 1.30,
        "spaziatura": 2.0,
        "allineamento": "center",
    },
    "CTA oro": {
        "famiglia": "space_grotesk",
        "dimensione": 44,
        "peso": 500,
        "colore": "#D6C39B",
        "spaziatura": 2.4,
        "allineamento": "center",
    },
}


# --------------------------------------------------------------------------- #
# impianto: dove vive la tipografia di un progetto
# --------------------------------------------------------------------------- #
def impianto_vuoto() -> dict[str, Any]:
    """La forma vuota dell'impianto: `globale`, `scene`, `preset_attivo`."""
    return {"globale": {}, "scene": {}, "preset_attivo": None}


def leggi_impianto(preferenze: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Estrae l'impianto da `preferences_json` senza perdere ciò che non conosce."""
    preferenze = preferenze or {}
    grezzo = preferenze.get("tipografia") if isinstance(preferenze, dict) else None
    impianto = impianto_vuoto()
    if isinstance(grezzo, dict):
        if isinstance(grezzo.get("globale"), dict):
            impianto["globale"] = dict(grezzo["globale"])
        if isinstance(grezzo.get("scene"), dict):
            impianto["scene"] = {str(k): dict(v or {}) for k, v in grezzo["scene"].items()}
        impianto["preset_attivo"] = grezzo.get("preset_attivo")
    return impianto


def scrivi_impianto(impianto: dict[str, Any]) -> dict[str, Any]:
    """Riporta l'impianto nella forma da salvare in `preferences_json["tipografia"]`."""
    pulito = impianto_vuoto()
    if isinstance(impianto.get("globale"), dict):
        pulito["globale"] = normalizza_stile(impianto["globale"])
    if isinstance(impianto.get("scene"), dict):
        for chiave, voce in impianto["scene"].items():
            voce = voce or {}
            scena: dict[str, Any] = {}
            if isinstance(voce.get("stile"), dict):
                scena["stile"] = normalizza_stile(voce["stile"])
            if isinstance(voce.get("testi"), dict):
                scena["testi"] = {
                    str(i): normalizza_stile(stile) for i, stile in voce["testi"].items() if isinstance(stile, dict)
                }
            if scena:
                pulito["scene"][str(chiave)] = scena
    pulito["preset_attivo"] = impianto.get("preset_attivo")
    return pulito


# --------------------------------------------------------------------------- #
# normalizzazione e limiti
# --------------------------------------------------------------------------- #
def _limita(nome: str, valore: Any) -> Any:
    minimo, massimo = LIMITI[nome]
    try:
        numero = float(valore)
    except (TypeError, ValueError):
        return None
    return max(minimo, min(massimo, numero))


def ruolo_predefinito(testo: Optional[dict[str, Any]]) -> str:
    """Il ruolo di un testo: quello dichiarato se valido, altrimenti «editoriale».

    Un ruolo sconosciuto non deve diventare un errore di render: si corregge
    qui, una volta, invece di lasciare che ogni chiamante inventi un fallback.
    """
    dichiarato = str((testo or {}).get("ruolo") or "").strip().lower()
    return dichiarato if dichiarato in RUOLI else "editoriale"


def normalizza_stile(stile: Optional[dict[str, Any]], base: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """Valida e limita uno strato di stile. I dizionari annidati si **fondono**.

    `base` serve a non perdere i sotto-campi (es. `ombra.opacita`) quando lo
    strato dichiara solo `ombra.attiva`.
    """
    risultato: dict[str, Any] = {}
    for chiave, valore in (base or {}).items():
        risultato[chiave] = json.loads(json.dumps(valore)) if isinstance(valore, (dict, list)) else valore
    for chiave, valore in (stile or {}).items():
        if chiave in ANNIDATE:
            corrente = risultato.get(chiave)
            if isinstance(valore, dict):
                unito = dict(corrente) if isinstance(corrente, dict) else {}
                unito.update({k: v for k, v in valore.items() if v is not None})
                risultato[chiave] = (
                    normalizza_contrasto(unito, corrente) if chiave == "contrasto" else unito
                )
            elif valore is not None:
                risultato[chiave] = valore
            continue
        if valore is None:
            continue
        if chiave in LIMITI:
            numero = _limita(chiave, valore)
            if numero is not None:
                risultato[chiave] = numero
            continue
        if chiave == "famiglia":
            risultato["famiglia"] = str(valore) if str(valore) in FAMIGLIE else "brand_default"
            continue
        if chiave == "posizione":
            testo = str(valore)
            risultato["posizione"] = testo if testo in POSIZIONI else "center"
            continue
        if chiave == "allineamento":
            testo = str(valore)
            risultato["allineamento"] = testo if testo in ALLINEAMENTI else "center"
            continue
        if chiave in ("colore", "colore_hex"):
            colore = normalizza_colore_libero(valore)
            if colore:
                risultato[chiave] = colore
            else:
                # un colore illeggibile non si conserva: meglio il livello
                # superiore che una tinta inventata
                risultato.pop(chiave, None)
            continue
        if chiave in ("animazione_ingresso", "animazione_uscita"):
            testo = str(valore)
            risultato[chiave] = testo if testo in ANIMAZIONI else "fade_in"
            continue
        if chiave == "gestione_righe":
            testo = str(valore)
            risultato["gestione_righe"] = testo if testo in GESTIONE_RIGHE else "automatica"
            continue
        if chiave == "ruolo" and str(valore) in RUOLI:
            risultato["ruolo"] = str(valore)
            continue
        if chiave.startswith("_"):
            continue
        risultato[chiave] = valore
    return risultato


def _campi_testo(testo: Optional[dict[str, Any]]) -> dict[str, Any]:
    """I campi di stile contenuti in un elemento `testi_schermo` del JSON."""
    if not isinstance(testo, dict):
        return {}
    chiavi = set(LIMITI) | {
        "famiglia", "font", "posizione", "allineamento", "animazione_ingresso",
        "animazione_uscita", "durata_animazione", "gestione_righe", "colore",
        "colore_hex", "ombra", "contorno", "gradiente", "sfondo", "contrasto", "ruolo",
    }
    # 3.7.5 — l'elemento canonico tiene lo stile in `stile`: prima si leggevano
    # solo le chiavi piatte e lo stile scritto nell'elemento si perdeva.
    annidato = testo.get("stile") if isinstance(testo.get("stile"), dict) else {}
    campi = {**{k: v for k, v in annidato.items() if k in chiavi},
             **{k: v for k, v in testo.items() if k in chiavi}}
    if "font" in campi and "famiglia" not in campi:
        campi["famiglia"] = campi.pop("font")
    if "colore" in campi and "colore_hex" not in campi:
        campi["colore_hex"] = campi.pop("colore")
    return campi


def _campi_testo_piatto(testo: Optional[dict[str, Any]]) -> dict[str, Any]:
    """I campi di stile **piatti** di un testo: la forma del protocollo `kora-reel/2`.

    Il blocco annidato `testo["stile"]` è escluso di proposito: da 3.7.5.1 il suo
    livello di precedenza dipende da `stile_origine` (importato o manuale), e
    `risolvi` lo applica al gradino che gli spetta.
    """
    if not isinstance(testo, dict):
        return {}
    chiavi = set(LIMITI) | {
        "famiglia", "font", "posizione", "allineamento", "animazione_ingresso",
        "animazione_uscita", "durata_animazione", "gestione_righe", "colore",
        "colore_hex", "ombra", "contorno", "gradiente", "sfondo", "contrasto", "ruolo",
    }
    campi = {k: v for k, v in testo.items() if k in chiavi and k not in ("stile", "nome")}
    if "font" in campi and "famiglia" not in campi:
        campi["famiglia"] = campi.pop("font")
    if "colore" in campi and "colore_hex" not in campi:
        campi["colore_hex"] = campi.pop("colore")
    return campi


#: forza dei livelli: serve a decidere fra `colore` e `colore_hex`
_FORZA_LIVELLO = {"ruolo": 1, "preset": 2, "import": 3, "manuale": 4}
#: e forza dell'ambito: a parità di livello vince la scelta più specifica
_FORZA_AMBITO = {"default": 0, "progetto": 1, "scena": 2, "testo": 3, "elemento": 4}


def _allinea_colore(stile: dict[str, Any], livelli: dict[str, Any]) -> None:
    """Tiene allineati `colore` e `colore_hex`, con la forza del livello.

    Nel protocollo il colore del testo si chiama `colore`; nel pannello e nel
    disegnatore si chiama `colore_hex`. Sono lo stesso campo: si decide una volta
    sola, al livello più forte che lo dichiara.
    """
    colore = stile.get("colore")
    esa = stile.get("colore_hex")
    if not colore and not esa:
        return
    def forza(campo: str) -> tuple[int, int]:
        voce = livelli.get(campo) or {}
        return (
            _FORZA_LIVELLO.get(voce.get("livello"), 0),
            _FORZA_AMBITO.get(voce.get("ambito"), 0),
        )

    forza_colore, forza_esa = forza("colore"), forza("colore_hex")
    if esa and (not colore or forza_esa >= forza_colore):
        stile["colore"] = esa
        if "colore_hex" in livelli:
            livelli["colore"] = dict(livelli["colore_hex"])
    elif colore and (not esa or forza_colore > forza_esa):
        stile["colore_hex"] = colore
        if "colore" in livelli:
            livelli["colore_hex"] = dict(livelli["colore"])


def _ruolo_di(testo: Optional[dict[str, Any]], indice: int) -> str:
    """Il ruolo dell'elemento: dichiarato, oppure dedotto dalla posizione."""
    if isinstance(testo, dict):
        ruolo = str(testo.get("ruolo") or "").strip().lower()
        if ruolo in RUOLI:
            return ruolo
        posizione = str(testo.get("posizione") or "").lower()
        if posizione.startswith("bottom") and indice > 0:
            return "sottotitolo"
    return "editoriale"


# --------------------------------------------------------------------------- #
# risoluzione dello stile di UN testo
# --------------------------------------------------------------------------- #
def chiave_scena(scena: int, uid: Optional[str] = None) -> str:
    """La chiave con cui si indicizza lo stile di una scena.

    3.7.3 (C4) — l'identità stabile è `scene_uid`: la numerazione è una
    conseguenza della timeline e cambia quando si aggiunge un'intro o si
    riordina. I progetti vecchi usano il numero: resta come ripiego.
    """
    if uid:
        return f"uid:{uid}"
    return str(scena)


def risolvi(
    impianto: Optional[dict[str, Any]],
    *,
    scena: int,
    indice: int,
    testo: Optional[dict[str, Any]] = None,
    ruolo: Optional[str] = None,
    uid: Optional[str] = None,
    elemento_id: Optional[str] = None,
    elemento_stile: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Lo stile **effettivo** di un testo, con la provenienza di ogni livello.

    Restituisce `{ruolo, stile, provenienza, disegnabile}`. Nessuna eccezione:
    un testo senza stile valido ricade sui default di ruolo e lo dichiara.
    """
    impianto = impianto or impianto_vuoto()
    ruolo_scelto = (ruolo or _ruolo_di(testo, indice)).strip().lower()
    if ruolo_scelto not in RUOLI:
        ruolo_scelto = "editoriale"
    base = dict(STILI_RUOLO.get(ruolo_scelto) or STILI_RUOLO["editoriale"])
    base["ruolo"] = ruolo_scelto

    provenienza: dict[str, str] = {k: "ruolo" for k in base}
    #: per ogni campo: da quale **famiglia** viene il valore effettivo
    #: (ruolo · preset · import · manuale) e in quale **ambito** è stato scritto.
    #: `provenienza` resta la mappa storica, questa la dice più chiaramente.
    livelli: dict[str, dict[str, str]] = {k: {"livello": "ruolo", "ambito": "default"} for k in base}

    def _applica(strato: dict[str, Any], *, livello: str, ambito: str) -> None:
        nonlocal stile
        if not isinstance(strato, dict) or not strato:
            return
        stile = normalizza_stile(strato, stile)
        for chiave in strato:
            if strato.get(chiave) is None:
                continue
            provenienza[chiave] = ambito if livello == "manuale" else livello
            livelli[chiave] = {"livello": livello, "ambito": ambito}

    # 3.7.5.1 — ORDINE DELLE PRECEDENZE (l'ultimo vince):
    #   1 ruolo (default del ruolo)            → automatico
    #   2 preset di progetto                   → automatico
    #   3 valori espliciti del JSON importato  → import
    #   4 modifiche manuali (progetto → scena → testo → elemento)
    # È l'ordine chiesto dall'audit: il valore dichiarato nel file non può più
    # essere scavalcato dai default, e la scelta manuale resta la più forte.
    stile = dict(base)

    globale = impianto.get("globale") if isinstance(impianto.get("globale"), dict) else {}
    #: da dove viene lo strato globale: un preset scelto o una modifica manuale.
    #: L'assenza del marcatore vale «manuale»: i progetti di prima non cambiano.
    globale_origine = str(impianto.get("globale_origine") or "manuale").lower()
    if globale:
        if globale_origine == "preset":
            _applica(globale, livello="preset", ambito="progetto")

    # i campi **piatti** del testo (forma legacy e forma piatta del protocollo)
    piatto = _campi_testo_piatto(testo)
    importato = dict(piatto)
    origine_elemento = str((testo or {}).get("stile_origine") or "utente").lower()
    annidato = (testo or {}).get("stile") if isinstance((testo or {}).get("stile"), dict) else {}
    if origine_elemento.startswith("import"):
        # lo stile importato è un valore di partenza: sta sopra ruolo e preset,
    # sotto ogni scelta manuale
        importato = {**{k: v for k, v in annidato.items() if v is not None}, **importato}
    _applica(importato, livello="import", ambito="testo")

    if globale and globale_origine != "preset":
        _applica(globale, livello="manuale", ambito="progetto")

    mappa_scene = impianto.get("scene") if isinstance(impianto.get("scene"), dict) else {}
    # 3.7.3 (C4) — prima l'identità stabile, poi il numero (compatibilità)
    voce_scena: dict[str, Any] = {}
    chiave_usata = chiave_scena(scena, uid)
    if uid:
        candidata = mappa_scene.get(chiave_usata)
        if isinstance(candidata, dict):
            voce_scena = candidata
        else:
            chiave_usata = str(scena)
    if not voce_scena:
        candidata = mappa_scene.get(str(scena))
        voce_scena = candidata if isinstance(candidata, dict) else {}
        chiave_usata = str(scena) if voce_scena else chiave_usata
    if isinstance(voce_scena, dict) and isinstance(voce_scena.get("stile"), dict):
        _applica(voce_scena["stile"], livello="manuale", ambito="scena")
    if isinstance(voce_scena, dict) and isinstance(voce_scena.get("testi"), dict):
        # 3.7.5 — prima l'identità dell'elemento (`el:…`), poi l'indice storico:
        # un testo nuovo in mezzo alla scena non deve rubare lo stile di un altro.
        mappa = voce_scena["testi"]
        elemento = mappa.get(str(elemento_id)) if elemento_id else None
        if not isinstance(elemento, dict):
            elemento = mappa.get(str(indice))
        if isinstance(elemento, dict):
            _applica(elemento, livello="manuale", ambito="elemento")

    # 3.7.5 — lo stile scritto **nell'elemento** vince su progetto e scena: è la
    # scelta più specifica (payoff e footer della chiusura si governano così).
    if isinstance(elemento_stile, dict) and elemento_stile:
        _applica(elemento_stile, livello="manuale", ambito="elemento")

    # 3.7.5.1 — lo stile scritto **nell'elemento** vale come scelta manuale,
    # tranne quando è quello importato (già applicato al gradino 3)
    if annidato and not origine_elemento.startswith("import"):
        _applica(annidato, livello="manuale", ambito="elemento")

    # 3.7.5.1 — `colore` e `colore_hex` sono lo stesso colore: se i due campi
    # arrivano da livelli diversi vince quello più forte, e il valore si allinea.
    # Senza questo, il colore importato restava in `colore_hex` mentre il
    # disegnatore legge `colore` (e usciva l'avorio di ruolo al posto dell'oro
    # dichiarato nel file).
    _allinea_colore(stile, livelli)

    # coerenza finale: il ruolo non si eredita per sbaglio
    stile["ruolo"] = ruolo_scelto
    disegnabile = ruolo_scelto in RUOLI_DISEGNABILI and bool(
        str((testo or {}).get("testo") or "").strip()
    )
    return {
        "ruolo": ruolo_scelto,
        "stile": stile,
        "provenienza": provenienza,
        # 3.7.5.1 — livello e ambito di ogni campo (manuale/import/preset/ruolo)
        "livelli": livelli,
        "disegnabile": disegnabile,
        # 3.7.3 (C4) — la chiave con cui è stato trovato lo stile di scena:
        # «uid:…» se l'identità stabile è disponibile, altrimenti il numero
        "chiave_scena": chiave_usata,
    }


# --------------------------------------------------------------------------- #
# safe area 9:16
# --------------------------------------------------------------------------- #
def safe_area(larghezza: int = 1080, altezza: int = 1920) -> dict[str, int]:
    """I margini di sicurezza riscalati sulla risoluzione effettiva."""
    return {
        "sinistra": int(round(SAFE_AREA["sinistra"] * larghezza / 1080)),
        "destra": int(round(SAFE_AREA["destra"] * larghezza / 1080)),
        "alto": int(round(SAFE_AREA["alto"] * altezza / 1920)),
        "basso": int(round(SAFE_AREA["basso"] * altezza / 1920)),
    }


def verifica_safe_area(
    box: Optional[dict[str, Any]], *, larghezza: int = 1080, altezza: int = 1920
) -> dict[str, Any]:
    """Il testo è dentro i margini? Restituisce violazioni leggibili, non un booleano."""
    margini = safe_area(larghezza, altezza)
    if not isinstance(box, dict):
        return {"ok": False, "violazioni": ["ingombro non calcolabile"], "margini": margini, "box": None}
    x = int(box.get("x") or 0)
    y = int(box.get("y") or 0)
    w = int(box.get("larghezza") or 0)
    h = int(box.get("altezza") or 0)
    violazioni: list[str] = []
    if x < margini["sinistra"]:
        violazioni.append(f"tagliato a sinistra ({x} < {margini['sinistra']} px)")
    if x + w > larghezza - margini["destra"]:
        violazioni.append(f"tagliato a destra ({x + w} > {larghezza - margini['destra']} px)")
    if y < margini["alto"]:
        violazioni.append(f"tagliato in alto ({y} < {margini['alto']} px)")
    if y + h > altezza - margini["basso"]:
        violazioni.append(f"tagliato in basso ({y + h} > {altezza - margini['basso']} px)")
    return {"ok": not violazioni, "violazioni": violazioni, "margini": margini, "box": box}


# --------------------------------------------------------------------------- #
# operazioni collettive (pannello)
# --------------------------------------------------------------------------- #
def applica_a_tutte(
    impianto: Optional[dict[str, Any]],
    *,
    modo: str = "scena",
    ruolo: Optional[str] = None,
    stile: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Porta uno stile a tutte le scene (`modo="scena"`) o a tutti gli elementi.

    `modo="scena"` scrive il **livello progetto** e toglie gli override: è
    l'unico modo perché «applica a tutte» valga davvero per tutte, anche per le
    scene che avevano già un override. Scrivere un override per ogni scena
    esistente (comportamento precedente) lasciava fuori le scene nuove e, su un
    progetto senza override, non faceva assolutamente nulla.
    `modo="elemento"` scrive invece l'override su ogni elemento già toccato.
    """
    impianto = json.loads(json.dumps(impianto or impianto_vuoto()))
    stile = normalizza_stile(stile or {})
    modo = "elemento" if str(modo) == "elemento" else "scena"
    toccate: list[str] = []
    scene_ripulite: list[str] = []

    if modo == "scena":
        impianto["globale"] = normalizza_stile(stile, impianto.get("globale") or {})
        toccate.append("globale")
        for chiave in list((impianto.get("scene") or {}).keys()):
            impianto["scene"].pop(chiave, None)
            scene_ripulite.append(str(chiave))
    else:
        for chiave, voce in list((impianto.get("scene") or {}).items()):
            voce = dict(voce or {})
            testi = dict(voce.get("testi") or {})
            for indice in (testi or {}).keys():
                testi[indice] = normalizza_stile(stile, testi[indice] if isinstance(testi[indice], dict) else {})
                toccate.append(f"scene.{chiave}.testi.{indice}")
            if testi:
                voce["testi"] = testi
                impianto["scene"][str(chiave)] = voce
        # se il ruolo è dichiarato, si applica a tutti i testi di quel ruolo:
        # il chiamante lo traduce in override di elemento, qui si registra
    return {
        "ok": bool(toccate),
        "modo": modo,
        "ruolo": ruolo,
        "stile": stile,
        "toccate": toccate,
        "scene_ripulite": scene_ripulite,
        "impianto": impianto,
    }


def ripristina(
    impianto: Optional[dict[str, Any]],
    *,
    scena: int,
    indice: Optional[int] = None,
    chiave: Optional[str] = None,
) -> dict[str, Any]:
    """Toglie gli override: dell'elemento (se `indice`) o dell'intera scena.

    3.7.3 (C4) — `chiave` è l'identità stabile (`uid:…`); il numero resta per i
    progetti salvati prima di questa versione.
    """
    impianto = json.loads(json.dumps(impianto or impianto_vuoto()))
    chiave = str(chiave or scena)
    voce = (impianto.get("scene") or {}).get(chiave)
    fatto = False
    if isinstance(voce, dict):
        if indice is None:
            impianto["scene"].pop(chiave, None)
            fatto = True
        elif isinstance(voce.get("testi"), dict) and str(indice) in voce["testi"]:
            voce["testi"].pop(str(indice), None)
            if not voce["testi"]:
                voce.pop("testi", None)
            if not voce:
                impianto["scene"].pop(chiave, None)
            fatto = True
    return {"ok": fatto, "impianto": impianto, "scena": scena, "indice": indice}


# --------------------------------------------------------------------------- #
# presets: di marca + personali
# --------------------------------------------------------------------------- #
def _file_preset() -> Path:
    # `config.DATA_DIR` letto al momento della chiamata: con `from ... import
    # DATA_DIR` i test (e un'installazione con cartella dati diversa) avrebbero
    # scritto i preset nell'albero del repository.
    return Path(config.DATA_DIR) / "tipografia_preset.json"


def _leggi_preset_personali() -> dict[str, dict[str, Any]]:
    percorso = _file_preset()
    if not percorso.is_file():
        return {}
    try:
        dati = json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {str(k): v for k, v in (dati or {}).items() if isinstance(v, dict)}


def elenco_preset() -> list[dict[str, Any]]:
    """Preset di marca (non eliminabili) e personali, con la loro origine."""
    elenco = [
        {"nome": nome, "origine": "brand", "stile": stile}
        for nome, stile in PRESET_BRAND.items()
    ]
    elenco.extend(
        {"nome": nome, "origine": "personale", "stile": stile}
        for nome, stile in sorted(_leggi_preset_personali().items())
    )
    return elenco


def salva_preset(nome: str, stile: dict[str, Any]) -> dict[str, Any]:
    """Salva (o sostituisce) un preset personale. Il nome è la chiave."""
    nome = str(nome or "").strip()
    if not nome:
        raise ValueError("il preset ha bisogno di un nome")
    if nome in PRESET_BRAND:
        raise ValueError(f"«{nome}» è un preset di marca: scegli un altro nome")
    personali = _leggi_preset_personali()
    personali[nome] = normalizza_stile(stile)
    percorso = _file_preset()
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text(json.dumps(personali, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "nome": nome, "stile": personali[nome]}


def elimina_preset(nome: str) -> dict[str, Any]:
    personali = _leggi_preset_personali()
    if str(nome) not in personali:
        raise KeyError(f"preset «{nome}» non trovato")
    personali.pop(str(nome))
    _file_preset().write_text(json.dumps(personali, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "nome": str(nome)}


def preset_per_nome(nome: str) -> Optional[dict[str, Any]]:
    for voce in elenco_preset():
        if voce["nome"] == nome:
            return voce["stile"]
    return None


# --------------------------------------------------------------------------- #
# font
# --------------------------------------------------------------------------- #
def percorso_font(famiglia: str = "brand_default") -> Optional[Path]:
    """Il file del font di marca, se esiste. Nessun font di sistema inventato."""
    nome = FAMIGLIE.get(str(famiglia), FAMIGLIE["brand_default"])
    candidati = [
        Path(ASSETS_KORA_DIR) / f"{nome.replace(' ', '')}.ttf",
        Path(ASSETS_KORA_DIR) / f"{nome}.ttf",
        Path(ASSETS_KORA_DIR) / "fonts" / f"{nome.replace(' ', '')}.ttf",
    ]
    for candidato in candidati:
        if candidato.is_file():
            return candidato
    return None
