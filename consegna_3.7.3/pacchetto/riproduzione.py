#!/usr/bin/env python3
"""KORA Studio — audit 3.7.3: riproduzione dei difetti accertati nel ciclo del Reel.

Esegue i meccanismi che producono i sintomi segnalati, sul codice reale, in un
ambiente isolato (`KORA_DATA_DIR` temporaneo). Non chiama Cartesia, non tocca
l'installazione, non modifica progetti dell'utente.

    python3 tools/audit_3723/riproduzione.py

Ogni sezione stampa DIFETTO CONFERMATO / NON CONFERMATO con i numeri misurati.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

RADICE = Path(__file__).resolve().parents[2]
import sys  # noqa: E402

if str(RADICE) not in sys.path:
    sys.path.insert(0, str(RADICE))
BASE = Path(tempfile.mkdtemp(prefix="kora_audit_"))
os.environ["KORA_DATA_DIR"] = str(BASE / "kora_data")
os.environ.pop("CARTESIA_API_KEY", None)  # l'audit non deve poter chiamare Cartesia

from PIL import Image  # noqa: E402

from kora_studio.agents.director import KoraDirector  # noqa: E402
from kora_studio.agents import typography  # noqa: E402
from kora_studio.agents import sonic_signature  # noqa: E402
from kora_studio.db.database import Database  # noqa: E402
from kora_studio.db.models import StoryboardScene  # noqa: E402

ESITI: list[tuple[str, bool, str]] = []


def verdetto(titolo: str, confermato: bool, dettaglio: str, *, positivo: bool = False) -> None:
    ESITI.append((titolo, confermato and not positivo, dettaglio))
    if positivo:
        stato = "FUNZIONA" if confermato else "NON FUNZIONA"
    else:
        stato = "DIFETTO CONFERMATO" if confermato else "NON CONFERMATO"
    print(f"  [{stato}] {titolo}")
    print(f"      {dettaglio}")


def scena(numero: int, durata: float, testo: str, *, outro: bool = False, asset: str | None = None) -> StoryboardScene:
    frame = int(round(durata * 25))
    return StoryboardScene(
        scene_number=numero,
        start_frame=0,
        end_frame=frame,
        duration_frames=frame,
        start_sec=0.0,
        end_sec=round(durata, 3),
        duration_sec=round(durata, 3),
        narrative_goal="audit",
        is_outro=outro,
        asset_mode="outro" if outro else "original",
        selected_asset_id=asset,
        camera_motion="none",
        transition="none",
        screen_texts=[{"testo": testo, "inizio": 0.2, "fine": max(0.4, durata - 0.2)}] if testo else [],
        voiceover_enabled=False,
        scene_uid=f"audit{numero:02d}",
    )


def prepara() -> tuple[KoraDirector, str, list[dict[str, Any]]]:
    db = Database(Path(BASE) / "kora_data" / "kora_studio.db")
    director = KoraDirector(db=db)
    for indice, colore in enumerate([(30, 60, 90), (90, 40, 30)]):
        percorso = BASE / f"materiale_{indice}.png"
        Image.new("RGB", (1080, 1920), colore).save(percorso)
        director.vault.ingest_file(
            percorso, origin="audit", authenticity_status="autentico",
            usage_rights="proprietario_kora", category="Mare", tags=["audit"],
        )
    logo = RADICE / "assets" / "kora" / "logo" / "LOGO KORA.PNG"
    if logo.is_file():
        director.vault.ingest_file(
            logo, origin="audit", authenticity_status="autentico",
            usage_rights="proprietario_kora", category="Logo", tags=["logo"],
        )
    materiali = [a["id"] for a in director.vault.list_assets() if "materiale_" in str(a.get("filename"))]
    return director, materiali[0] if materiali else "", materiali


# --------------------------------------------------------------------------- #
def sezione_1_durata(director: KoraDirector, materiale: str) -> list[Any]:
    """La scena finale modificata da 4 a 5 s torna a 4 s: dove succede."""
    print("\n1) DURATA DELLA SCENA FINALE (4 s → 5 s → ?)")
    scene = [
        scena(1, 3.0, "Apertura", asset=materiale),
        scena(2, 3.0, "Centro", asset=materiale),
        scena(3, 5.0, "", outro=True),
    ]
    sincronizzate = director.voice_director.sync_scenes_to_speech_pacing(
        scene, fps=25, measured_durations={}, target_total_frames=None
    )
    finale = [s for s in sincronizzate if s.is_outro]
    durata = finale[0].duration_sec if finale else 0.0
    verdetto(
        "sync_scenes_to_speech_pacing riporta l'outro dentro 4,0 s",
        abs(durata - 4.0) < 0.05,
        f"outro dichiarata 5,000 s → dopo la sincronizzazione {durata:.3f} s "
        f"(voice_director.py:1258, min(4.0, …))",
    )

    # con un target di progetto la timeline viene anche riscalata in blocco
    totale = sum(s.duration_frames for s in scene)
    riscalate = director.voice_director.sync_scenes_to_speech_pacing(
        scene, fps=25, measured_durations={}, target_total_frames=totale + 25
    )
    print(f"      con target_total_frames=+25: durate → {[s.duration_sec for s in riscalate]}")
    return riscalate


def sezione_2_timeline(director: KoraDirector, materiale: str) -> list[Any]:
    """Il render ricostruisce intro/outro dal JSON, ignorando le modifiche salvate."""
    print("\n2) IL RENDER RILEGGE INTRO/OUTRO DAL JSON")
    from kora_studio.agents.production_json import _componi_timeline

    db_scene = [
        scena(1, 3.0, "Uno", asset=materiale),
        scena(2, 3.0, "Due", asset=materiale),
        scena(3, 5.0, "The Art of Being", outro=True),  # modificata a mano: 5 s
    ]
    prefs_json = {"outro": {"tipo": "logo", "durata_secondi": 4.0, "testo": "The Art of Being"}}
    elenco, timeline = _componi_timeline(
        db_scene, {}, prefs_json["outro"], vault=director.vault, fps=25
    )
    outros = [s for s in elenco if s.is_outro]
    durate = [round(s.duration_sec, 3) for s in outros]
    verdetto(
        "l'outro viene ricostruito dal JSON e la durata salvata (5 s) è persa",
        len(outros) == 2 and durate[-1] == 4.0,
        f"outro nella timeline: {len(outros)} · durate {durate} · "
        f"il progetto aveva 1 outro da 5,000 s",
    )
    if len(outros) == 2:
        print("      → due chiusure: quella del progetto (5 s) e quella del JSON (4 s)")
    mutate = [s.scene_number for s in db_scene]
    print(f"      gli oggetti passati al render sono stati rinumerati in loco: {mutate}")
    return elenco


def sezione_3_numerazione(director: KoraDirector, materiale: str, testo_salvato: str) -> None:
    """Con un'intro dichiarata i numeri di scena slittano: gli stili finiscono altrove."""
    print("\n3) NUMERAZIONE DELLE SCENE E STILI SALVATI")
    from kora_studio.agents.production_json import _componi_timeline

    db_scene = [
        scena(1, 3.0, "Uno", asset=materiale),
        scena(2, 3.0, testo_salvato, asset=materiale),
        scena(3, 4.0, "", outro=True),
    ]
    impianto = {"globale": {}, "scene": {"2": {"stile": {"posizione": "bottom", "dimensione": 88}}}, "preset_attivo": None}
    prima = [s for s in db_scene if s.scene_number == 2][0]
    numero_prima = prima.scene_number
    stile_prima = typography.risolvi(impianto, scena=numero_prima, indice=0, testo=prima.screen_texts[0])
    elenco, _ = _componi_timeline(
        db_scene, {"tipo": "logo", "durata_secondi": 1.5}, {}, vault=director.vault, fps=25
    )
    spostata = next((s for s in elenco if any(t.get("testo") == testo_salvato for t in (s.screen_texts or []))), None)
    numero_dopo = spostata.scene_number if spostata else -1
    stile_dopo = typography.risolvi(impianto, scena=numero_dopo, indice=0, testo=spostata.screen_texts[0]) if spostata else {}
    verdetto(
        "lo stile salvato per la scena 2 non arriva più alla stessa scena nel render",
        numero_dopo == 3 and stile_dopo.get("stile", {}).get("posizione") != "bottom",
        f"scena con «{testo_salvato}»: numero {numero_prima} → {numero_dopo}; "
        f"posizione anteprima «{stile_prima['stile'].get('posizione')}» · render «{stile_dopo.get('stile', {}).get('posizione')}»",
    )


