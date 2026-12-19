"""3.7.5 — il Piano Effettivo di Composizione (PEC).

Una sola funzione risponde alla domanda «che cosa disegna questo progetto, in
questa revisione, adesso?». Anteprima, MP4, esportazioni, varianti, pannello
Tipografia e Mixer leggono questo oggetto; nessun percorso lo aggira.

Contenuto:

* **scene** — per ogni scena gli elementi di testo con lo stile **risolto**
  (valore + provenienza), i tempi, il ruolo, lo stato e l'identità stabile;
* **sottotitoli** — il canale del parlato, separato: attivo o no, stile,
  testo, motore (`hyperframes_captions`);
* **chiusura** — logo originale, payoff, footer, dissolvenza finale;
* **audio** — le decisioni sonore (voce, firma, musica, effetti, clip) con i
  conflitti dichiarati;
* **impronta** — SHA-256 di tutto ciò che finisce nei pixel o nel mix.

Regola delle fonti: il PEC legge lo stato persistente (scene, `preferences`).
Non legge mai il `reel_spec` per decidere: i valori iniziali del JSON sono stati
trasferiti nelle preferenze all'importazione (`materializza_stato_iniziale`).
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Optional

from kora_studio.agents import testi as _testi

from kora_studio.versione import PROTOCOLLO_PEC as PROTOCOLLO
from kora_studio.versione import VERSIONE

#: campi numerici che cambiano quando cambia la risoluzione
_CAMPI_SCALA = ("dimensione", "spaziatura", "x", "y", "y_scostamento", "larghezza_massima_px")


def _sha(dati: Any) -> str:
    return hashlib.sha256(
        json.dumps(dati, ensure_ascii=False, sort_keys=True, default=str, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _scene_del_progetto(project: dict[str, Any], scene: Optional[list[Any]]) -> list[Any]:
    if scene is not None:
        return list(scene)
    from kora_studio.db.models import StoryboardScene

    grezze = project.get("storyboard") or []
    risultato: list[Any] = []
    for scena in grezze:
        if isinstance(scena, StoryboardScene):
            risultato.append(scena)
        elif isinstance(scena, dict):
            try:
                risultato.append(StoryboardScene(**scena))
            except Exception:
                continue
    return risultato


def _fps(project: dict[str, Any]) -> int:
    try:
        return int(project.get("fps") or 25)
    except (TypeError, ValueError):
        return 25


def stile_caption_effettivo(
    project: dict[str, Any], scena: Any, preset: Optional[str] = None
) -> str:
    """Lo stile del canale sottotitoli: scena → progetto → preset. «none» spegne."""
    from kora_studio.agents.caption_designer import engine_style_for

    prefs = project.get("preferences") or {}
    dichiarato = engine_style_for(getattr(scena, "caption_style", None) or prefs.get("caption_style"))
    if dichiarato:
        return dichiarato
    hyper = prefs.get("hyperframes") or {}
    if isinstance(hyper, dict) and hyper.get("caption_style"):
        return str(hyper["caption_style"])
    return str(preset or "serif_ivory")


def _canale_sottotitoli(project: dict[str, Any], scena: Any, preset: Optional[str]) -> dict[str, Any]:
    stile = stile_caption_effettivo(project, scena, preset)
    testo = str(getattr(scena, "subtitle_text", "") or "").strip()
    return {
        "attivo": bool(testo) and stile != "none" and not bool(getattr(scena, "is_outro", False)),
        "stile": stile,
        "testo": testo,
        "motore": "hyperframes_captions",
        "caption_overrides": dict(getattr(scena, "caption_overrides", None) or {}),
        "motivo": (
            "nessun sottotitolo nella scena"
            if not testo
            else ("stile sottotitoli spento" if stile == "none" else "canale attivo")
        ),
    }


# --------------------------------------------------------------------------- #
# stile risolto degli elementi
# --------------------------------------------------------------------------- #
def _elementi_risolti(project: dict[str, Any], scena: Any, impianto: dict[str, Any]) -> list[dict[str, Any]]:
    from kora_studio.agents import typography

    durata = float(getattr(scena, "duration_sec", 0) or 0)
    elementi = _testi.elementi_di(scena)
    risolti: list[dict[str, Any]] = []
    for indice, elemento in enumerate(elementi):
        risolto = typography.risolvi(
            impianto,
            scena=int(getattr(scena, "scene_number", 0) or 0),
            indice=indice,
            testo=elemento,
            ruolo=elemento.get("ruolo"),
            uid=getattr(scena, "scene_uid", None) or None,
            elemento_id=elemento.get("id"),
            # lo stile importato resta sotto progetto e scena; quello scelto
            # dopo (payoff, ritocchi dello Studio) vince su tutto
            elemento_stile=(
                (elemento.get("stile") or None)
                if elemento.get("stile_origine") != "import"
                else None
            ),
        )
        disegnabile = (
            bool(elemento.get("attivo", True))
            and bool(str(elemento.get("testo") or "").strip())
            and elemento.get("ruolo") in _testi.RUOLI_DISEGNABILI
            and risolto["ruolo"] in _testi.RUOLI_DISEGNABILI
        )
        #: 3.7.5.1 — il piano **dichiara** la regola del contrasto: che cosa è
        #: stato deciso e se il motore era autorizzato a cambiare il visual.
        contrasto_stile = risolto["stile"].get("contrasto") or {}
        autorizzazione = str(contrasto_stile.get("autorizzazione") or "ereditata")
        manuale_colore = bool(contrasto_stile.get("colore")) and contrasto_stile.get("automatico") is False
        voce = {
            **elemento,
            "fine": min(float(elemento.get("fine") or durata), durata) if durata else elemento.get("fine"),
            "stile": risolto["stile"],
            "provenienza": risolto["provenienza"],
            # 3.7.5.1 — livello e ambito di ogni campo: «manuale» vs «import»/«preset»
            "livelli": risolto.get("livelli") or {},
            "contrasto": {
                "modalita": "manuale" if manuale_colore else "automatica",
                "autorizzazione": autorizzazione,
                "correzioni_permesse": autorizzazione != "negata",
                "colore_dichiarato": contrasto_stile.get("colore"),
                "rapporto_minimo": contrasto_stile.get("rapporto_minimo"),
                "nota": {
                    "negata": "correzioni automatiche spente: il motore misura il contrasto e lo "
                              "segnala, senza aggiungere velo, gradiente, ombra, contorno, "
                              "riposizionamento o cambiare il colore dichiarato",
                    "esplicita": "correzioni automatiche autorizzate dall'utente",
                    "ereditata": "nessuna scelta registrata (progetto precedente alla 3.7.5.1): "
                                 "restano le correzioni automatiche di sempre",
                }.get(autorizzazione, "nessuna scelta registrata"),
            },
            "chiave_scena": risolto.get("chiave_scena"),
            "disegnabile": disegnabile,
            "disegnato_da": "tipografia" if disegnabile else None,
        }
        risolti.append(voce)
    return risolti


_CAMPI_STILE = (
    "famiglia", "dimensione", "peso", "colore", "colore_hex", "opacita", "posizione",
    "allineamento", "interlinea", "spaziatura", "larghezza_massima", "gestione_righe",
    "animazione_ingresso", "animazione_uscita", "durata_animazione", "contrasto",
    "ombra", "contorno", "gradiente", "sfondo", "x", "y",
)


def _elementi_chiusura(
    chiusura: dict[str, Any], scena: Any, impianto: dict[str, Any]
) -> list[dict[str, Any]]:
    """Payoff e footer come **elementi**, con stile, tempi e dissolvenza propri.

    Non si aggiunge nulla che l'utente non abbia chiesto: se il payoff è vuoto
    non esiste alcun elemento. Lo stile dichiarato (`payoff_stile`) vince sul
    ruolo; i tempi vengono dalla chiusura (ingresso compreso).
    """
    durata = float(getattr(scena, "duration_sec", 0) or 0)
    stile_dichiarato = dict(chiusura.get("payoff_stile") or {})
    stile_nota = dict(chiusura.get("footer_stile") or {})
    definizioni = (
        ("payoff", str(chiusura.get("payoff") or ""), "bottom", 0.8, stile_dichiarato),
        ("nota", str(chiusura.get("footer") or ""), "bottom", 1.2, stile_nota),
    )
    elementi: list[dict[str, Any]] = []
    # gli id già in uso comprendono quelli **derivati** dai campi legacy: altrimenti
    # payoff ed elemento editoriale potrebbero nascere con lo stesso id
    usati = {str(e.get("id")) for e in _testi.elementi_di(scena, deriva=True)}
    usati |= {str(e.get("id")) for e in (getattr(scena, "elementi", None) or []) if isinstance(e, dict)}
    for ruolo, testo, posizione, ingresso_default, stile_scelto in definizioni:
        if not testo.strip():
            continue
        stile = {k: v for k, v in stile_scelto.items() if k in _CAMPI_STILE}
        stile.setdefault("posizione", posizione)
        inizio = float(stile_dichiarato.get(f"inizio_{ruolo}") or ingresso_default)
        fine = float(stile_dichiarato.get(f"fine_{ruolo}") or durata)
        elementi.append(
            _testi.normalizza_elemento(
                {
                    "testo": testo,
                    "ruolo": ruolo,
                    "inizio": min(max(0.0, inizio), max(0.0, durata - 0.2)),
                    "fine": min(max(0.0, fine), durata),
                    "stile": stile,
                    "origine": {"fonte": "chiusura", "campo_originale": "outro_testi"},
                },
                scene_uid=getattr(scena, "scene_uid", None),
                indice=len(usati),
                durata_scena=durata,
                usati=usati,
            )
        )
        usati.add(elementi[-1]["id"])
    return elementi


# --------------------------------------------------------------------------- #
# audio: una sola decisione, letta dal Mixer e dal montaggio
# --------------------------------------------------------------------------- #
def audio_del_progetto(project: dict[str, Any], scene: Optional[list[Any]] = None) -> dict[str, Any]:
    """Le cinque tracce, i loro guadagni e i conflitti dichiarati."""
    from kora_studio.agents import mixer as _mixer
    from kora_studio.agents import preferenze as _preferenze

    prefs = project.get("preferences") or {}
    v = _preferenze.voce(prefs)
    f = _preferenze.firma(prefs)
    mixer_cfg = _mixer.leggi(project)
    tracce = mixer_cfg["tracce"]
    conflitti: list[dict[str, Any]] = list(v.get("conflitti") or [])

    #: silenziamento totale del master — distinto dalla narrazione spenta
    master_muto = bool(prefs.get("senza_audio"))
    if master_muto and f["abilitata"]:
        conflitti.append(
            {
                "chiavi": ["senza_audio", "firma_vocale"],
                "risoluzione": "senza_audio",
                "nota": "silenziamento totale richiesto: la firma resta nel piano a guadagno 0",
            }
        )

    def _traccia(nome: str) -> dict[str, Any]:
        traccia = tracce.get(nome) or {}
        volume = float(traccia.get("volume") or 0.0)
        muto = bool(traccia.get("muto")) or master_muto
        return {
            "id": nome,
            "volume": 0.0 if muto else volume,
            "volume_dichiarato": volume,
            "muto": muto,
            "muto_dichiarato": bool(traccia.get("muto")),
            "fade_in_sec": float(traccia.get("fade_in_sec") or 0.0),
            "fade_out_sec": float(traccia.get("fade_out_sec") or 0.0),
            "ducking": bool(traccia.get("ducking")),
        }

    voce = _traccia("voce")
    if not v["abilitata"]:
        voce.update({"muto": True, "volume": 0.0, "motivo": v.get("motivo")})

    firma = _traccia("firma")
    firma.update(
        {
            "richiesta": f["abilitata"],
            "motivo": f.get("motivo"),
            "config": f.get("config"),
            "indipendente_dalla_voce": True,
            "chiamate_api": 0,
            # 3.7.5.2 — la traccia dichiara la decisione, non solo il volume:
            # stato, provenienza, montabilità e coerenza del brand arrivano al Mixer
            "stato": f.get("stato"),
            "origine": f.get("origine"),
            "montabile": f.get("montabile"),
            "coerenza": f.get("coerenza"),
            "firma_id": (f.get("config") or {}).get("firma_id"),
            "impronta_decisione": f.get("impronta"),
        }
    )
    if not f["abilitata"]:
        firma.update({"muto": True, "volume": 0.0})

    # 3.7.5 — la musica è una decisione persistente: il valore del reel_spec è
    # materializzato in `preferences.musica` all'importazione (o dalla migrazione)
    musica_pref = prefs.get("musica") or {}
    if not isinstance(musica_pref, dict):
        musica_pref = {}
    return {
        "voce": voce,
        "firma": firma,
        "musica": {**_traccia("musica"), "brano": musica_pref.get("brano"), "id": musica_pref.get("id")},
        "effetti": _traccia("effetti"),
        "clip": _traccia("clip"),
        "master_muto": master_muto,
        "narrazione_attiva": bool(v["abilitata"]) and not master_muto,
        "conflitti": conflitti,
        "da": {
            "voce": v.get("da"),
            "firma": f.get("da"),
            "mixer": "preferences.mixer" if (prefs.get("mixer") or {}) else "default",
        },
    }


# --------------------------------------------------------------------------- #
# chiusura: logo, payoff, footer, dissolvenza
# --------------------------------------------------------------------------- #
def chiusura_del_progetto(project: dict[str, Any]) -> dict[str, Any]:
    """Payoff e dissolvenza dal **progetto**, non dal JSON.

    `preferences.outro_testi` è la fonte unica: il `reel_spec` è materializzato
    all'importazione (o dalla migrazione) e non partecipa più. Uno `0` esplicito
    resta zero.
    """
    prefs = project.get("preferences") or {}
    dichiarati = prefs.get("outro_testi")
    dichiarati = dichiarati if isinstance(dichiarati, dict) else {}

    def _numero(chiave: str, default: float) -> float:
        valore = dichiarati.get(chiave)
        if valore is None:
            return float(default)
        try:
            return max(0.0, float(valore))
        except (TypeError, ValueError):
            return float(default)

    stile_payoff = dichiarati.get("payoff_stile") if isinstance(dichiarati.get("payoff_stile"), dict) else {}
    return {
        "logo": "vault:logo",
        "payoff": str(dichiarati.get("payoff") or ""),
        "footer": str(dichiarati.get("footer") or ""),
        "payoff_stile": dict(stile_payoff),
        "dissolvenza_finale_sec": _numero("dissolvenza_finale_sec", 0.5),
        "da": "preferences.outro_testi" if prefs.get("outro_testi") else "assente",
    }


# --------------------------------------------------------------------------- #
# costruzione del piano
# --------------------------------------------------------------------------- #
def costruisci(
    project: Optional[dict[str, Any]],
    *,
    scene: Optional[list[Any]] = None,
    revisione: Optional[int] = None,
    risoluzione: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Il piano effettivo del progetto, in questa revisione."""
    from kora_studio.agents import typography

    project = project or {}
    prefs = project.get("preferences") or {}
    elenco = _scene_del_progetto(project, scene)
    impianto = typography.leggi_impianto(prefs)
    preset = project.get("preset") or prefs.get("preset")
    fps = _fps(project)
    risoluzione = dict(risoluzione or {})
    larghezza = int(risoluzione.get("larghezza") or 1080)
    altezza = int(risoluzione.get("altezza") or 1920)

    chiusura = chiusura_del_progetto(project)
    scene_piano = []
    for scena in elenco:
        # 3.7.5 — payoff e footer sono elementi della scena finale, non testo
        # inciso nel fotogramma: si vedono solo se dichiarati.
        if bool(getattr(scena, "is_outro", False)):
            chiusura_extra = _elementi_chiusura(chiusura, scena, impianto)
            if chiusura_extra:
                copia = scena.model_copy(deep=True)
                # anche gli elementi **derivati** restano: la chiusura si aggiunge
                copia.elementi = _testi.elementi_di(scena, deriva=True) + chiusura_extra
                scena = copia
        elementi = _elementi_risolti(project, scena, impianto)
        canale = _canale_sottotitoli(project, scena, preset)
        scene_piano.append(
            {
                "numero": int(getattr(scena, "scene_number", 0) or 0),
                "uid": getattr(scena, "scene_uid", None),
                "inizio": round(float(getattr(scena, "start_sec", 0) or 0), 3),
                "fine": round(float(getattr(scena, "end_sec", 0) or 0), 3),
                "durata": round(float(getattr(scena, "duration_sec", 0) or 0), 3),
                "is_outro": bool(getattr(scena, "is_outro", False)),
                # 3.7.5.1 — la transizione è **registrata** e dichiarata qui;
                # il montaggio non la applica (nessun cross-fade fra scene)
                "transizione": {
                    "dichiarata": getattr(scena, "transition", None),
                    "applicata_dal_montaggio": False,
                    "nota": "registrata nel progetto e mostrata nel pannello; in questa "
                            "versione il montaggio non applica transizioni fra le scene",
                },
                "elementi": elementi,
                "sottotitoli": canale,
                "duplicati": _testi.duplicati(_testi.attivi(elementi)),
            }
        )

    piano: dict[str, Any] = {
        "protocollo": PROTOCOLLO,
        "versione_motore": VERSIONE,
        "progetto": project.get("id"),
        "revisione": revisione,
        "risoluzione": {"larghezza": larghezza, "altezza": altezza, "fps": fps},
        "scene": scene_piano,
        "chiusura": chiusura,
        "audio": audio_del_progetto(project, elenco),
        "conflitti": [],
        "fonti": {
            "scene": "storyboard (elementi)",
            "tipografia": "preferences.tipografia",
            "chiusura": "preferences.outro_testi",
            "audio": "preferences.mixer + preferenze",
            "transizioni": "registrate, non applicate dal montaggio (3.7.5.1)",
            "json": "solo inizializzazione: non partecipа al calcolo",
        },
    }
    conflitti = list(piano["audio"].get("conflitti") or [])
    if any(s["duplicati"] for s in scene_piano):
        conflitti.append(
            {
                "chiavi": ["elementi"],
                "risoluzione": "da_verificare",
                "nota": "due elementi con lo stesso contenuto: non vengono fusi automaticamente",
            }
        )
    piano["conflitti"] = conflitti
    piano["impronta"] = _sha({k: v for k, v in piano.items() if k != "revisione"})
    piano["impronta_testi"] = impronta_testi(piano)
    return piano


