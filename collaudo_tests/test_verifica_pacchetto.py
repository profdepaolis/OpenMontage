#!/usr/bin/env python3
# =============================================================================
#  KORA Studio 3.7.5.3 — test fixture del verificatore del pacchetto
# =============================================================================
#  Riproduce la causa del blocco HOTFIX1 sul Mac Intel (Fase 1b): il verificatore
#  chiamava «git archive HEAD» con cwd fuori dal repository → CalledProcessError
#  → traceback → FAIL interno. Questi test provano la correzione su fixtures
#  costruite al volo (nessuna dipendenza dal repository per i casi non-git).
#
#  NON sono prove su Mac Intel. Esecuzione: python3 collaudo_tests/test_verifica_pacchetto.py
# =============================================================================
import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

# Due layout: nel repository (collaudo_tests/ -> tools/collaudo_3753/)
# e nel pacchetto di consegna (collaudo/fixture_tests/ -> collaudo/).
_QUI = Path(__file__).resolve().parent
for _cand in (
    _QUI.parent / "tools" / "collaudo_3753" / "verifica_pacchetto.py",  # repository
    _QUI.parent / "verifica_pacchetto.py",                                     # pacchetto (collaudo/)
):
    if _cand.is_file():
        VERIFICA = _cand
        break
else:
    VERIFICA = _QUI.parent / "tools" / "collaudo_3753" / "verifica_pacchetto.py"  # segnalerà il mancante


def crea_fixture(destinazione: Path, nome_radice: str = "KORA_TEST", corrompi: str | None = None) -> Path:
    radice = destinazione / nome_radice
    percorso = destinazione / f"fixture_{corrompi or 'ok'}.zip"
    files = {
        f"{radice.name}/VERSIONE": b"3.7.5.3\n",
        f"{radice.name}/app/hello.txt": b"kora\n",
    }

    def h(b: bytes) -> str:
        return hashlib.sha256(b).hexdigest()

    manifest = "# MANIFEST SHA-256 — fixture di prova\n"
    somme = ""
    for nome, contenuto in files.items():
        rel = nome.split("/", 1)[1]
        manifest += f"{h(contenuto)}  ./{rel}\n"
        somme += f"{h(contenuto)}  {rel}\n"
    if corrompi == "somme":
        somme = "0" + somme[1:]
    if corrompi == "manifest":
        manifest = "# MANIFEST SHA-256 — fixture di prova\n" + "0" + manifest.splitlines(keepends=True)[1][1:]
    if corrompi == "manca_file":
        # il manifest dichiara un file che non mettiamo nell'archivio
        manifest += h(b"assente") + "  ./app/manca.txt\n"

    with zipfile.ZipFile(percorso, "w") as z:
        for nome, contenuto in files.items():
            z.writestr(nome, contenuto)
        z.writestr(f"{radice.name}/SHA256SUMS", somme)
        z.writestr(f"{radice.name}/MANIFEST_SHA256.md", manifest)
    return percorso


def esegui(zip_path: Path, cwd: Path, repo: str | None = None) -> tuple[int, dict]:
    cmd = [sys.executable, str(VERIFICA), "--zip", str(zip_path)]
    if repo is not None:
        cmd += ["--repo", str(repo)]
    r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=120)
    try:
        rapporto = json.loads(r.stdout)
    except json.JSONDecodeError:
        rapporto = {"ok": None, "errore": r.stdout + r.stderr}
    return r.returncode, rapporto