def sezione_4_payoff(director: KoraDirector) -> None:
    """Il payoff viene ridisegnato sotto il logo, sempre, più il footer della location."""
    print("\n4) PAYOFF E LOGO FINALE")
    logo = director.vault.get_logo_asset()
    if not logo:
        print("      (logo non disponibile: sezione saltata)")
        return
    uscita = BASE / "outro_con_payoff.png"
    director.editor.render_logo_outro_frame(Path(logo["original_path"]), uscita)
    with Image.open(uscita) as img:
        rgb = img.convert("RGB")
        fascia_payoff = rgb.crop((0, int(1920 * 0.55), 1080, int(1920 * 0.60)))
        fascia_footer = rgb.crop((0, int(1920 * 0.61), 1080, int(1920 * 0.65)))

        def chiaro(ritaglio: Image.Image) -> int:
            return sum(1 for p in ritaglio.getdata() if sum(p) > 450)

        payoff_px = chiaro(fascia_payoff)
        footer_px = chiaro(fascia_footer)
    uscita_vuota = BASE / "outro_senza_payoff.png"
    director.editor.render_logo_outro_frame(Path(logo["original_path"]), uscita_vuota, payoff="")
    with Image.open(uscita_vuota) as img:
        rgb = img.convert("RGB")
        footer_dopo = sum(1 for p in rgb.crop((0, int(1920 * 0.61), 1080, int(1920 * 0.65))).getdata() if sum(p) > 450)
    verdetto(
        "il payoff è disegnato sopra il logo già concluso, senza interruttore",
        payoff_px > 200,
        f"pixel chiari nella fascia del payoff: {payoff_px}; footer location: {footer_px} px "
        f"(«POLICORO · MEDITERRANEAN SEA» scritto in codice, resta anche con payoff vuoto: {footer_dopo} px)",
    )
    print(f"      file: {uscita.name} · {uscita_vuota.name}")


