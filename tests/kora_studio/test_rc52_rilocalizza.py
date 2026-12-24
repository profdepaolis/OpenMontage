"""RC5.2 · rialocazione completa e credenziali (A-RC51-02/03/11).

La copia isolata della RC5.1 era «riallocata» solo a metà: i metadati citavano
ancora il percorso originale (firma compresa) e nella HOME restava una chiave
ereditata. Qui si verifica che i riferimenti si trovino **anche** nei metadati e
nel database, che si riscrivano davvero, e che delle credenziali si dica il nome
senza mai il valore.
"""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
STRUMENTO = RADICE / "tools" / "collaudo_3753" / "rilocalizza_3753.py"
ORIGINE = "/Users/po/KORA_prova_3.7.5.3_RC51"


def _copia(tmp_path: Path) -> Path:
    base = tmp_path / "KORA_prova_3.7.5.3_RC52"
    (base / "kora_data" / "projects" / "prj_prova").mkdir(parents=True)
    (base / "kora_studio").mkdir()
    (base / "kora_data" / "projects" / "prj_prova" / "meta.json").write_text(
        json.dumps({"firma": {"asset": f"{ORIGINE}/kora_data/assets/firma.mp3"}, "titolo": "Prova"}),
        encoding="utf-8",
    )
    (base / ".env").write_text(
        "FREELLMAPI_API_KEY=segreto-che-non-deve-uscire\nKORA_MODE=locale\n", encoding="utf-8"
    )
    connessione = sqlite3.connect(base / "kora_data" / "kora.db")
    connessione.execute("CREATE TABLE projects (id TEXT, preferences_json TEXT, output_video_path TEXT)")
    connessione.execute(
        "INSERT INTO projects VALUES (?,?,?)",
        ("prj_prova", json.dumps({"firma": f"{ORIGINE}/kora_data/assets/firma.mp3"}), None),
    )
    connessione.execute("CREATE TABLE metrics (id TEXT, note TEXT)")
    connessione.execute("INSERT INTO metrics VALUES ('m1', 'nessun percorso qui')")
    connessione.commit()
    connessione.close()
    return base


def _esegui(base: Path, *extra: str) -> tuple[int, dict]:
    uscita = base.parent / "rilocalizza.json"
    comando = [
        sys.executable,
        str(STRUMENTO),
        "--installazione",
        str(base),
        "--da",
        ORIGINE,
        "--out",
        str(uscita),
        *extra,
    ]
    esito = subprocess.run(comando, capture_output=True, text=True, timeout=180)
    return esito.returncode, json.loads(uscita.read_text(encoding="utf-8")), esito.stdout


def test_riferimenti_trovati_anche_nei_metadati_e_nel_db(tmp_path):
    base = _copia(tmp_path)
    codice, rapporto, _ = _esegui(base)
    assert codice == 1
    file_trovati = {voce["file"] for voce in rapporto["riferimenti_file"]}
    assert "kora_data/projects/prj_prova/meta.json" in file_trovati
    assert rapporto["riferimenti_db"]["tabelle"] == {"projects": 1}
    assert rapporto["esito"]["riferimenti_residui"] == "FAIL"


def test_riscrittura_completa_verificata(tmp_path):
    base = _copia(tmp_path)
    (base / ".env").unlink()  # qui si misura la rialocazione, non le credenziali
    codice, rapporto, stdout = _esegui(base, "--applica")
    assert codice == 0, stdout
    assert rapporto["restanti_file"] == []
    assert sum(rapporto["restanti_db"]["tabelle"].values()) == 0
    assert rapporto["db_riscritto"]["integrita"] == "ok"

    testo = (base / "kora_data" / "projects" / "prj_prova" / "meta.json").read_text(encoding="utf-8")
    assert ORIGINE not in testo
    assert str(base) in testo
    # il backup si conserva, non si cancella
    backup = base / ".rilocalizza_backup" / "kora_data" / "projects" / "prj_prova" / "meta.json"
    assert backup.is_file() and ORIGINE in backup.read_text(encoding="utf-8")
    assert (base / "kora_data" / "kora.db.prima_rilocalizzazione").is_file()
    # la seconda tabella, che non citava nulla, non è stata toccata
    connessione = sqlite3.connect(base / "kora_data" / "kora.db")
    assert connessione.execute("SELECT note FROM metrics").fetchone()[0] == "nessun percorso qui"
    connessione.close()


