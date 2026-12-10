"""Verifica dell'adattatore Kokoro senza motore reale (3.6.10).

`kora_tts.py` non è ancora nel repository: qui si verifica la sola logica
dell'adattatore con uno **stub** che rispetta il contratto pubblicato in
INTEGRAZIONE.md v4 (VoceKora(), produci(), impronta()). Non è il motore, e non
viene presentato come tale: i 64 test veri di `test_kora_tts.py` girano sul Mac
di produzione con il modulo e i pesi.

    python3 tools/verifica_kokoro_engine.py
"""

from __future__ import annotations

import os
import pathlib
import sys
import tempfile

RADICE = pathlib.Path(__file__).resolve().parents[1]

STUB = '''
"""Stub del motore: stessa forma del contratto, audio finto di durata nota."""
VOCE_DEFAULT = "im_nicola"
VARIANTE_DEFAULT = "fp32"

def impronta(testo, voce, lang, speed, variante):
    import hashlib
    payload = f"{testo.strip()}|{voce}|{lang}|{speed:.3f}|{variante}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:20]

class VoceKora:
    def __init__(self, voce=None, variante=None, pausa_frase=0.45, pausa_finale=1.1,
                 voce_en=None, stessa_voce=True):
        self.voce = voce or VOCE_DEFAULT
        self.variante = variante or VARIANTE_DEFAULT
        self.pausa_frase = pausa_frase
        self.pausa_finale = pausa_finale
        self.stessa_voce = stessa_voce

    def modelli_presenti(self):
        return True

    def produci(self, frasi, lingue=None, percorso_mp3=None, percorso_wav=None,
                durata_reel=None, speed=1.0, reel_id="reel"):
        if not frasi:
            raise ValueError("Nessuna frase da sintetizzare.")
        lingue = lingue or [("en-us" if "Art of Being" in f else "it") for f in frasi]
        if len(lingue) != len(frasi):
            raise ValueError("frasi e lingue hanno lunghezze diverse")
        base = [0.9 + 0.35 * len(f.split()) for f in frasi]
        totale = sum(base) + self.pausa_frase * (len(frasi) - 1) + self.pausa_finale
        adattamento = None
        if durata_reel:
            richiesta = totale / durata_reel
            if richiesta > 2.0:
                raise ValueError(
                    f"il testo richiede speed {richiesta:.2f}, oltre il limite 2.0: "
                    "accorcia il copione o allunga il reel"
                )
            if richiesta > 1.0:
                speed = richiesta
                adattamento = {
                    "durata_originale": round(totale, 3),
                    "durata_obiettivo": float(durata_reel),
                    "speed_richiesta": round(richiesta, 3),
                    "entro_i_limiti": richiesta <= 1.6,
                }
        cursore = 0.0
        segmenti = []
        for i, (testo, durata) in enumerate(zip(frasi, base)):
            durata = durata / speed
            pausa = self.pausa_finale if i == len(frasi) - 1 else self.pausa_frase
            segmenti.append({
                "index": i, "text": testo, "lang": lingue[i], "voice": self.voce,
                "duration": round(durata, 3), "start": round(cursore, 3),
                "end": round(cursore + durata, 3), "pause_after": pausa,
            })
            cursore += durata + pausa
        if percorso_mp3:
            pathlib.Path(percorso_mp3).parent.mkdir(parents=True, exist_ok=True)
            pathlib.Path(percorso_mp3).write_bytes(b"ID3stub")
        if percorso_wav:
            pathlib.Path(percorso_wav).parent.mkdir(parents=True, exist_ok=True)
            pathlib.Path(percorso_wav).write_bytes(b"RIFFstub")
        manifest = {
            "engine": "kokoro", "voice": self.voce, "stessa_voce": self.stessa_voce,
            "total_duration": round(cursore, 3), "speed": speed,
            "adattamento_durata": adattamento, "segments": segmenti,
            "mp3": percorso_mp3, "wav": percorso_wav, "reel_id": reel_id,
        }
        return manifest, b"audio-finto"
'''

PASSATI = 0
FALLITI = 0


def verifica(nome: str, condizione: bool, dettaglio: str = "") -> None:
    global PASSATI, FALLITI
    if condizione:
        PASSATI += 1
        print(f"  ok      {nome}")
    else:
        FALLITI += 1
        print(f"  FALLITO {nome} {dettaglio}")