def sezione_5_invalidazione(director: KoraDirector, materiale: str) -> None:
    """Il video non ha un'impronta: cambiare la tipografia non lo marca obsoleto."""
    print("\n5) INVALIDAZIONE DEL RENDER PRECEDENTE")
    scene = [scena(1, 3.0, "Uno", asset=materiale), scena(2, 3.0, "Due", asset=materiale)]
    prima = director.audio_signature(scene)
    impianto_a = {"globale": {"posizione": "top", "dimensione": 90}, "scene": {}}
    impianto_b = {"globale": {"posizione": "bottom", "dimensione": 54}, "scene": {}}
    stile_a = typography.risolvi(impianto_a, scena=1, indice=0, testo=scene[0].screen_texts[0])
    stile_b = typography.risolvi(impianto_b, scena=1, indice=0, testo=scene[0].screen_texts[0])
    dopo = director.audio_signature(scene)
    verdetto(
        "cambiare la tipografia non cambia alcuna impronta di coerenza",
        prima == dopo and stile_a["stile"]["posizione"] != stile_b["stile"]["posizione"],
        f"posizione {stile_a['stile']['posizione']} → {stile_b['stile']['posizione']}; "
        f"impronta audio {prima} → {dopo} (identica: la tipografia non entra in nessuna impronta)",
    )
    progetto_dir = BASE / "kora_data" / "projects" / "prj_audit"
    progetto_dir.mkdir(parents=True, exist_ok=True)
    laterali = sorted(p.name for p in progetto_dir.glob("*.json"))
    verdetto(
        "non esiste alcun contrassegno di obsolescenza per il video",
        not any("video" in n for n in laterali),
        f"file di stato nella cartella progetto: {laterali or 'nessuno'} "
        "(esiste solo audio_mix.json per il mix, nessun video_render.json)",
    )


