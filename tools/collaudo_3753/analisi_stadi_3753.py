#!/usr/bin/env python3
"""Analisi indipendente per stadi (RC5.2, A-RC51-07…18).

La RC5.1 è stata respinta con numeri che non tornavano: 298 fotogrammi invece di
625, 11,92 s invece di 25, zero testi dichiarati mentre almeno due si vedevano,
QC vuoto, manifest «non rilevati». Quei numeri possono venire da tre posti
diversi — prodotto, collaudo, o ambiente — e finora nessuno li ha separati.

Questo strumento **non rende nulla**: legge ciò che esiste e ricostruisce la
catena, stadio per stadio, dicendo per ognuno *cosa ci si aspettava* e *cosa c'è*:

    progetto in archivio → duplicato → stato creativo → cache scene
        → file prodotti → MP4 finale → QC → manifest → revisioni

Se il numero cala, si vede **dove** cala. Se il difetto è del collaudo (un
conteggio letto dal posto sbagliato), si vede anche quello: ogni voce dichiara la
sua fonte.

Uso:
    python3 analisi_stadi_3753.py --installazione DIR --db COPIA --progetto prj_… \\
        [--mp4 FILE] [--out FILE] [--json]

Codici di uscita: 0 nessun FAIL · 1 almeno un FAIL · 2 prerequisiti assenti.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path

PROTOCOLLO = "kora-analisi-stadi/1"


# --------------------------------------------------------------------------- misure
def sha256(percorso: Path) -> str:
    impronta = hashlib.sha256()
    with open(percorso, "rb") as maniglia:
        for blocco in iter(lambda: maniglia.read(1 << 20), b""):
            impronta.update(blocco)
    return impronta.hexdigest()


def misure_mp4(percorso: Path) -> dict:
    dati: dict = {"file": str(percorso), "byte": percorso.stat().st_size}
    try:
        import av  # type: ignore

        with av.open(str(percorso)) as contenitore:
            video = [s for s in contenitore.streams if s.type == "video"]
            audio = [s for s in contenitore.streams if s.type == "audio"]
            dati["video_stream"] = len(video)
            dati["audio_stream"] = len(audio)
            if video:
                flusso = video[0]
                dati["larghezza"] = flusso.codec_context.width
                dati["altezza"] = flusso.codec_context.height
                dati["fps"] = float(flusso.average_rate) if flusso.average_rate else 0.0
                dati["codec_video"] = flusso.codec_context.name
                fotogrammi = 0
                fine = 0.0
                for pacchetto in contenitore.demux(flusso):
                    if pacchetto.pts is None:
                        continue
                    fine = float(pacchetto.pts * pacchetto.time_base) + float(
                        (pacchetto.duration or 0) * pacchetto.time_base
                    )
                    if pacchetto.size:
                        fotogrammi += 1
                dati["fotogrammi"] = fotogrammi
                dati["durata_video"] = round(fine, 3)
            if audio:
                flusso = audio[0]
                dati["codec_audio"] = flusso.codec_context.name
                durata = float(flusso.duration * flusso.time_base) if flusso.duration else 0.0
                if not durata:
                    ultimo = 0.0
                    for pacchetto in contenitore.demux(flusso):
                        if pacchetto.pts is None:
                            continue
                        ultimo = float(pacchetto.pts * pacchetto.time_base) + float(
                            (pacchetto.duration or 0) * pacchetto.time_base
                        )
                    durata = ultimo
                dati["durata_audio"] = round(durata, 3)
    except Exception as errore:  # noqa: BLE001
        dati["errore"] = str(errore)[:300]
    return dati


# ------------------------------------------------------------------------ esiti
class Esiti:
    def __init__(self) -> None:
        self.voci: list[dict] = []

    def aggiungi(self, stato: str, prova: str, dettaglio: str = "", fonte: str = "") -> None:
        voce = {"stato": stato, "prova": prova, "dettaglio": dettaglio, "fonte": fonte}
        self.voci.append(voce)
        colore = {"PASS": "\033[32m", "FAIL": "\033[31m", "WARN": "\033[33m"}.get(stato, "\033[2m")
        coda = f" — {dettaglio}" if dettaglio else ""
        fonte_txt = f"  [{fonte}]" if fonte else ""
        print(f"  {colore}{stato}\033[0m {prova}{coda}{fonte_txt}")

    def conteggi(self) -> dict:
        return {
            stato: sum(1 for voce in self.voci if voce["stato"] == stato)
            for stato in ("PASS", "FAIL", "WARN", "NOT_TESTED")
        }


def _leggi_progetto(db: Path, progetto: str) -> dict | None:
    connessione = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=20)
    connessione.row_factory = sqlite3.Row
    try:
        riga = connessione.execute("SELECT * FROM projects WHERE id = ?", (progetto,)).fetchone()
        return dict(riga) if riga else None
    finally:
        connessione.close()


def _revisioni(db: Path, progetto: str) -> list[dict]:
    connessione = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=20)
    connessione.row_factory = sqlite3.Row
    try:
        righe = connessione.execute(
            "SELECT version, summary, agent_name, created_at FROM project_versions"
            " WHERE project_id = ? ORDER BY version",
            (progetto,),
        ).fetchall()
        return [dict(riga) for riga in righe]
    finally:
        connessione.close()


def _json_sicuro(valore, difetto):
    if valore is None:
        return difetto
    if isinstance(valore, (dict, list)):
        return valore
    try:
        return json.loads(valore)
    except Exception:  # noqa: BLE001
        return difetto


def _frame_totali(scene: list[dict]) -> int:
    """Somma solo i fotogrammi dichiarati dalle scene, senza inventarne di mancanti."""
    totale = 0
    for scena in scene:
        if not isinstance(scena, dict):
            continue
        try:
            totale += int(scena.get("duration_frames") or 0)
        except (TypeError, ValueError):
            continue
    return totale


def _percorso_da_render(percorso: Path) -> str:
    """Legge solo il percorso dichiarato da un'evidenza già esistente."""
    try:
        dati = json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return ""
    if not isinstance(dati, dict):
        return ""
    contesto = dati.get("contesto") if isinstance(dati.get("contesto"), dict) else {}
    misure = contesto.get("misure") if isinstance(contesto.get("misure"), dict) else {}
    return str(
        contesto.get("output_video_path")
        or misure.get("file")
        or dati.get("output_video_path")
        or ""
    )


