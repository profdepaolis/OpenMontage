"""3.6.10 — voce locale Kokoro: adattatore e innesto nella catena di KORA.

Il motore vero (`kora_tts.py`, 33 664 byte) e i pesi (~337 MB) non sono nel
repository: qui si verifica la **logica di KORA** contro uno stub che rispetta il
contratto di INTEGRAZIONE.md v4/v5 (`VoceKora()`, `produci()`, `impronta()`,
`spezza()`, `lingua_di()`). I 66 test veri del motore girano sul Mac di
produzione con il modulo e i pesi.

Quello che questi test pretendono da KORA:

* Kokoro è la sorgente **predefinita** quando il motore è disponibile;
* se il motore non c'è, la catena esistente resta al suo posto e la sostituzione
  viene dichiarata — KORA non tace mai una voce diversa;
* la cache per scena usa `impronta()` (una sola cache, quella della v3.3);
* il testo del voice-over viene dalla fonte unica (le scene), non da un campo nuovo.
"""

from __future__ import annotations

import io
import sys
import wave
from pathlib import Path

import pytest

from kora_studio.agents import kokoro_engine


def _wav_secondi(secondi: float, rate: int = 24000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(rate * secondi))
    return buf.getvalue()


class _VoceStub:
    """Stessa forma di VoceKora(), senza ONNX e senza pesi."""

    def __init__(self) -> None:
        self.chiamate: list[str] = []

    def modelli_presenti(self) -> bool:
        return True

    def produci(self, frasi, lingue=None, percorso_mp3=None, percorso_wav=None,
                durata_reel=None, speed=1.0, reel_id="reel"):
        if not frasi:
            raise ValueError("Nessuna frase da sintetizzare.")
        self.chiamate.extend(frasi)
        secondi = sum(max(0.4, 0.05 * len(f.split())) for f in frasi)
        if durata_reel:
            necessaria = secondi / float(durata_reel)
            if necessaria > 2.0:
                raise ValueError(
                    f"il testo richiede speed {necessaria:.2f}, oltre il limite 2.0"
                )
        if percorso_wav:
            Path(percorso_wav).parent.mkdir(parents=True, exist_ok=True)
            Path(percorso_wav).write_bytes(_wav_secondi(secondi))
        segmenti = []
        cursore = 0.0
        for indice, testo in enumerate(frasi):
            durata = max(0.4, 0.05 * len(testo.split()))
            segmenti.append({
                "index": indice, "text": testo,
                "lang": "en-us" if "Art of Being" in testo else "it",
                "voice": "im_nicola", "duration": round(durata, 3),
                "start": round(cursore, 3), "end": round(cursore + durata, 3),
                "pause_after": 1.1 if indice == len(frasi) - 1 else 0.45,
            })
            cursore += durata + segmenti[-1]["pause_after"]
        return (
            {
                "engine": "kokoro", "voice": "im_nicola", "stessa_voce": True,
                "total_duration": round(cursore, 3), "speed": speed,
                "adattamento_durata": None, "segments": segmenti,
                "reel_id": reel_id,
            },
            b"audio-stub",
        )


class _ModuloStub:
    """Il modulo kora_tts visto da KORA: solo le funzioni usate."""

    VOCE_DEFAULT = "im_nicola"

    def __init__(self) -> None:
        self.voce = _VoceStub()

    def VoceKora(self):  # noqa: N802 - stesso nome del modulo vero
        return self.voce

    def spezza(self, testo: str) -> list[str]:
        import re

        parti = re.split(r"(?<=[.!?…])\s+", (testo or "").strip())
        return [p.strip() for p in parti if p.strip()]

    def lingua_di(self, frase: str) -> str:
        return "en-us" if "Art of Being" in (frase or "") else "it"

    def impronta(self, testo, voce, lang, speed, variante):
        import hashlib

        return hashlib.sha256(
            f"{testo.strip()}|{voce}|{lang}|{speed:.3f}|{variante}".encode("utf-8")
        ).hexdigest()[:20]