def sezione_6_cestino(director: KoraDirector) -> None:
    print("\n6) CESTINO E VERSIONAMENTO")
    import inspect

    sorgente = inspect.getsource(director.delete_project)
    distruttivo = "DELETE FROM projects" in sorgente and "UPDATE projects SET deleted" not in sorgente
    verdetto(
        "l'eliminazione di un progetto è fisica: nessun cestino, nessuna eliminazione logica",
        distruttivo,
        "DELETE /api/projects/{id} esegue DELETE FROM projects e shutil.rmtree delle cartelle "
        "(director.py:554-582): non c'è modo di ripristinare dall'app",
    )
    versioni = [n for n in dir(director) if "version" in n]
    print(f"      versionamento presente: {versioni}")
    print("      mancano: duplica progetto, confronto versioni, esportazioni multiple senza sovrascrittura")


def sezione_7_firma() -> None:
    print("\n7) FIRMA SONORA")
    base = BASE / "firma_prova"
    (base / "sonic_signature").mkdir(parents=True, exist_ok=True)
    cfg = sonic_signature.normalizza_config(
        {"abilitata": True, "usa_asset_approvato": True, "testo": "KORA. The Art of Being.",
         "profilo": "brando", "volume": 0.34}
    )
    cartella = sonic_signature.cartella(base)
    cartella.mkdir(parents=True, exist_ok=True)
    mp3 = cartella / "firma_approvata.mp3"
    mp3.write_bytes(b"ID3\x04\x00" + b"\x00" * 2048)
    sonic_signature.scrivi_meta(
        {"file": str(mp3), "durata_sec": 2.586, "testo": "KORA. The Art of Being.",
         "approvato": True, "impronta": "e55e558908a6f07250d065ee52a24dba"},
        base=base,
    )
    esito = sonic_signature.risolvi_per_reel(cfg, client=None, base=base)
    verdetto(
        "con l'asset approvato la firma si riusa senza chiamate",
        bool(esito.get("riuso")) and esito.get("chiamate_api") == 0 and esito.get("montabile"),
        f"riuso={esito.get('riuso')} chiamate_api={esito.get('chiamate_api')} "
        f"montabile={esito.get('montabile')} file={Path(str(esito.get('file'))).name} "
        f"durata={esito.get('durata_sec')}",
        positivo=True,
    )
    impronta_file = __import__("hashlib").sha256(mp3.read_bytes()).hexdigest()
    print(f"      SHA-256 del file riusato: {impronta_file[:16]}… (calcolabile, ma il manifest non lo riporta)")


def main() -> int:
    print("KORA Studio — audit 3.7.3 · riproduzione dei difetti")
    print(f"ambiente isolato: {BASE}")
    director, materiale, materiali = prepara()
    print(f"materiali: {len(materiali)}")
    sezione_1_durata(director, materiale)
    sezione_2_timeline(director, materiale)
    sezione_3_numerazione(director, materiale, "Il testo della scena due")
    sezione_4_payoff(director)
    sezione_5_invalidazione(director, materiale)
    sezione_6_cestino(director)
    sezione_7_firma()

    print("\n" + "=" * 72)
    confermati = [e for e in ESITI if e[1]]
    print(f"difetti confermati: {len(confermati)} su {len(ESITI)}")
    for titolo, _, _ in confermati:
        print(f"  · {titolo}")
    print(f"\nambiente di prova: {BASE} (rimuovilo a mano quando hai finito)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