#: ruoli che il motore tipografico può disegnare (specchio di RUOLI_DISEGNABILI
#: di kora_studio.agents.testi; il collaudo non importa l'app, la replica)
_RUOLI_DISEGNABILI = ("titolo", "editoriale", "cta", "nota", "payoff")


def _normalizza_contenuto(testo: object) -> str:
    return " ".join(str(testo or "").split()).lower()


def _testi_scena(scena: dict) -> list[tuple[str, str]]:
    """(campo, testo) distinti per una scena, nella forma che il renderer legge.

    Il 3.7.5 tiene i testi negli **elementi editoriali** (`elementi`, forma
    migrata) e/o in `screen_texts` (specchio di compatibilità). Un singolo
    campo piatto come in RC5.2 (`screen_text`, `testo`, ...) non è una forma
    ammessa dal modello: da qui il conteggio "0 scene con testo" che smentiva
    l'osservazione del PO (A-RC51-09). Le scene si contano sui testi davvero
    disegnati, non su campi inesistenti.
    """
    raccolti: list[tuple[str, str]] = []
    visti: set[str] = set()

    def _aggiungi(campo: str, valore: object) -> None:
        testo = str(valore or "").strip()
        chiave = _normalizza_contenuto(testo)
        if not chiave or chiave in visti:
            return
        visti.add(chiave)
        raccolti.append((campo, testo[:120]))

    # forma nuova: elementi editoriali (migrazione 3.7.5)
    for elemento in scena.get("elementi") or []:
        if not isinstance(elemento, dict):
            continue
        if elemento.get("attivo", True) is False:
            continue
        ruolo = str(elemento.get("ruolo") or "").strip().lower()
        if ruolo and ruolo not in _RUOLI_DISEGNABILI:
            continue
        _aggiungi("elementi", elemento.get("testo"))
    # specchio di compatibilità: screen_texts (lista di dict con `testo`).
    # Se invece dichiara un ruolo fuori dal canale editoriale (es. sottotitolo),
    # non conta: lo disegna il motore dei sottotitoli, non quello tipografico.
    for voce in scena.get("screen_texts") or []:
        if isinstance(voce, dict):
            ruolo = str(voce.get("ruolo") or "").strip().lower()
            if ruolo and ruolo not in _RUOLI_DISEGNABILI:
                continue
            if voce.get("attivo", True) is False:
                continue
            _aggiungi("screen_texts", voce.get("testo") or voce.get("text"))
        else:
            _aggiungi("screen_texts", voce)
    # campi piatti di progetti molto vecchi (sola lettura, per compatibilità)
    for campo in ("screen_text", "text", "testo", "overlay_text", "caption"):
        _aggiungi(campo, scena.get(campo))
    return raccolti