def main() -> int:
    risultati: list[tuple[str, bool, str]] = []

    def registra(nome: str, ok: bool, dettaglio: str = ""):
        risultati.append((nome, ok, dettaglio))
        print(f"  {'PASS' if ok else 'FAIL'}  {nome}" + (f" — {dettaglio}" if dettaglio else ""))

    print("KORA Studio 3.7.5.3 — test fixture del verificatore del pacchetto\n")

    with tempfile.TemporaryDirectory(prefix="kora_verif_") as t:
        tmp = Path(t)

        # A. pacchetto integro, cwd FUORI da un repository → exit 0, commit NON_APPLICABILE
        fix = crea_fixture(tmp, corrompi=None)
        codice, rap = esegui(fix, tmp)
        registra("integro fuori dal repository → exit 0, commit NON_APPLICABILE",
                 codice == 0 and rap.get("ok") is True and rap.get("commit", {}).get("stato") == "NON_APPLICABILE",
                 str(rap.get("commit", {}).get("motivo", ""))[:80])

        # B. SHA256SUMS corrotto → exit 1, nessun crash
        fix = crea_fixture(tmp, "KORA_TEST2", corrompi="somme")
        codice, rap = esegui(fix, tmp)
        registra("SHA256SUMS corrotto → FAIL", codice == 1 and rap.get("ok") is False and rap.get("somme", {}).get("ok") is False)

        # C. manifest corrotto → exit 1
        fix = crea_fixture(tmp, "KORA_TEST3", corrompi="manifest")
        codice, rap = esegui(fix, tmp)
        registra("manifest corrotto → FAIL", codice == 1 and rap.get("ok") is False and rap.get("manifest", {}).get("ok") is False)

        # D. file dichiarato dal manifest ma assente → FAIL
        fix = crea_fixture(tmp, "KORA_TEST4", corrompi="manca_file")
        codice, rap = esegui(fix, tmp)
        registra("file del manifest assente → FAIL", codice == 1 and rap.get("ok") is False)

        # E. due cartelle radice → exit 1 (struttura)
        doppio = tmp / "doppio.zip"
        with zipfile.ZipFile(doppio, "w") as z:
            z.writestr("A/x.txt", b"a")
            z.writestr("B/y.txt", b"b")
        codice, rap = esegui(doppio, tmp)
        registra("due radici nell'archivio → FAIL", codice == 1 and rap.get("ok") is False and "radice" in str(rap.get("errore", "")))

        # F. repository raggiungibile, app/ non nel commit → commit FAIL, exit 1
        fix = crea_fixture(tmp, "KORA_TEST6", corrompi=None)
        repo = tmp / "repo"
        repo.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "--allow-empty", "-m", "init"], check=True,
                       env={"PATH": "/usr/bin:/bin", "HOME": str(tmp), "GIT_AUTHOR_NAME": "t",
                            "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})
        codice, rap = esegui(fix, tmp, repo=repo)
        registra("repo raggiungibile, app/ fuori commit → commit FAIL (fail-closed)",
                 codice == 1 and rap.get("commit", {}).get("stato") == "FAIL")

        # G. commit inesistente in un repo valido → NON_APPLICABILE (integrità certa)
        codice, rap = esegui(fix, tmp, repo=repo)  # stesso repo, HEAD esiste: caso F già coperto
        codice2, rap2 = esegui(fix, tmp, repo=tmp / "nessun_repo")
        registra("repo inesistente → NON_APPLICABILE (exit 0)",
                 codice2 == 0 and rap2.get("commit", {}).get("stato") == "NON_APPLICABILE")

        # H. ZIP danneggiato → nessun traceback, exit 1
        corrotto = tmp / "corrotto.zip"
        corrotto.write_bytes(b"not a zip at all")
        r = subprocess.run([sys.executable, str(VERIFICA), "--zip", str(corrotto)],
                           cwd=str(tmp), capture_output=True, text=True, timeout=60)
        registra("ZIP danneggiato → exit 1, nessun traceback",
                 r.returncode == 1 and "Traceback" not in (r.stdout + r.stderr))

    superati = sum(1 for _, ok, _ in risultati if ok)
    print(f"\nesito complessivo: {superati}/{len(risultati)} scenari fixture superati")
    print("RICORDA: test su fixtures — il collaudo reale sul Mac Intel spetta al Product Owner")
    return 0 if superati == len(risultati) else 1


if __name__ == "__main__":
    raise SystemExit(main())
