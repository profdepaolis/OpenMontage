"""F0.3 — Timeline canonica: una sola base temporale per tutto il Reel.

Perché esiste
-------------
Nella baseline la durata di una scena vive in più punti (``duration_sec`` dello storyboard,
``trim_in/trim_out`` della clip, ``fine`` dei testi, posizione della firma) e nessuno li
riconcilia. Da qui i casi in cui un testo «sfonda» la scena, la firma viene tagliata dal
fade finale o il numero di frame dichiarato non torna.

Questa timeline è **canonica**: si costruisce una volta, in sola lettura, e diventa la
referenza per anteprima, render, mix ed export. Non è la timeline grafica (quella arriva
con il Modulo C): qui ci sono i numeri che la GUI disegnerà.

Regole
------
* **25 fps** e frame interi: ``frame = round(secondi × fps)``; le scene si posizionano su
  secondi **cumulati**, così un decimale non fa scivolare tutto il Reel.
* **Identificativi stabili**: se il progetto ha ``scene_uid`` si usa quello, altrimenti un
  identificativo derivato deterministicamente (``scena_03``); mai un numero casuale.
* **Nessuna modifica al progetto**: gli input non vengono toccati; se un dato manca si
  dichiara un avviso, non si inventa una durata.
* **Le transizioni sono registrate e non applicate** (Q4): compaiono nella traccia con lo
  stato ``registrata_non_applicata`` e non consumano durata.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping, Optional

PROTOCOLLO = "kora-timeline/1"
FPS_CANONICO = 25

#: Le posizioni che ``firma.posizione_secondi`` sa interpretare.
POSIZIONI_FIRMA = ("intro", "outro", "fine", "secondi")


def frame_da_secondi(secondi: float, fps: int = FPS_CANONICO) -> int:
    """Conversione deterministica: arrotondamento all'intero più vicino (mezzi in su)."""
    valore = float(secondi or 0.0) * int(fps or FPS_CANONICO)
    # +1e-9 evita che 0.4999999*25 diventi 12 invece di 12.5→13 per errore binario
    return int(valore + 0.5 + 1e-9) if valore >= 0 else -int(-valore + 0.5 + 1e-9)


def secondi_da_frame(frame: int, fps: int = FPS_CANONICO) -> float:
    return round(int(frame) / float(fps or FPS_CANONICO), 6)


def _numero(valore: Any, default: float = 0.0) -> float:
    try:
        return float(valore)
    except (TypeError, ValueError):
        return float(default)


def _uid_scena(scena: Mapping[str, Any], numero: int) -> str:
    return str(scena.get("scene_uid") or scena.get("uid") or f"scena_{numero:02d}")


def _testi_scena(
    scena: Mapping[str, Any],
    *,
    numero: int,
    durata_sec: float,
) -> list[dict[str, Any]]:
    """Gli elementi testuali della scena, da F0.4 se presenti, dai campi legacy altrimenti."""
    grezzi: list[Mapping[str, Any]] = []
    for elemento in scena.get("elementi") or []:
        if isinstance(elemento, Mapping):
            grezzi.append(elemento)
    if not grezzi:
        for indice, testo in enumerate(scena.get("screen_texts") or []):
            if isinstance(testo, Mapping):
                grezzi.append({"indice": indice, **dict(testo)})

    testi: list[dict[str, Any]] = []
    for indice, elemento in enumerate(grezzi):
        timing = elemento.get("timing") if isinstance(elemento.get("timing"), dict) else {}
        riferimento = str(timing.get("riferimento") or elemento.get("riferimento") or "scena")
        inizio = _numero(
            timing.get("in", elemento.get("inizio")),
            0.0,
        )
        fine = _numero(timing.get("out", elemento.get("fine")), durata_sec)
        identificativo = str(
            elemento.get("id") or f"txt_{numero:02d}_{indice:02d}"
        )
        testi.append(
            {
                "id": identificativo,
                "ruolo": elemento.get("ruolo"),
                "contenuto": elemento.get("contenuto")
                if elemento.get("contenuto") is not None
                else elemento.get("testo"),
                "riferimento": riferimento,
                "inizio_sec": round(inizio, 4),
                "fine_sec": round(fine, 4),
                "attivo": bool(elemento.get("attivo", True)),
                "engine": elemento.get("engine") or "nativo",
            }
        )
    return testi


