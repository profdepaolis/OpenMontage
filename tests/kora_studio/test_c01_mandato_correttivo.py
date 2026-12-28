"""C01–C06 — prove di regressione del mandato correttivo (2026-12-27).

Riproduce, in forma minima e poi end-to-end, il fallimento reale osservato sul
Mac Intel (sessione KORA_COLLAUDO_20261227T024030Z_10562b):

    collaudo_firma_3753.py:140: from kora_studio.core import firma_resolver
    ModuleNotFoundError: No module named 'kora_studio.core'

La collaudo SI ERA INTERROTTO con un traceback durante la verifica PRELIMINARE
sulla baseline 3.7.5.2 (che non contiene kora_studio.core), facendo uscire
l'installer con FAIL=1 anche se i dati erano intatti. Qui si dimostra che:

1. lo strumento, eseguito su una baseline senza kora_studio.core, esce con 3
   (prerequisito assente), scrive un rapporto NOT_TESTED senza traceback;
2. un errore AUTENTICO di import (modulo presente, codice rotto) resta FAIL:
   nessun mascheramento;
3. l'installer in `--verifica` su una baseline simile registra NOT_TESTED per
   il collaudo della firma, non un FAIL;
4. l'installer in `--applica` arriva a fine corsa: il collaudo della firma
   viene eseguito DOPO la sostituzione del codice e superato, e le evidenze
   (strumenti eseguiti, rapporto, provenienza) sono complete;
5. le evidenze sono manifeste (SHA-256) e il temp non viene eliminato se
   qualcosa non è stato copiato integralmente.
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
STRUMENTO = RADICE / "tools" / "collaudo_3753" / "collaudo_firma_3753.py"

NOME_PACCHETTO = "KORA_3.7.5.3_mandato_correttivo"


def _fake_bin(tmp_factory, nome="fakebin") -> Path:
    """Mini ffmpeg/ffprobe di prova: versione 8.0.1-tessus, arch nota.

    Su host non-macOS il risolutore verifica la versione base e registra
    l'architettura reale senza certificarla come Mach-O (la certificazione
    Mach-O x86_64 si fa solo su macOS). Senza questi stub, nessun host CI
    potrebbe esercitare il percorso «risoluzione riuscita».
    """
    d = tmp_factory.mktemp(nome)
    for b in ("ffmpeg", "ffprobe"):
        f = d / b
        f.write_text(
            "#!/bin/bash\n"
            'if [ "${1:-}" = "-version" ]; then\n'
            f'  echo "{b} version 8.0.1-tessus https://evermeet.cx/ffmpeg/"\n'
            "  exit 0\n"
            "fi\n"
            'echo fake >&2\nexit 0\n',
            encoding="utf-8",
        )
        f.chmod(0o755)
    return d


@pytest.fixture(scope="module")
def fakebin(tmp_path_factory) -> Path:
    return _fake_bin(tmp_path_factory)


# --------------------------------------------------------------- fixture
@pytest.fixture(scope="module")
def pacchetto(tmp_path_factory) -> Path:
    """Il pacchetto ufficiale, costruito dalla procedura di consegna."""
    if shutil.which("zip") is None:
        pytest.skip("zip non disponibile: la prova richiede l'archivio vero")
    destinazione = tmp_path_factory.mktemp("pacchetto_mancorr")
    esito = subprocess.run(
        ["bash", str(COSTRUISCI), str(destinazione)],
        cwd=str(RADICE),
        env={**os.environ, "KORA_PACCHETTO": NOME_PACCHETTO},
        capture_output=True, text=True, timeout=1800,
    )
    zip_path = destinazione / f"{NOME_PACCHETTO}.zip"
    assert zip_path.is_file(), esito.stdout + esito.stderr
    with zipfile.ZipFile(zip_path) as archivio:
        nomi = archivio.namelist()
    assert f"{NOME_PACCHETTO}/app/tools/collaudo_3753/collaudo_firma_3753.py" in nomi
    return zip_path


@pytest.fixture()
def fake_baseline(tmp_path) -> Path:
    """La baseline 3.7.5.2 ricostruita: SENZA kora_studio/core, SENZA i tool 3753."""
    dest = tmp_path / "installazione"
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for cartella in ("kora_studio", "lib", "tools", "pipeline_defs", "schemas", "skills", "styles"):
        shutil.copytree(RADICE / cartella, dest / cartella,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache"))
    shutil.rmtree(dest / "tools" / "collaudo_3753", ignore_errors=True)
    # il modulo che distingue la baseline: ASSENTE (come sul Mac)
    shutil.rmtree(dest / "kora_studio" / "core", ignore_errors=True)
    assert not (dest / "kora_studio" / "core").exists()
    assert (dest / "kora_studio" / "__init__.py").is_file()
    for nome in ("start.sh", "verifica.sh", "README.md", "requirements.txt"):
        if (RADICE / nome).is_file():
            shutil.copy2(RADICE / nome, dest / nome)
    (dest / "VERSIONE").write_text("3.7.5.2\n", encoding="utf-8")
    (dest / "assets").mkdir()
    (dest / "kora_data").mkdir()
    # database con lo schema vero dell'applicazione (come la copia reale del Mac)
    schema = subprocess.run(
        [sys.executable, "-c",
         "import sys; from kora_studio.db.database import Database; "
         "Database(sys.argv[1]); print('schema ok')",
         str(dest / "kora_data" / "kora_studio.db")],
        cwd=str(dest), env={**os.environ, "PYTHONPATH": str(dest),
                            "KORA_DATA_DIR": str(dest / "kora_data")},
        capture_output=True, text=True, timeout=120,
    )
    assert "schema ok" in schema.stdout, schema.stdout + schema.stderr
    CONNESSIONE = sqlite3.connect(dest / "kora_data" / "kora_studio.db")
    for ident in ("prj_5a32d5e07a", "prj_4775e0f274", "prj_0614530f2c"):
        scena = [{
            "scene_number": 1, "start_frame": 0, "end_frame": 90, "duration_frames": 90,
            "start_sec": 0.0, "end_sec": 3.0, "duration_sec": 3.0,
            "narrative_goal": "prova", "spoken_text": "",
            "screen_texts": [{"testo": "Prova", "inizio": 0, "fine": 2, "id": "el:1",
                              "stile_origine": "dichiarato",
                              "stile": {"famiglia": "space_grotesk", "dimensione": 73}}],
        }]
        CONNESSIONE.execute(
            "INSERT INTO projects (id, title, theme, mode, preset, status, current_version,"
            " storyboard_json, preferences_json, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (ident, "Progetto " + ident, "mare", "reel", "narrativo", "completed", 6,
             json.dumps(scena), "{}", "2026-12-01T00:00:00+00:00", "2026-12-20T00:00:00+00:00"),
        )
    CONNESSIONE.commit()
    CONNESSIONE.close()
    (dest / ".env").write_text("KORA_TEST=1\n", encoding="utf-8")
    (dest / ".venv").symlink_to(RADICE / ".venv", target_is_directory=True)
    return dest


def _esegui(args, casa, evidenze, timeout=1200, extra_path: str = ""):
    ambiente = {k: v for k, v in os.environ.items() if k != "CARTESIA_API_KEY"}
    ambiente["HOME"] = str(casa)
    if extra_path:
        ambiente["PATH"] = extra_path + os.pathsep + ambiente.get("PATH", "")
    casa.mkdir(parents=True, exist_ok=True)
    return subprocess.run(
        ["bash", str(INSTALLER), *args, "--evidenze", str(evidenze)],
        cwd=str(RADICE), env=ambiente,
        capture_output=True, text=True, timeout=timeout,
    )


def _letture(evidenze: Path):
    esiti = []
    for riga in (evidenze / "esiti.txt").read_text(encoding="utf-8").splitlines():
        parti = riga.split("\t")
        if len(parti) >= 2:
            esiti.append((parti[0], parti[1], parti[2] if len(parti) > 2 else ""))
    strumenti = []
    tsv = evidenze / "strumenti_eseguiti.tsv"
    if tsv.is_file():
        for riga in tsv.read_text(encoding="utf-8").splitlines():
            parti = riga.split("\t")
            if len(parti) >= 4:
                strumenti.append({"ruolo": parti[0], "percorso": parti[1],
                                  "versione": parti[2], "sha256": parti[3]})
    codice = None
    if (evidenze / "codice_uscita.txt").is_file():
        codice = int((evidenze / "codice_uscita.txt").read_text(encoding="utf-8").strip() or -1)
    rapporto = json.loads((evidenze / "rapporto_installer.json").read_text(encoding="utf-8")) \
        if (evidenze / "rapporto_installer.json").is_file() else {}
    return {"esiti": esiti, "strumenti": strumenti, "codice": codice, "rapporto": rapporto}


# --------------------------------------------------- 1. lo strumento, diretto
def test_lo_strumento_contro_una_baseline_esce_3_senza_traceback(tmp_path):
    """Il traceback del Mac non deve più poter apparire: NOT_TESTED, exit 3."""
    baseline = tmp_path / "baseline"
    (baseline / "kora_studio").mkdir(parents=True)
    (baseline / "kora_studio" / "__init__.py").write_text("__version__ = '3.7.5.2'\n", encoding="utf-8")
    (baseline / "VERSIONE").write_text("3.7.5.2\n", encoding="utf-8")
    out = tmp_path / "firma.json"
    esito = subprocess.run(
        [sys.executable, str(STRUMENTO), "--cartella", str(baseline), "--out", str(out)],
        capture_output=True, text=True, timeout=120,
    )
    assert esito.returncode == 3, esito.stdout + esito.stderr
    assert "Traceback" not in esito.stderr + esito.stdout
    assert "ModuleNotFoundError" not in esito.stderr + esito.stdout
    rapporto = json.loads(out.read_text(encoding="utf-8"))
    assert rapporto["esito"] == "NOT_TESTED"
    assert rapporto["codice_uscita"] == 3
    assert rapporto["conteggi"]["NOT_TESTED"] == 1
    assert rapporto["conteggi"]["FAIL"] == 0
    assert rapporto["diagnostica"]["presenza_file_attesi"]["kora_studio/core/firma_resolver.py"] is False


def test_errore_autentico_resta_fail_non_e_mascherato(tmp_path):
    """kora_studio.core ESISTE ma è rotto: FAIL esplicito, mai NOT_TESTED."""
    finta = tmp_path / "finta"
    core = finta / "kora_studio" / "core"
    core.mkdir(parents=True)
    (finta / "kora_studio" / "__init__.py").write_text("", encoding="utf-8")
    (core / "__init__.py").write_text("", encoding="utf-8")
    (core / "firma_resolver.py").write_text("raise ValueError('resolver danneggiato')\n", encoding="utf-8")
    out = tmp_path / "firma_rotta.json"
    esito = subprocess.run(
        [sys.executable, str(STRUMENTO), "--cartella", str(finta), "--out", str(out)],
        capture_output=True, text=True, timeout=120,
    )
    assert esito.returncode == 1
    rapporto = json.loads(out.read_text(encoding="utf-8"))
    assert rapporto["esito"] == "FAIL"
    assert rapporto["conteggi"]["FAIL"] == 1
    assert rapporto["conteggi"]["NOT_TESTED"] == 0
    assert "ValueError" in (rapporto.get("dettaglio_errore") or "")


# --------------------------------------------- 2. l'installer end-to-end
def _firma_esiti(letture):
    return [v for v in letture["esiti"] if "irma" in v[1]]


def test_verifica_su_baseline_registra_not_tested_non_fail(pacchetto, fake_baseline, tmp_path, fakebin):
    casa = tmp_path / "casa"
    evidenze = tmp_path / "evidenze"
    esito = _esegui(
        ["--verifica", "--cartella", str(fake_baseline), "--da-zip", str(pacchetto)],
        casa, evidenze, extra_path=str(fakebin),
    )
    letture = _letture(evidenze)
    firma = _firma_esiti(letture)
    assert letture["codice"] != 1, esito.stdout + esito.stderr
    assert any(v[0] == "NOT_TESTED" for v in firma), letture
    assert not any(v[0] == "FAIL" and "Collaudo della firma" in v[1] for v in firma), firma
    log_collaudo = (evidenze / "collaudo_firma.log")
    testo_log = log_collaudo.read_text(encoding="utf-8") if log_collaudo.is_file() else ""
    assert "Traceback" not in esito.stdout + esito.stderr + testo_log


def test_applica_arriva_in_fondo_e_il_collaudo_post_aggiornamento_passa(
        pacchetto, fake_baseline, tmp_path, fakebin):
    casa = tmp_path / "casa"
    evidenze = tmp_path / "evidenze"
    esito = _esegui(
        ["--applica", "--no-avvio", "--sì", "--porta", "8021",
         "--cartella", str(fake_baseline), "--da-zip", str(pacchetto)],
        casa, evidenze, extra_path=str(fakebin),
    )
    letture = _letture(evidenze)
    assert (fake_baseline / "VERSIONE").read_text(encoding="utf-8").strip() == "3.7.5.3"
    firma = _firma_esiti(letture)
    # preliminare: NOT_TESTED (baseline); dopo l'aggiornamento: eseguito e PASS
    assert any(v[0] == "NOT_TESTED" and "preliminare" in v[1].lower() for v in firma), firma
    post = [v for v in firma if "livello A 3.7.5.3" in v[1]]
    assert post and post[0][0] == "PASS", firma
    # lo strumento del collaudo post-aggiornamento viene dall'INSTALLAZIONE aggiornata
    ruoli = [v for v in letture["strumenti"] if v["ruolo"].startswith("collaudo firma")]
    assert ruoli, letture["strumenti"]
    assert any(str(fake_baseline) in v["percorso"] for v in ruoli), ruoli
    assert any(v["versione"] == "3.7.5.3" for v in ruoli)
    # nessuna FAIL nuova e nessuna impronta assente
    lavoro_fail = [v for v in letture["esiti"] if v[0] == "FAIL"]
    assert not lavoro_fail, (lavoro_fail, esito.stdout[-2000:])


def test_rapporto_installer_dichiara_la_provenienza_del_pacchetto(
        pacchetto, fake_baseline, tmp_path, fakebin):
    """C05 — il rapporto non può più dire «commit sconosciuto»: lo dichiara il manifest."""
    casa = tmp_path / "casa"
    evidenze = tmp_path / "evidenze"
    esito = _esegui(
        ["--verifica", "--cartella", str(fake_baseline), "--da-zip", str(pacchetto)],
        casa, evidenze, extra_path=str(fakebin),
    )
    letture = _letture(evidenze)
    rapporto = letture["rapporto"]
    assert rapporto.get("commit_pacchetto") not in (None, "sconosciuto", ""), rapporto
    assert rapporto.get("versione_pacchetto") == "3.7.5.3"
    assert rapporto.get("zip_sha256") not in (None, "non calcolabile")
    assert (evidenze / "provenienza_pacchetto.json").is_file()


def test_evidenze_contengono_manifest_sha256_verificabile(pacchetto, fake_baseline, tmp_path, fakebin):
    """C04 — ogni file dichiarato nelle evidenze deve esserci e coerente."""
    casa = tmp_path / "casa"
    evidenze = tmp_path / "evidenze"
    esito = _esegui(
        ["--verifica", "--cartella", str(fake_baseline), "--da-zip", str(pacchetto)],
        casa, evidenze, extra_path=str(fakebin),
    )
    manifest = evidenze / "evidenze_manifest.sha256"
    assert manifest.is_file(), "manifest SHA-256 delle evidenze assente"
    verifica = subprocess.run(
        ["shasum", "-a", "256", "-c", "evidenze_manifest.sha256"],
        cwd=str(evidenze), capture_output=True, text=True,
    )
    assert verifica.returncode == 0, verifica.stdout + verifica.stderr
    note = (evidenze / "manifesto_evidenze.txt").read_text(encoding="utf-8")
    assert "verificato" in note
