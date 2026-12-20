"""Stato del video di un progetto: aggiornato o obsoleto (3.7.3, C8).

Il difetto che questo modulo chiude è semplice e costoso: dopo aver cambiato un
testo, un colore o una durata, il vecchio MP4 restava lì e veniva mostrato come
«il video del progetto». Esistevano impronte per l'**audio** (`audio_mix.json`),
ma nulla per il video: la tipografia non entrava in nessuna impronta, quindi era
impossibile accorgersi che il file non corrispondeva più alle scelte salvate.

Qui si calcola una sola impronta di **tutto ciò che finisce nel fotogramma**
(scene, durate, materiali, trim, movimenti, transizioni, testi con il loro stile
risolto, impianto tipografico, opzioni dell'outro, preset, fps, parametri di
contrasto). Al render si scrive `project_dir/render_manifest.json`; aprendo il
progetto si ricalcola l'impronta attesa e la si confronta: se è diversa, il video
è **obsoleto** — resta in archivio, non viene cancellato, ma non passa più per
aggiornato.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Optional

MANIFEST_NAME = "render_manifest.json"


def _canonico(dati: Any) -> str:
    return json.dumps(dati, ensure_ascii=False, sort_keys=True, default=str, separators=(",", ":"))


def impronta(dati: Any) -> str:
    return hashlib.sha256(_canonico(dati).encode("utf-8")).hexdigest()


def _testi(scene: list[Any], impianto: dict[str, Any]) -> list[dict[str, Any]]:
    """I testi con lo stile **risolto**: è quello che arriva ai pixel."""
    from kora_studio.agents import typography

    elenco: list[dict[str, Any]] = []
    for scena in scene:
        for indice, testo in enumerate(getattr(scena, "screen_texts", None) or []):
            if not isinstance(testo, dict):
                continue
            risolto = typography.risolvi(
                impianto,
                scena=int(getattr(scena, "scene_number", 0) or 0),
                indice=indice,
                testo=testo,
                uid=getattr(scena, "scene_uid", None) or None,
            )
            elenco.append(
                {
                    "scena": int(getattr(scena, "scene_number", 0) or 0),
                    "uid": getattr(scena, "scene_uid", None),
                    "indice": indice,
                    "inizio": testo.get("inizio"),
                    "fine": testo.get("fine"),
                    "contenuto": str(testo.get("testo") or ""),
                    "stile": risolto.get("stile"),
                }
            )
    return elenco


def opzioni_outro_da_progetto(project: dict[str, Any]) -> dict[str, Any]:
    return opzioni_outro({}, project)


def opzioni_outro(reel_spec: Any, project: dict[str, Any]) -> dict[str, Any]:
    """Testi e dissolvenza della chiusura: niente è implicito (3.7.3, C6).

    Il logo KORA contiene già «The Art of Being»: un payoff disegnato sopra è
    sempre un doppione. `testi_outro` nel reel_spec (o `preferences.outro_testi`)
    può accendere payoff e footer; senza quel blocco restano spenti.
    """
    # 3.7.5 — la chiusura è una decisione persistente (`preferences.outro_testi`).
    # Il primo argomento resta per compatibilità di firma, ma il `reel_spec` non
    # partecipa più: i suoi valori sono materializzati nello stato.
    prefs = project.get("preferences") or {}
    dichiarati: dict[str, Any] = {}
    if isinstance(prefs.get("outro_testi"), dict):
        dichiarati.update(prefs["outro_testi"])
    # 3.7.5 — uno `0` è una scelta, non un valore mancante: prima la dissolvenza
    # «spenta» tornava 0,5 e il finale continuava a spegnersi da solo.
    def _numero(*valori: Any, default: float = 0.5) -> float:
        for valore in valori:
            if valore is None:
                continue
            try:
                return max(0.0, float(valore))
            except (TypeError, ValueError):
                continue
        return default

    stile_payoff = dichiarati.get("payoff_stile")
    return {
        "payoff": str(dichiarati.get("payoff") or ""),
        "footer": str(dichiarati.get("footer") or ""),
        "payoff_stile": dict(stile_payoff) if isinstance(stile_payoff, dict) else {},
        "dissolvenza_finale_sec": _numero(dichiarati.get("dissolvenza_finale_sec")),
    }


def impronta_progetto(
    project: dict[str, Any],
    *,
    scene: Optional[list[Any]] = None,
    impianto: Optional[dict[str, Any]] = None,
    opzioni_outro: Optional[dict[str, Any]] = None,
) -> str:
    """L'impronta di ciò che il render userebbe **adesso**.

    3.7.5.2 — entra anche la **decisione sulla firma**: prima l'impronta guardava
    solo i pixel e un MP4 senza firma restava «aggiornato» dopo averla accesa.
    """
    from kora_studio.agents import firma as _firma
    from kora_studio.agents import typography

    prefs = project.get("preferences") or {}
    if scene is None:
        from kora_studio.db.models import StoryboardScene

        scene = [StoryboardScene(**s) for s in (project.get("storyboard") or [])]
    if impianto is None:
        impianto = typography.leggi_impianto(prefs)
    if opzioni_outro is None:
        # 3.7.3 — l'impronta deve usare **la stessa** configurazione del render,
        # altrimenti ogni render nasce già «obsoleto»
        opzioni_outro = opzioni_outro_da_progetto(project)

    timeline = [
        {
            "numero": int(getattr(s, "scene_number", 0) or 0),
            "uid": getattr(s, "scene_uid", None),
            "durata_sec": round(float(getattr(s, "duration_sec", 0) or 0), 4),
            "asset": getattr(s, "selected_asset_id", None),
            "asset_mode": getattr(s, "asset_mode", None),
            "trim_in": getattr(s, "trim_in_sec", None),
            "trim_out": getattr(s, "trim_out_sec", None),
            "movimento": getattr(s, "camera_motion", None),
            "transizione": getattr(s, "transition", None),
            "outro": bool(getattr(s, "is_outro", False)),
            "testi": getattr(s, "screen_texts", None),
        }
        for s in scene
    ]
    return impronta(
        {
            "timeline": timeline,
            "testi_risolti": _testi(scene, impianto),
            "impianto": impianto,
            "outro": opzioni_outro or {},
            "preset": project.get("preset"),
            "fps": project.get("fps"),
            "tipografia": {
                "contrasto": (impianto.get("globale") or {}).get("contrasto"),
                "preset_attivo": impianto.get("preset_attivo"),
            },
            # 3.7.5.2 — il suono del Reel, per la parte che si decide in progetto:
            # se cambia la firma (o il suo asset), il video non è più quello giusto
            "audio": _nodo_audio(project, _firma),
        }
    )


def _nodo_audio(project: dict[str, Any], modulo_firma: Any) -> dict[str, Any]:
    """Il nodo audio dell'impronta: decisione della firma e provenienza."""
    try:
        decisione = modulo_firma.decisione(project)
    except Exception as errore:  # un difetto qui non deve rendere impossibile il confronto
        return {"errore": str(errore)}
    firma = decisione.get("firma") or {}
    config = decisione.get("config") or {}
    # 3.7.5.3 (Fase 0-ter) — l'impronta dell'audio guarda la **risoluzione**, non solo
    # la decisione: se cambia l'asset effettivo (o il suo hash) il video non è più
    # quello giusto, anche quando la scelta nel progetto è la stessa.
    risoluzione: dict[str, Any] = {}
    try:
        from kora_studio.core import firma_resolver

        esito = firma_resolver.risolvi_per_reel(decisione, client=None)
        risoluzione = {
            "montabile": bool(esito.get("montabile")),
            "file": esito.get("file"),
            "sha256": esito.get("sha256"),
            "sha256_atteso": esito.get("sha256_atteso"),
            "sha256_verificato": bool(esito.get("sha256_verificato")),
            "firma_id": esito.get("firma_id"),
            "versione": esito.get("versione"),
            "bloccata": bool(esito.get("bloccato")),
            "codice_blocco": (esito.get("blocco") or {}).get("codice"),
        }
    except Exception as errore:  # dichiarato: l'impronta non nasconde un resolver rotto
        risoluzione = {"errore": f"{type(errore).__name__}: {errore}"}
    return {
        "firma": {
            "stato": decisione.get("stato"),
            "abilitata": decisione.get("abilitata"),
            "origine": decisione.get("origine"),
            "impronta": decisione.get("impronta"),
            "id": firma.get("id"),
            "sha256": firma.get("sha256"),
            "durata_sec": firma.get("durata_sec"),
            "volume": config.get("volume"),
            "posizione": config.get("posizione"),
            "punto_sec": config.get("punto_sec"),
        },
        "risoluzione": risoluzione,
        "senza_audio": bool((project.get("preferences") or {}).get("senza_audio")),
        "voiceover_abilitato": bool((project.get("preferences") or {}).get("voiceover_abilitato")),
    }


