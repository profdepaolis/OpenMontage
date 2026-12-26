#!/usr/bin/env python3
# =============================================================================
#  KORA Studio 3.7.5.3 — test FIXTURE del validatore FFmpeg/FFprobe (HOTFIX1)
# =============================================================================
#
#  ATTENZIONE: questi test girano su Linux con binari finti e uno stub di
#  `file`. Verificano la LOGICA di selezione/identificazione del validatore
#  (risolvi_binari_3753.sh), non l'ambiente reale del Product Owner.
#  NON sono prove su Mac Intel e NON vanno dichiarate come tali.
#
#  Uso:  python3 collaudo_tests/test_rc52_hotfix1_validatore.py
#  Esito: 0 = tutti i casi superati · 1 = almeno un fallimento
# =============================================================================
import os
import subprocess
import sys
import tempfile
from pathlib import Path

# Il file viaggia in due layout: nel repository (collaudo_tests/ -> tools/collaudo_3753/)
# e nel pacchetto di consegna (collaudo/fixture_tests/ -> collaudo/).
_QUI = Path(__file__).resolve().parent
for _cand in (
    _QUI.parent / "tools" / "collaudo_3753" / "risolvi_binari_3753.sh",  # repository
    _QUI.parent / "risolvi_binari_3753.sh",                                     # pacchetto (collaudo/)
):
    if _cand.is_file():
        FRAG = _cand
        break
else:
    FRAG = _QUI.parent / "tools" / "collaudo_3753" / "risolvi_binari_3753.sh"  # segnalerà il mancante

FILE_STUB = """#!/bin/bash
ultimo=""
for a in "$@"; do ultimo="$a"; done
if [ -f "$ultimo.filestub" ]; then cat "$ultimo.filestub"; else printf 'Mach-O 64-bit executable x86_64\\n'; fi
"""

MACHO = "Mach-O 64-bit executable x86_64"
MACHO_ARM = "Mach-O 64-bit executable arm64"
ELF = "ELF 64-bit LSB pie executable, x86-64, version 1 (SYSV)"

def scrivi_binario(cartella: Path, nome: str, riga_versione: str, filestub: str | None = MACHO) -> Path:
    p = cartella / nome
    p.write_text(
        "#!/bin/bash\n"
        'if [ "$1" = "-version" ]; then\n'
        "  printf '%s\\n' '" + riga_versione + "'\n"
        "  exit 0\n"
        "fi\n"
        "exit 0\n",
        encoding="utf-8",
    )
    p.chmod(0o755)
    if filestub is not None:
        Path(str(p) + ".filestub").write_text(filestub + "\n", encoding="utf-8")
    return p


class Mondo:
    """Fixture per un caso: $base/{home, stub, caso...}"""

    def __init__(self, base: Path):
        self.base = base
        self.home = base / "home"
        self.stub = base / "stub"          # contiene solo lo stub di `file`
        self.home.mkdir(parents=True)
        self.stub.mkdir()
        (self.stub / "file").write_text(FILE_STUB, encoding="utf-8")
        (self.stub / "file").chmod(0o755)

    def dir(self, *parti: str) -> Path:
        d = self.base.joinpath(*parti)
        d.mkdir(parents=True, exist_ok=True)
        return d

    def senza_file_stub(self) -> Path:
        """Directory 'bin' per scenari in cui `file` NON è disponibile."""
        d = self.base / "bin_senza_file"
        d.mkdir(exist_ok=True)
        return d

    def path(self, *extra: Path, con_stub: bool = True) -> str:
        parti = [str(p) for p in extra]
        if con_stub:
            parti.insert(0, str(self.stub))
        parti += ["/usr/bin", "/bin"]
        return ":".join(parti)

    def esegui(self, frammento: str, path: str) -> tuple[int, str]:
        env = dict(os.environ)
        env["PATH"] = path
        env["HOME"] = str(self.home)
        r = subprocess.run(
            ["/bin/bash", "-c", f'. "{FRAG}"\n' + frammento],
            env=env, capture_output=True, text=True, timeout=60,
        )
        return r.returncode, r.stdout + r.stderr


RISULTATI: list[tuple[str, bool, str]] = []


def registra(nome: str, ok: bool, dettaglio: str = "") -> None:
    RISULTATI.append((nome, ok, dettaglio))
    print(f"  {'PASS' if ok else 'FAIL'}  {nome}{' — ' + dettaglio if dettaglio else ''}")