def impronta_testi(piano: Optional[dict[str, Any]]) -> str:
    """Cosa si vede: elementi disegnabili, sottotitoli, chiusura."""
    piano = piano or {}
    return _sha(
        {
            "scene": [
                {
                    "numero": s.get("numero"),
                    "elementi": [
                        {
                            "id": e.get("id"),
                            "ruolo": e.get("ruolo"),
                            "testo": e.get("testo"),
                            "inizio": e.get("inizio"),
                            "fine": e.get("fine"),
                            "disegnabile": e.get("disegnabile"),
                            "stile": {
                                k: e.get("stile", {}).get(k)
                                for k in (
                                    "famiglia", "dimensione", "peso", "colore", "colore_hex", "posizione",
                                    "allineamento", "interlinea", "spaziatura", "larghezza_massima",
                                    "gestione_righe", "animazione_ingresso", "animazione_uscita",
                                    "durata_animazione", "contrasto",
                                )
                            },
                            "provenienza": e.get("provenienza"),
                        }
                        for e in s.get("elementi") or []
                    ],
                    "sottotitoli": s.get("sottotitoli"),
                }
                for s in piano.get("scene") or []
            ],
            "chiusura": piano.get("chiusura"),
        }
    )


def impronta_della_clip(piano: Optional[dict[str, Any]]) -> str:
    """Cosa è *inciso* nella clip: nessun testo. Solo chiusura e risoluzione."""
    piano = piano or {}
    return _sha({"chiusura": piano.get("chiusura"), "risoluzione": piano.get("risoluzione")})


