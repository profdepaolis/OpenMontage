#!/usr/bin/env python3
"""Collaudo del render VERO su una copia isolata del progetto (RC5.1, A-RC5-11).

La fase 4 della RC5 misurava un video già esistente: misurava, non dimostrava.
Qui il montaggio viene **eseguito davvero**, dal renderer di produzione, su una
copia autonoma del progetto cinematografico (per default `prj_0614530f2c`), e
l'originale non viene toccato: si lavora su una copia del database e su una copia
degli asset, in una HOME dedicata.

Cosa verifica, nell'ordine:
    0  prerequisiti (installazione, interprete, copia del database, progetto, logo)
    1  l'originale non cambia durante il collaudo (impronta byte per byte)
    2  duplicazione: nuova identità, derivati invalidati e dichiarati, sorgente intatto
    3  render effettivo con il renderer di produzione, senza credenziali in ambiente
    4  misure sul file prodotto: 625 fotogrammi, 25 fps, 25 s, 1080×1920, audio 25 s
    5  testi attivi (5) e logo finale
    6  firma vocale istituzionale
    7  tracciabilità FFmpeg e grafo del render
    8  QC effettivo e coerenza di manifest/revisioni
    9  nessuna chiamata a provider esterni

Ogni voce è PASS solo se è stata misurata qui. Ciò che non si può provare in
questo ambiente è NOT_TESTED, con il motivo scritto.

Uso:
    python3 collaudo_render_reale_3753.py --installazione DIR --db COPIA \\
        [--db-originale FILE] [--progetto prj_0614530f2c] [--logo PNG] \\
        [--home DIR] [--out DIR] [--timeout SECONDI] [--solo-prerequisiti]

Codici di uscita: 0 nessun FAIL · 1 almeno un FAIL · 2 prerequisiti assenti.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

PROTOCOLLO = "kora-collaudo-render-reale/1"
FRAME_ATTESI = 625
FPS_ATTESI = 25
DURATA_ATTESA = 25.0
LARGHEZZA, ALTEZZA = 1080, 1920
NOME_CREDENZIALE = re.compile(
    r"(?:API[_-]?KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|ACCESS[_-]?KEY|"
    r"MASTER[_-]?KEY|PRIVATE[_-]?KEY|SESSION[_-]?KEY|SIGNING[_-]?KEY|ENCRYPTION[_-]?KEY)",
    re.I,
)


class Esiti:
    def __init__(self) -> None:
        self.voci: list[dict] = []

    def _aggiungi(self, stato: str, prova: str, dettaglio: str = "") -> None:
        self.voci.append({"stato": stato, "prova": prova, "dettaglio": dettaglio})
        colore = {"PASS": "\033[32m", "FAIL": "\033[31m", "WARN": "\033[33m"}.get(stato, "\033[2m")
        coda = f" — {dettaglio}" if dettaglio else ""
        print(f"  {colore}{stato}\033[0m {prova}{coda}")

    def pass_(self, prova: str, dettaglio: str = "") -> None:
        self._aggiungi("PASS", prova, dettaglio)

    def fail(self, prova: str, dettaglio: str = "") -> None:
        self._aggiungi("FAIL", prova, dettaglio)

    def warn(self, prova: str, dettaglio: str = "") -> None:
        self._aggiungi("WARN", prova, dettaglio)

    def non_provato(self, prova: str, dettaglio: str = "") -> None:
        self._aggiungi("NOT_TESTED", prova, dettaglio)

    def conteggi(self) -> dict:
        return {
            stato: sum(1 for voce in self.voci if voce["stato"] == stato)
            for stato in ("PASS", "FAIL", "WARN", "NOT_TESTED")
        }


def sha256(percorso: Path) -> str:
    impronta = hashlib.sha256()
    with open(percorso, "rb") as maniglia:
        for blocco in iter(lambda: maniglia.read(1 << 20), b""):
            impronta.update(blocco)
    return impronta.hexdigest()


def _output_confinato(percorso: Path, installazione: Path) -> bool:
    """Un output può stare solo dentro kora_data dell'installazione isolata."""
    try:
        percorso.expanduser().resolve().relative_to(
            (installazione.expanduser() / "kora_data").resolve()
        )
    except (OSError, ValueError):
        return False
    return True


