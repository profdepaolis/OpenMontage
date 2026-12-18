"""Confeziona la release (pacchetto + inventario SHA-256 + zip).

Uso:  python tools/pack_374.py                       # 3.7.4.2 → consegna_3.7.4.2/
      python tools/pack_374.py --versione 3.7.4 --consegna consegna_3.7.4

Cosa entra nel pacchetto:

* `kora_studio/**` — backend Python **e** interfaccia già compilata (`frontend/out`):
  sul Mac non si compila niente;
* `assets/kora/*.ttf` — i font del Marchio: **senza questi** il Mac ripiega sul
  font bitmap di Pillow e i testi dei fotogrammi escono alti 8 px (difetto 3.7.4);
* `teaser01_originale.json` — la fixture del collaudo A/B, cercata accanto allo
  script: prima lo script la andava a prendere nei percorsi di sviluppo;
* lo script di aggiornamento, il collaudo e le relazioni;
* `MANIFEST.sha256` con l'impronta di **ogni** file (lo script di aggiornamento
  rifiuta di applicare un pacchetto che non corrisponde).

Cosa non entra, mai: `node_modules`, `.next`, `__pycache__`, database, progetti,
materiali del Vault, chiavi, cache. Il pacchetto non contiene dati dell'utente.

Uso:  python tools/pack_374.py
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import zipfile
from pathlib import Path

RADICE = Path(__file__).resolve().parents[1]
VERSIONE = "3.7.4.2"
CONSEGNA = RADICE / f"consegna_{VERSIONE}"
PACCHETTO = CONSEGNA / "pacchetto"
ZIP = CONSEGNA / f"KORA_Studio_{VERSIONE}.zip"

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


def main(argv: list[str] | None = None) -> int:
    global VERSIONE, CONSEGNA, PACCHETTO, ZIP
    analizzatore = argparse.ArgumentParser(description="confeziona la release")
    analizzatore.add_argument("--versione", default=VERSIONE)
    analizzatore.add_argument("--consegna", default=None, help="cartella di consegna (default consegna_<versione>)")
    opzioni = analizzatore.parse_args(argv)
    VERSIONE = opzioni.versione
    CONSEGNA = RADICE / (opzioni.consegna or f"consegna_{VERSIONE}")
    PACCHETTO = CONSEGNA / "pacchetto"
    ZIP = CONSEGNA / f"KORA_Studio_{VERSIONE}.zip"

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

    # --- font del Marchio -------------------------------------------------- #
    # Il difetto della 3.7.4: `ASSETS_KORA_DIR` sta fuori dal pacchetto, quindi
    # sul Mac i .ttf non c'erano e il testo ripiegava sul bitmap di Pillow.
    font = sorted((RADICE / "assets" / "kora").glob("*.ttf"))
    if len(font) < 3:
        print(f"✗ font del Marchio incompleti in assets/kora/ ({len(font)} trovati)")
        return 2
    for file in font:
        arrivo = PACCHETTO / "assets" / "kora" / file.name
        arrivo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(file, arrivo)

    # `kora_studio/config.py` cerca gli asset rispetto alla radice del progetto:
    # controlla che il pacchetto li abbia davvero dove li cerca.
    if not (PACCHETTO / "assets" / "kora" / "SpaceGrotesk.ttf").is_file():
        print("✗ i font non sono finiti nel pacchetto")
        return 2

    # 3.7.4.3 — gli allegati si scelgono **per versione**: ogni consegna porta i
    # propri documenti e i propri collaudi, senza pretendere che esistano ancora
    # quelli della versione precedente.
    obbligatori = [
        CONSEGNA / f"aggiorna_kora_{VERSIONE}.sh",
        CONSEGNA / f"RELAZIONE_{VERSIONE}.md",
        CONSEGNA / "MATRICE_ACCETTAZIONE.md",
    ]
    for obbligatorio in obbligatori:
        if not obbligatorio.is_file():
            print(f"✗ documento obbligatorio mancante: {obbligatorio.relative_to(RADICE)}")
            return 2

    allegati = list(obbligatori)
    # questi due parlano **del** pacchetto (sha del file, identificativo su Drive):
    # non possono stare dentro il pacchetto che descrivono
    fuori_pacchetto = {"LINK_DRIVE.md", "MANIFEST_RELEASE.md"}
    for percorso in sorted(CONSEGNA.glob("*.md")) + sorted(CONSEGNA.glob("*.json")):
        if percorso.is_file() and percorso not in allegati and percorso.name not in fuori_pacchetto:
            allegati.append(percorso)
    # i collaudi viaggiano con il pacchetto, con i loro dati: è la sola copia che
    # gira sul Mac, e deve poter girare senza il repository di sviluppo
    for cartella_audit in sorted((RADICE / "tools").glob("audit_*")):
        for percorso in sorted(cartella_audit.iterdir()):
            if percorso.is_file() and percorso.suffix in {".py", ".json"}:
                allegati.append(percorso)
    allegati.append(RADICE / "requirements.txt")

    for allegato in allegati:
        if not allegato.is_file():
            print(f"✗ allegato mancante: {allegato.relative_to(RADICE)}")
            return 2
        arrivo_allegato = PACCHETTO / allegato.name
        if arrivo_allegato.exists() and _sha256(arrivo_allegato) != _sha256(allegato):
            # due collaudi con lo stesso nome in cartelle diverse: vince il più
            # recente solo se è della versione in corso, altrimenti si segnala
            print(f"· allegato omonimo saltato: {allegato.relative_to(RADICE)}")
            continue
        shutil.copy2(allegato, arrivo_allegato)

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

    print(f"kora_studio: {copiati} file · test: {test_copiati} file · font: {len(font)} · inventario: {len(righe)} file")
    print(f"pacchetto:   {PACCHETTO}")
    print(f"zip:         {ZIP} ({ZIP.stat().st_size / 1048576:.1f} MB)")
    print(f"sha256 zip:  {_sha256(ZIP)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