def costruisci(
    project: Mapping[str, Any],
    *,
    fps: Optional[int] = None,
    firma: Optional[Mapping[str, Any]] = None,
    tracce: Optional[Mapping[str, Any]] = None,
) -> dict[str, Any]:
    """Costruisce la timeline canonica di un progetto. Sola lettura, nessun effetto.

    ``firma`` è l'uscita di :func:`kora_studio.core.firma_resolver.risolvi` (o una struttura
    equivalente con ``montabile``, ``durata_sec``, ``posizione``): la posizione viene
    calcolata con ``firma.posizione_secondi`` della baseline, così esiste **una** regola.

    ``tracce`` porta le tracce dichiarate dal progetto (``voiceover``, ``musica``,
    ``ambienti``). Una traccia **assente** (chiave non presente o ``None``) è diversa da una
    traccia **dichiarata e vuota**: la timeline lo registra in ``tracce.dichiarate`` invece
    di confondere le due cose (V08).
    """
    fps_usato = int(fps or project.get("fps") or FPS_CANONICO)
    avvisi: list[str] = []
    scene_in: list[Mapping[str, Any]] = [
        s for s in (project.get("storyboard") or []) if isinstance(s, Mapping)
    ]
    if not scene_in:
        avvisi.append("storyboard vuoto: timeline senza scene")

    scene: list[dict[str, Any]] = []
    tracce_video: list[dict[str, Any]] = []
    tracce_testi: list[dict[str, Any]] = []
    transizioni: list[dict[str, Any]] = []
    secondi_cumulati = 0.0
    numeri_visti: set[int] = set()

    for posizione, scena in enumerate(scene_in):
        numero = int(scena.get("scene_number") or scena.get("numero") or posizione + 1)
        if numero in numeri_visti:
            avvisi.append(f"numero di scena duplicato: {numero}")
        numeri_visti.add(numero)
        durata = _numero(scena.get("duration_sec") or scena.get("durata_sec"), 0.0)
        if durata <= 0:
            avvisi.append(f"scena {numero}: durata non dichiarata o nulla")

        inizio_frame = frame_da_secondi(secondi_cumulati, fps_usato)
        fine_frame = frame_da_secondi(secondi_cumulati + durata, fps_usato)
        secondi_cumulati += durata

        uid = _uid_scena(scena, numero)
        testi = _testi_scena(scena, numero=numero, durata_sec=durata)
        voce = {
            "numero": numero,
            "uid": uid,
            "inizio_frame": inizio_frame,
            "fine_frame": fine_frame,
            "durata_frame": fine_frame - inizio_frame,
            "inizio_sec": secondi_da_frame(inizio_frame, fps_usato),
            "fine_sec": secondi_da_frame(fine_frame, fps_usato),
            "durata_sec": round(durata, 6),
            "outro": bool(scena.get("is_outro")),
            "clip": {
                "asset": scena.get("selected_asset_id") or scena.get("asset"),
                "asset_mode": scena.get("asset_mode"),
                "trim_in_sec": scena.get("trim_in_sec"),
                "trim_out_sec": scena.get("trim_out_sec"),
                "movimento": scena.get("camera_motion"),
            },
            "testi": [t["id"] for t in testi],
        }
        scene.append(voce)
        tracce_video.append(
            {
                "tipo": "video",
                "scena": numero,
                "uid": uid,
                "inizio_frame": inizio_frame,
                "fine_frame": fine_frame,
                **voce["clip"],
            }
        )
        for testo in testi:
            if testo["riferimento"] == "assoluto":
                inizio_t = frame_da_secondi(testo["inizio_sec"], fps_usato)
                fine_t = frame_da_secondi(testo["fine_sec"], fps_usato)
            else:
                inizio_t = inizio_frame + frame_da_secondi(testo["inizio_sec"], fps_usato)
                fine_t = inizio_frame + frame_da_secondi(testo["fine_sec"], fps_usato)
            tracce_testi.append(
                {
                    "tipo": "testo",
                    "id": testo["id"],
                    "scena": numero,
                    "uid_scena": uid,
                    "ruolo": testo["ruolo"],
                    "riferimento": testo["riferimento"],
                    "engine": testo["engine"],
                    "inizio_frame": inizio_t,
                    "fine_frame": fine_t,
                    "dentro_la_scena": inizio_frame <= inizio_t and fine_t <= fine_frame,
                }
            )
        transizione = scena.get("transition")
        if transizione and str(transizione).lower() not in ("cut", "nessuna", "none", ""):
            transizioni.append(
                {
                    "tipo": str(transizione),
                    "scena": numero,
                    "durata_sec": _numero(scena.get("transition_duration_sec"), 0.0),
                    # Q4: registrata, non applicata. Non consuma durata.
                    "stato": "registrata_non_applicata",
                    "consuma_durata": False,
                }
            )

    totale_frame = frame_da_secondi(secondi_cumulati, fps_usato)
    totale_sec = secondi_da_frame(totale_frame, fps_usato)

    # ---- firma sonora: una sola regola di posizionamento, quella della baseline
    traccia_firma, avvisi_firma = _traccia_firma(
        firma,
        scene=scene,
        totale_sec=totale_sec,
        fps=fps_usato,
    )
    avvisi.extend(avvisi_firma)

    voci_audio, dichiarate, avvisi_tracce = _tracce_audio(
        tracce, totale_sec=totale_sec, fps=fps_usato
    )
    avvisi.extend(avvisi_tracce)

    timeline = {
        "protocollo": PROTOCOLLO,
        "fps": fps_usato,
        "totale_frame": totale_frame,
        "durata_sec": totale_sec,
        "scene": scene,
        "tracce": {
            "video": tracce_video,
            "testi": tracce_testi,
            "transizioni": transizioni,
            "audio": {"firma": traccia_firma, **voci_audio},
            "dichiarate": dichiarate,
            "conteggi": {
                nome: len(voci_audio.get(nome) or [])
                for nome in ("voiceover", "musica", "ambienti")
            },
        },
        "avvisi": avvisi,
        "limiti": [
            "timeline grafica non implementata in Fase 0 (arriva con il Modulo C)",
            "le transizioni sono registrate e non applicate (Q4): non consumano durata",
        ],
    }
    timeline["impronta"] = impronta_timeline(timeline)
    return timeline