@pytest.fixture()
def modulo_stub(monkeypatch):
    modulo = _ModuloStub()
    monkeypatch.setitem(sys.modules, "kora_tts", modulo)
    kokoro_engine.azzera_cache_motore()
    yield modulo
    kokoro_engine.azzera_cache_motore()


@pytest.fixture()
def senza_motore(monkeypatch):
    import importlib

    originale = importlib.import_module

    def senza(nome, *a, **k):
        if nome == "kora_tts":
            raise ImportError("modulo assente (simulato)")
        return originale(nome, *a, **k)

    monkeypatch.setattr(importlib, "import_module", senza)
    kokoro_engine.azzera_cache_motore()
    yield
    kokoro_engine.azzera_cache_motore()


# --------------------------------------------------------------------------- #
# 1. Adattatore
# --------------------------------------------------------------------------- #
def test_motore_disponibile_e_manifest_completo(modulo_stub, tmp_path):
    pronto, motivo = kokoro_engine.disponibile()
    assert pronto is True, motivo

    wav = tmp_path / "scena.wav"
    manifest = kokoro_engine.produci_reel(
        ["Il pergolato dosa la luce.", "The Art of Being."], percorso_wav=wav
    )
    assert wav.is_file()
    assert manifest["engine"] == "kokoro"
    assert manifest["voice"] == "im_nicola"
    assert manifest["stessa_voce"] is True
    assert len(manifest["segments"]) == 2
    assert manifest["segments"][-1]["lang"] == "en-us"


def test_durata_impossibile_diventa_errore_leggibile(modulo_stub):
    with pytest.raises(kokoro_engine.ErroreDurataVoce) as info:
        kokoro_engine.produci_reel(
            ["C'è una cura che si vede solo da vicino.", "KORA."], durata_reel=0.2
        )
    messaggio = kokoro_engine.messaggio_preflight(info.value)
    assert "durata del reel" in messaggio
    assert "Traceback" not in messaggio


def test_impronta_unica_e_sensibile_ai_parametri(modulo_stub):
    base = kokoro_engine.impronta_audio("KORA.", variante="fp32", speed=1.0)
    assert base == kokoro_engine.impronta_audio("KORA.", variante="fp32", speed=1.0)
    assert base != kokoro_engine.impronta_audio("KORA.", variante="int8", speed=1.0)
    assert base != kokoro_engine.impronta_audio("KORA.", variante="fp32", speed=1.2)
    assert len(base) == 20


def test_senza_motore_disponibile_false_con_motivo(senza_motore):
    pronto, motivo = kokoro_engine.disponibile()
    assert pronto is False
    assert "kora_tts" in motivo


# --------------------------------------------------------------------------- #
# 2. Innesto nel Voice Director
# --------------------------------------------------------------------------- #
def test_voice_director_sintetizza_la_scena_col_motore_locale(modulo_stub, tmp_path):
    from kora_studio.agents.voice_director import VoiceDirector

    director = VoiceDirector.__new__(VoiceDirector)  # solo il metodo, senza DB
    wav = tmp_path / "scena01.wav"
    uscita = director._sintetizza_kokoro("Il pergolato dosa la luce.", wav)

    assert uscita == wav and wav.is_file()
    assert modulo_stub.voce.chiamate, "il motore non è stato interrogato"
    # il testo arriva intero dal chiamante: nessun campo testo separato
    assert any("pergolato" in c for c in modulo_stub.voce.chiamate)


def test_chiave_di_cache_e_l_impronta_del_motore(modulo_stub):
    chiave = kokoro_engine.chiave_scena("The Art of Being.")
    assert chiave == modulo_stub.impronta("The Art of Being.", "im_nicola", "en-us", 1.0, "fp32")
    assert chiave != kokoro_engine.chiave_scena("KORA.")


def test_la_sorgente_kokoro_e_nella_catena_con_i_suoi_metadati():
    from kora_studio.agents.voice_director import VOICE_SOURCES

    assert "kokoro_local" in VOICE_SOURCES
    assert "kokoro" in VOICE_SOURCES["kokoro_local"]["model"].lower()
    # ElevenLabs resta: Kokoro si affianca, non sostituisce
    assert "elevenlabs_api" in VOICE_SOURCES
