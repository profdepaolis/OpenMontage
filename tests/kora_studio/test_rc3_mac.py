"""RC3 — MAC-01 … MAC-05: prove automatiche delle correzioni.

Ogni test misura un'affermazione del mandato correttivo RC3, non un'impressione:

* MAC-01 — con la fixture del 3.7.5.2 le prove 1, 9, 11 falliscono; con la
  **stessa batteria** e la sola costante attesa sostituita in memoria passano
  tutte e 19. È la dimostrazione causale, sullo stesso strumento.
* MAC-01 livello B — senza l'asset approvato l'esito è `NOT_TESTED`, mai PASS.
* MAC-02 — l'attesa di versione viene dal parametro o dal pacchetto, non
  dall'installazione verificata, e le dichiarazioni di versione concordano.
* MAC-03 — le uscite dell'installer rispettano il contratto e il codice non si
  perde più dietro gli `echo`; le evidenze si conservano prima della pulizia.
* MAC-04 — le evidenze non contengono credenziali.
* MAC-05 — una firma alterata o assente non è montabile da nessuna via, anche
  quando il meta dichiara l'impronta buona.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[2]

# gli installer-behaviour test richiedono il contesto di build (repository o
# pacchetto): sulla copia prodotto l'installer NON e' installato per progetto.
_RADICE_BUILD = RADICE / "aggiorna_kora_3.7.5.3.sh"
if not _RADICE_BUILD.is_file():
    pytest.skip(
        "contesto di build assente: l'installer del pacchetto non e' parte dell'installazione prodotto "
        "(RADICE=%s). Si esegue nel repository o nel pacchetto estratto con i percorsi corretti." % RADICE,
        allow_module_level=True,
    )
STRUMENTI = RADICE / "tools" / "collaudo_3753"
INSTALLER = RADICE / "aggiorna_kora_3.7.5.3.sh"


def carica(percorso: Path, nome: str):
    specifica = importlib.util.spec_from_file_location(nome, percorso)
    assert specifica and specifica.loader
    modulo = importlib.util.module_from_spec(specifica)
    specifica.loader.exec_module(modulo)
    return modulo


def sha(percorso: Path) -> str:
    return hashlib.sha256(percorso.read_bytes()).hexdigest()


def wav(percorso: Path, secondi: float = 2.586, frequenza: int = 44100) -> Path:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    campioni = int(round(secondi * frequenza))
    with wave.open(str(percorso), "wb") as uscita:
        uscita.setnchannels(1)
        uscita.setsampwidth(2)
        uscita.setframerate(frequenza)
        uscita.writeframes(struct.pack(f"<{campioni}h", *([0] * campioni)))
    return percorso


# --------------------------------------------------------------------------- MAC-01
def test_mac01_livello_a_diciannove_prove_passano(tmp_path):
    """La fixture sintetica coerente con la costante: tutte le prove passano."""

    collaudo = carica(STRUMENTI / "collaudo_firma_3753.py", "collaudo_firma_3753")
    uscita = tmp_path / "livelloA.json"
    codice = collaudo.main(["--cartella", str(RADICE), "--out", str(uscita)])

    rapporto = json.loads(uscita.read_text(encoding="utf-8"))
    assert rapporto["livello"] == "A"
    assert rapporto["prove_totali"] == 19
    assert rapporto["conteggi"]["FAIL"] == 0
    assert rapporto["conteggi"]["PASS"] == 19
    assert rapporto["sostituzione_costante"]["codice_di_produzione_modificato"] is False
    assert rapporto["costante_ripristinata"] is True
    assert codice == 0

    from kora_studio.core import firma_resolver

    assert firma_resolver.SHA_ISTITUZIONALE == "d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2"


def test_mac01_la_causa_e_la_fixture_non_il_motore(tmp_path, monkeypatch):
    """Stesso strumento: senza sostituzione 3 FAIL, con la sostituzione 0 FAIL."""

    strumento = carica(
        RADICE / "tools" / "collaudo_3752" / "collaudo_firma_3752.py", "collaudo_firma_3752_causa"
    )
    uscita_prima = tmp_path / "senza.json"
    codice_senza = strumento.main(["--cartella", str(RADICE), "--out", str(uscita_prima)])
    senza = json.loads(uscita_prima.read_text(encoding="utf-8"))
    fallite_senza = [v["prova"] for v in senza["prove"] if v["esito"] == "FAIL"]

    assert codice_senza == 1
    assert len(fallite_senza) == 3
    assert fallite_senza == [
        "1. firma attiva + voce spenta",
        "9. ascolto isolato della firma",
        "11. durata della firma disponibile nell'outro",
    ]

    # solo il contesto del test: la costante attesa diventa quella della fixture
    from kora_studio.agents import sonic_signature
    from kora_studio.core import firma_resolver

    fixture = sha(wav(tmp_path / "fixture.wav"))
    monkeypatch.setattr(firma_resolver, "SHA_ISTITUZIONALE", fixture)
    monkeypatch.setattr(sonic_signature, "SHA256_UFFICIALE", fixture)

    uscita_dopo = tmp_path / "con.json"
    codice_con = strumento.main(["--cartella", str(RADICE), "--out", str(uscita_dopo)])
    con = json.loads(uscita_dopo.read_text(encoding="utf-8"))

    assert codice_con == 0
    assert [v["prova"] for v in con["prove"]] == [v["prova"] for v in senza["prove"]], (
        "le asserzioni funzionali non devono cambiare: solo l'attesa dell'impronta"
    )
    assert not [v for v in con["prove"] if v["esito"] == "FAIL"]

    monkeypatch.undo()
    assert firma_resolver.SHA_ISTITUZIONALE == "d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2"


def test_mac01_livello_b_senza_asset_dichiara_not_tested(tmp_path):
    vuota = tmp_path / "installazione"
    (vuota / "kora_studio").mkdir(parents=True)
    collaudo = carica(STRUMENTI / "collaudo_asset_autentico_3753.py", "collaudo_asset_3753_assente")
    uscita = tmp_path / "livelloB.json"

    codice = collaudo.main(["--cartella", str(vuota), "--out", str(uscita)])

    rapporto = json.loads(uscita.read_text(encoding="utf-8"))
    assert codice == 2, "NOT_TESTED non è né PASS (0) né FAIL (1)"
    assert rapporto["esito"] == "NOT_TESTED"
    assert rapporto["conteggi"]["PASS"] == 0
    assert rapporto["conteggi"]["NOT_TESTED"] == len(rapporto["prove"]) > 0
    assert rapporto["asset_nel_pacchetto"] is False


def test_mac01_livello_b_rifiuta_un_asset_diverso(tmp_path):
    finto = tmp_path / "installazione"
    (finto / "kora_studio").mkdir(parents=True)
    altro = wav(tmp_path / "altro.mp3", secondi=0.5)
    collaudo = carica(STRUMENTI / "collaudo_asset_autentico_3753.py", "collaudo_asset_3753_diverso")
    uscita = tmp_path / "livelloB.json"

    codice = collaudo.main(["--cartella", str(finto), "--asset", str(altro), "--out", str(uscita)])

    rapporto = json.loads(uscita.read_text(encoding="utf-8"))
    assert codice == 1
    assert rapporto["prove"][0]["esito"] == "FAIL"
    assert "approvato" in rapporto["prove"][0]["prova"]
    assert sha(altro) == rapporto["asset"]["sha256_prima"]


def test_mac01_livello_b_harness_con_fixture(tmp_path, monkeypatch):
    """Il livello B, provato su una fixture con costante coerente *solo nel test*.

    Sull'asset vero questo test non si applica: qui si verifica che l'impianto
    (montaggio, ascolto, durata, anti-bypass, integrità prima/dopo) funzioni,
    così che l'esito del Mac dipenda dall'asset e non dal codice.
    """

    from kora_studio.agents import sonic_signature
    from kora_studio.core import firma_resolver

    installazione = tmp_path / "installazione"
    (installazione / "kora_studio").mkdir(parents=True)
    asset = wav(installazione / "assets" / "brand" / "sonic_signature" / "kora_sonic_signature.wav")
    impronta = sha(asset)
    monkeypatch.setattr(firma_resolver, "SHA_ISTITUZIONALE", impronta)
    monkeypatch.setattr(sonic_signature, "SHA256_UFFICIALE", impronta)

    collaudo = carica(STRUMENTI / "collaudo_asset_autentico_3753.py", "collaudo_asset_3753_harness")
    uscita = tmp_path / "livelloB.json"
    codice = collaudo.main(["--cartella", str(installazione), "--out", str(uscita)])

    rapporto = json.loads(uscita.read_text(encoding="utf-8"))
    esiti = {v["prova"].split(".")[0]: v["esito"] for v in rapporto["prove"]}
    assert esiti["B0"] == "PASS"
    assert esiti["B1"] == "PASS", rapporto["prove"]
    assert esiti["B2"] == "PASS", rapporto["prove"]
    assert esiti["B3"] == "PASS", rapporto["prove"]
    assert esiti["B4"] == "PASS", rapporto["prove"]
    assert esiti["B6"] == "PASS", rapporto["prove"]
    assert esiti["B7"] == "PASS", rapporto["prove"]
    assert rapporto["conteggi"]["FAIL"] == 0
    assert codice == (0 if esiti["B5"] == "PASS" else 2)
    assert sha(asset) == impronta, "l'asset non deve essere toccato"


# --------------------------------------------------------------------------- MAC-02
def test_mac02_lattesa_viene_dal_parametro_o_dal_pacchetto(tmp_path):
    collaudo = carica(STRUMENTI / "collaudo_installazione_3753.py", "collaudo_installazione_3753")

    installazione = tmp_path / "installazione"
    installazione.mkdir()

    attesa, fonte = collaudo.fonte_attesa("3.7.5.3", installazione)
    assert attesa == "3.7.5.3" and "parametro" in fonte

    (tmp_path / "VERSIONE").write_text("3.7.5.3\n", encoding="utf-8")
    pacchetto = tmp_path / "pacchetto"
    pacchetto.mkdir()
    strumento = pacchetto / "collaudo_installazione_3753.py"
    strumento.write_text("# copia di prova\n", encoding="utf-8")
    finto = carica(STRUMENTI / "collaudo_installazione_3753.py", "collaudo_installazione_3753_pack")
    finto.__file__ = str(strumento)
    attesa, fonte = finto.fonte_attesa(None, installazione)
    assert attesa == "3.7.5.3" and "VERSIONE" in fonte

    # la stessa cartella, ma dichiarata "installazione": non è una fonte attendibile
    attesa, fonte = finto.fonte_attesa(None, tmp_path)
    assert attesa is None
    assert "nessuna fonte" in fonte

    # parametro malformato: si rifiuta invece di indovinare
    attesa, fonte = collaudo.fonte_attesa("3.7", installazione)
    assert attesa is None and "non valido" in fonte


def test_mac02_le_versioni_dichiarate_concordano():
    from kora_studio import versione

    assert versione.VERSIONE == "3.7.5.3"
    assert (RADICE / "VERSIONE").read_text(encoding="utf-8").strip() == versione.VERSIONE
    assert (RADICE / "kora_studio" / "installer" / "VERSIONE").read_text(encoding="utf-8").strip() == versione.VERSIONE
    pacchetto = json.loads((RADICE / "kora_studio" / "frontend" / "package.json").read_text(encoding="utf-8"))
    assert pacchetto["version"] == versione.VERSIONE


def test_mac02_il_collaudo_3752_non_ha_piu_lattesa_rigida_nelluso():
    """L'installer passa l'attesa esplicita: non usa più la costante del 3.7.5.2."""

    installer = INSTALLER.read_text(encoding="utf-8")
    assert "--versione-attesa" in installer
    assert "collaudo_installazione_3753.py" in installer


# --------------------------------------------------------------------------- MAC-03
def test_mac03_il_codice_di_uscita_non_si_perde_dietro_gli_echo():
    installer = INSTALLER.read_text(encoding="utf-8")
    assert "exit $esito_applica" in installer
    righe = installer.splitlines()
    # nessuna uscita che segua un echo senza aver prima catturato il codice
    for indice, riga in enumerate(righe):
        if riga.strip() == "exit $?":
            precedente = righe[indice - 1].strip()
            assert not precedente.startswith("echo"), (
                f"riga {indice + 1}: `exit $?` dopo un echo azzera il codice di uscita"
            )


def test_mac03_verifica_su_cartella_senza_installazione_esce_1_e_conserva_le_evidenze(tmp_path):
    cartella = tmp_path / "vuota"
    cartella.mkdir()
    evidenze = tmp_path / "evidenze"

    esito = subprocess.run(
        ["bash", str(INSTALLER), "--verifica", "--cartella", str(cartella), "--evidenze", str(evidenze)],
        capture_output=True,
        text=True,
        check=False,
        timeout=180,
        env={**os.environ, "HOME": str(tmp_path / "casa")},
    )

    assert esito.returncode == 1, esito.stdout[-2000:]
    rapporto = evidenze / "rapporto_installer.json"
    assert rapporto.is_file(), "le evidenze vanno conservate anche in FAIL (MAC-04)"
    dati = json.loads(rapporto.read_text(encoding="utf-8"))
    assert dati["codice_uscita"] == 1
    assert dati["modalita"] == "verifica"
    assert dati["versione"] == "3.7.5.3"
    assert dati["conteggi"]["FAIL"] >= 1
    assert (evidenze / "esiti.txt").is_file()
    assert (evidenze / "riepilogo.txt").is_file()


def test_mac04_le_evidenze_non_contengono_credenziali(tmp_path):
    cartella = tmp_path / "vuota"
    cartella.mkdir()
    evidenze = tmp_path / "evidenze"
    subprocess.run(
        ["bash", str(INSTALLER), "--rollback", "--cartella", str(cartella), "--evidenze", str(evidenze)],
        capture_output=True,
        text=True,
        check=False,
        timeout=180,
        env={**os.environ, "HOME": str(tmp_path / "casa"), "CARTESIA_API_KEY": "chiave-che-non-deve-comparire"},
    )
    testi = [p.read_text(encoding="utf-8", errors="replace") for p in evidenze.rglob("*") if p.is_file()]
    assert testi, "nessuna evidenza prodotta"
    for testo in testi:
        assert "chiave-che-non-deve-comparire" not in testo
        assert "CARTESIA_API_KEY=" not in testo
    assert (evidenze / "rapporto_installer.json").is_file()


# --------------------------------------------------------------------------- MAC-05
def test_mac05_una_firma_alterata_non_si_monta_per_nessuna_via(tmp_path, monkeypatch):
    from kora_studio.agents import firma as modulo_firma
    from kora_studio.agents import mixer, sonic_signature
    from kora_studio.agents.director import KoraDirector
    from kora_studio.core import firma_resolver
    from kora_studio.db.database import Database
    from kora_studio.db.models import ProductionMode, StoryboardScene

    dati = tmp_path / "kora_data"
    brand = dati / "brand"
    firma_dir = brand / "sonic_signature"
    progetti = dati / "projects"
    firma_dir.mkdir(parents=True)
    progetti.mkdir(parents=True)
    db_path = dati / "kora_studio.db"

    buono = wav(tmp_path / "buono.wav")
    impronta = sha(buono)
    monkeypatch.setattr(firma_resolver, "SHA_ISTITUZIONALE", impronta)
    monkeypatch.setattr(sonic_signature, "SHA256_UFFICIALE", impronta)

    modulo_firma.BRAND_DIR = brand
    sonic_signature.DATA_DIR = dati
    from kora_studio.agents import director as modulo_director

    modulo_director.PROJECTS_DIR = progetti
    sonic_signature.scrivi_config(
        sonic_signature.normalizza_config({"testo": sonic_signature.TESTO_FIRMA, "profilo": "brando", "velocita": 0.88}),
        brand,
    )

    def meta(percorso: Path, dichiarato: str) -> None:
        sonic_signature.scrivi_meta(
            {
                "testo": sonic_signature.TESTO_FIRMA,
                "profilo": "brando",
                "velocita": 0.88,
                "voice_id": sonic_signature.VOICE_ID_APPROVATO,
                "modello": sonic_signature.MODELLO_APPROVATO,
                "durata_sec": sonic_signature.DURATA_APPROVATA_SEC,
                "file": str(percorso),
                "sha256": dichiarato,
                "impronta": sonic_signature.IMPRONTA_APPROVATA,
                "approvato": True,
            },
            firma_dir,
        )

    meta(buono, impronta)
    assert firma_resolver.verifica_istituzionale()["integro"] is True

    alterata = tmp_path / "alterata.wav"
    byte = bytearray(buono.read_bytes())
    byte[len(byte) // 2] ^= 0xFF
    alterata.write_bytes(bytes(byte))
    meta(alterata, impronta)  # il meta dichiara l'impronta buona

    verifica = firma_resolver.verifica_istituzionale()
    assert verifica["integro"] is False
    assert verifica["sha256_effettivo"] != impronta
    assert verifica["sha256_dichiarato"] == impronta

    for nome, esito in (
        ("risolvi", firma_resolver.risolvi({"stato": "attiva", "firma_id": "istituzionale"})),
        ("risolvi_per_reel", firma_resolver.risolvi_per_reel({"abilitata": True, "config": {"posizione": "outro"}})),
    ):
        assert esito["montabile"] is False, f"{nome} monta un asset alterato"
        assert not esito.get("file"), f"{nome} restituisce un file"

    direttore = KoraDirector(db=Database(db_path))
    scena = StoryboardScene(
        scene_number=1,
        start_frame=0,
        end_frame=150,
        duration_frames=150,
        start_sec=0.0,
        end_sec=5.0,
        duration_sec=5.0,
        narrative_goal="prova",
        spoken_text="",
        is_outro=True,
        asset_mode="outro",
    )
    progetto = direttore.create_project(
        title="alterata",
        theme="Mare",
        mode="theme",
        production_mode=ProductionMode.GUIDATA.value,
        voice_id="brando",
        target_duration_sec=17.0,
        preferences={"firma_vocale": {"stato": "attiva"}},
        prebuilt_scenes=[scena],
    )
    scene = [StoryboardScene(**s) for s in direttore.get_project(progetto["id"])["storyboard"]]
    piano = direttore.firma_per_piano(direttore.get_project(progetto["id"]), scene, 17.0)
    assert piano["montabile"] is False
    assert not mixer._sorgenti(direttore, progetto["id"], "firma")


def test_mac05_sha256_verificato_e_montabile_sono_coerenti():
    """Nel resolver, `montabile` non è mai vero con `sha256_verificato` falso."""

    sorgente = (RADICE / "kora_studio" / "core" / "firma_resolver.py").read_text(encoding="utf-8")
    # il gate istituzionale precede ogni assegnazione di montabile=True
    posizione_gate = sorgente.index('if not istituzionale["integro"]')
    for riga in re.finditer(r'"montabile":\s*True', sorgente):
        assert riga.start() > posizione_gate or "ramo" in sorgente[riga.start() - 300 : riga.start()]