def _tracce_audio(
    tracce: Optional[Mapping[str, Any]],
    *,
    totale_sec: float,
    fps: int,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, bool], list[str]]:
    """Normalizza voiceover, musica e ambienti **senza inventare** nulla.

    Ogni voce dichiarata porta i suoi tempi in secondi e in frame, e se esce dal Reel lo
    si dice. Una traccia che il progetto non dichiara resta vuota **e** non dichiarata.
    """
    avvisi: list[str] = []
    risultato: dict[str, list[dict[str, Any]]] = {}
    dichiarate: dict[str, bool] = {}
    for nome in ("voiceover", "musica", "ambienti"):
        elenco: Optional[list[Mapping[str, Any]]] = None
        if isinstance(tracce, Mapping):
            valore = tracce.get(nome)
            if isinstance(valore, Mapping):
                elenco = [valore]  # una sola traccia dichiarata come blocco
            elif valore is not None:
                elenco = [v for v in valore if isinstance(v, Mapping)]
        dichiarate[nome] = elenco is not None
        voci: list[dict[str, Any]] = []
        for indice, voce in enumerate(elenco or []):
            identificativo = str(
                voce.get("id") or voce.get("asset") or f"{nome}_{indice:02d}"
            )
            inizio = _numero(voce.get("inizio_sec"), 0.0)
            fine_dichiarata = voce.get("fine_sec")
            if fine_dichiarata is None and voce.get("durata_sec") is not None:
                # «inizio + durata» è la stessa informazione di «inizio + fine»
                fine_dichiarata = inizio + _numero(voce.get("durata_sec"), 0.0)
            fine = _numero(fine_dichiarata, inizio)
            if fine <= inizio:
                fine = inizio
                avvisi.append(f"traccia {nome}: «{identificativo}» senza durata dichiarata")
            if fine > totale_sec + 1e-6:
                avvisi.append(
                    f"traccia {nome}: «{identificativo}» esce dal Reel "
                    f"({round(fine, 3)} s su {round(totale_sec, 3)} s)"
                )
            voci.append(
                {
                    "tipo": nome,
                    "id": identificativo,
                    "asset": voce.get("asset") or voce.get("file"),
                    "sha256": voce.get("sha256"),
                    "inizio_sec": round(inizio, 4),
                    "fine_sec": round(fine, 4),
                    "inizio_frame": frame_da_secondi(inizio, fps),
                    "fine_frame": frame_da_secondi(fine, fps),
                    "volume": voce.get("volume"),
                    "ducking_musica": voce.get("ducking_musica"),
                    "dentro_il_reel": fine <= totale_sec + 1e-6,
                }
            )
        risultato[nome] = voci
    return risultato, dichiarate, avvisi


