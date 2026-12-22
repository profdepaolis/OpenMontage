"""FastAPI backend & static SPA server for KORA STUDIO."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from kora_studio.versione import VERSIONE as _VERSIONE
from kora_studio.agents.cinematic_editor import PRESET_DEFINITIONS
from kora_studio.ai_engine.agents import AGENTS
from kora_studio.ai_engine.manager import PROVIDER_ORDER as PROVIDER_IDS
from kora_studio import prefs as motori_prefs
from kora_studio.agents.director import KoraDirector
from kora_studio.agents import typography, typography_studio
from kora_studio.agents.hyperframes_captions import (
    CAPTION_STYLES,
    HYPERFRAMES_OPTIONS_CATALOG,
    recommend_hyperframes_for_theme,
)
from kora_studio.backup.backup_manager import BackupManager
from kora_studio.config import BACKUPS_DIR, DATA_DIR as KORA_DATA_DIR, PROJECTS_DIR, REPO_ROOT

ERROR_LOG_PATH = KORA_DATA_DIR / "logs" / "errors.log"


def _log_error(exc: BaseException, context: str, extra: Optional[dict[str, Any]] = None) -> None:
    """Registra l'errore reale: senza traccia non si può spiegare un 500 all'utente."""
    import traceback
    from datetime import datetime, timezone

    try:
        ERROR_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        detail = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))[-4000:]
        payload = ""
        if extra:
            payload = " | " + " · ".join(f"{k}={v}" for k, v in extra.items() if v not in (None, ""))
        with ERROR_LOG_PATH.open("a", encoding="utf-8") as handle:
            handle.write(f"[{stamp}] {context}: {type(exc).__name__}: {exc}{payload}\n{detail}\n")
    except Exception:
        pass


def _recent_errors(limit: int = 5) -> list[str]:
    try:
        if not ERROR_LOG_PATH.is_file():
            return []
        lines = ERROR_LOG_PATH.read_text(encoding="utf-8", errors="replace").splitlines()
        head = [line for line in lines if line.startswith("[") and "] " in line]
        return head[-limit:]
    except Exception:
        return []
from kora_studio.db.database import Database, utcnow_iso
from kora_studio.db.models import CreativeConcept, CreativeRequestPayload, StoryboardScene
from kora_studio.media_tools import check_remotion_runtime, find_ffmpeg, find_ffprobe
from kora_studio.media.engines import engines_inventory, test_engine

FRONTEND_OUT_DIR = REPO_ROOT / "kora_studio" / "frontend" / "out"
MAX_UPLOAD_BYTES = 150 * 1024 * 1024
ALLOWED_LOCAL_ORIGINS = [
    "http://127.0.0.1:8000",
    "http://localhost:8000",
    "http://127.0.0.1:3000",
    "http://localhost:3000",
]
if os.environ.get("KORA_ALLOWED_ORIGIN"):
    ALLOWED_LOCAL_ORIGINS.append(os.environ["KORA_ALLOWED_ORIGIN"].strip())

LOCAL_CLIENT_HOSTS = ("127.0.0.1", "::1", "localhost", "testclient")
LOCAL_HOST_HEADERS = ("127.0.0.1", "localhost", "::1", "testserver")


def _trusted_extra_hosts() -> set[str]:
    """Host aggiuntivi esplicitamente autorizzati (es. tunnel/preview), opt-in via ambiente."""
    raw = os.environ.get("KORA_TRUSTED_HOSTS", "")
    return {h.strip().lower() for h in raw.split(",") if h.strip()}


def _trusted_host_suffixes() -> tuple[str, ...]:
    """Suffissi di dominio esplicitamente autorizzati (es. .e2b.app per una preview remota)."""
    raw = os.environ.get("KORA_TRUSTED_HOST_SUFFIXES", "")
    return tuple(h.strip().lower() for h in raw.split(",") if h.strip())


def _host_is_trusted(hostname: str, extra: set[str], suffixes: tuple[str, ...]) -> bool:
    host = (hostname or "").strip().lower()
    if not host:
        return False
    if host in LOCAL_HOST_HEADERS or host in extra:
        return True
    return any(host == suf.lstrip(".") or host.endswith(suf) for suf in suffixes)


def _cors_origin_regex() -> Optional[str]:
    """Regex CORS per host/suffissi fidati opt-in (preview remota). None se non configurato."""
    import re

    parts = [re.escape(h) for h in sorted(_trusted_extra_hosts())]
    parts += [rf"[A-Za-z0-9.-]*{re.escape(s)}" for s in _trusted_host_suffixes()]
    if not parts:
        return None
    return r"^https?://(" + "|".join(parts) + r")(:\d+)?$"


def _require_local_trust(request: Request) -> None:
    """Protect sensitive credential/budget/backup/generation endpoints against remote/CSRF access."""
    extra_hosts = _trusted_extra_hosts()
    suffixes = _trusted_host_suffixes()
    # La modalità preview remota (opt-in) accetta proxy fidati: il vincolo passa sul Host header.
    remote_mode = bool(extra_hosts or suffixes)

    client_host = (request.client.host if request.client else "") or ""
    if client_host not in LOCAL_CLIENT_HOSTS and not remote_mode:
        raise HTTPException(
            status_code=403,
            detail="Accesso negato: endpoint sensibile riservato all'host locale 127.0.0.1.",
        )
    host_header = (request.headers.get("host") or "").split(":")[0].strip().lower()
    if host_header and not _host_is_trusted(host_header, extra_hosts, suffixes):
        raise HTTPException(
            status_code=403,
            detail=f"Host header non autorizzato: {host_header}",
        )
    origin = request.headers.get("origin")
    if origin and origin not in ALLOWED_LOCAL_ORIGINS:
        from urllib.parse import urlparse

        origin_host = (urlparse(origin).hostname or "").lower()
        if not _host_is_trusted(origin_host, extra_hosts, suffixes):
            raise HTTPException(
                status_code=403,
                detail=f"Origine non autorizzata: {origin}",
            )


#: quando è partito questo processo: serve a distinguere un riavvio da un ricaricamento
_AVVIO_ISO = datetime.now(timezone.utc).isoformat(timespec="seconds")

def _safe_workspace_file(path: Path) -> Path:
    import kora_studio.config as cfg

    resolved = path.resolve()
    allowed_roots = [cfg.DATA_DIR.resolve(), cfg.REPO_ROOT.resolve()]
    if not any(resolved.is_relative_to(r) for r in allowed_roots):
        raise HTTPException(status_code=403, detail="Percorso file non consentito.")
    if not resolved.is_file():
        raise HTTPException(status_code=404, detail="File non trovato su disco.")
    return resolved


# ---- Request Schemas ------------------------------------------------------


ThemeRequest = CreativeRequestPayload


class CreateProjectRequest(BaseModel):
    title: str
    theme: str
    mode: str = "theme"
    preset: str = "KORA Cinematic Identity"
    production_mode: str = "AUTO"
    voice_id: str = "brando"
    target_duration_sec: float = Field(default=20.0, ge=8.0, le=90.0)
    concept: Optional[dict[str, Any]] = None
    caption_style: Optional[str] = None
    hyperframes: Optional[dict[str, Any]] = None
    creative_request: Optional[dict[str, Any]] = None
    asset_ids: Optional[list[str]] = None
    destination_dir: Optional[str] = None
    auto_start: bool = True


class SceneReviseRequest(BaseModel):
    instruction: str
    regenerate_preview: bool = True


class SceneApproveRequest(BaseModel):
    approved: bool = True


class SceneUpdateRequest(BaseModel):
    """Modifica manuale di una scena già presente nello storyboard."""

    spoken_text: Optional[str] = None
    subtitle_text: Optional[str] = None
    asset_id: Optional[str] = None
    duration_sec: Optional[float] = None
    camera_motion: Optional[str] = None
    transition: Optional[str] = None
    narrative_goal: Optional[str] = None
    # v3.5 — regia, visual e caption per singola scena
    shot_framing: Optional[str] = None
    motion_intensity: Optional[float] = None
    motion_easing: Optional[str] = None
    motion_speed: Optional[float] = None
    composition: Optional[str] = None
    crop_focus: Optional[dict[str, float]] = None
    caption_style: Optional[str] = None
    caption_overrides: Optional[dict[str, Any]] = None
    # v3.7.2 — testi a schermo con il loro stile (stesso motore del render)
    screen_texts: Optional[list[dict[str, Any]]] = None


class PreferenzeMotoriRequest(BaseModel):
    preferito: str = ""
    abilitati: dict[str, bool] = {}


class MediaSelectionRequest(BaseModel):
    """3.6.2 — provenienza dei materiali scelta dall'utente."""

    mode: str = "vault_auto"
    asset_ids: list[str] = []
    priority: Optional[str] = None
    note: Optional[str] = None


class SceneLocksRequest(BaseModel):
    locks: dict[str, bool] = {}


class SceneMoveRequest(BaseModel):
    direction: str = "down"


class SceneReorderRequest(BaseModel):
    order: list[int]


class CaptionApplyRequest(BaseModel):
    preset: str = "kora_editorial"
    overrides: Optional[dict[str, Any]] = None
    scene_number: Optional[int] = None


class CaptionTitleRequest(BaseModel):
    text: str = ""


class TipografiaSalvaRequest(BaseModel):
    globale: Optional[dict[str, Any]] = None
    scene: Optional[dict[str, Any]] = None
    preset_attivo: Optional[str] = None
    motivo: Optional[str] = None
    # 3.7.2 (revisione audit) — modalità del colore: automatica (brand, misurata) o manuale (HEX)
    contrasto: Optional[dict[str, Any]] = None


class TipografiaApplicaRequest(BaseModel):
    modo: str = "scena"
    ruolo: Optional[str] = None
    stile: dict[str, Any] = {}
    scena: Optional[int] = None


class TipografiaAnteprimaRequest(BaseModel):
    scena: Optional[int] = None
    indice: Optional[int] = None
    testo: Optional[dict[str, Any]] = None
    override_scena: Optional[dict[str, Any]] = None
    override_testo: Optional[dict[str, Any]] = None
    secondo: Optional[float] = None


class TipografiaTestiRequest(BaseModel):
    scena: int
    azione: str = "modifica"
    indice: int = 0
    testo: Optional[str] = None
    inizio: Optional[float] = None
    fine: Optional[float] = None
    ruolo: Optional[str] = None


class TipografiaPresetRequest(BaseModel):
    nome: str
    stile: dict[str, Any] = {}


class TipografiaImportaRequest(BaseModel):
    impianto: dict[str, Any]


class ScriptProposeRequest(BaseModel):
    scope: str = "scene"
    scene_numbers: list[int] = []
    instruction: str = ""


class ScriptApplyRequest(BaseModel):
    scope: str = "group"
    proposals: list[dict[str, Any]] = []


class DirectionProposeRequest(BaseModel):
    instruction: str


class DirectionApplyRequest(BaseModel):
    changes: list[dict[str, Any]] = []


class SceneGeneratorRequest(BaseModel):
    mode: str = "A"
    scene_number: int = 1
    prompt: str = ""
    engine: Optional[str] = None
    reference_asset_id: Optional[str] = None
    duration_sec: int = 5
    explicit_authorization: bool = False
    vertical: bool = True


class SceneCreateRequest(BaseModel):
    """Nuova scena inserita dall'utente (materiale obbligatorio)."""

    asset_id: str
    spoken_text: str = ""
    subtitle_text: str = ""
    duration_sec: float = 4.0
    insert_after: Optional[int] = None
    camera_motion: Optional[str] = None
    transition: Optional[str] = None
    narrative_goal: Optional[str] = None
    shot_framing: Optional[str] = None


class SceneTextRequest(BaseModel):
    instruction: str = ""


class VisionReanalyzeRequest(BaseModel):
    force: bool = True
    limit: Optional[int] = None
    production_id: Optional[str] = None


class AIEngineTestRequest(BaseModel):
    provider: str
    model: Optional[str] = None
    prompt: str = "Rispondi solo con: KORA OK"
    multimodal: bool = False
    asset_id: Optional[str] = None


class AIEngineVisionTestRequest(BaseModel):
    provider: str
    model: Optional[str] = None


class ProjectExportRequest(BaseModel):
    destination: str = Field(..., min_length=1)
    folder_name: Optional[str] = None


class ProjectSyncRequest(BaseModel):
    caption_style: Optional[str] = None
    hyperframes: Optional[dict[str, Any]] = None
    voice_id: Optional[str] = None
    preset: Optional[str] = None
    music_id: Optional[str] = None
    include_music: Optional[bool] = None
    music_start_sec: Optional[float] = None
    music_volume: Optional[float] = None
    voice_volume: Optional[float] = None
    auto_sync_scenes_to_voice: bool = False


class ProduceRequest(BaseModel):
    include_subtitles: bool = True
    include_no_subtitles_variant: bool = False
    include_no_music_variant: bool = False
    explicit_paid_authorization: bool = False
    sync: bool = False
    #: l'utente accetta di procedere nonostante gli avvisi di preflight
    force: bool = False


class RevisionRequest(BaseModel):
    instruction: str
    explicit_paid_authorization: bool = False
    sync: bool = False


class BrandUpdateRequest(BaseModel):
    profile: dict[str, Any]
    note: str = "Aggiornamento profilo KORA"


class ProviderKeyRequest(BaseModel):
    api_key: str


class EngineConnectRequest(BaseModel):
    """Collegamento assistito di un motore creativo (oggi: Google AI Studio)."""

    api_key: str = ""
    model: str = ""


class VoiceIdMappingRequest(BaseModel):
    elevenlabs_voice_id: str


class BudgetUpdateRequest(BaseModel):
    paid_budget_eur: Optional[float] = None
    monthly_cap_eur: Optional[float] = None


class ModelConfigRequest(BaseModel):
    roles: Optional[dict[str, str]] = None
    timeouts: Optional[dict[str, float]] = None
    policy: Optional[str] = None
    mode: Optional[str] = None


class ModelTestRequest(BaseModel):
    model: str
    kind: str = "quick"
    timeout: Optional[float] = None


class BenchmarkRequest(BaseModel):
    kind: str = "quick"
    models: Optional[list[str]] = None


class RestoreRequest(BaseModel):
    backup_path: Optional[str] = None
    confirm: bool = False


class DetailCropRequest(BaseModel):
    x_norm: float = 0.5
    y_norm: float = 0.5
    zoom: float = 1.8
    detail_label: str = "dettaglio reale"


class StoryboardUpdateRequest(BaseModel):
    scenes: list[dict[str, Any]]


class VeoVideoRequest(BaseModel):
    mode: str = "image_to_video"  # image_to_video | text_to_video
    prompt: str = ""
    duration_sec: int = 5
    asset_id: Optional[str] = None
    camera_motion: str = "movimento lento e naturale"
    explicit_authorization: bool = False


class AIVideoRequest(BaseModel):
    engine: str = "google_veo_api"  # google_veo_api | fal_ai | qwen_wan_api | huggingface_api
    model: Optional[str] = None
    mode: str = "image_to_video"
    prompt: str = ""
    duration_sec: int = 5
    asset_id: Optional[str] = None
    camera_motion: str = "movimento lento e naturale"
    explicit_authorization: bool = False


_DIRECTOR_CACHE: dict[str, "KoraDirector"] = {}


def _director_for(db: "Database", key: str) -> "KoraDirector":
    """Un solo direttore per database nello stesso processo.

    Evita due orchestrazioni concorrenti sullo stesso stato (job, cache, anteprime)
    quando l'app viene ricreata — per esempio nei test o dopo un riavvio del server.
    """
    from kora_studio.agents.director import DIRECTOR_REGISTRY

    cached = _DIRECTOR_CACHE.get(key) or DIRECTOR_REGISTRY.get(key)
    if cached is not None:
        _DIRECTOR_CACHE[key] = cached
        return cached
    created = KoraDirector(db=db)
    _DIRECTOR_CACHE[key] = created
    return created


MATERIALI_ESTENSIONI = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".mp4", ".mov", ".m4v", ".wav", ".mp3", ".aac", ".svg")


def _scene_per_materiale(normalizzato: dict[str, Any]) -> list[tuple[str, list[int]]]:
    """Nomi richiesti in ordine, con le scene che li usano (riuso incluso)."""
    ordine: list[str] = []
    scene: dict[str, list[int]] = {}
    for voce in normalizzato["scene"]:
        nome = str(voce.get("materiale") or "").strip()
        if not nome:
            continue
        if nome not in scene:
            scene[nome] = []
            ordine.append(nome)
        scene[nome].append(int(voce["numero"]))
    for extra in (normalizzato["progetto"].get("intro") or {}, normalizzato["progetto"].get("outro") or {}):
        nome = str(extra.get("materiale") or "").strip()
        if nome and nome not in scene:
            scene[nome] = []
            ordine.append(nome)
    return [(nome, scene[nome]) for nome in ordine]


def _cartelle_materiali(req: dict[str, Any], normalizzato: dict[str, Any]) -> tuple[list[Path], list[str]]:
    """Ordine di ricerca dei materiali, quello documentato nel protocollo.

    1 percorso dichiarato nel JSON · 2 sottocartella `materiali` accanto al file ·
    3 cartella del file · 4 cartella di lavoro delle impostazioni · 5 cartella scelta
    a mano. Il Media Vault è il sesto tentativo, dentro il risolutore.
    """
    from kora_studio import materiali_import as mi
    from kora_studio import prefs

    avvisi: list[str] = []
    blocco = normalizzato.get("materiali") or {}
    percorso_json = str(req.get("percorso_json") or "").strip()
    base: Optional[Path] = None
    if percorso_json:
        try:
            base = mi.espandi_percorso(percorso_json).parent
        except ValueError:
            avvisi.append(f"percorso_json: «{percorso_json}» non è un percorso valido.")
    dichiarata = str(blocco.get("cartella") or "").strip()
    automatica = bool(blocco.get("ricerca_automatica", True))

    candidate: list[Path] = []

    def aggiungi(percorso: Path, etichetta: str, obbligatoria: bool = False) -> None:
        if percorso in candidate:
            return
        if mi.cartella_esistente(percorso):
            candidate.append(percorso)
        elif obbligatoria:
            # un percorso digitato a mano è un'istruzione, non un'ipotesi: si dice subito
            raise HTTPException(
                status_code=400,
                detail=f"cartella_materiali: la cartella non esiste o non è accessibile ({percorso}).",
            )
        else:
            avvisi.append(f"{etichetta}: cartella non accessibile ({percorso}).")

    if dichiarata:
        try:
            aggiungi(mi.espandi_percorso(dichiarata, base), "materiali.cartella")
        except ValueError:
            avvisi.append("materiali.cartella: percorso vuoto o non valido.")
    if base is not None and automatica:
        aggiungi(base / "materiali", "cartella «materiali» accanto al file")
        aggiungi(base, "cartella del file JSON")
    lavoro = prefs.cartella_lavoro()
    if lavoro and automatica:
        try:
            aggiungi(mi.espandi_percorso(lavoro), "cartella di lavoro")
        except ValueError:
            avvisi.append("impostazioni: cartella di lavoro non valida.")
    manuale = str(req.get("cartella_materiali") or "").strip()
    if manuale:
        try:
            percorso_manuale = mi.espandi_percorso(manuale, base)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="cartella_materiali: indica una cartella esistente (es. ~/Desktop/vela).",
            ) from None
        aggiungi(percorso_manuale, "cartella scelta a mano", obbligatoria=True)
    return candidate, avvisi


def _cerca_materiali(
    normalizzato: dict[str, Any],
    cartelle: list[Path],
    avvisi: list[str],
    vault: Any,
) -> dict[str, Any]:
    """Esegue la ricerca e prepara il report (nessuna scrittura su disco o DB)."""
    from kora_studio import materiali_import as mi

    richiesti = _scene_per_materiale(normalizzato)
    ricorsiva = bool((normalizzato.get("materiali") or {}).get("ricerca_ricorsiva", True))
    try:
        assets = vault.list_assets()
    except Exception:
        assets = []
    esito = mi.risolvi_materiali(richiesti, cartelle, ricorsiva=ricorsiva, vault_assets=assets)
    materiali = esito["materiali"]
    usata = next((Path(m.origine) for m in materiali if m.stato == "trovato" and m.percorso), None)
    riepilogo = mi.report(
        materiali=materiali,
        scene_totali=len(normalizzato["scene"]),
        durata_secondi=float(normalizzato["progetto"]["durata_secondi"]),
        cartelle=cartelle,
        cartella_usata=usata,
        duplicati=esito["duplicati"],
        avvisi=avvisi,
    )
    if not cartelle:
        riepilogo["avvisi"].append(
            "Nessuna cartella consultata: aggiungi un blocco «materiali» al file o scegli la cartella. "
            "Per ora si guarda solo nel Media Vault."
        )
    for ambiguo in riepilogo["ambigui"]:
        riepilogo["avvisi"].append(
            f"{ambiguo['nome']}: più file ugualmente plausibili, nessuna associazione fatta "
            f"({len(ambiguo['candidati'])} candidati)."
        )
    if riepilogo["mancanti"]:
        riepilogo["avvisi"].append(
            "Materiali non trovati: " + ", ".join(riepilogo["mancanti"]) + "."
        )
    return {"materiali": materiali, "report": riepilogo}


