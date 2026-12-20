"""Fase 0-ter · V12 — protezione della firma istituzionale e firma di libreria.

Due regole che i consumatori devono rispettare **dopo** il ricablaggio:

* l'asset istituzionale si monta solo se il suo SHA-256 è quello approvato, e la
  risoluzione non riscrive mai il file;
* una firma di libreria si monta con l'hash **verificato dal file**, e l'asset
  istituzionale resta intatto;
* nessuna sintesi: `chiamate_api` è 0 anche quando un client viene passato.
"""

from __future__ import annotations

import hashlib
import struct
import wave
from pathlib import Path

import pytest

from kora_studio.agents import signature_library, sonic_signature
from kora_studio.core import firma_resolver


def _wav(percorso: Path, secondi: float = 2.586) -> Path:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    campioni = int(round(secondi * 44100))
    with wave.open(str(percorso), "wb") as uscita:
        uscita.setnchannels(1)
        uscita.setsampwidth(2)
        uscita.setframerate(44100)
        uscita.writeframes(struct.pack(f"<{campioni}h", *([0] * campioni)))
    return percorso


@pytest.fixture()
def brand(tmp_path: Path, monkeypatch):
    """Un brand isolato: asset «istituzionale» di prova + libreria vuota."""
    data_dir = tmp_path / "kora_data"
    brand_dir = data_dir / "brand"
    firma_dir = brand_dir / "sonic_signature"

    monkeypatch.setattr(sonic_signature, "DATA_DIR", data_dir)
    monkeypatch.setattr(signature_library, "DATA_DIR", data_dir)

    asset = _wav(firma_dir / "kora_sonic_signature.wav")
    sha = hashlib.sha256(asset.read_bytes()).hexdigest()
    monkeypatch.setattr(firma_resolver, "SHA_ISTITUZIONALE", sha)
    monkeypatch.setattr(sonic_signature, "SHA256_UFFICIALE", sha)
    sonic_signature.scrivi_meta(
        {
            "file": str(asset),
            "sha256": sha,
            "durata_sec": 2.586,
            "testo": "Kora. The Art of Being.",
            "approvato": True,
            "impronta": sonic_signature.IMPRONTA_APPROVATA,
        },
        firma_dir,
    )
    return {"data_dir": data_dir, "brand": brand_dir, "firma": firma_dir, "asset": asset, "sha": sha}


# --------------------------------------------------------------------------- #
# 1. istituzionale: si monta se integro, si blocca se alterato, mai riscritto
# --------------------------------------------------------------------------- #


def test_l_istituzionale_integro_si_monta_senza_riscriverlo(brand) -> None:
    prima = brand["asset"].read_bytes()
    decisione = {"abilitata": True, "stato": "attiva", "config": {"firma_id": "istituzionale"}}
    esito = firma_resolver.risolvi_per_reel(decisione)
    assert esito["montabile"] is True
    assert esito["sha256_verificato"] is True
    assert esito["sha256"] == brand["sha"]
    assert Path(esito["file"]) == brand["asset"]
    assert brand["asset"].read_bytes() == prima, "la risoluzione è una lettura, non una scrittura"


def test_l_istituzionale_alterato_non_si_monta(brand) -> None:
    brand["asset"].write_bytes(brand["asset"].read_bytes() + b"\x00\x00")
    decisione = {"abilitata": True, "stato": "attiva", "config": {"firma_id": "istituzionale"}}
    esito = firma_resolver.risolvi_per_reel(decisione)
    assert esito["montabile"] is False
    assert esito["bloccato"] is True
    assert esito["blocco"]["codice"] == "istituzionale_alterato"
    assert esito["sha256_effettivo"] != brand["sha"]


def test_nessun_ripiego_quando_la_firma_scelta_non_esiste(brand) -> None:
    decisione = {"abilitata": True, "stato": "attiva", "config": {"firma_id": "firma-inesistente"}}
    esito = firma_resolver.risolvi_per_reel(decisione)
    assert esito["montabile"] is False
    assert esito["blocco"]["codice"] == "firma_non_disponibile"
    assert esito["file"] is None


# --------------------------------------------------------------------------- #
# 2. firma di libreria: hash verificato dal file, istituzionale intatto
# --------------------------------------------------------------------------- #


def test_una_firma_di_libreria_si_monta_e_l_istituzionale_resta_intatto(brand) -> None:
    prima_istituzionale = brand["asset"].read_bytes()
    altra = _wav(brand["data_dir"] / "altra_firma.wav", secondi=1.5)
    registrata = signature_library.registra_importazione(
        altra, base=brand["brand"], nome="firma di prova", approvata=True
    )
    assert registrata["ok"] is True
    voce = registrata["firma"]

    decisione = {
        "abilitata": True,
        "stato": "attiva",
        "config": {"firma_id": voce["id"], "posizione": "intro"},
    }
    esito = firma_resolver.risolvi_per_reel(decisione)
    assert esito["montabile"] is True
    assert Path(esito["file"]) == Path(voce["file"])
    assert esito["sha256"] == voce["sha256"]
    assert esito["istituzionale"]["integro"] is True
    assert brand["asset"].read_bytes() == prima_istituzionale


def test_una_firma_di_libreria_senza_hash_non_si_monta(brand) -> None:
    altra = _wav(brand["data_dir"] / "senza_hash.wav", secondi=1.0)
    registrata = signature_library.registra_importazione(
        altra, base=brand["brand"], nome="senza hash", approvata=True
    )
    voce = registrata["firma"]
    indice = signature_library.percorso_libreria(brand["brand"])
    import json

    dati = json.loads(indice.read_text(encoding="utf-8"))
    for firma in dati["firme"]:
        if firma.get("id") == voce["id"]:
            firma.pop("sha256", None)
    indice.write_text(json.dumps(dati, ensure_ascii=False), encoding="utf-8")

    esito = firma_resolver.risolvi_per_reel(
        {"abilitata": True, "stato": "attiva", "config": {"firma_id": voce["id"]}}
    )
    assert esito["montabile"] is False
    assert esito["blocco"]["codice"] == "hash_mancante"


# --------------------------------------------------------------------------- #
# 3. zero sintesi, anche con un client pronto
# --------------------------------------------------------------------------- #


class _ClientSpia:
    def __init__(self) -> None:
        self.chiamate = 0

    def sintetizza(self, *_args, **_kwargs):  # pragma: no cover - non deve essere chiamato
        self.chiamate += 1
        raise AssertionError("la risoluzione non deve sintetizzare")


def test_la_risoluzione_non_sintetizza_mai(brand) -> None:
    spia = _ClientSpia()
    esito = firma_resolver.risolvi_per_reel(
        {"abilitata": True, "stato": "attiva", "config": {"firma_id": "istituzionale"}},
        client=spia,
    )
    assert spia.chiamate == 0
    assert esito["chiamate_api"] == 0
    assert esito["sintesi"] is False
    assert esito["client_ignorato"] is True


def test_la_firma_spenta_non_risolve_nulla(brand) -> None:
    esito = firma_resolver.risolvi_per_reel({"abilitata": False, "stato": "spenta"})
    assert esito["richiesta"] is False
    assert esito["montabile"] is False
    assert esito["motivo"] == "firma disattivata"
    assert esito["file"] is None
