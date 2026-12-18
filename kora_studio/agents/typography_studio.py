"""3.7.2 — operazioni del pannello «KORA Typography Studio».

Il pannello non ha una logica propria: legge e scrive l'impianto tipografico
(`typography`) e l'anteprima passa dallo **stesso** `text_overlay.disegna_png`
che usa il render. Se l'anteprima e il video divergessero, questo file sarebbe
il colpevole: per questo qui non si disegna nulla a mano.

Livelli di salvataggio:

* `progetto`  → vale per tutte le scene (ereditato da chi non overridea);
* `scena`     → vale per una scena;
* `elemento`  → vale per un singolo testo.

`annulla()` riporta l'impianto allo stato precedente all'ultima scrittura: il
pannello non deve mai lasciare l'utente senza ritorno.
"""

from __future__ import annotations

import os
import shutil
import time
import uuid

import base64
import io
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Optional

from kora_studio.agents import text_contrast, text_overlay, typography
from kora_studio.agents import testi as _testi
from kora_studio import config
from kora_studio.media_tools import find_ffmpeg

LARGHEZZA, ALTEZZA = 1080, 1920


# --------------------------------------------------------------------------- #
# lettura del progetto
# --------------------------------------------------------------------------- #
def _progetto(director: Any, project_id: str) -> tuple[dict[str, Any], dict[str, Any], list[Any]]:
    proj = director.get_project(project_id)
    if not proj:
        raise KeyError(f"Progetto {project_id} non trovato")
    prefs = proj.get("preferences") or {}
    scene = director._project_scenes(project_id)[1]
    return proj, prefs, scene


def _stato_scene(scene: list[Any], impianto: dict[str, Any]) -> list[dict[str, Any]]:
    """Per ogni scena: i testi con il loro stile effettivo e la provenienza."""
    elenco: list[dict[str, Any]] = []
    for scena in scene:
        testi = []
        # 3.7.5 — il pannello legge gli **elementi**, non i campi legacy: ogni
        # scritta ha un id stabile e uno stato, anche quando è nata da un titolo.
        tutti = _testi.elementi_di(scena)
        for indice, testo in enumerate(_testi.attivi(tutti)):
            risolto = typography.risolvi(
                impianto, scena=int(scena.scene_number), indice=indice, testo=testo,
                uid=getattr(scena, "scene_uid", None) or None,
                elemento_id=testo.get("id"),
            )
            testi.append(
                {
                    "indice": indice,
                    "id": testo.get("id"),
                    "attivo": bool(testo.get("attivo", True)),
                    "origine": testo.get("origine"),
                    "testo": testo.get("testo"),
                    "inizio": testo.get("inizio"),
                    "fine": testo.get("fine"),
                    "ruolo": risolto["ruolo"],
                    "disegnabile": risolto["disegnabile"],
                    "stile": risolto["stile"],
                    "provenienza": risolto["provenienza"],
                    # 3.7.5.1 — per ogni campo: da dove viene (manuale, import,
                    # preset, ruolo) e in che ambito è stato deciso (progetto,
                    # scena, testo, elemento). Il pannello lo mostra, non lo deduce.
                    "livelli": risolto.get("livelli") or {},
                    "autorizzazione_contrasto": (
                        (risolto["stile"].get("contrasto") or {}).get("autorizzazione") or "ereditata"
                    ),
                    "chiave_scena": risolto.get("chiave_scena"),
                }
            )
        # 3.7.4.2 — l'override di scena si scrive sotto l'identità stabile
        # (`uid:…`), ma qui lo si cercava solo per numero: il pannello non vedeva
        # mai l'asterisco delle scene con override e riproponeva «nessun override».
        chiave = chiave_di_scena(scene, scena.scene_number, getattr(scena, "scene_uid", None))
        voce_scena = (impianto.get("scene") or {}).get(chiave) or (impianto.get("scene") or {}).get(
            str(scena.scene_number)
        ) or {}
        elenco.append(
            {
                "scene_number": scena.scene_number,
                "scene_uid": getattr(scena, "scene_uid", None),
                "start_sec": scena.start_sec,
                "duration_sec": scena.duration_sec,
                "is_outro": bool(getattr(scena, "is_outro", False)),
                "asset_id": getattr(scena, "selected_asset_id", None),
                "override_scena": (voce_scena or {}).get("stile"),
                "testi": testi,
                # 3.7.5 — eliminare non distrugge: l'elemento resta, marcato
                "testi_eliminati": [
                    {"id": e.get("id"), "testo": e.get("testo")}
                    for e in tutti
                    if not e.get("attivo", True)
                ],
            }
        )
    return elenco