def create_app(db_path: Optional[Path] = None, auto_seed: bool = True) -> FastAPI:
    db = Database(db_path=db_path)
    import kora_studio.config as _cfg

    cache_key = str(Path(db_path or _cfg.DB_PATH).expanduser().resolve())
    director = _director_for(db, cache_key)
    backup_mgr = BackupManager(db=db)
    if auto_seed:
        # un asset non leggibile non deve impedire l'avvio dell'app
        try:
            director.vault.seed_kora_authentic_assets()
        except Exception as exc:  # pragma: no cover - dipende dai media locali
            _log_error(exc, "seed_kora_authentic_assets")
            print(f"[KORA] Avviso: import iniziale del Media Vault incompleto ({exc})")
        try:
            director.brand_brain.refresh_palette_from_vault()
        except Exception as exc:  # pragma: no cover
            _log_error(exc, "refresh_palette_from_vault")

    app = FastAPI(title="KORA STUDIO", version=_VERSIONE)

    def _v35(fn: Any) -> Any:
        """Errori v3.5 tradotti in risposte parlanti: 404 scena, 400 richiesta, 409 blocco."""
        try:
            result = fn()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc).strip("'\"")) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if isinstance(result, dict) and result.get("blocked"):
            return result
        return result

    app.state.director = director
    app.state.backup_mgr = backup_mgr

    @app.exception_handler(Exception)
    async def _unhandled_error(request: Request, exc: Exception):  # pragma: no cover - difensivo
        """Mai un 500 muto: l'utente vede la causa, il log la conserva."""
        from fastapi.responses import JSONResponse

        _log_error(exc, f"{request.method} {request.url.path}")
        return JSONResponse(
            status_code=500,
            content={
                "detail": f"{type(exc).__name__}: {str(exc)[:900] or 'errore interno'}",
                "path": request.url.path,
                "hint": "Dettagli completi in ~/.kora/logs/errors.log",
            },
        )
    # 2.8.1 — scoperta motori in background: nessuna scansione completa per richiesta
    try:
        director.ai_engine.start_snapshot_refresher()
    except Exception:
        pass

    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_LOCAL_ORIGINS,
        allow_origin_regex=_cors_origin_regex(),
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-Kora-Local-Token"],
    )

    # ---- Health & Diagnostics --------------------------------------------

    @app.get("/health")
    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "ok": True,
            "app": "KORA STUDIO",
            "brand": "KORA Beach Club — Policoro",
            "payoff": "The Art of Being",
            "ffmpeg": find_ffmpeg(),
            "ffprobe": find_ffprobe(),
            "remotion": check_remotion_runtime(),
            "db_schema_version": db.get_schema_version(),
            "presets": list(PRESET_DEFINITIONS.values()),
            "caption_styles": list(CAPTION_STYLES.values()),
            "hyperframes_options": HYPERFRAMES_OPTIONS_CATALOG,
            "preferences": db.get_all_preferences(),
            # 3.7.5.3 (A.5) — l'interprete del backend diventa verificabile: senza
            # questi campi non si distingue un `.venv` da un Python di sistema, e ogni
            # diagnosi «il modulo manca» resta senza prova. Campi additivi.
            "python": _diagnostica_interprete(),
        }

    def _diagnostica_interprete() -> dict[str, Any]:
        """Chi sta eseguendo il backend: percorso, prefisso, versione, venv."""
        import os
        import platform
        import sys

        venv_attivo = bool(sys.prefix != getattr(sys, "base_prefix", sys.prefix))
        return {
            "executable": sys.executable,
            "prefix": sys.prefix,
            "base_prefix": getattr(sys, "base_prefix", None),
            "version": sys.version.split()[0],
            "version_completa": sys.version,
            "venv_attivo": venv_attivo,
            "cwd": os.getcwd(),
            "piattaforma": platform.platform(),
            "macchina": platform.machine(),
            "moduli": _moduli_critici(),
        }

    def _moduli_critici() -> dict[str, Any]:
        import importlib.util

        esito: dict[str, Any] = {}
        for nome in ("fastapi", "uvicorn", "PIL", "numpy", "requests", "pytest"):
            esito[nome] = importlib.util.find_spec(nome) is not None
        return esito

    # ---- Brand Brain -----------------------------------------------------

    @app.get("/api/brand")
    def get_brand() -> dict[str, Any]:
        return director.brand_brain.get_current()

    @app.put("/api/brand")
    def update_brand(req: BrandUpdateRequest) -> dict[str, Any]:
        return director.brand_brain.save_version(req.profile, updated_by="utente", note=req.note)

    @app.get("/api/brand/history")
    def brand_history() -> list[dict[str, Any]]:
        return director.brand_brain.get_history()

    @app.post("/api/brand/refresh-palette")
    def refresh_palette() -> dict[str, Any]:
        return director.brand_brain.refresh_palette_from_vault()

    @app.post("/api/brand/rollback/{version}")
    def rollback_brand(version: int) -> dict[str, Any]:
        return director.brand_brain.rollback(version)

    # ---- Media Vault & Sound Library -------------------------------------

    @app.get("/api/vault")
    def list_vault(
        media_type: Optional[str] = None, category: Optional[str] = None
    ) -> list[dict[str, Any]]:
        return director.vault.list_assets(media_type=media_type, category=category)

    @app.get("/api/vault/search")
    def search_vault(q: str = Query(""), media_type: Optional[str] = None) -> list[dict[str, Any]]:
        return director.vault.semantic_search(q, media_type=media_type, limit=20)

    @app.post("/api/vault/upload")
    async def upload_media(
        files: list[UploadFile] = File(...),
        category: Optional[str] = Form(default=None),
        usage_rights: str = Form(default="autorizzato_kora"),
    ) -> dict[str, Any]:
        ingested: list[dict[str, Any]] = []
        errors: list[dict[str, str]] = []
        with tempfile.TemporaryDirectory(prefix="kora_upload_") as tmp:
            for f in files:
                fname = Path(f.filename or "upload.bin").name
                dest = Path(tmp) / fname
                try:
                    content = await f.read()
                    if len(content) > MAX_UPLOAD_BYTES:
                        raise ValueError(f"File troppo grande (> {MAX_UPLOAD_BYTES // (1024 * 1024)} MB)")
                    dest.write_bytes(content)
                    item = director.vault.ingest_file(
                        dest,
                        origin="upload_utente",
                        usage_rights=usage_rights,
                        category=category,
                        original_filename=fname,
                    )
                    ingested.append(item)
                except Exception as exc:
                    errors.append({"filename": fname, "error": str(exc)})

        suggested_concepts: list[dict[str, Any]] = []
        if ingested:
            ids = [a["id"] for a in ingested if a["media_type"] in ("image", "video")]
            concepts = director.creative.ideate_from_theme(
                "Momenti autentici dai nuovi materiali KORA",
                preferred_asset_ids=ids,
            )
            suggested_concepts = [c.model_dump() for c in concepts]
        return {"uploaded": ingested, "errors": errors, "suggested_concepts": suggested_concepts}

    # ------------------------------------------------- 3.6.2 inventario motori
    @app.get("/api/versione")
    def versione_app() -> dict[str, Any]:
        """Versione e **impronte dei moduli davvero caricati** in questo processo.

        3.7.3 — serve a rispondere alla domanda che conta dopo un aggiornamento:
        «il processo che sta girando usa il codice nuovo o quello vecchio?».
        Le impronte sono calcolate sui file importati (`__file__`), quindi non
        possono mentire su ciò che è in memoria.
        """
        import hashlib as _hashlib
        import importlib as _importlib
        import sys as _sys

        moduli: dict[str, str] = {}
        for nome in (
            "kora_studio.agents.text_overlay",
            "kora_studio.agents.typography",
            "kora_studio.agents.typography_studio",
            "kora_studio.agents.cinematic_editor",
            "kora_studio.agents.production_json",
            "kora_studio.agents.render_state",
            "kora_studio.agents.sonic_signature",
            "kora_studio.agents.director",
            # 3.7.4 — i moduli dei pannelli nuovi: se il processo usa quelli vecchi
            # il Mixer e il Voice Director sembrano «vuoti» pur essendo sul disco
            "kora_studio.agents.mixer",
            "kora_studio.agents.voce_diretta",
            "kora_studio.agents.text_contrast",
            # 3.7.4.1 — la risoluzione dei font: è il modulo che spiega perché sul
            # Mac i testi uscivano di 8 px, e va verificato **nel processo**.
            "kora_studio.agents.fonts",
            # 3.7.4.3 — il punto unico delle preferenze e il pannello delle
            # revisioni: se il processo ne usa una copia vecchia, il collaudo sul
            # Mac deve poterlo vedere da `/api/versione`
            "kora_studio.agents.preferenze",
            "kora_studio.agents.export_manager",
        ):
            # 3.7.4 — i moduli caricati a richiesta (mixer, voce_diretta) non
            # sarebbero ancora in `sys.modules` alla prima domanda: si importano
            # qui, così la risposta non dipende dall'ordine delle chiamate.
            modulo = _sys.modules.get(nome)
            if modulo is None:
                try:
                    modulo = _importlib.import_module(nome)
                except Exception:
                    modulo = None
            percorso = getattr(modulo, "__file__", None) if modulo else None
            if not percorso:
                continue
            try:
                moduli[nome] = _hashlib.sha256(Path(percorso).read_bytes()).hexdigest()
            except OSError:
                continue
        return {
            "ok": True,
            "versione": app.version,
            "etichetta": f"Arena {app.version}",
            "canale": "Arena",
            "pid": os.getpid(),
            "avviato_il": _AVVIO_ISO,
            "moduli": moduli,
        }

    @app.get("/api/media/engines")
    def media_engines(refresh: bool = False) -> dict[str, Any]:
        """Inventario REALE dei motori audiovisivi installati su questa macchina."""
        return engines_inventory(director.providers, refresh=bool(refresh))

    @app.post("/api/media/engines/{engine_id}/test", dependencies=[Depends(_require_local_trust)])
    def media_engine_test(engine_id: str) -> dict[str, Any]:
        """Test operativo esplicito: nessuna installazione, nessuna spesa."""
        return test_engine(engine_id, director.providers)

    @app.get("/api/media/voices")
    def media_voices() -> dict[str, Any]:
        """Voci dichiarate dal Voice Studio + motori TTS realmente disponibili.

        Brando e Tiziana restano «operativi» solo se esiste una registrazione nel
        Vault o una voce ElevenLabs autorizzata: nessuna voce sintetica sostitutiva
        viene spacciata per loro.
        """
        try:
            voices = director.voice_director.list_voices()
        except Exception as exc:
            return {"ok": False, "detail": f"{exc.__class__.__name__}: {exc}", "voices": []}
        inventory = engines_inventory(director.providers)
        tts = [
            {
                "id": e["id"],
                "label": e["label"],
                "installed": e["installed"],
                "configured": e.get("configured", False),
                "available": e["available"],
                "detail": e.get("test_detail") or "",
                "requirements": e.get("requirements", ""),
            }
            for e in inventory["engines"]
            if e["kind"] == "tts"
        ]
        return {
            "ok": True,
            "voices": voices,
            "tts_engines": tts,
            "import_voiceover": True,
            "no_voiceover": True,
        }

    @app.delete("/api/vault/{asset_id}", dependencies=[Depends(_require_local_trust)])
    def delete_vault_asset(asset_id: str) -> dict[str, Any]:
        try:
            esito = director.vault.delete_asset(asset_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc
        return {"ok": True, **esito}

    # ---- Preferenze dei motori (3.6.13) ---------------------------------
    @app.get("/api/impostazioni/motori-voce")
    def leggi_motori_voce() -> dict[str, Any]:
        from kora_studio.agents import cartesia_tts, kokoro_engine

        from kora_studio.config import VOICES_PIPER_DIR

        riepilogo = motori_prefs.riepilogo()
        disponibilita: dict[str, dict[str, Any]] = {}

        def _chiave(provider_id: str) -> str:
            try:
                return director.providers.get_decrypted_key(provider_id) or ""
            except Exception:
                return ""

        try:
            pronto_k, motivo_k = kokoro_engine.disponibile(KORA_DATA_DIR)
        except Exception as exc:  # pragma: no cover - difensivo
            pronto_k, motivo_k = False, str(exc)
        disponibilita["kokoro"] = {"pronto": bool(pronto_k), "motivo": motivo_k}

        chiave_ca = _chiave("cartesia_api") or os.environ.get("CARTESIA_API_KEY", "")
        pronto_ca, motivo_ca = cartesia_tts.disponibile(chiave_ca)
        disponibilita["cartesia"] = {"pronto": bool(pronto_ca), "motivo": motivo_ca}

        for nome, provider in (("elevenlabs", "elevenlabs_api"), ("openai", "openai_api")):
            ha_chiave = bool(_chiave(provider))
            disponibilita[nome] = {
                "pronto": ha_chiave,
                "motivo": "" if ha_chiave else "chiave API non configurata",
            }

        try:
            voci_piper = sorted(VOICES_PIPER_DIR.glob("*.onnx")) if VOICES_PIPER_DIR.is_dir() else []
        except Exception:
            voci_piper = []
        disponibilita["piper"] = {
            "pronto": bool(voci_piper),
            "motivo": "" if voci_piper else "nessuna voce .onnx in kora_data/voices/piper",
        }
        try:
            import edge_tts  # noqa: F401

            disponibilita["edge"] = {"pronto": True, "motivo": "richiede rete"}
        except Exception:
            disponibilita["edge"] = {"pronto": False, "motivo": "pacchetto edge-tts non installato"}
        return {"ok": True, **riepilogo, "disponibilita": disponibilita}

    @app.put("/api/impostazioni/motori-voce", dependencies=[Depends(_require_local_trust)])
    def salva_motori_voce(req: PreferenzeMotoriRequest) -> dict[str, Any]:
        try:
            motori_prefs.scrivi({"voce": {"preferito": req.preferito, "abilitati": req.abilitati}})
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"ok": True, **motori_prefs.riepilogo()}

    # ------------------------------------------------- 3.6.19 import da ChatGPT
    @app.get("/api/reel/spec")
    def specifica_reel() -> dict[str, Any]:
        """Limiti e vocabolario del file `kora-reel/1` (il contratto da dare a ChatGPT)."""
        from kora_studio import reel_spec

        return reel_spec.limiti()

    @app.post("/api/reel/materiali/verifica", dependencies=[Depends(_require_local_trust)])
    def verifica_materiali_reel(req: dict[str, Any]) -> dict[str, Any]:
        """3.6.22 — cosa manca prima di importare: nessun progetto creato, nessun file copiato."""
        from kora_studio import reel_spec

        dati = req.get("reel") if isinstance(req.get("reel"), dict) else req
        try:
            normalizzato = reel_spec.normalizza(dati)
        except reel_spec.ReelSpecError as exc:
            raise HTTPException(
                status_code=400,
                detail={"messaggio": "File non importabile", "problemi": exc.problemi},
            ) from exc
        cartelle, avvisi = _cartelle_materiali(req, normalizzato)
        esito = _cerca_materiali(normalizzato, cartelle, avvisi, director.vault)
        return {
            "ok": True,
            "titolo": normalizzato["progetto"]["titolo"],
            "protocollo": normalizzato["progetto"]["formato_origine"],
            "report": esito["report"],
            "materiali": [m.come_dict() for m in esito["materiali"]],
        }

    @app.post("/api/reel/importa", dependencies=[Depends(_require_local_trust)])
    def importa_reel(req: dict[str, Any]) -> dict[str, Any]:
        """Crea un progetto Reel da un file scritto fuori (ChatGPT) più i materiali.

        O si importa tutto, o non si crea nulla: il file viene validato per intero
        prima di toccare il database. I materiali si cercano nell'ordine del
        protocollo (blocco `materiali`, cartelle vicine al JSON, impostazioni,
        Vault, cartella scelta a mano) e si associano solo se il nome è univoco.
        """
        from kora_studio import materiali_import as mi
        from kora_studio import prefs as preferenze
        from kora_studio import reel_spec

        dati = req.get("reel") if isinstance(req.get("reel"), dict) else req
        try:
            normalizzato = reel_spec.normalizza(dati)
        except reel_spec.ReelSpecError as exc:
            raise HTTPException(
                status_code=400,
                detail={"messaggio": "File non importabile", "problemi": exc.problemi},
            ) from exc

        cartelle, avvisi = _cartelle_materiali(req, normalizzato)
        esito = _cerca_materiali(normalizzato, cartelle, avvisi, director.vault)
        materiali = esito["materiali"]
        riepilogo = esito["report"]

        # copia nel Vault solo ciò che è stato trovato su disco e non è già dentro
        for voce in materiali:
            if voce.stato != "trovato" or voce.asset_id or not voce.percorso:
                continue
            try:
                asset = director.vault.ingest_file(
                    voce.percorso, origin="reel_import", tags=["reel_import"]
                )
                voce.asset_id = str(asset["id"])
            except Exception as exc:  # file illeggibile, formato non supportato
                voce.stato = "mancante"
                riepilogo["avvisi"].append(f"{voce.nome}: non importato ({exc})")

        riepilogo["individuati"] = sum(1 for m in materiali if m.stato == "trovato")
        riepilogo["mancanti"] = [m.nome for m in materiali if m.stato == "mancante"]
        riepilogo["ambigui"] = [
            {"nome": m.nome, "candidati": m.candidati} for m in materiali if m.stato == "ambiguo"
        ]
        riepilogo["materiali"] = [m.come_dict() for m in materiali]
        riepilogo["scene_associabili"] = len(
            {n for m in materiali if m.stato == "trovato" and m.asset_id for n in m.scene}
        )
        associati = {f"{m.nome}": m.asset_id for m in materiali if m.asset_id}
        if riepilogo["mancanti"]:
            riepilogo["avvisi"].append(
                "Materiali non trovati: "
                + ", ".join(riepilogo["mancanti"])
                + ". Le scene restano da abbinare a mano (Ricollega materiali)."
            )

        per_scena: dict[int, str] = {}
        for voce in materiali:
            if voce.stato == "trovato" and voce.asset_id:
                for numero in voce.scene:
                    per_scena[numero] = voce.asset_id

        associazione_automatica = bool(
            (normalizzato.get("materiali") or {}).get("associazione_automatica", True)
        )
        scene = reel_spec.costruisci_scene(normalizzato)
        if associazione_automatica:
            for scena in scene:
                asset_id = per_scena.get(scena.scene_number)
                if asset_id:
                    scena.selected_asset_id = asset_id
        else:
            riepilogo["avvisi"].append(
                "associazione_automatica spenta: materiali importati, scene da abbinare a mano."
            )

        # 3.7.5.1 — la tipografia importata si dichiara nel rapporto: quanti testi,
        # quanti con stile esplicito, quali campi sono stati conservati, quali
        # conflitti sono stati risolti e che le transizioni non vengono applicate.
        from kora_studio.agents import testi as _testi

        voci_testo = [
            elemento
            for scena in scene
            for elemento in (_testi.elementi_di(scena, deriva=False) or [])
        ]
        con_stile = [e for e in voci_testo if e.get("stile")]
        riepilogo["tipografia"] = {
            "testi": len(voci_testo),
            "con_stile_esplicito": len(con_stile),
            "senza_stile": len(voci_testo) - len(con_stile),
            "campi_conservati": sorted({k for e in con_stile for k in (e.get("stile") or {})}),
            "conflitti_risolti": {
                str(e.get("id")): (e.get("origine") or {}).get("conflitti")
                for e in voci_testo
                if (e.get("origine") or {}).get("conflitti")
            },
            "precedenza": (reel_spec.limiti().get("testi_schermo") or {}).get("precedenza"),
        }
        riepilogo["transizioni"] = {
            "dichiarate": [
                {"scena": s.scene_number, "transizione": s.transition} for s in scene
            ],
            "applicate_dal_montaggio": [],
            "nota": "registrate nel progetto: in questa versione il montaggio non applica "
                    "transizioni fra le scene",
        }

        progetto = normalizzato["progetto"]
        scene_materiali: dict[str, str] = {}
        for nome, numeri in _scene_per_materiale(normalizzato):
            for numero in numeri:
                scene_materiali[str(numero)] = nome
        prefs_extra: dict[str, Any] = {
            "origine": "chatgpt_reel_spec",
            # 3.6.21 / kora-reel/2 — la voce è facoltativa e dichiarata, non presunta.
            "senza_voce": not bool(progetto.get("voiceover_abilitato")),
            "voiceover_abilitato": bool(progetto.get("voiceover_abilitato")),
            "modalita_creativa": progetto.get("modalita_creativa"),
            "formato_video": progetto.get("formato_video"),
            "protocollo": progetto.get("formato_origine"),
            "intro": progetto.get("intro"),
            "outro": progetto.get("outro"),
            "senza_audio": bool(progetto.get("senza_audio")),
            "limiti_render": normalizzato.get("limiti_render") or [],
            # 3.6.22 — come sono stati trovati i materiali, per poterli ricollegare
            "materiali": normalizzato.get("materiali") or {},
            "materiali_scene": scene_materiali,
            "materiali_report": {
                "cartella_usata": riepilogo.get("cartella_usata", ""),
                "cartelle_consultate": riepilogo.get("cartelle_consultate", []),
                "individuati": riepilogo["individuati"],
                "mancanti": riepilogo["mancanti"],
                "ambigui": riepilogo["ambigui"],
            },
            "reel_spec": {
                "obiettivo": progetto["obiettivo"],
                "pubblico": progetto["pubblico"],
                "call_to_action": progetto["call_to_action"],
                "musica": normalizzato["musica"],
                "ambienti": normalizzato.get("ambienti") or {},
                # 3.7.1 — identità sonora e voce dichiarate restano nel progetto
                "firma_vocale": normalizzato.get("firma_vocale") or {},
                "voce": progetto.get("voce"),
                "durata_secondi": progetto.get("durata_secondi"),
                "testi_contrasto": (normalizzato.get("testi_contrasto") or {}),
            },
        }
        # 3.7.5 — i valori del JSON passano **ora** nello stato persistente: dopo
        # l'importazione nessun percorso rilegge il reel_spec per decidere.
        from kora_studio.agents import piano_composizione as _piano

        prefs_extra = _piano.materializza_stato_iniziale(prefs_extra, normalizzato)
        creato = director.create_project(
            title=progetto["titolo"],
            theme=progetto["tema"],
            mode="theme",
            preset=progetto["preset"],
            production_mode=progetto["produzione"],
            voice_id=progetto["voce"],
            target_duration_sec=progetto["durata_secondi"],
            concept=None,
            preferences=prefs_extra,
            prebuilt_scenes=scene,
        )
        director.set_caption_source(creato["id"], "editorial")
        if riepilogo.get("cartella_usata"):
            try:
                preferenze.imposta_importazione(ultima_cartella=str(riepilogo["cartella_usata"]))
            except ValueError:
                pass
        return {
            "ok": True,
            "progetto": creato["id"],
            "titolo": creato["title"],
            "scene": len(scene),
            "durata_secondi": progetto["durata_secondi"],
            "media_importati": len(associati),
            "media_mancanti": riepilogo["mancanti"],
            "senza_voce": not bool(progetto.get("voiceover_abilitato")),
            "voiceover_abilitato": bool(progetto.get("voiceover_abilitato")),
            "modalita_creativa": progetto.get("modalita_creativa"),
            "protocollo": progetto.get("formato_origine"),
            "fps": progetto.get("fps"),
            "formato_video": progetto.get("formato_video"),
            "avvisi": riepilogo["avvisi"] + list(normalizzato.get("limiti_render") or []),
            "note": list(normalizzato.get("note") or []),
            "limiti_render": list(normalizzato.get("limiti_render") or []),
            "percorso_utilizzato": riepilogo.get("cartella_usata", ""),
            "report": riepilogo,
        }

    # ------------------------------------------------------------------ 3.7.0
    @app.post(
        "/api/reel/{project_id}/preflight",
        dependencies=[Depends(_require_local_trust)],
    )
    def preflight_reel(project_id: str) -> dict[str, Any]:
        """3.7.0 — controlli PRIMA del render: materiali, durata, testi, audio, logo."""
        from kora_studio.agents.production_json import preflight

        progetto = director.get_project(project_id)
        if not progetto:
            raise HTTPException(status_code=404, detail="Progetto non trovato")
        _, scene = director._project_scenes(project_id)
        project_dir = director.project_dir_for(project_id)
        voce = project_dir / "voiceover.mp3"
        return preflight(
            progetto,
            scene,
            vault=director.vault,
            project_dir=project_dir,
            voiceover_path=voce if voce.is_file() else None,
        )

    @app.post(
        "/api/reel/{project_id}/produzione",
        dependencies=[Depends(_require_local_trust)],
    )
    def produci_reel_da_json(project_id: str, req: dict[str, Any] | None = None) -> dict[str, Any]:
        """3.7.0 — produzione «motore»: nessun agente creativo, nessuna rigenerazione.

        Il progetto nasce dall'importazione di un file `kora-reel/1|2`: qui si
        monta, si fa l'audio, si renderizza e si controlla, senza toccare testi,
        materiali, durata o CTA decisi fuori da KORA.
        """
        from kora_studio.agents.production_json import produci_da_json

        richiesta = req or {}
        progetto = director.get_project(project_id)
        if not progetto:
            raise HTTPException(status_code=404, detail="Progetto non trovato")
        try:
            return produci_da_json(
                director,
                project_id,
                include_subtitles=bool(richiesta.get("include_subtitles", False)),
                voiceover_path=(
                    Path(richiesta["voiceover_path"]) if richiesta.get("voiceover_path") else None
                ),
            )
        except Exception as exc:  # il motivo deve arrivare all'utente, non sparire
            raise HTTPException(status_code=500, detail=f"Produzione interrotta: {exc}") from exc

    @app.post(
        "/api/projects/{project_id}/materiali/ricollega",
        dependencies=[Depends(_require_local_trust)],
    )
    def ricollega_materiali(project_id: str, req: dict[str, Any]) -> dict[str, Any]:
        """3.6.22 — riabbina i materiali mancanti di un progetto già importato."""
        from kora_studio import materiali_import as mi

        progetto = director.get_project(project_id)
        if not progetto:
            raise HTTPException(status_code=404, detail="Progetto non trovato.")
        preferenze_progetto = progetto.get("preferences") or {}
        nomi: dict[str, list[int]] = {}
        for numero, nome in (preferenze_progetto.get("materiali_scene") or {}).items():
            nomi.setdefault(str(nome), []).append(int(numero))
        if not nomi:
            raise HTTPException(
                status_code=400,
                detail="Questo progetto non dichiara materiali per nome: non c'è nulla da ricollegare.",
            )
        blocco = preferenze_progetto.get("materiali") or {}
        finto = {
            "materiali": blocco,
            "progetto": {"intro": {}, "outro": {}},
            "scene": [{"numero": sorted(numeri)[0], "materiale": nome} for nome, numeri in nomi.items()],
        }
        cartelle, avvisi = _cartelle_materiali(req, finto)
        richiesti = [(nome, sorted(numeri)) for nome, numeri in nomi.items()]
        ricorsiva = bool(blocco.get("ricerca_ricorsiva", True))
        esito = mi.risolvi_materiali(
            richiesti, cartelle, ricorsiva=ricorsiva, vault_assets=director.vault.list_assets()
        )
        associazioni: dict[int, str] = {}
        for voce in esito["materiali"]:
            if voce.stato != "trovato":
                continue
            if not voce.asset_id and voce.percorso:
                try:
                    asset = director.vault.ingest_file(
                        voce.percorso, origin="reel_import", tags=["reel_import"]
                    )
                    voce.asset_id = str(asset["id"])
                except Exception as exc:
                    avvisi.append(f"{voce.nome}: non importato ({exc})")
                    voce.stato = "mancante"
                    continue
            for numero in voce.scene:
                associazioni[numero] = voce.asset_id
        cambi = director.collega_materiali(project_id, associazioni)
        riepilogo = mi.report(
            materiali=esito["materiali"],
            scene_totali=len(nomi),
            durata_secondi=float(progetto.get("target_duration_sec") or 0),
            cartelle=cartelle,
            cartella_usata=next(
                (Path(m.origine) for m in esito["materiali"] if m.stato == "trovato" and m.percorso),
                None,
            ),
            duplicati=esito["duplicati"],
            avvisi=avvisi,
        )
        return {"ok": True, "progetto": project_id, **cambi, "report": riepilogo}

    @app.get("/api/fs/cartelle", dependencies=[Depends(_require_local_trust)])
    def sfoglia_cartelle(percorso: str = "") -> dict[str, Any]:
        """3.6.22 — elenco delle sottocartelle, per il pulsante «Sfoglia cartella».

        Legge solo cartelle reali del computer su cui gira KORA, senza scrivere
        nulla e senza aggirare i permessi del sistema: se macOS nega l'accesso,
        l'errore viene riportato così com'è.
        """
        from kora_studio import materiali_import as mi
        from kora_studio import prefs as preferenze

        try:
            base = mi.espandi_percorso(percorso) if percorso.strip() else Path.home()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Percorso non valido: {exc}") from exc
        if not mi.cartella_esistente(base):
            raise HTTPException(status_code=400, detail=f"Cartella non accessibile: {base}")
        cartelle: list[dict[str, str]] = []
        json_trovati: list[str] = []
        try:
            for voce in sorted(base.iterdir(), key=lambda p: p.name.casefold()):
                if voce.name.startswith("."):
                    continue
                try:
                    if voce.is_dir():
                        cartelle.append({"nome": voce.name, "percorso": str(voce)})
                    elif voce.suffix.lower() == ".json":
                        json_trovati.append(str(voce))
                except OSError:
                    continue
        except PermissionError as exc:
            raise HTTPException(
                status_code=403,
                detail=f"macOS non concede l'accesso a questa cartella ({exc}).",
            ) from exc
        genitore = str(base.parent) if base.parent != base else ""
        return {
            "percorso": str(base),
            "genitore": genitore,
            "cartelle": cartelle[:500],
            "json": json_trovati[:200],
            "cartella_lavoro": preferenze.cartella_lavoro(),
        }

    @app.get("/api/impostazioni/importazione")
    def leggi_impostazioni_importazione() -> dict[str, Any]:
        from kora_studio import prefs as preferenze

        return {"ok": True, **preferenze.importazione()}

    @app.put("/api/impostazioni/importazione", dependencies=[Depends(_require_local_trust)])
    def salva_impostazioni_importazione(req: dict[str, Any]) -> dict[str, Any]:
        from kora_studio import prefs as preferenze

        try:
            dati = preferenze.imposta_importazione(cartella_lavoro=str(req.get("cartella_lavoro") or ""))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"ok": True, **dati}

    @app.get("/importa", include_in_schema=False)
    def pagina_importa() -> FileResponse:
        pagina = REPO_ROOT / "kora_studio" / "frontend" / "static" / "importa.html"
        if not pagina.is_file():
            raise HTTPException(status_code=404, detail="Pagina non trovata")
        return FileResponse(pagina, media_type="text/html")

    @app.get("/api/impostazioni/cartesia")
    def leggi_voci_cartesia() -> dict[str, Any]:
        """3.6.18 — quale voce Cartesia parla per ogni profilo (e di che genere)."""
        from kora_studio.agents import cartesia_tts

        blocco = motori_prefs.leggi()["voce"]["cartesia"]
        profili = []
        for profilo in motori_prefs.PROFILI_VOCE:
            voci = blocco["voci"]
            generi = blocco["generi"]
            profili.append(
                {
                    "profilo": profilo,
                    "voce_id": voci.get(profilo, ""),
                    "genere": generi.get(profilo, ""),
                    "voce_effettiva": cartesia_tts.voce_per_profilo(profilo),
                    "genere_effettivo": cartesia_tts.genere_voce(profilo),
                    "dichiarata": bool(voci.get(profilo)),
                    "origine": cartesia_tts.risolvi_voce(profilo).get("origine", ""),
                }
            )
        return {"profili": profili, "default": cartesia_tts.VOCE_IT_DEFAULT}

    @app.put("/api/impostazioni/cartesia", dependencies=[Depends(_require_local_trust)])
    def salva_voce_cartesia(req: dict[str, Any]) -> dict[str, Any]:
        """Assegna la voce Cartesia di un profilo. Vuoto = torna alla voce predefinita."""
        try:
            blocco = motori_prefs.imposta_cartesia(
                str(req.get("profilo") or ""),
                str(req.get("voce_id") or ""),
                str(req.get("genere") or ""),
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"ok": True, **blocco}

    @app.get("/api/media/cartesia/voci", dependencies=[Depends(_require_local_trust)])
    def elenca_voci_cartesia() -> dict[str, Any]:
        """Le voci dell'account Cartesia, per scegliere quella di Tiziana."""
        from kora_studio.agents import cartesia_tts

        chiave = ""
        try:
            chiave = director.providers.get_decrypted_key("cartesia_api") or ""
        except Exception:
            chiave = ""
        chiave = chiave or os.environ.get("CARTESIA_API_KEY", "")
        try:
            voci = cartesia_tts.elenca_voci(chiave)
        except cartesia_tts.CartesiaNonDisponibile as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return {"ok": True, "totale": len(voci), "voci": voci}

    # ------------------------------------------------------------------ 3.7.1
    @app.get("/api/brand/palette")
    def palette_brand() -> dict[str, Any]:
        """I colori che il contrasto adattivo può usare: nessun colore estraneo a KORA."""
        from kora_studio.agents import text_contrast

        return {
            "colori": {
                "ivory": "#%02X%02X%02X" % text_contrast.AVORIO,
                "blu_kora": "#%02X%02X%02X" % text_contrast.BLU_KORA,
                "ossidiana": "#%02X%02X%02X" % text_contrast.OSSIDIANA,
                "oro": "#%02X%02X%02X" % text_contrast.ORO,
            },
            "rapporto_minimo": text_contrast.RAPPORTO_MINIMO,
            "interventi": list(text_contrast.INTERVENTI),
        }

    @app.post("/api/testi/anteprima", dependencies=[Depends(_require_local_trust)])
    def anteprima_testo(req: dict[str, Any]) -> FileResponse:
        """Anteprima di un testo con il contrasto scelto su un fondo dichiarato."""
        from kora_studio.agents import text_contrast, text_overlay
        from kora_studio.config import DATA_DIR

        testo = dict(req.get("testo") or {})
        if not str(testo.get("testo") or "").strip():
            raise HTTPException(status_code=400, detail="serve un testo da disegnare")
        fondo = float(req.get("luminanza_fondo", 0.5) or 0.0)
        analisi = {
            "luminanza_mediana": fondo,
            "luminanza_p95": float(req.get("luminanza_picchi", fondo) or fondo),
            "campionamenti": 1,
            "metodo": "anteprima",
        }
        stile = text_contrast.stile_automatico(testo.get("contrasto") or {}, analisi)

        # 3.7.3 (C9) — l'anteprima si chiama con l'impronta di ciò che disegna.
        # Prima era un unico `testo_anteprima.png`: due richieste ravvicinate si
        # sovrascrivevano il file a vicenda e la pagina poteva mostrare il testo
        # precedente (o un PNG a metà scrittura) pur avendo chiesto altro.
        import hashlib
        import json as _json

        cartella = Path(DATA_DIR) / "cache" / "anteprime"
        cartella.mkdir(parents=True, exist_ok=True)
        impronta_richiesta = hashlib.sha256(
            _json.dumps(
                {"testo": testo, "stile": stile, "analisi": analisi},
                sort_keys=True,
                default=str,
            ).encode("utf-8")
        ).hexdigest()[:16]
        uscita = cartella / f"testo_anteprima_{impronta_richiesta}.png"
        if not uscita.is_file():
            provvisorio = uscita.with_suffix(".tmp")
            text_overlay.disegna_png(testo, provvisorio, stile=stile)
            provvisorio.replace(uscita)  # scrittura atomica: mai un PNG a metà
            # la cartella non cresce all'infinito: si tengono le 200 più recenti
            try:
                vecchie = sorted(
                    cartella.glob("testo_anteprima_*.png"), key=lambda f: f.stat().st_mtime
                )
                for vecchia in vecchie[:-200]:
                    vecchia.unlink()
            except OSError:
                pass
        return FileResponse(
            _safe_workspace_file(uscita),
            media_type="image/png",
            headers={"Cache-Control": "no-store", "X-Anteprima-Impronta": impronta_richiesta},
        )

    def _chiave_cartesia() -> str:
        """Chiave Cartesia dal vault provider, con l'ambiente come ultima risorsa."""
        chiave = ""
        try:
            chiave = director.providers.get_decrypted_key("cartesia_api") or ""
        except Exception:
            chiave = ""
        return (chiave or os.environ.get("CARTESIA_API_KEY", "") or "").strip()

    @app.get("/api/brand/firma")
    def firma_stato(profilo: str | None = None) -> dict[str, Any]:
        """Tutto ciò che serve all'interfaccia per dire la verità sullo stato.

        3.7.2 — prima la pagina non sapeva quale voce avrebbe parlato né se
        Cartesia fosse pronta: ora lo dice l'API, con la stessa risoluzione
        usata dalla generazione (nessun calcolo duplicato nella pagina).
        """
        from kora_studio.agents import cartesia_client, cartesia_tts, sonic_signature

        config = sonic_signature.leggi_config()
        # il profilo scelto nella pagina vince sulla configurazione salvata:
        # così cambiare la tendina mostra subito la voce che parlerebbe
        stato = sonic_signature.stato(profilo=profilo or config.get("profilo"))
        risoluzione = dict(stato.get("risoluzione") or {})
        pronto, motivo = cartesia_tts.disponibile(_chiave_cartesia())
        anteprima = cartesia_client.prepara_testo(
            str(config.get("testo") or sonic_signature.TESTO_FIRMA),
            velocita=config.get("velocita"),
            emozione=str(config.get("emozione") or ""),
        )
        return {
            "ok": True,
            "config": config,
            "stato": stato,
            "testo_istituzionale": sonic_signature.TESTO_FIRMA,
            # chi parlerebbe, da dove viene quella voce, con quale modello
            "voce_effettiva": risoluzione.get("voice_id", ""),
            "voce_profilo": risoluzione.get("profilo", ""),
            "voce_origine": risoluzione.get("origine", ""),
            "voce_motivo": risoluzione.get("motivo", ""),
            "modello": risoluzione.get("modello") or cartesia_tts.modello(),
            "cartesia_pronta": bool(pronto),
            "motivo": "" if pronto else motivo,
            # il testo esattamente come arriverà a Cartesia
            "testo_inviato": anteprima.get("testo", ""),
            "testo_note": anteprima.get("note", []),
        }

    @app.get("/api/brand/firma/libreria")
    def firma_libreria() -> dict[str, Any]:
        """3.7.5.2 — le firme disponibili: quella istituzionale e quelle importate."""
        from kora_studio.agents import firma as _firma
        from kora_studio.agents import signature_library

        return {
            **signature_library.elenca(),
            "impostazioni": _firma.impostazioni(),
            "capacita": signature_library.capacita(),
        }

    @app.post(
        "/api/brand/firma/libreria/predefinita",
        dependencies=[Depends(_require_local_trust)],
    )
    def firma_libreria_predefinita(req: dict[str, Any]) -> dict[str, Any]:
        from kora_studio.agents import signature_library

        esito = signature_library.imposta_predefinita(str((req or {}).get("firma_id") or ""))
        if not esito.get("ok"):
            raise HTTPException(status_code=400, detail=esito.get("motivo") or "firma non impostabile")
        return esito

    @app.get("/api/brand/firma/impostazioni")
    def firma_impostazioni() -> dict[str, Any]:
        from kora_studio.agents import firma as _firma

        return _firma.impostazioni()

    @app.put("/api/brand/firma/impostazioni", dependencies=[Depends(_require_local_trust)])
    def firma_impostazioni_salva(req: dict[str, Any]) -> dict[str, Any]:
        """La predefinita per i nuovi Reel. Non tocca i progetti esistenti."""
        from kora_studio.agents import firma as _firma

        richiesta = req or {}
        predefinita = richiesta.get("predefinita_nuovi_progetti")
        return _firma.scrivi_impostazioni(
            predefinita_nuovi_progetti=None if predefinita is None else bool(predefinita),
            firma_predefinita=richiesta.get("firma_predefinita"),
        )

    @app.put("/api/brand/firma", dependencies=[Depends(_require_local_trust)])
    def firma_salva(req: dict[str, Any]) -> dict[str, Any]:
        from kora_studio.agents import sonic_signature

        config = sonic_signature.scrivi_config(req.get("config") if "config" in req else req)
        return {"ok": True, "config": config, "stato": sonic_signature.stato()}

    @app.post("/api/brand/firma/genera", dependencies=[Depends(_require_local_trust)])
    def firma_genera(req: dict[str, Any] | None = None) -> dict[str, Any]:
        """Genera o riusa la firma. Riuso = zero chiamate a Cartesia."""
        from kora_studio.agents import cartesia_tts, sonic_signature

        richiesta = req or {}
        config = richiesta.get("config") or sonic_signature.leggi_config()
        client = None
        motivo_motore = ""
        pronto = False
        if richiesta.get("forza") or not sonic_signature.asset_attuale():
            chiave = _chiave_cartesia()
            pronto, motivo_motore = cartesia_tts.disponibile(chiave)
            if pronto:
                client = cartesia_tts._client(chiave)
        esito = sonic_signature.genera(config, client=client, forza=bool(richiesta.get("forza")))
        esito["cartesia_pronta"] = bool(pronto) or bool(
            (esito.get("risoluzione") or {}).get("voice_id")
        )
        if motivo_motore and not esito.get("ok"):
            esito["motivo_motore"] = motivo_motore
            esito["motivo"] = esito.get("motivo") or motivo_motore
        return esito

    @app.post("/api/brand/firma/variante", dependencies=[Depends(_require_local_trust)])
    def firma_variante(req: dict[str, Any] | None = None) -> dict[str, Any]:
        """Genera una VARIANTE in una cartella separata. L'ufficiale non si tocca.

        3.7.4 (recuperato da hotfix.2) — senza `conferma: true` non si sintetizza
        nulla: la variante è un atto esplicito, come la prima firma. La risposta
        senza conferma dichiara i caratteri e il costo stimato.
        """
        from kora_studio.agents import cartesia_tts, sonic_signature

        richiesta = req or {}
        config = richiesta.get("config") or sonic_signature.leggi_config()
        ufficiale = sonic_signature.asset_attuale()
        if not bool(richiesta.get("conferma")):
            try:
                from kora_studio.agents import cartesia_client

                stima = cartesia_client.stima_costo_eur(str(config.get("testo") or ""))
            except Exception:
                stima = None
            return {
                "ok": False,
                "richiede_conferma": True,
                "caratteri": len(str(config.get("testo") or "")),
                "costo_stimato_eur": stima,
                "chiamate_api": 0,
                "ufficiale": ufficiale,
                "ufficiale_intatto": True,
                "motivo": "una variante costa una sintesi: serve conferma esplicita",
            }
        chiave = _chiave_cartesia()
        pronto, motivo = cartesia_tts.disponibile(chiave)
        if not pronto:
            return {
                "ok": False,
                "motivo": motivo or "Cartesia non disponibile",
                "chiamate_api": 0,
                "ufficiale": ufficiale,
                "ufficiale_intatto": True,
            }
        esito = sonic_signature.genera_variante(
            config,
            client=cartesia_tts._client(chiave),
            nota=str(richiesta.get("nota") or "variante dall'interfaccia"),
        )
        esito["ufficiale"] = sonic_signature.asset_attuale()
        esito["ufficiale_intatto"] = True
        return esito

    @app.get("/api/brand/firma/varianti")
    def firma_varianti() -> dict[str, Any]:
        from kora_studio.agents import sonic_signature

        return {
            "ufficiale": sonic_signature.asset_attuale(),
            "varianti": sonic_signature.elenco_varianti(),
        }

    @app.get("/api/brand/firma/variante/{ident}/audio")
    def firma_variante_audio(ident: str) -> FileResponse:
        """Ascolto di una variante. Solo file dentro la cartella varianti."""
        from kora_studio.agents import sonic_signature

        file = sonic_signature.percorso_variante(ident)
        if file is None:
            raise HTTPException(status_code=404, detail=f"variante non trovata: {ident}")
        tipo = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4"}.get(
            file.suffix.lower(), "application/octet-stream"
        )
        return FileResponse(
            file,
            media_type=tipo,
            headers={
                "Content-Disposition": f'inline; filename="{ident}{file.suffix.lower()}"',
                "Cache-Control": "no-store, max-age=0",
                "Pragma": "no-cache",
            },
        )

    @app.post("/api/brand/firma/variante/{ident}/approva", dependencies=[Depends(_require_local_trust)])
    def firma_variante_approva(ident: str) -> dict[str, Any]:
        """Approva una variante **in libreria**: l'asset ufficiale non si sostituisce.

        Fase 0-bis (V01): percorso e forma della risposta restano quelli di prima, ma la
        promozione all'ufficiale non esiste più. La risposta lo dichiara con
        ``promozione: false`` e ``istituzionale_invariato``.
        """
        from kora_studio.agents import sonic_signature

        esito = sonic_signature.approva_variante(ident)
        if not esito.get("ok"):
            raise HTTPException(status_code=404, detail=esito.get("motivo") or "variante non trovata")
        esito["stato"] = sonic_signature.stato()
        return esito

    @app.post("/api/brand/firma/approva", dependencies=[Depends(_require_local_trust)])
    def firma_approva(req: dict[str, Any] | None = None) -> dict[str, Any]:
        from kora_studio.agents import sonic_signature

        approvato = bool((req or {}).get("approvato", True))
        return sonic_signature.approva(approvato=approvato)

    @app.post("/api/brand/firma/carica", dependencies=[Depends(_require_local_trust)])
    def firma_carica(req: dict[str, Any]) -> dict[str, Any]:
        from kora_studio.agents import sonic_signature

        percorso = str(req.get("percorso") or "").strip()
        if not percorso:
            raise HTTPException(status_code=400, detail="serve il percorso di un file audio")
        esito = sonic_signature.carica_esterno(Path(percorso).expanduser(), testo=req.get("testo"))
        if not esito.get("ok"):
            raise HTTPException(status_code=400, detail=esito.get("motivo") or "caricamento non riuscito")
        return esito

    @app.get("/api/brand/firma/audio")
    def firma_audio() -> FileResponse:
        """Il file della firma, servito perché il lettore lo possa suonare.

        3.7.2 — prima la pagina faceva `window.open` su questo indirizzo: con il
        404 del caso si apriva una scheda bianca con il JSON dell'errore.
        """
        from kora_studio.agents import sonic_signature

        asset = sonic_signature.asset_attuale()
        if not asset or not str(asset.get("file") or "").strip():
            raise HTTPException(
                status_code=404,
                detail="Nessuna firma in libreria: premi «Genera» in Identità sonora",
            )
        file = _safe_workspace_file(Path(asset["file"]))
        if not file.is_file():
            raise HTTPException(
                status_code=404,
                detail="La firma è registrata ma il file audio non c'è più: rigenerala",
            )
        suffisso = file.suffix.lower()
        tipo = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4", ".ogg": "audio/ogg"}.get(
            suffisso, "application/octet-stream"
        )
        return FileResponse(
            file,
            media_type=tipo,
            headers={"Content-Disposition": f'inline; filename="{file.name}"', "Cache-Control": "no-store"},
        )

    @app.get("/identita-sonora", include_in_schema=False)
    def pagina_identita_sonora() -> FileResponse:
        pagina = REPO_ROOT / "kora_studio" / "frontend" / "static" / "identita_sonora.html"
        if not pagina.is_file():
            raise HTTPException(status_code=404, detail="Pagina non trovata")
        return FileResponse(pagina, media_type="text/html")

    @app.get("/motori", include_in_schema=False)
    def pagina_motori() -> FileResponse:
        pagina = REPO_ROOT / "kora_studio" / "frontend" / "static" / "motori.html"
        if not pagina.is_file():
            raise HTTPException(status_code=404, detail="Pagina non trovata")
        return FileResponse(pagina, media_type="text/html")

    @app.get("/api/vault/{asset_id}/file")
    def get_vault_file(asset_id: str) -> FileResponse:
        asset = director.vault.get_asset(asset_id)
        if not asset:
            raise HTTPException(status_code=404, detail="Asset non trovato")
        p = _safe_workspace_file(Path(asset["working_path"] or asset["original_path"]))
        return FileResponse(p)

    @app.get("/api/vault/{asset_id}/thumb")
    def get_vault_thumb(asset_id: str) -> FileResponse:
        asset = director.vault.get_asset(asset_id)
        if not asset:
            raise HTTPException(status_code=404, detail="Asset non trovato")
        for cand in (asset.get("thumbnail_path"), asset.get("working_path"), asset.get("original_path")):
            if cand and Path(cand).is_file():
                return FileResponse(_safe_workspace_file(Path(cand)))
        raise HTTPException(status_code=404, detail="Anteprima non disponibile")

    @app.post("/api/vault/{asset_id}/detail-crop")
    def create_detail_crop(asset_id: str, req: DetailCropRequest) -> dict[str, Any]:
        try:
            return director.media_lab.create_detail_crop(
                asset_id=asset_id,
                x_norm=req.x_norm,
                y_norm=req.y_norm,
                zoom=req.zoom,
                detail_label=req.detail_label,
                ingest_to_vault=True,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/sounds")
    def list_sounds(category: Optional[str] = None) -> list[dict[str, Any]]:
        return director.sound_library.list_sounds(category=category)

    # ---- Creative Studio & Voices ----------------------------------------

    @app.post("/api/creative/surprise")
    def creative_surprise(req: ThemeRequest) -> dict[str, Any]:
        env = director.creative.suggest_four_themes(req)
        return {
            "concepts": [c.model_dump() for c in env.concepts[:3]],
            "generation_engine": env.generation_engine,
            "fallback_reason": env.fallback_reason,
        }

    @app.post("/api/creative/from-theme")
    def creative_from_theme(req: ThemeRequest) -> dict[str, Any]:
        env = director.creative.ideate_from_request(req)
        suggestion = recommend_hyperframes_for_theme(req.theme)
        return {
            "concepts": [c.model_dump() for c in env.concepts],
            "generation_engine": env.generation_engine,
            "fallback_reason": env.fallback_reason,
            "recommendation": suggestion,
        }

    @app.post("/api/creative/suggest-lite")
    def creative_suggest_lite(
        req: ThemeRequest,
        provider: Optional[str] = Query(None),
        model: Optional[str] = Query(None),
        avoid_cache: bool = Query(False),
    ) -> dict[str, Any]:
        """2.8.1 Fast Creative Mode: avvia subito, risponde con run_id (nessun blocco HTTP)."""
        ideation = director.creative.ideation
        run_id = ideation.start(req, provider=provider, model=model, avoid_cache=avoid_cache)
        return {
            "run_id": run_id,
            "status": "running",
            "budget_ms": round(ideation._budget_sec() * 1000, 1),
            "stages": [
                {"stage": "context", "label": "Preparazione contesto"},
                {"stage": "connect", "label": "Connessione motore AI"},
                {"stage": "generate", "label": "Generazione temi"},
                {"stage": "validate", "label": "Validazione proposte"},
                {"stage": "done", "label": "Completato"},
            ],
            "poll_url": f"/api/creative/suggest-lite/{run_id}",
        }

    @app.post("/api/creative/suggest-lite/prewarm")
    def creative_suggest_lite_prewarm() -> dict[str, Any]:
        """Pre-generazione facoltativa: parte solo se autorizzata e a costo zero."""
        return director.creative.ideation.prewarm()

    @app.get("/api/creative/suggest-lite/{run_id}")
    def creative_suggest_lite_status(run_id: str) -> dict[str, Any]:
        snapshot = director.creative.ideation.get(run_id)
        if snapshot is None:
            raise HTTPException(status_code=404, detail="Richiesta inesistente o scaduta")
        return snapshot

    @app.post("/api/creative/suggest-lite/{run_id}/cancel")
    def creative_suggest_lite_cancel(run_id: str) -> dict[str, Any]:
        return director.creative.ideation.cancel(run_id)

    @app.post("/api/creative/suggest-lite/{run_id}/decide")
    def creative_suggest_lite_decide(run_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Politica «Chiedi conferma»: la scelta è dell'utente, non del codice."""
        try:
            result = director.creative.ideation.decide(run_id, str(payload.get("action") or ""))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Decisione non applicata: {exc}") from exc
        if not result.get("ok"):
            raise HTTPException(status_code=409, detail=result.get("detail") or "decisione non valida")
        return result

    @app.get("/api/creative/suggest-lite/{run_id}/stream")
    def creative_suggest_lite_stream(run_id: str) -> StreamingResponse:
        """SSE con gli stage reali del backend (in alternativa al polling)."""
        import json as _json

        ideation = director.creative.ideation

        def _events():
            last = 0
            while True:
                snapshot = ideation.get(run_id)
                if snapshot is None:
                    yield "event: error\ndata: " + _json.dumps({"detail": "run inesistente"}) + "\n\n"
                    return
                events = snapshot["events"]
                for event in events[last:]:
                    yield f"event: stage\ndata: {_json.dumps(event, ensure_ascii=False)}\n\n"
                last = len(events)
                if snapshot["finished"]:
                    yield f"event: result\ndata: {_json.dumps(snapshot, ensure_ascii=False)}\n\n"
                    return
                time.sleep(0.2)

        return StreamingResponse(
            _events(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.get("/api/creative/suggest-lite-cache/stats")
    def creative_suggest_lite_cache_stats() -> dict[str, Any]:
        cache = director.creative.ideation.cache
        try:
            with db.session() as conn:
                row = conn.execute(
                    "SELECT COUNT(*) AS entries, COALESCE(SUM(hits), 0) AS hits FROM theme_proposal_cache"
                ).fetchone()
                return {"entries": int(row["entries"]), "hits": int(row["hits"])}
        except Exception:
            return {"entries": 0, "hits": 0}

    @app.post("/api/creative/suggest-lite-cache/clear")
    def creative_suggest_lite_cache_clear() -> dict[str, Any]:
        return {"cleared": director.creative.ideation.cache.clear()}

    @app.post("/api/creative/project-reel")
    def creative_project_reel(payload: dict[str, Any]) -> dict[str, Any]:
        """Essential: UNA richiesta creativa completa per progettare il Reel scelto."""
        from kora_studio.agents.reel_designer import ReelDesigner
        from kora_studio.db.models import ThemeProposalLite

        raw_request = payload.get("request") or {}
        try:
            request = CreativeRequestPayload(**raw_request)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Richiesta non valida: {exc}")
        from kora_studio.agents.director import normalize_media_selection

        if normalize_media_selection(request.media_selection) == "upload_only" and not request.asset_ids:
            raise HTTPException(
                status_code=400,
                detail="Hai scelto solo materiali nuovi: carica almeno un file prima di progettare il Reel.",
            )
        proposal = None
        if payload.get("proposal"):
            try:
                proposal = ThemeProposalLite(**payload["proposal"])
            except Exception as exc:
                raise HTTPException(status_code=400, detail=f"Proposta non valida: {exc}")
        try:
            design = director.design_reel(
                request, proposal, deadline_sec=float(payload.get("deadline_sec") or 45.0)
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Progettazione non riuscita: {exc}")
        if design.generation_engine == "deterministic_offline_fallback":
            ReelDesigner.log_deterministic(director, design.timings_ms, design.fallback_reason or "")
        result: dict[str, Any] = {
            "design": {
                "concept": design.concept.model_dump(),
                "scenes": [s.model_dump() for s in design.scenes],
                "caption": design.caption,
                "cover": design.cover,
                "sound_design": design.sound_design,
                "generation_engine": design.generation_engine,
                "model": design.model,
                "fallback_reason": design.fallback_reason,
                "timings_ms": design.timings_ms,
                "calls": design.calls,
            },
            "project": None,
        }
        if payload.get("create_project", True):
            try:
                project = director.create_project_from_design(
                    design,
                    theme=(proposal.title if proposal else request.theme) or design.concept.title,
                    mode=str(payload.get("mode") or "suggest"),
                    production_mode=str(payload.get("production_mode") or "AUTO"),
                    destination_dir=payload.get("destination_dir"),
                    hyperframes=payload.get("hyperframes"),
                    caption_style=payload.get("caption_style"),
                )
            except Exception as exc:
                raise HTTPException(status_code=500, detail=f"Creazione progetto non riuscita: {exc}")
            result["project"] = project
        return result

    @app.get("/api/studio/bootstrap")
    def studio_bootstrap() -> dict[str, Any]:
        """Essential: solo i dati della schermata Studio. Nessuna scansione provider."""
        try:
            voices = director.voice_director.list_voices()
        except Exception:
            voices = []
        try:
            projects = director.list_projects()[:6]
        except Exception:
            projects = []
        try:
            assets = director.vault.list_assets()
        except Exception:
            assets = []
        categories: dict[str, int] = {}
        for asset in assets:
            if asset.get("category") == "Logo":
                continue
            categories[str(asset.get("category") or "Altro")] = categories.get(
                str(asset.get("category") or "Altro"), 0
            ) + 1
        engine_summary = {
            "active_provider": "",
            "state": "non verificato",
            "model": "",
            "essential": True,
            "mode": "",
            "role": "",
            "model_label": "",
            "last_test": None,
            "last_inference": None,
            "fallback_model": "",
            "migration": None,
            "policy": "",
            "detail": "",
        }
        engine = director.ai_engine
        try:
            # 3.6.1 — provider/modello mostrati = quelli realmente usati dal Model Manager
            status = director.model_manager.status(engine)
            engine_summary.update(
                {
                    "active_provider": status.get("provider") or "",
                    "model": status.get("model") or "",
                    "model_label": status.get("model_label") or "",
                    "mode": status.get("mode") or "",
                    "role": status.get("role") or "",
                    "policy": status.get("policy") or "",
                    "last_test": status.get("last_test"),
                    "last_inference": status.get("last_inference"),
                    "fallback_model": status.get("fallback_model") or "",
                    "migration": status.get("migration"),
                    "detail": status.get("detail") or "",
                }
            )
            conf = engine.essential()
            engine_summary["essential"] = conf["enabled"]
            snapshot = engine.snapshot()
            info = ((snapshot.get("providers") or {}).get(conf["active_provider"]) or {})
            if info:
                engine_summary["state"] = str(info.get("state") or "")
            elif status.get("installed"):
                engine_summary["state"] = "installato"
        except Exception:
            pass
        try:
            with db.session() as conn:
                row = conn.execute("SELECT COUNT(*) AS c FROM theme_proposal_cache").fetchone()
                cached = int(row["c"]) if row else 0
        except Exception:
            cached = 0
        return {
            "ai_status": engine_summary,
            "voices": voices,
            "recent_projects": projects,
            "vault": {
                "total": sum(categories.values()),
                "categories": dict(sorted(categories.items())),
            },
            "engine": engine_summary,
            "cached_proposals": cached,
        }

    @app.post("/api/creative/expand-theme")
    def creative_expand_theme(payload: dict[str, Any]) -> dict[str, Any]:
        """Espande la proposta lite scelta nei concept completi (solo dopo la selezione)."""
        from kora_studio.db.models import ThemeProposalLite

        try:
            proposal = ThemeProposalLite(**payload["proposal"])
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Proposta non valida: {exc}")
        concept = director.creative.expand_lite_proposal(
            proposal,
            duration_sec=payload.get("duration_sec"),
            preferred_asset_ids=payload.get("asset_ids"),
        )
        suggestion = recommend_hyperframes_for_theme(concept.title)
        return {
            "concepts": [concept.model_dump()],
            "generation_engine": concept.generation_engine,
            "fallback_reason": None,
            "recommendation": suggestion,
        }

    @app.post("/api/creative/suggest")
    def creative_suggest(req: ThemeRequest) -> dict[str, Any]:
        """Genera 4 nuove proposte narrative originali KORA (non raccomandazioni Hyperframes)."""
        env = director.creative.suggest_four_themes(req)
        return {
            "concepts": [c.model_dump() for c in env.concepts],
            "generation_engine": env.generation_engine,
            "fallback_reason": env.fallback_reason,
        }

    @app.post("/api/hyperframes/recommend")
    def hyperframes_recommend(req: ThemeRequest) -> dict[str, Any]:
        """Endpoint dedicato alle raccomandazioni HyperFrames (stile, grana, title card, motion)."""
        return recommend_hyperframes_for_theme(req.theme)

    @app.get("/api/voices")
    def list_voices() -> list[dict[str, Any]]:
        return director.voice_director.list_voices()

    @app.get("/api/voices/{voice_id}/sample")
    def voice_sample(
        voice_id: str,
        engine: str = Query("auto"),
    ) -> FileResponse:
        from kora_studio.config import PROJECTS_DIR
        sample_dir = PROJECTS_DIR / "_voice_samples"
        try:
            res = director.voice_director.generate_voice_sample(
                voice_id=voice_id,
                work_dir=sample_dir,
                engine=engine,
            )
            p = Path(res["path"])
            return FileResponse(
                p,
                media_type=res["media_type"],
                filename=p.name,
                headers={"X-Voice-Engine": res["engine"]},
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    # ---- Projects, Production, Revisions & Exports -----------------------

    @app.get("/api/projects")
    def list_projects() -> list[dict[str, Any]]:
        return director.list_projects()

    @app.post("/api/projects")
    def create_project(req: CreateProjectRequest) -> dict[str, Any]:
        concept = CreativeConcept(**req.concept) if req.concept else None
        prefs = {}
        if req.creative_request:
            prefs["creative_request"] = req.creative_request
        if req.destination_dir:
            raw_dest = req.destination_dir.strip()
            if raw_dest and not Path(raw_dest).expanduser().is_absolute():
                raise HTTPException(
                    status_code=400,
                    detail="La cartella di destinazione deve essere un percorso assoluto (es. ~/Desktop/KORA-REELS).",
                )
            prefs["destination_dir"] = raw_dest
        if req.asset_ids and concept is not None:
            valid_ids = {a["id"] for a in director.vault.list_assets()}
            selected = [aid for aid in req.asset_ids if aid in valid_ids]
            if not selected:
                raise HTTPException(
                    status_code=400, detail="Nessuno dei materiali selezionati esiste nel Media Vault."
                )
            concept.available_asset_ids = selected
            prefs["selected_asset_ids"] = selected
        proj = director.create_project(
            title=req.title,
            theme=req.theme,
            mode=req.mode,
            preset=req.preset,
            production_mode=req.production_mode,
            voice_id=req.voice_id,
            target_duration_sec=req.target_duration_sec,
            concept=concept,
            preferences=prefs,
        )
        if req.caption_style or req.hyperframes:
            proj = director.sync_project_audio_and_caption(
                proj["id"],
                caption_style=req.caption_style,
                hyperframes=req.hyperframes,
            )
        job = None
        if req.auto_start and req.production_mode == "AUTO":
            job = director.create_job(proj["id"], "full_production")
            t = threading.Thread(
                target=director.run_production_pipeline,
                kwargs={"project_id": proj["id"], "job_id": job["id"]},
                daemon=True,
            )
            t.start()
        return {"project": director.get_project(proj["id"]), "job": job}

    @app.get("/api/projects/{project_id}")
    def get_project(project_id: str) -> dict[str, Any]:
        proj = director.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Progetto non trovato")
        return proj

    @app.put("/api/projects/{project_id}/storyboard")
    def update_storyboard(project_id: str, req: StoryboardUpdateRequest) -> dict[str, Any]:
        proj = director.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Progetto non trovato")
        fps = max(1, int(proj.get("fps") or 25))
        cursor_sec = 0.0
        cursor_frame = 0
        validated: list[dict[str, Any]] = []
        for idx, raw_scene in enumerate(req.scenes, start=1):
            sc = StoryboardScene(**raw_scene)
            dur_s = max(1.0, float(sc.duration_sec or 3.0))
            df = max(fps, int(round(dur_s * fps)))
            dur_s = round(df / fps, 3)
            sc.scene_number = idx
            sc.start_sec = round(cursor_sec, 3)
            sc.end_sec = round(cursor_sec + dur_s, 3)
            sc.duration_sec = dur_s
            sc.start_frame = cursor_frame
            sc.duration_frames = df
            validated.append(sc.model_dump())
            cursor_sec += dur_s
            cursor_frame += df

        total_frames = sum(int(s.get("duration_frames") or 25) for s in validated)
        target_dur = round(total_frames / fps, 2)
        with db.session() as conn:
            conn.execute(
                "UPDATE projects SET storyboard_json = ?, total_frames = ?, target_duration_sec = ?, updated_at = ? WHERE id = ?",
                (json.dumps(validated, ensure_ascii=False), total_frames, target_dur, utcnow_iso(), project_id),
            )
        director.save_project_snapshot(project_id, "Modifica manuale storyboard", "RegiaUtente")
        return director.get_project(project_id)  # type: ignore

    @app.post("/api/projects/{project_id}/sync-audio")
    def sync_project_audio(project_id: str, req: ProjectSyncRequest) -> dict[str, Any]:
        try:
            if req.voice_id or req.preset:
                proj_cur = director.get_project(project_id)
                if not proj_cur:
                    raise KeyError(f"Progetto {project_id} non trovato")
                with db.session() as conn:
                    conn.execute(
                        "UPDATE projects SET voice_id = ?, preset = ?, updated_at = ? WHERE id = ?",
                        (
                            req.voice_id or proj_cur["voice_id"],
                            req.preset or proj_cur["preset"],
                            utcnow_iso(),
                            project_id,
                        ),
                    )
            return director.sync_project_audio_and_caption(
                project_id=project_id,
                caption_style=req.caption_style,
                hyperframes=req.hyperframes,
                music_id=req.music_id,
                include_music=req.include_music,
                music_start_sec=req.music_start_sec,
                music_volume=req.music_volume,
                voice_volume=req.voice_volume,
                auto_sync_scenes_to_voice=req.auto_sync_scenes_to_voice,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get(
        "/api/projects/{project_id}/voiceover/script",
        dependencies=[Depends(_require_local_trust)],
    )
    def voiceover_script(project_id: str) -> dict[str, Any]:
        """Copione parlato pronto da incollare sul sito ElevenLabs (o altro TTS) e reimportare come MP3."""
        proj = director.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Progetto non trovato")
        segments: list[dict[str, Any]] = []
        for sc in proj["storyboard"]:
            text = (sc.get("spoken_text") or "").strip()
            if not text:
                continue
            segments.append(
                {
                    "scene_number": sc.get("scene_number"),
                    "text": text,
                    "start_sec": sc.get("start_sec"),
                    "end_sec": sc.get("end_sec"),
                }
            )
        full_text = " ".join(seg["text"] for seg in segments)
        return {
            "project_id": project_id,
            "title": proj["title"],
            "voice_id": proj.get("voice_id"),
            "segments": segments,
            "full_text": full_text,
            "segmented_text": "\n\n".join(seg["text"] for seg in segments),
            "char_count": len(full_text),
            "target_duration_sec": proj.get("target_duration_sec"),
            "elevenlabs_url": "https://elevenlabs.io/app/speech-synthesis",
            "instructions": (
                "1) Copia il copione e incollalo su elevenlabs.io scegliendo la voce desiderata. "
                "2) Scarica l'MP3. 3) Caricalo qui: KORA riallinea automaticamente le scene alla durata reale "
                "della voce e lo usa al posto della sintesi automatica (nessun costo API)."
            ),
        }

    @app.post(
        "/api/projects/{project_id}/voiceover/upload",
        dependencies=[Depends(_require_local_trust)],
    )
    def upload_voiceover(
        project_id: str,
        file: UploadFile = File(...),
        script: Optional[str] = Form(None),
        use_asr: bool = Form(True),
    ) -> dict[str, Any]:
        """Importa un voiceover già pronto (MP3/WAV/M4A) e riallinea lo storyboard alla sua durata."""
        proj = director.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Progetto non trovato")
        suffix = Path(file.filename or "voce.mp3").suffix.lower() or ".mp3"
        if suffix not in (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"):
            raise HTTPException(
                status_code=400,
                detail=f"Formato audio non supportato ({suffix}). Usa MP3, WAV, M4A, AAC, OGG o FLAC.",
            )
        target_dir = KORA_DATA_DIR / "voiceovers"
        target_dir.mkdir(parents=True, exist_ok=True)
        dest = target_dir / f"{project_id}{suffix}"
        written = 0
        with dest.open("wb") as out:
            while True:
                chunk = file.file.read(1024 * 1024)
                if not chunk:
                    break
                written += len(chunk)
                if written > MAX_UPLOAD_BYTES:
                    out.close()
                    dest.unlink(missing_ok=True)
                    raise HTTPException(status_code=413, detail="File audio troppo grande (max 150 MB).")
                out.write(chunk)
        try:
            updated = director.apply_uploaded_voiceover(
                project_id,
                dest,
                file.filename or dest.name,
                script_text=(script or "").strip() or None,
                use_asr=bool(use_asr),
            )
        except Exception as exc:
            dest.unlink(missing_ok=True)
            raise HTTPException(status_code=400, detail=str(exc))
        return {
            "project": updated,
            "voiceover": {
                "filename": file.filename or dest.name,
                "path": str(dest),
                "size_bytes": written,
                "duration_sec": updated.get("target_duration_sec"),
                "total_frames": updated.get("total_frames"),
                "timeline_note": updated.get("timeline_note"),
            },
        }

    @app.delete(
        "/api/projects/{project_id}/voiceover",
        dependencies=[Depends(_require_local_trust)],
    )
    def clear_voiceover(project_id: str) -> dict[str, Any]:
        proj = director.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Progetto non trovato")
        director.voice_director.clear_project_voiceover(project_id)
        return {"project_id": project_id, "cleared": True}

    @app.post("/api/projects/{project_id}/produce")
    def produce_project(project_id: str, req: ProduceRequest) -> dict[str, Any]:
        proj = director.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Progetto non trovato")

        # preflight: non si parte con problemi bloccanti già rilevabili
        preflight = director.preview_readiness(project_id)
        blocking = [
            check for check in preflight["checks"] if check["blocking"] and not check["ok"]
        ]
        if blocking and not req.force:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Produzione non avviata: mancano requisiti bloccanti. Puoi forzare l'avvio.",
                    "blocking": [
                        {"id": c["id"], "label": c["label"], "detail": c["detail"]} for c in blocking
                    ],
                    "warnings": [
                        {"id": c["id"], "label": c["label"], "detail": c["detail"]}
                        for c in preflight["checks"]
                        if not c["ok"] and not c["blocking"]
                    ],
                    "preview_note": preflight.get("preview_note"),
                },
            )

        try:
            job = director.create_job(project_id, "full_production")
        except RuntimeError as exc:
            # già in produzione: nessun rendering duplicato
            raise HTTPException(status_code=409, detail=str(exc))
        if req.sync:
            return director.run_production_pipeline(
                project_id=project_id,
                job_id=job["id"],
                include_subtitles=req.include_subtitles,
                include_no_subtitles_variant=req.include_no_subtitles_variant,
                include_no_music_variant=req.include_no_music_variant,
                explicit_paid_authorization=req.explicit_paid_authorization,
            )
        t = threading.Thread(
            target=director.run_production_pipeline,
            kwargs={
                "project_id": project_id,
                "job_id": job["id"],
                "include_subtitles": req.include_subtitles,
                "include_no_subtitles_variant": req.include_no_subtitles_variant,
                "include_no_music_variant": req.include_no_music_variant,
                "explicit_paid_authorization": req.explicit_paid_authorization,
            },
            daemon=True,
        )
        t.start()
        return {"project": proj, "job": job}

    @app.post("/api/projects/{project_id}/revision/preview")
    def preview_revision(project_id: str, req: RevisionRequest) -> dict[str, Any]:
        proj = director.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Progetto non trovato")
        scenes = [StoryboardScene(**s) for s in proj["storyboard"]]
        prop = director.revision_engine.preview_revision(
            req.instruction, scenes, proj.get("audio_plan") or {}
        )
        return prop.model_dump()

    @app.post("/api/projects/{project_id}/revision/apply")
    def apply_revision(project_id: str, req: RevisionRequest) -> dict[str, Any]:
        proj = director.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Progetto non trovato")
        if req.sync:
            return director.apply_nl_revision_and_rerender(
                project_id, req.instruction, req.explicit_paid_authorization
            )
        # Apply storyboard diff immediately and run selective re-render in background
        scenes = [StoryboardScene(**s) for s in proj["storyboard"]]
        new_scenes, new_audio, prop = director.revision_engine.apply_revision(
            req.instruction, scenes, proj.get("audio_plan") or {}
        )
        with db.session() as conn:
            conn.execute(
                "UPDATE projects SET storyboard_json = ?, audio_plan_json = ?, updated_at = ? WHERE id = ?",
                (
                    json.dumps([s.model_dump() for s in new_scenes], ensure_ascii=False),
                    json.dumps(new_audio, ensure_ascii=False),
                    utcnow_iso(),
                    project_id,
                ),
            )
        director.save_project_snapshot(
            project_id, f"Revisione selettiva: {req.instruction}", "RevisionEngine"
        )
        job = director.create_job(project_id, "selective_revision")
        t = threading.Thread(
            target=director.run_production_pipeline,
            kwargs={
                "project_id": project_id,
                "job_id": job["id"],
                "explicit_paid_authorization": req.explicit_paid_authorization,
            },
            daemon=True,
        )
        t.start()
        return {
            "project": director.get_project(project_id),
            "job": job,
            "revision_proposal": prop.model_dump(),
        }

    @app.get("/api/projects/{project_id}/versions")
    def project_versions(project_id: str) -> list[dict[str, Any]]:
        return director.get_project_versions(project_id)

    @app.post("/api/projects/{project_id}/versions/{version}/restore")
    def restore_version(project_id: str, version: int) -> dict[str, Any]:
        return director.restore_project_version(project_id, version)

    @app.post("/api/projects/{project_id}/export-to", dependencies=[Depends(_require_local_trust)])
    def export_project_to_folder(project_id: str, req: ProjectExportRequest) -> dict[str, Any]:
        """Copia il pacchetto completo del Reel (MP4, cover, caption, report, progetto) in una cartella scelta."""
        try:
            return director.export_project_bundle(
                project_id, req.destination, archive=False, folder_name=req.folder_name
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except OSError as exc:
            raise HTTPException(status_code=400, detail=f"Impossibile scrivere nella cartella indicata: {exc}")

    @app.post("/api/projects/{project_id}/archive", dependencies=[Depends(_require_local_trust)])
    def archive_project(project_id: str, req: ProjectExportRequest) -> dict[str, Any]:
        """Esporta in locale e archivia il progetto (resta ripristinabile, sparisce dai progetti attivi)."""
        try:
            return director.export_project_bundle(
                project_id, req.destination, archive=True, folder_name=req.folder_name
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except OSError as exc:
            raise HTTPException(status_code=400, detail=f"Impossibile scrivere nella cartella indicata: {exc}")

    @app.post("/api/projects/{project_id}/unarchive", dependencies=[Depends(_require_local_trust)])
    def unarchive_project(project_id: str) -> dict[str, Any]:
        try:
            return director.unarchive_project(project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.delete("/api/projects/{project_id}", dependencies=[Depends(_require_local_trust)])
    def delete_project(project_id: str) -> dict[str, Any]:
        """Mette il progetto nel **cestino** (3.7.3, C9): niente viene distrutto.

        L'eliminazione definitiva ha un endpoint separato e chiede la conferma
        esplicita del titolo: `DELETE .../definitivo?conferma=<titolo>`.
        """
        if director.has_active_job(project_id):
            raise HTTPException(
                status_code=409, detail="Job in corso su questo progetto: attendi o annulla prima di eliminarlo."
            )
        try:
            return director.cestina_progetto(project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.get("/api/cestino")
    def elenco_cestino() -> list[dict[str, Any]]:
        """I progetti eliminati, con quello che resta recuperabile."""
        return director.elenco_cestino()

    @app.post("/api/cestino/{project_id}/ripristina", dependencies=[Depends(_require_local_trust)])
    def ripristina_dal_cestino(project_id: str) -> dict[str, Any]:
        try:
            return director.ripristina_progetto(project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except FileExistsError as exc:
            raise HTTPException(status_code=409, detail=str(exc))

    @app.delete("/api/cestino/{project_id}", dependencies=[Depends(_require_local_trust)])
    def svuota_dal_cestino(project_id: str, conferma: str = Query("", description="il titolo esatto del progetto")) -> dict[str, Any]:
        """Eliminazione definitiva: richiede la conferma esplicita del titolo."""
        try:
            return director.svuota_cestino(project_id, conferma=conferma)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except PermissionError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc))

    @app.get("/api/projects/{project_id}/render-state")
    def render_state(project_id: str) -> dict[str, Any]:
        """Il video del progetto è aggiornato o obsoleto (3.7.3, C8)?"""
        proj = director.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Progetto non trovato")
        from kora_studio.agents import preferenze as _preferenze
        from kora_studio.agents import render_state as _stato

        cartella = Path(PROJECTS_DIR) / project_id
        stato_render = _stato.stato(proj, cartella)
        decisioni = _preferenze.risolvi(proj)
        stato_render["preferenze"] = {
            "voce": decisioni["voce"]["abilitata"],
            "firma": decisioni["firma"]["abilitata"],
            "testi_da": decisioni["testi"]["da"],
            "scene_con_override": decisioni["testi"]["override_scene"],
            "impronta": decisioni["impronta"],
            "conflitti": decisioni["conflitti"],
        }
        return stato_render

    @app.post("/api/projects/{project_id}/duplica", dependencies=[Depends(_require_local_trust)])
    def duplica_progetto(project_id: str) -> dict[str, Any]:
        """Una copia indipendente: stessa timeline, nuova identità, nessun file condiviso."""
        try:
            return director.duplica_progetto(project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.get("/api/projects/{project_id}/versions/{version}/confronto")
    def confronto_versioni(project_id: str, version: int, con: Optional[int] = Query(None)) -> dict[str, Any]:
        """Confronto leggibile fra una revisione e un'altra (o con lo stato attuale)."""
        try:
            return director.confronta_versioni(project_id, version, con)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    # -------------------------------------------------------- 3.7.4 revisioni
    def _stato_export(stato: dict[str, Any], integrata: bool) -> str:
        """`valido` · `storico` · `non_verificabile` · `assente` — quattro cose diverse.

        * ``valido`` — il file corrisponde al progetto di adesso (manifest fresco e integro);
        * ``storico`` — il manifest è integro ma il progetto è cambiato: il file resta
          la prova di com'era, e non si riscrive;
        * ``non_verificabile`` — il manifest c'è ma non regge (modificato, asset sparito);
        * ``assente`` — nessun manifest: non si presume nulla.
        """
        if not integrata:
            return "non_verificabile"
        return "valido" if str(stato.get("stato")) == "fresco" else "storico"

    def _spiegazione_revisioni(
        *,
        corrente: Any,
        generazione: Any,
        export: Any,
        stato: str,
        integrata: bool,
        manifest_presente: bool,
    ) -> dict[str, Any]:
        """Le tre revisioni spiegate: che cosa sono, e perché possono essere diverse.

        3.7.5.3 — il pannello mostrava tre numeri senza dire quale fosse il progetto,
        quale il video e quale il file esportato. Un numero più vecchio non è un
        errore: è la storia, e va letta come tale.
        """
        def _frase(valore: Any) -> str:
            return f"revisione {valore}" if valore is not None else "revisione non dichiarata"

        testo_corrente = (
            f"il progetto è alla {_frase(corrente)}: è quella che vedi nello storyboard"
            if corrente is not None
            else "il progetto non dichiara una revisione corrente"
        )
        testo_generazione = (
            f"il video è stato generato alla {_frase(generazione)}"
            if generazione is not None
            else "il video non dichiara la revisione di generazione: non è verificabile quando è stato prodotto"
        )
        testo_export = (
            f"il file esportato contiene la {_frase(export)}"
            if export is not None
            else "nessun export registrato per questo progetto"
        )
        regola = (
            "tre numeri diversi non sono un difetto: il progetto può essere cambiato "
            "dopo il video, e il video dopo l'export. Il pannello dice quale dei tre "
            "stai guardando, e il manifest dice se il file è ancora fresco."
        )
        obsoleto = False
        motivo = ""
        if export is not None and corrente is not None and export != corrente:
            obsoleto = True
            motivo = (
                f"l'export è alla revisione {export}, il progetto alla {corrente}: "
                "il file è storia, non lo stato attuale"
            )
        elif generazione is not None and corrente is not None and generazione != corrente:
            obsoleto = True
            motivo = (
                f"il video è alla revisione {generazione}, il progetto alla {corrente}: "
                "il video non contiene le ultime modifiche"
            )
        elif stato == "sconosciuto" and manifest_presente:
            obsoleto = True
            motivo = "il manifest non basta a dire se il file è aggiornato: impronta del render assente"
        elif not integrata and manifest_presente:
            obsoleto = True
            motivo = "il manifest non è integro: il file non è verificabile"
        return {
            "corrente": testo_corrente,
            "generazione": testo_generazione,
            "export": testo_export,
            "regola": regola,
            "obsoleto": obsoleto,
            "motivo": motivo,
        }

    def _revisioni_export(
        project_id: str, proj: dict[str, Any], stato_render: dict[str, Any]
    ) -> dict[str, Any]:
        """Le tre revisioni dell'export e se il file è ancora «fresco» (A.4).

        Legge il manifest canonico scritto dal render (`manifest_core.json`); se non
        c'è, ricade sulla scheda dell'export dichiarando che il manifest manca. Non
        rigenera nulla e non crea revisioni.
        """
        from kora_studio.config import EXPORTS_DIR as _exports

        cartella = Path(_exports) / project_id
        corrente = proj.get("current_version")
        generazione = stato_render.get("revisione_video")
        base = {
            "corrente": corrente,
            "generazione": generazione,
            "export": None,
            "distinte": False,
            "stato": "sconosciuto",
            "manifest": None,
            "verificato": False,
            "nota": "nessun export registrato per questo progetto",
            # 3.7.5.3 — senza manifest lo stato dell'export è `assente`, non «valido»
            "stato_export": "assente",
            "spiegazione": _spiegazione_revisioni(
                corrente=corrente,
                generazione=generazione,
                export=None,
                stato="sconosciuto",
                integrata=False,
                manifest_presente=False,
            ),
        }
        manifest_path = cartella / "manifest_core.json"
        if not manifest_path.is_file():
            return base
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as errore:
            return {**base, "manifest": str(manifest_path), "nota": f"manifest illeggibile: {errore}"}
        from kora_studio.core import manifest_export as _manifest

        stato = _manifest.stato(manifest, stato_render.get("impronta_video"))
        revisioni = manifest.get("revisioni") or {}
        return {
            "corrente": corrente,
            "generazione": revisioni.get("generazione") or generazione,
            "export": revisioni.get("export"),
            "distinte": bool(manifest.get("revisioni_distinte")),
            "stato": stato.get("stato"),
            "motivo": stato.get("motivo"),
            "integro": stato.get("integro"),
            "manifest": str(manifest_path),
            "impronta_render": manifest.get("impronta_render"),
            "impronta_snapshot": manifest.get("impronta_snapshot"),
            "verificato": True,
            "nota": "manifest canonico kora-export-manifest/1",
            "stato_export": _stato_export(stato, bool(stato.get("integro"))),
            "spiegazione": _spiegazione_revisioni(
                corrente=corrente,
                generazione=revisioni.get("generazione") or generazione,
                export=revisioni.get("export"),
                stato=str(stato.get("stato")),
                integrata=bool(stato.get("integro")),
                manifest_presente=True,
            ),
        }

    @app.get("/api/projects/{project_id}/revisioni")
    def revisioni_progetto(project_id: str) -> dict[str, Any]:
        """Un solo posto per le domande che ci si fa davanti a un Reel (3.7.4).

        • il video è aggiornato o obsoleto, e perché;
        • quale revisione contiene il video, e quale revisione è il progetto;
        • quali esportazioni sono conservate in `storico/`, con data e revisione;
        • si può rigenerare adesso?
        """
        proj = director.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Progetto non trovato")
        from kora_studio.agents import render_state as _stato

        cartella = Path(director.project_dir_for(project_id))
        stato_render = _stato.stato(proj, cartella)

        versioni = []
        try:
            for riga in director.get_project_versions(project_id):
                versioni.append(
                    {
                        "id": riga.get("id"),
                        "version": riga.get("version"),
                        "summary": riga.get("summary"),
                        "agent_name": riga.get("agent_name"),
                        "created_at": riga.get("created_at"),
                    }
                )
        except Exception:
            versioni = []

        from kora_studio.config import EXPORTS_DIR as _exports

        esportazioni = []
        for cartella_export in sorted(Path(_exports).glob(f"{project_id}*")):
            if not cartella_export.is_dir():
                continue
            corrente = cartella_export / f"{project_id}_reel_final.mp4"
            scheda = cartella_export / f"{project_id}_reel_final.revisione.json"
            dichiarata: dict[str, Any] = {}
            if scheda.is_file():
                try:
                    dichiarata = json.loads(scheda.read_text(encoding="utf-8"))
                except Exception:
                    dichiarata = {}
            storico = []
            for vecchio in sorted((cartella_export / "storico").glob("*_reel_final*"), reverse=True):
                if vecchio.suffix.lower() != ".mp4":
                    continue
                # 3.7.4.3 — ogni copia in archivio porta con sé la sua scheda:
                # prima il pannello mostrava solo il nome del file, e `_revnd_…`
                # non diceva né quale revisione né quando fosse stata archiviata.
                scheda_vecchia = vecchio.with_suffix(".revisione.json")
                dichiarata_vecchia: dict[str, Any] = {}
                if scheda_vecchia.is_file():
                    try:
                        dichiarata_vecchia = json.loads(
                            scheda_vecchia.read_text(encoding="utf-8")
                        )
                    except Exception:
                        dichiarata_vecchia = {}
                storico.append(
                    {
                        "file": str(vecchio),
                        "nome": vecchio.name,
                        "bytes": vecchio.stat().st_size,
                        "quando": vecchio.stat().st_mtime,
                        "revisione": dichiarata_vecchia.get("revisione"),
                        "esportato_il": dichiarata_vecchia.get("esportato_il"),
                        "archiviato_il": dichiarata_vecchia.get("archiviato_il"),
                        "sha256": dichiarata_vecchia.get("sha256"),
                        "scheda": str(scheda_vecchia) if scheda_vecchia.is_file() else None,
                    }
                )
            esportazioni.append(
                {
                    "cartella": str(cartella_export),
                    "corrente": {
                        "file": str(corrente),
                        "esiste": corrente.is_file(),
                        "bytes": corrente.stat().st_size if corrente.is_file() else 0,
                        "revisione": dichiarata.get("revisione"),
                        "impronta": dichiarata.get("impronta"),
                        "quando": dichiarata.get("quando"),
                    },
                    "archivio": storico,
                }
            )

        puo_rigenerare = bool(proj.get("storyboard"))
        # 3.7.4.3 — le preferenze che hanno prodotto il video, con la loro
        # provenienza: voce, firma, testi. Il pannello le mostra accanto allo stato
        # del render, così «perché la firma non c'è?» ha una risposta leggibile.
        from kora_studio.agents import preferenze as _preferenze

        decisioni = _preferenze.risolvi(proj)
        return {
            "ok": True,
            "project_id": project_id,
            "render": stato_render,
            "preferenze": {
                "voce": {
                    "abilitata": decisioni["voce"]["abilitata"],
                    "da": decisioni["voce"]["da"],
                },
                "firma": {
                    "abilitata": decisioni["firma"]["abilitata"],
                    "da": decisioni["firma"]["da"],
                    "motivo": decisioni["firma"]["motivo"],
                    "indipendente_dalla_voce": decisioni["firma"]["indipendente_dalla_voce"],
                },
                "testi": {
                    "da": decisioni["testi"]["da"],
                    "contrasto_automatico": decisioni["testi"]["contrasto_automatico"],
                    "rapporto_minimo": decisioni["testi"]["rapporto_minimo"],
                    "scene_con_override": decisioni["testi"]["override_scene"],
                },
                "conflitti": decisioni["conflitti"],
                "impronta": decisioni["impronta"],
            },
            "video": {
                "revisione": stato_render.get("revisione_video"),
                "revisione_progetto": proj.get("current_version"),
                "aggiornato": stato_render.get("aggiornato"),
                # 3.7.4.3 — senza l'impronta il pannello non poteva dire *quale*
                # configurazione contiene il video che sta mostrando
                "impronta": stato_render.get("impronta_video"),
                "impronta_attesa": stato_render.get("impronta_attesa"),
                "mp4_sha256": stato_render.get("mp4_sha256"),
                "stato": stato_render.get("stato"),
                "messaggio": stato_render.get("messaggio"),
            },
            "versione_corrente": proj.get("current_version"),
            # 3.7.5.3 (A.4) — le tre revisioni, separate: quella del progetto, quella
            # con cui è stato generato il video e quella congelata nell'export. Senza
            # questa distinzione l'utente crede di guardare il file che ha esportato.
            "revisioni_export": _revisioni_export(project_id, proj, stato_render),
            "versioni": versioni,
            "esportazioni": esportazioni,
            "puo_rigenerare": puo_rigenerare,
            "motivo_blocco": "" if puo_rigenerare else "il progetto non ha ancora uno storyboard",
            "nota": "il video attuale resta in archivio finché un nuovo render non riesce: ogni esportazione porta con sé la revisione",
        }

    # ------------------------------------------------------ 3.7.4 Voice Director
    def _voce_senza_reel(project_id: str, motivo: str) -> dict[str, Any]:
        """La risposta giusta per un progetto che non ha ancora un Reel.

        3.7.4 — un progetto appena creato non ha storyboard: prima l'endpoint
        sollevava un ValueError e il pannello mostrava un errore 500. Il Voice
        Director si usa **dopo** la produzione del Reel, quindi la risposta è
        ordinaria e dice cosa manca (e la firma si legge lo stesso).
        """
        from kora_studio.agents import sonic_signature

        asset = sonic_signature.asset_attuale() or {}
        return {
            "ok": False,
            "project_id": project_id,
            "motivo": motivo,
            "serve_reel": True,
            "configurazione": {
                "profilo": "brando",
                "velocita": 0.98,
                "emozione": "",
                "pausa_prima_scena_sec": 0.0,
                "pausa_dopo_scena_sec": 0.0,
                "pronuncia": {},
            },
            "segmenti": [],
            "traccia": {"file": "", "esiste": False, "durata_sec": None, "sha256": None},
            "profilo": {"scelto": "brando", "disponibili": []},
            "motore": {
                "cartesia_pronta": False,
                "motivo": "la voce narrante si dirige dopo aver prodotto il Reel",
                "modello": "",
            },
            "firma": {
                "esiste": bool(asset.get("file")),
                "file": asset.get("file"),
                "approvato": bool(asset.get("approvato")),
                "durata_sec": asset.get("durata_sec"),
                "impronta": asset.get("impronta"),
                "impronta_approvata": "e55e558908a6f07250d065ee52a24dba",
                "testo": asset.get("testo") or sonic_signature.TESTO_FIRMA,
                "nota": "la firma è un asset approvato: non dipende dal voiceover e non si rigenera",
            },
            "totale": {
                "segmenti": 0,
                "con_testo": 0,
                "con_voce": 0,
                "varianti": 0,
                "caratteri_da_sintetizzare": 0,
            },
            "nota": "progetta e produci il Reel: poi qui compaiono i segmenti da dirigere",
        }

    @app.get("/api/projects/{project_id}/voce")
    def voce_stato(project_id: str) -> dict[str, Any]:
        """Voice Director: segmenti, regia, profili, firma (indipendente)."""
        from kora_studio.agents import voce_diretta as _voce

        try:
            return _voce.stato(director, project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            return _voce_senza_reel(project_id, str(exc) or "storyboard assente")

    @app.put("/api/projects/{project_id}/voce", dependencies=[Depends(_require_local_trust)])
    def voce_salva(project_id: str, req: dict[str, Any]) -> dict[str, Any]:
        """Regia e testi: nessuna sintesi, nessun costo."""
        from kora_studio.agents import voce_diretta as _voce

        try:
            esito = _voce.salva(
                director, project_id, req, motivo=str(req.get("motivo") or "Voice Director")
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            return {"ok": False, "motivo": str(exc), "serve_reel": True}
        esito["stato"] = _voce.stato(director, project_id)
        return esito

    @app.post(
        "/api/projects/{project_id}/voce/ripristina",
        dependencies=[Depends(_require_local_trust)],
    )
    def voce_ripristina(project_id: str) -> dict[str, Any]:
        from kora_studio.agents import voce_diretta as _voce

        try:
            esito = _voce.ripristina(director, project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        esito["stato"] = _voce.stato(director, project_id)
        return esito

    @app.post(
        "/api/projects/{project_id}/voce/segmento/{numero}/rigenera",
        dependencies=[Depends(_require_local_trust)],
    )
    def voce_rigenera(project_id: str, numero: int, req: dict[str, Any]) -> dict[str, Any]:
        """Rigenerazione di **un** segmento. Senza `conferma: true` non chiama nessuno."""
        from kora_studio.agents import voce_diretta as _voce

        try:
            esito = _voce.rigenera_segmento(
                director,
                project_id,
                numero,
                conferma=bool(req.get("conferma")),
                testo=req.get("testo"),
                profilo=req.get("profilo"),
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        if esito.get("ok"):
            esito["stato"] = _voce.stato(director, project_id)
        return esito

    @app.get("/api/projects/{project_id}/voce/confronto")
    def voce_confronto(project_id: str) -> dict[str, Any]:
        from kora_studio.agents import voce_diretta as _voce

        try:
            return _voce.confronto(director, project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post(
        "/api/projects/{project_id}/voce/variante", dependencies=[Depends(_require_local_trust)]
    )
    def voce_variante(project_id: str, req: dict[str, Any]) -> dict[str, Any]:
        """Sceglie una variante già esistente: nessuna sintesi."""
        from kora_studio.agents import voce_diretta as _voce

        try:
            esito = _voce.scegli_variante(
                director, project_id, int(req.get("scene_number") or 0), str(req.get("file") or "")
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        if not esito.get("ok") and esito.get("motivo"):
            raise HTTPException(status_code=400, detail=esito["motivo"])
        return esito

    @app.get("/api/projects/{project_id}/voce/ascolto")
    def voce_ascolto(project_id: str) -> FileResponse:
        """La voce del progetto così com'è composta adesso."""
        from kora_studio.agents import voce_diretta as _voce

        stato_voce = _voce.stato(director, project_id)
        traccia = (stato_voce.get("traccia") or {})
        if not traccia.get("esiste"):
            raise HTTPException(
                status_code=404,
                detail="la voce del progetto non è ancora stata composta: rigenera almeno una scena",
            )
        return FileResponse(
            Path(traccia["file"]),
            media_type="audio/mpeg",
            headers={
                "Content-Disposition": 'inline; filename="voce_progetto.mp3"',
                "Cache-Control": "no-store, max-age=0",
                "X-Kora-Sha256": str(traccia.get("sha256") or ""),
            },
        )

    @app.post(
        "/api/projects/{project_id}/voce/importa", dependencies=[Depends(_require_local_trust)]
    )
    def voce_importa(project_id: str, req: dict[str, Any]) -> dict[str, Any]:
        """Importa un MP3 fatto altrove come voce del progetto."""
        from kora_studio.agents import voce_diretta as _voce

        try:
            esito = _voce.importa_audio(
                director, project_id, str(req.get("percorso") or ""), str(req.get("testo") or "")
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        if not esito.get("ok"):
            raise HTTPException(status_code=400, detail=esito.get("motivo") or "import non riuscito")
        esito["stato"] = _voce.stato(director, project_id)
        return esito

    # ------------------------------------------------------------ 3.7.4 mixer
    @app.get("/api/projects/{project_id}/mixer")
    def mixer_stato(project_id: str) -> dict[str, Any]:
        """Le cinque tracce del progetto, con volumi, muti, dissolvenze e stato."""
        from kora_studio.agents import mixer as _mixer

        try:
            return _mixer.stato(director, project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.put("/api/projects/{project_id}/mixer", dependencies=[Depends(_require_local_trust)])
    def mixer_salva(project_id: str, req: dict[str, Any]) -> dict[str, Any]:
        """Salva solo le tracce dichiarate; la versione precedente resta in `mixer_undo`."""
        from kora_studio.agents import mixer as _mixer

        try:
            esito = _mixer.salva(
                director, project_id, req, motivo=str(req.get("motivo") or "Mixer: modifiche")
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        esito["stato"] = _mixer.stato(director, project_id)
        return esito

    @app.post(
        "/api/projects/{project_id}/mixer/ripristina",
        dependencies=[Depends(_require_local_trust)],
    )
    def mixer_ripristina(project_id: str) -> dict[str, Any]:
        from kora_studio.agents import mixer as _mixer

        try:
            esito = _mixer.ripristina(director, project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        esito["stato"] = _mixer.stato(director, project_id)
        return esito

    # ----------------------------------------------------- 3.7.5.2 firma (progetto)
    @app.get("/api/projects/{project_id}/firma")
    def firma_del_progetto(project_id: str) -> dict[str, Any]:
        """La decisione sulla firma **di questo Reel**, con provenienza e motivo."""
        from kora_studio.agents import firma as _firma
        from kora_studio.agents import signature_library

        progetto = director.get_project(project_id)
        if not progetto:
            raise HTTPException(status_code=404, detail="Progetto non trovato")
        decisione = _firma.decisione(progetto)
        return {
            **decisione,
            "progetto": {"id": project_id, "titolo": progetto.get("title")},
            "impostazioni": _firma.impostazioni(),
            "libreria": signature_library.elenca(),
            "comandi": ["attiva", "disattivata", "non_specificata"],
            "ascolto": f"/api/projects/{project_id}/mixer/firma/ascolto",
            "nota": "cambiare lo stato non sintetizza nulla: si riusa l'asset approvato (0 chiamate)",
        }

    @app.patch(
        "/api/projects/{project_id}/firma",
        dependencies=[Depends(_require_local_trust)],
    )
    def firma_imposta(project_id: str, req: dict[str, Any]) -> dict[str, Any]:
        """Accende, spegne o riporta alla predefinita la firma del singolo Reel."""
        from kora_studio.agents import firma as _firma
        from kora_studio.agents import mixer as _mixer

        richiesta = req or {}
        stato = str(richiesta.get("stato") or richiesta.get("abilitata") or "").strip()
        if stato.lower() in ("true", "1"):
            stato = "attiva"
        elif stato.lower() in ("false", "0"):
            stato = "disattivata"
        esito = _mixer.imposta_firma(
            director,
            project_id,
            stato=stato,
            motivo=str(richiesta.get("motivo") or ""),
        )
        if not esito.get("ok"):
            raise HTTPException(status_code=400, detail=esito.get("motivo") or "stato non valido")
        esito["stato_progetto"] = _firma.stato_breve(
            director.get_project(project_id) or {}
        )
        esito["mixer"] = _mixer.stato(director, project_id)
        return esito

    @app.get("/api/projects/{project_id}/mixer/{traccia}/ascolto")
    def mixer_ascolto(project_id: str, traccia: str) -> FileResponse:
        """Ascolto **separato** di una traccia: è l'unico modo per dire «ecco cosa c'è sotto»."""
        from kora_studio.agents import mixer as _mixer

        esito = _mixer.ascolto(director, project_id, traccia)
        if not esito.get("ok"):
            raise HTTPException(status_code=404, detail=esito.get("motivo") or "traccia non disponibile")
        file = Path(esito["file"])
        return FileResponse(
            file,
            media_type="audio/mpeg",
            headers={
                "Content-Disposition": f'inline; filename="ascolto_{traccia}.mp3"',
                "Cache-Control": "no-store, max-age=0",
                "X-Kora-Volume": str(esito.get("volume")),
            },
        )

    @app.get("/api/projects/{project_id}/video")
    def stream_project_video(project_id: str) -> FileResponse:
        proj = director.get_project(project_id)
        if not proj or not proj.get("output_video_path"):
            raise HTTPException(status_code=404, detail="Video non ancora renderizzato")
        p = _safe_workspace_file(Path(proj["output_video_path"]))
        return FileResponse(p, media_type="video/mp4", filename=p.name)

    # ---- Cinematic Preview (v2.8) ---------------------------------------

    @app.post("/api/projects/{project_id}/preview", dependencies=[Depends(_require_local_trust)])
    def project_preview(project_id: str, force: bool = Query(False)) -> dict[str, Any]:
        try:
            return director.render_preview(project_id, force=force)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:  # ffmpeg, font, file mancante: motivo esplicito
            import re as _re

            exit_code = None
            match = _re.search(r"Errore FFmpeg \((\d+)\)", str(exc))
            if match:
                exit_code = match.group(1)
            _log_error(
                exc,
                f"preview:{project_id}",
                extra={
                    "fase": "render_anteprima",
                    "exit_code": exit_code,
                    "scene": (getattr(exc, "scene_number", None) or ""),
                    "risorsa": (getattr(exc, "resource", None) or ""),
                },
            )
            hint = ""
            if "FFmpeg" in str(exc) or isinstance(exc, FileNotFoundError):
                hint = " — FFmpeg non è raggiungibile dal processo KORA: verifica con `which ffmpeg` e riavvia."
            detail = f"{type(exc).__name__}: {str(exc)[:900]}{hint}"
            raise HTTPException(status_code=500, detail=detail) from exc

    def _preview_dir(project_id: str) -> Path:
        from kora_studio.config import PROJECTS_DIR as _projects_dir

        return _projects_dir / project_id / "preview"

    @app.post("/api/projects/{project_id}/scenes/{scene_number}/preview")
    def project_scene_preview(project_id: str, scene_number: int) -> dict[str, Any]:
        """Anteprima a bassa risoluzione della sola scena indicata (cache + revisione)."""
        return _v35(lambda: director.render_scene_preview(project_id, scene_number))

    @app.get("/api/projects/{project_id}/scenes/{scene_number}/preview/video")
    def project_scene_preview_video(project_id: str, scene_number: int) -> FileResponse:
        from pathlib import Path as _Path

        info = _v35(lambda: director.render_scene_preview(project_id, scene_number))
        clip = _Path(str(info.get("clip") or ""))
        if not clip.is_file():
            raise HTTPException(status_code=404, detail="Anteprima della scena non disponibile")
        return FileResponse(clip, media_type="video/mp4", filename=clip.name)

    @app.get("/api/projects/{project_id}/preview")
    def project_preview_manifest(project_id: str) -> dict[str, Any]:
        manifest_path = _preview_dir(project_id) / "preview_manifest.json"
        if not manifest_path.is_file():
            raise HTTPException(status_code=404, detail="Nessuna anteprima disponibile per questo progetto")
        return json.loads(manifest_path.read_text(encoding="utf-8"))

    @app.get("/api/projects/{project_id}/preview/video")
    def project_preview_video(project_id: str) -> FileResponse:
        manifest_path = _preview_dir(project_id) / "preview_manifest.json"
        if not manifest_path.is_file():
            raise HTTPException(status_code=404, detail="Nessuna anteprima disponibile")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        path = Path(manifest.get("preview_mp4") or "")
        if not path.is_file():
            raise HTTPException(status_code=404, detail="File di anteprima mancante")
        return FileResponse(_safe_workspace_file(path), media_type="video/mp4", filename=path.name)

    @app.get("/api/projects/{project_id}/preview/scene/{scene_number}/thumb/{kind}")
    def project_preview_thumb(project_id: str, scene_number: int, kind: str) -> FileResponse:
        manifest_path = _preview_dir(project_id) / "preview_manifest.json"
        if not manifest_path.is_file():
            raise HTTPException(status_code=404, detail="Nessuna anteprima disponibile")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        card = next((c for c in manifest.get("cards", []) if c.get("scene_number") == scene_number), None)
        if not card:
            raise HTTPException(status_code=404, detail="Scena non presente nell'anteprima")
        key = "thumbnail_source" if kind == "source" else "thumbnail_derived"
        path = Path(card.get(key) or "")
        if not path.is_file():
            raise HTTPException(status_code=404, detail="Miniatura non disponibile")
        return FileResponse(_safe_workspace_file(path), media_type="image/png")

    # ---- KORA Typography Studio (v3.7.2) --------------------------------
    # Il pannello e il render condividono lo stesso motore: questi endpoint non
    # ricostruiscono lo stile, lo leggono e lo scrivono in `preferences_json`.
    @app.get("/api/tipografia/preset")
    def tipografia_preset_elenco() -> dict[str, Any]:
        return {"ok": True, "preset": typography.elenco_preset(), "stili_ruolo": typography.STILI_RUOLO}

    @app.post("/api/tipografia/preset", dependencies=[Depends(_require_local_trust)])
    def tipografia_preset_salva(req: TipografiaPresetRequest) -> dict[str, Any]:
        try:
            return {"ok": True, **typography_studio.salva_preset(req.model_dump())}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/api/tipografia/preset/{nome}", dependencies=[Depends(_require_local_trust)])
    def tipografia_preset_elimina(nome: str) -> dict[str, Any]:
        return typography_studio.elimina_preset(nome)

    @app.get("/api/tipografia/{project_id}", dependencies=[Depends(_require_local_trust)])
    def tipografia_stato(project_id: str) -> dict[str, Any]:
        try:
            return {"ok": True, **typography_studio.stato(director, project_id)}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc

    @app.put("/api/tipografia/{project_id}", dependencies=[Depends(_require_local_trust)])
    def tipografia_salva(project_id: str, req: TipografiaSalvaRequest) -> dict[str, Any]:
        payload = req.model_dump(exclude_none=True)
        try:
            return {"ok": True, **typography_studio.salva(director, project_id, payload)}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/tipografia/{project_id}/anteprima", dependencies=[Depends(_require_local_trust)])
    def tipografia_anteprima(project_id: str, req: TipografiaAnteprimaRequest) -> dict[str, Any]:
        try:
            return typography_studio.anteprima(director, project_id, req.model_dump(exclude_none=True))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc

    @app.post("/api/tipografia/{project_id}/testi", dependencies=[Depends(_require_local_trust)])
    def tipografia_testi(project_id: str, req: TipografiaTestiRequest) -> dict[str, Any]:
        try:
            return typography_studio.aggiorna_testi(director, project_id, req.model_dump(exclude_none=True))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/tipografia/{project_id}/applica", dependencies=[Depends(_require_local_trust)])
    def tipografia_applica(project_id: str, req: TipografiaApplicaRequest) -> dict[str, Any]:
        try:
            return typography_studio.applica(director, project_id, req.model_dump(exclude_none=True))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/tipografia/{project_id}/ripristina", dependencies=[Depends(_require_local_trust)])
    def tipografia_ripristina(project_id: str, req: dict[str, Any]) -> dict[str, Any]:
        try:
            return typography_studio.ripristina(director, project_id, req or {})
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc

    @app.post("/api/tipografia/{project_id}/annulla", dependencies=[Depends(_require_local_trust)])
    def tipografia_annulla(project_id: str) -> dict[str, Any]:
        try:
            return typography_studio.annulla(director, project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc

    @app.get("/api/tipografia/{project_id}/esporta", dependencies=[Depends(_require_local_trust)])
    def tipografia_esporta(project_id: str) -> dict[str, Any]:
        try:
            return {"ok": True, **typography_studio.esporta(director, project_id)}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc

    @app.post("/api/tipografia/{project_id}/importa", dependencies=[Depends(_require_local_trust)])
    def tipografia_importa(project_id: str, req: TipografiaImportaRequest) -> dict[str, Any]:
        try:
            return typography_studio.importa(director, project_id, req.model_dump())
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # ---- Editor delle scene (v3.2): aggiungi/togli/modifica, testo AI, avanzamento
    @app.get("/api/projects/{project_id}/scenes", dependencies=[Depends(_require_local_trust)])
    def project_scenes(project_id: str) -> dict[str, Any]:
        try:
            return director.scene_editor.list_scenes(project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.patch("/api/projects/{project_id}/scenes/{scene_number}", dependencies=[Depends(_require_local_trust)])
    def project_scene_update(project_id: str, scene_number: int, req: SceneUpdateRequest) -> dict[str, Any]:
        patch = req.model_dump(exclude_none=True)
        if not patch:
            raise HTTPException(status_code=400, detail="Nessuna modifica indicata")
        try:
            return director.scene_editor.update_scene(project_id, scene_number, patch)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/projects/{project_id}/media-selection", dependencies=[Depends(_require_local_trust)])
    def project_media_selection(project_id: str) -> dict[str, Any]:
        try:
            return director.media_selection(project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.patch("/api/projects/{project_id}/media-selection", dependencies=[Depends(_require_local_trust)])
    def project_set_media_selection(project_id: str, req: MediaSelectionRequest) -> dict[str, Any]:
        try:
            return director.set_media_selection(
                project_id, req.mode, req.asset_ids, priority=req.priority, note=req.note
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/projects/{project_id}/scenes/{scene_number}/alternatives")
    def project_scene_alternatives(project_id: str, scene_number: int, limit: int = 8) -> dict[str, Any]:
        """Alternative autentiche per una scena: stesso tipo di materiale, escluso quello in uso."""
        scenes = director.scene_editor.list_scenes(project_id).get("scenes") or []
        scene = next((s for s in scenes if int(s.get("scene_number") or 0) == scene_number), None)
        if scene is None:
            raise HTTPException(status_code=404, detail=f"Scena {scene_number} non trovata")
        current = str(scene.get("selected_asset_id") or "")
        current_asset = director.vault.get_asset(current) if current else None
        media_type = (current_asset or {}).get("media_type") or "image"
        items = [
            a
            for a in director.vault.list_assets()
            if a.get("media_type") == media_type and a.get("category") != "Logo" and a.get("id") != current
        ][: max(1, min(limit, 24))]
        alternatives = [
            {
                **a,
                "asset_id": a.get("id"),
                "thumb_url": f"/api/vault/{a.get('id')}/thumb",
                "is_current": False,
                "score": float(a.get("quality_score") or 0.0),
                "reason": f"{a.get('category') or 'archivio'} · {a.get('filename') or a.get('id')}",
            }
            for a in items
        ]
        return {
            "ok": True,
            "scene_number": scene_number,
            "media_type": media_type,
            "current_asset_id": current,
            "current": scene,
            "alternatives": alternatives,
        }

    @app.post("/api/projects/{project_id}/scenes/{scene_number}/media", dependencies=[Depends(_require_local_trust)])
    async def project_scene_media_upload(
        project_id: str,
        scene_number: int,
        file: UploadFile = File(...),
        category: Optional[str] = Form(default=None),
    ) -> dict[str, Any]:
        """Carica un nuovo materiale e lo assegna SUBITO alla scena, senza rigenerare altro."""
        filename = Path(file.filename or "scene.bin").name
        try:
            content = await file.read()
        except Exception as exc:  # pragma: no cover - I/O difensivo
            raise HTTPException(status_code=400, detail=f"Lettura del file non riuscita: {exc}") from exc
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"File troppo grande (> {MAX_UPLOAD_BYTES // (1024 * 1024)} MB)",
            )
        with tempfile.TemporaryDirectory(prefix="kora_scene_") as tmp:
            dest = Path(tmp) / filename
            dest.write_bytes(content)
            try:
                asset = director.vault.ingest_file(
                    dest,
                    origin="upload_utente",
                    category=category or "Materiale scena",
                    original_filename=filename,
                )
            except Exception as exc:
                raise HTTPException(status_code=400, detail=f"Import non riuscito: {exc}") from exc
        if asset.get("media_type") not in ("image", "video"):
            raise HTTPException(status_code=400, detail="Servono una fotografia o un video")
        try:
            result = director.scene_editor.update_scene(project_id, scene_number, {"asset_id": asset["id"]})
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if result.get("blocked"):
            return {
                "ok": False,
                "blocked": True,
                "reason": result.get("reason"),
                "asset": asset,
                "scene": result,
                "scenes": result.get("scenes") or [],
            }
        return {
            "ok": True,
            "asset": asset,
            "scene": result,
            "scenes": result.get("scenes") or [],
            "note": "Materiale sostituito solo in questa scena: voce, copione e altre scene restano intatti.",
        }

    @app.post("/api/projects/{project_id}/scenes", dependencies=[Depends(_require_local_trust)])
    def project_scene_add(project_id: str, req: SceneCreateRequest) -> dict[str, Any]:
        try:
            return director.scene_editor.add_scene(project_id, req.model_dump(exclude_none=True))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/api/projects/{project_id}/scenes/{scene_number}", dependencies=[Depends(_require_local_trust)])
    def project_scene_delete(project_id: str, scene_number: int) -> dict[str, Any]:
        try:
            return director.scene_editor.remove_scene(project_id, scene_number)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/asr/status")
    def asr_status() -> dict[str, Any]:
        from kora_studio.agents import asr as asr_mod

        return asr_mod.status()

    @app.get("/api/projects/{project_id}/timeline")
    def get_project_timeline(project_id: str) -> dict[str, Any]:
        from kora_studio.agents.audio_timeline import AudioTimelineManager

        proj = director.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Progetto non trovato")
        manager = AudioTimelineManager(
            fps=int(proj.get("fps") or 25), project_dir=director.project_dir_for(project_id)
        )
        timeline = manager.load()
        if not timeline:
            return {
                "project_id": project_id,
                "timeline": None,
                "issues": [],
                "message": "Timeline non ancora costruita.",
            }
        total_sec = sum(int(s.get("duration_frames") or 0) for s in proj["storyboard"]) / float(
            proj.get("fps") or 25
        )
        return {
            "project_id": project_id,
            "timeline": timeline,
            "issues": manager.validate(timeline, total_duration_sec=total_sec),
        }

    @app.post(
        "/api/projects/{project_id}/timeline/rebuild",
        dependencies=[Depends(_require_local_trust)],
    )
    def rebuild_project_timeline(project_id: str, req: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        body = req or {}
        try:
            mode = body.get("mode")
            if mode not in (None, "asr", "auto", "script", "estimated"):
                raise HTTPException(status_code=400, detail="Modalità non valida: usa asr, script o estimated.")
            return director.rebuild_audio_timeline(
                project_id,
                script_text=(body.get("script_text") or "").strip() or None,
                use_asr=bool(body.get("use_asr", mode in ("asr", "auto"))),
                asr_level=str(body.get("asr_level") or "bilanciato"),
                mode=mode,
                caption_source=body.get("caption_source"),
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.patch(
        "/api/projects/{project_id}/transcript",
        dependencies=[Depends(_require_local_trust)],
    )
    def patch_project_transcript(project_id: str, req: dict[str, Any]) -> dict[str, Any]:
        from kora_studio.agents.audio_timeline import (
            AudioTimelineManager,
            rebuild_words_from_segments,
        )

        proj = director.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Progetto non trovato")
        project_dir = director.project_dir_for(project_id)
        manager = AudioTimelineManager(fps=int(proj.get("fps") or 25), project_dir=project_dir)
        timeline = manager.load()
        if not timeline:
            raise HTTPException(
                status_code=409,
                detail="Nessuna timeline: ricalcolala prima di correggere il testo.",
            )
        segments = list((timeline.get("transcript") or {}).get("segments") or [])
        edits = {
            str(e.get("segment_uid")): e for e in (req.get("segments") or []) if e.get("segment_uid")
        }
        if not edits:
            raise HTTPException(status_code=400, detail="Nessuna correzione indicata (segment_uid mancante).")
        for seg in segments:
            edit = edits.get(str(seg.get("segment_uid")))
            if not edit:
                continue
            if edit.get("text") is not None:
                seg["text"] = str(edit["text"]).strip()
            if edit.get("locked") is not None:
                seg["locked"] = bool(edit["locked"])
            seg["review_status"] = str(edit.get("review_status") or "edited")
        timeline = rebuild_words_from_segments(timeline, segments=segments)
        manager.save(timeline, project_dir)
        total_sec = sum(int(s.get("duration_frames") or 0) for s in proj["storyboard"]) / float(
            proj.get("fps") or 25
        )
        return {
            "project_id": project_id,
            "transcript": timeline.get("transcript"),
            "caption_cues": timeline.get("caption_cues"),
            "issues": manager.validate(timeline, total_duration_sec=total_sec),
        }

    @app.get("/api/projects/{project_id}/sync/verify")
    @app.post("/api/projects/{project_id}/sync/verify")
    def verify_sync(project_id: str) -> dict[str, Any]:
        """Conflitti reali tra voce, scene e sottotitoli. Nessuna stima spacciata per prova."""
        from kora_studio.agents.audio_timeline import AudioTimelineManager

        proj = director.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Progetto non trovato")
        manager = AudioTimelineManager(
            fps=int(proj.get("fps") or 25), project_dir=director.project_dir_for(project_id)
        )
        timeline = manager.load()
        if not timeline:
            return {
                "project_id": project_id,
                "ok": False,
                "verified": False,
                # 3.6.17 — «timeline_assente» non è un conflitto: è un lavoro
                # che manca. Il pannello lo dice con le sue parole.
                "stato": "timeline_assente",
                "caption_source": director.caption_source_for(project_id),
                "issues": [
                    {
                        "code": "timeline_assente",
                        "severity": "warning",
                        "message": "Timeline assente: ricostruiscila prima di esportare.",
                    }
                ],
            }
        total_sec = sum(int(s.get("duration_frames") or 0) for s in proj["storyboard"]) / float(
            proj.get("fps") or 25
        )
        issues = manager.validate(timeline, total_duration_sec=total_sec)
        transcript = timeline.get("transcript") or {}
        errori = any(i["severity"] == "error" for i in issues)
        return {
            "project_id": project_id,
            "ok": not errori,
            "stato": "conflitti" if errori else "ok",
            "caption_source": director.caption_source_for(project_id),
            "verified": transcript.get("alignment") == "asr" and bool(transcript.get("verified")),
            "alignment": transcript.get("alignment"),
            "verification": transcript.get("verification") or {},
            "mismatches": list(transcript.get("mismatches") or []),
            "words": len(transcript.get("words") or []),
            "cues": len(timeline.get("caption_cues") or []),
            "audio": timeline.get("audio"),
            "issues": issues,
        }

    @app.get("/api/projects/{project_id}/caption-source")
    def get_caption_source(project_id: str) -> dict[str, Any]:
        """3.6.17 — quale testo va nei sottotitoli, come dichiarato dall'utente."""
        if not director.get_project(project_id):
            raise HTTPException(status_code=404, detail="Progetto non trovato")
        return {
            "project_id": project_id,
            "caption_source": director.caption_source_for(project_id),
        }

    @app.put(
        "/api/projects/{project_id}/caption-source",
        dependencies=[Depends(_require_local_trust)],
    )
    def put_caption_source(project_id: str, req: dict[str, Any]) -> dict[str, Any]:
        """Salva «Fedeli alla trascrizione» oppure «Editoriali sintetici».

        Non ricostruisce la timeline e non tocca l'audio: registra soltanto la
        dichiarazione, così il controllo di qualità sa se un sottotitolo diverso
        dal parlato è una scelta o un errore.
        """
        if not director.get_project(project_id):
            raise HTTPException(status_code=404, detail="Progetto non trovato")
        try:
            valore = director.set_caption_source(project_id, req.get("caption_source"))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return {"project_id": project_id, "caption_source": valore, "ok": True}

    @app.post("/api/projects/{project_id}/captions/align", dependencies=[Depends(_require_local_trust)])
    def project_align_captions(project_id: str, payload: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        """3.6.4 — riallinea i sottotitoli al testo della scena (voce = sottotitolo).

        `{"scene_numbers": [2, 3, 5]}` limita l'intervento; senza corpo si allineano
        tutte le scene discordi. La voce registrata non viene toccata: cambia solo
        il testo mostrato, quindi l'anteprima va rigenerata (non l'audio).
        """
        numbers = None
        if payload:
            raw = payload.get("scene_numbers")
            if isinstance(raw, list) and raw:
                try:
                    numbers = [int(n) for n in raw]
                except (TypeError, ValueError):
                    raise HTTPException(status_code=400, detail="scene_numbers non validi") from None
        try:
            return director.scene_editor.align_subtitles(project_id, numbers)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/projects/{project_id}/scenes/{scene_number}/text", dependencies=[Depends(_require_local_trust)])
    def project_scene_text(project_id: str, scene_number: int, req: SceneTextRequest) -> dict[str, Any]:
        """Genera una riga di voice-over coerente con il reel; dichiara la fonte (engine o locale)."""
        try:
            return director.scene_editor.suggest_text(project_id, scene_number, req.instruction)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post(
        "/api/projects/{project_id}/scenes/{scene_number}/text/apply",
        dependencies=[Depends(_require_local_trust)],
    )
    def project_scene_text_apply(project_id: str, scene_number: int, req: SceneTextRequest) -> dict[str, Any]:
        """Applica una proposta (o un testo scritto a mano) dopo la conferma dell'utente."""
        try:
            return director.scene_editor.apply_text(project_id, scene_number, req.instruction, source="utente")
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # ------------------------------------------------------------------ v3.5
    @app.post(
        "/api/projects/{project_id}/scenes/{scene_number}/duplicate",
        dependencies=[Depends(_require_local_trust)],
    )
    def project_scene_duplicate(project_id: str, scene_number: int) -> dict[str, Any]:
        return _v35(lambda: director.scene_editor.duplicate_scene(project_id, scene_number))

    @app.post(
        "/api/projects/{project_id}/scenes/{scene_number}/move",
        dependencies=[Depends(_require_local_trust)],
    )
    def project_scene_move(project_id: str, scene_number: int, req: SceneMoveRequest) -> dict[str, Any]:
        return _v35(lambda: director.scene_editor.move_scene(project_id, scene_number, req.direction))

    @app.post("/api/projects/{project_id}/scenes/reorder", dependencies=[Depends(_require_local_trust)])
    def project_scenes_reorder(project_id: str, req: SceneReorderRequest) -> dict[str, Any]:
        return _v35(lambda: director.scene_editor.reorder(project_id, req.order))

    @app.post(
        "/api/projects/{project_id}/scenes/{scene_number}/locks",
        dependencies=[Depends(_require_local_trust)],
    )
    def project_scene_locks(project_id: str, scene_number: int, req: SceneLocksRequest) -> dict[str, Any]:
        return _v35(lambda: director.scene_editor.set_locks(project_id, scene_number, req.locks))

    @app.post(
        "/api/projects/{project_id}/scenes/{scene_number}/restore-asset",
        dependencies=[Depends(_require_local_trust)],
    )
    def project_scene_restore_asset(project_id: str, scene_number: int) -> dict[str, Any]:
        return _v35(lambda: director.scene_editor.restore_asset(project_id, scene_number))

    @app.get("/api/projects/{project_id}/caption", dependencies=[Depends(_require_local_trust)])
    def project_caption(project_id: str) -> dict[str, Any]:
        return _v35(lambda: {**director.caption_designer.presets(), **director.caption_designer.current(project_id)})

    @app.post("/api/projects/{project_id}/caption/apply", dependencies=[Depends(_require_local_trust)])
    def project_caption_apply(project_id: str, req: CaptionApplyRequest) -> dict[str, Any]:
        return _v35(
            lambda: director.caption_designer.apply(project_id, req.preset, req.overrides, req.scene_number)
        )

    @app.post(
        "/api/projects/{project_id}/scenes/{scene_number}/title",
        dependencies=[Depends(_require_local_trust)],
    )
    def project_scene_title(project_id: str, scene_number: int, req: CaptionTitleRequest) -> dict[str, Any]:
        return _v35(lambda: director.caption_designer.set_title_text(project_id, scene_number, req.text))

    @app.post("/api/projects/{project_id}/script/propose", dependencies=[Depends(_require_local_trust)])
    def project_script_propose(project_id: str, req: ScriptProposeRequest) -> dict[str, Any]:
        return _v35(
            lambda: director.script_director.propose(project_id, req.scope, req.scene_numbers, req.instruction)
        )

    @app.post("/api/projects/{project_id}/script/apply", dependencies=[Depends(_require_local_trust)])
    def project_script_apply(project_id: str, req: ScriptApplyRequest) -> dict[str, Any]:
        return _v35(lambda: director.script_director.apply(project_id, req.proposals, req.scope))

    @app.post("/api/projects/{project_id}/direction/propose", dependencies=[Depends(_require_local_trust)])
    def project_direction_propose(project_id: str, req: DirectionProposeRequest) -> dict[str, Any]:
        return _v35(lambda: director.art_director.propose(project_id, req.instruction))

    @app.post("/api/projects/{project_id}/direction/apply", dependencies=[Depends(_require_local_trust)])
    def project_direction_apply(project_id: str, req: DirectionApplyRequest) -> dict[str, Any]:
        return _v35(lambda: director.art_director.apply(project_id, req.changes))

    @app.get("/api/scene-generator/modes", dependencies=[Depends(_require_local_trust)])
    def scene_generator_modes() -> dict[str, Any]:
        return _v35(lambda: director.scene_generator.modes())

    @app.post("/api/scene-generator/preflight", dependencies=[Depends(_require_local_trust)])
    def scene_generator_preflight(req: SceneGeneratorRequest) -> dict[str, Any]:
        return _v35(lambda: director.scene_generator.preflight(req.mode, req.engine))

    @app.get("/api/projects/{project_id}/scene-generator/history", dependencies=[Depends(_require_local_trust)])
    def scene_generator_history(project_id: str) -> dict[str, Any]:
        return _v35(lambda: director.scene_generator.history(project_id))

    @app.post("/api/projects/{project_id}/scene-generator/generate", dependencies=[Depends(_require_local_trust)])
    def scene_generator_generate(project_id: str, req: SceneGeneratorRequest) -> dict[str, Any]:
        return _v35(
            lambda: director.scene_generator.generate(
                project_id,
                req.scene_number,
                req.mode,
                req.prompt,
                req.reference_asset_id,
                req.duration_sec,
                req.explicit_authorization,
                req.vertical,
            )
        )

    @app.post(
        "/api/projects/{project_id}/scene-generator/{generation_id}/use",
        dependencies=[Depends(_require_local_trust)],
    )
    def scene_generator_use(project_id: str, generation_id: str) -> dict[str, Any]:
        return _v35(lambda: director.scene_generator.use_in_scene(project_id, generation_id))

    @app.post(
        "/api/projects/{project_id}/scene-generator/{generation_id}/discard",
        dependencies=[Depends(_require_local_trust)],
    )
    def scene_generator_discard(project_id: str, generation_id: str) -> dict[str, Any]:
        return _v35(lambda: director.scene_generator.discard(project_id, generation_id))

    @app.post(
        "/api/projects/{project_id}/scene-generator/{generation_id}/save",
        dependencies=[Depends(_require_local_trust)],
    )
    def scene_generator_save(project_id: str, generation_id: str) -> dict[str, Any]:
        return _v35(lambda: director.scene_generator.save_copy(project_id, generation_id))

    @app.get("/api/projects/{project_id}/progress", dependencies=[Depends(_require_local_trust)])
    def project_progress(project_id: str) -> dict[str, Any]:
        try:
            return director.project_progress(project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/projects/{project_id}/readiness", dependencies=[Depends(_require_local_trust)])
    def project_readiness(project_id: str) -> dict[str, Any]:
        """Cosa manca davvero per generare l'anteprima (ffmpeg, materiali, logo)."""
        try:
            return director.preview_readiness(project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/system/diagnostics")
    def system_diagnostics() -> dict[str, Any]:
        """Stato reale dell'ambiente: serve a spiegare un errore 500 senza indovinare."""
        from kora_studio.media_tools import find_ffmpeg, find_ffprobe

        ffmpeg = find_ffmpeg()
        ffprobe = find_ffprobe()
        board = director.ai_engine.status_board(refresh=False)
        return {
            "ffmpeg": {"path": ffmpeg, "ok": bool(ffmpeg)},
            "ffprobe": {"path": ffprobe, "ok": bool(ffprobe)},
            "fonts": {
                "playfair": (REPO_ROOT / "assets" / "kora" / "PlayfairDisplay.ttf").is_file(),
                "space_grotesk": (REPO_ROOT / "assets" / "kora" / "SpaceGrotesk.ttf").is_file(),
            },
            "data_dir": str(KORA_DATA_DIR),
            "engine": board.get("essential"),
            "recent_errors": _recent_errors(limit=5),
        }

    @app.post("/api/projects/{project_id}/scenes/{scene_number}/revise", dependencies=[Depends(_require_local_trust)])
    def revise_scene(project_id: str, scene_number: int, req: SceneReviseRequest) -> dict[str, Any]:
        try:
            return director.revise_scene_preview(
                project_id, scene_number, req.instruction, regenerate_preview=req.regenerate_preview
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/projects/{project_id}/scenes/{scene_number}/approve", dependencies=[Depends(_require_local_trust)])
    def approve_scene(project_id: str, scene_number: int, req: SceneApproveRequest) -> dict[str, Any]:
        try:
            return director.approve_scene(project_id, scene_number, approved=req.approved)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    # ---- Visual Intelligence provenance (v2.8) --------------------------

    @app.get("/api/vault/vision/status")
    def vault_vision_status() -> dict[str, Any]:
        return director.creative.visual_intelligence.vault_status()

    @app.post("/api/vault/vision/reanalyze", dependencies=[Depends(_require_local_trust)])
    def vault_vision_reanalyze(req: VisionReanalyzeRequest) -> dict[str, Any]:
        vi = director.creative.visual_intelligence
        if req.force:
            return vi.annotate_vault(production_id=req.production_id, limit=req.limit, force=True)
        return vi.annotate_vault(production_id=req.production_id, limit=req.limit, force=False)

    @app.get("/api/projects/{project_id}/download/{kind}")
    def download_export_artifact(project_id: str, kind: str) -> FileResponse:
        proj = director.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Progetto non trovato")
        bundle = proj.get("export_bundle") or {}
        mapping = {
            "reel": bundle.get("reel_mp4"),
            "cover": bundle.get("cover_png"),
            "caption": bundle.get("caption_txt"),
            "no_subtitles": bundle.get("no_subtitles_mp4"),
            "no_music": bundle.get("no_music_mp4"),
            "editable_json": bundle.get("editable_project_json"),
            "report_json": bundle.get("report_json"),
            "report_md": bundle.get("report_md"),
        }
        target = mapping.get(kind)
        if not target:
            raise HTTPException(status_code=404, detail=f"Artefatto '{kind}' non disponibile")
        p = _safe_workspace_file(Path(target))
        return FileResponse(p, filename=p.name)

    # ---- Jobs ------------------------------------------------------------

    @app.get("/api/jobs")
    def list_jobs(project_id: Optional[str] = None) -> list[dict[str, Any]]:
        return director.list_jobs(project_id=project_id)

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str) -> dict[str, Any]:
        job = director.get_job(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job non trovato")
        return job

    @app.post("/api/jobs/{job_id}/cancel")
    def cancel_job(job_id: str) -> dict[str, Any]:
        return director.cancel_job(job_id)

    @app.post("/api/jobs/{job_id}/retry")
    def retry_job(job_id: str) -> dict[str, Any]:
        old = director.get_job(job_id)
        if not old:
            raise HTTPException(status_code=404, detail="Job non trovato")
        new_job = director.create_job(old["project_id"], "retry_production")
        t = threading.Thread(
            target=director.run_production_pipeline,
            kwargs={"project_id": old["project_id"], "job_id": new_job["id"]},
            daemon=True,
        )
        t.start()
        return new_job

    # ---- AI Providers & Budget -------------------------------------------

    # ---- AI Engine Manager (provider universali, routing, agenti) ---------
    @app.get("/api/ai-engine/status", dependencies=[Depends(_require_local_trust)])
    def ai_engine_status(refresh: bool = Query(False)) -> dict[str, Any]:
        return director.ai_engine.status_board(refresh=refresh)

    @app.get("/api/ai-engine/models", dependencies=[Depends(_require_local_trust)])
    def ai_engine_models(provider: str = Query(...)) -> list[dict[str, Any]]:
        try:
            return director.ai_engine.models(provider)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/ai-engine/routing", dependencies=[Depends(_require_local_trust)])
    def ai_engine_routing(agent_id: str = Query(...), requires_vision: bool = Query(False)) -> dict[str, Any]:
        if agent_id not in {a.id for a in AGENTS}:
            raise HTTPException(status_code=400, detail=f"Agente non valido: {agent_id}")
        plan = director.ai_engine.candidate_plan(agent_id, requires_vision=requires_vision)
        chosen = director.ai_engine.resolve(agent_id, requires_vision=requires_vision)
        return {"agent_id": agent_id, "plan": plan[:10], "selected": chosen}

    @app.put("/api/ai-engine/settings", dependencies=[Depends(_require_local_trust)])
    def ai_engine_update_settings(patch: dict[str, Any]) -> dict[str, Any]:
        try:
            director.ai_engine.update_settings(patch)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        board = director.ai_engine.status_board(refresh=True)
        # impostazioni "piatte" per la UI + stato completo dei provider
        return {**board, **board["settings"], "status": board}

    @app.post("/api/ai-engine/verify/{provider_id}", dependencies=[Depends(_require_local_trust)])
    def ai_engine_verify(provider_id: str, live: bool = Query(False)) -> dict[str, Any]:
        """Rileva installazione/autenticazione; con ``live=true`` esegue una generazione reale."""
        if provider_id not in PROVIDER_IDS:
            raise HTTPException(status_code=400, detail=f"Provider non valido: {provider_id}")
        probe = director.ai_engine.probe(provider_id, refresh=True)
        if not live:
            return probe
        if not probe.get("authenticated"):
            return {**probe, "live_test": {"ok": False, "detail": "provider non autenticato: nessun test live"}}
        live_result = director.ai_engine.test_provider(provider_id)
        return {
            **director.ai_engine.probe(provider_id, refresh=True),
            "live_test": live_result,
        }

    @app.post("/api/ai-engine/vision-test", dependencies=[Depends(_require_local_trust)])
    def ai_engine_vision_test(req: AIEngineVisionTestRequest) -> dict[str, Any]:
        """Prova multimodale con immagine a contenuto noto: verifica reale della visione."""
        if req.provider not in PROVIDER_IDS:
            raise HTTPException(status_code=400, detail=f"Provider non valido: {req.provider}")
        result = director.ai_engine.vision_probe(req.provider, model=req.model)
        result["provider_status"] = director.ai_engine.probe(req.provider, refresh=True)
        return result

    @app.get("/api/ai-engine/activity", dependencies=[Depends(_require_local_trust)])
    def ai_engine_activity(limit: int = Query(100, ge=1, le=500)) -> dict[str, Any]:
        """AI Activity Monitor: una riga per chiamata, senza prompt né credenziali."""
        engine = director.ai_engine
        rows = engine.activity.list(limit=limit)
        return {"calls": rows, "summary": engine.activity.summary(limit=limit)}

    @app.post("/api/ai-engine/cancel/{production_id}", dependencies=[Depends(_require_local_trust)])
    def ai_engine_cancel(production_id: str) -> dict[str, Any]:
        return director.ai_engine.cancel(production_id)

    @app.get("/api/ai-engine/media-services", dependencies=[Depends(_require_local_trust)])
    def ai_engine_media_services() -> dict[str, Any]:
        """Servizi media (voce/immagine/video) separati dai motori linguistici."""
        from kora_studio.ai_engine.agents import MEDIA_SERVICES

        return {"services": MEDIA_SERVICES, "note": "I motori di testo non producono media: servizi dedicati."}

    @app.post("/api/ai-engine/test", dependencies=[Depends(_require_local_trust)])
    def ai_engine_test(req: AIEngineTestRequest) -> dict[str, Any]:
        if req.multimodal:
            image_path = None
            if req.asset_id:
                asset = director.vault.get_asset(req.asset_id)
                if asset:
                    image_path = Path(asset["working_path"] or asset["original_path"])
            if image_path is None:
                photos = [a for a in director.vault.list_assets(media_type="photo")]
                if photos:
                    image_path = Path(photos[0]["working_path"] or photos[0]["original_path"])
            if image_path is None:
                return {"ok": False, "provider": req.provider, "detail": "Nessuna foto nel Vault per il test multimodale"}
        else:
            image_path = None
        result = director.ai_engine.test_provider(
            req.provider, prompt=req.prompt, model=req.model, image_path=image_path
        )
        if req.multimodal and not result.get("ok"):
            # un test foto fallito non deve lasciare il provider "operativo"
            result["provider_status"] = director.ai_engine.probe(req.provider, refresh=True)
        return result

    @app.post("/api/ai-engine/key/{provider_id}", dependencies=[Depends(_require_local_trust)])
    def ai_engine_set_key(provider_id: str, req: ProviderKeyRequest) -> dict[str, Any]:
        """Salva la chiave cifrata nel backend. Non viene mai restituita al frontend."""
        if provider_id not in PROVIDER_IDS:
            raise HTTPException(status_code=400, detail=f"Provider non valido: {provider_id}")
        if provider_id in ("opencode", "codex", "ollama_local"):
            raise HTTPException(
                status_code=400,
                detail="Questo motore usa l'autenticazione della CLI/installazione locale: nessuna chiave da salvare",
            )
        director.providers.set_api_key(provider_id, req.api_key)
        director.ai_engine.invalidate(provider_id)
        return director.ai_engine.probe(provider_id, refresh=True)

    @app.put("/api/ai-engine/agent/{agent_id}", dependencies=[Depends(_require_local_trust)])
    def ai_engine_set_agent(agent_id: str, conf: dict[str, Any]) -> dict[str, Any]:
        try:
            director.ai_engine.update_settings({"agents": {agent_id: conf}})
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return {"agent": director.ai_engine.agent_configuration(agent_id)}

    @app.get("/api/providers", dependencies=[Depends(_require_local_trust)])
    def list_providers() -> list[dict[str, Any]]:
        return director.providers.list_providers()

    @app.post("/api/engines/gemini/connect", dependencies=[Depends(_require_local_trust)])
    def connect_gemini_engine(req: EngineConnectRequest) -> dict[str, Any]:
        """Un solo passaggio: valida la chiave, sceglie il modello, attiva Gemini (0 €)."""
        try:
            result = director.ai_engine.connect_gemini_api(req.api_key, model=req.model or None)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except Exception as exc:  # rete/limit: motivo esplicito, nessun fallback silenzioso
            raise HTTPException(status_code=502, detail=f"Collegamento non riuscito: {exc}")
        board = director.ai_engine.status_board(refresh=False)
        return {**result, "engine": board.get("essential"), "providers": board.get("providers")}

    @app.get("/api/engines/connect-options", dependencies=[Depends(_require_local_trust)])
    def engine_connect_options() -> dict[str, Any]:
        """Cosa può collegare l'utente adesso, con lo stato reale di ciascun motore."""
        board = director.ai_engine.status_board(refresh=False)
        states = {p["provider"]: p for p in board.get("providers") or []}
        # le estensioni spente non vengono monitorate dallo snapshot: qui serve lo
        # stato reale, così la UI può dire "collega" oppure "già pronto".
        for pid in ("gemini_api", "codex", "opencode"):
            try:
                # refresh=True: verifica esplicita, anche se l'estensione è spenta
                states[pid] = director.ai_engine.probe(pid, refresh=True)
            except Exception:
                states.setdefault(pid, {})
        gemini = states.get("gemini_api") or {}
        codex = states.get("codex") or {}
        opencode = states.get("opencode") or {}
        return {
            "essential": board.get("essential"),
            "options": [
                {
                    "id": "gemini_api",
                    "label": "Google Gemini (AI Studio)",
                    "cost": "costo non verificabile: dipende dal progetto Google",
                    "how": "incolla la API key da aistudio.google.com/apikey",
                    "ready": bool(gemini.get("authenticated")),
                    "state": gemini.get("state"),
                    "detail": gemini.get("detail"),
                    "link": "https://aistudio.google.com/apikey",
                },
                {
                    "id": "codex",
                    "label": "Codex CLI · ChatGPT Plus",
                    "cost": "incluso nel piano ChatGPT",
                    "how": "installa Codex e accedi con l'account ChatGPT",
                    "ready": bool(codex.get("authenticated")),
                    "state": codex.get("state"),
                    "detail": codex.get("detail"),
                    "link": "https://developers.openai.com/codex",
                },
                {
                    "id": "opencode",
                    "label": "OpenCode (già installato)",
                    "cost": "dipende dal modello collegato",
                    "how": "nessuna azione: usa l'account già configurato",
                    "ready": bool(opencode.get("authenticated")),
                    "state": opencode.get("state"),
                    "detail": opencode.get("detail"),
                    "link": "https://opencode.ai/docs",
                },
            ],
        }

    @app.post("/api/providers/{provider_id}/key", dependencies=[Depends(_require_local_trust)])
    def set_provider_key(provider_id: str, req: ProviderKeyRequest) -> dict[str, Any]:
        try:
            return director.providers.set_api_key(provider_id, req.api_key)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/providers/remotion_local/setup", dependencies=[Depends(_require_local_trust)])
    def setup_remotion() -> dict[str, Any]:
        return director.providers.setup_remotion()

    @app.post("/api/providers/piper_tts_local/install-model", dependencies=[Depends(_require_local_trust)])
    def install_piper_model() -> dict[str, Any]:
        try:
            return director.providers.install_piper_italian_voice()
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/providers/elevenlabs_api/voices", dependencies=[Depends(_require_local_trust)])
    def list_elevenlabs_account_voices() -> list[dict[str, Any]]:
        try:
            return director.providers.fetch_elevenlabs_voices()
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/media-lab/veo", dependencies=[Depends(_require_local_trust)])
    def run_veo_media_lab(req: VeoVideoRequest) -> dict[str, Any]:
        try:
            return director.media_lab.execute_veo_video(
                mode=req.mode,
                prompt=req.prompt,
                duration_sec=req.duration_sec,
                asset_id=req.asset_id,
                camera_motion=req.camera_motion,
                explicit_authorization=req.explicit_authorization,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/media-lab/video", dependencies=[Depends(_require_local_trust)])
    def run_ai_video_media_lab(req: AIVideoRequest) -> dict[str, Any]:
        try:
            return director.media_lab.execute_ai_video(
                engine=req.engine,
                model=req.model,
                mode=req.mode,
                prompt=req.prompt,
                duration_sec=req.duration_sec,
                asset_id=req.asset_id,
                camera_motion=req.camera_motion,
                explicit_authorization=req.explicit_authorization,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/providers/{provider_id}/check", dependencies=[Depends(_require_local_trust)])
    def check_provider(provider_id: str) -> dict[str, Any]:
        try:
            return director.providers.check_provider(provider_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.put("/api/voices/{voice_id}/elevenlabs-id", dependencies=[Depends(_require_local_trust)])
    def set_voice_elevenlabs_id(voice_id: str, req: VoiceIdMappingRequest) -> dict[str, Any]:
        try:
            return director.voice_director.set_elevenlabs_voice_id(voice_id, req.elevenlabs_voice_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    # ---- Modelli del motore creativo (v3.6) -------------------------------

    @app.get("/api/ai-models/config", dependencies=[Depends(_require_local_trust)])
    def get_model_config() -> dict[str, Any]:
        return director.model_manager.config()

    @app.put("/api/ai-models/config", dependencies=[Depends(_require_local_trust)])
    def update_model_config(req: ModelConfigRequest) -> dict[str, Any]:
        try:
            return director.model_manager.update(req.model_dump(exclude_none=True))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/ai-models/refresh", dependencies=[Depends(_require_local_trust)])
    def refresh_models() -> dict[str, Any]:
        try:
            return director.model_manager.refresh(force=True)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/ai-models/search", dependencies=[Depends(_require_local_trust)])
    def search_models(q: str = "", provider: str = "") -> dict[str, Any]:
        try:
            return director.model_manager.search(q, provider)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/ai-models/diagnostics", dependencies=[Depends(_require_local_trust)])
    def model_diagnostics() -> dict[str, Any]:
        return director.model_manager.diagnostics()

    @app.get("/api/ai-models/status", dependencies=[Depends(_require_local_trust)])
    def model_status() -> dict[str, Any]:
        """Diagnostica visibile: provider e modello realmente attivi, ultimo esito."""
        return director.model_manager.status(director.ai_engine)

    @app.post("/api/ai-models/migrate-legacy", dependencies=[Depends(_require_local_trust)])
    def model_migrate_legacy() -> dict[str, Any]:
        """Riesegue la migrazione della vecchia configurazione (idempotente)."""
        return director.model_manager.migrate_legacy(director.ai_engine)

    @app.post("/api/ai-models/test", dependencies=[Depends(_require_local_trust)])
    def test_model(req: ModelTestRequest) -> dict[str, Any]:
        try:
            return director.model_manager.test_model(req.model, kind=req.kind, timeout=req.timeout)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/ai-models/benchmark", dependencies=[Depends(_require_local_trust)])
    def run_benchmark(req: BenchmarkRequest) -> dict[str, Any]:
        try:
            return director.model_manager.benchmark(kind=req.kind, models=req.models)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/ai-models/tests", dependencies=[Depends(_require_local_trust)])
    def model_tests(model: str = "", limit: int = 30) -> list[dict[str, Any]]:
        return director.model_manager.history(model=model, limit=limit)

    @app.get("/api/budget", dependencies=[Depends(_require_local_trust)])
    def get_budget() -> dict[str, Any]:
        return director.providers.cost_guard.get_budget_settings()

    @app.put("/api/budget", dependencies=[Depends(_require_local_trust)])
    def update_budget(req: BudgetUpdateRequest) -> dict[str, Any]:
        try:
            return director.providers.cost_guard.update_budget_settings(
                paid_budget_eur=req.paid_budget_eur,
                monthly_cap_eur=req.monthly_cap_eur,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/budget/history", dependencies=[Depends(_require_local_trust)])
    def budget_history() -> list[dict[str, Any]]:
        return director.providers.cost_guard.get_usage_history()

    # ---- Backup & Maintenance --------------------------------------------

    @app.get("/api/backup/integrity", dependencies=[Depends(_require_local_trust)])
    def check_integrity() -> dict[str, Any]:
        return backup_mgr.check_integrity()

    @app.post("/api/backup/create", dependencies=[Depends(_require_local_trust)])
    def create_backup() -> dict[str, Any]:
        return backup_mgr.create_backup(include_originals=True)

    @app.post("/api/backup/restore", dependencies=[Depends(_require_local_trust)])
    def restore_backup(req: RestoreRequest) -> dict[str, Any]:
        if not req.confirm:
            raise HTTPException(
                status_code=400,
                detail="Ripristino non confermato: serve confirm=true (operazione che sovrascrive lo stato attuale).",
            )
        from pathlib import Path as _Path

        from kora_studio.config import BACKUPS_DIR

        target = _Path(req.backup_path) if req.backup_path else None
        if target is None:
            candidates = sorted(BACKUPS_DIR.glob("kora_studio_backup_*.zip"))
            if not candidates:
                raise HTTPException(status_code=404, detail="Nessun backup disponibile")
            target = candidates[-1]
        # solo backup dentro la cartella KORA: nessun percorso arbitrario
        try:
            target.resolve().relative_to(BACKUPS_DIR.resolve())
        except ValueError:
            raise HTTPException(status_code=400, detail="Il file indicato non è un backup KORA")
        try:
            return backup_mgr.restore_backup(target, safety_backup=True)
        except (FileNotFoundError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/backup/clean-cache", dependencies=[Depends(_require_local_trust)])
    def clean_cache() -> dict[str, Any]:
        return backup_mgr.clean_cache()

    @app.get("/api/backup/list", dependencies=[Depends(_require_local_trust)])
    def list_backups() -> list[dict[str, Any]]:
        if not BACKUPS_DIR.is_dir():
            return []
        return [
            {
                "filename": p.name,
                "size_bytes": p.stat().st_size,
                "path": str(p),
            }
            for p in sorted(BACKUPS_DIR.glob("*.zip"), reverse=True)
        ]

    # ---- Static Next.js UI -----------------------------------------------

    if FRONTEND_OUT_DIR.is_dir():
        next_assets = FRONTEND_OUT_DIR / "_next"
        if next_assets.is_dir():
            app.mount("/_next", StaticFiles(directory=next_assets), name="next_assets")

        @app.get("/", response_class=HTMLResponse)
        def serve_index() -> HTMLResponse:
            idx = FRONTEND_OUT_DIR / "index.html"
            if idx.is_file():
                return HTMLResponse(idx.read_text(encoding="utf-8"))
            return HTMLResponse("<h1>KORA STUDIO — build frontend in corso</h1>")

    return app


app = create_app()