def _traccia_firma(
    firma: Optional[Mapping[str, Any]],
    *,
    scene: list[Mapping[str, Any]],
    totale_sec: float,
    fps: int,
) -> tuple[dict[str, Any], list[str]]:
    """Posiziona la firma con ``firma.posizione_secondi`` e dichiara i conflitti.

    I parametri arrivano dal resolver (``posizione``, ``punto_sec``, ``ingresso_sec``,
    volumi, dissolvenze): la timeline **non** li ricalcola e non ne inventa altri (V08).
    """
    avvisi: list[str] = []
    if not firma:
        return {"montata": False, "motivo": "nessuna decisione sulla firma"}, avvisi
    if not firma.get("montabile"):
        blocco = firma.get("blocco") or {}
        return {
            "montata": False,
            "motivo": blocco.get("messaggio") or firma.get("motivo") or "firma non montabile",
            "bloccata": bool(firma.get("bloccato")),
            "codice": blocco.get("codice"),
        }, avvisi

    durata = _numero(firma.get("durata_sec"), 0.0)
    if durata <= 0:
        avvisi.append("firma montabile ma senza durata dichiarata: non posizionabile")
        return {"montata": False, "motivo": "durata della firma non dichiarata"}, avvisi

    inizio_outro = next((float(s["inizio_sec"]) for s in scene if s.get("outro")), None)
    posizione = str(firma.get("posizione") or "outro").strip().lower()
    if posizione not in POSIZIONI_FIRMA:
        avvisi.append(f"posizione della firma «{posizione}» non riconosciuta: resta {posizione!r}")
    punto_sec = firma.get("punto_sec")
    if punto_sec is None:
        punto_sec = firma.get("secondo")
    ingresso_sec = _numero(firma.get("ingresso_sec"), 0.0)

    decisione_like = {
        "config": {
            "posizione": posizione,
            "punto_sec": punto_sec,
            "ingresso_secondi": ingresso_sec,
        },
        "firma": {"durata_sec": durata},
    }
    try:
        from kora_studio.agents import firma as modulo_firma

        inizio_sec = modulo_firma.posizione_secondi(
            decisione_like,
            durata_totale=totale_sec,
            inizio_outro=inizio_outro,
            durata_firma=durata,
        )
    except Exception:  # pragma: no cover - la timeline non deve dipendere da un import fragile
        inizio_sec = max(0.0, totale_sec - durata - 0.15)

    fine_sec = round(inizio_sec + durata, 4)
    conflitto = fine_sec > totale_sec + 1e-6
    if conflitto:
        avvisi.append(
            "la firma supera la fine del Reel: serve una scelta esplicita "
            "(accorciare il fade, spostare, accettare il taglio) — nessun taglio automatico"
        )
    return (
        {
            "montata": True,
            "firma_id": firma.get("firma_id"),
            "versione": firma.get("versione"),
            "sha256": firma.get("sha256_atteso") or firma.get("sha256_effettivo"),
            "file": firma.get("file"),
            # parametri canonici: gli stessi che il resolver ha deciso, non ricalcolati
            "posizione": posizione,
            "punto_sec": punto_sec,
            "ingresso_sec": ingresso_sec,
            "volume": firma.get("volume"),
            "ducking_musica": firma.get("ducking_musica"),
            "livello_ducking": firma.get("livello_ducking"),
            "fade_in_sec": firma.get("fade_in_sec"),
            "fade_out_sec": firma.get("fade_out_sec"),
            "dissolvenza_finale_sec": firma.get("dissolvenza_finale_sec"),
            "inizio_sec": round(inizio_sec, 4),
            "fine_sec": fine_sec,
            "durata_sec": round(durata, 4),
            "inizio_frame": frame_da_secondi(inizio_sec, fps),
            "fine_frame": frame_da_secondi(fine_sec, fps),
            "conflitto_durata": conflitto,
        },
        avvisi,
    )