def test_credenziali_nominate_mai_mostrate(tmp_path):
    base = _copia(tmp_path)
    codice, rapporto, stdout = _esegui(base)
    assert codice == 1
    nomi = [voce["nome"] for voce in rapporto["credenziali"]]
    assert "FREELLMAPI_API_KEY" in nomi
    assert "segreto-che-non-deve-uscire" not in stdout
    assert "segreto-che-non-deve-uscire" not in json.dumps(rapporto)
    assert rapporto["esito"]["credenziali"] == "FAIL"


def test_chiave_vuota_non_e_una_credenziale_attiva(tmp_path):
    base = _copia(tmp_path)
    (base / ".env").write_text("FREELLMAPI_API_KEY=\n", encoding="utf-8")
    codice, rapporto, _ = _esegui(base)
    assert rapporto["esito"]["credenziali"] == "PASS"
    assert codice == 1  # restano i riferimenti, ma la credenziale non c'è


def test_origine_non_assoluta_rifiutata(tmp_path):
    base = _copia(tmp_path)
    esito = subprocess.run(
        [sys.executable, str(STRUMENTO), "--installazione", str(base), "--da", "KORA_prova"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert esito.returncode == 2
    assert "percorso assoluto" in esito.stderr

def test_credenziali_escluse_senza_toccare_il_resto(tmp_path):
    base = _copia(tmp_path)
    codice, rapporto, stdout = _esegui(base, "--escludi-credenziali")
    assert "segreto-che-non-deve-uscire" not in stdout
    assert rapporto["esito"]["credenziali"] == "PASS"
    assert rapporto["file_credenziali_escluse"] == [".env"]
    righe = (base / ".env").read_text(encoding="utf-8").splitlines()
    assert "FREELLMAPI_API_KEY=" in righe
    assert "KORA_MODE=locale" in righe  # le altre righe restano, una per riga
    assert len(righe) == 2
    backup = base / ".rilocalizza_backup" / ".env"
    assert "segreto-che-non-deve-uscire" in backup.read_text(encoding="utf-8")


def test_credenziali_con_spazi_e_export_vengono_verificate_dopo_l_azzeramento(tmp_path):
    base = _copia(tmp_path)
    segreto = "segreto con spazi"
    (base / ".env").write_text(
        f'export FREELLMAPI_API_KEY="{segreto}" # commento\nKORA_MODE=locale\n',
        encoding="utf-8",
    )
    _, rapporto, stdout = _esegui(base, "--escludi-credenziali")
    assert rapporto["esito"]["credenziali"] == "PASS"
    assert segreto not in stdout
    assert segreto not in json.dumps(rapporto)
    righe = (base / ".env").read_text(encoding="utf-8").splitlines()
    assert righe[0].startswith("export FREELLMAPI_API_KEY=")
    assert "commento" in righe[0]
    assert righe[1] == "KORA_MODE=locale"


def test_master_key_con_spazi_viene_azzero_senza_divulgare(tmp_path):
    base = _copia(tmp_path)
    segreto = "maestro con spazi"
    (base / ".env").write_text(
        f"KORA_MASTER_KEY='{segreto}'\nKORA_MODE=locale\n", encoding="utf-8"
    )
    _, rapporto, stdout = _esegui(base, "--escludi-credenziali")
    assert rapporto["esito"]["credenziali"] == "PASS"
    assert segreto not in stdout
    assert segreto not in json.dumps(rapporto)
    assert (base / ".env").read_text(encoding="utf-8").splitlines()[0].startswith("KORA_MASTER_KEY=")
    assert segreto in (base / ".rilocalizza_backup" / ".env").read_text(encoding="utf-8")


def test_database_studio_e_origine_posix_vengono_letti_in_sola_lettura(tmp_path):
    base = _copia(tmp_path)
    db = base / "kora_data" / "kora_studio.db"
    db.write_bytes((base / "kora_data" / "kora.db").read_bytes())
    codice, rapporto, _ = _esegui(base, "--db", str(db))
    assert codice == 1  # i riferimenti residue sono rilevati, non riscritti
    assert rapporto["riferimenti_db"]["tabelle"] == {"projects": 1}
    assert not (base / ".rilocalizza_backup").exists()