def _conta_testi(scene: list[dict]) -> dict:
    """I testi si contano su ciò che il renderer legge davvero, scena per scena."""
    con_testo, campi = [], {}
    for indice, scena in enumerate(scene):
        if not isinstance(scena, dict):
            continue
        testi = _testi_scena(scena)
        if not testi:
            continue
        for campo, _ in testi:
            campi[campo] = campi.get(campo, 0) + 1
        con_testo.append(
            {"indice": indice, "campo": testi[0][0], "testo": testi[0][1], "testi_distinti": len(testi)}
        )
    return {"scene_con_testo": len(con_testo), "per_campo": campi, "testi": con_testo}


def analizza(argomenti) -> int:
    esiti = Esiti()
    installazione = Path(argomenti.installazione).expanduser()
    db = Path(argomenti.db).expanduser() if argomenti.db else Path()
    contesto: dict = {"installazione": str(installazione), "db": str(db), "progetto": argomenti.progetto}

    if not installazione.is_dir():
        esiti.aggiungi("NOT_TESTED", "Installazione", f"{installazione} non esiste")
        return _scrivi(esiti, contesto, argomenti, 2)
    # L'analisi legge DB, metadati e MP4: non importa né reinstalla KORA Studio.
    if not db.is_file():
        esiti.aggiungi("NOT_TESTED", "Database", "serve --db con una copia del database")
        return _scrivi(esiti, contesto, argomenti, 2)
    esiti.aggiungi("PASS", "Installazione e database leggibili", f"{db.name} · sola lettura", "ambiente")

    progetto = _leggi_progetto(db, argomenti.progetto)
    if not progetto:
        esiti.aggiungi("NOT_TESTED", "Progetto in archivio", f"{argomenti.progetto} non esiste in {db}")
        return _scrivi(esiti, contesto, argomenti, 2)

    scene = _json_sicuro(progetto.get("storyboard_json"), [])
    if not isinstance(scene, list):
        scene = []
    preferenze = _json_sicuro(progetto.get("preferences_json"), {})
    fps = int(progetto.get("fps") or 0)
    frame_dichiarati = _frame_totali(scene)

    # Il duplicato descrive lo stato di lavoro; solo il database canonico può
    # fornire l'atteso indipendente per frame, fps e durata.  Un render JSON
    # descrive l'evidenza, non sostituisce quel prerequisito.
    canonico = None
    canonical_db = Path(argomenti.db_canonico).expanduser() if argomenti.db_canonico else None
    if canonical_db is not None:
        if canonical_db.is_file():
            canonico = _leggi_progetto(canonical_db, argomenti.progetto_canonico)
        if canonico is None:
            esiti.aggiungi(
                "NOT_TESTED", "Riferimento canonico",
                f"database o progetto {argomenti.progetto_canonico} non leggibile: {canonical_db}",
                "db canonico",
            )
        else:
            scene_canoniche = _json_sicuro(canonico.get("storyboard_json"), [])
            if not isinstance(scene_canoniche, list):
                scene_canoniche = []
            contesto["canonico"] = {
                "progetto": argomenti.progetto_canonico,
                "fps": int(canonico.get("fps") or 0),
                "frame_dichiarati": _frame_totali(scene_canoniche),
                "presente": True,
                "db": str(canonical_db),
            }
            esiti.aggiungi(
                "PASS", "Riferimento canonico",
                f"{argomenti.progetto_canonico} · {contesto['canonico']['frame_dichiarati']} fotogrammi · "
                f"{contesto['canonico']['fps']} fps",
                "db canonico",
            )
    elif argomenti.render_json:
        esiti.aggiungi(
            "NOT_TESTED", "Riferimento canonico",
            "il render JSON non sostituisce il database canonico: frame, fps e durata restano non provati",
            "render JSON",
        )
    contesto["canonico"] = contesto.get("canonico") or {
        "progetto": argomenti.progetto_canonico,
        "presente": False,
        "fps": 0,
        "frame_dichiarati": None,
    }
    contesto["progetto"] = {
        "titolo": progetto.get("title"),
        "fps": fps,
        "scene": len(scene),
        "frame_dichiarati": frame_dichiarati,
        "durata_dichiarata": round(frame_dichiarati / fps, 3) if fps else 0,
        "target_duration_sec": progetto.get("target_duration_sec"),
        "revisione": progetto.get("current_version"),
        "storyboard_bytes": len(progetto.get("storyboard_json") or ""),
    }
    esiti.aggiungi(
        "PASS",
        "Stato creativo in archivio",
        f"{len(scene)} scene · {frame_dichiarati} fotogrammi · {fps} fps · revisione {progetto.get('current_version')}",
        "projects.storyboard_json",
    )
    if not scene:
        esiti.aggiungi(
            "FAIL",
            "Storyboard vuoto in archivio",
            "il progetto non ha scene: il renderer ne ricostruirebbe uno nuovo (ipotesi A-RC51-07)",
            "projects.storyboard_json",
        )

    # --- testi: la verità è il campo che il renderer legge, non un conteggio a caso
    testi = _conta_testi(scene)
    contesto["testi"] = testi
    stato_testi = "PASS" if testi["scene_con_testo"] == 5 else ("FAIL" if testi["scene_con_testo"] else "NOT_TESTED")
    esiti.aggiungi(
        stato_testi,
        "Testi attivi nello storyboard",
        f"{testi['scene_con_testo']} scene con testo {testi['per_campo'] or ''}".strip(),
        "projects.storyboard_json[].screen_text",
    )
    if testi["scene_con_testo"] == 0 and argomenti.testi_visti is not None:
        esiti.aggiungi(
            "FAIL",
            "Conteggio dei testi del collaudo smentito dall'osservazione",
            f"il collaudo dichiarava 0 testi, il PO ne vede {argomenti.testi_visti}: "
            "il difetto è nel conteggio (A-RC51-09), non necessariamente nel video",
            "confronto strumento/osservazione",
        )

    # --- cache e file prodotti
    cartella = Path(str(argomenti.cartella_progetto)) if argomenti.cartella_progetto else (
        installazione / "kora_data" / "projects" / argomenti.progetto
    )
    contesto["cartella_progetto"] = str(cartella)
    cache = cartella / "scene_cache"
    clip = sorted(cache.glob("*.mp4")) if cache.is_dir() else []
    dettaglio_cache = []
    for percorso in clip:
        contrassegno = percorso.with_suffix(percorso.suffix + ".json")
        dati_contrassegno = {}
        if contrassegno.is_file():
            dati_contrassegno = _json_sicuro(contrassegno.read_text(encoding="utf-8"), {})
        dettaglio_cache.append(
            {
                "clip": percorso.name,
                "byte": percorso.stat().st_size,
                "frame_attesi": dati_contrassegno.get("frame_attesi"),
                "frame_decodificati": dati_contrassegno.get("frame_decodificati"),
                "riferimento_assoluto": _contiene_percorsi_assoluti(percorso, installazione),
            }
        )
    contesto["scene_cache"] = dettaglio_cache
    esiti.aggiungi(
        "PASS" if clip else "NOT_TESTED",
        "Cache delle scene",
        f"{len(clip)} clip contrassegnate" if clip else "nessuna clip in cache: il render non è passato di qui",
        str(cache),
    )

    # --- MP4
    if argomenti.mp4:
        mp4 = Path(argomenti.mp4).expanduser()
    elif argomenti.render_json:
        dichiarato = _percorso_da_render(Path(argomenti.render_json).expanduser())
        mp4 = Path(dichiarato).expanduser() if dichiarato else cartella / f"{argomenti.progetto}_preview.mp4"
    else:
        mp4 = cartella / f"{argomenti.progetto}_preview.mp4"
    if canonico is not None:
        attesi = contesto["canonico"]["frame_dichiarati"]
        fps_atteso = contesto["canonico"]["fps"]
    elif argomenti.db_canonico or argomenti.render_json:
        attesi = None
        fps_atteso = None
    else:
        # Compatibilità con l'uso locale senza evidenze di render: qui il
        # riferimento è esplicitamente lo storyboard del progetto letto.
        attesi = frame_dichiarati
        fps_atteso = fps
    if mp4.is_file():
        misure = misure_mp4(mp4)
        contesto["mp4"] = misure
        esiti.aggiungi("PASS", "MP4 trovato", f"{mp4.name} · {misure.get('byte')} byte", str(mp4))
        ottenuti = misure.get("fotogrammi")
        if ottenuti is None:
            esiti.aggiungi("FAIL", "Fotogrammi misurabili", "PyAV non ha letto il file", "misura")
        elif attesi is None:
            esiti.aggiungi(
                "NOT_TESTED", "Fotogrammi (A-RC51-07)",
                "manca il database canonico leggibile: lo storyboard del duplicato non è un atteso indipendente",
                "prerequisito canonico",
            )
        elif attesi and ottenuti < attesi:
            esiti.aggiungi(
                "FAIL",
                "Fotogrammi (A-RC51-07)",
                f"{ottenuti} decodificati su {attesi} dichiarati dal riferimento canonico "
                f"({round(100 * ottenuti / attesi, 1)}%)"
                if canonico is not None else
                f"{ottenuti} decodificati su {attesi} dichiarati dallo storyboard "
                f"({round(100 * ottenuti / attesi, 1)}%)",
                "riferimento canonico vs MP4" if canonico is not None else "projects.storyboard_json vs MP4",
            )
        elif attesi:
            esiti.aggiungi("PASS", "Fotogrammi (A-RC51-07)", f"{ottenuti} su {attesi}", "MP4")
        else:
            esiti.aggiungi("NOT_TESTED", "Fotogrammi (A-RC51-07)", "nessun atteso di fotogrammi disponibile", "prerequisito")
        if fps_atteso is None:
            esiti.aggiungi(
                "NOT_TESTED", "Frequenza",
                "il fps canonico non è disponibile; il fps del duplicato non è una misura indipendente",
                "prerequisito canonico",
            )
        elif fps_atteso and abs(float(misure.get("fps") or 0) - fps_atteso) > 0.01:
            esiti.aggiungi(
                "FAIL",
                "Frequenza (A-RC4-10/A-RC51-07)",
                f"MP4 a {misure.get('fps')} fps, riferimento a {fps_atteso} fps: la durata cambia di conseguenza",
                "MP4 vs riferimento canonico" if canonico is not None else "MP4 vs progetto",
            )
        elif fps_atteso:
            esiti.aggiungi("PASS", "Frequenza", f"{misure.get('fps')} fps", "MP4")
        else:
            esiti.aggiungi("NOT_TESTED", "Frequenza", "fps di riferimento non disponibile", "prerequisito")
        durata_video = float(misure.get("durata_video") or 0)
        durata_audio = float(misure.get("durata_audio") or 0)
        attesa = round(attesi / fps_atteso, 3) if attesi and fps_atteso else None
        if attesa is None:
            esiti.aggiungi("NOT_TESTED", "Durata video (A-RC51-08)", "frame o fps canonici mancanti", "prerequisito")
            esiti.aggiungi("NOT_TESTED", "Durata audio (A-RC51-08)", "frame o fps canonici mancanti", "prerequisito")
        else:
            if abs(durata_video - attesa) > 0.1:
                esiti.aggiungi("FAIL", "Durata video (A-RC51-08)", f"{durata_video} s, attesa {attesa} s", "MP4")
            else:
                esiti.aggiungi("PASS", "Durata video (A-RC51-08)", f"{durata_video} s", "MP4")
            if abs(durata_audio - attesa) > 0.15:
                esiti.aggiungi("FAIL", "Durata audio (A-RC51-08)", f"{durata_audio} s, attesa {attesa} s", "MP4")
            else:
                esiti.aggiungi("PASS", "Durata audio (A-RC51-08)", f"{durata_audio} s", "MP4")
        if (misure.get("larghezza"), misure.get("altezza")) == (1080, 1920):
            esiti.aggiungi("PASS", "Formato", "1080×1920", "MP4")
        else:
            esiti.aggiungi("FAIL", "Formato", f"{misure.get('larghezza')}×{misure.get('altezza')}", "MP4")
    else:
        esiti.aggiungi("NOT_TESTED", "MP4 del progetto", f"{mp4} non esiste", "filesystem")

    # --- QC, export, manifest, grafo, revisioni
    qc = _json_sicuro(progetto.get("qc_report_json"), {})
    esiti.aggiungi(
        "PASS" if qc else "FAIL",
        "QC effettivo (A-RC51-10)",
        f"{len(qc)} voci" if qc else "qc_report vuoto: il controllo qualità non ha lasciato traccia",
        "projects.qc_report_json",
    )
    export = _json_sicuro(progetto.get("export_bundle_json"), {})
    cartella_export = cartella / "exports"
    esiti.aggiungi(
        "PASS" if (export or cartella_export.is_dir()) else "FAIL",
        "Manifest dell'export (A-RC51-14)",
        f"export_bundle {len(export)} voci · cartella {'sì' if cartella_export.is_dir() else 'no'}",
        "projects.export_bundle_json + exports/",
    )
    eseguibili = _trova_manifest_eseguibili(installazione, cartella)
    esiti.aggiungi(
        "PASS" if eseguibili else "FAIL",
        "Manifest eseguibili (A-RC51-12)",
        f"{eseguibili}" if eseguibili else "nessun manifest con eseguibili e SHA-256 trovato",
        "installazione + cartella progetto",
    )
    grafo = _trova_grafo(cartella)
    esiti.aggiungi(
        "PASS" if grafo else "FAIL",
        "Grafo del render (A-RC51-13)",
        f"{grafo}" if grafo else "nessun file di grafo nella cartella del progetto",
        "cartella progetto",
    )
    revisioni = _revisioni(db, argomenti.progetto)
    contesto["revisioni"] = revisioni
    esiti.aggiungi(
        "PASS" if revisioni else "FAIL",
        "Revisioni tracciabili",
        f"{len(revisioni)} revisioni · ultima {revisioni[-1]['version'] if revisioni else '—'}",
        "project_versions",
    )

    # --- payoff e firma: solo presenza di tracce, l'udito non si simula
    chiusura = (preferenze.get("outro_testi") or {}) if isinstance(preferenze, dict) else {}
    payoff = str(chiusura.get("payoff") or "").strip()
    esiti.aggiungi(
        "PASS" if payoff else "NOT_TESTED",
        "Payoff finale previsto (A-RC51-17)",
        payoff[:80] if payoff else "nessun payoff nelle preferenze: la conservazione non è dimostrabile",
        "projects.preferences_json.outro_testi.payoff",
    )
    riferimento_firma = _trova_firma_istituzionale(installazione)
    esiti.aggiungi(
        "PASS" if riferimento_firma else "NOT_TESTED",
        "Asset della firma istituzionale (A-RC51-05)",
        riferimento_firma or "nessun asset con SHA-256 d7d6ebae… nella installazione",
        "installazione/kora_data/brand (o radice kora_data)",
    )

    # --- riferimenti assoluti residui (A-RC51-02/03)
    assoluti = _percorsi_assoluti_in_metadati(cartella)
    esiti.aggiungi(
        "FAIL" if assoluti else "PASS",
        "Riferimenti assoluti nei metadati (A-RC51-02/03)",
        "; ".join(assoluti[:5]) if assoluti else "nessun percorso dell'installazione originale nei metadati",
        "meta.json, preferenze, contrassegni",
    )

    contesto["sintesi"] = {
        "frame_dichiarati": frame_dichiarati,
        "frame_misurati": (contesto.get("mp4") or {}).get("fotogrammi"),
        "testi_dichiarati": testi["scene_con_testo"],
        "qc_voci": len(qc),
    }
    return _scrivi(esiti, contesto, argomenti, 1 if esiti.conteggi()["FAIL"] else 0)


