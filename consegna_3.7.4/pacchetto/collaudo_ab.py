"""Collaudo end-to-end 3.7.3: due MP4 reali, misurati sui fotogrammi.

Riproduce il giro completo su un progetto costruito dal **JSON originale del
Teaser 01**: import → stile del pannello → render A → modifiche dell'utente →
render B → confronto. Non si ferma all'anteprima né al manifest: apre i
fotogrammi con Pillow e conta i pixel.

Uso:  /tmp/venvK2/bin/python tools/audit_3723/collaudo_ab.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RADICE))

BASE = Path(tempfile.mkdtemp(prefix="kora_ab_"))
os.environ["KORA_DATA_DIR"] = str(BASE / "kora_data")
(BASE / "kora_data").mkdir(parents=True, exist_ok=True)

from PIL import Image  # noqa: E402

from kora_studio import reel_spec  # noqa: E402
from kora_studio.agents import production_json, sonic_signature, typography_studio  # noqa: E402
from kora_studio.agents.director import KoraDirector  # noqa: E402
from kora_studio.db.database import Database  # noqa: E402
from kora_studio.media_tools import find_ffmpeg  # noqa: E402

AVORIO = "#F7F3EA"
ORO = "#FFC400"
FFMPEG = find_ffmpeg()
RISULTATI: list[tuple[str, bool, str]] = []


def verifica(titolo: str, ok: bool, dettaglio: str) -> None:
    RISULTATI.append((titolo, bool(ok), dettaglio))
    print(f"[{'OK   ' if ok else 'FALLITO'}] {titolo}\n          {dettaglio}")


def ffmpeg(args: list[str]) -> None:
    subprocess.run([FFMPEG, "-y", "-loglevel", "error"] + args, check=True)


# --------------------------------------------------------------------------- #
# materiali: clip e immagini con i nomi dichiarati nel JSON
# --------------------------------------------------------------------------- #
def prepara_materiali() -> dict[str, Path]:
    cartella = BASE / "materiali"
    cartella.mkdir(parents=True, exist_ok=True)
    uscita: dict[str, Path] = {}
    for nome, colore, durata in (
        ("master_01_vela.mp4", "0x1B3A5C", 9),
        ("master_02_mare.mp4", "0x123047", 12),
    ):
        percorso = cartella / nome
        ffmpeg([
            "-f", "lavfi", "-i", f"color=c={colore}:s=1080x1920:d={durata}:r=25",
            "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo",
            "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            str(percorso),
        ])
        uscita[nome] = percorso
    for nome, colore in (("VELA 6.jpeg", (32, 62, 92)), ("VELA 10.jpeg", (22, 46, 74))):
        percorso = cartella / nome
        Image.new("RGB", (1080, 1920), colore).save(percorso, "JPEG", quality=90)
        uscita[nome] = percorso
    # logo KORA: fondo scuro, marchio dorato con il payoff già dentro (come l'originale)
    logo = cartella / "logo_kora.png"
    immagine = Image.new("RGBA", (900, 900), (0, 0, 0, 0))
    from PIL import ImageDraw

    disegno = ImageDraw.Draw(immagine)
    disegno.ellipse((250, 220, 650, 620), outline=(149, 122, 72, 255), width=10)
    disegno.text((360, 400), "KORA", fill=(149, 122, 72, 255))
    disegno.text((300, 660), "The Art of Being.", fill=(149, 122, 72, 255))
    immagine.save(logo)
    uscita["logo_kora.png"] = logo
    return uscita


def firma_di_collaudo() -> Path:
    """Un asset APPROVATO nella libreria: serve a provare il riuso, non a sintetizzare."""
    cartella = Path(os.environ["KORA_DATA_DIR"]) / "brand" / "sonic_signature"
    cartella.mkdir(parents=True, exist_ok=True)
    audio = cartella / "kora_sonic_signature.mp3"
    ffmpeg(["-f", "lavfi", "-i", "sine=frequency=220:duration=2.586", "-c:a", "libmp3lame", str(audio)])
    cfg = sonic_signature.normalizza_config({"abilitata": True, "profilo": "brando"})
    sonic_signature.scrivi_meta(
        {
            "file": str(audio),
            "durata_sec": 2.586,
            "testo": cfg["testo"],
            "profilo": "brando",
            "voice_id": sonic_signature.VOICE_ID_APPROVATO,
            "modello": sonic_signature.MODELLO_APPROVATO,
            "velocita": sonic_signature.VELOCITA_APPROVATA,
            "emozione": "",
            "impronta": sonic_signature.impronta_parametri(cfg),
            "approvato": True,
        }
    )
    return audio


# --------------------------------------------------------------------------- #
# misure sui fotogrammi
# --------------------------------------------------------------------------- #
def fotogramma(mp4: Path, secondo: float, uscita: Path) -> Path:
    ffmpeg(["-ss", f"{secondo:.3f}", "-i", str(mp4), "-frames:v", "1", str(uscita)])
    return uscita


def misura(percorso: Path) -> dict[str, float]:
    """Pixel chiari (testo) con la loro altezza media, e pixel del colore manuale."""
    with Image.open(percorso) as immagine:
        rgb = immagine.convert("RGB")
        larghezza, altezza = rgb.size
        dati = rgb.load()
        chiari = somma = rossi = blu = 0
        for y in range(0, altezza, 2):
            for x in range(0, larghezza, 2):
                r, g, b = dati[x, y]
                if (r + g + b) > 380:
                    chiari += 1
                    somma += y
                if r > 140 and g < 80 and b < 80:
                    rossi += 1
                if r > 200 and g > 150 and b < 80:
                    blu += 1
        return {
            "chiari": chiari,
            "y_medio": int(somma / chiari) if chiari else -1,
            "rossi": rossi,
            "blu": blu,
            "altezza": altezza,
        }


def fascia(percorso: Path, alto: float, basso: float) -> int:
    with Image.open(percorso) as immagine:
        rgb = immagine.convert("RGB")
        px = rgb.load()
        larghezza, altezza = rgb.size
        return sum(
            1
            for y in range(int(altezza * alto), int(altezza * basso))
            for x in range(0, larghezza, 2)
            if sum(px[x, y]) > 450
        )


def durata_mp4(percorso: Path) -> float:
    esito = subprocess.run(
        [FFMPEG, "-i", str(percorso)], capture_output=True, text=True, errors="ignore"
    )
    for riga in esito.stderr.splitlines():
        if "Duration:" in riga:
            parte = riga.split("Duration:")[1].split(",")[0].strip()
            ore, minuti, secondi = parte.split(":")
            return round(int(ore) * 3600 + int(minuti) * 60 + float(secondi), 3)
    return 0.0


# --------------------------------------------------------------------------- #
# progetto dal JSON originale
# --------------------------------------------------------------------------- #
def crea_progetto(director: KoraDirector, materiali: dict[str, Path]) -> str:
    dati = json.loads((RADICE / "tools/audit_3723/teaser01_originale.json").read_text(encoding="utf-8"))
    normalizzato = reel_spec.normalizza(dati)
    scene = reel_spec.costruisci_scene(normalizzato)

    # i materiali diventano asset del Vault con lo stesso nome
    per_nome: dict[str, str] = {}
    for nome, percorso in materiali.items():
        asset = director.vault.ingest_file(
            percorso, origin="collaudo", authenticity_status="autentico",
            usage_rights="proprietario_kora", category="Collaudo", tags=["collaudo"],
        )
        per_nome[Path(nome).stem.lower()] = str(asset["id"])
        per_nome[nome.lower()] = str(asset["id"])
    if "logo_kora.png" in materiali:
        try:
            director.vault.set_logo_asset(per_nome["logo_kora.png"])
        except Exception:
            pass

    # associazione per nome dichiarato nel JSON
    for voce in normalizzato.get("scene") or []:
        numero = int(voce.get("numero") or 0)
        nome = str(voce.get("materiale") or "").lower()
        for scena in scene:
            if int(scena.scene_number) != numero:
                continue
            for chiave, asset_id in per_nome.items():
                if chiave == nome or chiave == Path(nome).stem:
                    scena.selected_asset_id = asset_id
                    break

    progetto = normalizzato["progetto"]
    prefs = {
        "origine": "collaudo_3.7.3",
        "senza_voce": not bool(progetto.get("voiceover_abilitato")),
        "voiceover_abilitato": bool(progetto.get("voiceover_abilitato")),
        "intro": progetto.get("intro"),
        "outro": progetto.get("outro"),
        "senza_audio": False,
        "reel_spec": {
            "obiettivo": progetto.get("obiettivo"),
            "pubblico": progetto.get("pubblico"),
            "call_to_action": progetto.get("call_to_action"),
            "musica": normalizzato["musica"],
            "ambienti": normalizzato.get("ambienti") or {},
            "firma_vocale": normalizzato.get("firma_vocale") or {},
            "voce": progetto.get("voce"),
            "durata_secondi": progetto.get("durata_secondi"),
            "testi_contrasto": normalizzato.get("testi_contrasto") or {},
        },
    }
    creato = director.create_project(
        title=progetto["titolo"],
        theme=progetto["tema"],
        mode="theme",
        preset=progetto["preset"],
        production_mode=progetto["produzione"],
        voice_id=progetto["voce"],
        target_duration_sec=progetto["durata_secondi"],
        concept=None,
        preferences=prefs,
        prebuilt_scenes=scene,
    )
    return creato["id"]


def stile_pannello(director: KoraDirector, project_id: str) -> None:
    """Quello che fa l'utente nello Studio: testo in basso, 90 px, rosso manuale."""
    typography_studio.salva(
        director,
        project_id,
        {
            "globale": {
                "posizione": "bottom",
                "dimensione": 90,
                "contrasto": {"automatico": False, "colore": AVORIO},
            },
            "motivo": "collaudo: stile del pannello",
        },
    )


