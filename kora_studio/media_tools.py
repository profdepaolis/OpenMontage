"""FFmpeg / FFprobe / Remotion runtime discovery and media probing utilities."""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from kora_studio.config import REPO_ROOT


def find_ffmpeg() -> Optional[str]:
    """Locate ffmpeg executable reliably across virtualenv, PATH, and imageio-ffmpeg.

    C02: ``KORA_FFMPEG`` (percorso assoluto, esportato dal collaudo o
    dall'installer dopo la selezione verificata) ha la precedenza su tutto.
    """
    candidati_ambiente = os.environ.get("KORA_FFMPEG")
    candidates = [
        candidati_ambiente,
        shutil.which("ffmpeg"),
        str(Path(sys.executable).parent / "ffmpeg"),
        str(REPO_ROOT / ".venv" / "bin" / "ffmpeg"),
        str(REPO_ROOT / ".venv" / "Scripts" / "ffmpeg.exe"),
    ]
    for c in candidates:
        if c and Path(c).is_file():
            return c
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).is_file():
            return exe
    except Exception:
        pass
    return None


def find_ffprobe() -> Optional[str]:
    """Locate ffprobe executable reliably across virtualenv, PATH, and .runtime.

    C02: ``KORA_FFPROBE`` (percorso assoluto verificato) ha la precedenza.
    """
    candidati_ambiente = os.environ.get("KORA_FFPROBE")
    candidates = [
        candidati_ambiente,
        shutil.which("ffprobe"),
        str(Path(sys.executable).parent / "ffprobe"),
        str(REPO_ROOT / ".venv" / "bin" / "ffprobe"),
        str(REPO_ROOT / ".venv" / "Scripts" / "ffprobe.exe"),
        str(
            REPO_ROOT
            / ".runtime"
            / "ffprobe"
            / "node_modules"
            / "ffprobe-static"
            / "bin"
            / "linux"
            / "x64"
            / "ffprobe"
        ),
        str(
            REPO_ROOT
            / ".runtime"
            / "ffprobe"
            / "node_modules"
            / "ffprobe-static"
            / "bin"
            / "darwin"
            / "arm64"
            / "ffprobe"
        ),
        str(
            REPO_ROOT
            / ".runtime"
            / "ffprobe"
            / "node_modules"
            / "ffprobe-static"
            / "bin"
            / "darwin"
            / "x64"
            / "ffprobe"
        ),
        str(
            REPO_ROOT
            / ".runtime"
            / "ffprobe"
            / "node_modules"
            / "ffprobe-static"
            / "bin"
            / "win32"
            / "x64"
            / "ffprobe.exe"
        ),
    ]
    for c in candidates:
        if c and Path(c).is_file():
            return c
    return None