def componenti(
    project: dict[str, Any],
    *,
    scene: Optional[list[Any]] = None,
    impianto: Optional[dict[str, Any]] = None,
    opzioni_outro: Optional[dict[str, Any]] = None,
) -> dict[str, str]:
    """Le impronte parziali: servono a capire **cosa** ha cambiato il progetto."""
    from kora_studio.agents import typography

    prefs = project.get("preferences") or {}
    if scene is None:
        from kora_studio.db.models import StoryboardScene

        scene = [StoryboardScene(**s) for s in (project.get("storyboard") or [])]
    if impianto is None:
        impianto = typography.leggi_impianto(prefs)
    return {
        "timeline": impronta(
            [
                {
                    "numero": int(getattr(s, "scene_number", 0) or 0),
                    "uid": getattr(s, "scene_uid", None),
                    "durata": round(float(getattr(s, "duration_sec", 0) or 0), 4),
                    "asset": getattr(s, "selected_asset_id", None),
                    "trim": [getattr(s, "trim_in_sec", None), getattr(s, "trim_out_sec", None)],
                    "moto": getattr(s, "camera_motion", None),
                    "transizione": getattr(s, "transition", None),
                    "outro": bool(getattr(s, "is_outro", False)),
                    "testi": getattr(s, "screen_texts", None),
                }
                for s in scene
            ]
        ),
        "testi_risolti": impronta(_testi(scene, impianto)),
        "impianto": impronta(impianto),
        "outro": impronta(opzioni_outro or {}),
        # 3.7.5 — l'impronta del contrasto è quella dell'impianto persistente
        "contrasto": impronta((impianto.get("globale") or {}).get("contrasto")),
    }