def main() -> int:
    print(f"ambiente di collaudo: {BASE}")
    materiali = prepara_materiali()
    firma_di_collaudo()
    director = KoraDirector(db=Database(Path(os.environ["KORA_DATA_DIR"]) / "kora_studio.db"))
    project_id = crea_progetto(director, materiali)
    print(f"progetto: {project_id}")

    # --- A: lo stato iniziale del progetto (stile del pannello compreso) --- #
    stile_pannello(director, project_id)
    esito_a = production_json.produci_da_json(director, project_id)
    # 3.7.3 — ogni render scrive lo stesso nome: A va copiato subito, altrimenti
    # B lo sovrascrive e si finisce per confrontare il video con sé stesso
    mp4_a = BASE / "render_A.mp4"
    if esito_a.get("mp4"):
        shutil.copy2(esito_a["mp4"], mp4_a)
    print(f"render A: {mp4_a} · ok={esito_a.get('ok')}")

    # --- B: l'utente cambia testo, posizione, colore e durata -------------- #
    _progetto, scene = director._project_scenes(project_id)
    for scena in scene:
        if int(scena.scene_number) == 3 and scena.screen_texts:
            scena.screen_texts[0] = {
                **scena.screen_texts[0],
                "testo": "IL VENTO CAMBIA",
            }
        if int(scena.scene_number) == 3:
            scena.duration_sec = 5.0
            scena.duration_frames = int(round(5.0 * director.get_project(project_id)["fps"]))
    director._persist_scenes(project_id, scene, reason="collaudo: testo e durata")
    typography_studio.salva(
        director,
        project_id,
        {
            "scene": {
                "3": {
                    "stile": {
                        "posizione": "top",
                        "dimensione": 70,
                        "contrasto": {"automatico": False, "colore": ORO},
                    }
                }
            },
            "motivo": "collaudo: il testo della scena 3 cambia posizione e colore",
        },
    )

    from kora_studio.agents import render_state

    cartella = director.project_dir_for(project_id)
    stato_prima = render_state.stato(director.get_project(project_id), cartella)
    esito_b = production_json.produci_da_json(director, project_id)
    mp4_b = BASE / "render_B.mp4"
    if esito_b.get("mp4"):
        shutil.copy2(esito_b["mp4"], mp4_b)
    stato_dopo = render_state.stato(director.get_project(project_id), cartella)
    print(f"render B: {mp4_b} · ok={esito_b.get('ok')}")

    # --- misure ------------------------------------------------------------ #
    if mp4_a.is_file() and mp4_b.is_file():
        # scena 3: parte a 5 s (3 s + 2 s)
        fa = misura(fotogramma(mp4_a, 6.0, BASE / "a_s3.png"))
        fb = misura(fotogramma(mp4_b, 6.0, BASE / "b_s3.png"))
        print(f"A scena 3: {fa}\nB scena 3: {fb}")
        verifica(
            "A · il testo arriva dove dice il pannello (in basso)",
            fa["chiari"] > 50 and fa["y_medio"] > fa["altezza"] * 0.65,
            f"y medio {fa['y_medio']} su {fa['altezza']} (atteso > {int(fa['altezza'] * 0.65)})",
        )
        verifica(
            "B · il testo è in alto dopo la modifica",
            fb["chiari"] > 50 and fb["y_medio"] < fb["altezza"] * 0.4,
            f"y medio {fb['y_medio']} su {fb['altezza']} (atteso < {int(fb['altezza'] * 0.4)})",
        )
        verifica(
            "B · colore manuale blu rispettato",
            fb["blu"] > 40 and fb["chiari"] > 50,
            f"pixel blu {fb['blu']} · rossi {fb['rossi']}",
        )
        verifica(
            "B · il testo è cambiato davvero",
            abs(fb["chiari"] - fa["chiari"]) > 30 or fb["blu"] != fa["blu"],
            f"pixel chiari A {fa['chiari']} · B {fb['chiari']}",
        )
        durata_a, durata_b = durata_mp4(mp4_a), durata_mp4(mp4_b)
        verifica(
            "B · la durata segue la modifica (scena 3 da 4 a 5 s)",
            durata_b - durata_a > 0.7,
            f"A {durata_a:.3f} s · B {durata_b:.3f} s",
        )
        # ultima scena: payoff e dissolvenza
        ultimo = misura(fotogramma(mp4_a, max(0.0, durata_a - 0.6), BASE / "a_outro.png"))
        fascia_outro = fascia(BASE / "a_outro.png", 0.55, 0.60)
        verifica(
            "A · nessun payoff ridisegnato sopra il logo",
            fascia_outro < 60,
            f"{fascia_outro} pixel chiari nella fascia 0,55–0,60 (prima erano 2190)",
        )
        finale = misura(fotogramma(mp4_b, max(0.0, durata_b - 0.15), BASE / "b_fine.png"))
        centro = misura(fotogramma(mp4_b, max(0.0, durata_b - 1.6), BASE / "b_penultimo.png"))
        verifica(
            "B · la dissolvenza finale scurisce davvero",
            finale["chiari"] <= max(1, centro["chiari"] // 2),
            f"pixel chiari a -0,15 s {finale['chiari']} · a -1,6 s {centro['chiari']}",
        )

    # --- stato del render (C8) -------------------------------------------- #
    verifica(
        "C8 · dopo la modifica il video risulta obsoleto",
        stato_prima.get("stato") == "obsoleto",
        f"stato: {stato_prima.get('stato')} · {stato_prima.get('messaggio')}",
    )
    verifica(
        "C8 · dopo il render B torna aggiornato, con la revisione",
        stato_dopo.get("stato") == "aggiornato" and stato_dopo.get("revisione_video"),
        f"stato: {stato_dopo.get('stato')} · revisione {stato_dopo.get('revisione_video')}",
    )

    # --- firma sonora (C12) ------------------------------------------------ #
    firma = esito_b.get("firma") or {}
    verifica(
        "C12 · firma riusata, zero chiamate Cartesia",
        bool(firma.get("riuso")) and int(firma.get("chiamate_api") or 0) == 0,
        f"riuso={firma.get('riuso')} · chiamate={firma.get('chiamate_api')} · "
        f"durata={firma.get('durata_sec')}",
    )
    verifica(
        "C12 · il manifest dichiara SHA-256 e integrità dell'asset",
        bool(firma.get("sha256")) and firma.get("integrita") is not None,
        f"sha256={str(firma.get('sha256'))[:16]}… · integro={firma.get('integrita')} "
        f"(asset di collaudo, non quello ufficiale)",
    )
    # il JSON dichiara «KORA. The Art of Being.» mentre l'asset approvato è stato
    # prodotto con «Kora. The Art of Being.»: la differenza si dichiara, non si nasconde
    testo_manifest = str((firma.get("config") or {}).get("testo") or "")
    approvata = firma.get("impronta_parametri") == sonic_signature.IMPRONTA_APPROVATA
    verifica(
        "C12 · i parametri dichiarati coincidono con la firma approvata, o lo dicono",
        approvata or testo_manifest != sonic_signature.TESTO_FIRMA,
        f"impronta {firma.get('impronta_parametri')} · testo nel progetto «{testo_manifest}» · "
        f"testo approvato «{sonic_signature.TESTO_FIRMA}»",
    )

    # --- cestino (C9) ------------------------------------------------------ #
    try:
        cestinato = director.cestina_progetto(project_id, motivo="collaudo")
        attivi = [p["id"] for p in director.list_projects()]
        nel_cestino = [p["id"] for p in director.elenco_cestino()]
        ripristinato = director.ripristina_progetto(project_id)
        tornato = director.get_project(project_id) is not None
        verifica(
            "C9 · eliminazione logica, cestino e ripristino",
            cestinato.get("ok") and project_id not in attivi and project_id in nel_cestino
            and ripristinato.get("ok") and tornato,
            f"nel cestino: {project_id in nel_cestino} · ripristinato: {tornato} · "
            f"video conservato: {Path(cestinato.get('spostati', [''])[0] if cestinato.get('spostati') else '').exists() if cestinato.get('spostati') else 'n/d'}",
        )
        try:
            director.svuota_cestino(project_id, conferma="")
            verifica("C9 · l'eliminazione definitiva chiede conferma", False, "accettata senza conferma")
        except (PermissionError, ValueError):
            verifica("C9 · l'eliminazione definitiva chiede conferma", True, "rifiutata senza il titolo")
    except Exception as errore:  # pragma: no cover
        verifica("C9 · cestino e ripristino", False, f"errore: {errore}")

    # --- duplicazione e revisioni (C10) ------------------------------------ #
    try:
        copia = director.duplica_progetto(project_id, titolo="Teaser 01 (copia)")
        nuovo = director.get_project(copia["project_id"])
        verifica(
            "C10 · duplicazione indipendente",
            copia.get("ok") and nuovo and nuovo["id"] != project_id
            and len(nuovo["storyboard"]) == len(director.get_project(project_id)["storyboard"]),
            f"nuovo progetto {copia.get('project_id')} con {len(nuovo['storyboard']) if nuovo else 0} scene",
        )
        versioni = director.get_project_versions(project_id)
        if len(versioni) >= 2:
            confronto = director.confronta_versioni(project_id, versioni[-1]["version"])
            verifica(
                "C10 · confronto fra revisioni",
                isinstance(confronto.get("confronto"), list),
                f"{len(confronto['confronto'])} differenze fra revisione {versioni[-1]['version']} e stato attuale",
            )
        else:
            verifica("C10 · confronto fra revisioni", False, f"solo {len(versioni)} revisioni salvate")
    except Exception as errore:  # pragma: no cover
        verifica("C10 · duplicazione e confronto", False, f"errore: {errore}")

    # --- anteprime: stabilità ---------------------------------------------- #
    try:
        import hashlib

        impronte: list[str] = []
        errori = 0
        inizio = time.time()
        for _ in range(100):
            try:
                esito = typography_studio.anteprima(director, project_id, {"scena": 3, "indice": 0, "secondo": 0.5})
                dati = esito.get("immagine") or b""
                if isinstance(dati, str):
                    dati = dati.encode()
                impronte.append(hashlib.sha256(dati).hexdigest())
            except Exception:
                errori += 1
        distinte = len(set(impronte))
        verifica(
            "Anteprime · 100 richieste, zero errori, zero divergenze",
            errori == 0 and distinte == 1,
            f"{len(impronte)} risposte, {errori} errori, {distinte} impronte distinte, "
            f"{time.time() - inizio:.1f} s",
        )
    except Exception as errore:  # pragma: no cover
        verifica("Anteprime · stabilità", False, f"errore: {errore}")

    # --- riepilogo --------------------------------------------------------- #
    superati = sum(1 for _, ok, _ in RISULTATI if ok)
    riepilogo = {
        "progetto": project_id,
        "mp4_a": str(mp4_a),
        "mp4_b": str(mp4_b),
        "verifiche": [{"titolo": t, "ok": ok, "dettaglio": d} for t, ok, d in RISULTATI],
        "superate": superati,
        "totali": len(RISULTATI),
    }
    (BASE / "riepilogo.json").write_text(json.dumps(riepilogo, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{superati}/{len(RISULTATI)} verifiche superate · {BASE}")
    return 0 if superati == len(RISULTATI) else 1


if __name__ == "__main__":
    raise SystemExit(main())