def _contrasto_pubblico(contrasto: dict[str, Any]) -> dict[str, Any]:
    """Il blocco `contrasto` come lo vede il pannello.

    3.7.5.1 — `autorizzazione` e `_correzioni_dichiarate` servono al motore per
    sapere se può toccare il visual, non al pannello: restano fuori dal blocco
    che si salva (altrimenti un salvataggio li congelerebbe come se l'utente
    avesse scelto di nuovo). Chi li vuole li trova in `contrasto_limiti`.
    """
    pubblico = dict(contrasto or {})
    pubblico.pop("autorizzazione", None)
    pubblico.pop("_correzioni_dichiarate", None)
    return pubblico


def stato(director: Any, project_id: str) -> dict[str, Any]:
    """Tutto ciò che serve al pannello, in una risposta sola."""
    proj, prefs, scene = _progetto(director, project_id)
    impianto = typography.leggi_impianto(prefs)
    contrasto = typography.normalizza_contrasto((impianto.get("globale") or {}).get("contrasto"))
    return {
        "project_id": project_id,
        "titolo": proj.get("title"),
        "globale": impianto.get("globale") or {},
        "scene": _stato_scene(scene, impianto),
        "ruoli": list(typography.RUOLI),
        "ruoli_disegnabili": list(typography.RUOLI_DISEGNABILI),
        "famiglie": typography.FAMIGLIE,
        "posizioni": list(typography.POSIZIONI),
        "allineamenti": list(typography.ALLINEAMENTI),
        "animazioni": list(typography.ANIMAZIONI),
        "gestione_righe": list(typography.GESTIONE_RIGHE),
        "limiti": {k: list(v) for k, v in typography.LIMITI.items()},
        "stili_ruolo": typography.STILI_RUOLO,
        "safe_area": typography.safe_area(LARGHEZZA, ALTEZZA),
        "preset": typography.elenco_preset(),
        "strategie": text_contrast.elenco_strategie(),
        # 3.7.4.2 — le strategie hanno il campo che le comanda: il pannello le
        # accende e le spegne, non le racconta soltanto
        "strategie_interattive": typography.strategie_controllabili(
            typography.normalizza_contrasto((impianto.get("globale") or {}).get("contrasto"))
        ),
        "rinforzi": {nome: {
            "etichetta": schema["etichetta"],
            "booleani": list(schema["booleani"]),
            "colori": list(schema["colori"]),
            "numeri": {k: list(v) for k, v in schema["numeri"].items()},
        } for nome, schema in typography.RINFORZI.items()},
        # 3.7.2 (revisione audit) — contrasto: modalità automatica (brand, misurata) o manuale (HEX)
        "contrasto": _contrasto_pubblico(contrasto),
        "contrasto_limiti": {
            "rapporto_minimo": list(typography.RAPPORTO_MINIMO_LIMITI),
            "modalita": list(typography.MODALITA_COLORE),
            "hex_accettati": ["#RGB", "#RRGGBB"],
            # 3.7.5.1 — chi ha deciso di poter (o non poter) toccare il visual:
            # sta qui, con le regole, e non dentro il blocco che si salva
            "autorizzazione": contrasto.get("autorizzazione") or "ereditata",
            "correzioni_dichiarate": bool(contrasto.get("_correzioni_dichiarate")),
        },
        "palette_manuale": [dict(voce) for voce in typography.PALETTE_MANUALE],
        "preset_attivo": impianto.get("preset_attivo"),
        "annullabile": bool((prefs.get("tipografia_undo") or {}).get("impianto")),
    }


# --------------------------------------------------------------------------- #
# scrittura
# --------------------------------------------------------------------------- #
def _numero_intero(valore: Any) -> int:
    """Il numero di scena, senza far esplodere il salvataggio se non è un numero."""
    try:
        return int(valore or 0)
    except (TypeError, ValueError):
        return 0


