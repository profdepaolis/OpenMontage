"""Fase 0-ter · V13 — lo strumento di collaudo Teaser usa una firma di libreria.

R3 della consegna 0-bis: `tools/collaudo_teaser_originale.py` copiava l'asset
ufficiale nella cartella dati temporanea con `carica_esterno`, cioè trattava una
copia dell'istituzionale come «ufficiale del collaudo». Il mandato chiede una
**firma di libreria**, senza sovrascrivere l'istituzionale e senza bypass.

Il test verifica due cose distinte: che lo strumento non usi più quel percorso
(lettura del sorgente) e che il percorso nuovo funzioni davvero su un brand
isolato (prova funzionale con gli stessi passaggi dello strumento).
"""

from __future__ import annotations

import hashlib
import pathlib
import struct
import wave
from pathlib import Path

import pytest

from kora_studio.agents import firma as modulo_firma
from kora_studio.agents import signature_library, sonic_signature
from kora_studio.core import firma_resolver

RADICE = pathlib.Path(__file__).resolve().parents[2]
STRUMENTO = RADICE / "tools/collaudo_teaser_originale.py"


def _wav(percorso: Path, secondi: float = 2.586, ampiezza: int = 1) -> Path:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    campioni = int(round(secondi * 44100))
    with wave.open(str(percorso), "wb") as uscita:
        uscita.setnchannels(1)
        uscita.setsampwidth(2)
        uscita.setframerate(44100)
        uscita.writeframes(struct.pack(f"<{campioni}h", *([ampiezza] * campioni)))
    return percorso


# --------------------------------------------------------------------------- #
# 1. il sorgente dello strumento
# --------------------------------------------------------------------------- #


def test_lo_strumento_non_usa_piu_carica_esterno() -> None:
    """Nessuna **chiamata** a `carica_esterno`: il nome può restare nei commenti."""
    import ast

    sorgente = STRUMENTO.read_text(encoding="utf-8")
    chiamate = [
        nodo
        for nodo in ast.walk(ast.parse(sorgente))
        if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Attribute)
        and nodo.func.attr == "carica_esterno"
    ]
    assert chiamate == []
    assert "registra_importazione" in sorgente
    assert "imposta_predefinita" in sorgente


def test_lo_strumento_dichiara_l_asset_istituzionale_intatto() -> None:
    sorgente = STRUMENTO.read_text(encoding="utf-8")
    assert "Asset istituzionale" in sorgente
    assert "non toccato" in sorgente


# --------------------------------------------------------------------------- #
# 2. la prova funzionale: gli stessi passaggi dello strumento
# --------------------------------------------------------------------------- #


@pytest.fixture()
def brand(tmp_path: Path, monkeypatch):
    data_dir = tmp_path / "kora_data"
    brand_dir = data_dir / "brand"
    firma_dir = brand_dir / "sonic_signature"
    monkeypatch.setattr(modulo_firma, "BRAND_DIR", brand_dir)
    monkeypatch.setattr(sonic_signature, "DATA_DIR", data_dir)
    monkeypatch.setattr(signature_library, "DATA_DIR", data_dir)

    istituzionale = _wav(firma_dir / "kora_sonic_signature.wav", ampiezza=7)
    sha = hashlib.sha256(istituzionale.read_bytes()).hexdigest()
    monkeypatch.setattr(firma_resolver, "SHA_ISTITUZIONALE", sha)
    monkeypatch.setattr(sonic_signature, "SHA256_UFFICIALE", sha)
    sonic_signature.scrivi_meta(
        {
            "file": str(istituzionale),
            "sha256": sha,
            "durata_sec": 2.586,
            "testo": "Kora. The Art of Being.",
            "approvato": True,
        },
        firma_dir,
    )
    return {
        "data_dir": data_dir,
        "brand": brand_dir,
        "istituzionale": istituzionale,
        "sha": sha,
    }


def test_il_collaudo_monta_la_firma_di_libreria_e_lascia_l_istituzionale(brand) -> None:
    prima = brand["istituzionale"].read_bytes()

    # gli stessi passaggi dello strumento: copia → libreria → approvata → predefinita
    copia = _wav(brand["data_dir"] / "firma_da_collaudare.wav", secondi=2.4, ampiezza=3)
    registrata = signature_library.registra_importazione(
        copia, base=brand["brand"], nome="collaudo teaser (file indicato)", approvata=True
    )
    assert registrata["ok"] is True
    voce = registrata["firma"]
    assert signature_library.imposta_predefinita(voce["id"], base=brand["brand"])["ok"] is True

    # il JSON del Reel sceglie quella firma per id, come fa lo strumento
    progetto = {"preferences": {"firma_vocale": {"stato": "attiva", "firma_id": voce["id"]}}}
    decisione = modulo_firma.decisione(progetto)
    assert decisione["abilitata"] is True
    assert decisione["firma"]["id"] == voce["id"]

    esito = firma_resolver.risolvi_per_reel(decisione, client=None)
    assert esito["montabile"] is True
    assert Path(esito["file"]) == Path(voce["file"])
    assert esito["sha256"] == voce["sha256"]
    assert esito["sha256_verificato"] is True
    assert esito["chiamate_api"] == 0
    assert brand["istituzionale"].read_bytes() == prima, "l'asset istituzionale non si tocca"

    # e il file istituzionale non è finito nella libreria: la copia è un file diverso
    assert Path(voce["file"]).resolve() != brand["istituzionale"].resolve()


def test_la_firma_di_libreria_del_collaudo_non_si_promuove_a_istituzionale(brand) -> None:
    """La protezione resta: nessun id «istituzionale» può essere creato in libreria."""
    copia = _wav(brand["data_dir"] / "firma_qualunque.wav", ampiezza=5)
    esito = signature_library.registra_importazione(
        copia, base=brand["brand"], nome="tentativo", firma_id="istituzionale"
    )
    assert esito["ok"] is False
    assert "istituzionale" in esito["motivo"]
    assert brand["istituzionale"].is_file()
    assert hashlib.sha256(brand["istituzionale"].read_bytes()).hexdigest() == brand["sha"]
