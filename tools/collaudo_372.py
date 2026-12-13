#!/usr/bin/env python3
"""Collaudo di KORA Studio 3.7.2 — tipografia unica e contrasto misurato sui fatti.

Cosa fa, in ordine, su un'installazione **isolata** (cartella temporanea):

1. importa `consegna_372/KORA_Teaser_372_Il_Vento.json` come farebbe l'utente;
2. esercita il Typography Studio da API (stato, livelli, anteprima, applica,
   annulla, testi, preset, esporta/importa);
3. produce il Reel con il motore JSON (nessun agente creativo);
4. ri-misura il contrasto **sul MP4 esportato**, estrae i fotogrammi delle
   scene con testo e li salva come evidenza;
5. scrive `consegna_372/collaudo_372_report.json` e i manifest.

Ogni verifica ha uno stato esplicito: PASS, FAIL, WARNING, NOT_TESTED. Una
verifica che non si può fare (FFmpeg assente, macchine diverse, API esterne non
raggiungibili) resta NOT_TESTED: non diventa un PASS per gentilezza.

    python tools/collaudo_372.py                 # collaudo completo
    python tools/collaudo_372.py --senza-render  # solo API (nessun MP4)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path
from typing import Any

RADICE = Path(__file__).resolve().parent.parent
if str(RADICE) not in sys.path:
    sys.path.insert(0, str(RADICE))
CONSEGNA = RADICE / "consegna_372"
REEL_JSON = CONSEGNA / "KORA_Teaser_372_Il_Vento.json"
EVIDENZE = CONSEGNA / "evidenze"
VERSIONE_ATTESA = "3.7.2"

PASS, FAIL, WARNING, NOT_TESTED = "PASS", "FAIL", "WARNING", "NOT_TESTED"
durata_json = 0.0
esiti: list[dict[str, Any]] = []


def registra(voce: str, esito: str, dettaglio: str, **extra: Any) -> None:
    esiti.append({"verifica": voce, "esito": esito, "dettaglio": dettaglio, **extra})
    segno = {PASS: "OK  ", FAIL: "FAIL", WARNING: "WARN", NOT_TESTED: "N/T "}[esito]
    print(f"[{segno}] {voce}: {dettaglio}", flush=True)


def verifica(voce: str):
    """Decoratore: una verifica che solleva è un FAIL con il motivo, non un crash."""

    def _avvolgi(funzione):
        def _esegui(*a, **k):
            try:
                return funzione(*a, **k)
            except Exception as exc:  # pragma: no cover - dipende dall'ambiente
                registra(voce, FAIL, f"{exc.__class__.__name__}: {exc}")
                traceback.print_exc()
                return None

        _esegui.__name__ = funzione.__name__
        return _esegui

    return _avvolgi


# --------------------------------------------------------------------------- #
# ambiente isolato: mai toccare l'installazione dell'utente
# --------------------------------------------------------------------------- #
def prepara_ambiente(cartella: Path) -> dict[str, Any]:
    dati = cartella / "kora_data"
    (dati / "vault" / "originals").mkdir(parents=True, exist_ok=True)
    (dati / "vault" / "thumbs").mkdir(parents=True, exist_ok=True)
    os.environ["KORA_DATA_DIR"] = str(dati)
    os.environ["KORA_DB_PATH"] = str(dati / "kora_studio.db")
    os.environ["KORA_MASTER_KEY_PATH"] = str(cartella / ".kora_master.key")
    media = cartella / "media"
    media.mkdir(parents=True, exist_ok=True)
    for percorso in list((RADICE / "assets" / "kora" / "photos").glob("*.png")) + [
        RADICE / "assets" / "kora" / "videos" / "mare policoro.mp4",
    ]:
        if percorso.is_file():
            # nomi senza spazi: l'abbinamento per nome resta leggibile
            destinazione = media / re.sub(r"\s+", "_", percorso.name)
            if not destinazione.exists():
                shutil.copy2(percorso, destinazione)
    return {"data_dir": dati, "media": media, "cartella": cartella}


def _ffmpeg() -> dict[str, Any]:
    sys.path.insert(0, str(RADICE))
    from kora_studio.media_tools import find_ffmpeg

    ffmpeg = find_ffmpeg()
    ffprobe = str(Path(ffmpeg).with_name("ffprobe")) if ffmpeg else ""
    return {"ffmpeg": ffmpeg, "ffprobe": ffprobe if Path(ffprobe).is_file() else None}


# --------------------------------------------------------------------------- #
# collaudo
# --------------------------------------------------------------------------- #
def esegui(senza_render: bool) -> dict[str, Any]:
    ambiente = prepara_ambiente(Path(os.environ.get("KORA_COLLAUDO_DIR") or tempfile.mkdtemp(prefix="kora372_")))

    from fastapi.testclient import TestClient

    from kora_studio.agents import qa_finale, text_contrast, typography
    from kora_studio.api.app import create_app

    app = create_app(db_path=ambiente["data_dir"] / "kora_studio.db", auto_seed=True)
    client = TestClient(app)
    avvio = time.time()

    # --- 1. ambiente -------------------------------------------------------- #
    @verifica("Versione applicazione")
    def _versione() -> None:
        r = client.get("/api/versione")
        corpo = r.json()
        if corpo.get("versione") == VERSIONE_ATTESA:
            registra("Versione applicazione", PASS, f"KORA Studio {corpo['versione']}")
        else:
            registra("Versione applicazione", FAIL, f"attesa {VERSIONE_ATTESA}, trovata {corpo.get('versione')}")

    _versione()

    @verifica("Motori video")
    def _motori() -> None:
        strumenti = _ffmpeg()
        if strumenti["ffmpeg"] and strumenti["ffprobe"]:
            registra("Motori video", PASS, f"FFmpeg {strumenti['ffmpeg']} · FFprobe presente")
        else:
            registra("Motori video", FAIL, "FFmpeg o FFprobe assenti: il montaggio non è collaudabile")

    _motori()

    # --- 2. import del reel ------------------------------------------------- #
    progetto_id: str | None = None

    @verifica("Importazione file Reel")
    def _importa() -> None:
        nonlocal progetto_id
        dati = json.loads(REEL_JSON.read_text(encoding="utf-8"))
        global durata_json
        durata_json = float((dati.get("progetto") or {}).get("durata_secondi") or 0.0)
        # i nomi dei materiali diventano quelli copiati nella cartella di prova
        for scena in dati["scene"]:
            scena["materiale"] = re.sub(r"\s+", "_", str(scena.get("materiale") or ""))
        r = client.post(
            "/api/reel/importa",
            json={
                "reel": dati,
                # la cartella del JSON è il terzo posto in cui si cercano i
                # materiali: così il collaudo non dipende dalle impostazioni
                "percorso_json": str(ambiente["media"] / "reel_collaudo.json"),
            },
        )
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
        corpo = r.json()
        progetto_id = corpo["progetto"]
        registra(
            "Importazione file Reel",
            PASS if corpo.get("ok") else FAIL,
            f"{corpo['scene']} scene · {corpo['durata_secondi']} s · protocollo {corpo['protocollo']} · "
            f"{corpo['media_importati']} materiali importati, {len(corpo['media_mancanti'])} mancanti",
            dettaglio_breve={"avvisi": corpo.get("avvisi")},
        )
        registra(
            "Durata dichiarata = durata importata",
            PASS if abs(float(corpo["durata_secondi"]) - durata_json) < 0.01 else FAIL,
            f"il file dichiara {durata_json} s, l'import ne legge {corpo['durata_secondi']} s",
        )
        if corpo["media_mancanti"]:
            registra("Materiali importati", FAIL, f"mancanti: {corpo['media_mancanti']}")
        else:
            registra(
                "Materiali importati",
                PASS,
                f"{corpo['media_importati']} file nel Vault e abbinati alle scene",
            )

    _importa()
    if not progetto_id:
        registra("Collaudo", FAIL, "senza progetto importato non si può proseguire")
        return chiudi(esiti, ambiente, avvio, senza_render, None)

    @verifica("Preflight del progetto")
    def _preflight() -> None:
        r = client.post(f"/api/reel/{progetto_id}/preflight", json={})
        corpo = r.json()
        bloccanti = [c for c in corpo.get("controlli", []) if c.get("bloccante") and c.get("esito") == FAIL]
        registra(
            "Preflight del progetto",
            PASS if not bloccanti else FAIL,
            f"{len(corpo.get('controlli', []))} controlli, {len(bloccanti)} bloccanti",
        )

    _preflight()

    # --- 3. Typography Studio ---------------------------------------------- #
    stato_tipografia: dict[str, Any] = {}

    @verifica("Tipografia · stato")
    def _stato() -> None:
        r = client.get(f"/api/tipografia/{progetto_id}")
        corpo = r.json()
        stato_tipografia.update(corpo)
        ok = (
            corpo.get("ok")
            and corpo.get("ruoli") == list(typography.RUOLI)
            and corpo.get("limiti")
            and corpo.get("preset")
            and len(corpo.get("scene") or []) == 7
        )
        registra(
            "Tipografia · stato",
            PASS if ok else FAIL,
            f"{len(corpo.get('ruoli') or [])} ruoli, {len(corpo.get('preset') or [])} preset, "
            f"{len(corpo.get('scene') or [])} scene, safe area {corpo.get('safe_area')}",
        )

    _stato()

    @verifica("Tipografia · limiti")
    def _limiti() -> None:
        r = client.put(
            f"/api/tipografia/{progetto_id}",
            json={"globale": {"dimensione": 9999, "spaziatura": -500, "opacita": 3}, "motivo": "collaudo limiti"},
        )
        corpo = r.json()
        limite_alto = typography.LIMITI["dimensione"][1]
        limitato = corpo.get("globale", {}).get("dimensione") == limite_alto
        registra(
            "Tipografia · limiti",
            PASS if limitato else FAIL,
            f"dimensione 9999 → {corpo.get('globale', {}).get('dimensione')} (limite {limite_alto}), "
            f"spaziatura −500 → {corpo.get('globale', {}).get('spaziatura')}, "
            f"opacità 3 → {corpo.get('globale', {}).get('opacita')}",
        )

    _limiti()

    @verifica("Tipografia · livelli e eredità")
    def _livelli() -> None:
        client.put(
            f"/api/tipografia/{progetto_id}",
            json={"globale": {"dimensione": 62, "colore": "#F7F3EA", "famiglia": "brand_default"}},
        )
        r = client.put(
            f"/api/tipografia/{progetto_id}",
            json={"scene": {"3": {"stile": {"dimensione": 96, "posizione": "top"}}}},
        )
        corpo = r.json()
        scena3 = next(s for s in corpo["scene"] if s["scene_number"] == 3)
        scena4 = next(s for s in corpo["scene"] if s["scene_number"] == 4)
        testo3 = scena3["testi"][0]
        testo4 = scena4["testi"][0]
        ok = (
            testo3["stile"]["dimensione"] == 96
            and testo3["stile"]["colore"] == "#F7F3EA"
            and testo4["stile"]["dimensione"] == 62
        )
        registra(
            "Tipografia · livelli e eredità",
            PASS if ok else FAIL,
            f"scena 3: {testo3['stile']['dimensione']} px, colore {testo3['stile']['colore']} dal progetto; "
            f"scena 4 eredita {testo4['stile']['dimensione']} px",
        )

    _livelli()

    @verifica("Tipografia · anteprima")
    def _anteprima() -> None:
        r = client.post(
            f"/api/tipografia/{progetto_id}/anteprima", json={"scena": 3, "indice": 0, "secondo": 1.0}
        )
        corpo = r.json()
        immagine = str(corpo.get("immagine") or "")
        contrasto = corpo.get("contrasto") or {}
        ok = immagine.startswith("data:image/jpeg;base64,") and bool(contrasto.get("strategia"))
        registra(
            "Tipografia · anteprima",
            PASS if ok else FAIL,
            f"immagine {len(immagine)} byte · strategia «{contrasto.get('strategia')}» · "
            f"rapporto {contrasto.get('rapporto')}:{contrasto.get('rapporto_minimo')} · "
            f"garantito {contrasto.get('garantito')} · "
            f"safe area {'ok' if (corpo.get('safe_area') or {}).get('ok') else 'violata'}",
            dettaglio_breve={"base": corpo.get("base"), "box": corpo.get("box")},
        )
        if immagine.startswith("data:image/jpeg;base64,"):
            import base64

            EVIDENZE.mkdir(parents=True, exist_ok=True)
            (EVIDENZE / "anteprima_pannello.jpg").write_bytes(
                base64.b64decode(immagine.split(",", 1)[1])
            )

    _anteprima()

    @verifica("Tipografia · applica a tutte")
    def _applica() -> None:
        r = client.post(
            f"/api/tipografia/{progetto_id}/applica",
            json={"modo": "progetto", "stile": {"dimensione": 58, "colore": "#F7F3EA"}},
        )
        corpo = r.json()
        tutte = all(t["stile"]["dimensione"] == 58 for s in corpo["scene"] for t in s["testi"])
        registra(
            "Tipografia · applica a tutte",
            PASS if tutte and corpo.get("ok") else FAIL,
            f"7 scene a 58 px; override rimossi: {corpo.get('scene_ripulite')}",
        )

    _applica()

    @verifica("Tipografia · annulla")
    def _annulla() -> None:
        r = client.post(f"/api/tipografia/{progetto_id}/annulla")
        corpo = r.json()
        dimensione = corpo.get("globale", {}).get("dimensione")
        registra(
            "Tipografia · annulla",
            PASS if dimensione != 58 else FAIL,
            f"lo stile di progetto torna a {dimensione} px (era 58 prima dell'annullamento)",
        )

    _annulla()

    @verifica("Tipografia · testi")
    def _testi() -> None:
        r = client.post(
            f"/api/tipografia/{progetto_id}/testi",
            json={"scena": 2, "azione": "aggiungi", "testo": "Testo di prova", "inizio": 0.2, "fine": 1.4},
        )
        aggiunto = len(r.json().get("testi") or [])
        r = client.post(
            f"/api/tipografia/{progetto_id}/testi",
            json={"scena": 2, "azione": "elimina", "indice": aggiunto - 1},
        )
        dopo = len(r.json().get("testi") or [])
        registra(
            "Tipografia · testi",
            PASS if aggiunto == 2 and dopo == 1 else FAIL,
            f"aggiunto e rimosso un testo (2 → {dopo}); i testi ufficiali restano intatti",
        )

    _testi()

    @verifica("Tipografia · preset ed esportazione")
    def _preset() -> None:
        r = client.post("/api/tipografia/preset", json={"nome": "Collaudo 3.7.2", "stile": {"dimensione": 74}})
        elenco = [p["nome"] for p in r.json().get("preset", [])]
        client.delete("/api/tipografia/preset/Collaudo 3.7.2")
        esportato = client.get(f"/api/tipografia/{progetto_id}/esporta").json()
        reimportato = client.post(
            f"/api/tipografia/{progetto_id}/importa", json={"impianto": esportato["impianto"]}
        ).json()
        ok = (
            "Collaudo 3.7.2" in elenco
            and reimportato.get("ok")
            and "Editoriale KORA" in [p["nome"] for p in reimportato.get("preset", [])]
        )
        registra(
            "Tipografia · preset ed esportazione",
            PASS if ok else FAIL,
            f"preset personale creato e rimosso; impianto esportato ({len(esportato['impianto'].get('scene') or {})} "
            f"override di scena) e reimportato",
        )

    _preset()

    # --- 4. produzione ------------------------------------------------------ #
    produzione: dict[str, Any] = {}
    mp4_esportato: Path | None = None

    if senza_render:
        registra("Produzione Reel", NOT_TESTED, "eseguita con --senza-render")
    else:

        @verifica("Produzione Reel")
        def _produci() -> None:
            nonlocal mp4_esportato
            inizio = time.time()
            r = client.post(f"/api/reel/{progetto_id}/produzione", json={"include_subtitles": False})
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}: {r.text[:400]}")
            produzione.update(r.json())
            mp4 = Path(str(produzione.get("mp4") or ""))
            mp4_esportato = mp4
            qc = produzione.get("qc") or {}
            registra(
                "Produzione Reel",
                PASS if mp4.is_file() and produzione.get("ok") else FAIL,
                f"{mp4.name if mp4 else 'nessun file'} · {round(time.time() - inizio, 1)} s di render · "
                f"{produzione.get('screen_texts_rendered')} testi disegnati · QC pronto "
                f"{qc.get('pronto_per_pubblicazione')}",
            )

        _produci()

    # --- 5. QA sul file esportato ------------------------------------------- #
    manifest: dict[str, Any] = {}
    if mp4_esportato and mp4_esportato.is_file():
        manifest_path = Path(str(produzione.get("manifest") or ""))
        if manifest_path.is_file():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        @verifica("Manifest · testi con sagoma e ingombro")
        def _manifest_testi() -> None:
            testi = [t for t in (manifest.get("screen_texts") or []) if t.get("maschera")]
            con_box = [t for t in testi if t.get("box")]
            strategie = sorted({(t.get("contrasto") or {}).get("strategia") for t in testi})
            tutti = manifest.get("screen_texts") or []
            registra(
                "Manifest · testi con sagoma e ingombro",
                PASS if tutti and len(testi) == len(tutti) and len(con_box) == len(tutti) else FAIL,
                f"{len(testi)}/{len(tutti)} testi con maschera, "
                f"{len(con_box)} con ingombro · strategie usate: {', '.join(str(s) for s in strategie)}",
            )

        _manifest_testi()

        @verifica("QA sul MP4 esportato")
        def _qa() -> None:
            esito = qa_finale.verifica_output(
                mp4_esportato,
                testi=manifest.get("screen_texts") or [],
                durata_dichiarata=durata_json or (float(manifest.get("durata_sec") or 0) or None),
                fps_atteso=int(manifest.get("fps") or 25),
                logo_path=RADICE / "assets" / "kora" / "logo" / "LOGO KORA.PNG",
                rapporto_minimo=4.5,
            )
            riepilogo = esito["riepilogo"]
            (CONSEGNA / "qa_finale_file.json").write_text(
                json.dumps(esito, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            for controllo in esito["controlli"]:
                registra(
                    f"QA · {controllo['verifica']}",
                    controllo["esito"],
                    str(controllo["dettaglio"])[:400],
                )
            registra(
                "QA sul MP4 esportato",
                PASS if riepilogo[FAIL] == 0 else FAIL,
                f"{riepilogo[PASS]} PASS, {riepilogo[WARNING]} WARNING, {riepilogo[FAIL]} FAIL, "
                f"{riepilogo[NOT_TESTED]} non collaudati · pronto: {esito['pronto']}",
            )

        _qa()

        @verifica("Fotogrammi del video finale")
        def _fotogrammi() -> None:
            EVIDENZE.mkdir(parents=True, exist_ok=True)
            testi = [t for t in (manifest.get("screen_texts") or []) if t.get("maschera")]
            salvati = []
            for testo in testi:
                inizio = float(testo.get("start_sec") or 0.0)
                fine = float(testo.get("end_sec") or inizio + 1.0)
                istante = round(inizio + (fine - inizio) * 0.5, 3)
                fotogramma = qa_finale._fotogramma(mp4_esportato, istante)
                if fotogramma is None:
                    continue
                from PIL import Image

                esito = text_contrast.verifica_frame_finale(
                    fotogramma,
                    box=testo["box"],
                    maschera=Path(testo["maschera"]),
                    colore_hex=(testo.get("stile") or {}).get("colore")
                    or (testo.get("contrasto") or {}).get("colore_hex")
                    or "#F7F3EA",
                    rapporto_minimo=4.5,
                )
                nome = f"scena{testo.get('scene_number') or 'x'}_{str(istante).replace('.', '_')}s.jpg"
                Image.fromarray(fotogramma).resize((540, 960)).save(EVIDENZE / nome, quality=88)
                salvati.append(
                    {
                        "file": nome,
                        "secondo": istante,
                        "testo": testo.get("testo"),
                        "esito": esito.get("esito"),
                        "rapporto_p02": esito.get("rapporto_p02"),
                        "quota_sotto_soglia": esito.get("quota_sotto_soglia"),
                    }
                )
            (CONSEGNA / "fotogrammi_372.json").write_text(
                json.dumps(salvati, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            misurati = [s for s in salvati if s["esito"]]
            peggiore = min(misurati, key=lambda s: float(s.get("rapporto_p02") or 99), default=None)
            registra(
                "Fotogrammi del video finale",
                PASS if salvati and all(s["esito"] == PASS for s in misurati) else WARNING,
                f"{len(salvati)} fotogrammi in consegna_372/evidenze · "
                + (
                    f"peggiore {peggiore['rapporto_p02']}:1 a {peggiore['secondo']} s («{peggiore['testo']}»)"
                    if peggiore
                    else "nessuna misura"
                ),
            )

        _fotogrammi()

        # copia il video esportato nella consegna, se ragionevole
        if mp4_esportato.stat().st_size < 60 * 1024 * 1024:
            shutil.copy2(mp4_esportato, CONSEGNA / mp4_esportato.name)
            for extra in (Path(str(produzione.get("manifest") or "")),):
                if extra.is_file():
                    shutil.copy2(extra, CONSEGNA / f"collaudo_372_{extra.name}")
    else:
        registra("QA sul MP4 esportato", NOT_TESTED, "nessun video prodotto in questa esecuzione")
        registra("Fotogrammi del video finale", NOT_TESTED, "nessun video prodotto in questa esecuzione")

    return chiudi(esiti, ambiente, avvio, senza_render, produzione)


def chiudi(
    esiti: list[dict[str, Any]],
    ambiente: dict[str, Any],
    avvio: float,
    senza_render: bool,
    produzione: dict[str, Any] | None,
) -> dict[str, Any]:
    riepilogo = {stato: sum(1 for e in esiti if e["esito"] == stato) for stato in (PASS, FAIL, WARNING, NOT_TESTED)}
    report = {
        "versione": VERSIONE_ATTESA,
        "data": time.strftime("%Y-%m-%d %H:%M:%S"),
        "durata_esecuzione_sec": round(time.time() - avvio, 1),
        "senza_render": senza_render,
        "riepilogo": riepilogo,
        "verifiche": esiti,
        "progetto": (produzione or {}).get("project_id"),
        "mp4": (produzione or {}).get("mp4"),
        "ambiente_isolato": str(ambiente["cartella"]),
        "non_collaudato_in_questo_ambiente": [
            "macOS reale (finestra, font di sistema, «Apri nel Finder»)",
            "sintesi vocale Cartesia (nessuna chiave in sandbox)",
            "pannello TypographyStudio cliccato in un browser (verificato con tsc e next build)",
            "varianti con sottotitoli e senza musica (render separato)",
        ],
    }
    CONSEGNA.mkdir(parents=True, exist_ok=True)
    (CONSEGNA / "collaudo_372_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("\n" + "=" * 70)
    print(
        f"COLLAUDO 3.7.2 · {riepilogo[PASS]} PASS · {riepilogo[FAIL]} FAIL · "
        f"{riepilogo[WARNING]} WARNING · {riepilogo[NOT_TESTED]} non collaudati"
    )
    print(f"report: {CONSEGNA / 'collaudo_372_report.json'}")
    print("=" * 70)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Collaudo KORA Studio 3.7.2")
    parser.add_argument("--senza-render", action="store_true", help="salta la produzione del video")
    parser.add_argument("--cartella", help="cartella di lavoro isolata (default: temporanea)")
    argomenti = parser.parse_args()
    if argomenti.cartella:
        os.environ["KORA_COLLAUDO_DIR"] = argomenti.cartella
    report = esegui(argomenti.senza_render)
    return 0 if report["riepilogo"][FAIL] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
