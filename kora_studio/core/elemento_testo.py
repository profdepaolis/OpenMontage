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
    "didascalia",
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
        "text",
        "style",
        "tipografia",
        "contenuto",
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

#: I nomi con cui il file dichiara il blocco di stile annidato (SPEC 3.7.5.1 §2.2).
GRUPPI_STILE = ("stile", "style", "tipografia")

#: Campi tipografici canonici e i loro sinonimi accettati nel file (SPEC §2.2).
#: Un sinonimo è lo **stesso campo**: non è un conflitto.
CAMPI_STILE: dict[str, tuple[str, ...]] = {
    "posizione": ("posizione", "position"),
    "dimensione": ("dimensione", "dimensione_px", "size_px", "font_size", "dimension"),
    "font": ("font", "famiglia", "family"),
    "peso": ("peso", "weight"),
    "colore": ("colore", "colore_hex", "color"),
    "opacita": ("opacita", "opacity"),
    "interlinea": ("interlinea", "line_height"),
    "spaziatura": ("spaziatura", "letter_spacing"),
    "larghezza_massima": ("larghezza_massima", "max_width"),
    "gestione_righe": ("gestione_righe", "wrap"),
    "animazione_ingresso": ("animazione_ingresso",),
    "animazione_uscita": ("animazione_uscita",),
    "durata_animazione": ("durata_animazione",),
    "ombra": ("ombra", "shadow"),
    "contorno": ("contorno", "outline"),
    "gradiente": ("gradiente", "gradient"),
    "sfondo": ("sfondo", "background"),
    "contrasto": ("contrasto", "contrast"),
}

#: Sinonimo → campo canonico.
SINONIMI_STILE: dict[str, str] = {
    sinonimo.lower(): canonico
    for canonico, sinonimi in CAMPI_STILE.items()
    for sinonimo in sinonimi
}

#: Alias di geometria (l'allineamento vive nella geometria, non nello stile).
SINONIMI_GEOMETRIA: dict[str, str] = {
    "allineamento": "allineamento",
    "align": "allineamento",
}

#: Traduzione **fissa** fra vocabolario del file e vocabolario del motore (SPEC §2.3).
TRADUZIONE_FONT: dict[str, str] = {
    "kora_sans": "space_grotesk",
    "sans": "space_grotesk",
    "grotesk": "space_grotesk",
    "kora_serif": "brand_default",
    "serif": "brand_default",
    "kora_serif_italic": "playfair",
    "serif_italic": "playfair",
    "space_grotesk": "space_grotesk",
    "playfair": "playfair",
    "brand_default": "brand_default",
}

#: Precedenza dichiarata, dal più forte al più debole (SPEC §2.4).
PRECEDENZA = ("manuale", "json", "preset", "default")