def chiave_di_scena(scene: Any, numero: Any, uid: Optional[str] = None) -> str:
    """La chiave dell'impianto per una scena: `uid:…` se c'è, altrimenti il numero.

    3.7.3 (C4) — la numerazione cambia quando si aggiunge un'intro o si riordina
    la timeline; l'identità della scena no. Il numero resta come ripiego per i
    progetti salvati prima di questa versione.
    """
    # 3.7.4.3 — il pannello può mandare già la chiave stabile (`uid:…`): va
    # accettata così com'è. Prima ci si provava un `int()` e il salvataggio
    # dell'override di scena finiva in 400: il pannello scriveva, la produzione
    # no.
    if not uid and str(numero or "").strip().lower().startswith("uid:"):
        return str(numero).strip()
    if uid:
        return typography.chiave_scena(_numero_intero(numero), str(uid))
    for scena in scene or []:
        if int(getattr(scena, "scene_number", 0) or 0) == _numero_intero(numero):
            identificativo = getattr(scena, "scene_uid", None)
            if identificativo:
                return typography.chiave_scena(int(numero or 0), str(identificativo))
            break
    return str(numero).strip() or "0"


def _salva_impianto(director: Any, project_id: str, impianto: dict[str, Any], motivo: str) -> None:
    """Scrive l'impianto in `preferences_json`, tenendo uno stato per «Annulla»."""
    proj = director.get_project(project_id) or {}
    prefs = dict(proj.get("preferences") or {})
    precedente = typography.leggi_impianto(prefs)
    prefs["tipografia_undo"] = {
        "impianto": precedente,
        "quando": str(motivo),
    }
    prefs["tipografia"] = typography.scrivi_impianto(impianto)
    director.salva_preferenze(project_id, prefs, reason=motivo or "Tipografia")