def caso_selezione(w: Mondo, nome: str, cartella: Path, path: str):
    script = (
        f'seleziona_binario {nome} "{cartella}"; rc=$?\n'
        'printf "rc=%s\\norig=%s\\nrisolto=%s\\nversione=%s\\nmotivo=%s\\ntentati=%s\\n" '
        '"$rc" "$SEL_ORIGINE" "$SEL_RISOLTO" "$SEL_VERSIONE" "$R_MOTIVO" "$SEL_TENTATI"\n'
    )
    _, out = w.esegui(script, path)
    campi = {}
    for riga in out.splitlines():
        k, sep, v = riga.partition("=")
        if sep and k in {"rc", "orig", "risolto", "versione", "motivo", "tentati"}:
            campi[k] = v
    return int(campi.get("rc", "-1")), campi, out


def caso_coppia(w: Mondo, ff_rc: int, fp_rc: int, ffv: str, fpv: str) -> int:
    rc, out = w.esegui(
        f'coppia_conforme {ff_rc} {fp_rc} "{ffv}" "{fpv}"; printf "coppia=%s\\n" "$?"\n',
        w.path(),
    )
    return int(out.strip().split("coppia=")[-1])


def caso_base(w: Mondo, versione: str) -> str:
    _, out = w.esegui(f'base_versione "{versione}"\n', w.path())
    return out.strip()