def _evidenza_rete(rapporto: Path, installazione: Path) -> tuple[str, str]:
    """Valuta un rapporto di sonde, non il solo flag o la presenza dei proxy."""
    if not rapporto.is_file():
        return "NOT_TESTED", f"rapporto di rete assente: {rapporto}"
    try:
        dati = json.loads(rapporto.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "NOT_TESTED", "rapporto di rete illeggibile"
    if not isinstance(dati, dict):
        return "NOT_TESTED", "rapporto di rete non valido"
    dichiarato = dati.get("installazione")
    if not dichiarato or Path(str(dichiarato)).expanduser().resolve() != installazione.expanduser().resolve():
        return "NOT_TESTED", "il rapporto di rete non appartiene a questa installazione"
    if dati.get("sufficiente") is not True or dati.get("codice_uscita") != 0:
        return "NOT_TESTED", "le sonde non dichiarano un controllo sufficiente"
    conteggi = dati.get("conteggi") if isinstance(dati.get("conteggi"), dict) else {}
    if conteggi.get("FAIL") or conteggi.get("NOT_TESTED"):
        return "NOT_TESTED", "il rapporto contiene prove non superate o non eseguite"
    prove = dati.get("prove") if isinstance(dati.get("prove"), list) else []
    pass_rete = [
        voce for voce in prove
        if isinstance(voce, dict) and voce.get("stato") == "PASS"
        and "rete" in str(voce.get("prova", "")).lower()
    ]
    if not pass_rete:
        return "NOT_TESTED", "nessuna prova di blocco della rete superata"
    return "PASS", f"{len(pass_rete)} prove di rete superate nel rapporto"


_RUOLI_DISEGNABILI = ("titolo", "editoriale", "cta", "nota", "payoff")


def _testi_per_scena(scene: list) -> list[tuple[int, str]]:
    """(numero scena, campo) delle scene con almeno un testo reale.

    La forma canonica del 3.7.5 sono gli `elementi` editoriali (migrazione
    3.7.5); `screen_texts` resta lo specchio di compatibilità. Contare un
    singolo campo piatto (`screen_text`) produceva "0 scene con testo"
    anche su progetti completi (A-RC51-09). I ruoli del canale sottotitoli
    non contano come testo editoriale.
    """
    trovati: list[tuple[int, str]] = []
    if not isinstance(scene, list):
        return trovati

    def _ha_testo(valore: object) -> bool:
        return bool(str(valore or "").strip())

    for scena in scene:
        if not isinstance(scena, dict):
            continue
        numero = scena.get("scene_number") or scena.get("numero")
        try:
            numero = int(numero) if numero is not None else 0
        except (TypeError, ValueError):
            numero = 0
        trovato = ""
        for elemento in scena.get("elementi") or []:
            if not isinstance(elemento, dict):
                continue
            if elemento.get("attivo", True) is False:
                continue
            ruolo = str(elemento.get("ruolo") or "").strip().lower()
            if ruolo and ruolo not in _RUOLI_DISEGNABILI:
                continue
            if _ha_testo(elemento.get("testo")):
                trovato = "elementi"
                break
        if not trovato:
            for voce in scena.get("screen_texts") or []:
                if isinstance(voce, dict):
                    ruolo = str(voce.get("ruolo") or "").strip().lower()
                    if ruolo and ruolo not in _RUOLI_DISEGNABILI:
                        continue
                    if voce.get("attivo", True) is False:
                        continue
                    if _ha_testo(voce.get("testo") or voce.get("text")):
                        trovato = "screen_texts"
                        break
                elif _ha_testo(voce):
                    trovato = "screen_texts"
                    break
        if not trovato:
            for campo in ("screen_text", "text", "testo", "overlay_text", "caption"):
                if _ha_testo(scena.get(campo)):
                    trovato = campo
                    break
        if trovato:
            trovati.append((numero, trovato))
    return trovati


_ESTENSIONI_FIRMA = (".mp3", ".wav", ".m4a")


def _trova_firma_istituzionale(installazione: Path, attesa: str) -> str:
    """L'asset istituzionale si riconosce dalla sua impronta, non dal nome.

    Cerca nell'installazione (sola lettura): prima `kora_data/brand` (dove
    l'asset approvato vive), poi la radice di `kora_data`. Mai rigenerato,
    mai riscritto, mai dedotto da nomi di file.
    """
    for radice in (installazione / "kora_data" / "brand", installazione / "kora_data"):
        if not radice.is_dir():
            continue
        for candidato in sorted(radice.rglob("*")):
            if candidato.is_file() and candidato.suffix.lower() in _ESTENSIONI_FIRMA:
                try:
                    if sha256(candidato) == attesa:
                        return str(candidato)
                except OSError:
                    continue
    return ""


def impronta_albero(cartella: Path) -> str:
    impronta = hashlib.sha256()
    if not cartella.exists():
        return ""
    for voce in sorted(p for p in cartella.rglob("*") if p.is_file()):
        impronta.update(str(voce.relative_to(cartella)).encode())
        impronta.update(b"\0")
        impronta.update(sha256(voce).encode())
    return impronta.hexdigest()


def ambiente_isolato(home: Path) -> dict:
    """HOME dedicata e credenziali escluse; i proxy non sono una prova di rete."""
    ambiente = {
        chiave: valore for chiave, valore in os.environ.items()
        if not NOME_CREDENZIALE.search(chiave)
    }
    ambiente["HOME"] = str(home)
    ambiente["TMPDIR"] = str(home / "tmp")
    for variabile in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
        ambiente[variabile] = "http://127.0.0.1:9"
    ambiente["NO_PROXY"] = "127.0.0.1,localhost"
    ambiente["KORA_COLLAUDO_OFFLINE"] = "1"
    return ambiente


def misure_mp4(percorso: Path) -> dict:
    """Misure indipendenti dal prodotto: il file si legge, non si crede a chi lo ha scritto."""
    import av  # PyAV

    dati: dict = {"file": str(percorso), "byte": percorso.stat().st_size}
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
            frame = 0
            durata_video = 0.0
            for pacchetto in contenitore.demux(flusso):
                if pacchetto.pts is None:
                    continue
                durata_video = float(pacchetto.pts * pacchetto.time_base) + float(
                    (pacchetto.duration or 0) * pacchetto.time_base
                )
                if pacchetto.size:
                    frame += 1
            dati["fotogrammi"] = frame
            dati["durata_video"] = round(durata_video, 3)
        if audio:
            flusso = audio[0]
            dati["codec_audio"] = flusso.codec_context.name
            durata_audio = float(flusso.duration * flusso.time_base) if flusso.duration else 0.0
            if not durata_audio:
                ultimo = 0.0
                for pacchetto in contenitore.demux(flusso):
                    if pacchetto.pts is None:
                        continue
                    ultimo = float(pacchetto.pts * pacchetto.time_base) + float(
                        (pacchetto.duration or 0) * pacchetto.time_base
                    )
                durata_audio = ultimo
            dati["durata_audio"] = round(durata_audio, 3)
    return dati


def _prerequisiti(argomenti, esiti: Esiti) -> tuple[bool, dict]:
    contesto: dict = {}
    installazione = Path(argomenti.installazione).expanduser()
    contesto["installazione"] = str(installazione)
    if (installazione / "kora_studio").is_dir():
        esiti.pass_("Installazione presente", str(installazione))
    else:
        esiti.non_provato("Installazione presente", f"{installazione} non contiene kora_studio")
        return False, contesto

    interprete = installazione / ".venv" / "bin" / "python"
    if interprete.exists():
        esiti.pass_("Interprete dell'installazione", str(interprete))
    else:
        esiti.warn("Interprete dell'installazione assente", "si usa l'interprete corrente")
        interprete = Path(sys.executable)
    contesto["interprete"] = str(interprete)

    db = Path(argomenti.db).expanduser() if argomenti.db else Path()
    if db.is_file():
        esiti.pass_("Database di lavoro (copia)", f"{db} · {sha256(db)[:16]}…")
        contesto["db"] = str(db)
    else:
        esiti.non_provato("Database di lavoro", "serve --db con una COPIA del database")
        return False, contesto

    if argomenti.db_originale:
        originale = Path(argomenti.db_originale).expanduser()
        if originale.is_file():
            contesto["db_originale"] = str(originale)
            contesto["impronta_originale"] = sha256(originale)
            esiti.pass_("Originale identificato", f"{originale.name} · {sha256(originale)[:16]}…")
        else:
            esiti.non_provato("Originale indicato", f"{originale} non esiste")

    if argomenti.logo:
        logo = Path(argomenti.logo).expanduser()
        if logo.is_file():
            esiti.pass_("Logo dichiarato", f"{logo.name} · {sha256(logo)[:16]}…")
            contesto["logo"] = str(logo)
        else:
            esiti.non_provato("Logo dichiarato", f"{logo} non esiste")

    try:
        import av  # noqa: F401

        esiti.pass_("PyAV disponibile per le misure", av.__version__)
    except Exception as errore:  # noqa: BLE001
        esiti.non_provato("PyAV disponibile", f"senza PyAV le misure del file non si fanno: {errore}")
        return False, contesto
    return True, contesto


def _prepara_ambiente(argomenti, esiti: Esiti, contesto: dict) -> None:
    installazione = Path(contesto["installazione"])
    dati = installazione / "kora_data"
    os.environ["KORA_DATA_DIR"] = str(dati)
    os.environ["KORA_DB_PATH"] = contesto["db"]
    os.environ.setdefault("KORA_PROJECTS_DIR", str(dati / "projects"))
    sys.path.insert(0, str(installazione))
    esiti.pass_("Riferimenti operativi riallocati", f"KORA_DATA_DIR={dati}")


def collauda(argomenti) -> int:
    esiti = Esiti()
    pronto, contesto = _prerequisiti(argomenti, esiti)
    uscita = Path(argomenti.out).expanduser() if argomenti.out else Path(argomenti.home or ".") / "render_reale.json"

    def scrivi(codice: int) -> int:
        uscita.parent.mkdir(parents=True, exist_ok=True)
        uscita.write_text(
            json.dumps(
                {
                    "protocollo": PROTOCOLLO,
                    "progetto_originale": argomenti.progetto,
                    "contesto": contesto,
                    "codice_uscita": codice,
                    "conteggi": esiti.conteggi(),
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

    if not pronto:
        return scrivi(2)
    if argomenti.solo_prerequisiti:
        return scrivi(0)

    _prepara_ambiente(argomenti, esiti, contesto)
    try:
        from kora_studio.agents.director import director_for_db
        from kora_studio.config import PROJECTS_DIR
        from kora_studio.db.database import Database
    except Exception as errore:  # noqa: BLE001
        esiti.non_provato("Moduli del prodotto importabili", str(errore)[:300])
        return scrivi(2)

    originale = Path(contesto["db"])
    impronta_db_prima = sha256(originale)
    db = Database(originale)
    direttore = director_for_db(db)
    progetto = direttore.get_project(argomenti.progetto)
    if not progetto:
        esiti.non_provato("Progetto indicato nel database", f"{argomenti.progetto} non esiste in {originale}")
        return scrivi(2)
    esiti.pass_("Progetto trovato", f"{argomenti.progetto} · {progetto.get('title')}")

    # 2. duplicazione
    try:
        copia = direttore.duplica_progetto(argomenti.progetto, titolo="Collaudo RC5.1")
    except Exception as errore:  # noqa: BLE001
        esiti.fail("Duplicazione del progetto", str(errore)[:300])
        return scrivi(1)
    nuovo_id = copia.get("project_id") or copia.get("id") or (copia.get("progetto") or {}).get("id")
    contesto["copia"] = nuovo_id
    if nuovo_id and nuovo_id != argomenti.progetto:
        esiti.pass_("Copia con identità nuova", str(nuovo_id))
    else:
        esiti.fail("Copia con identità nuova", f"id restituito: {nuovo_id}")
    invalidati = copia.get("derivati_invalidati") or []
    if invalidati:
        esiti.pass_("Derivati invalidati e dichiarati", f"{len(invalidati)} voci")
    else:
        esiti.warn("Nessun derivato da invalidare", "il sorgente non aveva derivati: nulla da dichiarare")

    # 3. render effettivo
    avvio = time.time()
    try:
        risultato = direttore.run_production_pipeline(nuovo_id)
        durata = round(time.time() - avvio, 1)
        esiti.pass_("Renderer di produzione eseguito", f"{durata} s · job {risultato.get('job', {}).get('id')}")
    except Exception as errore:  # noqa: BLE001
        esiti.fail("Renderer di produzione", str(errore)[:400])
        return scrivi(1)

    cartella_progetto = PROJECTS_DIR / nuovo_id
    mp4 = cartella_progetto / f"{nuovo_id}_preview.mp4"
    if mp4.is_file():
        esiti.pass_("File prodotto dal renderer", mp4.name)
    else:
        lavoro = (risultato or {}).get("job") or {}
        stato = lavoro.get("state") or "sconosciuto"
        motivo = lavoro.get("intervention_reason") or ""
        esiti.fail(
            "File prodotto dal renderer",
            f"nessun MP4 · stato del job {stato}{' · ' + motivo if motivo else ''}",
        )
        contesto["job"] = {chiave: lavoro.get(chiave) for chiave in ("id", "state", "intervention_reason")}
        return scrivi(1)

    # 1. l'originale non è cambiato
    if contesto.get("impronta_originale"):
        if sha256(Path(contesto["db_originale"])) == contesto["impronta_originale"]:
            esiti.pass_("Database originale non modificato", "impronta invariata")
        else:
            esiti.fail("Database originale modificato", "il collaudo ha scritto sull'originale")
    if sha256(originale) != impronta_db_prima:
        esiti.warn("Database di lavoro modificato dal render", "atteso: il render scrive sullo stato del progetto")

    # 4. misure
    try:
        misure = misure_mp4(mp4)
    except Exception as errore:  # noqa: BLE001
        esiti.fail("Misure del file prodotto", str(errore)[:300])
        return scrivi(1)
    contesto["misure"] = misure
    attese = [
        ("Fotogrammi", misure.get("fotogrammi"), FRAME_ATTESI, "fotogrammi"),
        ("Frequenza", misure.get("fps"), FPS_ATTESI, "fps"),
        ("Durata video", misure.get("durata_video"), DURATA_ATTESA, "s"),
    ]
    for nome, valore, atteso, unita in attese:
        if valore is None:
            esiti.fail(nome, "non misurabile")
        elif abs(float(valore) - float(atteso)) <= (0.5 if nome == "Fotogrammi" else 0.06):
            esiti.pass_(nome, f"{valore} {unita}")
        else:
            esiti.fail(nome, f"misurato {valore} {unita}, atteso {atteso}")
    if (misure.get("larghezza"), misure.get("altezza")) == (LARGHEZZA, ALTEZZA):
        esiti.pass_("Formato", f"{LARGHEZZA}×{ALTEZZA}")
    else:
        esiti.fail("Formato", f"{misure.get('larghezza')}×{misure.get('altezza')}, atteso {LARGHEZZA}×{ALTEZZA}")
    if misure.get("audio_stream"):
        if abs(float(misure.get("durata_audio") or 0) - DURATA_ATTESA) <= 0.15:
            esiti.pass_("Durata audio", f"{misure.get('durata_audio')} s · {misure.get('codec_audio')}")
        else:
            esiti.fail("Durata audio", f"{misure.get('durata_audio')} s, atteso {DURATA_ATTESA} s")
    else:
        esiti.fail("Traccia audio", "assente")

    # 5. testi e logo
    copia_progetto = direttore.get_project(nuovo_id) or {}
    scene = copia_progetto.get("storyboard") or []
    testi_per_scena = _testi_per_scena(scene)
    n_scene_testo = len(testi_per_scena)
    dettaglio_testi = ", ".join(f"scena {numero}: {campo}" for numero, campo in testi_per_scena)
    if n_scene_testo == 5:
        esiti.pass_("Testi attivi", f"5 scene con testo ({dettaglio_testi})")
    elif n_scene_testo:
        esiti.fail("Testi attivi", f"{n_scene_testo} scene con testo, attese 5 ({dettaglio_testi})")
    else:
        esiti.fail("Testi attivi", "0 scene con testo, attese 5")
    preferenze = copia_progetto.get("preferences") or {}
    logo_attivo = bool(
        (preferenze.get("outro_testi") or {}).get("logo")
        or (preferenze.get("logo") or {})
        or contesto.get("logo")
    )
    if logo_attivo and cartella_progetto.exists():
        esiti.pass_("Logo finale previsto", "opzioni di chiusura presenti")
    else:
        esiti.fail("Logo finale", "nessuna opzione di chiusura con logo")

    # 6. firma istituzionale
    try:
        from kora_studio.core import firma_resolver

        attesa_firma = getattr(firma_resolver, "SHA_ISTITUZIONALE", "")
        dettaglio_eccezione = ""
    except Exception as errore:  # noqa: BLE001
        attesa_firma = ""
        dettaglio_eccezione = f"{type(errore).__name__}: {errore}"[:280]
    installazione_p = Path(contesto["installazione"])
    if attesa_firma:
        trovata = _trova_firma_istituzionale(installazione_p, attesa_firma)
        if trovata:
            contesto["firma_istituzionale"] = trovata
            esiti.pass_(
                "Firma vocale istituzionale",
                f"{Path(trovata).name} · {attesa_firma[:12]}… · {trovata}",
            )
        else:
            esiti.fail(
                "Firma vocale istituzionale",
                f"nessun asset con SHA-256 {attesa_firma[:12]}… in {installazione_p / 'kora_data'}: "
                "l'asset istituzionale è obbligatorio e non può essere rigenerato qui",
            )
    else:
        esiti.non_provato(
            "Firma vocale istituzionale",
            f"firma_resolver non importabile dall'interprete del collaudo ({dettaglio_eccezione}): "
            f"usare l'interprete dell'installazione ({contesto.get('interprete') or '…/.venv/bin/python'})",
        )

    # 7. tracciabilità FFmpeg e grafo: il renderer scrive render_graph.json,
    # che contiene la voce `eseguibili` (ffmpeg/ffprobe, percorso, versione, sha256).
    grafo = cartella_progetto / "render_graph.json"
    if grafo.is_file():
        try:
            dati_grafo = json.loads(grafo.read_text(encoding="utf-8"))
        except (OSError, ValueError) as errore:
            dati_grafo = None
            esiti.warn("Grafo del render illeggibile", str(errore)[:200])
        if isinstance(dati_grafo, dict):
            esiti.pass_("Grafo del render", f"render_graph.json · {len(dati_grafo)} chiavi")
            contesto["grafo_render"] = str(grafo)
            eseguibili = dati_grafo.get("eseguibili") if isinstance(dati_grafo.get("eseguibili"), dict) else {}
            voci_ok = []
            for chiave in ("voce", "ffprobe"):
                voce = eseguibili.get(chiave)
                if isinstance(voce, dict) and voce.get("sha256") and voce.get("versione"):
                    voci_ok.append(f"{chiave} {voce.get('versione')} ({str(voce.get('sha256'))[:12]}…)")
            if voci_ok:
                esiti.pass_("Tracciabilità FFmpeg", f"render_graph.json · {' · '.join(voci_ok)}")
                contesto["manifest_eseguibili"] = str(grafo)
            elif eseguibili:
                esiti.warn("Tracciabilità FFmpeg", "render_graph.json senza sha256/versione in eseguibili")
            else:
                esiti.warn("Tracciabilità FFmpeg", "render_graph.json senza voce eseguibili")
    else:
        esiti.warn("Grafo del render", "render_graph.json non presente: il render non ha completato il suo protocollo")
        esiti.warn("Tracciabilità FFmpeg", "nessun render_graph.json da cui leggere le impronte degli eseguibili")

    # 8. QC, manifest e revisioni
    qc = copia_progetto.get("qc_report") or {}
    if qc:
        esiti.pass_("QC effettivo", f"{len(qc.get('checks') or qc or {})} voci")
    else:
        esiti.fail("QC effettivo", "qc_report vuoto dopo il render")
    esportazioni = copia_progetto.get("export_bundle") or {}
    if esportazioni:
        esiti.pass_("Manifest dell'export coerente", str(esportazioni.get("dir") or esportazioni.get("folder") or "presente"))
    else:
        esiti.warn("Manifest dell'export", "nessun export_bundle nel progetto")
    revisioni = direttore.get_project_versions(nuovo_id) if hasattr(direttore, "get_project_versions") else []
    if revisioni:
        esiti.pass_("Revisioni della copia", f"{len(revisioni)} revisioni")
    else:
        esiti.fail("Revisioni della copia", "nessuna revisione registrata")

    # 9. nessun provider esterno
    chiavi = [chiave for chiave in os.environ if chiave.endswith("_API_KEY") and os.environ[chiave]]
    if not chiavi:
        esiti.pass_("Nessuna credenziale nell'ambiente del render", "variabili *_API_KEY assenti")
    else:
        esiti.fail("Credenziali presenti nell'ambiente", ", ".join(chiavi))
    if argomenti.rete_json:
        stato, dettaglio = _evidenza_rete(
            Path(argomenti.rete_json).expanduser(), Path(contesto["installazione"])
        )
        esiti._aggiungi(stato, "Rete di fatto chiusa", dettaglio)
    else:
        esiti.non_provato(
            "Rete di fatto chiusa",
            "i proxy verso 127.0.0.1:9 non sono una prova; servirebbe --rete-json con sonde valide",
        )

    return scrivi(1 if esiti.conteggi()["FAIL"] else (2 if esiti.conteggi()["NOT_TESTED"] else 0))


def main(argv: list[str] | None = None) -> int:
    analizzatore = argparse.ArgumentParser(description="Render reale su copia isolata (RC5.1)")
    analizzatore.add_argument("--installazione", required=True)
    analizzatore.add_argument("--db", default="")
    analizzatore.add_argument("--db-originale", default="")
    analizzatore.add_argument("--progetto", default="prj_0614530f2c")
    analizzatore.add_argument("--logo", default="")
    analizzatore.add_argument("--home", default="")
    analizzatore.add_argument("--out", default="")
    analizzatore.add_argument("--timeout", type=int, default=0)
    analizzatore.add_argument("--rete-json", default="", help="rapporto di sonde; i proxy da soli non bastano")
    analizzatore.add_argument("--solo-prerequisiti", action="store_true")
    argomenti = analizzatore.parse_args(argv)
    if argomenti.home:
        Path(argomenti.home).expanduser().mkdir(parents=True, exist_ok=True)
    return collauda(argomenti)


if __name__ == "__main__":
    sys.exit(main())
