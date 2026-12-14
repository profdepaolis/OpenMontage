#!/usr/bin/env python3
"""Diagnosi NON distruttiva della firma sonora di KORA Studio Light.

Cosa fa, e cosa non fa
======================
Legge soltanto file locali: non chiama Cartesia, non chiama nessuna API, non
genera audio, non modifica, non sposta e non cancella nulla dentro
`kora_data`. L'unica scrittura avviene nella cartella di uscita
(predefinita `~/Desktop/KORA_DIAGNOSI_FIRMA_<data>`), dove finiscono il report
e una **copia** dell'asset attuale.

Cosa risponde
=============
1. Qual è l'asset vocale approvato, dove sta, quanto dura, che impronta SHA-256 ha.
2. Con quali parametri è stato generato: testo, profilo, Voice ID, modello,
   velocità, emozione, impronta dei parametri, data.
3. Se i parametri di oggi (`identita_sonora.json` + Voice ID risolto) corrispondono
   a quelli con cui l'asset è stato generato: se non corrispondono, il Reel
   rigenererebbe la firma, e va detto prima di montarla.
4. Se il Reel in esame usa **lo stesso** asset (`firma_vocale` del progetto) o ne
   prevede uno diverso.
5. Se la firma può sovrapporsi al voiceover dell'ultima scena (stessa finestra
   temporale, stessa posizione `outro`).
6. Esporta: copia dell'asset attuale e, se `ffmpeg` è disponibile, il segmento
   audio finale del video del Reel precedente, per l'ascolto a confronto.

Codici di uscita
================
0 = diagnosi prodotta, asset presente
2 = nessun asset approvato (nulla da diagnosticare)
3 = asset presente ma non approvato
4 = errore di lettura della cartella di lavoro
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ESTENSIONI_AUDIO = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus"}
CARTELLE_CANDIDATE = [
    "Documents/Kora Studio Light",
    "Documenti/Kora Studio Light",
    "Desktop/Kora Studio Light",
    "Applications/Kora Studio Light",
]


# --------------------------------------------------------------------- utilità
def sha256(percorso: Path) -> str:
    h = hashlib.sha256()
    with percorso.open("rb") as fh:
        for blocco in iter(lambda: fh.read(1 << 20), b""):
            h.update(blocco)
    return h.hexdigest()


def leggi_json(percorso: Path) -> dict:
    try:
        return json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def durata_ffprobe(percorso: Path) -> float | None:
    """Durata reale del file, se ffprobe c'è. Nessuna rete, solo locale."""
    exe = shutil.which("ffprobe")
    if not exe or not percorso.is_file():
        return None
    try:
        out = subprocess.run(
            [exe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(percorso)],
            capture_output=True, text=True, timeout=30,
        )
        return round(float(out.stdout.strip()), 3)
    except Exception:
        return None


def info_audio(percorso: Path) -> dict:
    exe = shutil.which("ffprobe")
    dati = {"codec": None, "sample_rate": None, "canali": None}
    if not exe or not percorso.is_file():
        return dati
    try:
        out = subprocess.run(
            [exe, "-v", "error", "-select_streams", "a:0", "-show_entries",
             "stream=codec_name,sample_rate,channels", "-of", "json", str(percorso)],
            capture_output=True, text=True, timeout=30,
        )
        stream = (json.loads(out.stdout or "{}").get("streams") or [{}])[0]
        dati["codec"] = stream.get("codec_name")
        dati["sample_rate"] = stream.get("sample_rate")
        dati["canali"] = stream.get("channels")
    except Exception:
        pass
    return dati


def trova_installazione(esplicita: str | None) -> Path | None:
    if esplicita:
        p = Path(esplicita).expanduser()
        return p if p.is_dir() else None
    home = Path.home()
    for rel in CARTELLE_CANDIDATE:
        p = home / rel
        if (p / "kora_studio").is_dir():
            return p
    return None


