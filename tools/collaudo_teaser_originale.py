#!/usr/bin/env python3
"""Collaudo di ACCETTAZIONE del Teaser 01 «Il Vento» — materiali originali.

Perché esiste
-------------
Il video prodotto il 19/11/2026 (`prj_a9b30ccbb4`) usa **materiali diversi** dal
Reel richiesto: serve come collaudo del motore tipografico, non come test di
accettazione. Questo script fa il test che conta, con i materiali originali e il
JSON di riferimento `KORA_Teaser_01_Il_Vento_v2_FINAL_25s.json`:

    master_01_vela.mp4 · master_02_mare.mp4 · VELA 6.jpeg · VELA 10.jpeg · logo_kora.png

Nella sandbox di audit questi cinque file **non esistono**: il test è BLOCKED e
questo script è il comando da eseguire sul Mac dell'utente, dove i materiali ci
sono. Non inventa nulla: se un materiale manca, si ferma e lo dice.

Uso
---
    python3 tools/collaudo_teaser_originale.py --materiali "/percorso/dei/materiali"

    # senza render (solo import + preflight)
    python3 tools/collaudo_teaser_originale.py --materiali … --senza-render

    # se la firma sonora approvata non è nel Vault ma in un file a parte
    python3 tools/collaudo_teaser_originale.py --materiali … --firma "/percorso/firma.wav"

    # per produrre comunque un video DICHIARATO provvisorio (senza firma)
    python3 tools/collaudo_teaser_originale.py --materiali … --provvisorio

Codici di uscita: 0 = PASS · 2 = materiali mancanti (BLOCKED) · 3 = firma sonora
mancante (BLOCKED) · 4 = collaudo eseguito con FAIL.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

RADICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RADICE))


def _firma_dall_installazione(installazione: Path) -> Path | None:
    """File della firma sonora approvata dentro l'installazione dell'utente."""
    base = installazione / "kora_data" / "brand" / "sonic_signature"
    meta = base / "meta.json"
    if meta.is_file():
        try:
            dati = json.loads(meta.read_text(encoding="utf-8"))
            percorso = Path(str(dati.get("file") or "")).expanduser()
            if percorso.is_file():
                return percorso
        except Exception:
            pass
    for estensione in ("*.wav", "*.mp3", "*.m4a", "*.aiff"):
        trovati = sorted(base.glob(estensione))
        if trovati:
            return trovati[0]
    return None


def trova_installazione(indicata: str = "") -> Path | None:
    """Cartella dell'app installata (dove vive `kora_studio/`).

    Serve perché questo script viene scaricato in /tmp: senza il percorso
    dell'installazione `import kora_studio` fallirebbe.
    """
    candidati = []
    if indicata:
        candidati.append(Path(indicata).expanduser())
    candidati += [
        Path.home() / "Documents" / "Kora Studio Light",
        Path.home() / "Kora Studio Light",
        Path.home() / "Desktop" / "Kora Studio Light",
        Path("/Applications/Kora Studio Light"),
        RADICE,
    ]
    for cand in candidati:
        if (cand / "kora_studio" / "api" / "app.py").is_file():
            return cand.resolve()
    return None

VERSIONE_ATTESA = "3.7.2"
NOME_JSON = "KORA_Teaser_01_Il_Vento_v2_FINAL_25s.json"
JSON_RIFERIMENTO = RADICE / "consegna_371" / NOME_JSON
MATERIALI_RICHIESTI = [
    "master_01_vela.mp4",
    "master_02_mare.mp4",
    "VELA 6.jpeg",
    "VELA 10.jpeg",
    "logo_kora.png",
]
DURATA_ATTESA = 25.0
SCENE_ATTESE = 7
OUTRO_ATTESO = 5.0


def _esito(voce: str, esito: str, dettaglio: str) -> dict[str, str]:
    colore = {"PASS": "\033[32m", "FAIL": "\033[31m", "WARN": "\033[33m", "BLOCKED": "\033[35m"}.get(esito, "")
    print(f"   {colore}{esito:7}\033[0m {voce}" + (f" · {dettaglio}" if dettaglio else ""))
    return {"voce": voce, "esito": esito, "dettaglio": dettaglio}


def materiali_presenti(cartella: Path) -> tuple[list[Path], list[str]]:
    trovati, mancanti = [], []
    for nome in MATERIALI_RICHIESTI:
        percorso = cartella / nome
        if percorso.is_file():
            trovati.append(percorso)
        else:
            mancanti.append(nome)
    return trovati, mancanti


def main() -> int:
    parser = argparse.ArgumentParser(description="Collaudo di accettazione del Teaser 01 originale")
    parser.add_argument("--installazione", default="",
                        help="cartella dell'app installata (default: ricerca automatica)")
    parser.add_argument("--materiali", required=True, help="cartella con i 5 materiali originali")
    parser.add_argument("--json", default=str(JSON_RIFERIMENTO), help="JSON di riferimento")
    parser.add_argument("--firma", default="", help="file della firma sonora approvata (se non è nel Vault)")
    parser.add_argument("--senza-render", action="store_true", help="solo import e preflight")
    parser.add_argument("--provvisorio", action="store_true", help="rende anche senza firma e dichiara il video provvisorio")
    parser.add_argument("--uscita", default="", help="cartella dove scrivere report e video")
    args = parser.parse_args()

    cartella_materiali = Path(args.materiali).expanduser().resolve()
    json_rif = Path(args.json).expanduser().resolve()
    uscita = Path(args.uscita).expanduser().resolve() if args.uscita else Path(tempfile.mkdtemp(prefix="kora_teaser_originale_"))
    uscita.mkdir(parents=True, exist_ok=True)

    print("\nKORA Studio — collaudo di accettazione del Teaser 01 «Il Vento»")
    print(f"   materiali: {cartella_materiali}")
    print(f"   JSON:      {json_rif}")
    print(f"   uscita:    {uscita}")

    installazione = trova_installazione(args.installazione)
    if installazione is None:
        print("   \033[31mBLOCKED\033[0m non trovo l'applicazione KORA Studio Light")
        print("   indica la cartella: --installazione \"/percorso/Kora Studio Light\"\n")
        return 2
    sys.path.insert(0, str(installazione))
    print(f"   app:       {installazione}\n")

    voci: list[dict[str, str]] = []

    # la cartella dati va decisa PRIMA di importare kora_studio: config.DATA_DIR
    # viene calcolata all'import e il Vault (quindi la firma) vive lì
    data_dir = uscita / "kora_data"
    data_dir.mkdir(parents=True, exist_ok=True)
    import os

    os.environ["KORA_DATA_DIR"] = str(data_dir)

    # ----------------------------------------------------------- 0. prerequisiti
    if not json_rif.is_file():
        print(f"   \033[31mBLOCKED\033[0m JSON di riferimento assente: {json_rif}")
        print("   Serve il JSON originale su cui è stata fatta l'accettazione.\n")
        return 2
    dati = json.loads(json_rif.read_text(encoding="utf-8"))
    voci.append(_esito("JSON di riferimento", "PASS", json_rif.name))

    scene = dati.get("scene") or []
    durata = float(sum(float(s.get("durata_secondi") or 0) for s in scene))
    ok_scene = len(scene) == SCENE_ATTESE
    ok_durata = abs(durata - DURATA_ATTESA) < 0.01
    voci.append(_esito("7 scene", "PASS" if ok_scene else "FAIL", f"{len(scene)} scene"))
    voci.append(_esito("25 secondi", "PASS" if ok_durata else "FAIL", f"{durata:g} s"))
    outro = float(scene[-1].get("durata_secondi") or 0) if scene else 0.0
    voci.append(_esito("Outro da 5 secondi", "PASS" if abs(outro - OUTRO_ATTESO) < 0.01 else "FAIL", f"{outro:g} s"))
    firma = (dati.get("audio") or {}).get("firma_vocale") or {}
    attiva = bool(firma.get("abilitata")) and bool(firma.get("usa_asset_approvato", True))
    voci.append(_esito("Firma sonora attiva nel JSON", "PASS" if attiva else "FAIL",
                       f"abilitata={firma.get('abilitata')} · asset approvato={firma.get('usa_asset_approvato')}"))
    voiceover = (dati.get("progetto") or {}).get("voiceover_abilitato")
    voci.append(_esito("Voiceover narrativo disabilitato", "PASS" if voiceover is False else "FAIL", f"voiceover_abilitato={voiceover}"))

    # ------------------------------------------------------------- 1. materiali
    _, mancanti = materiali_presenti(cartella_materiali)
    if mancanti:
        voci.append(_esito("Materiali originali", "BLOCKED", f"mancano {len(mancanti)}: {', '.join(mancanti)}"))
        print("\n   Test BLOCKED: senza i materiali originali non esiste accettazione.")
        print(f"   Cerca questi file nella cartella indicata ({cartella_materiali}):")
        for nome in mancanti:
            print(f"     · {nome}")
        print("\n   Quando ci sono tutti, rilancia lo stesso comando.\n")
        _scrivi_report(uscita, voci, provvisorio=False, bloccato=True)
        return 2
    voci.append(_esito("Materiali originali", "PASS", ", ".join(MATERIALI_RICHIESTI)))

    # ---------------------------------------------------------------- 2. firma
    # 3.7.5.3 (Fase 0-ter) — il collaudo usa una **firma di libreria**, non un
    # `carica_esterno` sull'asset ufficiale: la copia entra nella libreria del brand
    # di collaudo (hash calcolato dal file), viene approvata e resa predefinita, e il
    # JSON del Reel la sceglie per id. L'asset istituzionale non viene toccato e
    # nessun percorso è aggirato: il render risolve l'entry come per un progetto vero.
    from kora_studio.agents import signature_library

    brand_dir = data_dir / "brand"
    firma_pronta = False

    def _firma_in_libreria(sorgente: Path, origine: str) -> dict[str, Any] | None:
        registrata = signature_library.registra_importazione(
            sorgente,
            base=brand_dir,
            nome=f"collaudo teaser ({origine})",
            testo=str(firma.get("testo") or ""),
            approvata=True,
        )
        if not registrata.get("ok"):
            voci.append(_esito("Firma in libreria", "FAIL", str(registrata.get("motivo"))))
            return None
        voce = registrata["firma"]
        signature_library.imposta_predefinita(voce["id"], base=brand_dir)
        return voce

    sorgente_firma: Path | None = None
    origine_firma = ""
    if args.firma:
        candidata = Path(args.firma).expanduser().resolve()
        if not candidata.is_file():
            voci.append(_esito("Firma sonora", "BLOCKED", f"file non trovato: {candidata}"))
            _scrivi_report(uscita, voci, provvisorio=True, bloccato=True)
            return 3
        sorgente_firma, origine_firma = candidata, "file indicato"
    else:
        # la firma approvata vive nell'installazione dell'utente: questo script lavora in
        # una cartella dati temporanea, quindi la si prende da lì. Il file originale non
        # viene spostato né modificato: se ne carica una copia per il collaudo.
        sorgente_firma = _firma_dall_installazione(installazione)
        origine_firma = "installazione"

    if sorgente_firma is not None:
        voce_libreria = _firma_in_libreria(sorgente_firma, origine_firma)
        if voce_libreria is not None:
            firma_pronta = True
            dati.setdefault("audio", {})["firma_vocale"] = {
                **firma,
                "abilitata": True,
                "stato": "attiva",
                "usa_asset_approvato": True,
                "firma_id": voce_libreria["id"],
            }
            voci.append(
                _esito(
                    "Firma sonora in libreria",
                    "PASS",
                    f"{voce_libreria['id']} · {sorgente_firma.name} · "
                    f"{voce_libreria.get('durata_sec')} s · sha256 {str(voce_libreria.get('sha256'))[:12]}… "
                    f"({origine_firma})",
                )
            )
            voci.append(
                _esito(
                    "Asset istituzionale",
                    "PASS",
                    "non toccato: il collaudo monta una copia registrata in libreria",
                )
            )

    if not firma_pronta:
        if args.provvisorio:
            voci.append(_esito("Firma sonora", "WARN", "assente: il video sarà dichiarato PROVVISORIO"))
        else:
            voci.append(_esito("Firma sonora", "BLOCKED", "nessun asset approvato nell'installazione"))
            print("\n   Test BLOCKED: il mandato chiede la firma attiva e montata.")
            print("   Carica/approva la firma nel pannello, oppure rilancia con --provvisorio")
            print("   per un video dichiarato provvisorio (non accettabile come definitivo).\n")
            _scrivi_report(uscita, voci, provvisorio=True, bloccato=True)
            return 3

    # --------------------------------------------------------- 3. import e render
    from fastapi.testclient import TestClient

    from kora_studio.agents import qa_finale
    from kora_studio.api.app import create_app

    app = create_app(db_path=data_dir / "kora_studio.db", auto_seed=True)
    client = TestClient(app)

    versione = client.get("/api/versione").json().get("versione")
    voci.append(_esito("Versione applicazione", "PASS" if versione == VERSIONE_ATTESA else "FAIL", f"{versione}"))

    # i materiali si copiano accanto al JSON: è lì che l'importatore li cerca
    for nome in MATERIALI_RICHIESTI:
        shutil.copy2(cartella_materiali / nome, uscita / nome)
    json_copia = uscita / NOME_JSON
    json_copia.write_text(json.dumps(dati, ensure_ascii=False, indent=2), encoding="utf-8")

    risposta = client.post("/api/reel/importa", json={"reel": dati, "percorso_json": str(json_copia)})
    if risposta.status_code != 200:
        voci.append(_esito("Import del Reel", "FAIL", f"HTTP {risposta.status_code}: {risposta.text[:200]}"))
        _scrivi_report(uscita, voci, provvisorio=args.provvisorio, bloccato=False)
        return 4
    corpo = risposta.json()
    progetto_id = corpo["progetto"]
    voci.append(_esito("Import del Reel", "PASS",
                       f"{corpo['scene']} scene · {corpo['durata_secondi']} s · {corpo['media_importati']} materiali"))
    if corpo.get("media_mancanti"):
        voci.append(_esito("Abbinamento materiali", "FAIL", str(corpo["media_mancanti"])))

    preflight = client.post(f"/api/reel/{progetto_id}/preflight", json={}).json()
    bloccanti = [c for c in preflight.get("controlli", []) if c.get("bloccante") and c.get("esito") == "FAIL"]
    voci.append(_esito("Preflight", "PASS" if not bloccanti else "FAIL",
                       f"{len(preflight.get('controlli', []))} controlli, {len(bloccanti)} bloccanti"))

    if args.senza_render:
        voci.append(_esito("Render", "WARN", "saltato (--senza-render)"))
        _scrivi_report(uscita, voci, provvisorio=True, bloccato=False)
        return 0 if not bloccanti else 4

    avvio = time.time()
    render = client.post(f"/api/reel/{progetto_id}/produzione", json={"include_subtitles": False})
    if render.status_code != 200:
        voci.append(_esito("Render", "FAIL", f"HTTP {render.status_code}: {render.text[:200]}"))
        _scrivi_report(uscita, voci, provvisorio=args.provvisorio, bloccato=False)
        return 4
    corpo_render = render.json()
    mp4 = Path(str(corpo_render.get("mp4") or corpo_render.get("output") or ""))
    voci.append(_esito("Render", "PASS" if mp4.is_file() else "FAIL",
                       f"{round(time.time() - avvio, 1)} s · {mp4.name}"))

    if mp4.is_file():
        # il QA vero è quello calcolato dalla produzione, che conosce testi, logo,
        # durata, fps e firma: rilanciare verifica_output(mp4) senza argomenti
        # produceva «5/7 · pronto=False» e «firma non richiesta» anche su un video
        # perfetto. Si usa quello, e solo in mancanza si ricade sul controllo nudo.
        qa = (corpo_render or {}).get("qa_finale") or {}
        if not qa.get("controlli"):
            qa = qa_finale.verifica_output(mp4)
        else:
            qc = (corpo_render or {}).get("qc") or {}
            firma_reso = (corpo_render or {}).get("firma") or {}
            voci.append(_esito("QC di piano", "PASS" if qc.get("pronto_per_pubblicazione") else "FAIL",
                               f"{len(qc.get('controlli') or [])} controlli"))
            voci.append(_esito(
                "Firma sonora nel video",
                "PASS" if firma_reso.get("montata") else "FAIL",
                f"montata={firma_reso.get('montata')} · a {firma_reso.get('start_sec')} s · "
                f"durata {firma_reso.get('durata_sec')} s · riuso={firma_reso.get('riuso')} · "
                f"chiamate API={firma_reso.get('chiamate_api')}"
                + (f" · motivo: {firma_reso.get('motivo')}" if firma_reso.get("motivo") else ""),
            ))
        voci.append(_esito("QA sul video esportato", "PASS" if qa.get("pronto") else "FAIL",
                           f"{sum(1 for c in qa.get('controlli', []) if c.get('esito') == 'PASS')}/"
                           f"{len(qa.get('controlli', []))} controlli · pronto={qa.get('pronto')}"))
        (uscita / "qa_finale_file.json").write_text(json.dumps(qa, ensure_ascii=False, indent=2), encoding="utf-8")
        for controllo in qa.get("controlli") or []:
            if controllo.get("esito") != "PASS":
                voci.append(_esito(f"QA · {controllo.get('verifica')}", controllo.get("esito") or "?",
                                   str(controllo.get("dettaglio") or "")[:200]))
        firma_montata = (qa.get("rilevazioni") or {}).get("firma_sonora") or qa.get("firma_sonora")
        if firma_montata is not None:
            voci.append(_esito("Firma sonora nel video", "PASS" if firma_montata else "FAIL", str(firma_montata)))

    provvisorio = bool(args.provvisorio)
    _scrivi_report(uscita, voci, provvisorio=provvisorio, bloccato=False)
    fail = sum(1 for v in voci if v["esito"] == "FAIL")
    print(f"\n   Report: {uscita / 'esito_collaudo_teaser_originale.json'}")
    print(f"   {'PASS' if not fail else 'FAIL'}: {len([v for v in voci if v['esito'] == 'PASS'])} PASS · {fail} FAIL"
          + (" · VIDEO PROVVISORIO (firma non montata)" if provvisorio else ""))
    return 0 if not fail else 4


def _scrivi_report(uscita: Path, voci: list[dict[str, str]], *, provvisorio: bool, bloccato: bool) -> None:
    report = {
        "collaudo": "Teaser 01 «Il Vento» — materiali originali",
        "data": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "bloccato": bloccato,
        "provvisorio": provvisorio,
        "voci": voci,
        "conteggi": {
            "pass": sum(1 for v in voci if v["esito"] == "PASS"),
            "fail": sum(1 for v in voci if v["esito"] == "FAIL"),
            "warn": sum(1 for v in voci if v["esito"] == "WARN"),
            "blocked": sum(1 for v in voci if v["esito"] == "BLOCKED"),
        },
    }
    (uscita / "esito_collaudo_teaser_originale.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    raise SystemExit(main())
