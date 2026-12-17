"""Confeziona la release 3.7.4 (pacchetto + inventario SHA-256 + zip).

Cosa entra nel pacchetto:

* `kora_studio/**` — backend Python **e** interfaccia già compilata (`frontend/out`):
  sul Mac non si compila niente;
* lo script di aggiornamento, il collaudo e le relazioni;
* `MANIFEST.sha256` con l'impronta di **ogni** file (lo script di aggiornamento
  rifiuta di applicare un pacchetto che non corrisponde).

Cosa non entra, mai: `node_modules`, `.next`, `__pycache__`, database, progetti,
materiali del Vault, chiavi, cache. Il pacchetto non contiene dati dell'utente.

Uso:  python tools/pack_374.py
"""

from __future__ import annotations

import hashlib
import shutil
import zipfile
from pathlib import Path

RADICE = Path(__file__).resolve().parents[1]
CONSEGNA = RADICE / "consegna_3.7.4"
PACCHETTO = CONSEGNA / "pacchetto"
ZIP = CONSEGNA / "KORA_Studio_3.7.4.zip"
VERSIONE = "3.7.4"

ESCLUSI_DIR = {
    "node_modules",
    ".next",
    "__pycache__",
    ".pytest_cache",
    ".git",
    ".venv",
    "kora_data",
    "out/cache",
}
ESCLUSI_SUFFISSI = {".pyc", ".pyo", ".log", ".DS_Store"}
ESCLUSI_NOMI = {".env", "kora_studio.db", "kora.db"}


def _da_copiare(percorso: Path) -> bool:
    if any(parte in ESCLUSI_DIR for parte in percorso.parts):
        return False
    if percorso.name in ESCLUSI_NOMI:
        return False
    return percorso.suffix not in ESCLUSI_SUFFISSI


def _copia_albero(origine: Path, destinazione: Path) -> int:
    copiati = 0
    for file in sorted(origine.rglob("*")):
        if not file.is_file() or not _da_copiare(file.relative_to(origine)):
            continue
        relativo = file.relative_to(origine)
        if "kora_studio/frontend" in str(relativo).replace("\\", "/"):
            pass
        arrivo = destinazione / relativo
        arrivo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(file, arrivo)
        copiati += 1
    return copiati


def _sha256(percorso: Path) -> str:
    h = hashlib.sha256()
    with percorso.open("rb") as fh:
        for blocco in iter(lambda: fh.read(1 << 20), b""):
            h.update(blocco)
    return h.hexdigest()


def main() -> int:
    if PACCHETTO.exists():
        shutil.rmtree(PACCHETTO)
    PACCHETTO.mkdir(parents=True)

    copiati = _copia_albero(RADICE / "kora_studio", PACCHETTO / "kora_studio")

    # i test viaggiano con il pacchetto: la qualificazione dei 6 fallimenti
    # d'ambiente si fa **sul Mac**, quindi la suite deve essere lì
    test_copiati = _copia_albero(RADICE / "tests" / "kora_studio", PACCHETTO / "tests" / "kora_studio")

    # interfaccia compilata: deve esserci, altrimenti il Mac riceve un guscio vuoto
    out = PACCHETTO / "kora_studio" / "frontend" / "out"
    if not (out / "index.html").is_file():
        print("✗ manca l'interfaccia compilata (kora_studio/frontend/out/index.html)")
        return 2

    allegati = [
        RADICE / "consegna_3.7.4" / "aggiorna_kora_3.7.4.sh",
        RADICE / "consegna_3.7.4" / "RELAZIONE_3.7.4.md",
        RADICE / "consegna_3.7.4" / "MATRICE_ACCETTAZIONE.md",
        RADICE / "consegna_3.7.4" / "SIMULAZIONE_INSTALLER.md",
        RADICE / "consegna_3.7.4" / "collaudo_ab.json",
        RADICE / "consegna_3.7.4" / "collaudo_pannelli.json",
        RADICE / "tools" / "audit_3724" / "collaudo_pannelli.py",
        RADICE / "tools" / "audit_3724" / "prova_mixer_db.py",
        RADICE / "tools" / "audit_3723" / "collaudo_ab.py",
        RADICE / "requirements.txt",
    ]
    for allegato in allegati:
        if not allegato.is_file():
            print(f"✗ allegato mancante: {allegato.relative_to(RADICE)}")
            return 2
        shutil.copy2(allegato, PACCHETTO / allegato.name)

    # inventario: ogni file, tranne l'inventario stesso
    righe = []
    for file in sorted(PACCHETTO.rglob("*")):
        if not file.is_file() or file.name == "MANIFEST.sha256":
            continue
        righe.append(f"{_sha256(file)}  {file.relative_to(PACCHETTO).as_posix()}")
    (PACCHETTO / "MANIFEST.sha256").write_text("\n".join(righe) + "\n", encoding="utf-8")

    if ZIP.exists():
        ZIP.unlink()
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as archivio:
        for file in sorted(PACCHETTO.rglob("*")):
            if file.is_file():
                archivio.write(file, f"KORA_Studio_{VERSIONE}/{file.relative_to(PACCHETTO).as_posix()}")

    print(f"kora_studio: {copiati} file · test: {test_copiati} file · inventario: {len(righe)} file")
    print(f"pacchetto:   {PACCHETTO}")
    print(f"zip:         {ZIP} ({ZIP.stat().st_size / 1048576:.1f} MB)")
    print(f"sha256 zip:  {_sha256(ZIP)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
