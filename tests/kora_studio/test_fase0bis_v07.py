"""Fase 0-bis / V07 — la firma si monta solo se è verificata.

Mandato 0-bis (V07): l'hash si verifica **sempre** (`verifica_hash=False` è rifiutato e
dichiarato), una firma senza hash non è montabile, un progetto legacy senza scelta e senza
snapshot **non** eredita un default nuovo della libreria, e una firma scelta ma assente non
ripiega su niente.

Sulla Fase 0 consegnata `verifica_hash=False` spegneva il controllo, l'hash assente passava
come «non verificabile ma montabile» e la predefinita veniva applicata d'ufficio. Questi
collaudi fallivano.
"""

from __future__ import annotations

import json
import struct
import wave
from pathlib import Path

import pytest

from kora_studio.agents import signature_library, sonic_signature
from kora_studio.core import firma_resolver
from kora_studio.core.manifest_export import sha_file

DURATA = 2.586


def _wav(percorso: Path, secondi: float = DURATA, frequenza: int = 8000, valore: int = 0) -> Path:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    campioni = max(1, int(round(secondi * frequenza)))
    with wave.open(str(percorso), "wb") as uscita:
        uscita.setnchannels(1)
        uscita.setsampwidth(2)
        uscita.setframerate(frequenza)
        uscita.writeframes(struct.pack(f"<{campioni}h", *([valore] * campioni)))
    return percorso


@pytest.fixture()
def brand(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    """Brand sintetico con due firme in libreria: una verificabile, una senza hash."""
    data = tmp_path / "kora_data"
    brand_dir = data / "brand"
    firma_dir = brand_dir / "sonic_signature"
    firma_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(signature_library, "DATA_DIR", data)
    monkeypatch.setattr(sonic_signature, "DATA_DIR", data)

    istituzionale = _wav(firma_dir / "kora_sonic_signature.wav", valore=200)
    sha_ist = sha_file(istituzionale)
    monkeypatch.setattr(sonic_signature, "SHA256_UFFICIALE", sha_ist)
    monkeypatch.setattr(firma_resolver, "SHA_ISTITUZIONALE", sha_ist)
    sonic_signature.scrivi_meta(
        {
            "testo": sonic_signature.TESTO_FIRMA,
            "durata_sec": DURATA,
            "file": str(istituzionale),
            "sha256": sha_ist,
            "approvato": True,
        },
        firma_dir,
    )

    verificata = _wav(brand_dir / "signature" / "alternativa" / "audio.wav", valore=500)
    senza_hash = _wav(brand_dir / "signature" / "orfana" / "audio.wav", valore=-500)
    voci = [
        {
            "id": "alternativa",
            "nome": "Alternativa",
            "versione": 1,
            "durata_sec": DURATA,
            "file": str(verificata),
            "sha256": sha_file(verificata),
            "approvata": True,
        },
        {
            "id": "orfana",
            "nome": "Orfana",
            "versione": 1,
            "durata_sec": DURATA,
            "file": str(senza_hash),
            "approvata": True,
        },
    ]
    percorso = brand_dir / "signature" / "libreria.json"
    percorso.write_text(
        json.dumps({"protocollo": "kora-signature-library/1", "firme": voci, "predefinita": "alternativa"}),
        encoding="utf-8",
    )
    return {"data": data, "brand": brand_dir, "firma": firma_dir, "istituzionale": istituzionale, "sha_ist": sha_ist}


def _decisione(**extra) -> dict:
    dati = {"firma_id": "alternativa", "versione": 1, "stato": "attiva"}
    dati.update(extra)
    return dati


def test_una_firma_verificata_si_monta_e_dichiara_l_hash(brand):
    esito = firma_resolver.risolvi(_decisione(), base=brand["brand"])
    assert esito["montabile"] is True
    assert esito["sha256_verificato"] is True
    assert esito["chiamate_api"] == 0
    assert Path(esito["file"]).name == "audio.wav"


def test_una_firma_senza_hash_non_si_monta(brand):
    esito = firma_resolver.risolvi(_decisione(firma_id="orfana"), base=brand["brand"])
    assert esito["montabile"] is False
    assert esito["bloccato"] is True
    assert esito["blocco"]["codice"] == "hash_mancante"


def test_un_file_alterato_blocca_il_montaggio(brand):
    Path(brand["data"] / "brand" / "signature" / "alternativa" / "audio.wav").write_bytes(b"alterato")
    esito = firma_resolver.risolvi(_decisione(), base=brand["brand"])
    assert esito["montabile"] is False
    assert esito["blocco"]["codice"] == "asset_alterato"


def test_il_bypass_della_verifica_e_rifiutato_e_dichiarato(brand):
    esito = firma_resolver.risolvi(_decisione(), base=brand["brand"], verifica_hash=False)
    assert esito["bypass_rifiutato"] is True
    assert esito["sha256_verificato"] is True  # verificato comunque
    assert "nota_verifica" in esito
    assert esito["montabile"] is True


def test_il_progetto_legacy_non_eredita_la_predefinita(brand):
    """Nessuna scelta, nessuno snapshot: applicare la predefinita sarebbe un retrofit."""
    esito = firma_resolver.risolvi({"origine": "progetto_esistente"}, base=brand["brand"])
    assert esito["montabile"] is False
    assert esito["bloccato"] is True
    assert esito["blocco"]["codice"] == "legacy_da_verificare"
    assert esito["file"] is None


def test_lo_snapshot_alla_creazione_decide_per_il_progetto(brand):
    esito = firma_resolver.risolvi(
        {"origine": "progetto_esistente", "snapshot": {"firma_id": "alternativa", "versione": 1}},
        base=brand["brand"],
    )
    assert esito["montabile"] is True
    assert esito["firma_id"] == "alternativa"
    # l'origine dichiarata dal progetto resta quella; se manca, la fonte è lo snapshot
    assert esito["origine"] == "progetto_esistente"
    senza_origine = firma_resolver.risolvi(
        {"snapshot": {"firma_id": "alternativa", "versione": 1}}, base=brand["brand"]
    )
    assert senza_origine["montabile"] is True
    assert senza_origine["origine"] == "snapshot"


def test_una_firma_scelta_ma_assente_non_ripiega(brand):
    esito = firma_resolver.risolvi(_decisione(firma_id="mai_esistita"), base=brand["brand"])
    assert esito["montabile"] is False
    assert esito["blocco"]["codice"] == "firma_non_disponibile"
    assert esito["file"] is None


def test_la_firma_disattivata_non_monta_nulla(brand):
    esito = firma_resolver.risolvi({"firma_id": "alternativa", "stato": "spenta"}, base=brand["brand"])
    assert esito["montabile"] is False
    assert esito["blocco"] is None
    assert "disattivata" in esito["motivo"]


def test_l_impronta_della_firma_dipende_anche_dai_parametri(brand):
    """F0.1: cambiare il volume del montaggio cambia l'impronta della firma montata."""
    lieve = firma_resolver.risolvi(_decisione(volume=0.35), base=brand["brand"])
    forte = firma_resolver.risolvi(_decisione(volume=0.9), base=brand["brand"])
    zero = firma_resolver.risolvi(_decisione(volume=0), base=brand["brand"])

    assert lieve["impronta_firma"] != forte["impronta_firma"]
    assert lieve["impronta_firma"] != zero["impronta_firma"]
    assert firma_resolver.risolvi(_decisione(volume=0.35), base=brand["brand"])["impronta_firma"] == lieve["impronta_firma"]