def risolvi_voice_id(profilo: str) -> dict:
    """Usa la STESSA funzione dell'applicazione, senza rete.

    Se l'import non riesce (ambiente Python diverso) lo dichiara invece di
    inventare un Voice ID.
    """
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from kora_studio.agents import sonic_signature  # noqa: WPS433

        return dict(sonic_signature.risolvi_profilo(profilo))
    except Exception as exc:  # pragma: no cover - dipende dall'ambiente
        return {"profilo": profilo, "voice_id": "", "origine": "motore non importabile", "motivo": str(exc), "errore": True}


def firma_dal_reel(progetto: dict) -> dict:
    """La configurazione `firma_vocale` del progetto, come la legge il motore.

    Nei progetti KORA sta in `audio.firma_vocale`; in altri formati può stare in
    radice o sotto `reel_spec`. Le tre posizioni sono quelle reali, non inventate.
    """
    if not isinstance(progetto, dict):
        return {}
    audio = progetto.get("audio")
    if isinstance(audio, dict) and isinstance(audio.get("firma_vocale"), dict):
        return audio["firma_vocale"]
    for chiave in ("firma_vocale", "sonic_signature", "firma_sonora"):
        valore = progetto.get(chiave)
        if isinstance(valore, dict):
            return valore
    reel = progetto.get("reel_spec")
    if isinstance(reel, dict) and isinstance(reel.get("firma_vocale"), dict):
        return reel["firma_vocale"]
    return {}


def voce_attiva_nella_scena(scena: dict) -> tuple[bool, str]:
    """C'è voce in questa scena? E con quale testo?

    Il motore scrive `voiceover_abilitato` (booleano) e, quando c'è, il testo in
    `voiceover_testo`/`voce`. Guardiamo entrambi: il booleano da solo non dice
    quanto dura, il testo da solo non dice se la voce è accesa.
    """
    testo = testo_voce_scena(scena)
    attivo = scena.get("voiceover_abilitato")
    if isinstance(attivo, bool):
        return (attivo or bool(testo)), testo
    return bool(testo), testo


def scene_del_reel(progetto: dict) -> list:
    for chiave in ("scene", "scenes"):
        valore = progetto.get(chiave)
        if isinstance(valore, list):
            return valore
    reel = progetto.get("reel_spec")
    if isinstance(reel, dict):
        for chiave in ("scene", "scenes"):
            if isinstance(reel.get(chiave), list):
                return reel[chiave]
    return []


def testo_voce_scena(scena: dict) -> str:
    for chiave in ("voce", "voiceover", "voce_testo", "narrazione", "voce_off"):
        valore = scena.get(chiave)
        if isinstance(valore, str) and valore.strip():
            return valore.strip()
        if isinstance(valore, dict):
            for k2 in ("testo", "text", "contenuto"):
                if isinstance(valore.get(k2), str) and valore[k2].strip():
                    return valore[k2].strip()
    return ""


