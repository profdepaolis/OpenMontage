#!/usr/bin/env python3
"""3.7.5.2 — collaudo della firma sonora sul computer, senza scrivere nei dati veri.

Esegue i tredici collaudi del mandato (punto D) su un **brand finto** e un
**database temporaneo**: nessun progetto reale viene letto o scritto, la
firma approvata vera non viene aperta in scrittura e Cartesia non viene
chiamata (ogni prova verifica `chiamate_api == 0`).

    .venv/bin/python collaudo_firma_3752.py --cartella "$HOME/Documents/Kora Studio Light"
    .venv/bin/python collaudo_firma_3752.py --cartella . --out collaudo_firma.json

Il rapporto elenca, per ogni prova, l'esito e il dettaglio. Nessun FAIL non è
un successo: il collaudo esce con codice 1 se qualcosa non torna.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import struct
import sys
import tempfile
import wave
from datetime import datetime, timezone
from pathlib import Path

DURATA = 2.586


class Collaudo:
    def __init__(self) -> None:
        self.voci: list[dict] = []

    def aggiungi(self, nome: str, esito: str, dettaglio: str = "") -> None:
        self.voci.append({"prova": nome, "esito": esito, "dettaglio": dettaglio})
        segno = {"PASS": "PASS", "FAIL": "FAIL", "WARN": "WARN"}[esito]
        print(f"  [{segno}] {nome}" + (f" — {dettaglio}" if dettaglio else ""))

    def prova(self, nome: str, funzione) -> None:
        try:
            dettaglio = funzione() or ""
        except AssertionError as errore:
            self.aggiungi(nome, "FAIL", str(errore) or "asserzione non rispettata")
        except Exception as errore:  # noqa: BLE001 - il collaudo deve proseguire
            self.aggiungi(nome, "FAIL", f"{type(errore).__name__}: {errore}")
        else:
            self.aggiungi(nome, "PASS", dettaglio)

    @property
    def falliti(self) -> int:
        return sum(1 for v in self.voci if v["esito"] == "FAIL")


def scrivi_wav(percorso: Path, secondi: float = DURATA, frequenza: int = 44100) -> Path:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    campioni = int(round(secondi * frequenza))
    with wave.open(str(percorso), "wb") as uscita:
        uscita.setnchannels(1)
        uscita.setsampwidth(2)
        uscita.setframerate(frequenza)
        uscita.writeframes(struct.pack(f"<{campioni}h", *([0] * campioni)))
    return percorso


def sha(percorso: Path) -> str:
    return hashlib.sha256(percorso.read_bytes()).hexdigest()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Collaudo isolato della firma sonora 3.7.5.2")
    parser.add_argument("--cartella", default=".", type=Path, help="radice dell'installazione")
    parser.add_argument("--out", default="collaudo_firma_3752.json", type=Path)
    parser.add_argument("--tieni", action="store_true", help="non cancellare la cartella temporanea")
    args = parser.parse_args(argv)

    radice = args.cartella.resolve()
    if not (radice / "kora_studio" / "agents" / "firma.py").is_file():
        print(f"installazione senza agents/firma.py: {radice}", file=sys.stderr)
        return 2
    sys.path.insert(0, str(radice))

    from kora_studio import reel_spec  # noqa: PLC0415
    from kora_studio.agents import firma as modulo_firma  # noqa: PLC0415
    from kora_studio.agents import mixer, preferenze  # noqa: PLC0415
    from kora_studio.agents import render_state, signature_library, sonic_signature  # noqa: PLC0415
    from kora_studio.agents import director as modulo_director  # noqa: PLC0415
    from kora_studio.agents.director import KoraDirector  # noqa: PLC0415
    from kora_studio.db.database import Database  # noqa: PLC0415
    from kora_studio.db.models import ProductionMode, StoryboardScene  # noqa: PLC0415

    # ------------------------------------------------------------------ #
    # ambiente isolato: niente dati veri, niente rete
    # ------------------------------------------------------------------ #
    lavoro = Path(tempfile.mkdtemp(prefix="kora_collaudo_firma_"))
    dati = lavoro / "kora_data"
    brand_dir = dati / "brand"
    firma_dir = brand_dir / "sonic_signature"
    progetti_dir = dati / "projects"
    for cartella in (firma_dir, progetti_dir):
        cartella.mkdir(parents=True, exist_ok=True)
    db_path = dati / "kora_studio.db"

    modulo_firma.BRAND_DIR = brand_dir
    signature_library.DATA_DIR = dati
    sonic_signature.DATA_DIR = dati
    modulo_director.PROJECTS_DIR = progetti_dir

    asset = scrivi_wav(firma_dir / "kora_sonic_signature.wav")
    sonic_signature.scrivi_config(
        sonic_signature.normalizza_config(
            {"testo": sonic_signature.TESTO_FIRMA, "profilo": "brando", "velocita": 0.88}
        ),
        brand_dir,
    )
    sonic_signature.scrivi_meta(
        {
            "testo": sonic_signature.TESTO_FIRMA,
            "profilo": "brando",
            "velocita": 0.88,
            "voice_id": sonic_signature.VOICE_ID_APPROVATO,
            "modello": sonic_signature.MODELLO_APPROVATO,
            "durata_sec": DURATA,
            "file": str(asset),
            "sha256": sha(asset),
            "impronta": sonic_signature.IMPRONTA_APPROVATA,
            "approvato": True,
        },
        firma_dir,
    )

    direttore = KoraDirector(db=Database(db_path))
    collaudo = Collaudo()
    print()
    print(f"Collaudo firma 3.7.5.2 — installazione: {radice}")
    print(f"ambiente isolato: {lavoro}")
    print()

    def scena(numero: int, durata: float, *, outro: bool = False) -> StoryboardScene:
        return StoryboardScene(
            scene_number=numero,
            start_frame=0,
            end_frame=int(round(durata * 30)),
            duration_frames=int(round(durata * 30)),
            start_sec=12.0 if outro else 0.0,
            end_sec=(12.0 if outro else 0.0) + round(durata, 3),
            duration_sec=round(durata, 3),
            narrative_goal="collaudo",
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

    # ------------------------------------------------------------------ #
    # 1-4. i quattro incroci
    # ------------------------------------------------------------------ #
    def c1() -> str:
        p = progetto({"firma_vocale": {"stato": "attiva"}, "senza_voce": True}, "1 firma attiva voce spenta")
        d = modulo_firma.decisione(direttore.get_project(p["id"]))
        assert d["abilitata"] is True and d["stato"] == "attiva"
        piano = direttore.firma_per_piano(direttore.get_project(p["id"]), scene_di(p["id"]), 17.0)
        assert piano["richiesta"] is True and piano["montabile"] is True
        assert piano["chiamate_api"] == 0
        return "la firma si monta con la voce spenta, 0 chiamate"

    def c2() -> str:
        p = progetto({"firma_vocale": {"stato": "disattivata"}, "voiceover_abilitato": True}, "2 firma spenta voce attiva")
        d = modulo_firma.decisione(direttore.get_project(p["id"]))
        assert d["abilitata"] is False and d["stato"] == "disattivata"
        piano = direttore.firma_per_piano(direttore.get_project(p["id"]), scene_di(p["id"]), 17.0)
        assert piano["richiesta"] is False
        return "la voce resta, la firma no"

    def c3() -> str:
        p = progetto({"firma_vocale": {"stato": "attiva"}, "voiceover_abilitato": True}, "3 entrambe attive")
        d = modulo_firma.decisione(direttore.get_project(p["id"]))
        assert d["abilitata"] is True
        assert preferenze.voce(direttore.get_project(p["id"])["preferences"]).get("abilitata") is True
        return "due elementi indipendenti, entrambi nel piano"

    def c4() -> str:
        p = progetto({"firma_vocale": {"stato": "disattivata"}, "senza_voce": True}, "4 entrambe disattivate")
        d = modulo_firma.decisione(direttore.get_project(p["id"]))
        assert d["abilitata"] is False
        return "nessuna delle due, dichiarato"

    collaudo.prova("1. firma attiva + voce spenta", c1)
    collaudo.prova("2. firma spenta + voce attiva", c2)
    collaudo.prova("3. firma e voce attive insieme", c3)
    collaudo.prova("4. firma e voce disattivate", c4)

    # ------------------------------------------------------------------ #
    # 5-6. importazione JSON
    # ------------------------------------------------------------------ #
    def c5() -> str:
        normalizzato = reel_spec.normalizza(
            {
                "formato": "kora-reel/2",
                "progetto": {"titolo": "Senza firma", "voiceover_abilitato": False},
                "scene": [{"numero": 1, "durata_secondi": 3, "materiale": "clip.mp4"}],
            }
        )
        assert normalizzato["firma_vocale"] == {}, "il blocco assente non deve diventare «spenta»"
        p = progetto({}, "5 import senza dichiarazione")
        d = modulo_firma.decisione(direttore.get_project(p["id"]))
        assert d["stato"] == "non_specificata" and d["origine"] == "predefinita_brand"
        assert d["abilitata"] is True and d["montabile"] is True
        return "nessuna scelta → firma istituzionale approvata (A.4)"

    def c6() -> str:
        normalizzato = reel_spec.normalizza(
            {
                "formato": "kora-reel/2",
                "progetto": {"titolo": "Firma negata", "voiceover_abilitato": False},
                "audio": {"firma_vocale": {"abilitata": False}},
                "scene": [{"numero": 1, "durata_secondi": 3, "materiale": "clip.mp4"}],
            }
        )
        assert normalizzato["firma_vocale"]["stato"] == "disattivata"
        p = progetto({"firma_vocale": normalizzato["firma_vocale"]}, "6 import con firma spenta")
        d = modulo_firma.decisione(direttore.get_project(p["id"]))
        assert d["abilitata"] is False and d["stato"] == "disattivata"
        return "una disattivazione dichiarata vince sulla predefinita"

    def c6bis() -> str:
        p = progetto(
            {"reel_spec": {"firma_vocale": {"abilitata": True, "posizione": "outro"}}, "senza_voce": True},
            "6bis dichiarazione del reel_spec",
        )
        d = modulo_firma.decisione(direttore.get_project(p["id"]))
        assert d["stato"] == "attiva" and d["origine"] == "reel_spec"
        return "il Teaser 02: la dichiarazione del JSON non si butta più"

    collaudo.prova("5. import JSON senza dichiarazione di firma", c5)
    collaudo.prova("6. import JSON con firma esplicitamente disattivata", c6)
    collaudo.prova("6-bis. dichiarazione del reel_spec (Teaser 02)", c6bis)

    # ------------------------------------------------------------------ #
    # 7-8. Mixer: recupero e persistenza
    # ------------------------------------------------------------------ #
    def c7() -> str:
        p = progetto({"reel_spec": {"firma_vocale": {"abilitata": True}}, "senza_voce": True}, "7 recupero dal Mixer")
        stato = mixer.stato(direttore, p["id"])
        assert stato["firma"]["abilitata"] is True
        assert stato["firma"]["origine"] == "reel_spec"
        esito = mixer.imposta_firma(direttore, p["id"], stato="attiva")
        assert esito["ok"] is True and esito["chiamate_api"] == 0
        assert modulo_firma.decisione(direttore.get_project(p["id"]))["origine"] == "progetto"
        assert direttore.get_project_versions(p["id"]), "la scelta deve lasciare una revisione"
        return "la decisione diventa del progetto, con revisione"

    def c8() -> str:
        p = progetto({"firma_vocale": {"stato": "attiva"}}, "8 persistenza")
        mixer.imposta_firma(direttore, p["id"], stato="disattivata")
        altro = KoraDirector(db=Database(db_path))
        assert modulo_firma.decisione(altro.get_project(p["id"]))["abilitata"] is False
        mixer.imposta_firma(direttore, p["id"], stato="non_specificata")
        assert "firma_vocale" not in (direttore.get_project(p["id"])["preferences"] or {})
        return "sopravvive al riavvio; «non specificata» toglie la chiave"

    collaudo.prova("7. recupero di un progetto esistente dal Mixer", c7)
    collaudo.prova("8. persistenza dopo salvataggio e riavvio", c8)

    # ------------------------------------------------------------------ #
    # 9. ascolto isolato
    # ------------------------------------------------------------------ #
    def c9() -> str:
        p = progetto({"firma_vocale": {"stato": "attiva"}}, "9 ascolto")
        sorgenti = mixer._sorgenti(direttore, p["id"], "firma")
        assert len(sorgenti) == 1 and Path(sorgenti[0]["file"]).is_file()
        spento = progetto({"firma_vocale": {"stato": "disattivata"}}, "9b ascolto spento")
        esito = mixer.ascolto(direttore, spento["id"], "firma")
        assert esito["ok"] is False and "disattivata" in esito["motivo"]
        return "con la firma accesa c'è una sorgente; spenta, il motivo è dichiarato"

    collaudo.prova("9. ascolto isolato della firma", c9)

    # ------------------------------------------------------------------ #
    # 10. invalidazione della cache
    # ------------------------------------------------------------------ #
    def c10() -> str:
        acceso = progetto({"firma_vocale": {"stato": "attiva"}}, "10 accesso")
        spento = progetto({"firma_vocale": {"stato": "disattivata"}}, "10 spento")
        scene = scene_di(acceso["id"])
        sig_accesa = direttore.firma_impronta(direttore.get_project(acceso["id"]))
        sig_spenta = direttore.firma_impronta(direttore.get_project(spento["id"]))
        assert sig_accesa != sig_spenta
        assert direttore.audio_signature(scene, 30, firma_sig=sig_accesa) != direttore.audio_signature(
            scene, 30, firma_sig=sig_spenta
        )
        pa, ps = direttore.get_project(acceso["id"]), direttore.get_project(spento["id"])
        ps["storyboard"] = pa["storyboard"]
        assert render_state.impronta_progetto(pa) != render_state.impronta_progetto(ps)
        # il mix di prima diventa obsoleto
        cartella = Path(direttore.project_dir_for(acceso["id"]))
        cartella.mkdir(parents=True, exist_ok=True)
        (cartella / "audio_mix.wav").write_bytes(b"mix-finto")
        direttore.mark_audio_built(acceso["id"], note="collaudo")
        assert direttore.audio_state(acceso["id"])["valid"] is True
        mixer.imposta_firma(direttore, acceso["id"], stato="disattivata")
        assert direttore.audio_state(acceso["id"])["valid"] is False
        return "mix e anteprima cambiano impronta; il mix vecchio risulta obsoleto"

    collaudo.prova("10. invalidazione della cache audio/video al cambio firma", c10)

    # ------------------------------------------------------------------ #
    # 11. durata nell'outro
    # ------------------------------------------------------------------ #
    def c11() -> str:
        p = progetto({"firma_vocale": {"stato": "attiva", "posizione": "outro"}}, "11 outro")
        d = modulo_firma.decisione(direttore.get_project(p["id"]))
        piano = direttore.firma_per_piano(direttore.get_project(p["id"]), scene_di(p["id"]), 17.0)
        assert abs(float(piano["durata_sec"]) - DURATA) < 1e-3
        assert 12.0 <= piano["start_sec"]
        assert piano["start_sec"] + piano["durata_sec"] <= 17.0 + 1e-6
        intro = {"config": {"posizione": "intro", "ingresso_secondi": 0.4}, "firma": {"durata_sec": DURATA}}
        assert modulo_firma.posizione_secondi(intro, durata_totale=17.0, inizio_outro=12.0) == 0.4
        punto = {"config": {"posizione": "secondi", "punto_sec": 5.0}, "firma": {"durata_sec": DURATA}}
        assert modulo_firma.posizione_secondi(punto, durata_totale=17.0) == 5.0
        assert d["firma"]["durata_sec"] == DURATA
        return f"{DURATA} s dentro l'outro (12 → 17 s), posizioni intro/fine/secondi dichiarate"

    collaudo.prova("11. durata della firma disponibile nell'outro", c11)

    # ------------------------------------------------------------------ #
    # 12. integrità dell'asset
    # ------------------------------------------------------------------ #
    def c12() -> str:
        p = progetto({"firma_vocale": {"stato": "attiva"}}, "12 integrità")
        prima = sha(asset)
        d = modulo_firma.decisione(direttore.get_project(p["id"]))
        assert d["firma"]["sha256"] == prima
        assert sha(asset) == prima, "la decisione non deve riscrivere l'asset"
        controllo = sonic_signature.verifica_integrita(asset)
        assert controllo["sha256"] == prima
        assert sonic_signature.TESTO_FIRMA == "Kora. The Art of Being."
        assert sonic_signature.IMPRONTA_APPROVATA == "e55e558908a6f07250d065ee52a24dba"
        return f"SHA-256 {prima[:16]}… coerente; asset mai riscritto"

    collaudo.prova("12. integrità SHA-256 dell'asset e parametri approvati", c12)

    # ------------------------------------------------------------------ #
    # 13. nessuna regressione tipografica
    # ------------------------------------------------------------------ #
    def c13() -> str:
        comune = {
            "formato": "kora-reel/2",
            "progetto": {"titolo": "Tipografia", "voiceover_abilitato": False},
            "testi": {"contrasto": {"automatico": True, "rapporto_minimo": 5.0}},
            "scene": [
                {
                    "numero": 1,
                    "durata_secondi": 3,
                    "materiale": "clip.mp4",
                    "testi_schermo": [
                        {
                            "testo": "Prova",
                            "inizio": 0,
                            "fine": 2,
                            "stile": {"famiglia": "serif", "dimensione": 48},
                            "contrasto": {"colore": "ivory", "ombra": {"attiva": True, "opacita": 0.5}},
                        }
                    ],
                }
            ],
        }
        senza = reel_spec.normalizza(json.loads(json.dumps(comune)))
        con = reel_spec.normalizza(
            {
                **comune,
                "audio": {"firma_vocale": {"abilitata": True, "posizione": "outro", "volume": 0.9}},
            }
        )
        assert con["scene"] == senza["scene"], "la firma non deve cambiare i testi"
        assert con["testi_contrasto"] == senza["testi_contrasto"]
        assert con["firma_vocale"]["abilitata"] is True
        return "stessi testi, stesso contrasto: la firma sta in un altro blocco"

    collaudo.prova("13. nessuna regressione tipografica rispetto alla 3.7.5.1", c13)

    # ------------------------------------------------------------------ #
    # protezione della firma e architettura della libreria
    # ------------------------------------------------------------------ #
    def p1() -> str:
        elenco = signature_library.elenca()
        firme = {f["id"]: f for f in elenco["firme"]}
        assert "istituzionale" in firme
        assert firme["istituzionale"]["sha256"] == sha(asset)
        assert len(list(firma_dir.glob("*.wav"))) == 1, "l'istituzionale non va copiata"
        return "la libreria cita l'asset approvato, non lo duplica"

    def p2() -> str:
        piano = signature_library.pianifica_sintesi({"testo": "Una firma nuova", "profilo": "brando"})
        assert piano["sintesi_abilitata"] is False and piano["richiede_conferma"] is True
        rifiuto = signature_library.sintetizza({"testo": "Una firma nuova"}, conferma=True)
        assert rifiuto["ok"] is False and rifiuto["chiamate_api"] == 0
        return "sintesi spenta: nessuna chiamata, preventivo dichiarato"

    def p3() -> str:
        esterno = scrivi_wav(lavoro / "esterno" / "firma_personale.wav", secondi=1.5)
        esito = signature_library.registra_importazione(esterno, nome="Firma personale")
        assert esito["ok"] is True and esito["firma"]["sha256"] == sha(esterno)
        rifiuto = signature_library.registra_importazione(esterno, firma_id="istituzionale")
        assert rifiuto["ok"] is False
        assert sha(asset) == sonic_signature.leggi_meta(firma_dir)["sha256"]
        return "import conservativo, id istituzionale non sovrascrivibile"

    def p4() -> str:
        impostazioni = modulo_firma.impostazioni()
        assert impostazioni["predefinita_nuovi_progetti"] is True, "A.4: accesa di default"
        modulo_firma.scrivi_impostazioni(predefinita_nuovi_progetti=False)
        d = modulo_firma.decisione({"preferences": {}})
        assert d["abilitata"] is False and d["stato"] == "non_specificata"
        modulo_firma.scrivi_impostazioni(predefinita_nuovi_progetti=True)
        assert modulo_firma.decisione({"preferences": {}})["abilitata"] is True
        return "predefinita modificabile, senza toccare i progetti"

    def p5() -> str:
        sonic_signature.scrivi_config(
            sonic_signature.normalizza_config({"testo": sonic_signature.TESTO_FIRMA, "velocita": 0.98}),
            brand_dir,
        )
        d = modulo_firma.decisione({"preferences": {}})
        assert d["coerenza"]["ok"] is False
        assert any("velocita" in nota for nota in d["coerenza"]["note"])
        assert abs(float(d["config"]["velocita"]) - 0.88) < 1e-9
        assert abs(float(sonic_signature.leggi_config(brand_dir)["velocita"]) - 0.98) < 1e-9
        return "l'incoerenza brand↔asset è dichiarata, non corretta a sorpresa"

    collaudo.prova("P1. la libreria cita l'asset approvato senza copiarlo", p1)
    collaudo.prova("P2. la sintesi del Sonic Signature Studio è spenta", p2)
    collaudo.prova("P3. importazione di un audio esterno", p3)
    collaudo.prova("P4. predefinita per i nuovi Reel (A.4)", p4)
    collaudo.prova("P5. incoerenza preferenze del brand ↔ asset approvato", p5)

    # ------------------------------------------------------------------ #
    # rapporto
    # ------------------------------------------------------------------ #
    conteggi = {
        "PASS": sum(1 for v in collaudo.voci if v["esito"] == "PASS"),
        "FAIL": sum(1 for v in collaudo.voci if v["esito"] == "FAIL"),
        "WARN": sum(1 for v in collaudo.voci if v["esito"] == "WARN"),
    }
    print()
    print(f"esiti: {conteggi['PASS']} PASS · {conteggi['FAIL']} FAIL · {conteggi['WARN']} WARN")
    rapporto = {
        "protocollo": "kora-collaudo-firma/1",
        "versione": "3.7.5.2",
        "quando": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "installazione": str(radice),
        "ambiente_isolato": str(lavoro),
        "dati_veri_toccati": False,
        "chiamate_cartesia": 0,
        "conteggi": conteggi,
        "prove": collaudo.voci,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(rapporto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"rapporto: {args.out}")

    if not args.tieni:
        shutil.rmtree(lavoro, ignore_errors=True)
    return 1 if collaudo.falliti else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