# --------------------------------------------------------------------------- #
# risoluzione diversa, stesso piano
# --------------------------------------------------------------------------- #
def scala(piano: Optional[dict[str, Any]], fattore: float, *, risoluzione: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """Lo stesso piano a un'altra risoluzione: cambia la geometria, non le scelte."""
    import copy

    piano = copy.deepcopy(piano or {})
    fattore = float(fattore or 1.0)
    if abs(fattore - 1.0) > 1e-9:
        for scena in piano.get("scene") or []:
            for elemento in scena.get("elementi") or []:
                stile = dict(elemento.get("stile") or {})
                for campo in _CAMPI_SCALA:
                    valore = stile.get(campo)
                    if isinstance(valore, (int, float)) and not isinstance(valore, bool):
                        stile[campo] = round(float(valore) * fattore, 3)
                elemento["stile"] = stile
    if risoluzione:
        piano["risoluzione"] = dict(risoluzione)
    piano["scala"] = round(fattore, 6)
    return piano


def argomenti_render(piano: dict[str, Any]) -> dict[str, Any]:
    """Ciò che si passa al montaggio: il piano, e nient'altro da ricalcolare."""
    return {
        "piano": piano,
        "screen_texts": True,
        "opzioni_outro": {
            "payoff": piano.get("chiusura", {}).get("payoff") or "",
            "footer": piano.get("chiusura", {}).get("footer") or "",
            "dissolvenza_finale_sec": piano.get("chiusura", {}).get("dissolvenza_finale_sec"),
            "payoff_stile": piano.get("chiusura", {}).get("payoff_stile") or {},
        },
    }


def elenco_disegnati(piano: Optional[dict[str, Any]]) -> list[dict[str, Any]]:
    """L'elenco piatto di ciò che deve comparire: serve al collaudo e al manifest."""
    voci: list[dict[str, Any]] = []
    for scena in (piano or {}).get("scene") or []:
        for elemento in scena.get("elementi") or []:
            if elemento.get("disegnabile"):
                voci.append(
                    {
                        "scena": scena.get("numero"),
                        "tipo": "elemento",
                        "id": elemento.get("id"),
                        "ruolo": elemento.get("ruolo"),
                        "testo": elemento.get("testo"),
                        "motore": elemento.get("disegnato_da"),
                        "inizio": elemento.get("inizio"),
                        "fine": elemento.get("fine"),
                        "stile": elemento.get("stile"),
                    }
                )
        canale = scena.get("sottotitoli") or {}
        if canale.get("attivo"):
            voci.append(
                {
                    "scena": scena.get("numero"),
                    "tipo": "sottotitolo",
                    "id": f"cap:{scena.get('uid') or scena.get('numero')}",
                    "ruolo": "sottotitolo",
                    "testo": canale.get("testo"),
                    "motore": canale.get("motore"),
                    "inizio": 0.0,
                    "fine": scena.get("durata"),
                    "stile": {"caption_style": canale.get("stile")},
                }
            )
    return voci


# --------------------------------------------------------------------------- #
# importazione: i valori del JSON passano nello stato persistente
# --------------------------------------------------------------------------- #
#: le impostazioni che il JSON portava e che ora vivono nello stato persistente.
#: Elenco unico: chi materializza e chi controlla leggono **questo**.
CHIAVI_INIZIALI: tuple[str, ...] = (
    "outro_testi",
    "firma_vocale",
    "musica",
    "ambienti",
    "mixer",
    "voce",
    "tipografia.globale.contrasto",
    "caption_style",
)


def valori_iniziali(normalizzato: Optional[dict[str, Any]]) -> dict[str, Any]:
    """I valori del `reel_spec` normalizzato, già nella forma delle preferenze.

    Nessuna decisione: è una traduzione di nomi e di struttura. Chi decide è
    `materializza_stato_iniziale`, che scrive solo dove lo stato non ha ancora
    una scelta.
    """
    from kora_studio.agents import typography

    normalizzato = normalizzato or {}
    valori: dict[str, Any] = {}

    testi_outro = normalizzato.get("testi_outro")
    testi_outro = testi_outro if isinstance(testi_outro, dict) else {}

    def _numero(*candidati: Any, default: float = 0.5) -> float:
        for candidato in candidati:
            if candidato is None:
                continue
            try:
                return max(0.0, float(candidato))
            except (TypeError, ValueError):
                continue
        return default

    valori["outro_testi"] = {
        "payoff": str(testi_outro.get("payoff") or ""),
        "footer": str(testi_outro.get("footer") or ""),
        "payoff_stile": dict(testi_outro.get("payoff_stile") or {}),
        # uno `0` dichiarato è una scelta: non deve diventare 0,5
        "dissolvenza_finale_sec": _numero(
            testi_outro.get("dissolvenza_finale_sec"),
            normalizzato.get("dissolvenza_finale_sec"),
        ),
    }

    firma = normalizzato.get("firma_vocale")
    if isinstance(firma, dict) and firma:
        valori["firma_vocale"] = dict(firma)
    voce = normalizzato.get("voce")
    if isinstance(voce, dict) and voce:
        valori["voce"] = dict(voce)
    elif isinstance(voce, str) and voce.strip():
        # il JSON dichiarava anche solo il nome del profilo
        valori["voce"] = {"profilo": voce.strip()}
    musica = normalizzato.get("musica")
    if isinstance(musica, dict) and musica:
        valori["musica"] = dict(musica)
    ambienti = normalizzato.get("ambienti")
    if isinstance(ambienti, dict) and ambienti:
        valori["ambienti"] = dict(ambienti)
    mixer = normalizzato.get("mixer")
    if isinstance(mixer, dict) and mixer:
        valori["mixer"] = dict(mixer)
    contrasto = normalizzato.get("testi_contrasto")
    if isinstance(contrasto, dict) and contrasto:
        valori["tipografia.globale.contrasto"] = typography.normalizza_contrasto(contrasto)
    caption = normalizzato.get("caption_style")
    if caption:
        valori["caption_style"] = str(caption)
    return valori


def stato_iniziale(preferenze: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Che cosa dello stato iniziale è già materializzato, e con quale impronta."""
    from kora_studio.versione import PROTOCOLLO_STATO

    prefs = preferenze or {}
    registrato = prefs.get("stato_iniziale")
    registrato = registrato if isinstance(registrato, dict) else {}
    chiavi = list(registrato.get("chiavi") or [])
    return {
        "protocollo": registrato.get("protocollo") or PROTOCOLLO_STATO,
        "da": registrato.get("da") or "reel_spec",
        "chiavi": chiavi,
        "impronta": registrato.get("impronta") or _sha({k: prefs.get(k) for k in chiavi}),
        "mancanti": [
            chiave
            for chiave in CHIAVI_INIZIALI
            if chiave not in chiavi and not _valore_presente(prefs, chiave)
        ],
    }


def _valore_presente(preferenze: dict[str, Any], chiave: str) -> bool:
    """La preferenza ha già una scelta? (`False`, `0` e `""` sono scelte)."""
    if chiave == "tipografia.globale.contrasto":
        from kora_studio.agents import typography

        globale = (typography.leggi_impianto(preferenze).get("globale") or {})
        return isinstance(globale.get("contrasto"), dict) and bool(globale["contrasto"])
    valore = preferenze.get(chiave)
    if isinstance(valore, dict):
        return bool(valore)
    return valore not in (None, "")


def materializza_stato_iniziale(
    preferenze: Optional[dict[str, Any]],
    normalizzato: Optional[dict[str, Any]],
) -> dict[str, Any]:
    """Trasferisce i valori iniziali del `reel_spec` nelle preferenze del progetto.

    Da 3.7.5 il JSON si consulta **all'inizializzazione** e mai più durante il
    lavoro: chi legge le decisioni (pannello, anteprima, montaggio, Mixer) legge
    lo stato persistente. Questo è l'unico punto in cui i due mondi si toccano,
    e non sovrascrive mai una scelta già presa: una preferenza presente vince.
    """
    import copy

    from kora_studio.agents import typography
    from kora_studio.versione import PROTOCOLLO_STATO

    prefs = copy.deepcopy(preferenze or {})
    valori = valori_iniziali(normalizzato)
    materializzate: list[str] = []
    for chiave, valore in valori.items():
        if _valore_presente(prefs, chiave):
            continue
        if chiave == "tipografia.globale.contrasto":
            impianto = typography.leggi_impianto(prefs)
            globale = dict(impianto.get("globale") or {})
            globale["contrasto"] = typography.normalizza_contrasto(valore)
            impianto["globale"] = typography.normalizza_stile(globale)
            prefs["tipografia"] = typography.scrivi_impianto(impianto)
        else:
            prefs[chiave] = valore
        materializzate.append(chiave)

    registrato = stato_iniziale(prefs)
    chiavi = sorted(set(registrato["chiavi"]) | set(materializzate))
    prefs["stato_iniziale"] = {
        "protocollo": PROTOCOLLO_STATO,
        "da": "reel_spec",
        "chiavi": chiavi,
        "impronta": _sha({k: prefs.get(k) for k in chiavi}),
    }
    return prefs
