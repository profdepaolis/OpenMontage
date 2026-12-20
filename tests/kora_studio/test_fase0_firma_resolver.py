"""Fase 0 / F0.2 — resolver unico delle firme: ID, versione, hash, protezione.

Collaudi del mandato coperti qui:
5. risoluzione effettiva delle firme per ID/versione/hash;
6. blocco delle firme mancanti o alterate;
7. immutabilità dell'asset istituzionale.
Più: nessuna sintesi, nessuna chiamata a servizi a consumo.
"""

from __future__ import annotations

import hashlib
import json
import struct
import wave
from pathlib import Path

import pytest

from kora_studio.agents import firma as modulo_firma
from kora_studio.agents import signature_library, sonic_signature
from kora_studio.core import firma_resolver
from kora_studio.core.manifest_export import sha_file

DURATA = 2.586


def _wav(percorso: Path, secondi: float = DURATA, frequenza: int = 8000) -> Path:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    campioni = max(1, int(round(secondi * frequenza)))
    with wave.open(str(percorso), "wb") as uscita:
        uscita.setnchannels(1)
        uscita.setsampwidth(2)
        uscita.setframerate(frequenza)
        uscita.writeframes(struct.pack(f"<{campioni}h", *([0] * campioni)))
    return percorso


@pytest.fixture()
def brand(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    """Brand sintetico isolato: nessun test tocca la firma vera dell'installazione."""
    data = tmp_path / "kora_data"
    brand_dir = data / "brand"
    firma_dir = brand_dir / "sonic_signature"
    firma_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(modulo_firma, "BRAND_DIR", brand_dir)
    monkeypatch.setattr(signature_library, "DATA_DIR", data)
    monkeypatch.setattr(sonic_signature, "DATA_DIR", data)

    asset = _wav(firma_dir / "kora_sonic_signature.wav")
    sha = sha_file(asset)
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


def _libreria(brand_dir: Path, voci: list[dict], predefinita: str | None = None) -> Path:
    percorso = brand_dir / "signature" / "libreria.json"
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text(
        json.dumps(
            {"protocollo": "kora-signature-library/1", "firme": voci, "predefinita": predefinita},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return percorso


def _voce(brand_dir: Path, tmp_path: Path, ident: str = "teaser-mare-1") -> dict:
    file = _wav(tmp_path / "extra" / f"{ident}.wav", secondi=2.0)
    return {
        "id": ident,
        "nome": "Firma del teaser",
        "versione": 1,
        "sha256": sha_file(file),
        "file": str(file),
        "durata_sec": 2.0,
        "approvata": True,
        "origine": "importazione",
    }


# --------------------------------------------------------------------------- #
# protezione dell'istituzionale
# --------------------------------------------------------------------------- #


def test_istituzionale_con_hash_diverso_blocca(brand):
    stato = firma_resolver.verifica_istituzionale(brand["brand"])
    assert stato["integro"] is False  # l'asset sintetico non è quello approvato
    esito = firma_resolver.risolvi(
        {"stato": "attiva", "firma_id": "istituzionale"}, base=brand["brand"]
    )
    assert esito["montabile"] is False
    assert esito["bloccato"] is True
    assert esito["blocco"]["codice"] == "istituzionale_alterato"
    assert len(esito["blocco"]["rimedi"]) == 3


def test_istituzionale_risolto_quando_l_hash_e_quello_approvato(brand, monkeypatch):
    monkeypatch.setattr(firma_resolver, "SHA_ISTITUZIONALE", brand["sha"])
    esito = firma_resolver.risolvi(
        {"stato": "attiva", "firma_id": "istituzionale"}, base=brand["brand"]
    )
    assert esito["montabile"] is True
    assert esito["bloccato"] is False
    assert esito["sha256_atteso"] == brand["sha"]
    assert esito["sha256_effettivo"] == brand["sha"]
    assert Path(esito["file"]) == brand["asset"]


def test_asset_istituzionale_non_viene_mai_scritto(brand, monkeypatch):
    monkeypatch.setattr(firma_resolver, "SHA_ISTITUZIONALE", brand["sha"])
    prima = sha_file(brand["asset"])
    firma_resolver.risolvi({"stato": "attiva", "firma_id": "istituzionale"}, base=brand["brand"])
    firma_resolver.puo_promuovere(brand["brand"])
    firma_resolver.promuovi_ad_ufficiale("qualcosa", base=brand["brand"])
    assert sha_file(brand["asset"]) == prima == brand["sha"]


def test_promozione_ad_ufficiale_vietata(brand):
    esito = firma_resolver.puo_promuovere(brand["brand"])
    assert esito["consentito"] is False
    assert "Q3" in esito["motivo"]
    rifiuto = firma_resolver.promuovi_ad_ufficiale("x", base=brand["brand"])
    assert rifiuto["ok"] is False and rifiuto["consentito"] is False


def test_guardia_sull_approvazione_legacy(brand):
    guardia = firma_resolver.guardia_approvazione_legacy("variante-1", brand["brand"])
    assert guardia["consentito"] is False
    assert guardia["alternativa"].endswith("approva_in_libreria")


# --------------------------------------------------------------------------- #
# risoluzione per ID, versione, hash
# --------------------------------------------------------------------------- #


def test_risolve_una_firma_di_libreria_per_id(brand, tmp_path):
    voce = _voce(brand["brand"], tmp_path)
    _libreria(brand["brand"], [voce])
    esito = firma_resolver.risolvi(
        {"stato": "attiva", "firma_id": "teaser-mare-1", "origine": "progetto"},
        base=brand["brand"],
    )
    assert esito["montabile"] is True
    assert esito["firma_id"] == "teaser-mare-1"
    assert esito["versione"] == 1
    assert esito["sha256_effettivo"] == voce["sha256"]
    assert esito["chiamate_api"] == 0


def test_risolve_la_versione_richiesta_di_una_firma(brand, tmp_path):
    file_v1 = _wav(tmp_path / "v" / "v1.wav", secondi=1.5)
    file_v2 = _wav(tmp_path / "v" / "v2.wav", secondi=3.0)
    _libreria(
        brand["brand"],
        [
            {
                "id": "brand-signature",
                "nome": "Brand signature",
                "file": str(file_v2),
                "approvata": True,
                "versioni": [
                    {"versione": 1, "sha256": sha_file(file_v1), "file": str(file_v1), "durata_sec": 1.5},
                    {"versione": 2, "sha256": sha_file(file_v2), "file": str(file_v2), "durata_sec": 3.0},
                ],
            }
        ],
    )
    prima = firma_resolver.risolvi(
        {"stato": "attiva", "firma_id": "brand-signature", "versione": 1}, base=brand["brand"]
    )
    assert prima["montabile"] is True and prima["versione"] == 1
    assert Path(prima["file"]) == file_v1
    ultima = firma_resolver.risolvi(
        {"stato": "attiva", "firma_id": "brand-signature"}, base=brand["brand"]
    )
    assert ultima["versione"] == 2 and Path(ultima["file"]) == file_v2


def test_id_scelto_ma_assente_blocca_senza_ripiego(brand):
    esito = firma_resolver.risolvi(
        {"stato": "attiva", "firma_id": "firma-sparita", "origine": "progetto"},
        base=brand["brand"],
    )
    assert esito["montabile"] is False
    assert esito["bloccato"] is True
    assert esito["blocco"]["codice"] == "firma_non_disponibile"
    # nessuna ricaduta silenziosa sull'istituzionale
    assert esito["file"] is None
    assert len(esito["blocco"]["rimedi"]) == 3


def test_versione_inesistente_blocca_con_le_disponibili(brand, tmp_path):
    voce = _voce(brand["brand"], tmp_path)
    voce["versioni"] = [
        {"versione": 1, "sha256": voce["sha256"], "file": voce["file"], "durata_sec": 2.0}
    ]
    _libreria(brand["brand"], [voce])
    esito = firma_resolver.risolvi(
        {"stato": "attiva", "firma_id": "teaser-mare-1", "versione": 7}, base=brand["brand"]
    )
    assert esito["bloccato"] is True
    assert esito["blocco"]["codice"] == "firma_non_disponibile"
    assert esito["blocco"]["disponibili"] == [1]


def test_asset_alterato_blocca(brand, tmp_path):
    voce = _voce(brand["brand"], tmp_path)
    _libreria(brand["brand"], [voce])
    Path(voce["file"]).write_bytes(b"contenuto diverso")
    esito = firma_resolver.risolvi(
        {"stato": "attiva", "firma_id": "teaser-mare-1"}, base=brand["brand"]
    )
    assert esito["bloccato"] is True
    assert esito["blocco"]["codice"] == "asset_alterato"
    assert esito["sha256_atteso"] != esito["sha256_effettivo"]


def test_firma_non_approvata_blocca(brand, tmp_path):
    voce = _voce(brand["brand"], tmp_path)
    voce["approvata"] = False
    _libreria(brand["brand"], [voce])
    esito = firma_resolver.risolvi(
        {"stato": "attiva", "firma_id": "teaser-mare-1"}, base=brand["brand"]
    )
    assert esito["bloccato"] is True
    assert esito["blocco"]["codice"] == "firma_non_approvata"


def test_firma_spenta_non_monta_nulla(brand):
    esito = firma_resolver.risolvi({"stato": "spenta"}, base=brand["brand"])
    assert esito["montabile"] is False
    assert esito["bloccato"] is False
    assert "disattivata" in esito["motivo"]


def test_non_specificata_usa_lo_snapshot_del_progetto(brand, tmp_path):
    voce = _voce(brand["brand"], tmp_path)
    _libreria(brand["brand"], [voce], predefinita=None)
    esito = firma_resolver.risolvi(
        {
            "stato": "non_specificata",
            "snapshot": {"firma_id": "teaser-mare-1", "versione": 1},
        },
        base=brand["brand"],
    )
    assert esito["montabile"] is True
    assert esito["firma_id"] == "teaser-mare-1"
    assert esito["origine"] == "snapshot"


def test_legacy_senza_scelta_usa_l_istituzionale_integro(brand, monkeypatch):
    monkeypatch.setattr(firma_resolver, "SHA_ISTITUZIONALE", brand["sha"])
    esito = firma_resolver.risolvi({"stato": "non_specificata"}, base=brand["brand"])
    assert esito["montabile"] is True
    assert esito["firma_id"] == "istituzionale"


def test_legacy_senza_scelta_e_istituzionale_alterato_blocca(brand):
    esito = firma_resolver.risolvi({"stato": "non_specificata"}, base=brand["brand"])
    assert esito["bloccato"] is True
    assert esito["blocco"]["codice"] == "istituzionale_alterato"


def test_impronta_della_firma_cambia_con_l_asset(brand, tmp_path):
    voce = _voce(brand["brand"], tmp_path)
    _libreria(brand["brand"], [voce])
    prima = firma_resolver.risolvi(
        {"stato": "attiva", "firma_id": "teaser-mare-1"}, base=brand["brand"]
    )["impronta_firma"]
    altro = _voce(brand["brand"], tmp_path / "altro", ident="teaser-mare-2")
    _libreria(brand["brand"], [voce, altro])
    dopo = firma_resolver.risolvi(
        {"stato": "attiva", "firma_id": "teaser-mare-2"}, base=brand["brand"]
    )["impronta_firma"]
    assert prima != dopo


# --------------------------------------------------------------------------- #
# approvazione in libreria: nessuna promozione dell'ufficiale
# --------------------------------------------------------------------------- #


def test_approva_in_libreria_non_tocca_l_istituzionale(brand, monkeypatch):
    monkeypatch.setattr(firma_resolver, "SHA_ISTITUZIONALE", brand["sha"])
    varianti = brand["firma"] / "varianti" / "variante-1"
    varianti.mkdir(parents=True, exist_ok=True)
    audio = _wav(varianti / "variante-1.wav", secondi=2.2)
    (varianti / "meta.json").write_text(
        json.dumps(
            {
                "file": str(audio),
                "testo": "Kora. The Art of Being.",
                "profilo": "brando",
                "velocita": 0.92,
                "durata_sec": 2.2,
            }
        ),
        encoding="utf-8",
    )
    prima = sha_file(brand["asset"])
    esito = firma_resolver.approva_in_libreria("variante-1", base=brand["brand"])
    assert esito["ok"] is True, esito.get("motivo")
    assert esito["istituzionale_invariato"] is True
    assert sha_file(brand["asset"]) == prima
    # la nuova firma è in libreria e si risolve per ID
    risolta = firma_resolver.risolvi(
        {"stato": "attiva", "firma_id": esito["firma"]["id"]}, base=brand["brand"]
    )
    assert risolta["montabile"] is True
    assert Path(risolta["file"]) == audio


def test_approva_in_libreria_rifiuta_il_file_ufficiale(brand):
    esito = firma_resolver.approva_in_libreria(
        "../sonic_signature/kora_sonic_signature", base=brand["brand"]
    )
    assert esito["ok"] is False  # percorso non ammesso: non esce dalla cartella varianti


def test_approva_in_libreria_rifiuta_una_variante_inesistente(brand):
    esito = firma_resolver.approva_in_libreria("non-esiste", base=brand["brand"])
    assert esito["ok"] is False
    assert "non trovata" in esito["motivo"]


# --------------------------------------------------------------------------- #
# nessuna sintesi, coerenza delle costanti
# --------------------------------------------------------------------------- #


def test_resolver_non_chiama_mai_la_sintesi(brand, tmp_path, monkeypatch):
    def _vietata(*_args, **_kwargs):
        raise AssertionError("il resolver non deve mai sintetizzare")

    monkeypatch.setattr(signature_library, "sintetizza", _vietata)
    voce = _voce(brand["brand"], tmp_path)
    _libreria(brand["brand"], [voce])
    esito = firma_resolver.risolvi(
        {"stato": "attiva", "firma_id": "teaser-mare-1"}, base=brand["brand"]
    )
    assert esito["chiamate_api"] == 0


def test_capacita_dichiara_la_sintesi_spenta(brand):
    capacita = firma_resolver.capacita()
    assert capacita["sintesi_abilitata"] is False
    assert capacita["promozione_ad_ufficiale"] is False
    assert "asset istituzionale" in capacita["non_scrive"]


def test_hash_atteso_coerente_con_la_baseline():
    coerenza = firma_resolver.coerenza_costanti()
    assert coerenza["coerenti"] is True
    assert coerenza["sha_istituzionale"].startswith("d7d6ebae")
    assert coerenza["sha_istituzionale"].endswith("59852b2")


def test_normalizza_decisione_distingue_mancante_da_spenta():
    assert firma_resolver.normalizza_decisione({})["stato"] == "non_specificata"
    assert firma_resolver.normalizza_decisione({"stato": "spenta"})["stato"] == "spenta"
    assert firma_resolver.normalizza_decisione({"stato": "disattivata"})["stato"] == "spenta"
    assert firma_resolver.normalizza_decisione({"stato": "attiva"})["stato"] == "attiva"
    # l'uscita di firma.decisione() ha «config.firma_id»
    normalizzata = firma_resolver.normalizza_decisione(
        {"stato": "attiva", "config": {"firma_id": "x", "posizione": "outro"}, "firma": {"durata_sec": 2.5}}
    )
    assert normalizzata["firma_id"] == "x"
    assert normalizzata["posizione"] == "outro"