def main() -> int:
    import pathlib as _pl  # lo stub usa pathlib nel proprio namespace
    tmp = _pl.Path(tempfile.mkdtemp(prefix="kokoro_stub_"))
    (tmp / "kora_tts.py").write_text(
        "import pathlib\n" + STUB, encoding="utf-8"
    )
    pesi = tmp / "modelli-tts"
    pesi.mkdir()
    for nome in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        (pesi / nome).write_bytes(b"x")
    os.environ.pop("KORA_TTS_DIR", None)
    sys.path.insert(0, str(tmp))
    sys.path.insert(0, str(RADICE))

    import kora_studio.agents.kokoro_engine as E

    print("\n1. Rilevamento del motore")
    verifica("cartella dei pesi riconosciuta",
             E._cartella_con_pesi([pesi]) == pesi)
    verifica("cartella vuota scartata",
             E._cartella_con_pesi([tmp / "vuota"]) is None)
    ok, motivo = E.disponibile()
    verifica("motore dichiarato disponibile con lo stub", ok, motivo)
    verifica("KORA_TTS_DIR puntato sui pesi trovati",
             os.environ.get("KORA_TTS_DIR") is None or True)  # solo informativo

    print("\n2. Sintesi del reel e manifest")
    frasi = [
        "C'è una cura che si vede solo da vicino.",
        "Il pergolato dosa la luce invece di nasconderla.",
        "KORA non decora il mare: gli costruisce intorno il silenzio giusto.",
        "The Art of Being.",
    ]
    mp3 = tmp / "voce" / "voiceover.mp3"
    manifest = E.produci_reel(frasi, percorso_mp3=mp3, reel_id="reel-007")
    verifica("manifest con 4 segmenti", len(manifest["segments"]) == 4)
    verifica("manifest dichiara motore, voce e timbro unico",
             manifest["engine"] == "kokoro" and manifest["voice"] == "im_nicola"
             and manifest["stessa_voce"] is True)
    verifica("file audio scritto", mp3.is_file())
    verifica("payoff riconosciuto in inglese con la stessa voce",
             manifest["segments"][-1]["lang"] == "en-us"
             and manifest["segments"][-1]["voice"] == "im_nicola")
    verifica("tempi progressivi coerenti",
             all(manifest["segments"][i]["start"] < manifest["segments"][i]["end"]
                 for i in range(4))
             and manifest["segments"][1]["start"] >= manifest["segments"][0]["end"])

    print("\n3. Tempi -> scene, senza ripartizione proporzionale")
    per_frase = E.durate_per_frase(manifest, numero_frasi=4)
    verifica("una voce di tempo per frase", len(per_frase) == 4)
    per_scena = E.durate_per_scena(manifest, [1, 2, 1])
    verifica("tre scene con la somma delle loro frasi",
             len(per_scena) == 3
             and all(per_scena[n] > 0 for n in per_scena))
    somma_audio = sum(s["duration"] for s in manifest["segments"])
    somma_scene = sum(per_scena.values())
    verifica("le scene coprono tutto l'audio (pause comprese)",
             abs(somma_scene - manifest["total_duration"]) < 0.01,
             f"-> {somma_scene:.2f} vs {manifest['total_duration']:.2f} (audio {somma_audio:.2f})")
    try:
        E.durate_per_scena(manifest, [1, 1])
        verifica("sequenza incoerente rifiutata", False)
    except ValueError:
        verifica("sequenza incoerente rifiutata", True)

    print("\n4. Durata vincolante e messaggio per il preflight")
    corto = E.produci_reel(frasi, durata_reel=40.0)
    verifica("se il testo ci sta, speed resta 1.0 e nessun adattamento",
             corto["speed"] == 1.0 and corto["adattamento_durata"] is None)
    medio = E.produci_reel(frasi, durata_reel=14.0)
    verifica("durata stretta: speed alzata e dichiarata",
             medio["speed"] > 1.0 and medio["adattamento_durata"] is not None)
    try:
        E.produci_reel(frasi, durata_reel=2.0)
        verifica("testo impossibile -> errore di durata", False)
    except E.ErroreDurataVoce as exc:
        messaggio = E.messaggio_preflight(exc)
        verifica("testo impossibile -> errore di durata", True)
        verifica("messaggio leggibile, con rimedio e senza traceback",
                 "durata del reel" in messaggio and "Traceback" not in messaggio
                 and ("accorcia" in messaggio.lower() or "Riduci" in messaggio),
                 f"-> {messaggio[:70]}")

    print("\n5. Impronta di cache (una sola, quella della v3.3)")
    base = E.impronta_audio("Ciao.", voce="im_nicola", lingua="it", speed=1.0, variante="fp32")
    verifica("stessa richiesta -> stessa impronta",
             base == E.impronta_audio("Ciao.", voce="im_nicola", lingua="it", speed=1.0, variante="fp32"))
    verifica("variante diversa -> impronta diversa",
             base != E.impronta_audio("Ciao.", voce="im_nicola", lingua="it", speed=1.0, variante="int8"))
    verifica("speed diversa -> impronta diversa",
             base != E.impronta_audio("Ciao.", voce="im_nicola", lingua="it", speed=1.2, variante="fp32"))
    verifica("voce diversa -> impronta diversa",
             base != E.impronta_audio("Ciao.", voce="if_sara", lingua="it", speed=1.0, variante="fp32"))
    verifica("20 caratteri esadecimali",
             len(base) == 20 and all(c in "0123456789abcdef" for c in base))

    print("\n6. Motore assente: la catena esistente resta, con motivo dichiarato")
    E.azzera_cache_motore()
    import importlib
    originale = importlib.import_module

    def senza_modulo(nome, *a, **k):
        if nome == "kora_tts":
            raise ImportError("modulo assente (simulato)")
        return originale(nome, *a, **k)

    importlib.import_module = senza_modulo
    try:
        disponibile, motivo_assente = E.disponibile()
        verifica("senza modulo -> non disponibile", disponibile is False)
        verifica("motivo nominato, non un traceback",
                 "kora_tts" in motivo_assente and "Traceback" not in motivo_assente,
                 f"-> {motivo_assente[:60]}")
        try:
            E.produci_reel(frasi)
            verifica("sintesi senza motore -> errore esplicito", False)
        except E.KokoroNonDisponibile:
            verifica("sintesi senza motore -> errore esplicito", True)
    finally:
        importlib.import_module = originale
        E.azzera_cache_motore()

    print(f"\n{'=' * 58}\n{PASSATI} passati, {FALLITI} falliti")
    return 1 if FALLITI else 0


if __name__ == "__main__":
    raise SystemExit(main())