def _campi_supportati() -> frozenset[str]:
    """Tutti i nomi che il contratto riconosce: noti, sinonimi, gruppi, geometria."""
    return frozenset(
        set(CAMPI_NOTI)
        | set(SINONIMI_STILE)
        | set(SINONIMI_GEOMETRIA)
        | set(GRUPPI_STILE)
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


def _copia(dati: Any) -> Any:
    """Copia **profonda** di strutture JSON: l'ingresso non si tocca mai (V04)."""
    import copy

    return copy.deepcopy(dati)


def _piatto_semplice(dati: Any) -> dict[str, Any]:
    """Dizionario semplice e profondo: nessun oggetto condiviso con l'ingresso."""
    if not isinstance(dati, Mapping):
        return {}
    return {str(k): _copia(v) for k, v in dati.items()}


def _stile_da(dati: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Estrae lo stile da un dizionario: (annidato, piatto, extra non riconosciuti).

    * ``annidato`` — i campi dentro ``stile``/``style``/``tipografia``, con nome canonico;
    * ``piatto`` — gli stessi campi dichiarati in testa all'elemento;
    * ``extra`` — chiavi non riconosciute, conservate con il loro nome originale.

    I sinonimi non sono conflitti: ``kora_sans`` e ``font`` sono lo stesso campo.
    """
    annidato: dict[str, Any] = {}
    extra: dict[str, Any] = {}
    for gruppo in GRUPPI_STILE:
        blocco = dati.get(gruppo)
        if not isinstance(blocco, Mapping):
            continue
        for chiave, valore in blocco.items():
            nome = str(chiave)
            canonico = SINONIMI_STILE.get(nome.lower())
            if canonico:
                annidato[canonico] = _copia(valore)
            elif nome.lower() in SINONIMI_GEOMETRIA or nome in _GEOMETRIA_IN_STILE:
                continue  # geometria: la gestisce l'altro ramo
            else:
                extra.setdefault(nome, _copia(valore))
    piatto: dict[str, Any] = {}
    for nome, valore in dati.items():
        if nome in GRUPPI_STILE:
            continue
        canonico = SINONIMI_STILE.get(str(nome).lower())
        if not canonico:
            continue
        # se il file scrive sia il nome canonico sia un sinonimo, vince il canonico
        if canonico in piatto and str(nome).lower() != canonico:
            continue
        piatto[canonico] = _copia(valore)
    return annidato, piatto, extra


def _conflitti_sinonimi(dati: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Due sinonimi dello stesso campo con valori diversi: si dichiara (V02/V03).

    `dimensione: 73` e `dimensione_px: 60` sono lo **stesso** campo scritto due volte.
    Un sinonimo non è un conflitto quando i valori coincidono; quando non coincidono
    vince la scrittura canonica e il disaccordo non sparisce in silenzio.
    """
    conflitti: list[dict[str, Any]] = []
    for canonico, sinonimi in CAMPI_STILE.items():
        visti: list[tuple[str, Any]] = []
        for sinonimo in sinonimi:
            for chiave in dati:
                if str(chiave).lower() != sinonimo:
                    continue
                valore = dati[chiave]
                if isinstance(valore, Mapping):
                    continue
                visti.append((str(chiave).lower(), valore))
        if len({str(v) for _, v in visti}) > 1:
            canonica = next(((k, v) for k, v in visti if k == canonico), visti[-1])
            alternativa = next(((k, v) for k, v in visti if k != canonica[0]), visti[0])
            conflitti.append(
                {
                    "campo": f"stile.{canonico}",
                    "chiave_vinta": canonica[0],
                    "valore_piatto": canonica[1],
                    "chiave_alternativa": alternativa[0],
                    "valore_annidato": alternativa[1],
                    "vince": "piatto",
                    "motivo": "sinonimi dello stesso campo con valori diversi: vince il nome canonico",
                }
            )
    return conflitti


def _geometria_da(dati: Mapping[str, Any]) -> dict[str, Any]:
    """Geometria dichiarata: blocco ``geometria``, chiavi piatte, o dentro ``stile``."""
    trovata: dict[str, Any] = {}
    blocco = dati.get("geometria")
    if isinstance(blocco, Mapping):
        trovata.update(_piatto_semplice(blocco))
    for gruppo in GRUPPI_STILE:
        interno = dati.get(gruppo)
        if isinstance(interno, Mapping):
            for chiave, valore in interno.items():
                canonico = SINONIMI_GEOMETRIA.get(str(chiave).lower()) or (
                    str(chiave) if chiave in _GEOMETRIA_IN_STILE else None
                )
                if canonico:
                    trovata.setdefault(canonico, _copia(valore))
    for nome, valore in dati.items():
        canonico = SINONIMI_GEOMETRIA.get(str(nome).lower()) or (
            nome if nome in _GEOMETRIA_IN_STILE else None
        )
        if canonico:
            trovata[canonico] = _copia(valore)
    return trovata


def _fonti_stile(
    *,
    manuale: Mapping[str, Any],
    piatto: Mapping[str, Any],
    annidato: Mapping[str, Any],
    preset: Mapping[str, Any],
) -> tuple[dict[str, tuple[str, Any]], list[dict[str, Any]]]:
    """Per ogni campo tipografico: la fonte più forte e il valore effettivo.

    Ordine (SPEC §2.1 e §2.4): **manuale > piatto > annidato > preset**.
    Quando piatto e annidato dichiarano lo stesso campo con valori diversi, vince il
    piatto e il conflitto viene restituito perché sia registrato.
    """
    campi = set(manuale) | set(piatto) | set(annidato) | set(preset)
    scelte: dict[str, tuple[str, Any]] = {}
    conflitti: list[dict[str, Any]] = []
    for campo in sorted(campi):
        if campo in piatto and campo in annidato and piatto[campo] != annidato[campo]:
            conflitti.append(
                {
                    "campo": f"stile.{campo}",
                    "valore_piatto": piatto[campo],
                    "valore_annidato": annidato[campo],
                    "vince": "piatto",
                    "motivo": "SPEC_JSON_3.7.5.1 §2.1: a parità di forma vince il campo piatto",
                }
            )
        for fonte, sorgente in (
            ("manuale", manuale),
            ("json", piatto),
            ("json_annidato", annidato),
            ("preset", preset),
        ):
            if campo in sorgente and sorgente[campo] is not None:
                scelte[campo] = ("json" if fonte == "json_annidato" else fonte, _copia(sorgente[campo]))
                break
    return scelte, conflitti


def _font_motore(font: Any) -> Optional[str]:
    """Traduzione dichiarata file → motore; ``None`` se il font non è nel vocabolario."""
    if font is None:
        return None
    return TRADUZIONE_FONT.get(str(font).strip().lower())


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

    Regole, per campo e per presenza:

    * **manuale > file (piatto > annidato) > preset > default** (SPEC 3.7.5.1 §2.1–§2.4);
    * ``0``, ``false`` e ``""`` sono valori;
    * un conflitto piatto/annidato **non si risolve in silenzio**: si registra in
      ``origine.conflitti`` e vince il piatto, come dice la specifica;
    * l'ingresso **non viene mai modificato**, nemmeno nelle parti annidate (V04).
    """
    grezzo = _piatto_semplice(elemento or {})
    manuale_pulito = _piatto_semplice(manuale or {})
    preset_pulito = _piatto_semplice(preset or {})

    # ---- contenuto e tempi: il file usa testo/inizio/fine, il contratto contenuto/timing
    conflitti: list[dict[str, Any]] = []

    def _campo_da(
        percorso_piatto: str, percorso_nested: str, *, piatto_vince: bool = True
    ) -> tuple[str, Any]:
        """Valore effettivo del campo + fonte, con il conflitto dichiarato."""
        fonti = (
            ("manuale", manuale_pulito),
            ("json", grezzo),
            ("preset", preset_pulito),
        )
        for fonte, sorgente in fonti:
            ok_p, val_p = _leggi(sorgente, percorso_piatto)
            ok_n, val_n = _leggi(sorgente, percorso_nested)
            if ok_p and ok_n and val_p != val_n:
                conflitti.append(
                    {
                        "campo": percorso_piatto,
                        "valore_piatto": val_p,
                        "valore_annidato": val_n,
                        "vince": "piatto" if piatto_vince else "annidato",
                        "motivo": "SPEC_JSON_3.7.5.1 §2.1: vince il campo piatto",
                    }
                )
            if ok_p:
                return fonte, _copia(val_p)
            if ok_n:
                return fonte, _copia(val_n)
        return "default", None

    # contenuto: `testo`/`text` (file) sono la forma piatta di `contenuto`
    contenuto_fonte, contenuto = "default", ""
    for sorgente_nome, sorgente in (
        ("manuale", manuale_pulito),
        ("json", grezzo),
        ("preset", preset_pulito),
    ):
        candidati = [sorgente.get(c) for c in ("testo", "text", "contenuto") if presente(sorgente, c)]
        if candidati:
            if len({str(c) for c in candidati}) > 1:
                conflitti.append(
                    {
                        "campo": "contenuto",
                        "valore_piatto": candidati[0],
                        "valore_annidato": candidati[-1],
                        "vince": "piatto",
                        "motivo": "SPEC_JSON_3.7.5.1 §2.1: vince la forma piatta (testo)",
                    }
                )
            contenuto_fonte, contenuto = sorgente_nome, str(candidati[0])
            break

    # inizio/fine: piatti nel file, annidati in `timing`
    inizio_fonte, inizio_val = _campo_da("inizio", "timing.in")
    fine_fonte, fine_val = _campo_da("fine", "timing.out")
    if durata_scena is not None:
        if fine_val is None:
            fine_val, fine_fonte = round(float(durata_scena), 4), "durata_scena"
        elif float(fine_val) > float(durata_scena):
            fine_val, fine_fonte = round(float(durata_scena), 4), "durata_scena"
    inizio = _numero(inizio_val, 0.0)
    fine = _numero(fine_val, 0.0 if durata_scena is None else float(durata_scena))
    if fine <= inizio:
        fine = round(inizio + 1.0, 4)
        fine_fonte = fine_fonte or "default"

    # ---- stile: fusione per campo, con i sinonimi dello stesso campo
    annidato, piatto, extra = _stile_da(grezzo)
    annidato_m, piatto_m, extra_m = _stile_da(manuale_pulito)
    annidato_p, piatto_p, extra_p = _stile_da(preset_pulito)
    scelte, conflitti_stile = _fonti_stile(
        manuale={**annidato_m, **piatto_m},
        piatto=piatto,
        annidato=annidato,
        preset={**annidato_p, **piatto_p},
    )
    conflitti.extend(_conflitti_sinonimi(grezzo))
    conflitti.extend(conflitti_stile)
    stile: dict[str, Any] = {}
    provenienza: dict[str, str] = {}
    for campo, (fonte, valore) in scelte.items():
        stile[campo] = valore
        provenienza[f"stile.{campo}"] = fonte
    for nome, valore in {**extra_p, **extra, **extra_m}.items():
        stile[nome] = valore
        provenienza[f"stile.{nome}"] = "json"
    if "font" in stile:
        traduzione = _font_motore(stile["font"])
        if traduzione:
            stile["font_motore"] = traduzione

    # ---- geometria: manuale > piatti > blocco geometria > dentro stile > default
    geometria: dict[str, Any] = _copia(DEFAULT["geometria"])
    geometria_fonti: dict[str, str] = {k: "default" for k in DEFAULT["geometria"]}
    for strato, fonte in (
        (_geometria_da(preset_pulito), "preset"),
        (_geometria_da(grezzo), "json"),
        (_geometria_da(manuale_pulito), "manuale"),
    ):
        for chiave, valore in strato.items():
            geometria[chiave] = valore
            geometria_fonti[chiave] = fonte
    for chiave, fonte in geometria_fonti.items():
        provenienza[f"geometria.{chiave}"] = fonte

    # ---- ruoli, stato, motore
    ruolo_fonte, ruolo = _campo_da("ruolo", "ruolo")
    if ruolo is None:
        ruolo, ruolo_fonte = ruolo_default or DEFAULT["ruolo"], "default"
    attivo = grezzo.get("attivo", DEFAULT["attivo"])
    motore = grezzo.get("engine", DEFAULT["engine"])

    risultato: dict[str, Any] = {
        "protocollo": PROTOCOLLO,
        "versione_schema": VERSIONE_SCHEMA,
        "id": _normalizza_id(grezzo, scena=scena, scene_uid=scene_uid, usati=usati),
        "scena": int(scena) if scena is not None else _scena_da(grezzo),
        "ruolo": _ruolo(ruolo),
        "contenuto": contenuto,
        "attivo": bool(attivo),
        "stile": stile,
        "geometria": geometria,
        "timing": {
            "in": round(inizio, 4),
            "out": round(fine, 4),
            "riferimento": _riferimento(grezzo, default="scena"),
        },
        "motion": _motion_da(grezzo, preset_pulito, manuale_pulito),
        "engine": _engine(motore),
        "template": _copia(grezzo.get("template")),
        "provenienza": provenienza,
        "origine": {
            **(grezzo.get("origine") if isinstance(grezzo.get("origine"), Mapping) else {}),
            "conflitti": conflitti,
        },
    }
    provenienza.update(
        {
            "contenuto": contenuto_fonte,
            "ruolo": ruolo_fonte,
            "timing.in": inizio_fonte or "default",
            "timing.out": fine_fonte or "default",
            "scena": "parametro" if scena is not None else "json",
            "attivo": "json" if "attivo" in grezzo else "default",
            "engine": "json" if "engine" in grezzo else "default",
        }
    )
    # campi di servizio della baseline: si conservano, non si reinterpretano
    for campo in ("stile_origine", "stato"):
        if campo in grezzo:
            risultato[campo] = _copia(grezzo[campo])
    # la chiave esiste **sempre**: un consumatore non deve distinguere «nessun conflitto»
    # da «campo assente» (V03). La stessa lista sta in `origine.conflitti`.
    risultato["conflitti"] = conflitti
    return risultato


def _numero(valore: Any, default: float) -> float:
    try:
        if valore is None:
            return float(default)
        return float(valore)
    except (TypeError, ValueError):
        return float(default)


def _riferimento(dati: Mapping[str, Any], *, default: str = "scena") -> str:
    timing = dati.get("timing")
    dichiarato = timing.get("riferimento") if isinstance(timing, Mapping) else None
    valore = str(dichiarato or dati.get("riferimento") or default).strip().lower()
    return valore if valore in ("scena", "assoluto") else default


def _motion_da(
    grezzo: Mapping[str, Any],
    preset: Mapping[str, Any],
    manuale: Mapping[str, Any],
) -> dict[str, Any]:
    """Motion: default, poi preset, poi file, poi manuale — campo per campo."""
    risultato = _copia(DEFAULT["motion"])
    for strato in (preset, grezzo, manuale):
        blocco = strato.get("motion")
        if isinstance(blocco, Mapping):
            for chiave, valore in blocco.items():
                if chiave in risultato and valore is not None:
                    risultato[chiave] = _copia(valore)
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
    I campi che il contratto riconosce (anche come sinonimi: ``dimensione_px``,
    ``famiglia``, ``colore_hex``, …) **non** vengono mai elencati fra gli ignorati.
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

    supportati = _campi_supportati()
    conflitti: list[dict[str, Any]] = []
    ignorate: list[dict[str, Any]] = []
    forme: set[str] = set()
    elementi: list[dict[str, Any]] = []
    usati: set[str] = set()

    for indice, grezzo in enumerate(grezzi):
        forme.add(_forma(grezzo))
        for chiave in grezzo:
            if str(chiave).lower() not in supportati and chiave not in supportati:
                ignorate.append({"indice": indice, "id": grezzo.get("id"), "chiave": chiave})
        normalizzato = normalizza(
            grezzo,
            scena=scena if scena is not None else _scena_da(grezzo),
            durata_scena=durata_scena,
            manuale=manuale,
            usati=usati,
        )
        for conflitto in normalizzato.get("conflitti") or []:
            conflitti.append({"indice": indice, "id": normalizzato["id"], **conflitto})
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
    """La forma che ``testi.normalizza_elemento`` sa rileggere, senza perdere nulla.

    Lo stile esce con i nomi canonici del contratto, che la specifica dichiara
    intercambiabili con quelli del file (§2.1); l'ingresso non viene condiviso.
    """
    timing = elemento.get("timing") or {}
    legacy = {
        "id": elemento.get("id"),
        "ruolo": elemento.get("ruolo"),
        "testo": elemento.get("contenuto", ""),
        "inizio": timing.get("in", 0.0),
        "fine": timing.get("out", 0.0),
        "attivo": bool(elemento.get("attivo", True)),
        "stile": _piatto_semplice(elemento.get("stile") or {}),
        "stile_origine": elemento.get("stile_origine") or "utente",
        "contenuto": elemento.get("contenuto", ""),
        "engine": elemento.get("engine"),
        "geometria": _piatto_semplice(elemento.get("geometria") or {}),
        "motion": _piatto_semplice(elemento.get("motion") or {}),
        "riferimento": timing.get("riferimento"),
        "provenienza": dict(elemento.get("provenienza") or {}),
    }
    if elemento.get("origine") is not None:
        legacy["origine"] = _piatto_semplice(elemento["origine"])
    if elemento.get("template") is not None:
        legacy["template"] = _piatto_semplice(elemento["template"])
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


def _impronta_elemento(elemento: Mapping[str, Any]) -> str:
    """Impronta del contenuto disegnato: due copie identiche hanno la stessa impronta."""
    from kora_studio.core.impronte import impronta

    return impronta(
        {
            "contenuto": elemento.get("contenuto"),
            "ruolo": elemento.get("ruolo"),
            "timing": elemento.get("timing"),
            "stile": elemento.get("stile"),
            "geometria": elemento.get("geometria"),
            "engine": elemento.get("engine"),
        }
    )


def verifica_unico_disegnatore(
    elementi: Iterable[Mapping[str, Any]],
    *,
    disponibili: Sequence[str] = ("nativo",),
) -> dict[str, Any]:
    """Un ID attivo = un solo strato disegnato (V05).

    Tre casi, tutti dichiarati:

    * due elementi con lo **stesso ID e contenuto identico** → una sola copia disegnata
      (``deduplicati``): non si perde nulla, non si disegna due volte;
    * due elementi con lo **stesso ID e contenuto diverso** → errore (``doppioni``):
      è un duplicato accidentale, non si cancella niente e non si sceglie in silenzio;
    * un elemento **disattivato** non produce alcuno strato.
    """
    elenco = [dict(e) for e in elementi]
    per_id: dict[str, list[Mapping[str, Any]]] = {}
    for elemento in elenco:
        per_id.setdefault(str(elemento.get("id") or ""), []).append(elemento)

    disegnatori: list[dict[str, Any]] = []
    doppioni: list[str] = []
    deduplicati: list[str] = []
    disattivati: list[str] = []
    for ident, gruppo in per_id.items():
        attivi = [e for e in gruppo if bool(e.get("attivo", True))]
        if not attivi:
            disattivati.append(ident)
            continue
        if len(attivi) > 1:
            if len({_impronta_elemento(e) for e in attivi}) == 1:
                deduplicati.append(ident)
            else:
                doppioni.append(ident)
        disegnatori.append(
            {
                "id": ident,
                "copie": len(attivi),
                "layer": 1,
                **engine_effettivo(attivi[0], disponibili=disponibili),
            }
        )
    return {
        "ok": not doppioni,
        "elementi": len(elenco),
        "strati": len(disegnatori),
        "disegnatori": disegnatori,
        "doppioni": doppioni,
        "deduplicati": deduplicati,
        "disattivati": disattivati,
        "fallback": [v for v in disegnatori if v.get("fallback")],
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
            "contenuto": "stringa (può essere vuota: l'elemento resta dichiarato); nel file: testo/text",
            "attivo": "booleano",
            "stile": {
                "campi": sorted(CAMPI_STILE),
                "sinonimi": {k: list(v) for k, v in CAMPI_STILE.items()},
                "font_motore": "traduzione dichiarata del font (SPEC §2.3)",
            },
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
        "precedenza": list(PRECEDENZA),
        "piatto_su_annidato": True,
        "conflitti_dichiarati_in": "origine.conflitti",
        "alias_piatti": {**dict(ALIAS_PIATTI), "text": "contenuto", "style": "stile"},
        "traduzione_font": dict(TRADUZIONE_FONT),
        "un_solo_disegnatore": True,
    }


