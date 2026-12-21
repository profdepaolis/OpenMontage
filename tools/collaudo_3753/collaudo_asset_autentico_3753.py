#!/usr/bin/env python3
"""Collaudo della firma 3.7.5.3 — **livello B**: asset istituzionale autentico.

MAC-01 (secondo livello) · Regole

* l'MP3 approvato **non entra nel pacchetto** e **non viene trasferito** su
  nessun servizio: si legge dalla copia d'installazione del PO;
* se ne lavora sempre su una **copia byte-identica** (SHA-256 prima e dopo);
* se l'asset non c'è, questo strumento dichiara `NOT_TESTED` ed esce con
  codice **2**: non è un PASS, e il contratto di uscita lo rende visibile;
* se l'asset c'è ma non è quello approvato, è un **FAIL** (codice 1): il
  collaudo non deve «aggiustare» l'impronta per far quadrare i conti.

Che cosa dimostra: che con l'asset vero il percorso canonico (`firma.decisione`
→ `firma_per_piano` → mixer → ascolto isolato → piano audio → posizione
temporale) monta la firma, e che con un byte diverso **nessuna via** la monta.

Uso::

    .venv/bin/python collaudo_asset_autentico_3753.py --cartella "$HOME/Documents/Kora Studio Light" \\
        [--asset /percorso/kora_sonic_signature.mp3] [--out rapporto.json]

Codici di uscita: 0 PASS · 2 PASS con WARN **o NOT_TESTED** · 1 FAIL.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROTOCOLLO = "kora-collaudo-asset-autentico/3"
LIVELLO = "B"
NOMI_ASSET = ("kora_sonic_signature.mp3", "kora_sonic_signature.wav", "kora_sonic_signature.m4a")


class NonEseguibile(RuntimeError):
    """La prova non è eseguibile in questo ambiente: si dichiara NOT_TESTED, non PASS."""


def sha256_file(percorso: Path) -> str:
    impronta = hashlib.sha256()
    with percorso.open("rb") as file:
        for blocco in iter(lambda: file.read(1 << 20), b""):
            impronta.update(blocco)
    return impronta.hexdigest()


def trova_asset(cartella: Path) -> Path | None:
    """Cerca l'asset approvato nell'installazione, senza aprire nulla in scrittura."""

    candidati = [
        cartella / "assets" / "brand" / "sonic_signature",
        cartella / "kora_data" / "brand" / "sonic_signature",
    ]
    for base in candidati:
        for nome in NOMI_ASSET:
            percorso = base / nome
            if percorso.is_file():
                return percorso
    return None


def ffmpeg_disponibile() -> bool:
    return shutil.which("ffmpeg") is not None


def main(argv: list[str] | None = None) -> int:
    opzioni = argparse.ArgumentParser(description="Collaudo firma 3.7.5.3 — livello B (asset autentico)")
    opzioni.add_argument("--cartella", type=Path, required=True)
    opzioni.add_argument("--asset", type=Path, default=None, help="MP3 approvato (default: cercato nell'installazione)")
    opzioni.add_argument("--out", type=Path, default=Path(tempfile.gettempdir()) / "collaudo_asset_autentico_3753.json")
    argomenti = opzioni.parse_args(argv)

    radice = argomenti.cartella.expanduser().resolve()
    uscita = argomenti.out.expanduser()
    sys.path.insert(0, str(radice))

    from kora_studio.agents import firma as modulo_firma
    from kora_studio.agents import mixer, sonic_signature
    from kora_studio.agents.director import KoraDirector
    from kora_studio.core import firma_resolver
    from kora_studio.db.database import Database
    from kora_studio.db.models import ProductionMode, StoryboardScene

    asset = (argomenti.asset.expanduser().resolve() if argomenti.asset else trova_asset(radice))
    rapporto: dict[str, Any] = {
        "protocollo": PROTOCOLLO,
        "livello": LIVELLO,
        "versione": "3.7.5.3",
        "quando": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "installazione": str(radice),
        "interprete": sys.executable,
        "ffmpeg": ffmpeg_disponibile(),
        "asset_richiesto": str(asset) if asset else None,
        "asset_nel_pacchetto": False,
        "asset_trasferito_fuori": False,
        "prove": [],
    }

    def voce(nome: str, esito: str, dettaglio: str = "") -> None:
        rapporto["prove"].append({"prova": nome, "esito": esito, "dettaglio": dettaglio})
        print(f"  [{esito}] {nome}" + (f" — {dettaglio}" if dettaglio else ""))

    def chiudi(codice: int, esito: str, nota: str = "") -> int:
        conteggi = {
            stato: sum(1 for v in rapporto["prove"] if v["esito"] == stato)
            for stato in ("PASS", "FAIL", "WARN", "NOT_TESTED")
        }
        rapporto.update({"conteggi": conteggi, "codice_uscita": codice, "esito": esito, "nota": nota})
        uscita.parent.mkdir(parents=True, exist_ok=True)
        uscita.write_text(json.dumps(rapporto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print()
        print(f"esiti: {conteggi} · esito: {esito} · codice: {codice}")
        print(f"rapporto: {uscita}")
        if lavoro[0]:
            shutil.rmtree(lavoro[0], ignore_errors=True)
        return codice

    lavoro: list[Path | None] = [None]

    # ---------------------------------------------------------------- asset assente
    if asset is None or not asset.is_file():
        for nome in (
            "B1. montaggio con asset autentico (Mixer, Director, piano, posizione)",
            "B2. ascolto isolato dell'asset autentico",
            "B3. durata e posizionamento temporale dell'asset autentico",
            "B4. integrità dell'asset autentico (SHA-256 prima e dopo)",
            "B5. rendering effettivo con l'asset autentico",
            "B6. nessuna via alternativa monta una firma alterata o assente",
        ):
            voce(nome, "NOT_TESTED", "asset istituzionale assente da questa installazione")
        return chiudi(
            2,
            "NOT_TESTED",
            "l'asset approvato non è presente: nessuna prova è stata eseguita. "
            "Rieseguire con --asset dopo aver indicato la copia d'installazione che lo contiene.",
        )

    attesa = firma_resolver.SHA_ISTITUZIONALE
    sha_prima = sha256_file(asset)
    rapporto["asset"] = {"percorso": str(asset), "byte": asset.stat().st_size, "sha256_prima": sha_prima}
    if sha_prima != attesa:
        voce("B0. l'asset indicato è quello approvato", "FAIL", f"sha256 {sha_prima[:16]}… ≠ atteso {attesa[:16]}…")
        return chiudi(1, "FAIL", "l'asset indicato non è quello approvato: nessun montaggio è stato tentato")
    voce("B0. l'asset indicato è quello approvato", "PASS", f"sha256 {sha_prima[:16]}…")

    # ---------------------------------------------------------------- ambiente isolato
    lavoro[0] = Path(tempfile.mkdtemp(prefix="kora_collaudo_asset_"))
    dati = lavoro[0] / "kora_data"
    brand_dir = dati / "brand"
    firma_dir = brand_dir / "sonic_signature"
    progetti_dir = dati / "projects"
    for cartella in (firma_dir, progetti_dir):
        cartella.mkdir(parents=True, exist_ok=True)
    db_path = dati / "kora_studio.db"

    copia = firma_dir / asset.name
    shutil.copyfile(asset, copia)  # copia byte-identica, nessuna ricodifica
    sha_copia = sha256_file(copia)
    prova_copia = "byte-identica" if sha_copia == sha_prima else "DIVERSA"
    voce(
        "B0-bis. copia isolata byte-identica dell'asset",
        "PASS" if prova_copia == "byte-identica" else "FAIL",
        f"{sha_copia[:16]}… ({prova_copia}); l'originale non viene aperto in scrittura",
    )
    if sha_copia != sha_prima:
        return chiudi(1, "FAIL", "la copia isolata non è byte-identica: collaudo interrotto")

    modulo_firma.BRAND_DIR = brand_dir
    sonic_signature.DATA_DIR = dati
    from kora_studio.agents import director as modulo_director

    modulo_director.PROJECTS_DIR = progetti_dir
    sonic_signature.scrivi_config(
        sonic_signature.normalizza_config({"testo": sonic_signature.TESTO_FIRMA, "profilo": "brando", "velocita": 0.88}),
        brand_dir,
    )
    sonic_signature.scrivi_meta(
        {
            "testo": sonic_signature.TESTO_FIRMA,
            "profilo": "brando",
            "velocita": 0.88,
            "voice_id": sonic_signature.VOICE_ID_APPROVATO,
            "modello": sonic_signature.MODELLO_APPROVATO,
            "durata_sec": sonic_signature.DURATA_APPROVATA_SEC,
            "file": str(copia),
            "sha256": sha_prima,
            "impronta": sonic_signature.IMPRONTA_APPROVATA,
            "approvato": True,
        },
        firma_dir,
    )

    direttore = KoraDirector(db=Database(db_path))

    def scena(numero: int, durata: float, *, outro: bool = False) -> StoryboardScene:
        return StoryboardScene(
            scene_number=numero,
            start_frame=0,
            end_frame=int(round(durata * 30)),
            duration_frames=int(round(durata * 30)),
            start_sec=12.0 if outro else 0.0,
            end_sec=(12.0 if outro else 0.0) + round(durata, 3),
            duration_sec=round(durata, 3),
            narrative_goal="collaudo asset autentico",
            spoken_text="" if outro else "Una riga di prova",
            is_outro=outro,
            asset_mode="outro" if outro else "original",
        )

    def progetto(preferenze_progetto: dict, titolo: str) -> dict:
        return direttore.create_project(
            title=titolo,
            theme="Mare",
            mode="theme",
            production_mode=ProductionMode.GUIDATA.value,
            voice_id="brando",
            target_duration_sec=17.0,
            preferences=preferenze_progetto,
            prebuilt_scenes=[scena(1, 12.0), scena(2, 5.0, outro=True)],
        )

    def scene_di(project_id: str) -> list[StoryboardScene]:
        return [StoryboardScene(**s) for s in (direttore.get_project(project_id) or {})["storyboard"]]

    def prova(nome: str, funzione) -> None:
        try:
            dettaglio = funzione() or ""
        except NonEseguibile as errore:
            voce(nome, "NOT_TESTED", str(errore))
        except AssertionError as errore:
            voce(nome, "FAIL", str(errore) or "asserzione non rispettata")
        except Exception as errore:  # noqa: BLE001 - il collaudo deve proseguire
            voce(nome, "FAIL", f"{type(errore).__name__}: {errore}")
        else:
            voce(nome, "PASS", dettaglio)

    # ---------------------------------------------------------------- B1
    def b1() -> str:
        p = progetto({"firma_vocale": {"stato": "attiva"}, "senza_voce": True}, "B1 firma autentica")
        decisione = modulo_firma.decisione(direttore.get_project(p["id"]))
        assert decisione["abilitata"] is True
        piano = direttore.firma_per_piano(direttore.get_project(p["id"]), scene_di(p["id"]), 17.0)
        assert piano["richiesta"] is True and piano["montabile"] is True, f"non montabile: {piano.get('motivo')}"
        assert piano["file"] == str(copia), f"file inatteso: {piano['file']}"
        assert piano["chiamate_api"] == 0
        stato = mixer.stato(direttore, p["id"])
        assert stato["firma"]["abilitata"] is True
        return f"montabile, file {Path(piano['file']).name}, 0 chiamate, Mixer coerente"

    def b2() -> str:
        p = progetto({"firma_vocale": {"stato": "attiva"}}, "B2 ascolto autentico")
        sorgenti = mixer._sorgenti(direttore, p["id"], "firma")
        assert len(sorgenti) == 1, f"sorgenti: {sorgenti}"
        percorso = Path(sorgenti[0]["file"])
        assert percorso.is_file()
        assert sha256_file(percorso) == sha_prima, "la sorgente d'ascolto non è l'asset approvato"
        return f"una sorgente, {percorso.name}, sha256 {sha_prima[:16]}…"

    def b3() -> str:
        p = progetto({"firma_vocale": {"stato": "attiva", "posizione": "outro"}}, "B3 posizione autentica")
        piano = direttore.firma_per_piano(direttore.get_project(p["id"]), scene_di(p["id"]), 17.0)
        attesa_durata = sonic_signature.DURATA_APPROVATA_SEC
        assert abs(float(piano["durata_sec"]) - attesa_durata) < 1e-3, piano["durata_sec"]
        assert 12.0 <= piano["start_sec"]
        assert piano["start_sec"] + piano["durata_sec"] <= 17.0 + 1e-6
        for posizione, atteso in (
            ({"posizione": "intro", "ingresso_secondi": 0.4}, 0.4),
            ({"posizione": "secondi", "punto_sec": 5.0}, 5.0),
        ):
            blocco = {"config": posizione, "firma": {"durata_sec": attesa_durata}}
            assert modulo_firma.posizione_secondi(blocco, durata_totale=17.0, inizio_outro=12.0) == atteso
        return f"durata {attesa_durata} s, inizio {piano['start_sec']} s, intro/secondi dichiarati"

    def b4() -> str:
        controllo = firma_resolver.verifica_istituzionale()
        assert controllo["integro"] is True, controllo["motivo"]
        assert controllo["sha256_effettivo"] == sha_prima
        assert sonic_signature.verifica_integrita(copia)["sha256"] == sha_prima
        assert sha256_file(asset) == sha_prima, "l'asset originale è cambiato durante il collaudo"
        assert sha256_file(copia) == sha_prima, "la copia isolata è cambiata durante il collaudo"
        return f"integro, originale e copia invariati ({sha_prima[:16]}…)"

    def b5() -> str:
        """Rendering effettivo: il piano audio diventa un file, con la firma dove dice il piano."""
        if not ffmpeg_disponibile():
            raise NonEseguibile("ffmpeg assente in questo ambiente: rendering non eseguibile")

        p = progetto({"firma_vocale": {"stato": "attiva", "posizione": "outro"}}, "B5 rendering autentico")
        piano = direttore.firma_per_piano(direttore.get_project(p["id"]), scene_di(p["id"]), 17.0)
        assert piano["montabile"] is True, f"piano non montabile: {piano.get('motivo')}"
        inizio = float(piano["start_sec"])
        uscita_wav = lavoro[0] / "render" / "mix_con_firma.wav"
        uscita_wav.parent.mkdir(parents=True, exist_ok=True)
        grafo = (
            f"[1:a]adelay={int(round(inizio * 1000))}:all=1,volume={float(piano.get('volume') or 1.0)}[sig];"
            "[0:a][sig]amix=inputs=2:duration=first:dropout_transition=0[mixout]"
        )
        comando = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-t", "17.0", "-i", "anullsrc=r=44100:cl=mono",
            "-i", str(piano["file"]),
            "-filter_complex", grafo, "-map", "[mixout]", str(uscita_wav),
        ]  # fmt: skip
        esito = subprocess.run(comando, capture_output=True, text=True, check=False)
        assert esito.returncode == 0, f"ffmpeg: {esito.stderr.strip()[:300]}"
        assert uscita_wav.is_file() and uscita_wav.stat().st_size > 0

        durata = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(uscita_wav)],
            capture_output=True, text=True, check=False,
        )  # fmt: skip
        secondi = float((durata.stdout or "0").strip() or 0)
        assert abs(secondi - 17.0) < 0.2, f"durata del mix {secondi} s"

        def livello(inizio_finestra: float, durata_finestra: float) -> float:
            misura = subprocess.run(
                ["ffmpeg", "-hide_banner", "-nostats", "-ss", str(inizio_finestra), "-t", str(durata_finestra),
                 "-i", str(uscita_wav), "-af", "volumedetect", "-f", "null", "-"],
                capture_output=True, text=True, check=False,
            )  # fmt: skip
            for riga in misura.stderr.splitlines():
                if "mean_volume" in riga:
                    return float(riga.split("mean_volume:")[1].split("dB")[0].strip())
            raise AssertionError(f"volumedetect senza esito: {misura.stderr[-200:]}")

        dove = livello(inizio, min(2.0, float(piano["durata_sec"])))
        prima = livello(0.0, max(0.5, inizio - 0.5))
        assert dove > -60.0, f"la firma non si sente dove dice il piano (mean {dove} dB)"
        assert prima < dove - 10.0, f"la firma suona anche prima (prima {prima} dB, dove {dove} dB)"
        return f"{uscita_wav.name} {secondi:.2f} s; firma a {inizio:.2f} s ({dove:.1f} dB) e silenzio prima ({prima:.1f} dB)"

    def b6() -> str:
        """Nessuna via monta una firma alterata, assente o non verificabile."""
        alterata = lavoro[0] / "alterata" / copia.name
        alterata.parent.mkdir(parents=True, exist_ok=True)
        dati_bytes = bytearray(copia.read_bytes())
        dati_bytes[len(dati_bytes) // 2] ^= 0xFF
        alterata.write_bytes(bytes(dati_bytes))
        assert sha256_file(alterata) != sha_prima

        # il meta *dichiara* l'impronta buona: il resolver non deve fidarsi del meta
        sonic_signature.scrivi_meta(
            {
                "testo": sonic_signature.TESTO_FIRMA,
                "profilo": "brando",
                "velocita": 0.88,
                "voice_id": sonic_signature.VOICE_ID_APPROVATO,
                "modello": sonic_signature.MODELLO_APPROVATO,
                "durata_sec": sonic_signature.DURATA_APPROVATA_SEC,
                "file": str(alterata),
                "sha256": sha_prima,  # dichiarazione falsa
                "impronta": sonic_signature.IMPRONTA_APPROVATA,
                "approvato": True,
            },
            firma_dir,
        )
        try:
            verifica = firma_resolver.verifica_istituzionale()
            assert verifica["integro"] is False
            assert verifica["sha256_effettivo"] != sha_prima
            for via, esito in (
                ("risolvi()", firma_resolver.risolvi({"stato": "attiva", "firma_id": "istituzionale"})),
                ("risolvi_per_reel()", firma_resolver.risolvi_per_reel({"abilitata": True, "config": {"posizione": "outro"}})),
            ):
                assert esito["montabile"] is False, f"{via} monta un asset alterato"
                assert esito.get("file") in (None, ""), f"{via} restituisce un file"
            p = progetto({"firma_vocale": {"stato": "attiva"}}, "B6 alterata")
            piano = direttore.firma_per_piano(direttore.get_project(p["id"]), scene_di(p["id"]), 17.0)
            assert piano["montabile"] is False, "il Director monta un asset alterato"
            assert not mixer._sorgenti(direttore, p["id"], "firma"), "il Mixer espone una sorgente alterata"

            # file assente
            alterata.unlink()
            for via, esito in (
                ("risolvi()", firma_resolver.risolvi({"stato": "attiva", "firma_id": "istituzionale"})),
                ("risolvi_per_reel()", firma_resolver.risolvi_per_reel({"abilitata": True})),
            ):
                assert esito["montabile"] is False, f"{via} monta un asset assente"
            assert firma_resolver.verifica_istituzionale()["integro"] is False
        finally:
            # ripristina l'asset buono per non lasciare l'ambiente incoerente
            sonic_signature.scrivi_meta(
                {
                    "testo": sonic_signature.TESTO_FIRMA,
                    "profilo": "brando",
                    "velocita": 0.88,
                    "voice_id": sonic_signature.VOICE_ID_APPROVATO,
                    "modello": sonic_signature.MODELLO_APPROVATO,
                    "durata_sec": sonic_signature.DURATA_APPROVATA_SEC,
                    "file": str(copia),
                    "sha256": sha_prima,
                    "impronta": sonic_signature.IMPRONTA_APPROVATA,
                    "approvato": True,
                },
                firma_dir,
            )
        assert firma_resolver.verifica_istituzionale()["integro"] is True
        return "alterata (1 byte, meta complice), assente: nessuna via monta; ripristino verificato"

    print(f"collaudo firma 3.7.5.3 · livello B (asset autentico) — {radice}")
    prova("B1. montaggio con asset autentico (Mixer, Director, piano, posizione)", b1)
    prova("B2. ascolto isolato dell'asset autentico", b2)
    prova("B3. durata e posizionamento temporale dell'asset autentico", b3)
    prova("B4. integrità dell'asset autentico (SHA-256 prima e dopo)", b4)
    prova("B5. rendering effettivo con l'asset autentico", b5)
    prova("B6. nessuna via alternativa monta una firma alterata o assente", b6)

    sha_dopo = sha256_file(asset)
    rapporto["asset"].update({"sha256_dopo": sha_dopo, "invariato": sha_dopo == sha_prima})
    if sha_dopo != sha_prima:
        voce("B7. l'asset originale non è stato modificato", "FAIL", f"{sha_dopo[:16]}… ≠ {sha_prima[:16]}…")
    else:
        voce("B7. l'asset originale non è stato modificato", "PASS", f"sha256 {sha_dopo[:16]}… prima e dopo")

    falliti = [v for v in rapporto["prove"] if v["esito"] == "FAIL"]
    non_eseguiti = [v for v in rapporto["prove"] if v["esito"] == "NOT_TESTED"]
    if falliti:
        return chiudi(1, "FAIL", f"{len(falliti)} prove fallite")
    if non_eseguiti:
        return chiudi(2, "WARN", f"{len(non_eseguiti)} prove non eseguite (ambiente)")
    return chiudi(0, "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
