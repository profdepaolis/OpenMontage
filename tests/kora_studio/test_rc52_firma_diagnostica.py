"""RC5.2 · firma udibile, misurata invece che dichiarata (A-RC51-03/05/15/16/17).

La RC5.1 diceva «firma non udibile» e «diagnostica della firma incompleta» senza
mostrare né dove la firma fosse né quanto suonasse. Qui si verificano le tre
domande separate — l'asset è quello istituzionale? il mix la colloca? la forma
d'onda si riconosce nel mix? — su segnali veri, codificati in AAC come nel
prodotto.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[2]
STRUMENTO = RADICE / "tools" / "collaudo_3753" / "firma_diagnostica_3753.py"
FREQUENZA = 16000


def _segnale(semi: float, secondi: float, seme: int):
    import numpy as np

    generatore = np.random.default_rng(seme)
    return (semi * generatore.standard_normal(int(secondi * FREQUENZA))).astype("float32")


def _scrivi_audio(percorso: Path, campioni, codec: str = "aac") -> Path:
    """Scrive davvero un file audio: WAV per l'asset, AAC dentro MP4 per il mix."""
    import av
    import numpy as np

    contenitore = av.open(str(percorso), mode="w")
    flusso = contenitore.add_stream(codec, rate=FREQUENZA)
    flusso.layout = "mono"
    if codec == "aac":
        flusso.bit_rate = 192000
    dati = campioni.reshape(1, -1)
    fotogramma = av.AudioFrame.from_ndarray(dati, format="flt", layout="mono")
    fotogramma.sample_rate = FREQUENZA
    for pacchetto in flusso.encode(fotogramma):
        contenitore.mux(pacchetto)
    for pacchetto in flusso.encode():
        contenitore.mux(pacchetto)
    contenitore.close()
    return percorso


@pytest.fixture(scope="module")
def materiali(tmp_path_factory):
    pytest.importorskip("av")
    cartella = tmp_path_factory.mktemp("firma")
    firma = _segnale(0.3, 2.586, 11)
    musica = _segnale(0.5, 8.0, 12)
    asset = _scrivi_audio(cartella / "firma.wav", firma, codec="pcm_s16le")

    con_firma = musica.copy()
    con_firma[4 * FREQUENZA : 4 * FREQUENZA + firma.size] += firma
    mix_con = _scrivi_audio(cartella / "con_firma.mp4", con_firma)
    mix_senza = _scrivi_audio(cartella / "senza_firma.mp4", musica)
    return {"cartella": cartella, "asset": asset, "mix_con": mix_con, "mix_senza": mix_senza}


def _esegui(materiali, mix: Path | None, *extra: str) -> tuple[int, dict]:
    uscita = materiali["cartella"] / f"esito_{abs(hash((str(mix), extra)))}.json"
    comando = [
        sys.executable,
        str(STRUMENTO),
        "--asset",
        str(materiali["asset"]),
        "--out",
        str(uscita),
        *extra,
    ]
    if mix:
        comando += ["--mp4", str(mix)]
    esito = subprocess.run(comando, capture_output=True, text=True, timeout=300)
    return esito.returncode, json.loads(uscita.read_text(encoding="utf-8"))


def _voce(rapporto: dict, prova: str) -> dict:
    for voce in rapporto["prove"]:
        if voce["prova"].startswith(prova):
            return voce
    raise AssertionError(f"prova «{prova}» assente: {[v['prova'] for v in rapporto['prove']]}")


def _manifest(materiali, inizio: float) -> str:
    percorso = materiali["cartella"] / "audio_mix.json"
    percorso.write_text(
        json.dumps({"firma": {"inizio": inizio, "fine": inizio + 2.586, "asset": "firma.wav"}}),
        encoding="utf-8",
    )
    return str(percorso)


def test_asset_non_istituzionale_non_passa(materiali):
    codice, rapporto = _esegui(materiali, materiali["mix_con"], "--mix-json", _manifest(materiali, 4.0))
    voce = _voce(rapporto, "Asset non conforme")
    assert voce["stato"] == "FAIL"
    assert "vietato rigenerarlo" in voce["dettaglio"]
    assert _voce(rapporto, "Durata della firma")["stato"] == "PASS"
    assert codice == 1


def test_firma_udibile_misurata(materiali):
    _, rapporto = _esegui(materiali, materiali["mix_con"], "--mix-json", _manifest(materiali, 4.0))
    voce = _voce(rapporto, "Firma udibile nel mix")
    assert voce["stato"] == "PASS", voce
    assert rapporto["correlazione"] >= 0.35
    assert rapporto["snr_firma_db"] >= -10.0
    # il ritardo misurato cade dove il manifest dice: 4,0 s
    # il ritardo trovato cade dove il manifest dice: 4,0 s (più il ritardo di
    # codifica AAC del file di prova, 1024 campioni = 64 ms)
    misurato = rapporto["finestra_usata"] + rapporto["ritardo_campioni"] / FREQUENZA
    assert abs(misurato - 4.0) < 0.1
    assert 0.2 < rapporto["guadagno_firma"] < 2.0


def test_mix_senza_firma_lo_dice_chiaro(materiali):
    _, rapporto = _esegui(materiali, materiali["mix_senza"], "--mix-json", _manifest(materiali, 4.0))
    voce = _voce(rapporto, "Firma non udibile")
    assert voce["stato"] == "FAIL"
    assert "non è nel mix" in voce["dettaglio"]
    assert rapporto["correlazione"] < 0.35


def test_senza_collocazione_la_diagnostica_e_incompleta(materiali):
    codice, rapporto = _esegui(materiali, materiali["mix_con"], "--progetto-cartella", str(materiali["cartella"] / "vuota"))
    voce = _voce(rapporto, "Diagnostica della firma incompleta")
    assert voce["stato"] == "FAIL"
    assert "senza collocazione" in voce["dettaglio"]
    assert codice == 1


def test_riferimenti_assoluti_della_firma(materiali, tmp_path):
    cartella = tmp_path / "progetto"
    cartella.mkdir()
    (cartella / "meta.json").write_text(
        json.dumps({"firma": {"percorso": "/Users/po/KORA_prova_3.7.5.3_RC51/kora_data/assets/firma.mp3"}}),
        encoding="utf-8",
    )
    _, rapporto = _esegui(
        materiali,
        materiali["mix_con"],
        "--mix-json",
        _manifest(materiali, 4.0),
        "--progetto-cartella",
        str(cartella),
    )
    voce = _voce(rapporto, "Riferimenti della firma riallocati")
    assert voce["stato"] == "FAIL"
    assert "meta.json" in voce["dettaglio"]


def test_asset_assente_non_diventa_pass(materiali, tmp_path):
    uscita = tmp_path / "assente.json"
    esito = subprocess.run(
        [sys.executable, str(STRUMENTO), "--asset", str(tmp_path / "manca.wav"), "--out", str(uscita)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert esito.returncode == 2
    rapporto = json.loads(uscita.read_text(encoding="utf-8"))
    assert _voce(rapporto, "Asset della firma")["stato"] == "NOT_TESTED"