def find_chromium_binary() -> Optional[str]:
    """Detect Chrome/Chromium/Remotion headless-shell across Linux, macOS, and Windows."""
    for name in ("chromium", "chromium-browser", "google-chrome", "chrome", "msedge"):
        found = shutil.which(name)
        if found:
            return found

    os_candidates = [
        # macOS
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
        # Windows
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    for path_str in os_candidates:
        if Path(path_str).is_file():
            return path_str

    # Remotion downloaded headless-shell cache
    remotion_cache_dirs = [
        REPO_ROOT / "remotion-composer" / "node_modules" / ".remotion",
        Path.home() / ".cache" / "remotion",
    ]
    for cache_dir in remotion_cache_dirs:
        if cache_dir.is_dir():
            for exe_name in ("chrome-headless-shell", "chrome-headless-shell.exe", "chrome", "chrome.exe"):
                matches = list(cache_dir.rglob(exe_name))
                if matches and matches[0].is_file():
                    return str(matches[0])
    return None


def check_remotion_runtime() -> dict[str, Any]:
    """Check whether Remotion and headless Chromium are usable on this host."""
    composer_dir = REPO_ROOT / "remotion-composer"
    node_bin = shutil.which("node")
    remotion_bin = composer_dir / "node_modules" / ".bin" / (
        "remotion.cmd" if os.name == "nt" else "remotion"
    )
    if not remotion_bin.is_file():
        alt = composer_dir / "node_modules" / ".bin" / "remotion"
        if alt.is_file():
            remotion_bin = alt
    chrome_bin = find_chromium_binary()
    available = bool(node_bin and remotion_bin.is_file() and chrome_bin)
    reasons = []
    if not node_bin:
        reasons.append("Node.js non trovato")
    if not remotion_bin.is_file():
        reasons.append("Dipendenze remotion-composer non installate (eseguire npm install in remotion-composer)")
    if not chrome_bin:
        reasons.append("Browser Chrome/Chromium headless non trovato (eseguire npx remotion browser ensure)")
    return {
        "available": available,
        "node": node_bin,
        "remotion_bin": str(remotion_bin) if remotion_bin.is_file() else None,
        "chromium": chrome_bin,
        "reasons": reasons,
        "install_command": "cd remotion-composer && npm install && npx remotion browser ensure",
    }


def probe_media(path: Path) -> dict[str, Any]:
    """Inspect video/audio file metadata using ffprobe (or PyAV fallback)."""
    ffprobe = find_ffprobe()
    if ffprobe:
        proc = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if proc.returncode != 0:
            raise ValueError(f"File non decodificabile con ffprobe: {proc.stderr.strip()}")
        data = json.loads(proc.stdout)
        streams = data.get("streams", [])
        fmt = data.get("format", {})
        if not streams:
            raise ValueError("Nessuno stream multimediale trovato nel file")
        return {"streams": streams, "format": fmt}

    # Fallback to PyAV if ffprobe binary is missing
    try:
        import av

        with av.open(str(path)) as container:
            streams_out = []
            for s in container.streams:
                entry: dict[str, Any] = {
                    "codec_type": s.type,
                    "codec_name": s.codec_context.name if s.codec_context else "",
                }
                if s.type == "video":
                    entry["width"] = s.width
                    entry["height"] = s.height
                    entry["r_frame_rate"] = str(s.average_rate or s.guessed_rate or "25/1")
                elif s.type == "audio":
                    entry["sample_rate"] = str(s.sample_rate or 48000)
                    entry["channels"] = s.channels or 2
                streams_out.append(entry)
            dur = float(container.duration / 1_000_000) if container.duration else 0.0
            return {
                "streams": streams_out,
                "format": {"duration": str(dur), "size": str(path.stat().st_size)},
            }
    except Exception:
        pass

    # Fallback to `ffmpeg -i` stderr parsing if neither ffprobe nor PyAV is available
    ffmpeg = find_ffmpeg()
    if ffmpeg:
        import re

        proc = subprocess.run(
            [ffmpeg, "-hide_banner", "-i", str(path)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        info = proc.stderr or ""
        streams_out = []
        dur_sec = 0.0
        dm = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", info)
        if dm:
            dur_sec = int(dm.group(1)) * 3600 + int(dm.group(2)) * 60 + float(dm.group(3))
        vm = re.search(r"Video:\s*([a-zA-Z0-9_]+).*?,\s*(\d{2,5})x(\d{2,5}).*?(?:,\s*([\d.]+)\s*fps)?", info)
        if vm:
            fps_val = vm.group(4) or "25"
            streams_out.append(
                {
                    "codec_type": "video",
                    "codec_name": vm.group(1).lower(),
                    "width": int(vm.group(2)),
                    "height": int(vm.group(3)),
                    "r_frame_rate": f"{fps_val}/1" if "/" not in fps_val else fps_val,
                }
            )
        am = re.search(r"Audio:\s*([a-zA-Z0-9_]+).*?,\s*(\d+)\s*Hz", info)
        if am:
            streams_out.append(
                {
                    "codec_type": "audio",
                    "codec_name": am.group(1).lower(),
                    "sample_rate": am.group(2),
                    "channels": 2,
                }
            )
        if streams_out:
            return {
                "streams": streams_out,
                "format": {"duration": str(dur_sec), "size": str(path.stat().st_size)},
            }
    raise ValueError(f"Impossibile analizzare il file multimediale: {path.name}")


def parse_fps(rate_str: str) -> float:
    if not rate_str or rate_str == "0/0":
        return 0.0
    if "/" in rate_str:
        num, den = rate_str.split("/", 1)
        d = float(den)
        return float(num) / d if d else 0.0
    return float(rate_str)


def _ora_utc() -> str:
    """Marca temporale ISO-8601 in UTC, con i millisecondi."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def run_ffmpeg(args: list[str], timeout: int = 300) -> subprocess.CompletedProcess[str]:
    """Esegue ffmpeg con la stdin isolata (RC5.2, P1) e l'esito tracciato (P3).

    - ``stdin=subprocess.DEVNULL``: il figlio non può vedere la tastiera di chi lo
      lancia (un `q` ereditato tronca il montaggio in modo pulito — il profilo
      del difetto RC5.1);
    - il processo registrato porta sempre ``_kora_*`` (pid, cwd, orari, durata):
      i chiamanti che tengono il log forense (montage, mix) li usano senza
      ri-misurare nulla;
    - in caso di exit ≠ 0 l'eccezione RuntimeError porta ``_kora_proc`` con gli
      stessi attributi, così il log non dipende dal ramo d'eccezione.
    """
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise RuntimeError("FFmpeg non disponibile nel sistema.")
    env = os.environ.copy()
    bin_dir = str(Path(ffmpeg).parent)
    env["PATH"] = f"{bin_dir}{os.pathsep}{env.get('PATH', '')}"
    avviato = _ora_utc()
    inizio = time.perf_counter()
    # Popen esplicita: il pid del figlio serve al log forense; stdin DEVNULL sempre
    child = subprocess.Popen(
        [ffmpeg, *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
        stdin=subprocess.DEVNULL,
    )
    try:
        stdout, stderr = child.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        child.kill()
        try:
            child.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            pass
        terminato = _ora_utc()
        exc._kora_pid = child.pid
        exc._kora_cwd = os.getcwd()
        exc._kora_avviato_utc = avviato
        exc._kora_terminato_utc = terminato
        exc._kora_durata_sec = round(time.perf_counter() - inizio, 3)
        raise
    terminato = _ora_utc()
    proc = subprocess.CompletedProcess(
        args=[ffmpeg, *args],
        returncode=child.returncode,
        stdout=stdout or "",
        stderr=stderr or "",
    )
    proc._kora_pid = child.pid  # type: ignore[attr-defined]
    proc._kora_cwd = os.getcwd()  # type: ignore[attr-defined]
    proc._kora_avviato_utc = avviato  # type: ignore[attr-defined]
    proc._kora_terminato_utc = terminato  # type: ignore[attr-defined]
    proc._kora_durata_sec = round(time.perf_counter() - inizio, 3)  # type: ignore[attr-defined]
    if proc.returncode != 0:
        errore = RuntimeError(f"Errore FFmpeg ({proc.returncode}): {proc.stderr[-1200:]}")
        errore._kora_proc = proc  # type: ignore[attr-defined]
        errore._kora_pid = proc.pid  # type: ignore[attr-defined]
        errore._kora_cwd = proc._kora_cwd  # type: ignore[attr-defined]
        errore._kora_avviato_utc = proc._kora_avviato_utc  # type: ignore[attr-defined]
        errore._kora_terminato_utc = proc._kora_terminato_utc  # type: ignore[attr-defined]
        errore._kora_durata_sec = proc._kora_durata_sec  # type: ignore[attr-defined]
        raise errore
    return proc


# ------------------------------------------------------------------
# RC5.2 (3.7.5.3+rc52-fix-processo) — ciclo di vita dei processi di produzione
# ------------------------------------------------------------------


def _sha256_blocchi(percorso: Path, *, blocco: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with open(percorso, "rb") as handle:
        while True:
            chunk = handle.read(blocco)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def istantanea_file(percorso: Optional[Path]) -> dict[str, Any]:
    """byte, mtime_ns e SHA-256 di un file (una fotografia, non una speranza)."""
    if percorso is None:
        return {"esiste": False, "byte": None, "mtime_ns": None, "sha256": None}
    p = Path(percorso)
    if not p.is_file():
        return {"esiste": False, "byte": None, "mtime_ns": None, "sha256": None}
    stat = p.stat()
    return {
        "esiste": True,
        "byte": stat.st_size,
        "mtime_ns": stat.st_mtime_ns,
        "sha256": _sha256_blocchi(p),
    }


def percorso_tmp(finale: Path) -> Path:
    """Percorso `.tmp/<nome>.<pid>-<ms>.tmp` accanto al finale (stessa dir)."""
    finale = Path(finale)
    tmp_dir = finale.parent / ".tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    return tmp_dir / f"{finale.name}.{os.getpid()}-{int(time.time() * 1000)}.tmp"


def _fsync_dir(percorso: Path) -> None:
    try:
        fd = os.open(str(percorso), os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    except OSError:
        return
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def pubblica_atomico(tmp: Path, finale: Path) -> Path:
    """Rename atomico verificato: il finale compare solo con il file completo."""
    tmp = Path(tmp)
    finale = Path(finale)
    if not tmp.is_file():
        raise FileNotFoundError(f"temporaneo assente prima della pubblicazione: {tmp}")
    os.replace(tmp, finale)
    _fsync_dir(finale.parent)
    return finale


def descrivi_segnale(returncode: Optional[int]) -> str:
    """Mappa un returncode negativo sul nome del segnale (POSIX)."""
    if returncode is None:
        return "TIMEOUT"
    segnali = {
        1: "SIGHUP", 2: "SIGINT", 3: "SIGQUIT", 6: "SIGABRT", 9: "SIGKILL",
        13: "SIGPIPE", 14: "SIGALRM", 15: "SIGTERM", 17: "SIGCHLD", 18: "SIGCONT",
        19: "SIGSTOP", 20: "SIGTSTP",
    }
    if returncode < 0:
        return segnali.get(-returncode, f"SIG{-returncode}")
    return "exit 0" if returncode == 0 else f"exit {returncode}"


_SENSIBILE_NOME = re.compile(r"(KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL)", re.I)
_AMMESSE = ("PATH", "TMPDIR", "TEMP", "TMP", "LANG", "LC_ALL", "LC_CTYPE", "TERM", "TZ", "USER", "LOGNAME")


def env_allowlist(env: Optional[dict[str, str]] = None) -> dict[str, str]:
    """Le sole variabili che un log forense può permettersi di registrare.

    PATH/TMPDIR/LANG e affini, più le ``KORA_*`` **non sensibili**: qualunque nome
    contenente KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL viene escluso, sempre.
    """
    sorgente = env if env is not None else os.environ
    varco: dict[str, str] = {}
    for nome, valore in sorgente.items():
        if nome in _AMMESSE:
            varco[nome] = valore
        elif nome.startswith("KORA_") and not _SENSIBILE_NOME.search(nome):
            varco[nome] = valore
    return varco


class ProduzioneBloccata(RuntimeError):
    """Il progetto è già in produzione altrove (RC5.2, P4)."""


def _pid_esiste(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


_LOCK_PROFONDITA: dict[str, int] = {}


@contextlib.contextmanager
def produzione_lock(
    progetto_dir: Path,
    fase: str,
    *,
    job_id: Optional[str] = None,
    timeout_sec: int = 1800,
):
    """Lock per-progetto sull'intero ciclo produttivo (RC5.2, P4).

    - scrittura ``.tmp`` + hard link atomico su ``<progetto>/.kora_produzione.lock``
      (un rename normale non offre esclusione; il link sì), contenuto completo
      **prima** della visibilità, fsync della directory;
    - il file dichiara pid, hostname, job, fase e orario d'avvio;
    - **rilascio garantito** in ``finally`` su ogni esito (successo, eccezione,
      ``AnomaliaClipFrame``, ``TimeoutExpired``): nessun lock orfano in condizioni
      normali;
    - ri-entrante solo per **nidificazione** nello stesso processo (contatore di
      profondità): un secondo ciclo aperto nello stesso pid è rifiutato;
    - un secondo richiedente è rifiutato con errore che nomina pid/job/fase/età
      del detentore; lo stale esiste solo se il pid **non** esiste (o l'host
      dichiarato è un altro) **e** l'età supera 2×``timeout_sec`` (o del
      `timeout_sec` dichiarato dal detentore, se presente); anche in
      quel caso il lock **non** viene rimosso automaticamente: la rimozione è
      decisione dell'operatore, con percorso e istruzioni nel messaggio.
    """
    progetto = Path(progetto_dir)
    progetto.mkdir(parents=True, exist_ok=True)
    lock_path = progetto / ".kora_produzione.lock"
    chiave = str(lock_path)
    io_corrente = (os.getpid(), socket.gethostname())

    def _leggi_detentore() -> dict[str, Any]:
        try:
            dati = json.loads(lock_path.read_text(encoding="utf-8"))
            return dati if isinstance(dati, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    if _LOCK_PROFONDITA.get(chiave):
        _LOCK_PROFONDITA[chiave] += 1
        try:
            yield lock_path
        finally:
            _LOCK_PROFONDITA[chiave] -= 1
        return

    avviato_utc = _ora_utc()
    contenuto = {
        "pid": io_corrente[0],
        "hostname": io_corrente[1],
        "job_id": job_id,
        "fase": fase,
        "avviato_utc": avviato_utc,
        "timeout_sec": timeout_sec,
    }
    blob = json.dumps(contenuto, ensure_ascii=False).encode("utf-8")
    tmp_lock = progetto / f".kora_produzione.lock.tmp.{io_corrente[0]}-{int(time.time() * 1000)}"

    def _rifiuto_da_detentore():
        detentore = _leggi_detentore()
        pid_det = detentore.get("pid")
        host_det = detentore.get("hostname")
        stesso = (pid_det, host_det) == io_corrente
        eta_sec = None
        avviato_det = detentore.get("avviato_utc")
        if avviato_det:
            try:
                eta_sec = (
                    datetime.now(timezone.utc) - datetime.fromisoformat(avviato_det)
                ).total_seconds()
            except ValueError:
                eta_sec = None
        timeout_det = detentore.get("timeout_sec")
        timeout_eff = timeout_det if isinstance(timeout_det, (int, float)) and timeout_det > 0 else timeout_sec
        pid_assente = isinstance(pid_det, int) and not _pid_esiste(pid_det)
        altro_host = bool(host_det) and host_det != io_corrente[1]
        stale = (pid_assente or altro_host) and (eta_sec is not None and eta_sec > 2 * timeout_eff)
        dettaglio = (
            f"il progetto è in produzione: pid {pid_det} su {host_det}, job {detentore.get('job_id')}, "
            f"fase {detentore.get('fase')}, avviato {avviato_det}"
            + (f" (da {int(eta_sec)} s)" if eta_sec is not None else "")
        )
        if stesso:
            raise ProduzioneBloccata(
                f"{dettaglio}. Il lock dichiara questo stesso processo (pid {pid_det}, host {host_det}): "
                f"un ciclo è già aperto su questo progetto in un task non annidato di questo processo. "
                f"Chiuderlo prima di aprirne un secondo, oppure rimuovere manualmente {lock_path} "
                f"se il ciclo è stato interrotto senza rilascio."
            ) from None
        elif stale:
            raise ProduzioneBloccata(
                f"{dettaglio}. Il lock sembra stale (pid assente o altro host, età > 2×{timeout_eff}s): "
                f"verificare il processo; se la verifica conferma l'assenza, rimuovere manualmente "
                f"{lock_path}. KORA non lo rimuove da solo."
            ) from None
        else:
            raise ProduzioneBloccata(
                f"{dettaglio}. Attendere la fine del lavoro o, se il processo è caduto, "
                f"verificare prima di rimuovere {lock_path}."
            ) from None

    try:
        descrittore = os.open(str(tmp_lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        try:
            os.write(descrittore, blob)
            os.fsync(descrittore)
        finally:
            os.close(descrittore)
        try:
            # hard link: atomico e con semantica O_EXCL (fallisce se il lock esiste già)
            os.link(tmp_lock, lock_path)
        except FileExistsError:
            _rifiuto_da_detentore()
    except FileExistsError:
        # il tmp_lock di un altro processo non dovrebbe mai esistere; difesa in più
        _rifiuto_da_detentore()
    finally:
        try:
            tmp_lock.unlink(missing_ok=True)
        except OSError:
            pass
    _fsync_dir(progetto)
    _LOCK_PROFONDITA[chiave] = _LOCK_PROFONDITA.get(chiave, 0) + 1
    try:
        yield lock_path
    finally:
        _LOCK_PROFONDITA[chiave] = _LOCK_PROFONDITA.get(chiave, 1) - 1
        if _LOCK_PROFONDITA[chiave] <= 0:
            _LOCK_PROFONDITA.pop(chiave, None)
            detentore = _leggi_detentore()
            if (detentore.get("pid"), detentore.get("hostname")) == io_corrente:
                try:
                    lock_path.unlink()
                except OSError:
                    pass