def _contiene_percorsi_assoluti(percorso: Path, installazione: Path) -> bool:
    try:
        testo = percorso.with_suffix(percorso.suffix + ".json").read_text(encoding="utf-8")
    except OSError:
        return False
    return str(installazione) in testo or "/Users/" in testo


def _percorsi_assoluti_in_metadati(cartella: Path) -> list[str]:
    trovati: list[str] = []
    if not cartella.is_dir():
        return trovati
    for percorso in cartella.rglob("*"):
        if not percorso.is_file() or percorso.suffix.lower() not in (".json", ".yaml", ".yml", ".env", ".txt"):
            continue
        try:
            testo = percorso.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for frammento in ("/Users/", "/Volumes/", "/home/"):
            if frammento in testo:
                trovati.append(f"{percorso.name}: {frammento}")
                break
    return trovati


def _trova_manifest_eseguibili(installazione: Path, cartella: Path) -> str:
    candidati = [
        cartella / "render_graph.json",
        cartella / "render_manifest.json",
        cartella / "manifest_core.json",
        cartella / "manifest_eseguibili.json",
        installazione / "kora_data" / "manifest_eseguibili.json",
        installazione / "tools" / "collaudo_3753" / "eseguibili.json",
    ]
    for base in (installazione / "kora_data", installazione / "tools"):
        if base.is_dir():
            candidati.extend(sorted(base.rglob("manifest*.json")))
    for candidato in candidati:
        if candidato.is_file():
            dati = _json_sicuro(candidato.read_text(encoding="utf-8"), {})
            voci = dati.get("eseguibili") or dati.get("strumenti") or dati
            if isinstance(voci, dict) and voci:
                return f"{candidato.name} · {len(voci)} voci"
    return ""