def valida(timeline: Mapping[str, Any]) -> dict[str, Any]:
    """Controlli di coerenza: contiguità, frame, testi, firma."""
    errori: list[str] = []
    avvisi: list[str] = list(timeline.get("avvisi") or [])
    fps = int(timeline.get("fps") or FPS_CANONICO)
    if fps <= 0:
        errori.append("fps non valido")

    scena_precedente: Optional[Mapping[str, Any]] = None
    for scena in timeline.get("scene") or []:
        if not isinstance(scena, Mapping):
            continue
        if scena.get("fine_frame", 0) <= scena.get("inizio_frame", 0):
            errori.append(f"scena {scena.get('numero')}: durata in frame non positiva")
        if scena_precedente is not None and scena["inizio_frame"] != scena_precedente["fine_frame"]:
            errori.append(
                f"scena {scena.get('numero')}: non contigua alla precedente "
                f"({scena['inizio_frame']} != {scena_precedente['fine_frame']})"
            )
        scena_precedente = scena

    for testo in (timeline.get("tracce") or {}).get("testi") or []:
        if testo.get("fine_frame", 0) <= testo.get("inizio_frame", 0):
            errori.append(f"testo {testo.get('id')}: intervallo non positivo")
        if not testo.get("dentro_la_scena", True):
            avvisi.append(f"testo {testo.get('id')}: esce dalla scena {testo.get('scena')}")

    firma = ((timeline.get("tracce") or {}).get("audio") or {}).get("firma") or {}
    if firma.get("montata") and firma.get("conflitto_durata"):
        avvisi.append("firma oltre la fine del Reel: conflitto dichiarato, non risolto d'ufficio")
    if firma.get("inizio_frame", 0) < 0:
        errori.append("firma: inizio negativo")
    if firma.get("montata") and firma.get("posizione") not in POSIZIONI_FIRMA:
        errori.append(f"firma: posizione non ammessa ({firma.get('posizione')!r})")

    # tracce dichiarate: tempi coerenti e dentro il Reel (V08)
    for nome in ("voiceover", "musica", "ambienti"):
        for voce in ((timeline.get("tracce") or {}).get("audio") or {}).get(nome) or []:
            if voce.get("fine_frame", 0) < voce.get("inizio_frame", 0):
                errori.append(f"traccia {nome}: «{voce.get('id')}» con fine precedente all'inizio")
            if not voce.get("dentro_il_reel", True):
                avvisi.append(f"traccia {nome}: «{voce.get('id')}» esce dal Reel")

    totale = int(timeline.get("totale_frame") or 0)
    ultimo = (timeline.get("scene") or [{}])[-1].get("fine_frame") if timeline.get("scene") else 0
    if ultimo != totale:
        errori.append(f"totale frame ({totale}) diverso dalla fine dell'ultima scena ({ultimo})")

    return {"ok": not errori, "errori": errori, "avvisi": avvisi, "fps": fps, "totale_frame": totale}