def main() -> int:
    print("KORA 3.7.5.3 — test FIXTURE del validatore FFmpeg/FFprobe (HOTFIX1)")
    print("ESECUZIONE SU LINUX CON FIXTURE — NON sono prove su Mac Intel\n")
    if not FRAG.is_file():
        print(f"FRAGMANTE NON TROVATO: {FRAG}")
        return 1

    # 1 · coppia 8.0.1-tessus x86_64 nella .venv KORA → PASS (anche con 7.1 nel PATH)
    with tempfile.TemporaryDirectory(prefix="kora_h1_") as t:
        w = Mondo(Path(t))
        kora = w.dir("Kora Studio Light")  # percorso con spazi, come l'operativo
        venv = kora / ".venv" / "bin"
        venv.mkdir(parents=True)
        scrivi_binario(venv, "ffmpeg", "ffmpeg version 8.0.1-tessus  https://evermeet.cx/ffmpeg/")
        scrivi_binario(venv, "ffprobe", "ffprobe version 8.0.1-tessus  https://evermeet.cx/ffmpeg/")
        vecchio = w.dir("sette_uno")
        scrivi_binario(vecchio, "ffmpeg", "ffmpeg version 7.1-tessus  https://evermeet.cx/ffmpeg/")
        scrivi_binario(vecchio, "ffprobe", "ffprobe version 7.1-tessus  https://evermeet.cx/ffmpeg/")
        p = w.path(vecchio)
        rc, c, out = caso_selezione(w, "ffmpeg", kora, p)
        ok = rc == 0 and c.get("versione") == "8.0.1-tessus" and ".venv" in c.get("orig", "")
        registra("coppia 8.0.1-tessus x86_64 (venv KORA, 7.1 nel PATH) → PASS", ok, out.strip()[:160])
        rc2, c2, out2 = caso_selezione(w, "ffprobe", kora, p)
        registra("ffprobe dalla stessa venv → PASS", rc2 == 0 and c2.get("versione") == "8.0.1-tessus", out2.strip()[:160])

    # 2 · coppia 7.1-tessus ovunque → FAIL
    with tempfile.TemporaryDirectory(prefix="kora_h1_") as t:
        w = Mondo(Path(t))
        kora = w.dir("Kora Studio Light")
        (kora / ".venv" / "bin").mkdir(parents=True)  # venv senza binari
        d71 = w.dir("solo_71")
        scrivi_binario(d71, "ffmpeg", "ffmpeg version 7.1-tessus  https://evermeet.cx/ffmpeg/")
        rc, c, out = caso_selezione(w, "ffmpeg", kora, w.path(d71))
        registra("solo 7.1-tessus → FAIL", rc == 1, out.strip()[:160])

    # 3 · versioni differenti → FAIL (per-binario: la base non è 8.0.1)
    with tempfile.TemporaryDirectory(prefix="kora_h1_") as t:
        w = Mondo(Path(t))
        kora = w.dir("Kora Studio Light"); (kora / ".venv" / "bin").mkdir(parents=True)
        d = w.dir("misto")
        scrivi_binario(d, "ffmpeg", "ffmpeg version 8.0.1-tessus  https://evermeet.cx/ffmpeg/")
        scrivi_binario(d, "ffprobe", "ffprobe version 8.0.2-tessus  https://evermeet.cx/ffmpeg/")
        rc, c, out = caso_selezione(w, "ffprobe", kora, w.path(d))
        registra("ffprobe 8.0.2 vs ffmpeg 8.0.1 → FAIL (base ≠ 8.0.1)", rc == 1, out.strip()[:160])
        # e a livello di coppia: difesa in profondità
        registra("coppia_conforme(8.0.1-tessus, 8.0.2-tessus) = 2 (FAIL)", caso_coppia(w, 0, 0, "8.0.1-tessus", "8.0.2-tessus") == 2)

    # 3b · stesso base, suffissi diversi → coppia conforme (8.0.1 ↔ 8.0.1-tessus)
    with tempfile.TemporaryDirectory(prefix="kora_h1_") as t:
        w = Mondo(Path(t))
        registra("coppia_conforme(8.0.1-tessus, 8.0.1) = 0", caso_coppia(w, 0, 0, "8.0.1-tessus", "8.0.1") == 0)
        registra("coppia_conforme(0, 1, 8.0.1-tessus, 8.0.1-tessus) = 1 (ffprobe mancante)", caso_coppia(w, 0, 1, "8.0.1-tessus", "8.0.1-tessus") == 1)

    # 4 · binario assente → FAIL
    with tempfile.TemporaryDirectory(prefix="kora_h1_") as t:
        w = Mondo(Path(t))
        vuoto = w.dir("vuoto")
        rc, c, out = caso_selezione(w, "ffmpeg", w.base / "nessuna_kora", w.path(vuoto))
        registra("binario assente → FAIL", rc == 1 and c.get("rc") == "1", out.strip()[:160])

    # 5 · architettura arm64 → FAIL
    with tempfile.TemporaryDirectory(prefix="kora_h1_") as t:
        w = Mondo(Path(t))
        d = w.dir("arm")
        scrivi_binario(d, "ffmpeg", "ffmpeg version 8.0.1-tessus  https://evermeet.cx/ffmpeg/", filestub=MACHO_ARM)
        rc, c, out = caso_selezione(w, "ffmpeg", w.base / "nessuna_kora", w.path(d))
        registra("Mach-O arm64 → FAIL", rc == 1 and "arm64" in out, out.strip()[:200])

    # 5b · binario ELF (non Mach-O) → FAIL
    with tempfile.TemporaryDirectory(prefix="kora_h1_") as t:
        w = Mondo(Path(t))
        d = w.dir("elf")
        scrivi_binario(d, "ffmpeg", "ffmpeg version 8.0.1-tessus  https://evermeet.cx/ffmpeg/", filestub=ELF)
        rc, c, out = caso_selezione(w, "ffmpeg", w.base / "nessuna_kora", w.path(d))
        registra("ELF x86-64 (non Mach-O) → FAIL", rc == 1, out.strip()[:160])

    # 5c · architettura NON verificabile (niente `file`, niente lipo, Linux) → FAIL
    with tempfile.TemporaryDirectory(prefix="kora_h1_") as t:
        w = Mondo(Path(t))
        d = w.dir("nover")
        scrivi_binario(d, "ffmpeg", "ffmpeg version 8.0.1-tessus  https://evermeet.cx/ffmpeg/")
        rc, c, out = caso_selezione(w, "ffmpeg", w.base / "nessuna_kora", w.path(d, con_stub=False))
        registra("architettura non verificabile → FAIL (fail-closed)", rc == 1 and "NON verificabile" in out, out.strip()[:200])

    # 6 · collegamento simbolico valido (anche annidato) → PASS
    with tempfile.TemporaryDirectory(prefix="kora_h1_") as t:
        w = Mondo(Path(t))
        reale_dir = w.dir("reale", "bin")
        reale = scrivi_binario(reale_dir, "ffmpeg-real", "ffmpeg version 8.0.1-tessus  https://evermeet.cx/ffmpeg/")
        link1 = reale_dir / "link1"
        link1.symlink_to("ffmpeg-real")          # relativo, annidato
        kora = w.dir("Kora Studio Light"); vbin = kora / ".venv" / "bin"; vbin.mkdir(parents=True)
        link2 = vbin / "ffmpeg"
        link2.symlink_to(reale_dir / "link1")    # assoluto
        rc, c, out = caso_selezione(w, "ffmpeg", kora, w.path())
        ok = rc == 0 and Path(c.get("risolto", "")) == reale
        registra("collegamento simbolico valido (2 livelli) → PASS", ok, out.strip()[:200])

    # 7 · collegamento simbolico interrotto → FAIL
    with tempfile.TemporaryDirectory(prefix="kora_h1_") as t:
        w = Mondo(Path(t))
        kora = w.dir("Kora Studio Light"); vbin = kora / ".venv" / "bin"; vbin.mkdir(parents=True)
        (vbin / "ffmpeg").symlink_to("/nessun/percorso/inesistente/ffmpeg")
        rc, c, out = caso_selezione(w, "ffmpeg", kora, w.path())
        registra("collegamento interrotto → FAIL", rc == 1 and ("interrott" in out or "inesistente" in out), out.strip()[:200])

    # 8 · percorsi con spazi → PASS se conformi
    with tempfile.TemporaryDirectory(prefix="kora_h1_") as t:
        w = Mondo(Path(t))
        kora = Path(t) / "Kora Studio Light — installazione operativa"  # spazi + trattino lungo
        vbin = kora / ".venv" / "bin"; vbin.mkdir(parents=True)
        scrivi_binario(vbin, "ffmpeg", "ffmpeg version 8.0.1-tessus  https://evermeet.cx/ffmpeg/")
        rc, c, out = caso_selezione(w, "ffmpeg", kora, w.path())
        registra("percorso con spazi → PASS", rc == 0 and c.get("versione") == "8.0.1-tessus", out.strip()[:200])

    # 9 · 7.1 e 8.0.1 entrambi nel PATH: seleziona 8.0.1 (scansione completa del PATH)
    with tempfile.TemporaryDirectory(prefix="kora_h1_") as t:
        w = Mondo(Path(t))
        d71 = w.dir("prima_71")
        d801 = w.dir("poi_801")
        scrivi_binario(d71, "ffmpeg", "ffmpeg version 7.1-tessus  https://evermeet.cx/ffmpeg/")
        giusto = scrivi_binario(d801, "ffmpeg", "ffmpeg version 8.0.1-tessus  https://evermeet.cx/ffmpeg/")
        rc, c, out = caso_selezione(w, "ffmpeg", w.base / "nessuna_kora", w.path(d71, d801))
        ok = rc == 0 and Path(c.get("risolto", "")).resolve() == giusto.resolve()
        registra("PATH con 7.1 prima di 8.0.1 → seleziona 8.0.1", ok, out.strip()[:200])

    # 10 · ~/.local/bin con 7.1, /usr/local/bin-like con 8.0.1 → vince 8.0.1
    with tempfile.TemporaryDirectory(prefix="kora_h1_") as t:
        w = Mondo(Path(t))
        local_bin = w.home / ".local" / "bin"; local_bin.mkdir(parents=True)
        scrivi_binario(local_bin, "ffmpeg", "ffmpeg version 7.1-tessus  https://evermeet.cx/ffmpeg/")
        giusto_dir = w.dir("usr_local_like")
        scrivi_binario(giusto_dir, "ffmpeg", "ffmpeg version 8.0.1-tessus  https://evermeet.cx/ffmpeg/")
        rc, c, out = caso_selezione(w, "ffmpeg", w.base / "nessuna_kora", w.path(giusto_dir))
        ok = rc == 0 and "8.0.1-tessus" == c.get("versione")
        registra("7.1 in ~/.local/bin non prevale su 8.0.1 altrove → PASS 8.0.1", ok, out.strip()[:200])

    # 11 · base_versione unit
    with tempfile.TemporaryDirectory(prefix="kora_h1_") as t:
        w = Mondo(Path(t))
        casi = [("8.0.1-tessus", "8.0.1"), ("7.1-tessus", "7.1"), ("8.0.1", "8.0.1")]
        ok = all(caso_base(w, dentro) == atteso for dentro, atteso in casi)
        registra("base_versione: 8.0.1-tessus→8.0.1 · 7.1-tessus→7.1 · 8.0.1→8.0.1", ok)

    print()
    superati = sum(1 for _, ok, _ in RISULTATI if ok)
    print(f"esito complessivo: {superati}/{len(RISULTATI)} scenari superati")
    print("RICORDA: esecuzione su Linux con fixture — NESSUN test su Mac Intel è stato eseguito qui.")
    return 0 if superati == len(RISULTATI) else 1


if __name__ == "__main__":
    sys.exit(main())