def salva(director: Any, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Salva uno o più livelli in una volta: progetto, scena, elemento."""
    proj, prefs, scene = _progetto(director, project_id)
    impianto = typography.leggi_impianto(prefs)
    toccate: list[str] = []

    if isinstance(payload.get("globale"), dict) and payload["globale"]:
        impianto["globale"] = typography.normalizza_stile(
            payload["globale"], impianto.get("globale") or {}
        )
        # 3.7.5.1 — una modifica del pannello è **manuale**: lo dichiara, così le
        # precedenze la distinguono da un preset (che sta sotto i valori del JSON)
        impianto["globale_origine"] = "manuale"
        toccate.append("progetto")
    if isinstance(payload.get("contrasto"), dict) and payload["contrasto"]:
        # modalità manuale: il colore HEX scelto dall'utente vive nello stile di
        # progetto, quindi il render lo eredita come qualunque altro campo.
        globale = dict(impianto.get("globale") or {})
        globale["contrasto"] = typography.normalizza_contrasto(
            payload["contrasto"], globale.get("contrasto")
        )
        impianto["globale"] = typography.normalizza_stile(globale)
        impianto["globale_origine"] = "manuale"
        if "progetto" not in toccate:
            toccate.append("progetto")
    if isinstance(payload.get("preset_attivo"), str) and payload["preset_attivo"]:
        nome = payload["preset_attivo"]
        stile = typography.preset_per_nome(nome)
        if stile is None:
            raise KeyError(f"preset «{nome}» non trovato")
        impianto["globale"] = typography.normalizza_stile(stile, impianto.get("globale") or {})
        impianto["preset_attivo"] = nome
        # un preset non è una modifica manuale: sta **sotto** i valori importati
        impianto["globale_origine"] = "preset"
        toccate.append("progetto")
    if isinstance(payload.get("scene"), dict):
        for chiave, voce in payload["scene"].items():
            voce = voce or {}
            # 3.7.3 (C4) — si scrive sotto l'identità stabile della scena
            chiave_stabile = chiave_di_scena(
                scene, chiave, voce.get("uid") if isinstance(voce.get("uid"), str) else None
            )
            if chiave_stabile != str(chiave):
                (impianto.get("scene") or {}).pop(str(chiave), None)
            if isinstance(voce.get("stile"), dict) and voce["stile"]:
                corrente = (impianto.get("scene") or {}).get(chiave_stabile, {})
                stile = typography.normalizza_stile(voce["stile"], (corrente or {}).get("stile") or {})
                impianto.setdefault("scene", {}).setdefault(chiave_stabile, {})["stile"] = stile
                toccate.append(f"scena {chiave}")
            if isinstance(voce.get("testi"), dict):
                for indice, stile_voce in voce["testi"].items():
                    if not isinstance(stile_voce, dict):
                        continue
                    voce_scena = impianto.setdefault("scene", {}).setdefault(chiave_stabile, {})
                    testi = dict(voce_scena.get("testi") or {})
                    testi[str(indice)] = typography.normalizza_stile(
                        stile_voce, testi.get(str(indice)) or {}
                    )
                    voce_scena["testi"] = testi
                    toccate.append(f"scena {chiave} · testo {indice}")

    if not toccate:
        raise ValueError("nessun livello da salvare nel payload")
    _salva_impianto(director, project_id, impianto, str(payload.get("motivo") or "Tipografia aggiornata"))
    risultato = stato(director, project_id)
    risultato["toccate"] = toccate
    return risultato


def applica(director: Any, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """«Applica a tutte»: una sola chiamata a `typography.applica_a_tutte`."""
    proj, prefs, scene = _progetto(director, project_id)
    impianto = typography.leggi_impianto(prefs)
    esito = typography.applica_a_tutte(
        impianto,
        modo=str(payload.get("modo") or "scena"),
        ruolo=payload.get("ruolo"),
        stile=payload.get("stile") or {},
    )
    if not esito.get("ok"):
        raise ValueError("nessuna scena da aggiornare")
    _salva_impianto(director, project_id, esito["impianto"], "Applica a tutte")
    risultato = stato(director, project_id)
    # 3.7.3 (C4) — le chiavi stabili si riportano al numero della scena
    numero_per_chiave = {
        typography.chiave_scena(int(s.scene_number), getattr(s, "scene_uid", None) or None): str(s.scene_number)
        for s in scene
    }
    ripulite = [numero_per_chiave.get(str(chiave), str(chiave)) for chiave in esito["scene_ripulite"]]
    risultato.update(
        {
            "ok": True,
            "modo": esito["modo"],
            "toccate": esito["toccate"],
            "scene_ripulite": ripulite,
            "stile": esito["stile"],
        }
    )
    return risultato


def ripristina(director: Any, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Toglie l'override di scena o di elemento: torna all'eredità."""
    proj, prefs, scene = _progetto(director, project_id)
    impianto = typography.leggi_impianto(prefs)
    scena = int(payload.get("scena") or 0)
    indice = payload.get("indice")
    esito = typography.ripristina(
        impianto,
        scena=scena,
        indice=None if indice is None else int(indice),
        chiave=chiave_di_scena(scene, scena),
    )
    if not esito.get("ok"):
        raise KeyError(f"nessun override da ripristinare (scena {scena})")
    _salva_impianto(director, project_id, esito["impianto"], f"Ripristino tipografia scena {scena}")
    risultato = stato(director, project_id)
    risultato["ok"] = True
    return risultato


def annulla(director: Any, project_id: str, payload: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """Riporta l'impianto a prima dell'ultima scrittura, se c'è."""
    proj = director.get_project(project_id)
    if not proj:
        raise KeyError(f"Progetto {project_id} non trovato")
    prefs = dict(proj.get("preferences") or {})
    precedente = prefs.get("tipografia_undo") or {}
    impianto = precedente.get("impianto")
    if not isinstance(impianto, dict):
        raise KeyError("nessuna modifica tipografica da annullare")
    prefs["tipografia"] = typography.scrivi_impianto(impianto)
    prefs.pop("tipografia_undo", None)
    director.salva_preferenze(project_id, prefs, reason="Annulla tipografia")
    risultato = stato(director, project_id)
    risultato.update({"ok": True, "annullata": str(precedente.get("quando") or "")})
    return risultato


# --------------------------------------------------------------------------- #
# testi: contenuto, tempi, aggiunta, eliminazione
# --------------------------------------------------------------------------- #
def aggiorna_testi(director: Any, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Aggiunge, modifica o elimina un testo di scena (con i suoi tempi)."""
    proj, prefs, scene = _progetto(director, project_id)
    numero = int(payload.get("scena") or 0)
    azione = str(payload.get("azione") or "modifica").lower()
    scena = next((s for s in scene if int(s.scene_number) == numero), None)
    if scena is None:
        raise KeyError(f"Scena {numero} non trovata")
    if (scena.locks or {}).get("caption"):
        raise ValueError(f"la scena {numero} ha il testo bloccato: sblocca prima di modificare")

    # 3.7.5 — si modifica l'elemento con il suo id, non la copia visibile:
    # `scrivi_elementi` tiene allineato lo specchio `screen_texts`.
    elementi = _testi.elementi_di(scena)
    indice = int(payload.get("indice") or 0)
    identificativo = payload.get("elemento_id")
    usati = {str(e.get("id")) for e in elementi}

    def _posizione() -> int:
        if identificativo:
            for posizione, elemento in enumerate(elementi):
                if str(elemento.get("id")) == str(identificativo):
                    return posizione
            raise KeyError(f"elemento {identificativo} inesistente nella scena {numero}")
        # l'indice storico conta i testi **visibili**: gli eliminati restano
        # nell'elenco completo ma non spostano la numerazione del pannello
        visibili = [e for e in elementi if e.get("attivo", True)]
        if 0 <= indice < len(visibili):
            return elementi.index(visibili[indice])
        raise KeyError(f"testo {indice} inesistente nella scena {numero}")

    if azione == "aggiungi":
        elementi.append(
            _testi.normalizza_elemento(
                {
                    "testo": str(payload.get("testo") or "Nuovo testo"),
                    "inizio": float(payload.get("inizio") or 0.0),
                    "fine": float(payload.get("fine") or min(scena.duration_sec, 3.0)),
                    "ruolo": str(payload.get("ruolo") or "editoriale"),
                    "origine": {"fonte": "studio", "campo_originale": "aggiunta"},
                },
                scene_uid=getattr(scena, "scene_uid", None),
                indice=len(elementi),
                durata_scena=float(scena.duration_sec or 0),
                usati=usati,
            )
        )
    elif azione == "elimina":
        posizione = _posizione()
        # nessuna cancellazione: l'elemento resta, marcato `attivo: False`
        elementi = _testi.elimina(elementi, str(elementi[posizione]["id"]))
    else:
        posizione = _posizione()
        voce = dict(elementi[posizione])
        if payload.get("testo") is not None:
            contenuto = str(payload["testo"]).strip()
            if not contenuto:
                raise ValueError("il testo non può restare vuoto: usa «elimina»")
            voce["testo"] = contenuto
        for chiave in ("inizio", "fine"):
            if payload.get(chiave) is not None:
                voce[chiave] = round(
                    max(0.0, min(float(scena.duration_sec), float(payload[chiave]))), 3
                )
        if payload.get("ruolo"):
            voce["ruolo"] = str(payload["ruolo"])
        if float(voce.get("fine") or 0) <= float(voce.get("inizio") or 0):
            voce["fine"] = round(min(scena.duration_sec, float(voce.get("inizio") or 0) + 1.0), 3)
        elementi[posizione] = _testi.normalizza_elemento(
            voce,
            scene_uid=getattr(scena, "scene_uid", None),
            indice=posizione,
            durata_scena=float(scena.duration_sec or 0),
            usati=usati - {str(voce.get("id"))},
        )
    _testi.scrivi_elementi(scena, elementi)
    director._persist_scenes(project_id, scene, f"Testi a schermo · scena {numero}")
    risultato = stato(director, project_id)
    voce_scena = next((s for s in risultato["scene"] if int(s["scene_number"]) == numero), {})
    risultato["ok"] = True
    risultato["testi"] = voce_scena.get("testi") or []
    return risultato


# --------------------------------------------------------------------------- #
# anteprima sul materiale reale
# --------------------------------------------------------------------------- #
def _attendi_file_stabile(percorso: Path, attesa: float = 10.0) -> bool:
    """Vero quando il file esiste e non sta più crescendo.

    3.7.2-hotfix.3 — copre anche il caso in cui l'estrazione sia stata lanciata
    senza attenderne la fine: si legge due volte la dimensione a 100 ms di
    distanza e la si considera definitiva solo se non cambia.
    """
    scadenza = time.monotonic() + attesa
    precedente = -1
    while time.monotonic() < scadenza:
        try:
            attuale = percorso.stat().st_size
        except OSError:
            time.sleep(0.05)
            continue
        if attuale > 0 and attuale == precedente:
            return True
        precedente = attuale
        time.sleep(0.1)
    return False


def _scarta(percorso: Any) -> None:
    """Rimuove i file di lavoro di questa richiesta (mai la cache condivisa)."""
    try:
        nome = Path(percorso).name
        if nome.startswith(".tmp_") or nome.startswith(".pub_"):
            Path(percorso).unlink()
    except (OSError, TypeError):
        pass


def _fotogramma_atomico(
    asset: dict[str, Any], secondo: float, condiviso: Path
) -> Optional[Path]:
    """Estrae un fotogramma isolato per richiesta; la cache condivisa si aggiorna a parte.

    3.7.2-hotfix.3 — prima ogni anteprima scriveva lo stesso
    `frame_<progetto>_<scena>.png` e lo rileggeva subito. Due difetti, entrambi
    visti sotto concorrenza:

    * leggere mentre FFmpeg scrive → `broken PNG file`, `image file is truncated`;
    * leggere il file condiviso dopo averlo scritto → un'altra richiesta poteva
      sostituirlo con un istante diverso (per i video: immagine sbagliata).

    Perciò ogni richiesta lavora su un file **proprio**, che valida e restituisce
    (è quello che verrà disegnato); il file condiviso di cache viene aggiornato
    solo per copia + `os.replace`, atomico sullo stesso filesystem.
    """
    condiviso = Path(condiviso)
    condiviso.parent.mkdir(parents=True, exist_ok=True)
    provvisorio = condiviso.with_name(f".tmp_{uuid.uuid4().hex}_{condiviso.name}")
    tenuto = False
    try:
        esito = _fotogramma_scena(asset, secondo, provvisorio)
        percorso = Path(esito) if esito is not None else provvisorio
        if not _attendi_file_stabile(percorso):
            return None
        if percorso.stat().st_size < 1024:
            return None
        from PIL import Image

        with Image.open(percorso) as prova:
            prova.verify()  # un PNG troncato non passa di qui
            if prova.size[0] < 2 or prova.size[1] < 2:
                return None

        # la cache condivisa non è indispensabile: se non si riesce ad aggiornarla
        # l'anteprima si disegna lo stesso con il fotogramma di questa richiesta
        pubblicazione = condiviso.with_name(f".pub_{uuid.uuid4().hex}_{condiviso.name}")
        try:
            shutil.copyfile(percorso, pubblicazione)
            os.replace(pubblicazione, condiviso)
        except OSError:
            try:
                pubblicazione.unlink()
            except OSError:
                pass
        tenuto = True
        return percorso
    except (OSError, ValueError, SyntaxError):
        return None
    finally:
        if not tenuto:
            try:
                provvisorio.unlink()
            except OSError:
                pass


def _base_sicura(percorso: Any) -> Any:
    """Fondo dell'anteprima, o fondo neutro se il fotogramma non è leggibile.

    3.7.2-hotfix.3 — un fotogramma corrotto non deve far fallire l'anteprima: si
    riprova una volta, poi si usa il fondo neutro. Il file di lavoro di questa
    richiesta viene rimosso appena letto. Nessun `LOAD_TRUNCATED_IMAGES`:
    disegnare un'immagine tagliata è peggio che dire «fondo non disponibile».
    """
    from PIL import Image

    if percorso:
        for _ in range(2):
            try:
                with Image.open(percorso) as immagine:
                    immagine.load()
                    pronto = immagine.convert("RGBA")
                _scarta(percorso)
                return pronto
            except (OSError, ValueError, SyntaxError):
                time.sleep(0.05)
        _scarta(percorso)
    return Image.new("RGBA", (LARGHEZZA, ALTEZZA), (12, 12, 12, 255))


def _fotogramma_scena(asset: dict[str, Any], secondo: float, uscita: Path) -> Optional[Path]:
    """Estrae il fotogramma alla **geometria del reel** (cover + crop)."""
    percorso = Path(str(asset.get("original_path") or asset.get("working_path") or ""))
    if not percorso.is_file():
        return None
    eseguibile = find_ffmpeg()
    if not eseguibile:
        return None
    uscita.parent.mkdir(parents=True, exist_ok=True)
    filtro = (
        f"scale={LARGHEZZA}:{ALTEZZA}:force_original_aspect_ratio=increase,"
        f"crop={LARGHEZZA}:{ALTEZZA},setsar=1"
    )
    # Una foto è un fotogramma solo: cercando a 1,2 s FFmpeg non restituiva
    # nulla e l'anteprima restava senza fondo da misurare («fondo non
    # misurabile» invece di un contrasto reale).
    ancora = ""
    if percorso.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp", ".heic", ".tif", ".tiff"):
        ancora = f"{max(0.0, float(secondo)):.3f}"
    comando = [eseguibile, "-y", "-hide_banner", "-loglevel", "error"]
    if ancora:
        comando += ["-ss", ancora]
    comando += ["-i", str(percorso), "-frames:v", "1", "-vf", filtro, str(uscita)]
    try:
        subprocess.run(comando, check=True, capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    return uscita if uscita.is_file() else None


def anteprima(director: Any, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Il testo sul fotogramma reale della scena, disegnato dal motore del render."""
    proj, prefs, scene = _progetto(director, project_id)
    impianto = typography.leggi_impianto(prefs)
    numero = int(payload.get("scena") or (scene[0].scene_number if scene else 0))
    scena = next((s for s in scene if int(s.scene_number) == numero), None)
    if scena is None:
        raise KeyError(f"Scena {numero} non trovata")

    # override non ancora salvati: l'anteprima mostra quello che l'utente sta
    # scegliendo, ma passando dalla stessa risoluzione che userà il render
    chiave_scena = chiave_di_scena(scene, numero)
    # 3.7.4.2 — un override **vuoto** non è un override: prima `{}` sostituiva lo
    # stile già salvato e l'anteprima tornava al default automatico (colore
    # dell'utente perso, scrim rimesso). Si applica solo ciò che è dichiarato.
    if isinstance(payload.get("override_scena"), dict) and payload["override_scena"]:
        impianto = json.loads(json.dumps(impianto))
        impianto.setdefault("scene", {}).setdefault(chiave_scena, {})["stile"] = payload["override_scena"]
    if isinstance(payload.get("override_testo"), dict) and payload["override_testo"] and payload.get("indice") is not None:
        impianto = json.loads(json.dumps(impianto))
        voce = impianto.setdefault("scene", {}).setdefault(chiave_scena, {})
        voce.setdefault("testi", {})[str(payload["indice"])] = payload["override_testo"]

    testi = [t for t in (getattr(scena, "screen_texts", None) or []) if isinstance(t, dict)]
    indice = int(payload.get("indice") if payload.get("indice") is not None else 0)
    testo = dict(payload.get("testo") or (testi[indice] if indice < len(testi) else {}))
    if not str(testo.get("testo") or "").strip():
        return {"ok": False, "motivo": "nessun testo da mostrare"}

    risolto = typography.risolvi(
        impianto, scena=numero, indice=indice, testo=testo,
        uid=getattr(scena, "scene_uid", None) or None,
    )
    if not risolto["disegnabile"]:
        return {"ok": False, "motivo": "il ruolo «voiceover» non si disegna: si pronuncia"}

    asset: dict[str, Any] = {}
    try:
        if scena.selected_asset_id:
            asset = director.vault.get_asset(scena.selected_asset_id) or {}
    except Exception:
        asset = {}

    trim = float(getattr(scena, "trim_in_sec", 0.0) or 0.0)
    secondo = float(payload.get("secondo") if payload.get("secondo") is not None else testo.get("inizio") or 0.0)
    cache = Path(config.DATA_DIR) / "cache" / "tipografia"
    cache.mkdir(parents=True, exist_ok=True)
    fotogramma = cache / f"frame_{project_id}_{numero}.png"
    estratto = _fotogramma_atomico(
        asset, trim + secondo, fotogramma
    ) if asset else None
    with tempfile.TemporaryDirectory(prefix="kora_tipografia_") as cartella:
        tmp = Path(cartella)
        maschera = tmp / "maschera.png"
        png = tmp / "testo.png"
        text_overlay.disegna_png(testo, maschera, larghezza=LARGHEZZA, altezza=ALTEZZA, stile=risolto["stile"], maschera=True)
        box = text_overlay.riquadro_png(maschera, LARGHEZZA, ALTEZZA)

        misura = text_contrast.misura_lettere(
            estratto if estratto else None,
            box=box,
            maschera=maschera,
            tempi=[trim + secondo],
            larghezza=LARGHEZZA,
            altezza=ALTEZZA,
            massimo_campioni=1,
        )
        richiesta = dict(testo.get("contrasto") or {})
        # 3.7.2 (revisione audit) — l'anteprima legge il contrasto **dello stile risolto** (progetto,
        # scena, elemento) esattamente come fa il render: senza questo, un colore
        # manuale salvato nel progetto restava invisibile all'anteprima.
        richiesta = typography.normalizza_contrasto(richiesta, risolto["stile"].get("contrasto"))
        dichiarato = float(
            richiesta.get("rapporto_minimo")
            or (prefs.get("reel_spec") or {}).get("testi_contrasto", {}).get("rapporto_minimo")
            or 4.5
        )
        # stesso margine del render: l'anteprima non deve promettere di più
        minimo_effettivo = text_contrast.rapporto_effettivo(dichiarato)
        richiesta["rapporto_minimo"] = minimo_effettivo
        decisione = text_contrast.decide(richiesta, misura, rapporto_minimo=minimo_effettivo)
        stile_finale = {
            **risolto["stile"],
            "colore": decisione["colore_hex"],
            "colore_hex": decisione["colore_hex"],
        }
        for chiave in ("ombra", "contorno", "gradiente", "sfondo"):
            stile_finale[chiave] = decisione[chiave]
        text_overlay.disegna_png(testo, png, larghezza=LARGHEZZA, altezza=ALTEZZA, stile=stile_finale)

        from PIL import Image

        base = _base_sicura(estratto)
        base.alpha_composite(Image.open(png).convert("RGBA"))
        buffer = io.BytesIO()
        # l'anteprima viaggia nel JSON dell'API a ogni regolazione: a 1080×1920
        # in PNG pesava 3,7 MB. A 540×960 in JPEG sta in ~100 KB e resta nitida.
        base.convert("RGB").resize((LARGHEZZA // 2, ALTEZZA // 2)).save(
            buffer, format="JPEG", quality=88
        )

        # ingombro dell'inchiostro **disegnato** (lettere + ombra + contorno):
        # è quello che si deve vedere dentro la safe area, non la sola sagoma
        box_disegnato = text_overlay.riquadro_png(png, LARGHEZZA, ALTEZZA)

    return {
        "ok": True,
        "immagine": "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii"),
        "contrasto": decisione,
        "stile": stile_finale,
        "provenienza": risolto["provenienza"],
        "box": box,
        "box_disegnato": box_disegnato,
        # La safe area riguarda il **testo**, non il velo: un gradiente a tutta
        # larghezza è un effetto voluto, e misurarlo come «inchiostro» faceva
        # risultare violati i margini. L'ingombro disegnato resta disponibile
        # separatamente per chi vuole guardarlo.
        "safe_area": typography.verifica_safe_area(box, larghezza=LARGHEZZA, altezza=ALTEZZA),
        "safe_area_disegnato": typography.verifica_safe_area(
            box_disegnato, larghezza=LARGHEZZA, altezza=ALTEZZA
        ),
        "materiale": Path(str(asset.get("original_path") or "")).name if asset else None,
        "base": "fotogramma del materiale alla geometria del reel (senza color grading della clip)",
        "secondo": round(trim + secondo, 3),
    }


# --------------------------------------------------------------------------- #
# preset ed esportazione
# --------------------------------------------------------------------------- #
def salva_preset(payload: dict[str, Any]) -> dict[str, Any]:
    esito = typography.salva_preset(str(payload.get("nome") or ""), payload.get("stile") or {})
    return {**esito, "preset": typography.elenco_preset()}


def elimina_preset(nome: str) -> dict[str, Any]:
    typography.elimina_preset(nome)
    return {"ok": True, "nome": nome, "preset": typography.elenco_preset()}


def esporta(director: Any, project_id: str) -> dict[str, Any]:
    """L'impianto di questo progetto, come JSON riutilizzabile."""
    proj, prefs, _ = _progetto(director, project_id)
    impianto = typography.leggi_impianto(prefs)
    return {
        "protocollo": "kora-tipografia/1",
        "progetto": {"id": project_id, "titolo": proj.get("title")},
        "impianto": impianto,
        "preset": typography.elenco_preset(),
    }


def importa(director: Any, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Rilegge un impianto esportato: i valori fuori limite sono riportati in scala."""
    impianto_grezzo = payload.get("impianto") if isinstance(payload.get("impianto"), dict) else payload
    if not isinstance(impianto_grezzo, dict):
        raise ValueError("impianto non valido")
    impianto = typography.scrivi_impianto(impianto_grezzo)
    _salva_impianto(director, project_id, impianto, "Importa tipografia")
    risultato = stato(director, project_id)
    risultato["ok"] = True
    return risultato