def confronta(prima: Mapping[str, Any], dopo: Mapping[str, Any]) -> dict[str, Any]:
    """Due timeline sono la stessa timeline? (identificativi e tempi stabili)"""
    differenze: list[str] = []
    for campo in ("fps", "totale_frame", "durata_sec"):
        if prima.get(campo) != dopo.get(campo):
            differenze.append(f"{campo}: {prima.get(campo)} → {dopo.get(campo)}")
    scene_a = [s.get("uid") for s in prima.get("scene") or []]
    scene_b = [s.get("uid") for s in dopo.get("scene") or []]
    if scene_a != scene_b:
        differenze.append("identificativi delle scene diversi")
    testi_a = [t.get("id") for t in (prima.get("tracce") or {}).get("testi") or []]
    testi_b = [t.get("id") for t in (dopo.get("tracce") or {}).get("testi") or []]
    if testi_a != testi_b:
        differenze.append("identificativi dei testi diversi")
    return {
        "identiche": not differenze,
        "differenze": differenze,
        "impronta_uguale": prima.get("impronta") == dopo.get("impronta"),
    }


def impronta_timeline(timeline: Mapping[str, Any]) -> str:
    """Impronta dei soli dati temporali (senza l'impronta stessa né i limiti)."""
    from kora_studio.core.impronte import impronta

    dati = {
        "fps": timeline.get("fps"),
        "totale_frame": timeline.get("totale_frame"),
        "scene": [
            {
                "numero": s.get("numero"),
                "uid": s.get("uid"),
                "inizio_frame": s.get("inizio_frame"),
                "fine_frame": s.get("fine_frame"),
                "clip": s.get("clip"),
            }
            for s in timeline.get("scene") or []
        ],
        "testi": [
            {
                "id": t.get("id"),
                "inizio_frame": t.get("inizio_frame"),
                "fine_frame": t.get("fine_frame"),
                "riferimento": t.get("riferimento"),
            }
            for t in (timeline.get("tracce") or {}).get("testi") or []
        ],
        "firma": ((timeline.get("tracce") or {}).get("audio") or {}).get("firma") or {},
        "tracce_audio": {
            nome: [
                {k: v.get(k) for k in ("id", "inizio_frame", "fine_frame", "sha256", "volume")}
                for v in ((timeline.get("tracce") or {}).get("audio") or {}).get(nome) or []
            ]
            for nome in ("voiceover", "musica", "ambienti")
        },
        "transizioni": (timeline.get("tracce") or {}).get("transizioni") or [],
    }
    return impronta(dati)


def scene_da_timeline(timeline: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Payload per il nodo ``video`` di F0.1, ricavato dalla timeline canonica."""
    return [
        {
            "numero": s.get("numero"),
            "uid": s.get("uid"),
            "inizio_frame": s.get("inizio_frame"),
            "fine_frame": s.get("fine_frame"),
            "clip": s.get("clip"),
        }
        for s in timeline.get("scene") or []
    ]


def testi_da_timeline(timeline: Mapping[str, Any]) -> Iterable[dict[str, Any]]:
    """Payload dei testi (tempi assoluti) per il nodo ``testi`` di F0.1."""
    for testo in (timeline.get("tracce") or {}).get("testi") or []:
        yield dict(testo)