SHA_ISTITUZIONALE = "d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2"


def _trova_firma_istituzionale(installazione: Path) -> str:
    """L'asset istituzionale si riconosce dalla sua impronta, non dal nome.

    Cerca nell'installazione (sola lettura): prima `kora_data/brand` (dove
    vive l'asset approvato), poi la radice di `kora_data` per compatibilità
    con copie create a mano. Mai rigenerata, mai riscritta.
    """
    radici = [
        installazione / "kora_data" / "brand",
        installazione / "kora_data",
    ]
    for radice in radici:
        if not radice.is_dir():
            continue
        for candidato in sorted(radice.rglob("*")):
            if candidato.is_file() and candidato.suffix.lower() in (".mp3", ".wav", ".m4a"):
                try:
                    if sha256(candidato) == SHA_ISTITUZIONALE:
                        return str(candidato)
                except OSError:
                    continue
    return ""


def _trova_grafo(cartella: Path) -> str:
    """Il grafo è `render_graph.json`, scritto dal renderer. `render_state.json`
    non è un manufatto prodotto dal motore: chiederlo produrrebbe un
    «non trovato» falso (A-RC51-13)."""
    percorso = cartella / "render_graph.json"
    if percorso.is_file():
        try:
            dati = _json_sicuro(percorso.read_text(encoding="utf-8"), {})
        except OSError:
            return ""
        if not isinstance(dati, dict) or not dati:
            return ""
        eseguibili = dati.get("eseguibili")
        return f"render_graph.json · {len(dati)} chiavi" + (
            f" · eseguibili: {sorted(eseguibili)[:3]}" if isinstance(eseguibili, dict) else ""
        )
    return ""


