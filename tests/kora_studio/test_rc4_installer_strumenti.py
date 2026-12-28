"""RC4 — la selezione degli strumenti diagnostici dell'installer (prove di integrazione).

Il difetto che queste prove riproducono non si vede leggendo un singolo script: si
vede solo eseguendo **l'installer vero** su una destinazione che il nuovo strumento
non ce l'ha ancora.

Sul Mac Intel la verifica preventiva della RC3 ha eseguito
`$CARTELLA/tools/collaudo_3752/collaudo_firma_3752.py` — il vecchio collaudo — e ha
prodotto i tre FAIL già noti (16 PASS · 3 FAIL). La causa: il 3753 si cercava solo
*accanto* al percorso ricevuto (`tools/collaudo_3752/`), mentre nel pacchetto sta in
`app/tools/collaudo_3753/` e nell'installazione in `tools/collaudo_3753/`. Stessa
cosa per la diagnosi tipografica, che si fermava al 3752 e non applicava la
classificazione MAC-06.

Qui si esegue l'installer su una **destinazione RC2 ricostruita** (con
`tools/collaudo_3752/` e senza `tools/collaudo_3753/`) e su un **pacchetto RC4
estratto**, cioè la struttura reale dello ZIP:

* verifica preventiva (`--verifica`) → strumenti 3.7.5.3 del **pacchetto**;
* applicazione (`--applica --no-avvio`) → strumenti 3.7.5.3 dell'**installazione**
  appena aggiornata, compreso il collaudo dopo la sostituzione;
* strumento mancante → **FAIL esplicito**, non un ripiego silenzioso al 3.7.5.2;
* percorso assoluto · versione · SHA-256 dell'esecutato ⇒ in
  `strumenti_eseguiti.tsv` e nel rapporto, non solo a schermo.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import zipfile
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
INSTALLER = RADICE / "aggiorna_kora_3.7.5.3.sh"
COSTRUISCI = RADICE / "tools/collaudo_3753" / "costruisci_pacchetto_3753.sh"
STRUMENTO_3752 = RADICE / "tools" / "collaudo_3752" / "diagnosi_progetti_tipografia.py"
STRUMENTO_3753 = RADICE / "tools" / "collaudo_3753" / "diagnosi_progetti_tipografia.py"

NOME_PACCHETTO = "KORA_3.7.5.3_aggiornamento_macOS_Intel_rc4"

#: i tre identificativi storici del Mac: nessuno dei tre ha una perdita effettiva
PROGETTI_STORICI = {
    "prj_5a32d5e07a": ("Progetto con stile", [{"testo": "Con stile", "inizio": 0, "fine": 2,
                                               "id": "el:1", "stile_origine": "dichiarato",
                                               "stile": {"famiglia": "space_grotesk", "dimensione": 73}}]),
    "prj_4775e0f274": ("Progetto con stile ereditato", [{"testo": "Stile piatto", "inizio": 0, "fine": 2,
                                                         "famiglia": "serif", "dimensione": 48}]),
    "prj_0614530f2c": ("Progetto senza stile dichiarato", [{"testo": "Nessuno stile", "inizio": 0, "fine": 2}]),
}


# --------------------------------------------------------------------------- #
# ambiente: pacchetto vero e destinazione RC2 senza il nuovo strumento
# --------------------------------------------------------------------------- #
def _strumenti_disponibili() -> bool:
    return shutil.which("zip") is not None and shutil.which("unzip") is not None


@pytest.fixture(scope="module")
def pacchetto_rc4(tmp_path_factory) -> Path:
    """Lo ZIP ufficiale, costruito dalla procedura di consegna (non a mano)."""
    if not _strumenti_disponibili():
        pytest.skip("zip/unzip non disponibili: la prova richiede l'archivio vero")
    destinazione = tmp_path_factory.mktemp("pacchetto_rc4")
    esito = subprocess.run(
        ["bash", str(COSTRUISCI), str(destinazione)],
        cwd=str(RADICE),
        env={**os.environ, "KORA_PACCHETTO": NOME_PACCHETTO},
        capture_output=True,
        text=True,
        timeout=900,
    )
    zip_path = destinazione / f"{NOME_PACCHETTO}.zip"
    assert zip_path.is_file(), esito.stdout + esito.stderr
    # struttura reale: app/ (codice e strumenti), collaudo/ (copia piatta), VERSIONE
    with zipfile.ZipFile(zip_path) as archivio:
        nomi = archivio.namelist()
    assert f"{NOME_PACCHETTO}/app/tools/collaudo_3753/collaudo_firma_3753.py" in nomi
    assert f"{NOME_PACCHETTO}/collaudo/collaudo_firma_3753.py" in nomi
    return zip_path


def _database_storico(percorso: Path) -> None:
    connessione = sqlite3.connect(percorso)
    connessione.execute(
        "CREATE TABLE projects (id TEXT PRIMARY KEY, title TEXT, storyboard_json TEXT, current_version INTEGER)"
    )
    for identificativo, (titolo, testi) in PROGETTI_STORICI.items():
        scena = [{
            "scene_number": 1, "start_frame": 0, "end_frame": 90, "duration_frames": 90,
            "start_sec": 0.0, "end_sec": 3.0, "duration_sec": 3.0, "narrative_goal": "prova",
            "spoken_text": "", "screen_texts": testi,
        }]
        connessione.execute(
            "INSERT INTO projects VALUES (?, ?, ?, ?)",
            (identificativo, titolo, json.dumps(scena), 6),
        )
    connessione.commit()
    connessione.close()


def _destinazione_rc2(percorso: Path) -> Path:
    """Ricostruisce una 3.7.5.2 sul modello di quella del Mac: senza il 3753."""
    if percorso.exists():
        shutil.rmtree(percorso)
    percorso.mkdir(parents=True)
    for cartella in ("kora_studio", "lib", "tools", "pipeline_defs", "schemas", "skills", "styles"):
        shutil.copytree(
            RADICE / cartella,
            percorso / cartella,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache"),
        )
    # il difetto da riprodurre: la destinazione RC2 NON ha il nuovo strumento
    shutil.rmtree(percorso / "tools" / "collaudo_3753", ignore_errors=True)
    assert not (percorso / "tools" / "collaudo_3753").exists()
    assert (percorso / "tools" / "collaudo_3752" / "collaudo_firma_3752.py").is_file()
    for nome in ("start.sh", "verifica.sh", "README.md", "requirements.txt"):
        if (RADICE / nome).is_file():
            shutil.copy2(RADICE / nome, percorso / nome)
    (percorso / "VERSIONE").write_text("3.7.5.2\n", encoding="utf-8")
    (percorso / "assets").mkdir()
    (percorso / "kora_data").mkdir()
    _database_storico(percorso / "kora_data" / "kora_studio.db")
    (percorso / ".env").write_text("KORA_TEST=1\n", encoding="utf-8")
    # la .venv della copia: nella sandbox è l'ambiente di collaudo
    (percorso / ".venv").symlink_to(RADICE / ".venv", target_is_directory=True)
    return percorso


@pytest.fixture(scope="module")
def modello_rc2(tmp_path_factory) -> Path:
    return _destinazione_rc2(tmp_path_factory.mktemp("modello") / "installazione")


@pytest.fixture()
def destinazione(modello_rc2: Path, tmp_path: Path) -> Path:
    """Una copia usa e getta del modello: ogni prova parte dallo stesso stato."""
    copia = tmp_path / "installazione"
    shutil.copytree(modello_rc2, copia, symlinks=True)
    return copia


def _esegui(args: list[str], casa: Path, evidenze: Path, timeout: int = 900):
    ambiente = {chiave: valore for chiave, valore in os.environ.items() if chiave != "CARTESIA_API_KEY"}
    ambiente["HOME"] = str(casa)
    casa.mkdir(parents=True, exist_ok=True)
    return subprocess.run(
        ["bash", str(INSTALLER), *args, "--evidenze", str(evidenze)],
        cwd=str(RADICE),
        env=ambiente,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _letture(evidenze: Path) -> dict:
    """Evidenze conservate: tabella degli strumenti, esiti, rapporto, codice."""
    strumenti = []
    tsv = evidenze / "strumenti_eseguiti.tsv"
    assert tsv.is_file(), f"tabella degli strumenti assente in {evidenze}"
    for riga in tsv.read_text(encoding="utf-8").splitlines():
        parti = riga.split("\t")
        if len(parti) >= 4:
            strumenti.append({"ruolo": parti[0], "percorso": parti[1],
                              "versione": parti[2], "sha256": parti[3]})
    rapporto = {}
    if (evidenze / "rapporto_installer.json").is_file():
        rapporto = json.loads((evidenze / "rapporto_installer.json").read_text(encoding="utf-8"))
    esiti = []
    if (evidenze / "esiti.txt").is_file():
        for riga in (evidenze / "esiti.txt").read_text(encoding="utf-8").splitlines():
            parti = riga.split("\t")
            if len(parti) >= 2:
                esiti.append((parti[0], parti[1], parti[2] if len(parti) > 2 else ""))
    codice = None
    if (evidenze / "codice_uscita.txt").is_file():
        codice = int((evidenze / "codice_uscita.txt").read_text(encoding="utf-8").strip() or -1)
    return {"strumenti": strumenti, "rapporto": rapporto, "esiti": esiti, "codice": codice}


# --------------------------------------------------------------------------- #
# 1. verifica preventiva: gli strumenti vengono dal PACCHETTO, non dai vecchi
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def verifica_preventiva(pacchetto_rc4: Path, modello_rc2: Path, tmp_path_factory):
    evidenze = tmp_path_factory.mktemp("evidenze_verifica")
    destinazione = tmp_path_factory.mktemp("verifica") / "installazione"
    shutil.copytree(modello_rc2, destinazione, symlinks=True)
    casa = tmp_path_factory.mktemp("casa_verifica")
    esito = _esegui(
        ["--verifica", "--cartella", str(destinazione), "--da-zip", str(pacchetto_rc4)],
        casa, evidenze,
    )
    return {"esito": esito, "evidenze": evidenze, "destinazione": destinazione,
            "letture": _letture(evidenze)}


def test_verifica_preventiva_esegue_il_collaudo_3753_del_pacchetto(verifica_preventiva):
    """Il difetto del Mac: prima eseguiva `collaudo_firma_3752.py`. Ora il 3753."""
    strumenti = verifica_preventiva["letture"]["strumenti"]
    firma = [v for v in strumenti if v["ruolo"].startswith("collaudo firma")]
    assert firma, f"nessun collaudo della firma registrato: {strumenti}"
    percorso = firma[0]["percorso"]
    assert Path(percorso).name == "collaudo_firma_3753.py", f"strumento sbagliato: {percorso}"
    assert "/app/tools/collaudo_3753/" in percorso, (
        "in verifica preventiva il collaudo deve venire dal PACCHETTO estratto: " + percorso
    )
    assert firma[0]["versione"] == "3.7.5.3"
    assert len(firma[0]["sha256"]) == 64

    # nessun vecchio collaudo è stato eseguito
    assert all("collaudo_firma_3752.py" not in v["percorso"] for v in strumenti)
    assert "collaudo_firma_3752.py" not in verifica_preventiva["esito"].stdout

    rapporto = json.loads(
        (verifica_preventiva["evidenze"] / "collaudo_firma_verifica.json").read_text(encoding="utf-8")
    )
    assert rapporto["protocollo"] == "kora-collaudo-firma/3"
    assert rapporto["strumento"] == "collaudo_firma_3753.py"
    assert rapporto["conteggi"]["FAIL"] == 0, rapporto["conteggi"]
    assert rapporto["conteggi"]["PASS"] == 19, rapporto["conteggi"]
    assert rapporto["codice_uscita"] == 0


def test_verifica_preventiva_applica_la_classificazione_mac06(verifica_preventiva):
    """La diagnosi tipografica in verifica preventiva è quella del 3.7.5.3."""
    strumenti = verifica_preventiva["letture"]["strumenti"]
    diagnosi = [v for v in strumenti if v["ruolo"].startswith("diagnosi tipografica")]
    assert diagnosi, f"nessuna diagnosi tipografica registrata: {strumenti}"
    assert Path(diagnosi[0]["percorso"]).name == "diagnosi_progetti_tipografia.py"
    assert "/app/tools/collaudo_3753/" in diagnosi[0]["percorso"]
    assert diagnosi[0]["versione"] == "3.7.5.3"

    rapporto = json.loads(
        (verifica_preventiva["evidenze"] / "tipografia_verifica.json").read_text(encoding="utf-8")
    )
    assert rapporto["versione_diagnosi"] == "3.7.5.3"
    riepilogo = rapporto["riepilogo"]
    assert riepilogo["regola_da_reimportare"] == "perdita_effettiva > 0"
    # i tre progetti storici del Mac: nessuno «da reimportare»
    assert riepilogo["da_reimportare"] == [], riepilogo
    assert riepilogo["classificazione"]["perdita_effettiva"] == 0
    assert {p["id"] for p in rapporto["progetti"]} == set(PROGETTI_STORICI)
    for progetto in rapporto["progetti"]:
        assert progetto["reimport_consigliato"] is False
        assert set(progetto["classificazione_testi"]) == {
            "perdita_effettiva", "stile_ereditato", "assenza_intenzionale", "non_verificabile"
        }


def test_il_vecchio_strumento_vedrebbe_da_reimportare_e_il_nuovo_no(tmp_path):
    """Prova causale, sullo stesso database: il difetto era la REGOLA, non i dati."""
    db = tmp_path / "kora.db"
    connessione = sqlite3.connect(db)
    connessione.execute(
        "CREATE TABLE projects (id TEXT PRIMARY KEY, title TEXT, storyboard_json TEXT, current_version INTEGER)"
    )
    for identificativo, (titolo, testi) in PROGETTI_STORICI.items():
        scena = [{"scene_number": 1, "start_frame": 0, "end_frame": 90, "duration_frames": 90,
                  "start_sec": 0.0, "end_sec": 3.0, "duration_sec": 3.0, "narrative_goal": "prova",
                  "spoken_text": "", "screen_texts": testi}]
        connessione.execute("INSERT INTO projects VALUES (?, ?, ?, ?)",
                            (identificativo, titolo, json.dumps(scena), 6))
    connessione.commit()
    connessione.close()

    def esegui(strumento: Path, out: Path) -> dict:
        esito = subprocess.run(
            [sys.executable, str(strumento), "--db", str(db), "--out", str(out)],
            capture_output=True, text=True, timeout=180,
        )
        assert esito.returncode == 0, esito.stderr + esito.stdout
        return json.loads(out.read_text(encoding="utf-8"))

    vecchio = esegui(STRUMENTO_3752, tmp_path / "vecchio.json")
    nuovo = esegui(STRUMENTO_3753, tmp_path / "nuovo.json")

    # il 3.7.5.2 dichiara da reimportare i progetti che hanno testi senza stile
    vecchio_da_reimportare = (vecchio.get("riepilogo") or {}).get("da_reimportare") or []
    assert vecchio_da_reimportare, f"il 3.7.5.2 non segnala nulla: {json.dumps(vecchio)[:400]}"
    assert {v["id"] for v in vecchio_da_reimportare} == {
        "prj_4775e0f274"
    }, "atteso: il progetto con stile dichiarato in forma grezza"
    assert any(p.get("reimport_consigliato") for p in vecchio.get("progetti") or [])

    # il 3.7.5.3 classifica: nessuna perdita effettiva ⇒ niente reimport
    assert nuovo["riepilogo"]["da_reimportare"] == []
    assert nuovo["riepilogo"]["regola_da_reimportare"] == "perdita_effettiva > 0"


# --------------------------------------------------------------------------- #
# 2. applicazione: dopo la sostituzione si usano gli strumenti INSTALLATI
# --------------------------------------------------------------------------- #
def test_applicazione_usa_gli_strumenti_dell_installazione(pacchetto_rc4: Path, destinazione: Path,
                                                            tmp_path: Path):
    evidenze = tmp_path / "evidenze_applica"
    casa = tmp_path / "casa"
    esito = _esegui(
        ["--applica", "--no-avvio", "--sì", "--porta", "8021",
         "--cartella", str(destinazione), "--da-zip", str(pacchetto_rc4)],
        casa, evidenze,
    )
    letture = _letture(evidenze)
    strumenti = letture["strumenti"]

    assert (destinazione / "VERSIONE").read_text(encoding="utf-8").strip() == "3.7.5.3"

    # PRE (prima) dal pacchetto, POST (dopo) dall'installazione aggiornata
    prima = [v for v in strumenti if v["ruolo"] == "diagnosi tipografica (prima)"]
    dopo = [v for v in strumenti if v["ruolo"] == "diagnosi tipografica (dopo)"]
    assert prima and dopo, [v["ruolo"] for v in strumenti]
    assert "/app/tools/collaudo_3753/" in prima[0]["percorso"]
    assert dopo[0]["percorso"].startswith(str(destinazione)), dopo[0]["percorso"]
    assert "/tools/collaudo_3753/" in dopo[0]["percorso"]
    assert prima[0]["versione"] == dopo[0]["versione"] == "3.7.5.3"

    # il collaudo della firma gira DUE volte (prima e dopo) e sempre col 3753
    firme = [v for v in strumenti if v["ruolo"].startswith("collaudo firma")]
    assert len(firme) == 2, firme
    assert all(Path(v["percorso"]).name == "collaudo_firma_3753.py" for v in firme)
    assert firme[-1]["percorso"].startswith(str(destinazione))
    assert all("collaudo_firma_3752.py" not in v["percorso"] for v in strumenti)

    # --no-avvio rispettato, e nessun avvio mascherato
    assert any(e[0] == "WARN" and e[1] == "Backend non avviato" for e in letture["esiti"])
    assert "Avvio saltato (--no-avvio)" in esito.stdout

    # gli strumenti eseguiti sono anche nel rapporto JSON, con percorso e impronta
    rapporto = letture["rapporto"]
    assert rapporto["strumenti_eseguiti"], "rapporto senza strumenti_eseguiti"
    assert all(len(v["sha256"]) == 64 for v in rapporto["strumenti_eseguiti"])

    # contratto dei codici di uscita (RC3) ancora rispettato
    conteggi = rapporto["conteggi"]
    atteso = 1 if conteggi["FAIL"] > 0 else (2 if conteggi["WARN"] > 0 else 0)
    assert letture["codice"] == esito.returncode == atteso, (conteggi, letture["codice"], esito.returncode)


# --------------------------------------------------------------------------- #
# 3. strumento mancante = errore esplicito (nessun ripiego silenzioso)
# --------------------------------------------------------------------------- #
def test_strumento_mancante_e_un_errore_esplicito(destinazione: Path, tmp_path: Path):
    """Un pacchetto senza gli strumenti 3753 non deve «ripiegare» in silenzio."""
    radice = tmp_path / "estratto" / "KORA_senza_strumenti"
    (radice / "app" / "kora_studio" / "api").mkdir(parents=True)
    (radice / "app" / "kora_studio" / "api" / "app.py").write_text("# sola presenza\n", encoding="utf-8")
    (radice / "VERSIONE").write_text("3.7.5.3\n", encoding="utf-8")
    shutil.copy2(INSTALLER, radice / "aggiorna_kora_3.7.5.3.sh")
    zip_path = tmp_path / "pacchetto_senza_strumenti.zip"
    with zipfile.ZipFile(zip_path, "w") as archivio:
        for percorso in radice.rglob("*"):
            archivio.write(percorso, percorso.relative_to(radice.parent))

    evidenze = tmp_path / "evidenze_mancante"
    esito = _esegui(["--verifica", "--cartella", str(destinazione), "--da-zip", str(zip_path)],
                    tmp_path / "casa", evidenze)
    letture = _letture(evidenze)
    mancanti = [e for e in letture["esiti"] if e[0] == "FAIL" and "Strumento di collaudo richiesto" in e[1]]
    assert mancanti, f"nessun FAIL esplicito: {letture['esiti']}"
    assert any("collaudo_firma_3753.py" in e[2] for e in mancanti)
    assert esito.returncode == 1
    assert letture["codice"] == 1


# --------------------------------------------------------------------------- #
# 4. il difetto non può tornare: guardia sul testo dell'installer
# --------------------------------------------------------------------------- #
def test_installer_non_passa_piu_il_vecchio_collaudo():
    testo = INSTALLER.read_text(encoding="utf-8")
    assert 'collaudo_firma "$CARTELLA/tools/collaudo_3752/collaudo_firma_3752.py"' not in testo
    assert "collaudo_firma_3753.py" in testo
    assert "richiedi_strumento" in testo

    # nessun ramo «se manca il 3753 uso il 3752» dentro il collaudo della firma
    avvio = testo.index("collaudo_firma() {")
    fine = testo.index("confronta_tipografia() {")
    assert avvio < fine, "ordine delle funzioni cambiato: aggiorna questa guardia"
    corpo = testo[avvio:fine]
    assert "collaudo_firma_3752.py" not in corpo, "il collaudo della firma cita ancora il 3.7.5.2"
    assert "collaudo_firma_3753.py" in corpo