# ----------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser(description="Diagnosi non distruttiva della firma sonora KORA")
    ap.add_argument("--cartella", help="cartella dell'installazione (default: ricerca automatica)")
    ap.add_argument("--dati", help="cartella dei dati (default: <cartella>/kora_data)")
    ap.add_argument("--reel", help="JSON del Reel in esame (per il confronto)")
    ap.add_argument("--video", help="MP4 del Reel precedente (per estrarre il segmento finale)")
    ap.add_argument("--uscita", help="cartella di uscita del report (default: ~/Desktop/KORA_DIAGNOSI_FIRMA_<data>)")
    ap.add_argument("--senza-esporta", action="store_true", help="solo report, nessuna copia audio")
    args = ap.parse_args()

    installazione = trova_installazione(args.cartella)
    dati = Path(args.dati).expanduser() if args.dati else (installazione / "kora_data" if installazione else Path.home() / "kora_data")
    uscita = Path(args.uscita).expanduser() if args.uscita else Path.home() / "Desktop" / f"KORA_DIAGNOSI_FIRMA_{datetime.now():%Y%m%d-%H%M}"
    if not dati.is_dir():
        print(f"cartella dati non trovata: {dati}", file=sys.stderr)
        print("indicala con --dati \"/percorso/kora_data\" oppure --cartella \"/percorso/Kora Studio Light\"", file=sys.stderr)
        return 4

    uscita.mkdir(parents=True, exist_ok=True)
    brand = dati / "brand"
    libreria = brand / "sonic_signature"
    meta = leggi_json(libreria / "meta.json")
    config = leggi_json(brand / "identita_sonora.json")

    report: dict = {
        "generato_il": datetime.now().isoformat(timespec="seconds"),
        "installazione": str(installazione) if installazione else None,
        "cartella_dati": str(dati),
        "cartella_uscita": str(uscita),
        "chiamate_api_effettuate": 0,
        "modifiche_a_kora_data": 0,
        "asset": {},
        "parametri_asset": {},
        "configurazione_attuale": {},
        "coerenza": {},
        "reel": {},
        "sovrapposizione_voiceover": {},
        "esportazioni": {},
        "conclusioni": [],
    }

    asset = Path(str(meta.get("file") or "")) if meta else None
    if asset is None or not asset.is_file():
        # l'asset potrebbe essere nella libreria con un nome canonico
        candidati = [p for p in libreria.glob("kora_sonic_signature.*") if p.suffix.lower() in ESTENSIONI_AUDIO]
        asset = candidati[0] if candidati else None

    if asset is None or not asset.is_file():
        report["conclusioni"].append(
            "Nessun asset della firma sonora presente: non c'è nulla da diagnosticare (il Reel non può montarla)."
        )
        (uscita / "diagnosi_firma_sonora.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"NESSUNA FIRMA · report: {uscita / 'diagnosi_firma_sonora.json'}")
        return 2

    durata_meta = meta.get("durata_sec")
    durata_reale = durata_ffprobe(asset)
    report["asset"] = {
        "percorso": str(asset),
        "file": asset.name,
        "formato": asset.suffix.lower().lstrip("."),
        "byte": asset.stat().st_size,
        "sha256": sha256(asset),
        "modificato_il": datetime.fromtimestamp(asset.stat().st_mtime).isoformat(timespec="seconds"),
        "durata_sec_meta": durata_meta,
        "durata_sec_misurata": durata_reale,
        "approvato": bool(meta.get("approvato")),
        "audio": info_audio(asset),
    }
    report["parametri_asset"] = {
        "testo": meta.get("testo"),
        "profilo": meta.get("profilo"),
        "voice_id": meta.get("voice_id"),
        "modello": meta.get("modello"),
        "velocita": meta.get("velocita"),
        "emozione": meta.get("emozione"),
        "impronta_parametri": meta.get("impronta"),
        "generato_il": meta.get("generato_il"),
        "da_cache": meta.get("da_cache"),
    }

    profilo_ora = str(config.get("profilo") or meta.get("profilo") or "brando")
    risoluzione = risolvi_voice_id(profilo_ora)
    report["configurazione_attuale"] = {
        "file": str(brand / "identita_sonora.json"),
        "esiste": (brand / "identita_sonora.json").is_file(),
        "abilitata": config.get("abilitata"),
        "profilo": profilo_ora,
        "testo": config.get("testo"),
        "usa_asset_approvato": config.get("usa_asset_approvato"),
        "posizione": config.get("posizione"),
        "volume": config.get("volume"),
        "ducking_musica": config.get("ducking_musica"),
        "ingresso_secondi": config.get("ingresso_secondi"),
        "dissolvenza_musica_sec": config.get("dissolvenza_musica_sec"),
        "velocita": config.get("velocita"),
        "emozione": config.get("emozione"),
        "voice_id_risolto_ora": risoluzione.get("voice_id"),
        "origine_voice_id": risoluzione.get("origine"),
        "modello_ora": risoluzione.get("modello"),
    }

    # coerenza fra parametri attuali e impronta con cui l'asset è nato
    coerente = None
    impronta_ora = None
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from kora_studio.agents import sonic_signature

        cfg_norm = sonic_signature.normalizza_config(config)
        impronta_ora = sonic_signature.impronta(
            cfg_norm, voice_id=str(risoluzione.get("voice_id") or ""), modello=str(risoluzione.get("modello") or "")
        )
        coerente = bool(meta.get("impronta")) and impronta_ora == meta.get("impronta")
    except Exception as exc:
        report["coerenza"]["errore"] = str(exc)
    report["coerenza"].update({
        "impronta_oggi": impronta_ora,
        "impronta_asset": meta.get("impronta"),
        "coerente": coerente,
        "nota": "se non è coerente, il prossimo Reel rigenererebbe la firma invece di riusare l'asset",
    })
    if coerente is None and "errore" in report["coerenza"]:
        report["coerenza"]["perche"] = (
            "impronta non calcolabile in questo ambiente: il motore KORA non è importabile "
            "(mancano le sue dipendenze Python). Sul Mac, con l'installazione funzionante, il calcolo riesce."
        )

    # confronto con il Reel
    if args.reel:
        reel_path = Path(args.reel).expanduser()
        progetto = leggi_json(reel_path)
        firma_reel = firma_dal_reel(progetto)
        scene = scene_del_reel(progetto)
        ultima = scene[-1] if scene else {}
        voce_attiva, testo_ultima = voce_attiva_nella_scena(ultima)
        report["reel"] = {
            "file": str(reel_path),
            "letto": bool(progetto),
            "scene": len(scene),
            "firma_vocale_nel_reel": firma_reel,
            "usa_asset_approvato": firma_reel.get("usa_asset_approvato"),
            "posizione": firma_reel.get("posizione"),
            "testo_richiesto": firma_reel.get("testo"),
            "voice_id_richiesto": firma_reel.get("voice_id"),
            "stesso_testo": (firma_reel.get("testo") or "").strip() == (meta.get("testo") or "").strip() or None,
            "voce_ultima_scena": (testo_ultima[:200] or None),
            "voiceover_abilitato_ultima_scena": ultima.get("voiceover_abilitato"),
        }
        # sovrapposizione: firma in outro + voce nell'ultima scena
        posizione = str(firma_reel.get("posizione") or config.get("posizione") or "outro")
        sovrapposizione = {
            "posizione_firma": posizione,
            "ultima_scena_ha_voce": bool(voce_attiva),
            "rischio": None,
            "spiegazione": "",
        }
        if voce_attiva and posizione in ("outro", "fine"):
            sovrapposizione["rischio"] = "possibile"
            sovrapposizione["spiegazione"] = (
                "la firma è montata in coda (outro) e l'ultima scena contiene una voce: "
                "se le due si sovrappongono in tempo, la pronuncia sembra sbagliata anche quando l'asset è corretto"
            )
        elif voce_attiva:
            sovrapposizione["rischio"] = "basso"
            sovrapposizione["spiegazione"] = "l'ultima scena ha una voce, ma la firma non è in coda"
        else:
            sovrapposizione["rischio"] = "basso"
            sovrapposizione["spiegazione"] = "nessuna voce nell'ultima scena: la firma suona da sola"
        durata_ultima = ultima.get("durata") or ultima.get("durata_secondi")
        sovrapposizione["durata_ultima_scena_sec"] = durata_ultima
        sovrapposizione["durata_firma_sec"] = durata_reale or durata_meta
        report["sovrapposizione_voiceover"] = sovrapposizione

    # esportazioni (copie, mai spostamenti)
    if not args.senza_esporta:
        copia = uscita / f"firma_attuale{asset.suffix.lower()}"
        try:
            shutil.copy2(asset, copia)
            report["esportazioni"]["firma_attuale"] = {"percorso": str(copia), "sha256": sha256(copia)}
        except OSError as exc:
            report["esportazioni"]["errore_copia_firma"] = str(exc)
        if args.video:
            video = Path(args.video).expanduser()
            ffmpeg = shutil.which("ffmpeg")
            durata_video = durata_ffprobe(video) if video.is_file() else None
            report["esportazioni"]["video_reel"] = {"percorso": str(video), "esiste": video.is_file(), "durata_sec": durata_video}
            if ffmpeg and video.is_file() and durata_video:
                coda = float(durata_reale or durata_meta or 3.0) + 3.0
                inizio = max(0.0, durata_video - coda)
                segmento = uscita / "segmento_finale_reel.wav"
                comando = [
                    ffmpeg, "-y", "-v", "error", "-ss", f"{inizio:.3f}", "-i", str(video),
                    "-vn", "-ac", "1", "-ar", "44100", str(segmento),
                ]
                try:
                    subprocess.run(comando, check=True, timeout=120)
                    report["esportazioni"]["segmento_finale_reel"] = {
                        "percorso": str(segmento),
                        "da_secondo": round(inizio, 3),
                        "a_secondo": round(durata_video, 3),
                        "sha256": sha256(segmento),
                    }
                except Exception as exc:
                    report["esportazioni"]["errore_segmento"] = str(exc)
            elif not ffmpeg:
                report["esportazioni"]["errore_segmento"] = "ffmpeg non disponibile"

    # conclusioni leggibili
    if not meta.get("approvato"):
        report["conclusioni"].append("L'asset esiste ma NON è approvato: il motore non lo monterà come firma definitiva.")
    if report["coerenza"].get("coerente") is False:
        report["conclusioni"].append(
            "I parametri attuali non corrispondono all'impronta dell'asset: il prossimo Reel lo rigenererebbe"
            " (una chiamata Cartesia) invece di riusarlo."
        )
    if report["coerenza"].get("coerente") is True:
        report["conclusioni"].append("Parametri coerenti: il Reel riusa l'asset esistente, senza chiamate.")
    voice_asset = str(meta.get("voice_id") or "")
    voice_ora = str(risoluzione.get("voice_id") or "")
    if not voice_ora and voice_asset:
        report["configurazione_attuale"]["voice_id_risolto_ora"] = f"{voice_asset} (dall'asset: risoluzione del profilo non disponibile qui)"
        voice_ora = voice_asset
    if voice_asset and voice_ora and voice_asset != voice_ora:
        report["conclusioni"].append(
            f"Voice ID diverso: asset generato con {voice_asset[:8]}…, profilo «{profilo_ora}» oggi risolve {voice_ora[:8]}…"
        )
    if not meta.get("voice_id"):
        report["conclusioni"].append("L'asset non dichiara un Voice ID (probabile caricamento esterno).")
    if report.get("sovrapposizione_voiceover", {}).get("rischio") == "possibile":
        report["conclusioni"].append("Possibile sovrapposizione con il voiceover dell'ultima scena: da ascoltare nel segmento esportato.")

    json_path = uscita / "diagnosi_firma_sonora.json"
    md_path = uscita / "DIAGNOSI_FIRMA_SONORA.md"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    righe = [
        "# Diagnosi della firma sonora — KORA Studio Light",
        "",
        f"Generata: {report['generato_il']} · chiamate API: **0** · modifiche a `kora_data`: **0**",
        "",
        "## Asset attualmente approvato",
        "",
    ]
    a = report["asset"]
    righe += [
        f"- **Percorso**: `{a['percorso']}`",
        f"- **Formato**: {a['formato']} · {a['byte']} byte · approvato: **{'sì' if a['approvato'] else 'no'}**",
        f"- **Durata**: {a['durata_sec_misurata'] if a['durata_sec_misurata'] is not None else a['durata_sec_meta']} s (misurata con ffprobe) · {a['durata_sec_meta']} s (dichiarata nel meta)",
        f"- **SHA-256**: `{a['sha256']}`",
        f"- **Modificato**: {a['modificato_il']}",
        "",
        "## Parametri con cui è stato generato",
        "",
    ]
    for chiave, etichetta in [
        ("testo", "Testo"), ("profilo", "Profilo"), ("voice_id", "Voice ID"), ("modello", "Modello"),
        ("velocita", "Velocità"), ("emozione", "Emozione"), ("impronta_parametri", "Impronta parametri"),
        ("generato_il", "Generato il"),
    ]:
        righe.append(f"- **{etichetta}**: {report['parametri_asset'].get(chiave) or '—'}")
    righe += ["", "## Configurazione di oggi", ""]
    c = report["configurazione_attuale"]
    for chiave, etichetta in [
        ("abilitata", "Firma abilitata"), ("profilo", "Profilo"), ("testo", "Testo"),
        ("posizione", "Posizione"), ("volume", "Volume"), ("ducking_musica", "Ducking musica"),
        ("usa_asset_approvato", "Usa asset approvato"), ("voice_id_risolto_ora", "Voice ID risolto ora"),
        ("origine_voice_id", "Origine del Voice ID"), ("modello_ora", "Modello"),
    ]:
        righe.append(f"- **{etichetta}**: {c.get(chiave) if c.get(chiave) is not None else '—'}")
    righe += ["", "## Coerenza parametri ↔ asset", ""]
    co = report["coerenza"]
    stato = "coerente (l'asset viene riusato, nessuna chiamata)" if co.get("coerente") else (
        "NON coerente (il prossimo Reel rigenererebbe la firma)" if co.get("coerente") is False else "non determinabile"
    )
    righe += [f"- **Esito**: {stato}", f"- Impronta oggi: `{co.get('impronta_oggi')}`",
              f"- Impronta asset: `{co.get('impronta_asset')}`"]
    if report["reel"]:
        r = report["reel"]
        righe += ["", "## Confronto con il Reel", "",
                  f"- Progetto: `{r.get('file')}` · scene: {r.get('scene')}",
                  f"- `firma_vocale` dichiarata: {json.dumps(r.get('firma_vocale_nel_reel'), ensure_ascii=False)}",
                  f"- Testo richiesto uguale a quello dell'asset: {r.get('stesso_testo')}",
                  f"- Voce nell'ultima scena: {r.get('voce_ultima_scena') or 'nessuna'}"]
    if report["sovrapposizione_voiceover"]:
        v = report["sovrapposizione_voiceover"]
        righe += ["", "## Sovrapposizione firma / voiceover", "",
                  f"- Posizione firma: {v.get('posizione_firma')}",
                  f"- Ultima scena con voce: {'sì' if v.get('ultima_scena_ha_voce') else 'no'}",
                  f"- Rischio: **{v.get('rischio')}** — {v.get('spiegazione')}"]
    if report["esportazioni"]:
        righe += ["", "## File esportati (copie, l'originale non è stato toccato)", ""]
        for chiave, valore in report["esportazioni"].items():
            if isinstance(valore, dict):
                righe.append(f"- {chiave}: `{valore.get('percorso')}`")
            else:
                righe.append(f"- {chiave}: {valore}")
    if report["conclusioni"]:
        righe += ["", "## Conclusioni", ""] + [f"- {x}" for x in report["conclusioni"]]

    md_path.write_text("\n".join(righe) + "\n", encoding="utf-8")

    print(f"Firma: {a['percorso']}")
    print(f"SHA-256: {a['sha256']}")
    print(f"Approvato: {'sì' if a['approvato'] else 'no'} · durata {a['durata_sec_misurata'] or a['durata_sec_meta']} s")
    print(f"Report: {json_path}")
    print(f"Report leggibile: {md_path}")
    esito = 0 if a["approvato"] else 3
    return esito


if __name__ == "__main__":
    raise SystemExit(main())