def leggi(project_dir: Path) -> dict[str, Any]:
    percorso = Path(project_dir) / MANIFEST_NAME
    if not percorso.is_file():
        return {}
    try:
        dati = json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return dati if isinstance(dati, dict) else {}


def scrivi(
    project_dir: Path,
    *,
    project: dict[str, Any],
    impronta_usata: str,
    mp4: Path,
    revisione: Optional[int],
    extra: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Scrive il contrassegno del render: impronta, file, revisione, integrità."""
    project_dir = Path(project_dir)
    project_dir.mkdir(parents=True, exist_ok=True)
    mp4 = Path(mp4)
    # 3.7.4.3 — era una stringa ferma alla 3.7.3: il manifest di un render fatto
    # con la 3.7.4.3 dichiarava una versione che non esisteva più.
    try:
        from kora_studio import __version__ as _versione_motore
    except Exception:  # pragma: no cover — solo se il pacchetto è incompleto
        _versione_motore = ""
    dati: dict[str, Any] = {
        "versione": _versione_motore,
        "impronta": impronta_usata,
        "revisione": revisione,
        "mp4": str(mp4),
        "mp4_sha256": _sha_file(mp4),
        "mp4_bytes": mp4.stat().st_size if mp4.is_file() else 0,
        "progetto": project.get("id"),
        "titolo": project.get("title"),
    }
    if extra:
        dati.update(extra)
    dati.setdefault("componenti", componenti(project))
    (project_dir / MANIFEST_NAME).write_text(
        json.dumps(dati, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return dati


def _sha_file(percorso: Path) -> Optional[str]:
    try:
        if not Path(percorso).is_file():
            return None
        lettore = hashlib.sha256()
        with open(percorso, "rb") as manico:
            for blocco in iter(lambda: manico.read(1 << 20), b""):
                lettore.update(blocco)
        return lettore.hexdigest()
    except OSError:
        return None


def stato(
    project: dict[str, Any],
    project_dir: Path,
    *,
    scene: Optional[list[Any]] = None,
    impianto: Optional[dict[str, Any]] = None,
    opzioni_outro: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """`aggiornato`, `obsoleto` o `mai_renderizzato`, con il perché."""
    attesa = impronta_progetto(
        project, scene=scene, impianto=impianto, opzioni_outro=opzioni_outro
    )
    manifest = leggi(project_dir)
    if not manifest:
        return {
            "stato": "mai_renderizzato",
            "aggiornato": False,
            "impronta_attesa": attesa,
            "impronta_video": None,
            "revisione_video": None,
            "mp4": None,
            "messaggio": "nessun video registrato per questo progetto",
        }
    registrata = manifest.get("impronta")
    aggiornato = bool(registrata) and registrata == attesa
    return {
        "stato": "aggiornato" if aggiornato else "obsoleto",
        "aggiornato": aggiornato,
        "impronta_attesa": attesa,
        "impronta_video": registrata,
        "revisione_video": manifest.get("revisione"),
        "mp4": manifest.get("mp4"),
        "mp4_sha256": manifest.get("mp4_sha256"),
        "quando": manifest.get("quando"),
        "messaggio": (
            "il video corrisponde alle impostazioni salvate"
            if aggiornato
            else "il video è precedente alle modifiche: resta in archivio, "
            "va rigenerato per rappresentare il progetto"
        ),
    }
