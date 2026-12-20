"""Ponte fra i contratti del ``core`` e i percorsi operativi — 3.7.5.3, Fase 0-ter.

I contratti della Fase 0-bis esistevano ma nessun percorso operativo li usava:
la timeline canonica, le impronte per nodo e gli elementi testuali restavano
moduli «da collaudo». Questo ponte li **esegue davvero** su un progetto reale,
in sola lettura, e restituisce un blocco unico che render, manifest e QC
registrano.

Regole del ponte:

* **sola lettura**: non scrive nel progetto, non rigenera asset, non crea revisioni;
* **nessun ricalcolo parallelo**: la firma arriva già risolta dal chiamante
  (``firma_resolver.risolvi_per_reel``), la timeline e le impronte sono quelle del core;
* **dichiara invece di nascondere**: un contratto che non si può applicare produce
  un avviso con il motivo, non un silenzio.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping, Optional

from kora_studio.core import elemento_testo, firma_resolver, impronte, manifest_export, timeline

PROTOCOLLO = "kora-integrazione-core/1"


# --------------------------------------------------------------------------- #
# adattatori di forma
# --------------------------------------------------------------------------- #


def scena_a_dict(scena: Any) -> dict[str, Any]:
    """Una scena (modello Pydantic o mappa) come dizionario, senza perdere campi."""
    if isinstance(scena, Mapping):
        return dict(scena)
    for metodo in ("model_dump", "dict"):
        funzione = getattr(scena, metodo, None)
        if callable(funzione):
            try:
                dati = funzione()
            except Exception:  # pragma: no cover - modelli esotici
                continue
            if isinstance(dati, Mapping):
                return dict(dati)
    campi = (
        "scene_number",
        "scene_uid",
        "start_sec",
        "end_sec",
        "duration_sec",
        "duration_frames",
        "is_outro",
        "selected_asset_id",
        "asset_mode",
        "camera_motion",
        "transition",
        "screen_texts",
        "caption_style",
        "caption_overrides",
    )
    return {campo: getattr(scena, campo) for campo in campi if hasattr(scena, campo)}


def scene_a_dict(scene: Iterable[Any]) -> list[dict[str, Any]]:
    """La storyboard intera, scena per scena."""
    return [scena_a_dict(s) for s in (scene or [])]


def progetto_per_contratti(
    progetto: Mapping[str, Any], scenes: Optional[Iterable[Any]] = None
) -> dict[str, Any]:
    """Il progetto con la storyboard normalizzata a dizionari (copia, sola lettura)."""
    dati = dict(progetto or {})
    if scenes is not None:
        dati["storyboard"] = scene_a_dict(scenes)
    else:
        dati["storyboard"] = scene_a_dict(dati.get("storyboard") or [])
    return dati


def _testi_grezzi(scene: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    grezzi: list[dict[str, Any]] = []
    for scena in scene:
        numero = int(scena.get("scene_number") or scena.get("numero") or 0)
        uid = scena.get("scene_uid")
        for testo in scena.get("screen_texts") or []:
            if isinstance(testo, Mapping):
                grezzi.append({**dict(testo), "scena": testo.get("scena", numero), "scene_uid": uid})
    return grezzi


def elementi_del_progetto(progetto: Mapping[str, Any], scenes: Optional[Iterable[Any]] = None) -> dict[str, Any]:
    """Gli elementi testuali canonici del progetto, con i doppioni dichiarati.

    Usa :func:`kora_studio.core.elemento_testo.normalizza`: la stessa funzione che
    serve a importare e a disegnare. Un testo che il contratto non sa leggere non
    sparisce in silenzio: entra in ``ignorati`` con il motivo.
    """
    dati = progetto_per_contratti(progetto, scenes)
    grezzi = _testi_grezzi(dati.get("storyboard") or [])
    elementi: list[dict[str, Any]] = []
    ignorati: list[dict[str, Any]] = []
    for grezzo in grezzi:
        try:
            elementi.append(
                elemento_testo.normalizza(
                    grezzo,
                    scena=int(grezzo.get("scena") or 0),
                    scene_uid=grezzo.get("scene_uid"),
                )
            )
        except Exception as errore:  # dichiarato: un testo illeggibile non blocca il render
            ignorati.append({"testo": grezzo.get("testo"), "scena": grezzo.get("scena"),
                             "motivo": f"{type(errore).__name__}: {errore}"})
    ids = [e.get("id") for e in elementi]
    duplicati = sorted({i for i in ids if i is not None and ids.count(i) > 1})
    return {
        "protocollo": elemento_testo.PROTOCOLLO,
        "elementi": elementi,
        "totale": len(elementi),
        "ignorati": ignorati,
        "duplicati": duplicati,
    }


# --------------------------------------------------------------------------- #
# il blocco che i percorsi operativi registrano
# --------------------------------------------------------------------------- #


def stato(
    progetto: Mapping[str, Any],
    *,
    scene: Optional[Iterable[Any]] = None,
    firma: Optional[Mapping[str, Any]] = None,
    tracce: Optional[Mapping[str, Any]] = None,
    piano: Optional[Mapping[str, Any]] = None,
    fps: Optional[int] = None,
) -> dict[str, Any]:
    """Costruisce timeline, elementi e impronte di un progetto (sola lettura).

    ``firma`` è la risoluzione canonica (``firma_resolver.risolvi_per_reel``) oppure
    il blocco del render: da lì vengono asset effettivo, hash e parametri di montaggio,
    così l'impronta dell'audio cambia quando cambia la firma.
    """
    avvisi: list[str] = []
    dati = progetto_per_contratti(progetto, scene)
    esito: dict[str, Any] = {
        "protocollo": PROTOCOLLO,
        "ok": True,
        "avvisi": avvisi,
        "timeline": None,
        "testi": None,
        "impronte": None,
        "coerenza": {},
    }

    testi = elementi_del_progetto(progetto, scene)
    esito["testi"] = {
        "protocollo": testi["protocollo"],
        "totale": testi["totale"],
        "ignorati": testi["ignorati"],
        "duplicati": testi["duplicati"],
    }
    if testi["duplicati"]:
        avvisi.append(
            "identificativi di testo duplicati: " + ", ".join(str(d) for d in testi["duplicati"])
        )

    tl = timeline.costruisci(dati, fps=fps, firma=firma, tracce=tracce)
    esito["timeline"] = tl
    avvisi.extend(list(tl.get("avvisi") or []))
    validazione = timeline.valida(tl)
    esito["coerenza"]["timeline_valida"] = bool(validazione.get("ok"))
    if not validazione.get("ok"):
        avvisi.extend(list(validazione.get("errori") or []))

    nodi_base = impronte.nodi_da_progetto(
        dati, elementi=testi["elementi"], firma=firma
    )
    calcolo = impronte.calcola(nodi_base, extra={"piano": piano} if piano else None)
    esito["impronte"] = {
        "protocollo": calcolo["protocollo"],
        "nodi": {nome: voce["impronta"] for nome, voce in calcolo["nodi"].items()},
        "impronta_progetto": calcolo["impronta_progetto"],
        "grafo": impronte.verifica_grafo(),
    }

    # coerenza dichiarata: la timeline canonica deve raccontare la stessa durata
    # del progetto, e la firma della timeline deve essere quella risolta
    dichiarata = 0.0
    for scena in dati.get("storyboard") or []:
        try:
            dichiarata += float(scena.get("duration_sec") or 0.0)
        except (TypeError, ValueError):
            continue
    differenza = round(abs(float(tl.get("durata_sec") or 0.0) - round(dichiarata, 3)), 3)
    # la timeline quantizza ogni scena al frame: una scena da 4,5 s a 25 fps vale 113
    # frame (4,52 s). La tolleranza è **dichiarata**, non un margine arbitrario.
    fps_usato = float(tl.get("fps") or 25)
    tolleranza = round((len(dati.get("storyboard") or []) + 1) / fps_usato, 3)
    esito["coerenza"]["durata_dichiarata_sec"] = round(dichiarata, 3)
    esito["coerenza"]["durata_timeline_sec"] = float(tl.get("durata_sec") or 0.0)
    esito["coerenza"]["quantizzazione_frame_sec"] = tolleranza
    esito["coerenza"]["durata_coerente"] = differenza <= tolleranza
    if differenza > 0.001:
        avvisi.append(
            f"durata quantizzata al frame: timeline {tl.get('durata_sec')} s, "
            f"dichiarati {round(dichiarata, 3)} s (tolleranza {tolleranza} s)"
        )

    firma_tl = ((tl.get("tracce") or {}).get("audio") or {}).get("firma") or {}
    if firma and bool(firma.get("montabile")) and not firma_tl.get("montata"):
        avvisi.append("la firma risulta montabile ma la timeline non la monta")
    esito["coerenza"]["firma_coerente"] = bool(
        (firma_tl.get("montata") if firma_tl else True)
    )
    esito["firma"] = {
        "firma_id": (firma or {}).get("firma_id"),
        "montabile": bool((firma or {}).get("montabile")),
        "sha256": (firma or {}).get("sha256"),
        "in_timeline": bool(firma_tl.get("montata")),
        "inizio_sec": firma_tl.get("inizio_sec"),
        "fine_sec": firma_tl.get("fine_sec"),
        "bloccata": bool((firma or {}).get("bloccato")),
        "motivo": (firma or {}).get("motivo"),
    }
    if not validazione.get("ok"):
        esito["ok"] = False
    return esito


def manifest_di_export(
    contratto: Mapping[str, Any],
    *,
    export_file: Any,
    revisioni: Mapping[str, Any],
    asset: Iterable[Any] = (),
    misure: Optional[Mapping[str, Any]] = None,
    impronta_render: Optional[str] = None,
    note: Optional[str] = None,
) -> dict[str, Any]:
    """Il manifest canonico di un export, dalle impronte già calcolate."""
    impronte_contratto = contratto.get("impronte") or {}
    return manifest_export.costruisci(
        export_file=export_file,
        revisioni=revisioni,
        impronte={
            **impronte_contratto,
            "impronta_progetto": impronte_contratto.get("impronta_progetto"),
        },
        asset=asset,
        impronta_render=impronta_render,
        misure=misure,
        note=note,
    )


def stato_manifest(
    manifest: Mapping[str, Any], *, firma: Optional[Mapping[str, Any]] = None
) -> dict[str, Any]:
    """``fresco`` / ``obsoleto`` / ``sconosciuto`` per il manifest dato."""
    corrente = None
    if isinstance(firma, Mapping):
        corrente = firma.get("impronta_render")
    return manifest_export.stato(manifest, corrente)


def risoluzione_firma(
    decisione: Optional[Mapping[str, Any]], *, base: Any = None
) -> dict[str, Any]:
    """Scorciatoia: la firma risolta, per chi non vuole importare due moduli."""
    return firma_resolver.risolvi_per_reel(decisione, base=base)