def _scrivi(esiti: Esiti, contesto: dict, argomenti, codice: int) -> int:
    uscita = Path(argomenti.out).expanduser() if argomenti.out else Path(
        os.environ.get("TMPDIR", "/tmp")
    ) / "kora_analisi_stadi.json"
    uscita.parent.mkdir(parents=True, exist_ok=True)
    uscita.write_text(
        json.dumps(
            {
                "protocollo": PROTOCOLLO,
                "progetto": argomenti.progetto,
                "codice_uscita": codice,
                "conteggi": esiti.conteggi(),
                "contesto": contesto,
                "prove": esiti.voci,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"\n  esiti: {esiti.conteggi()}\n  rapporto: {uscita}")
    return codice


def main(argv: list[str] | None = None) -> int:
    analizzatore = argparse.ArgumentParser(description="Analisi indipendente per stadi (RC5.2)")
    analizzatore.add_argument("--installazione", required=True)
    analizzatore.add_argument("--db", required=True)
    analizzatore.add_argument("--progetto", default="prj_0614530f2c")
    analizzatore.add_argument("--db-canonico", default="", help="copia SQLite del riferimento canonico")
    analizzatore.add_argument("--progetto-canonico", default="prj_0614530f2c")
    analizzatore.add_argument("--render-json", default="", help="evidenza esistente; non sostituisce il DB canonico")
    analizzatore.add_argument("--mp4", default="")
    analizzatore.add_argument("--cartella-progetto", default="")
    analizzatore.add_argument("--testi-visti", type=int, default=None,
                              help="quanti testi ha visto il PO nel video (per separare difetto del collaudo e del prodotto)")
    analizzatore.add_argument("--out", default="")
    analizzatore.add_argument("--json", action="store_true")
    argomenti = analizzatore.parse_args(argv)
    return analizza(argomenti)


if __name__ == "__main__":
    sys.exit(main())
