"""3.7.5 — migrazione dei testi legacy agli elementi, non distruttiva.

Il progetto reale scriveva lo stesso testo in `title_text` e in
`screen_texts[0]`, e la produzione ne disegnava uno solo: da qui le doppie
scritte (e le scritte mancanti) della 3.7.4.3.

Questa migrazione porta ogni scena alla forma nuova (`elementi`, vedi
`kora_studio.agents.testi`) **senza perdere nulla**:

* gira in **dry-run** per default: legge, conta, riferisce, non scrive;
* l'unico effetto ammesso in dry-run è il giornale passato come callable, e
  nemmeno quello viene chiamato senza `applica=True`;
* con `applica=True` pretende un backup **verificato** e applica tutto in una
  transazione: o il progetto è migrato per intero, o resta com'era;
* gli id sono stabili e non vengono mai riusati (`el:<uid8>:<n>` con scarto di
  quelli già visti nel giornale);
* la verifica conta gli **elementi editoriali distinti** per scena, non le copie
  visibili: un titolo identico al testo editoriale è la stessa scrittura;
* `ripristina` riporta indietro solo le scene indicate, e il giornale resta
  leggibile anche dopo un rollback (viene scritto prima del commit).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any, Callable, Optional

from kora_studio.agents import testi as _testi
from kora_studio.db.models import StoryboardScene

PROTOCOLLO = "kora-migrazione-testi/1"


class ConflittoRevisione(RuntimeError):
    """Il progetto è cambiato dopo il dry-run: la migrazione non si applica.

    Serve un tipo proprio perché il chiamante (comando `migra`, strumento di
    collaudo) deve distinguere «rifiutato per sicurezza» da «rotto»: il primo
    caso è un esito, il secondo è un difetto.
    """


# --------------------------------------------------------------------------- #
# lettura e conteggi
# --------------------------------------------------------------------------- #
def _scene(project: dict[str, Any]) -> list[StoryboardScene]:
    elenco: list[StoryboardScene] = []
    for grezza in (project or {}).get("storyboard") or []:
        if isinstance(grezza, StoryboardScene):
            elenco.append(grezza)
        elif isinstance(grezza, dict):
            try:
                elenco.append(StoryboardScene(**grezza))
            except Exception:
                continue
    return elenco


def _con_scene(project: dict[str, Any], scene: list[StoryboardScene]) -> dict[str, Any]:
    nuovo = json.loads(json.dumps(project, ensure_ascii=False, default=str))
    nuovo["storyboard"] = [s.model_dump(mode="json") for s in scene]
    return nuovo


def _migrata(scena: StoryboardScene) -> bool:
    """Una scena è migrata se ha elementi **o** il marcatore di migrazione.

    Il marcatore serve alle scene senza testi (1, 2, 4 del progetto reale): senza,
    ogni passata le riproporrebbe come «da migrare» e l'idempotenza sarebbe falsa.
    """
    if getattr(scena, "elementi", None):
        return True
    return bool((getattr(scena, "testi_legacy", None) or {}).get("_migrazione"))


def _distinti(elementi: list[dict[str, Any]]) -> list[str]:
    """Le scritture diverse che si vedono davvero in una scena."""
    visti: list[str] = []
    for elemento in _testi.disegnabili(elementi):
        chiave = _testi.normalizza_contenuto(elemento.get("testo"))
        if chiave and chiave not in visti:
            visti.append(chiave)
    return visti


def conteggio(project: dict[str, Any], *, deriva: bool = False) -> dict[str, Any]:
    """Elementi editoriali distinti per scena.

    `deriva=True` legge anche i campi legacy non ancora migrati; `deriva=False`
    guarda solo ciò che è scritto (serve a misurare l'effetto della migrazione).
    """
    dettaglio = {}
    totale = 0
    for scena in _scene(project):
        elementi = _testi.elementi_di(scena, deriva=deriva)
        distinti = _distinti(elementi)
        dettaglio[int(scena.scene_number)] = {
            "distinti": len(distinti),
            "scritture": distinti,
            "elementi": len(elementi),
            "attivi": len(_testi.attivi(elementi)),
        }
        totale += len(distinti)
    return {"totale": totale, "scene": dettaglio}


def analizza(project: dict[str, Any], *, revisione: Optional[int] = None) -> dict[str, Any]:
    """Che cosa cambierebbe: sola lettura, nessuna scrittura sul progetto."""
    da_migrare: list[int] = []
    gia_migrate: list[int] = []
    ambigue: list[dict[str, Any]] = []
    nuovi: list[dict[str, Any]] = []

    for scena in _scene(project):
        numero = int(scena.scene_number)
        if _migrata(scena):
            gia_migrate.append(numero)
            continue
        da_migrare.append(numero)
        derivati = _testi.elementi_di(scena, deriva=True)
        for elemento in derivati:
            nuovi.append(
                {
                    "scena": numero,
                    "id": elemento["id"],
                    "ruolo": elemento["ruolo"],
                    "testo": elemento["testo"],
                    "stato": (elemento.get("origine") or {}).get("stato"),
                }
            )
            if (elemento.get("origine") or {}).get("stato") == "da_verificare":
                ambigue.append(
                    {
                        "scena": numero,
                        "testo": elemento["testo"],
                        "motivo": "titolo legacy diverso dai testi editoriali: conservato, da verificare",
                    }
                )
        visti = {_testi.normalizza_contenuto(e["testo"]) for e in derivati}
        if len(visti) != len(derivati):
            ambigue.append(
                {
                    "scena": numero,
                    "testo": "",
                    "motivo": "due elementi con lo stesso contenuto: unificati in uno solo",
                }
            )

    prima = conteggio(project, deriva=True)
    proiettato: list[StoryboardScene] = []
    for scena in _scene(project):
        if _migrata(scena):
            proiettato.append(scena)
            continue
        scena = StoryboardScene(**scena.model_dump(mode="json"))
        _testi.scrivi_elementi(scena, _testi.elementi_di(scena, deriva=True))
        legacy = dict(getattr(scena, "testi_legacy", None) or {})
        legacy["_migrazione"] = PROTOCOLLO
        scena.testi_legacy = legacy
        proiettato.append(scena)
    dopo = conteggio(_con_scene(project, proiettato), deriva=False)
    # 3.7.5 — la migrazione materializza anche le impostazioni iniziali: dopo di
    # lei nessun consumatore rilegge il `reel_spec` archiviato per decidere.
    from kora_studio.agents import piano_composizione as _piano

    stato = _piano.stato_iniziale(project.get("preferences"))
    return {
        "protocollo": PROTOCOLLO,
        "revisione": revisione,
        "dry_run": True,
        "applicato": False,
        "scene_da_migrare": da_migrare,
        "scene_gia_migrate": gia_migrate,
        "elementi_da_creare": nuovi,
        "ambigue": ambigue,
        "conteggio_prima": prima,
        "conteggio_dopo": dopo,
        "idempotente": not da_migrare and not stato["mancanti"],
        "richiede_verifica": bool(ambigue),
        "stato_iniziale": {**stato, "da_materializzare": stato["mancanti"]},
    }


# --------------------------------------------------------------------------- #
# giornale
# --------------------------------------------------------------------------- #
def scrivi_giornale_jsonl(percorso: Path, evento: dict[str, Any]) -> dict[str, Any]:
    """Appende al giornale su disco: si scrive **prima** del commit, così sopravvive."""
    percorso = Path(percorso)
    percorso.parent.mkdir(parents=True, exist_ok=True)
    with percorso.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(evento, ensure_ascii=False, sort_keys=True) + "\n")
        fp.flush()
        try:
            import os

            os.fsync(fp.fileno())
        except Exception:
            pass
    return evento


def leggi_giornale(percorso: Path) -> list[dict[str, Any]]:
    percorso = Path(percorso)
    if not percorso.is_file():
        return []
    eventi = []
    for riga in percorso.read_text(encoding="utf-8").splitlines():
        if riga.strip():
            eventi.append(json.loads(riga))
    return eventi


def _id_dal_giornale(eventi: list[dict[str, Any]]) -> set[str]:
    return {str(e.get("elemento_id")) for e in eventi if e.get("elemento_id")}


# --------------------------------------------------------------------------- #
# backup verificato
# --------------------------------------------------------------------------- #
def backup_verificato(
    project: dict[str, Any],
    directory: Path,
    *,
    extra: Optional[dict[str, Path]] = None,
) -> dict[str, Any]:
    """Scrive un backup del progetto e lo **rilegge** per dimostrarne l'integrità.

    La migrazione non parte senza un backup verificato: db, configurazioni,
    progetti, esportazioni, revisioni e dati sonori stanno nel progetto (o nei
    percorsi passati in `extra`), e ognuno degli `extra` viene copiato e
    verificato con lo stesso metodo.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    contenuto = json.dumps(project, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
    percorso = directory / "progetto.json"
    percorso.write_bytes(contenuto)
    riletto = percorso.read_bytes()
    impronta = hashlib.sha256(riletto).hexdigest()
    if riletto != contenuto:
        raise RuntimeError("backup non verificato: il file riletto differisce da quello scritto")

    extra_verificati: dict[str, Any] = {}
    for nome, sorgente in (extra or {}).items():
        sorgente = Path(sorgente)
        if not sorgente.exists():
            extra_verificati[nome] = {"presente": False}
            continue
        destinazione = directory / f"{nome}{sorgente.suffix}"
        destinazione.write_bytes(sorgente.read_bytes())
        extra_verificati[nome] = {
            "presente": True,
            "byte": destinazione.stat().st_size,
            "sha256": hashlib.sha256(destinazione.read_bytes()).hexdigest(),
            "verificato": destinazione.read_bytes() == sorgente.read_bytes(),
        }
        if not extra_verificati[nome]["verificato"]:
            raise RuntimeError(f"backup non verificato: {nome}")
    return {
        "percorso": str(percorso),
        "byte": len(contenuto),
        "sha256": impronta,
        "verificato": True,
        "extra": extra_verificati,
    }


# --------------------------------------------------------------------------- #
# migrazione
# --------------------------------------------------------------------------- #
def migra(
    project: dict[str, Any],
    *,
    applica: bool = False,
    giornale: Optional[Callable[[dict[str, Any]], Any]] = None,
    revisione: Optional[int] = None,
    quando: Optional[str] = None,
    backup: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Migra (o solo riferisce) gli elementi di testo del progetto.

    Ritorna sempre il progetto **nuovo** in `progetto` quando `applica=True`;
    in dry-run ritorna il progetto di partenza intatto e il piano completo.
    """
    piano = analizza(project, revisione=revisione)
    if not applica:
        return {"applicato": False, "piano": piano, "progetto": project, "eventi": []}
    if not (backup or {}).get("verificato"):
        raise PermissionError(
            "migrazione rifiutata: serve un backup verificato (backup_verificato) prima di scrivere"
        )

    eventi: list[dict[str, Any]] = []
    usati: set[str] = set()
    scene_nuove: list[StoryboardScene] = []
    for scena in _scene(project):
        numero = int(scena.scene_number)
        if _migrata(scena):  # già migrata: non si tocca (idempotenza)
            scene_nuove.append(scena)
            continue
        derivati = _testi.elementi_di(scena, deriva=True)
        # id stabili e mai riusati
        rimappati = []
        for indice, elemento in enumerate(derivati):
            nuovo_id = elemento["id"]
            while nuovo_id in usati or nuovo_id in _id_dal_giornale(eventi):
                nuovo_id = _testi.nuovo_id(scena.scene_uid, usati | {nuovo_id})
            usati.add(nuovo_id)
            rimappati.append({**elemento, "id": nuovo_id})
        titolo_prima = str(getattr(scena, "title_text", "") or "")
        _testi.scrivi_elementi(scena, rimappati)
        legacy = dict(getattr(scena, "testi_legacy", None) or {})
        legacy["_migrazione"] = PROTOCOLLO
        legacy["_revisione"] = revisione
        scena.testi_legacy = legacy
        for elemento in rimappati:
            evento = {
                "azione": "elemento_creato",
                "scena": numero,
                "scene_uid": scena.scene_uid,
                "elemento_id": elemento["id"],
                "ruolo": elemento["ruolo"],
                "testo": elemento["testo"],
                "revisione": revisione,
                "quando": quando,
                "protocollo": PROTOCOLLO,
            }
            eventi.append(evento)
            if giornale:
                giornale(evento)
        if titolo_prima and not str(getattr(scena, "title_text", "") or ""):
            evento = {
                "azione": "titolo_archiviato",
                "scena": numero,
                "scene_uid": scena.scene_uid,
                "elemento_id": None,
                "titolo": titolo_prima,
                "revisione": revisione,
                "quando": quando,
                "protocollo": PROTOCOLLO,
            }
            eventi.append(evento)
            if giornale:
                giornale(evento)
        scene_nuove.append(scena)

    nuovo_progetto = _con_scene(project, scene_nuove)

    # --- stato iniziale: i valori del JSON diventano decisioni persistenti ---- #
    from kora_studio.agents import piano_composizione as _piano

    preferenze_prima = dict(nuovo_progetto.get("preferences") or {})
    archiviato = preferenze_prima.get("reel_spec")
    archiviato = archiviato if isinstance(archiviato, dict) else {}
    preferenze_dopo = _piano.materializza_stato_iniziale(preferenze_prima, archiviato)
    nuovo_progetto = {**nuovo_progetto, "preferences": preferenze_dopo}
    materializzate = [
        chiave
        for chiave in (_piano.stato_iniziale(preferenze_dopo)["chiavi"])
        if chiave not in set(_piano.stato_iniziale(preferenze_prima)["chiavi"])
    ]
    for chiave in materializzate:
        evento = {
            "azione": "stato_iniziale_materializzato",
            "scena": None,
            "scene_uid": None,
            "elemento_id": None,
            "chiave": chiave,
            "revisione": revisione,
            "quando": quando,
            "protocollo": PROTOCOLLO,
        }
        eventi.append(evento)
        if giornale:
            giornale(evento)

    # verifica: gli elementi editoriali distinti non diminuiscono
    prima = piano["conteggio_prima"]["totale"]
    dopo = conteggio(nuovo_progetto, deriva=False)["totale"]
    if dopo < prima:
        raise RuntimeError(f"migrazione annullata: elementi editoriali {prima} → {dopo}")
    return {
        "applicato": True,
        "piano": piano,
        "progetto": nuovo_progetto,
        "eventi": eventi,
        "verifica": {"prima": prima, "dopo": dopo, "conservati": dopo >= prima},
        "stato_iniziale": _piano.stato_iniziale(nuovo_progetto.get("preferences")),
        "backup": backup,
    }


def applica_al_db(
    percorso_db: Path,
    project_id: str,
    risultato: dict[str, Any],
    *,
    riepilogo: str = "3.7.5 migrazione testi",
) -> dict[str, Any]:
    """Scrive il progetto migrato in **una** transazione, conservando la revisione.

    Se qualcosa va storto (processo interrotto, errore SQL) la transazione non
    viene confermata: il database resta esattamente com'era e il giornale,
    scritto prima, dice che cosa era stato tentato.
    """
    if not risultato.get("applicato"):
        return {"scritto": False, "motivo": "dry-run: nessuna scrittura"}
    nuovo = risultato["progetto"]
    conn = sqlite3.connect(str(percorso_db), timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("BEGIN IMMEDIATE")
        riga = conn.execute(
            "SELECT current_version, preferences_json FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        if riga is None:
            raise KeyError(f"progetto inesistente: {project_id}")
        versione = int(riga["current_version"] or 1) + 1
        conn.execute(
            "INSERT INTO project_versions (project_id, version, summary, agent_name, snapshot_json, created_at)"
            " VALUES (?, ?, ?, ?, ?, datetime('now'))",
            (
                project_id,
                versione,
                riepilogo,
                "migrazione_testi",
                json.dumps(nuovo, ensure_ascii=False, sort_keys=True, default=str),
            ),
        )
        conn.execute(
            "UPDATE projects SET storyboard_json = ?, preferences_json = ?, current_version = ?,"
            " updated_at = datetime('now') WHERE id = ?",
            (
                json.dumps(nuovo.get("storyboard") or [], ensure_ascii=False, default=str),
                json.dumps(nuovo.get("preferences") or {}, ensure_ascii=False, default=str),
                versione,
                project_id,
            ),
        )
        conn.commit()
        return {"scritto": True, "versione": versione, "riepilogo": riepilogo}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# ripristino
# --------------------------------------------------------------------------- #
def ripristina(
    project: dict[str, Any],
    giornale: list[dict[str, Any]],
    *,
    scene: Optional[list[int]] = None,
    elementi: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Riporta indietro solo ciò che è indicato (scene o elementi), senza toccare il resto."""
    scene_volute = set(int(n) for n in (scene or [])) or None
    elementi_voluti = set(str(i) for i in (elementi or [])) or None

    def _riguarda(evento: dict[str, Any]) -> bool:
        if scene_volute is not None and int(evento.get("scena") or -1) not in scene_volute:
            return False
        if elementi_voluti is not None and str(evento.get("elemento_id")) not in elementi_voluti:
            return False
        return True

    da_rimuovere: dict[int, set[str]] = {}
    titoli: dict[int, str] = {}
    for evento in giornale:
        if not _riguarda(evento):
            continue
        numero = int(evento.get("scena") or 0)
        if evento.get("azione") == "elemento_creato" and evento.get("elemento_id"):
            da_rimuovere.setdefault(numero, set()).add(str(evento["elemento_id"]))
        elif evento.get("azione") == "titolo_archiviato" and evento.get("titolo"):
            titoli[numero] = str(evento["titolo"])

    scene_nuove: list[StoryboardScene] = []
    ripristinate: list[int] = []
    for scena in _scene(project):
        numero = int(scena.scene_number)
        if numero in da_rimuovere or numero in titoli:
            elementi_scena = _testi.elementi_di(scena, deriva=False)
            if numero in da_rimuovere:
                elementi_scena = [
                    e for e in elementi_scena if str(e.get("id")) not in da_rimuovere[numero]
                ]
            _testi.scrivi_elementi(scena, elementi_scena)
            if numero in titoli:
                legacy = dict(getattr(scena, "testi_legacy", None) or {})
                legacy.pop("title_text", None)
                scena.testi_legacy = legacy
                scena.title_text = titoli[numero]
            ripristinate.append(numero)
        scene_nuove.append(scena)
    return {
        "ripristinate": ripristinate,
        "elementi_rimossi": sum(len(v) for v in da_rimuovere.values()),
        "progetto": _con_scene(project, scene_nuove),
    }


def verifica_idoneita(prima: dict[str, Any], dopo: dict[str, Any]) -> dict[str, Any]:
    """La prova che la migrazione non ha perso scritture: distinti prima = distinti dopo."""
    a = conteggio(prima, deriva=True)
    b = conteggio(dopo, deriva=False)
    differenze = {
        numero: {"prima": a["scene"].get(numero, {}).get("distinti", 0), "dopo": b["scene"].get(numero, {}).get("distinti", 0)}
        for numero in sorted(set(a["scene"]) | set(b["scene"]))
        if a["scene"].get(numero, {}).get("distinti", 0) != b["scene"].get(numero, {}).get("distinti", 0)
    }
    return {
        "prima": a["totale"],
        "dopo": b["totale"],
        "differenze": differenze,
        "idonea": not differenze,
    }
