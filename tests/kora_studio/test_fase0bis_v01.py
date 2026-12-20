"""Fase 0-bis / V01 — approvazione ≠ sostituzione dell'asset ufficiale.

Mandato 0-bis (V01): con un asset istituzionale **sintetico** si provano tutti i percorsi
che possono scrivere, modificare o promuovere l'ufficiale; la funzione legacy non deve
restare una porta alternativa. La libreria non è distruttiva.

Questi collaudi **falliscono** sulla Fase 0 consegnata (``19e57fc``): là
``sonic_signature.approva_variante`` copiava la variante sul percorso ufficiale e
l'endpoint ``POST /api/brand/firma/variante/{ident}/approva`` la esponeva.
"""

from __future__ import annotations

import hashlib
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
    """Brand sintetico isolato: nessun test tocca la firma vera dell'installazione.

    L'asset «istituzionale» è un WAV sintetico: il suo SHA-256 diventa la costante
    attesa *per questo test*, così si può verificare l'invariante dell'integrità senza
    rigenerare (mai) la firma reale.
    """
    data = tmp_path / "kora_data"
    brand_dir = data / "brand"
    firma_dir = brand_dir / "sonic_signature"
    firma_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(signature_library, "DATA_DIR", data)
    monkeypatch.setattr(sonic_signature, "DATA_DIR", data)

    asset = _wav(firma_dir / "kora_sonic_signature.wav", valore=200)
    sha = sha_file(asset)
    monkeypatch.setattr(sonic_signature, "SHA256_UFFICIALE", sha)
    monkeypatch.setattr(firma_resolver, "SHA_ISTITUZIONALE", sha)
    sonic_signature.scrivi_meta(
        {
            "testo": sonic_signature.TESTO_FIRMA,
            "profilo": "brando",
            "velocita": sonic_signature.VELOCITA_APPROVATA,
            "durata_sec": DURATA,
            "file": str(asset),
            "sha256": sha,
            "approvato": True,
        },
        firma_dir,
    )
    return {"data": data, "brand": brand_dir, "firma": firma_dir, "asset": asset, "sha": sha}


def _variante(firma_dir: Path, ident: str = "prova") -> Path:
    cartella = sonic_signature.cartella_varianti(firma_dir) / ident
    cartella.mkdir(parents=True, exist_ok=True)
    audio = _wav(cartella / "audio.wav", valore=-300)
    (cartella / "meta.json").write_text(
        json.dumps(
            {
                "file": str(audio),
                "nome": "Variante sintetica",
                "testo": "Kora.",
                "durata_sec": DURATA,
                "profilo": "brando",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return audio


def test_approva_variante_non_modifica_l_asset_ufficiale(brand):
    """La variante si approva **in libreria**: il file ufficiale resta byte per byte."""
    variante = _variante(brand["firma"])
    sha_ufficiale_prima = sha_file(brand["asset"])
    integro_prima = firma_resolver.verifica_istituzionale(brand["brand"])["integro"]

    esito = sonic_signature.approva_variante("prova", base=brand["firma"])

    assert esito["ok"] is True, esito
    assert esito["promozione"] is False
    assert esito["istituzionale_invariato"] is True
    assert sha_file(brand["asset"]) == sha_ufficiale_prima
    assert firma_resolver.verifica_istituzionale(brand["brand"])["integro"] is True
    assert integro_prima is True
    # la variante è una firma della libreria, approvata, con il suo file
    voci = [v for v in signature_library.elenca(base=brand["brand"])["firme"] if v.get("id") == "prova"]
    assert len(voci) == 1
    assert voci[0]["approvata"] is True
    assert voci[0]["sha256"] == sha_file(variante)
    assert Path(voci[0]["file"]).resolve() != brand["asset"].resolve()


def test_approva_variante_non_lascia_copie_ufficiale_precedente(brand):
    """La Fase 0 salvava «ufficiale_precedente_<timbro>»: non deve più accadere."""
    _variante(brand["firma"])
    sonic_signature.approva_variante("prova", base=brand["firma"])
    residui = list(brand["firma"].glob("ufficiale_precedente_*"))
    assert residui == []
    meta = sonic_signature.leggi_meta(brand["firma"])
    assert meta["approvato"] is True
    assert Path(meta["file"]).resolve() == brand["asset"].resolve()


def test_endpoint_approva_variante_risponde_senza_promuovere(brand):
    """Il percorso utente reale (``POST …/approva``) non promuove più nulla."""
    from fastapi.testclient import TestClient

    import kora_studio.api.app as app_module

    _variante(brand["firma"])
    sha_prima = sha_file(brand["asset"])
    client = TestClient(app_module.create_app())

    risposta = client.post("/api/brand/firma/variante/prova/approva")

    assert risposta.status_code == 200, risposta.text
    corpo = risposta.json()
    assert corpo["promozione"] is False
    assert corpo["istituzionale_invariato"] is True
    assert sha_file(brand["asset"]) == sha_prima
    assert [v["id"] for v in signature_library.elenca(base=brand["brand"])["firme"]].count("prova") == 1


def test_carica_esterno_non_sovrascrive_l_istituzionale(brand, tmp_path: Path):
    """Importare un file non può sostituire l'asset istituzionale per scorciatoia."""
    sha_prima = sha_file(brand["asset"])
    altro = _wav(tmp_path / "altra_firma.wav", valore=999)

    esito = sonic_signature.carica_esterno(altro, base=brand["firma"])

    assert esito["ok"] is False
    assert esito["bloccato_da"] == "fase0bis/Q3"
    assert sha_file(brand["asset"]) == sha_prima


def test_il_contratto_rifiuta_la_promozione(brand):
    """Il contratto unico dichiara il divieto invece di offrire una funzione."""
    esito = firma_resolver.promuovi_ad_ufficiale("prova")
    assert esito["ok"] is False
    assert esito["consentito"] is False
    assert firma_resolver.puo_promuovere(brand["brand"])["consentito"] is False


def test_l_approvazione_in_libreria_e_idempotente_e_non_duplica(brand):
    """Approvare due volte la stessa variante non crea doppioni né tocca l'ufficiale."""
    _variante(brand["firma"])
    sha_prima = sha_file(brand["asset"])
    prima = sonic_signature.approva_variante("prova", base=brand["firma"])
    seconda = sonic_signature.approva_variante("prova", base=brand["firma"])

    assert prima["ok"] is True
    assert seconda["ok"] is True
    assert seconda["gia_in_libreria"] is True
    assert sha_file(brand["asset"]) == sha_prima
    firme = signature_library.elenca(base=brand["brand"])["firme"]
    assert len([v for v in firme if v["id"] == "prova"]) == 1
    assert len({v["sha256"] for v in firme if v.get("sha256")}) == len(
        [v for v in firme if v.get("sha256")]
    )
