"""KORA Director — central orchestrator of all 9 agents and observable Job Runner."""

from __future__ import annotations

import json
import threading
import uuid
from pathlib import Path
from typing import Any, Optional

from kora_studio.agents.ai_media_lab import AIMediaLab, MediaCurator
from kora_studio.media_tools import produzione_lock
from kora_studio.agents.copywriter import Copywriter
from kora_studio.agents.brand_guardian import BrandGuardian
from kora_studio.agents.audio_timeline import (
    AudioTimelineManager,
    VoiceTruncationError,
    align_script_to_asr,
    caption_timings_from_transcript,
)
from kora_studio.agents.cinematic_editor import CinematicEditor, CinematicPreviewRenderer
from kora_studio.agents.colorist import Colorist
from kora_studio.agents.creative_director import CreativeDirector
from kora_studio.agents.export_manager import ExportManager
from kora_studio.agents.quality_controller import QualityController
from kora_studio.agents.revision_engine import RevisionEngine, SingleSceneReviser
from kora_studio.agents.scene_editor import SceneEditor
from kora_studio.agents.sound_designer import SoundDesigner
from kora_studio.agents.voice_director import VoiceDirector
from kora_studio.ai_engine.context import BrandContextBuilder
from kora_studio.ai_engine.manager import AIEngineManager
from kora_studio.brand.brand_brain import BrandBrain
from kora_studio.config import DEFAULT_FPS, PROJECTS_DIR, ensure_directories
from kora_studio.db.database import Database, utcnow_iso
from kora_studio.db.models import (
    CameraMotion,
    CreativeConcept,
    EditingPreset,
    JobState,
    ProductionMode,
    StoryboardScene,
)
from kora_studio.providers.registry import ProviderManager
from kora_studio.vault.media_vault import MediaVault
from kora_studio.vault.sound_library import SoundLibrary


#: un solo direttore per database nello stesso processo (stato condiviso coerente)
DIRECTOR_REGISTRY: dict[str, "KoraDirector"] = {}


def director_for_db(db: "Database") -> "KoraDirector":
    key = str(db.db_path.expanduser().resolve())
    existing = DIRECTOR_REGISTRY.get(key)
    if existing is not None:
        return existing
    return KoraDirector(db=db)


MEDIA_SELECTION_MODES = {
    "vault_only": "Solo Media Vault",
    "upload_only": "Solo nuovi materiali",
    "mixed": "Archivio + nuovi materiali",
    "vault_auto": "Scelta automatica dall'archivio",
}
MEDIA_SELECTION_LEGACY = {
    "auto": "vault_auto",
    "vault": "vault_only",
    "selected_only": "vault_only",
    "allow_crops": "vault_auto",
    "allow_controlled_gen": "vault_auto",
    "uploads": "upload_only",
    "combined": "mixed",
}


def normalize_media_selection(value: Optional[str]) -> str:
    """3.6.2 — un'unica nomenclatura per la provenienza dei materiali."""
    raw = str(value or "").strip().lower()
    if raw in MEDIA_SELECTION_MODES:
        return raw
    return MEDIA_SELECTION_LEGACY.get(raw, "vault_auto")


#: 3.7.5.3 — A-RC4-08: che cosa *non* si eredita duplicando un progetto.
#: File prodotti da un render/export del sorgente.
_DERIVATI_FILE = (
    "render_manifest.json",
    "manifest_core.json",
    "audio_mix.json",
    "render_graph.json",
    "anteprima.json",
    # RC5.2 (P4): un lock d'era, copiato nella copia, bloccava la produzione della copia
    ".kora_produzione.lock",
)

#: Cartelle di cache e di uscita del sorgente.
_DERIVATI_CARTELLE = (
    "scene_cache",
    "subtitles",
    "hyperframes_captions",
    "exports",
    "render",
    "anteprima",
    # RC5.2 (P2-bis): gli scratch dell'encode non si ereditano
    ".tmp",
)

#: Colonne del progetto che descrivono un derivato, non il creativo.
_DERIVATI_COLONNE = {
    "qc_report_json": "{}",
    "export_bundle_json": "{}",
    "output_video_path": None,
}


class KoraDirector:
    """Central coordinator synchronizing the 9 internal agents over persisted project state."""

    def __init__(self, db: Optional[Database] = None) -> None:
        self._ultimo_salvataggio: dict[str, Any] = {}
        ensure_directories()
        self.db = db or Database()
        try:
            DIRECTOR_REGISTRY.setdefault(str(self.db.db_path.expanduser().resolve()), self)
        except Exception:
            pass
        self.brand_brain = BrandBrain(self.db)
        self.guardian = BrandGuardian(self.brand_brain)
        self.vault = MediaVault(self.db)
        self.sound_library = SoundLibrary(self.db)
        self.providers = ProviderManager(self.db)

        self.creative = CreativeDirector(
            self.db, self.brand_brain, self.vault, providers=self.providers
        )
        self.brand_context = BrandContextBuilder(
            self.brand_brain, history_provider=self.creative.anti_rep.get_history
        )
        self.ai_engine = AIEngineManager(
            providers=self.providers, db=self.db, context_builder=self.brand_context
        )
        # 3.6 — gestione modelli/timeout del motore creativo (nessun servizio extra)
        from kora_studio.ai_engine.model_manager import ModelManager

        self.model_manager = ModelManager(self.db, self.ai_engine.adapter)
        # 3.6.1 — il Model Manager è la fonte unica del modello creativo; la
        # vecchia configurazione (DeepSeek) viene migrata una sola volta.
        self.ai_engine.model_manager = self.model_manager
        try:
            self.model_manager.migrate_legacy(self.ai_engine)
        except Exception:
            # la migrazione non deve mai impedire l'avvio dell'applicazione
            pass
        self.creative.brand_context = self.brand_context
        self.creative.attach_engine_manager(self.ai_engine)
        self.curator = MediaCurator(self.vault)
        self.media_lab = AIMediaLab(self.vault, self.brand_brain, self.providers)
        self.voice_director = VoiceDirector(self.vault, self.providers)
        self.colorist = Colorist()
        self.sound_designer = SoundDesigner(self.sound_library)
        self.copywriter = Copywriter(self.ai_engine, guardian=self.guardian)
        self.scene_editor = SceneEditor(self)
        self.ai_media_lab = self.media_lab
        # v3.5 — regia artistica: nessun nuovo runtime, gli stessi agenti esposti
        from kora_studio.agents.art_director import ArtDirector
        from kora_studio.agents.caption_designer import CaptionDesigner
        from kora_studio.agents.scene_generator import SceneGenerator
        from kora_studio.agents.script_director import ScriptDirector

        self.caption_designer = CaptionDesigner(self)
        self.script_director = ScriptDirector(self)
        self.art_director = ArtDirector(self)
        self.scene_generator = SceneGenerator(self)
        self.editor = CinematicEditor(self.vault, self.media_lab, self.colorist)
        self.qc = QualityController(self.vault, self.guardian)
        self.export_manager = ExportManager(
            self.vault, self.brand_brain, self.editor, self.sound_designer, self.qc, self.copywriter
        )
        # tutti gli agenti passano dall'AI Engine Manager (nessuna chiamata diretta)
        self.guardian.attach_engine_manager(self.ai_engine)
        for agent in (self.media_lab, self.voice_director, self.sound_designer, self.qc, self.guardian):
            if hasattr(agent, "attach_engine_manager"):
                agent.attach_engine_manager(self.ai_engine)
        self.revision_engine = RevisionEngine(self.vault, self.sound_library)
        self.scene_reviser = SingleSceneReviser(self.ai_engine)
        self.preview_renderer = CinematicPreviewRenderer(self.editor, self.vault)
        self._lock = threading.Lock()

    # ---- Project Persistence & Versioning --------------------------------

    def create_project(
        self,
        title: str,
        theme: str,
        mode: str = "theme",
        preset: str = EditingPreset.CINEMATIC_IDENTITY.value,
        production_mode: str = ProductionMode.AUTO.value,
        voice_id: str = "brando",
        target_duration_sec: float = 20.0,
        concept: Optional[CreativeConcept] = None,
        preferences: Optional[dict[str, Any]] = None,
        prebuilt_scenes: Optional[list[Any]] = None,
    ) -> dict[str, Any]:
        project_id = f"prj_{uuid.uuid4().hex[:10]}"
        fps = DEFAULT_FPS
        total_frames = int(round(target_duration_sec * fps))
        now = utcnow_iso()

        prefs_payload = dict(preferences or {})
        if concept is not None and concept.creative_request:
            prefs_payload.setdefault("creative_request", concept.creative_request)
        # Manual selection constrains the *inventory*: it is passed to the Story
        # Director, which still chooses the best authorised photo per scene.
        selected_assets = [
            str(a) for a in (prefs_payload.get("selected_asset_ids") or []) if str(a).strip()
        ]
        storyboard: list[dict[str, Any]] = []
        if prebuilt_scenes:
            storyboard = [
                s.model_dump() if hasattr(s, "model_dump") else dict(s) for s in prebuilt_scenes
            ]
        elif concept is not None:
            scenes = self.creative.build_storyboard(
                concept,
                voice_id=voice_id,
                fps=fps,
                authorized_asset_ids=selected_assets or None,
            )
            storyboard = [s.model_dump() for s in scenes]

        with self.db.session() as conn:
            conn.execute(
                """
                INSERT INTO projects (
                    id, title, theme, mode, preset, production_mode, voice_id,
                    fps, target_duration_sec, total_frames, status, current_version,
                    concept_json, storyboard_json, edit_plan_json, audio_plan_json,
                    qc_report_json, export_bundle_json, preferences_json, output_video_path,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, '{}', '{}', '{}', '{}', ?, NULL, ?, ?)
                """,
                (
                    project_id,
                    title,
                    theme,
                    mode,
                    preset,
                    production_mode,
                    voice_id,
                    fps,
                    target_duration_sec,
                    total_frames,
                    JobState.IN_PREPARAZIONE.value,
                    json.dumps(concept.model_dump() if concept else {}, ensure_ascii=False),
                    json.dumps(storyboard, ensure_ascii=False),
                    json.dumps(prefs_payload, ensure_ascii=False),
                    now,
                    now,
                ),
            )
        # Remember user voice & preset preference automatically
        self.db.set_preference("preferred_voice_id", voice_id)
        self.db.set_preference("preferred_preset", preset)
        self.db.set_preference("preferred_production_mode", production_mode)

        self.save_project_snapshot(project_id, "Creazione progetto iniziale", "KoraDirector")
        return self.get_project(project_id)  # type: ignore

    # --------------------------------------------------- Essential: Progetta Reel
    def design_reel(
        self,
        req: Optional[CreativeRequestPayload] = None,
        proposal: Optional[Any] = None,
        deadline_sec: float = 45.0,
    ) -> Any:
        """UNA sola richiesta creativa strutturata (concept + storyboard + caption)."""
        from kora_studio.agents.reel_designer import ReelDesigner

        if getattr(self, "reel_designer", None) is None:
            self.reel_designer = ReelDesigner(self)
        return self.reel_designer.design(req, proposal, deadline_sec=deadline_sec)

    def create_project_from_design(
        self,
        design: Any,
        theme: str,
        *,
        mode: str = "suggest",
        production_mode: str = ProductionMode.AUTO.value,
        destination_dir: Optional[str] = None,
        hyperframes: Optional[dict[str, Any]] = None,
        caption_style: Optional[str] = None,
    ) -> dict[str, Any]:
        request_payload = dict(getattr(design.concept, "creative_request", None) or {})
        media_selection = normalize_media_selection(request_payload.get("media_selection"))
        selected_assets = [str(a) for a in (request_payload.get("asset_ids") or []) if str(a).strip()]
        preferences: dict[str, Any] = {
            "media_selection": media_selection,
            "selected_asset_ids": selected_assets,
            "reel_design": {
                "caption": design.caption,
                "cover": design.cover,
                "sound_design": design.sound_design,
                "generation_engine": design.generation_engine,
                "fallback_reason": design.fallback_reason,
                "timings_ms": design.timings_ms,
                "schema_version": design.schema_version,
            },
            "creative_request": design.concept.creative_request,
        }
        if destination_dir:
            preferences["destination_dir"] = destination_dir
        if hyperframes:
            preferences["hyperframes"] = hyperframes
        if caption_style:
            preferences["caption_style"] = caption_style
        return self.create_project(
            title=design.concept.title,
            theme=theme,
            mode=mode,
            preset=design.concept.preset,
            production_mode=production_mode,
            voice_id=design.concept.recommended_voice_id,
            target_duration_sec=design.concept.duration_sec,
            concept=design.concept,
            preferences=preferences,
            prebuilt_scenes=design.scenes,
        )

    def get_project(self, project_id: str) -> Optional[dict[str, Any]]:
        with self.db.session() as conn:
            row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
            return self._project_row_to_dict(row) if row else None

    def list_projects(self, *, includi_cestino: bool = False) -> list[dict[str, Any]]:
        with self.db.session() as conn:
            if includi_cestino:
                rows = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
            else:
                # 3.7.3 (C9) — i progetti nel cestino non sono progetti attivi
                rows = conn.execute(
                    "SELECT * FROM projects WHERE deleted_at IS NULL ORDER BY updated_at DESC"
                ).fetchall()
            return [self._project_row_to_dict(r) for r in rows]

    def _project_row_to_dict(self, row: Any) -> dict[str, Any]:
        cestinato = None
        try:
            cestinato = row["deleted_at"]
        except (IndexError, KeyError):
            cestinato = None
        return {
            "id": row["id"],
            "deleted_at": cestinato,
            "title": row["title"],
            "theme": row["theme"],
            "mode": row["mode"],
            "preset": row["preset"],
            "production_mode": row["production_mode"],
            "voice_id": row["voice_id"],
            "fps": row["fps"],
            "target_duration_sec": row["target_duration_sec"],
            "total_frames": row["total_frames"],
            "status": row["status"],
            "current_version": row["current_version"],
            "concept": json.loads(row["concept_json"]),
            "storyboard": json.loads(row["storyboard_json"]),
            "edit_plan": json.loads(row["edit_plan_json"]),
            "audio_plan": json.loads(row["audio_plan_json"]),
            "qc_report": json.loads(row["qc_report_json"]),
            "export_bundle": json.loads(row["export_bundle_json"]),
            "preferences": json.loads(row["preferences_json"]),
            "output_video_path": row["output_video_path"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def save_project_snapshot(
        self, project_id: str, summary: str, agent_name: str, *, forza: bool = False
    ) -> int:
        """Salva una revisione **solo se il progetto è cambiato davvero**.

        3.7.5.3 (Modulo A) — prima ogni salvataggio creava una revisione, anche quando
        il contenuto era identico: l'archivio si riempiva di revisioni indistinguibili
        e «torna alla revisione precedente» non tornava da nessuna parte. Il confronto
        usa l'impronta canonica dei contenuti, **senza** i campi volatili (data di
        aggiornamento e numero di revisione corrente), che cambiano a ogni scrittura.

        ``forza=True`` resta per i casi in cui il chiamante vuole comunque una voce
        (per esempio una produzione completata): è una scelta esplicita, non un default.
        """
        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Progetto {project_id} non trovato")
        impronta_nuova = self._impronta_contenuto(proj)
        with self.db.session() as conn:
            ultima = conn.execute(
                "SELECT version, snapshot_json FROM project_versions "
                "WHERE project_id = ? ORDER BY version DESC LIMIT 1",
                (project_id,),
            ).fetchone()
            if ultima is not None and not forza:
                try:
                    precedente = json.loads(ultima["snapshot_json"])
                except Exception:
                    precedente = None
                if isinstance(precedente, dict) and self._impronta_contenuto(precedente) == impronta_nuova:
                    self._ultimo_salvataggio = {
                        "revisione": int(ultima["version"]),
                        "creata": False,
                        "motivo": "contenuto identico all'ultima revisione: nessuna voce aggiunta",
                        "impronta_contenuto": impronta_nuova,
                    }
                    return int(ultima["version"])
            row = conn.execute(
                "SELECT COALESCE(MAX(version), 0) AS v FROM project_versions WHERE project_id = ?",
                (project_id,),
            ).fetchone()
            next_ver = int(row["v"] or 0) + 1
            self._ultimo_salvataggio = {
                "revisione": next_ver,
                "creata": True,
                "motivo": summary,
                "impronta_contenuto": impronta_nuova,
            }
            conn.execute(
                """
                INSERT INTO project_versions (project_id, version, summary, agent_name, snapshot_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    project_id,
                    next_ver,
                    summary,
                    agent_name,
                    json.dumps(proj, ensure_ascii=False),
                    utcnow_iso(),
                ),
            )
            conn.execute(
                "UPDATE projects SET current_version = ?, updated_at = ? WHERE id = ?",
                (next_ver, utcnow_iso(), project_id),
            )
            return next_ver

    #: campi che cambiano a ogni scrittura e non sono contenuto
    CAMPI_VOLATILI = ("updated_at", "current_version")

    def _impronta_contenuto(self, progetto: dict[str, Any]) -> str:
        """L'impronta dei contenuti del progetto, stabile fra due salvataggi identici."""
        from kora_studio.core.impronte import impronta as _impronta

        return _impronta(
            {chiave: valore for chiave, valore in (progetto or {}).items() if chiave not in self.CAMPI_VOLATILI}
        )

    def ultimo_salvataggio(self) -> dict[str, Any]:
        """Che cosa ha fatto l'ultimo `save_project_snapshot` (feedback per l'interfaccia)."""
        return dict(getattr(self, "_ultimo_salvataggio", {}))

    def export_project_bundle(
        self,
        project_id: str,
        destination: str,
        archive: bool = False,
        folder_name: Optional[str] = None,
    ) -> dict[str, Any]:
        """Copia il pacchetto completo del Reel in una cartella scelta dall'utente (ed eventualmente archivia il progetto)."""
        import re
        import shutil

        from kora_studio.config import EXPORTS_DIR

        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Progetto {project_id} non trovato.")
        raw_dest = (destination or "").strip()
        if not raw_dest:
            raise ValueError("Indica una cartella di destinazione (percorso assoluto o ~/...).")
        dest_root = Path(raw_dest).expanduser()
        if not dest_root.is_absolute():
            raise ValueError("La cartella di destinazione deve essere un percorso assoluto (es. ~/Desktop/KORA-REELS).")

        slug = re.sub(r"[^a-zA-Z0-9]+", "-", folder_name or proj["title"]).strip("-").lower()[:48]
        target = dest_root / f"{slug or 'reel'}_{project_id[-6:]}"
        target.mkdir(parents=True, exist_ok=True)

        copied: list[str] = []
        src_dir = EXPORTS_DIR / project_id
        if src_dir.is_dir():
            for item in sorted(src_dir.iterdir()):
                if item.is_file():
                    shutil.copy2(item, target / item.name)
                    copied.append(str(target / item.name))

        meta_path = target / f"{project_id}_progetto_completo.json"
        meta_path.write_text(json.dumps(proj, ensure_ascii=False, indent=2), encoding="utf-8")
        copied.append(str(meta_path))

        imported = self.voice_director._project_voiceover_override(project_id)
        if imported:
            src_audio = Path(str(imported["path"]))
            if src_audio.is_file():
                audio_dest = target / f"voce_importata{src_audio.suffix or '.mp3'}"
                shutil.copy2(src_audio, audio_dest)
                copied.append(str(audio_dest))

        readme = target / "LEGGIMI.txt"
        readme.write_text(
            "KORA STUDIO — pacchetto Reel\n"
            f"Progetto: {proj['title']} ({project_id})\n"
            f"Preset: {proj['preset']} · Voce: {proj['voice_id']} · {proj['target_duration_sec']}s · {proj['fps']} fps\n"
            f"Stato: {proj['status']} · Versione: v{proj['current_version']}\n"
            f"Esportato il: {utcnow_iso()}\n",
            encoding="utf-8",
        )
        copied.append(str(readme))

        prefs = dict(proj.get("preferences") or {})
        prefs["last_export_dir"] = str(target)
        prefs["last_export_at"] = utcnow_iso()
        if archive:
            prefs["status_before_archive"] = proj["status"]
        with self.db.session() as conn:
            if archive:
                conn.execute(
                    "UPDATE projects SET status = ?, preferences_json = ?, updated_at = ? WHERE id = ?",
                    ("Archiviato", json.dumps(prefs, ensure_ascii=False), utcnow_iso(), project_id),
                )
            else:
                conn.execute(
                    "UPDATE projects SET preferences_json = ?, updated_at = ? WHERE id = ?",
                    (json.dumps(prefs, ensure_ascii=False), utcnow_iso(), project_id),
                )
        self.save_project_snapshot(
            project_id,
            f"{'Archiviazione' if archive else 'Esportazione'} in {target}",
            "ExportManager",
        )
        return {
            "project_id": project_id,
            "destination": str(target),
            "files": copied,
            "archived": archive,
            "project": self.get_project(project_id),
        }

    def unarchive_project(self, project_id: str) -> dict[str, Any]:
        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Progetto {project_id} non trovato.")
        prefs = dict(proj.get("preferences") or {})
        restored = prefs.pop("status_before_archive", "Completato")
        with self.db.session() as conn:
            conn.execute(
                "UPDATE projects SET status = ?, preferences_json = ?, updated_at = ? WHERE id = ?",
                (restored, json.dumps(prefs, ensure_ascii=False), utcnow_iso(), project_id),
            )
        return self.get_project(project_id)  # type: ignore

    # ------------------------------------------------------- 3.6.2 materiali
    def set_media_selection(
        self,
        project_id: str,
        mode: str,
        asset_ids: Optional[list[str]] = None,
        *,
        priority: Optional[str] = None,
        note: Optional[str] = None,
    ) -> dict[str, Any]:
        """Memorizza la provenienza dei materiali scelta dall'utente.

        Non viene mai riportata a «vault_auto» da sola: se l'utente ha scelto
        archivio, caricamenti o misto, quella scelta resta nel progetto e viene
        rispettata dal motore creativo e dal renderer.
        """
        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Progetto {project_id} non trovato")
        normalized = normalize_media_selection(mode)
        wanted = [str(a).strip() for a in (asset_ids or []) if str(a).strip()]
        valid: list[str] = []
        ignored: list[str] = []
        for asset_id in dict.fromkeys(wanted):
            asset = self.vault.get_asset(asset_id)
            if (
                asset
                and asset.get("media_type") in ("image", "video")
                and asset.get("category") != "Logo"
            ):
                valid.append(asset_id)
            else:
                ignored.append(asset_id)
        if normalized in ("vault_only", "upload_only", "mixed") and not valid:
            raise ValueError(
                "Seleziona almeno un materiale del Media Vault: la modalità scelta non può restare vuota."
            )
        prefs = dict(proj.get("preferences") or {})
        prefs["media_selection"] = normalized
        prefs["selected_asset_ids"] = valid
        prefs["media_selection_updated_at"] = utcnow_iso()
        priority_alias = {"archive_first": "vault_first", "uploads_first": "uploads_first"}.get(
            str(priority or "").strip().lower(), str(priority or "").strip().lower()
        )
        if priority_alias in ("vault_first", "uploads_first"):
            prefs["media_priority"] = priority_alias
        if note:
            prefs["media_selection_note"] = str(note)[:240]
        with self.db.session() as conn:
            conn.execute(
                "UPDATE projects SET preferences_json = ?, updated_at = ? WHERE id = ?",
                (json.dumps(prefs, ensure_ascii=False), utcnow_iso(), project_id),
            )
        self.invalidate_preview(project_id)
        return {
            "ok": True,
            "media_selection": normalized,
            "media_selection_label": MEDIA_SELECTION_MODES[normalized],
            "label": MEDIA_SELECTION_MODES[normalized],
            "selected_asset_ids": valid,
            "ignored": ignored,
            "media_priority": prefs.get("media_priority"),
            "priority": prefs.get("media_priority") or "vault_first",
            "note": prefs.get("media_selection_note", ""),
            "effective_assets": len(valid),
            "regenerated": False,
            "project": self.get_project(project_id),
        }

    def media_selection(self, project_id: str) -> dict[str, Any]:
        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Progetto {project_id} non trovato")
        prefs = proj.get("preferences") or {}
        mode = normalize_media_selection(prefs.get("media_selection"))
        selected = [str(a) for a in (prefs.get("selected_asset_ids") or [])]
        return {
            "ok": True,
            "media_selection": mode,
            "media_selection_label": MEDIA_SELECTION_MODES[mode],
            "label": MEDIA_SELECTION_MODES[mode],
            "selected_asset_ids": selected,
            "media_priority": prefs.get("media_priority"),
            "priority": prefs.get("media_priority") or "vault_first",
            "note": prefs.get("media_selection_note", ""),
            "effective_assets": len(selected),
            "updated_at": prefs.get("media_selection_updated_at"),
        }

    # ------------------------------------------------------------------ #
    # 3.7.3 (C9) — cestino: eliminazione logica, ripristino, conferma
    # ------------------------------------------------------------------ #
    def _cartella_cestino(self, project_id: str) -> Path:
        from kora_studio.config import DATA_DIR

        cartella = Path(DATA_DIR) / "cestino" / project_id
        cartella.mkdir(parents=True, exist_ok=True)
        return cartella

    def cestina_progetto(self, project_id: str, motivo: str = "") -> dict[str, Any]:
        """Sposta il progetto nel cestino: record, cartelle ed export restano.

        Nessun dato viene distrutto: sparire dall'elenco dei progetti attivi e
        sparire dal disco sono due cose diverse, e finora erano la stessa.
        """
        import shutil

        from kora_studio.config import EXPORTS_DIR, PROJECTS_DIR

        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Progetto {project_id} non trovato.")
        if proj.get("deleted_at"):
            return {"ok": True, "project_id": project_id, "gia_nel_cestino": True, "quando": proj["deleted_at"]}

        destinazione = self._cartella_cestino(project_id)
        spostati: list[str] = []
        for sorgente, nome in ((PROJECTS_DIR / project_id, "progetto"), (EXPORTS_DIR / project_id, "export")):
            if sorgente.exists():
                bersaglio = destinazione / nome
                if bersaglio.exists():
                    shutil.rmtree(bersaglio, ignore_errors=True)
                shutil.move(str(sorgente), str(bersaglio))
                spostati.append(str(bersaglio))

        quando = utcnow_iso()
        with self.db.session() as conn:
            conn.execute(
                "UPDATE projects SET deleted_at = ?, deleted_reason = ?, updated_at = ? WHERE id = ?",
                (quando, str(motivo or "")[:400], quando, project_id),
            )
        return {
            "ok": True,
            "project_id": project_id,
            "titolo": proj.get("title"),
            "quando": quando,
            "spostati": spostati,
            "versioni": len(self.get_project_versions(project_id)),
            "messaggio": "il progetto è nel cestino: può essere ripristinato",
        }

    def elenco_cestino(self) -> list[dict[str, Any]]:
        with self.db.session() as conn:
            righe = conn.execute(
                "SELECT id, title, deleted_at, deleted_reason FROM projects "
                "WHERE deleted_at IS NOT NULL ORDER BY deleted_at DESC"
            ).fetchall()
        elenco: list[dict[str, Any]] = []
        for riga in righe:
            cartella = self._cartella_cestino(riga["id"])
            elenco.append(
                {
                    "id": riga["id"],
                    "titolo": riga["title"],
                    "quando": riga["deleted_at"],
                    "motivo": riga["deleted_reason"],
                    "cartella_presente": (cartella / "progetto").exists(),
                    "export_presente": (cartella / "export").exists(),
                    "versioni": len(self.get_project_versions(riga["id"])),
                }
            )
        return elenco

    def ripristina_progetto(self, project_id: str) -> dict[str, Any]:
        """Riporta un progetto dal cestino, senza sovrascrivere nulla di esistente."""
        import shutil

        from kora_studio.config import EXPORTS_DIR, PROJECTS_DIR

        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Progetto {project_id} non trovato.")
        if not proj.get("deleted_at"):
            return {"ok": True, "project_id": project_id, "era_nel_cestino": False}

        cartella = self._cartella_cestino(project_id)
        conflitti: list[str] = []
        for nome, destinazione in (("progetto", PROJECTS_DIR / project_id), ("export", EXPORTS_DIR / project_id)):
            sorgente = cartella / nome
            if not sorgente.exists():
                continue
            if destinazione.exists():
                conflitti.append(str(destinazione))
                continue
            shutil.move(str(sorgente), str(destinazione))
        if conflitti:
            raise FileExistsError(
                "ripristino interrotto: esistono già cartelle con lo stesso nome — "
                + ", ".join(conflitti)
            )

        with self.db.session() as conn:
            conn.execute(
                "UPDATE projects SET deleted_at = NULL, deleted_reason = '', updated_at = ? WHERE id = ?",
                (utcnow_iso(), project_id),
            )
        return {
            "ok": True,
            "project_id": project_id,
            "era_nel_cestino": True,
            "titolo": proj.get("title"),
            "video": str((EXPORTS_DIR / project_id) / f"{project_id}_reel.mp4"),
        }

    def svuota_cestino(self, project_id: str, *, conferma: str) -> dict[str, Any]:
        """Eliminazione definitiva: serve la conferma esplicita del titolo."""
        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Progetto {project_id} non trovato.")
        if not proj.get("deleted_at"):
            raise ValueError("il progetto non è nel cestino: prima va cestinato")
        titolo = str(proj.get("title") or "").strip()
        if str(conferma or "").strip() != titolo:
            raise PermissionError(
                "conferma non valida: per eliminare definitivamente occorre riscrivere il titolo del progetto"
            )
        esito = self.delete_project(project_id, definitivo=True)
        import shutil

        shutil.rmtree(self._cartella_cestino(project_id), ignore_errors=True)
        esito["definitivo"] = True
        return esito

    def delete_project(self, project_id: str, *, definitivo: bool = False) -> dict[str, Any]:
        """Elimina definitivamente progetto, versioni, job collegati e file generati."""
        import shutil

        from kora_studio.config import EXPORTS_DIR, PROJECTS_DIR

        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Progetto {project_id} non trovato.")
        if not definitivo:
            # 3.7.3 (C9) — «elimina» non distrugge: mette nel cestino
            return self.cestina_progetto(project_id)
        removed_paths: list[str] = []
        for folder in (EXPORTS_DIR / project_id, PROJECTS_DIR / project_id):
            if folder.exists():
                shutil.rmtree(folder, ignore_errors=True)
                removed_paths.append(str(folder))
        imported = self.voice_director._project_voiceover_override(project_id)
        if imported:
            try:
                Path(str(imported["path"])).unlink(missing_ok=True)
                removed_paths.append(str(imported["path"]))
            except OSError:
                pass
        with self.db.session() as conn:
            job_rows = conn.execute("SELECT id FROM jobs WHERE project_id = ?", (project_id,)).fetchall()
            for row in job_rows:
                conn.execute("DELETE FROM job_logs WHERE job_id = ?", (row["id"],))
            conn.execute("DELETE FROM jobs WHERE project_id = ?", (project_id,))
            conn.execute("DELETE FROM project_versions WHERE project_id = ?", (project_id,))
            conn.execute("DELETE FROM reel_history WHERE project_id = ?", (project_id,))
            conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        return {
            "deleted": True,
            "project_id": project_id,
            "title": proj["title"],
            "removed_paths": removed_paths,
        }

    def _scale_storyboard_frames(
        self, scenes: list[StoryboardScene], total_frames: int, fps: int
    ) -> list[StoryboardScene]:
        """Ridistribuisce proporzionalmente i frame delle scene per adattarsi alla durata reale della voce."""
        total_frames = max(len(scenes) * max(1, fps // 2), int(total_frames))
        current = sum(
            max(1, sc.duration_frames or int(round((sc.duration_sec or 3.0) * fps))) for sc in scenes
        )
        factor = (total_frames / current) if current else 1.0
        alloc = [
            max(fps // 2, int(round((sc.duration_frames or int(round((sc.duration_sec or 3.0) * fps))) * factor)))
            for sc in scenes
        ]
        drift = total_frames - sum(alloc)
        idx = 0
        while drift != 0 and alloc:
            slot = idx % len(alloc)
            if drift > 0:
                alloc[slot] += 1
                drift -= 1
            elif alloc[slot] > 1:
                alloc[slot] -= 1
                drift += 1
            idx += 1
            if idx > 10000:
                break
        cursor_frame = 0
        cursor_sec = 0.0
        for sc, frames in zip(scenes, alloc):
            sc.start_frame = cursor_frame
            sc.duration_frames = frames
            sc.duration_sec = round(frames / fps, 3)
            sc.start_sec = round(cursor_sec, 3)
            sc.end_sec = round(cursor_sec + sc.duration_sec, 3)
            cursor_frame += frames
            cursor_sec = sc.end_sec
        return scenes

    def _cut_storyboard_on_speech(
        self,
        scenes: list[StoryboardScene],
        audio_path: Path,
        total_frames: int,
        fps: int,
    ) -> list[StoryboardScene]:
        """3.6.6 — i tagli cadono sulle pause misurate, non in proporzione cieca."""
        from kora_studio.agents.audio_timeline import plan_scene_boundaries, speech_regions

        regions = speech_regions(audio_path, duration_sec=total_frames / fps)
        boundaries = plan_scene_boundaries(regions, len(scenes), total_frames / fps, fps)
        if not boundaries:
            return scenes
        if len(boundaries) != len(scenes) - 1:
            # nessun taglio approssimativo: se i confini non sono esatti si torna
            # alla distribuzione proporzionale già applicata
            return scenes
        edges = [0, *boundaries, total_frames]
        cursor_sec = 0.0
        for index, scene in enumerate(scenes):
            start_frame = edges[index]
            end_frame = edges[index + 1]
            if end_frame <= start_frame:
                continue
            scene.start_frame = start_frame
            scene.end_frame = end_frame
            scene.duration_frames = end_frame - start_frame
            scene.duration_sec = round(scene.duration_frames / fps, 3)
            scene.start_sec = round(start_frame / fps, 3)
            scene.end_sec = round(end_frame / fps, 3)
            cursor_sec = scene.end_sec
        return scenes

    # ------------------------------------------------------------------ #
    # 3.6.6 — timeline canonica (AudioTimelineManager)
    # ------------------------------------------------------------------ #
    @staticmethod
    def project_dir_for(project_id: str) -> Path:
        return PROJECTS_DIR / project_id

    def _build_timeline_for(
        self,
        *,
        project_dir: Path,
        voice_path: Path,
        voice_res: dict[str, Any],
        scenes: list[StoryboardScene],
        fps: int,
        text: Optional[str] = None,
        asr_result: Optional[dict[str, Any]] = None,
        source: str = "",
        allow_storyboard_text: bool = True,
        caption_source: str = "",
    ) -> dict[str, Any]:
        """Costruisce e salva la timeline canonica; unica fonte per mix, caption e QC."""
        manifest = voice_res.get("voice_manifest") or {}
        spoken = (text or "").strip()
        if not spoken and allow_storyboard_text:
            spoken = " ".join(
                (sc.spoken_text or "").strip() for sc in scenes if not sc.is_outro and (sc.spoken_text or "").strip()
            )
        manager = AudioTimelineManager(fps=fps, project_dir=project_dir)
        timeline = manager.build(
            audio_path=voice_path,
            text=spoken or None,
            source=source or str(manifest.get("source") or voice_res.get("source_used") or "tts"),
            is_scene_aligned=bool(manifest.get("is_scene_aligned")),
            start_offset_sec=float(manifest.get("start_offset_sec") or 0.0),
            end_padding_sec=float(manifest.get("end_padding_sec") or 0.0),
            scenes=scenes,
            asr_result=asr_result,
            audio_duration_sec=float(manifest.get("source_duration_sec") or 0.0) or None,
        )
        # 3.6.9 — sottotitoli editoriali: i cue consegnati (SRT/VTT/ASS) devono dire
        # le stesse parole che si vedono nel Reel, non la trascrizione della voce.
        if str(caption_source or "").strip().lower() == "editorial":
            from kora_studio.agents import audio_timeline as _tl

            editorial_cues = _tl.editorial_caption_cues(scenes, fps=fps)
            if editorial_cues:
                timeline["caption_cues"] = editorial_cues
                timeline["caption_cues_source"] = "editorial"
        manager.save(timeline, project_dir)
        return timeline

    def caption_source_for(self, project_id: str) -> str:
        """Testo dei sottotitoli dichiarato per il progetto.

        3.6.9 — default «transcript» (fedeli): finché l'utente non dichiara
        esplicitamente «editorial», il QC considera un sottotitolo diverso dal
        parlato un errore, non una scelta.
        """
        return str(self.db.get_preference(f"caption_source_{project_id}") or "transcript")

    def set_caption_source(self, project_id: str, value: str) -> str:
        """3.6.17 — dichiarazione dei sottotitoli salvata subito.

        Prima la scelta «Testo dei sottotitoli» valeva solo se si premeva
        «Ricalcola allineamento»: chi cambiava il menu e premeva «Verifica
        sincronizzazione» continuava a leggere «conflitti». Ora la scelta è una
        preferenza del progetto, indipendente dalla timeline.
        """
        valido = str(value or "").strip().lower()
        if valido not in ("transcript", "editorial"):
            raise ValueError("Valore non valido: usa transcript o editorial.")
        self.db.set_preference(f"caption_source_{project_id}", valido)
        return valido

    @staticmethod
    def _caption_timings(
        timeline: Optional[dict[str, Any]],
        scenes: list[StoryboardScene],
        fps: int,
    ) -> Optional[dict[int, list[dict[str, Any]]]]:
        """Tempi per l'evidenziazione parola per parola, presi dalla timeline canonica."""
        if not timeline:
            return None
        words = list((timeline.get("transcript") or {}).get("words") or [])
        if not words:
            return None
        # 3.6.7 — se i sottotitoli vengono dalla trascrizione, i tempi si leggono
        # dai segmenti (corrispondenza 1:1), non da una rimappatura per indice.
        from_segments = caption_timings_from_transcript(timeline, scenes)
        if from_segments:
            return from_segments
        timings: dict[int, list[dict[str, Any]]] = {}
        for scene in scenes:
            caption_words = [w for w in (scene.subtitle_text or "").split() if w]
            if not caption_words or scene.is_outro:
                continue
            in_scene = [
                w
                for w in words
                if float(scene.start_sec) - 0.05
                <= (float(w["start_sec"]) + float(w["end_sec"])) / 2
                < float(scene.end_sec) + 0.05
            ]
            if not in_scene:
                continue
            total_caption = len(caption_words)
            total_words = len(in_scene)
            planned: list[dict[str, Any]] = []
            for index in range(total_caption):
                mapped = (
                    index if total_words == total_caption
                    else int(round(index * (total_words - 1) / max(1, total_caption - 1)))
                )
                mapped = max(0, min(total_words - 1, mapped))
                word = in_scene[mapped]
                planned.append(
                    {
                        "start_sec": float(word["start_sec"]),
                        "end_sec": float(word["end_sec"]),
                        "word_index": index,
                        "timing_source": word.get("timing_source", "estimated"),
                    }
                )
            timings[scene.scene_number] = planned
        return timings or None

    # ------------------------------------------------------------------ #
    # 3.6.7 — trascrizione -> scene -> sottotitoli
    # ------------------------------------------------------------------ #
    def apply_transcript_to_scenes(
        self,
        project_id: str,
        timeline: dict[str, Any],
        scenes: Optional[list[StoryboardScene]] = None,
        *,
        mode: str = "transcript",
    ) -> dict[str, Any]:
        """Porta il testo approvato del transcript nelle scene, rispettando i blocchi.

        ``mode="transcript"``: i sottotitoli sono fedeli a ciò che è stato detto.
        ``mode="editorial"``: i sottotitoli restano quelli scritti a mano; cambiano
        solo i tempi (e vengono dichiarati editoriali, non trascrizione).
        """
        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Progetto {project_id} non trovato.")
        working = scenes or [StoryboardScene(**s) for s in proj["storyboard"]]
        segments = (timeline.get("transcript") or {}).get("segments") or []
        if not segments:
            return {"updated_scenes": [], "skipped": [], "mode": mode}
        updated: list[int] = []
        skipped: list[dict[str, Any]] = []
        preserved: list[int] = []
        for scene in working:
            nums = {
                int(seg.get("scene_number"))
                for seg in segments
                if int(seg.get("scene_number") or 0) == int(scene.scene_number)
            }
            if not nums:
                continue
            text = " ".join(
                str(seg.get("text") or "").strip()
                for seg in segments
                if int(seg.get("scene_number") or 0) == int(scene.scene_number)
            ).strip()
            if not text:
                continue
            # i blocchi vivono sulla scena (3.6.x), non su una mappa separata
            scene_lock = getattr(scene, "locks", None) or {}
            if scene_lock.get("caption") and mode == "transcript":
                skipped.append({"scene_number": scene.scene_number, "reason": "sottotitoli bloccati"})
                continue
            # 3.6.9 — prima di riscrivere il testo si guarda cosa c'era: un sottotitolo
            # già diverso dal parlato è una scelta dell'utente (editoriale) e non va
            # distrutta di nascosto: il QC la valuterà e dirà come comportarsi.
            previous_spoken = (scene.spoken_text or "").strip()
            current_caption = (scene.subtitle_text or "").strip()
            faithful_caption = (not current_caption) or current_caption == previous_spoken
            if scene.spoken_text != text:
                scene.spoken_text = text
                updated.append(scene.scene_number)
            if mode == "transcript":
                if faithful_caption:
                    scene.subtitle_text = text
                elif current_caption != text:
                    preserved.append(scene.scene_number)
        if updated:
            with self.db.session() as conn:
                conn.execute(
                    "UPDATE projects SET storyboard_json = ?, updated_at = ? WHERE id = ?",
                    (json.dumps([sc.model_dump() for sc in working], ensure_ascii=False), utcnow_iso(), project_id),
                )
            self.invalidate_preview(project_id)
        return {
            "updated_scenes": updated,
            "skipped": skipped,
            "preserved_captions": preserved,
            "mode": mode,
        }

    def resolve_script_timing(
        self,
        project_id: str,
        script_text: str,
        *,
        asr_level: str = "bilanciato",
    ) -> dict[str, Any]:
        """Allinea un copione noto alla registrazione: ASR + mappatura parola per parola."""
        from kora_studio.agents import asr as asr_mod

        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Progetto {project_id} non trovato.")
        uploaded = self.voice_director._project_voiceover_override(project_id)
        if not uploaded:
            raise ValueError("Nessun audio esterno importato per questo progetto.")
        audio = Path(str(uploaded["path"]))
        try:
            result = asr_mod.transcribe(audio, language="it", level=asr_level)
        except asr_mod.AsrUnavailable as exc:
            return {"ok": False, "alignment": "estimated", "note": str(exc), "mismatches": []}
        asr_dict = result.to_dict()
        fps = max(1, int(proj.get("fps") or DEFAULT_FPS))
        aligned = align_script_to_asr(script_text, asr_dict.get("segments", []) and [
            w for seg in asr_dict.get("segments", []) for w in (seg.get("words") or [])
        ], fps=fps)
        return {
            "ok": bool(aligned["words"]),
            "alignment": "forced_aligned" if aligned["words"] else "estimated",
            "words": aligned["words"],
            "mismatches": aligned["mismatches"],
            "matched": aligned["matched"],
            "engine": result.engine,
            "model": result.model,
            "note": "Copione allineato ai tempi riconosciuti." if aligned["words"] else "Nessuna parola allineata.",
        }

    def rebuild_audio_timeline(
        self,
        project_id: str,
        *,
        script_text: Optional[str] = None,
        use_asr: bool = False,
        asr_level: str = "bilanciato",
        mode: Optional[str] = None,
        caption_source: Optional[str] = None,
    ) -> dict[str, Any]:
        """Ricalcola la timeline del progetto dalla voce realmente presente su disco."""
        from kora_studio.agents import audio_timeline as tl_mod
        from kora_studio.agents import asr as asr_mod

        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Progetto {project_id} non trovato.")
        project_dir = self.project_dir_for(project_id)
        scenes = [StoryboardScene(**s) for s in proj["storyboard"]]
        fps = max(1, int(proj.get("fps") or DEFAULT_FPS))

        uploaded = self.voice_director._project_voiceover_override(project_id)
        if uploaded:
            voice_path = Path(str(uploaded["path"]))
            voice_res: dict[str, Any] = {
                "source_used": "voce_importata_manuale",
                "voice_manifest": {
                    "source": "upload",
                    "is_scene_aligned": False,
                    "start_offset_sec": 0.0,
                    "end_padding_sec": 0.0,
                    "source_duration_sec": float(uploaded.get("duration_sec") or 0.0),
                },
            }
        else:
            voice_path = project_dir / f"voice_{proj.get('voice_id')}_norm.wav"
            if not voice_path.is_file():
                raise ValueError(
                    "Nessuna voce disponibile per il progetto: genera il voiceover o importa un file audio."
                )
            voice_res = {"source_used": "tts", "voice_manifest": {}}

        asr_result: Optional[dict[str, Any]] = None
        asr_note = ""
        text = (script_text or "").strip()
        script_original = text
        requested = mode or ("asr" if use_asr else ("script" if text else "estimated"))
        if requested == "script" and not text:
            raise ValueError(
                "La modalità copione richiede il testo del copione: incollalo per allinearlo alla voce."
            )
        mismatches: list[str] = []
        # 3.6.8 — anche la modalità copione chiama davvero l'ASR: è l'unico modo per
        # sapere *dove* sono state pronunciate le parole. Senza ASR si dichiara stima.
        if requested in ("asr", "auto", "script"):
            try:
                result = asr_mod.transcribe(voice_path, language="it", level=asr_level)
                asr_result = result.to_dict()
                asr_note = f"trascrizione ASR ({result.engine}/{result.model})"
            except asr_mod.AsrUnavailable as exc:
                asr_result = None
                asr_note = (
                    "ASR non disponibile: tempi stimati dentro le pause misurate, "
                    f"nessun allineamento forzato ({exc})"
                    if requested == "script"
                    else f"ASR non disponibile: {exc}"
                )
            if asr_result is not None and text:
                # copione noto: le parole riconosciute fanno da riferimento ai tempi
                flat = [w for seg in asr_result.get("segments", []) for w in (seg.get("words") or [])]
                aligned = align_script_to_asr(text, flat, fps=fps)
                mismatches = [str(m) for m in aligned.get("mismatches") or []]
                if aligned["words"]:
                    aligned_words = aligned["words"]
                    asr_result = {
                        **asr_result,
                        "mismatches": mismatches,
                        "script_text": text,
                        "text": " ".join(w["word"] for w in aligned_words),
                        "segments": [
                            {
                                "text": " ".join(w["word"] for w in aligned_words),
                                "start_sec": aligned_words[0]["start_sec"],
                                "end_sec": aligned_words[-1]["end_sec"],
                                "words": aligned_words,
                            }
                        ],
                    }
                    asr_note += (
                        f" · copione allineato ai tempi riconosciuti ({aligned['matched']} parole"
                        + (f", {len(mismatches)} discordanze" if mismatches else "")
                        + ")"
                    )
                    text = ""
                else:
                    # il copione non somiglia al parlato: non si spaccia l'ASR per
                    # allineamento del copione, si dichiara la stima e le discordanze
                    asr_result = None
                    asr_note += (
                        " · nessuna parola del copione riconosciuta nel parlato: "
                        f"tempi stimati, {len(mismatches)} discordanze dichiarate"
                    )
        elif requested == "estimated" and not text:
            asr_note = "testo dallo storyboard (stima dentro le pause misurate, non trascrizione)"

        # 3.6.8 — se l'utente ha chiesto la trascrizione e il motore non c'è, il testo
        # dello storyboard non viene spacciato per testo pronunciato.
        allow_storyboard_text = not (requested in ("asr", "auto", "script") and asr_result is None)
        # 3.6.9 — la dichiarazione vale già per questo ricalcolo (non solo dal prossimo)
        effective_caption_source = (
            caption_source
            or self.db.get_preference(f"caption_source_{project_id}")
            or "transcript"
        )
        timeline = self._build_timeline_for(
            project_dir=project_dir,
            voice_path=voice_path,
            voice_res=voice_res,
            scenes=scenes,
            fps=fps,
            text=text or None,
            asr_result=asr_result,
            allow_storyboard_text=allow_storyboard_text,
            caption_source=str(effective_caption_source),
        )
        total_sec = sum(s.duration_frames for s in scenes) / fps
        manager = AudioTimelineManager(fps=fps, project_dir=project_dir)
        # 3.6.8 — la scelta dell'utente resta scritta nel progetto: la produzione
        # non deve tornare a stimare dal testo creativo ciò che era stato chiesto all'ASR.
        self.db.set_preference(f"transcript_source_{project_id}", requested)
        if script_original:
            self.db.set_preference(f"transcript_script_{project_id}", script_original)
        if caption_source:
            self.db.set_preference(f"caption_source_{project_id}", caption_source)
        elif not self.db.get_preference(f"caption_source_{project_id}") and uploaded:
            # per un MP3 esterno il sottotitolo fedele è il comportamento predefinito
            self.db.set_preference(f"caption_source_{project_id}", "transcript")
        issues = manager.validate(timeline, total_duration_sec=total_sec)
        transcript = timeline.get("transcript") or {}
        return {
            "project_id": project_id,
            "mode": requested,
            "alignment": transcript.get("alignment"),
            "verified": bool(transcript.get("verified")),
            "verification": transcript.get("verification") or {},
            "mismatches": list(transcript.get("mismatches") or []),
            "caption_source": self.db.get_preference(f"caption_source_{project_id}") or "editorial",
            "timeline": timeline,
            "issues": issues,
            "asr_note": asr_note,
            "audio_sha256": (timeline.get("audio") or {}).get("sha256"),
            "audio_path": str(voice_path),
            "timeline_path": str(project_dir / tl_mod.TIMELINE_FILENAME),
        }

    def apply_uploaded_voiceover(
        self,
        project_id: str,
        audio_path: Path,
        original_filename: str = "",
        script_text: Optional[str] = None,
        use_asr: bool = True,
    ) -> dict[str, Any]:
        """Usa un MP3/WAV prodotto dall'utente (es. sul sito ElevenLabs) e riallinea lo storyboard alla sua durata."""
        from kora_studio.media_tools import probe_media

        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Progetto {project_id} non trovato.")
        probe = probe_media(audio_path)
        duration = float(probe["format"].get("duration", 0.0) or 0.0)
        if duration <= 0.2:
            raise ValueError("File audio non valido o troppo corto (durata non rilevabile).")

        fps = max(1, int(proj.get("fps") or DEFAULT_FPS))
        scenes = [StoryboardScene(**s) for s in proj["storyboard"]]
        total_frames = int(round(duration * fps))
        self._scale_storyboard_frames(scenes, total_frames, fps)
        try:
            # la voce importata è il riferimento temporale: i tagli seguono le pause
            cut_scenes = self._cut_storyboard_on_speech(
                [sc.model_copy(deep=True) for sc in scenes], audio_path, total_frames, fps
            )
            if sum(sc.duration_frames for sc in cut_scenes) == total_frames:
                scenes = cut_scenes
        except Exception:
            pass
        scaled_total = sum(sc.duration_frames for sc in scenes)

        with self.db.session() as conn:
            conn.execute(
                "UPDATE projects SET storyboard_json = ?, total_frames = ?, target_duration_sec = ?, updated_at = ? WHERE id = ?",
                (
                    json.dumps([s.model_dump() for s in scenes], ensure_ascii=False),
                    scaled_total,
                    round(scaled_total / fps, 2),
                    utcnow_iso(),
                    project_id,
                ),
            )
        self.db.set_preference(
            f"voiceover_upload_{project_id}",
            json.dumps(
                {
                    "path": str(audio_path),
                    "filename": original_filename or audio_path.name,
                    "label": f"Voce importata manualmente ({original_filename or audio_path.name})",
                    "duration_sec": round(duration, 3),
                    "uploaded_at": utcnow_iso(),
                },
                ensure_ascii=False,
            ),
        )
        # 3.6.6 — manifest esplicito: la voce importata parte da 0, senza ritardi inventati.
        self.db.set_preference(
            f"voice_manifest_{project_id}",
            json.dumps(
                {
                    "audio_path": str(audio_path),
                    "source": "upload",
                    "is_scene_aligned": False,
                    "start_offset_sec": 0.0,
                    "end_padding_sec": 0.0,
                    "source_duration_sec": round(duration, 3),
                    "effective_duration_sec": round(duration, 3),
                    "timeline_duration_sec": round(scaled_total / fps, 3),
                    "declared": True,
                    "filename": original_filename or audio_path.name,
                },
                ensure_ascii=False,
            ),
        )
        timeline_note = ""
        try:
            # 3.6.8 — un copione non deve spegnere l'ASR: serve a sapere dove cadono
            # le parole. La modalità copione trascrive e poi allinea.
            has_script = bool((script_text or "").strip())
            built = self.rebuild_audio_timeline(
                project_id,
                script_text=(script_text or "").strip() or None,
                use_asr=bool(use_asr),
                mode="script" if has_script else ("asr" if use_asr else "estimated"),
            )
            timeline_note = built.get("asr_note") or ""
        except Exception as exc:  # la timeline non deve mai impedire l'importazione
            timeline_note = f"timeline non calcolata: {exc}"
        self.save_project_snapshot(
            project_id,
            f"Voce importata: {original_filename or audio_path.name} ({duration:.2f}s)"
            + (f" · {timeline_note}" if timeline_note else ""),
            "VoiceDirector",
        )
        project = self.get_project(project_id)  # type: ignore
        if isinstance(project, dict):
            project["timeline_note"] = timeline_note
        return project

    # ------------------------------------------------------------------ #
    # 3.7.3 (C10) — duplicazione e confronto fra revisioni
    # ------------------------------------------------------------------ #
    def _copia_sorgente_in_copia(
        self,
        sorgente: Path,
        destinazione: Path,
        *,
        project_id: str,
        nuovo_id: str,
    ) -> list[dict[str, Any]]:
        """Copia l'albero del sorgente e **toglie** i derivati (RC5.2, A-RC4-08).

        Eseguita sotto `produzione_lock(sorgente)`: nessuna fase del sorgente
        può produrre mentre la copia è in corso (RC5.2, P4). Restituisce il
        registro dei derivati lasciati fuori, con il conteggio dei file.
        """
        derivati_invalidati: list[dict[str, Any]] = []
        import shutil as _shutil

        _shutil.copytree(sorgente, destinazione)
        for residuo in _DERIVATI_FILE:
            percorso = destinazione / residuo
            if percorso.exists():
                derivati_invalidati.append(
                    {
                        "derivato": residuo,
                        "tipo": "file",
                        "motivo": "prodotto dal progetto sorgente: non vale per la copia",
                    }
                )
                percorso.unlink(missing_ok=True)
        for residuo in _DERIVATI_CARTELLE:
            percorso = destinazione / residuo
            if percorso.exists():
                numero = sum(1 for voce in percorso.rglob("*") if voce.is_file())
                derivati_invalidati.append(
                    {
                        "derivato": residuo,
                        "tipo": "cartella",
                        "file": numero,
                        "motivo": "cache/render del progetto sorgente: la copia si rigenera i suoi",
                    }
                )
                _shutil.rmtree(percorso, ignore_errors=True)
        return derivati_invalidati

    def duplica_progetto(self, project_id: str, titolo: Optional[str] = None) -> dict[str, Any]:
        """Una copia autonoma del progetto: stessa timeline, nuova identità.

        I materiali del Vault sono **condivisi** (sono patrimonio, non copie del
        progetto); cartella progetto, export e revisioni sono nuovi, così
        lavorare sulla copia non tocca l'originale.
        """
        import shutil

        from kora_studio.config import PROJECTS_DIR

        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Progetto {project_id} non trovato.")
        nuovo = str(uuid.uuid4().hex)[:10]
        nuovo_id = f"prj_{nuovo}"
        while self.get_project(nuovo_id):
            nuovo = str(uuid.uuid4().hex)[:10]
            nuovo_id = f"prj_{nuovo}"
        adesso = utcnow_iso()
        nuovo_titolo = str(titolo or f"{proj.get('title') or 'Reel'} (copia)")

        sorgente = PROJECTS_DIR / project_id
        destinazione = PROJECTS_DIR / nuovo_id
        # 3.7.5.3 — A-RC4-08: la copia porta con sé il **creativo** (concept, storyboard,
        # piani, preferenze) e niente dei **derivati** (render, anteprime, cache clip,
        # export). Un derivato del sorgente non è valido per la copia: prima veniva
        # copiato e il pannello mostrava un video che il nuovo progetto non aveva mai
        # prodotto.
        # RC5.2 (P4): la duplicazione **rispetta** il ciclo produttivo del sorgente:
        # se il progetto sorgente è in produzione la copia non si fa ora.
        if sorgente.exists():
            with produzione_lock(sorgente, "duplicazione", job_id=f"duplica:{nuovo_id}"):
                derivati_invalidati = self._copia_sorgente_in_copia(
                    sorgente, destinazione, project_id=project_id, nuovo_id=nuovo_id
                )
        else:
            destinazione.mkdir(parents=True, exist_ok=True)
            derivati_invalidati = []
        with self.db.session() as conn:
            riga = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
            if not riga:
                raise KeyError(f"Progetto {project_id} non trovato.")
            colonne = [c for c in riga.keys() if c not in ("id", "title", "created_at", "updated_at")]
            valori = []
            for colonna in colonne:
                if colonna in _DERIVATI_COLONNE:
                    derivati_invalidati.append(
                        {
                            "derivato": colonna,
                            "tipo": "colonna",
                            "motivo": "derivato del progetto sorgente: azzerato nella copia",
                        }
                    )
                    valori.append(_DERIVATI_COLONNE[colonna])
                else:
                    valori.append(riga[colonna])
            campi = ", ".join(["id", "title", "created_at", "updated_at"] + colonne)
            segnaposti = ", ".join(["?"] * (4 + len(colonne)))
            conn.execute(
                f"INSERT INTO projects ({campi}) VALUES ({segnaposti})",
                [nuovo_id, nuovo_titolo, adesso, adesso] + valori,
            )
        self.save_project_snapshot(nuovo_id, f"Duplicato da {project_id}", "KoraDirector")

        # il registro dei derivati invalidati resta su file: chi apre la cartella della
        # copia sa che cosa è stato lasciato fuori e perché (nessun silenzio)
        registro = {
            "protocollo": "kora-derivati-invalidati/1",
            "da": project_id,
            "a": nuovo_id,
            "quando": adesso,
            "derivati": derivati_invalidati,
            "regola": "il creativo si copia, il derivato si rigenera: nessun export valido per un derivato obsoleto",
        }
        (destinazione / "derivati_invalidati.json").write_text(
            json.dumps(registro, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8"
        )

        # 3.7.5.3-rc52 (P6) — ri-derivazione **validata** dei riferimenti assoluti
        # al sorgente rimasti dentro i blob del DB. Mai REPLACE cieco: backup,
        # classificazione e riverifica per ogni colonna.
        rideriva = self._rideriva_riferimenti_duplicato(
            progetto_destinazione=destinazione,
            sorgente_id=project_id,
            nuovo_id=nuovo_id,
            adesso=adesso,
        )

        # la provenienza sta nelle preferenze della copia: revisioni e derivati non si
        # confondono con quelli del sorgente
        copia = self.get_project(nuovo_id) or {}
        preferenze = dict(copia.get("preferences") or {})
        preferenze["duplicazione"] = {
            "da": project_id,
            "quando": adesso,
            "revisione_sorgente": proj.get("current_version"),
            "derivati_invalidati": len(derivati_invalidati),
            "registro": str(destinazione / "derivati_invalidati.json"),
            "riderivazione": str(destinazione / "riderivazione_riferimenti.json"),
            "riderivati": rideriva.get("tot_riscritti"),
        }
        self.salva_preferenze(
            nuovo_id,
            preferenze,
            reason=f"Duplicato da {project_id}: derivati invalidati",
        )

        return {
            "ok": True,
            "da": project_id,
            "project_id": nuovo_id,
            "titolo": nuovo_titolo,
            "derivati_invalidati": derivati_invalidati,
            "registro_derivati": str(destinazione / "derivati_invalidati.json"),
            "riderivazione_riferimenti": str(destinazione / "riderivazione_riferimenti.json"),
            "riderivazione": rideriva,
            "progetto": self.get_project(nuovo_id),
        }

    # ------------------------------------------------------------------ #
    # 3.7.5.3-rc52 (P6) — ri-derivazione validata dei riferimenti assoluti
    # ------------------------------------------------------------------ #
    #: Prefisso dei derivati prodotti dal render/export del sorgente.
    _RC52_DERIVATI_OPERATIVI = (
        "render_manifest.json", "manifest_core.json", "audio_mix.json",
        "render_graph.json", "anteprima.json", "audio_mix.wav", "audio_mix.mp3",
        "remotion_composition.json", "exports", "render", "anteprima",
        "scene_cache", "subtitles", "hyperframes_captions", ".tmp", ".kora_produzione.lock",
    )

    @classmethod
    def _classifica_riferimento(cls, testo: str, *, radice_sorgente: str, radice_nuova: str, radice_dati: str) -> dict[str, Any]:
        """Classifica un singolo stringa-percorso assoluto (P6).

        Nessun percorso viene riscritto senza classificazione esplicita.
        """
        if testo.startswith(radice_nuova):
            return {"classe": "progetto_duplicato", "percorso": testo}
        if testo.startswith(radice_sorgente):
            suffisso = testo[len(radice_sorgente):].lstrip("/")
            primo = suffisso.split("/", 1)[0] if suffisso else ""
            parti = suffisso.split("/", 2)
            immagine = suffisso.lower().endswith((".png", ".webp", ".jpg", ".jpeg", ".bmp"))
            # preview/subtitles/<file>: i testi creativi impaginati dalla preview
            # vivono li'; la classificazione li riconosce come creativi sotto
            # `preview/`, non come riferimenti sconosciuti (A-RC3-B)
            if (
                primo == "preview"
                and len(parti) >= 2
                and parti[1] == "subtitles"
                and immagine
            ):
                return {"classe": "screen_text_creativo", "suffisso": suffisso}
            if primo in cls._RC52_DERIVATI_OPERATIVI:
                sembra_maschera = any(x in suffisso.lower() for x in ("maschera", "mask", "overlay"))
                if primo == "subtitles" and immagine:
                    return {"classe": "screen_text_creativo", "suffisso": suffisso}
                return {"classe": "operativo", "suffisso": suffisso}
            return {"classe": "sconosciuta_interno_sorgente", "suffisso": suffisso}
        if testo.startswith(radice_dati):
            return {"classe": "asset_condiviso", "percorso": testo}
        return {"classe": "esterno_storico", "percorso": testo}

    @staticmethod
    def _cammina_stringhe(nodo: Any):
        """Emette (chiave, percorso, padre, campo) di ogni stringa dell'albero JSON."""
        if isinstance(nodo, dict):
            for chiave, figlio in nodo.items():
                yield from KoraDirector._cammina_stringhe(figlio)
        elif isinstance(nodo, list):
            for figlio in nodo:
                yield from KoraDirector._cammina_stringhe(figlio)
        elif isinstance(nodo, str):
            yield nodo

    def _rideriva_riferimenti_duplicato(
        self,
        *,
        progetto_destinazione: Path,
        sorgente_id: str,
        nuovo_id: str,
        adesso: str,
    ) -> dict[str, Any]:
        """P6: ri-deriva i riferimenti assoluti al sorgente rimasti nel DB.

        Per ognuna delle colonne-blob (edit_plan_json, audio_plan_json,
        preferences_json): backup `*.bak-rc52-<ts>`, classificazione di ogni
        percorso assoluto, riscrittura a prefisso esatto **limitata alle classi
        riscritte**, riverifica a zero residui; in caso di fallimento ripristino
        dal backup. Gli asset condivisi non sono mai toccati (firma inclusa);
        gli esterni_storico sono solo elencati. Se un riferimento
        ``screen_text_creativo`` non trova il gemello nella copia, la copia
        **non si completa**: si solleva errore con il rapporto nominato.
        """
        import json as _json
        import shutil as _shutil

        from kora_studio.config import DATA_DIR, PROJECTS_DIR

        radice_sorgente = str(PROJECTS_DIR / sorgente_id) + "/"
        radice_nuova = str(PROJECTS_DIR / nuovo_id) + "/"
        radice_dati = str(DATA_DIR)
        project_dir = Path(progetto_destinazione)
        backup_dir = project_dir / "blob_backup"
        backup_dir.mkdir(parents=True, exist_ok=True)
        ts = utcnow_iso().replace(':', '').replace('-', '').split('.')[0].replace('+', '').replace('Z', 'Z')

        rapporto: dict[str, Any] = {
            "protocollo": "kora-riderivazione-riferimenti/1",
            "da": sorgente_id,
            "a": nuovo_id,
            "quando": adesso,
            "colonna": {},
            "tot_riscritti": 0,
            "non_verificabili": [],
            "asset_condivisi": [],
            "esterni_storico": [],
            "sconosciuti": [],
            "progetto_duplicato": [],
            "creativi_copiati": [],
        }

        colonne = ("edit_plan_json", "audio_plan_json", "preferences_json")
        with self.db.session() as conn:
            riga = conn.execute(
                "SELECT edit_plan_json, audio_plan_json, preferences_json FROM projects WHERE id = ?",
                (nuovo_id,),
            ).fetchone()
            if not riga:
                raise KeyError(f"Copia {nuovo_id} non trovata subito dopo l'inserimento.")
            testi = {c: (riga[c] or "{}") for c in colonne}

        # --- backup preventivo (file-level, prima di ogni riscrittura)
        for c, testo in testi.items():
            (backup_dir / f"{c}.bak-rc52-{ts}.json").write_text(testo, encoding="utf-8")

        dati: dict[str, Any] = {}
        for c, testo in testi.items():
            try:
                dati[c] = _json.loads(testo)
            except _json.JSONDecodeError as exc:
                rapporto["colonna"][c] = {"errore": f"JSON non parsabile: {exc}"}
                dati[c] = None

        def _riscrive(nodo: Any, stats: dict[str, Any]) -> Any:
            if isinstance(nodo, dict):
                return {k: _riscrive(v, stats) for k, v in nodo.items()}
            if isinstance(nodo, list):
                return [_riscrive(v, stats) for v in nodo]
            if not isinstance(nodo, str):
                return nodo
            if "/" not in nodo:
                return nodo
            classifica = cls = KoraDirector._classifica_riferimento(
                nodo, radice_sorgente=radice_sorgente, radice_nuova=radice_nuova, radice_dati=radice_dati
            )
            classe = classifica["classe"]
            if classe == "operativo":
                stats["operativo"] += 1
                return radice_nuova + classifica["suffisso"]
            if classe == "screen_text_creativo":
                suffisso = classifica["suffisso"]
                gemello = project_dir / suffisso
                if gemello.is_file() and gemello.stat().st_size > 0:
                    stats["screen_text_creativo"] += 1
                    return radice_nuova + suffisso
                # A-RC3-B: il gemello si puo' materializzare dal sorgente in modo
                # automatico e verificabile: si copia il file creativo (testi
                # impaginati dalla preview o dal render) figlia della cartella
                # progetto, senza mai toccare fuori dalla copia.
                sorgente_file = Path(radice_sorgente + suffisso)
                try:
                    sorgente_file = sorgente_file.resolve()
                    dentro_sorgente = str(sorgente_file).startswith(str(Path(radice_sorgente.rstrip("/")).resolve()))
                except OSError:
                    dentro_sorgente = False
                if (
                    dentro_sorgente
                    and sorgente_file.is_file()
                    and sorgente_file.stat().st_size > 0
                    and suffisso.lower().endswith((".png", ".webp", ".jpg", ".jpeg", ".bmp"))
                ):
                    try:
                        gemello.parent.mkdir(parents=True, exist_ok=True)
                        _shutil.copy2(sorgente_file, gemello)
                        import hashlib as _hashlib

                        def _impronta(p: Path) -> str:
                            h = _hashlib.sha256()
                            with open(p, "rb") as maniglia:
                                for blocco in iter(lambda: maniglia.read(1 << 20), b""):
                                    h.update(blocco)
                            return h.hexdigest()

                        if gemello.is_file() and gemello.stat().st_size == sorgente_file.stat().st_size \
                                and _impronta(gemello) == _impronta(sorgente_file):
                            stats["screen_text_creativo"] += 1
                            stats["creativi_copiati"].append(
                                {
                                    "da": str(sorgente_file),
                                    "a": str(gemello),
                                    "byte": gemello.stat().st_size,
                                    "sha256": _impronta(gemello),
                                }
                            )
                            return radice_nuova + suffisso
                        gemello.unlink(missing_ok=True)
                    except OSError:
                        pass
                stats["non_verificabili"].append(str(gemello))
                return nodo  # mai riscritto senza gemello verificato
            if classe == "asset_condiviso":
                percorso = classifica["percorso"]
                firma = Path(percorso).name.startswith("kora_sonic_signature")
                if firma:
                    stats["firma_mai_toccata"] = True
                stats["asset_condivisi"].append(
                    {"percorso": percorso, "esiste": Path(percorso).is_file(), "firma": firma}
                )
                return nodo  # asset condiviso: mai riscritto qui
            if classe == "esterno_storico":
                stats["esterni_storico"].append(classifica["percorso"])
                return nodo
            if classe == "sconosciuta_interno_sorgente":
                stats["sconosciuti"].append(classifica["suffisso"])
                return nodo  # sconosciuta: mai tocca
            if classe == "progetto_duplicato":
                return nodo
            return nodo

        ripristina: dict[str, Any] = {}
        for c, oggetto in dati.items():
            if oggetto is None:
                continue
            stats: dict[str, Any] = {
                "operativo": 0,
                "screen_text_creativo": 0,
                "firma_mai_toccata": False,
                "asset_condivisi": [],
                "esterni_storico": [],
                "sconosciuti": [],
                "non_verificabili": [],
                "creativi_copiati": [],
            }
            nuovo_oggetto = _riscrive(oggetto, stats)
            # riverifica a zero residui per le sole classi riscritte in blocco
            # (operazioni). I testi creativi non verificabili restano per disegno
            # nel blob: sono loro a far fallire esplicitamente la copia più avanti.
            residui = sum(
                1 for s in KoraDirector._cammina_stringhe(nuovo_oggetto) if s.startswith(radice_sorgente)
                and KoraDirector._classifica_riferimento(
                    s, radice_sorgente=radice_sorgente, radice_nuova=radice_nuova, radice_dati=radice_dati
                )["classe"] == "operativo"
            )
            rapporto["colonna"][c] = {
                "operativo_riscritti": stats["operativo"],
                "screen_text_riscritti": stats["screen_text_creativo"],
                "creativi_copiati": stats["creativi_copiati"],
                "non_verificabili": stats["non_verificabili"],
                "asset_condivisi": stats["asset_condivisi"],
                "esterni_storico": stats["esterni_storico"],
                "sconosciuti": stats["sconosciuti"],
                "firma_mai_toccata": stats["firma_mai_toccata"],
                "residui_operativi": residui,
            }
            rapporto["tot_riscritti"] += stats["operativo"] + stats["screen_text_creativo"]
            rapporto["creativi_copiati"] += stats["creativi_copiati"]
            rapporto["non_verificabili"] += stats["non_verificabili"]
            rapporto["asset_condivisi"] += stats["asset_condivisi"]
            rapporto["esterni_storico"] += stats["esterni_storico"]
            rapporto["sconosciuti"] += stats["sconosciuti"]
            try:
                if residui:
                    raise RuntimeError(f"zero-residuo fallito su {c}: {residui} riferimenti residui")
                _test = _json.dumps(nuovo_oggetto, ensure_ascii=False, sort_keys=False)  # round-trip
                _json.loads(_test)
            except Exception as exc:
                # rollback del singolo contenitore dal backup
                (backup_dir / f"{c}.bak-rc52-{ts}.json").replace(backup_dir / f"{c}.restore-{ts}.json")
                ripristina[c] = str(exc)
                with self.db.session() as conn:
                    conn.execute(f"UPDATE projects SET {c} = ? WHERE id = ?", (testi[c], nuovo_id))
                continue
            dati[c] = nuovo_oggetto
            with self.db.session() as conn:
                conn.execute(
                    f"UPDATE projects SET {c} = ? WHERE id = ?",
                    (_json.dumps(nuovo_oggetto, ensure_ascii=False), nuovo_id),
                )

        rapporto["ripristinati"] = ripristina
        rapporto["ok"] = not rapporto["non_verificabili"] and not ripristina
        rapporto_path = project_dir / "riderivazione_riferimenti.json"
        rapporto_path.write_text(
            _json.dumps(rapporto, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8"
        )
        if rapporto["non_verificabili"]:
            # la copia non si completa: il render non partirebbe su riferimenti al sorgente
            raise RuntimeError(
                "Duplicazione non completata: riferimenti creativi non verificabili nella copia: "
                + "; ".join(rapporto["non_verificabili"])
                + f". Rapporto: {rapporto_path}. Il gemello manca perché la cartella `subtitles` è "
                "un derivato e non viene copiata: rigenerare i sottotitoli nella copia o rimuovere "
                "questi campi dal piano. Backup dei blob: " + str(backup_dir)
            )
        if ripristina:
            raise RuntimeError(
                "Duplicazione parziale: ripristinati i blob dal backup per: "
                + ", ".join(ripristina)
                + f". Rapporto: {rapporto_path}"
            )
        return rapporto

    def confronta_versioni(
        self, project_id: str, versione: int, con: Optional[int] = None
    ) -> dict[str, Any]:
        """Differenze leggibili fra due revisioni (o fra una revisione e lo stato attuale)."""
        with self.db.session() as conn:
            riga = conn.execute(
                "SELECT snapshot_json, created_at, summary FROM project_versions "
                "WHERE project_id = ? AND version = ?",
                (project_id, int(versione)),
            ).fetchone()
            if not riga:
                raise KeyError(f"Versione {versione} non trovata per {project_id}")
            if con is None:
                attuale = self.get_project(project_id) or {}
                altro = {
                    "storyboard": attuale.get("storyboard") or [],
                    "preferences": attuale.get("preferences") or {},
                }
                etichetta_altro = "stato attuale"
            else:
                riga2 = conn.execute(
                    "SELECT snapshot_json FROM project_versions WHERE project_id = ? AND version = ?",
                    (project_id, int(con)),
                ).fetchone()
                if not riga2:
                    raise KeyError(f"Versione {con} non trovata per {project_id}")
                altro = json.loads(riga2["snapshot_json"])
                etichetta_altro = f"revisione {con}"
        base = json.loads(riga["snapshot_json"])
        return {
            "confronto": self._differenze(base, altro),
            "revisione": int(versione),
            "con": etichetta_altro,
            "quando": riga["created_at"],
            "sintesi": riga["summary"],
        }

    @staticmethod
    def _differenze(base: dict[str, Any], altro: dict[str, Any]) -> list[dict[str, Any]]:
        """Cosa cambia, scena per scena: testi, durata, materiale, ordine."""
        def scene(dati: dict[str, Any]) -> list[dict[str, Any]]:
            elenco = dati.get("storyboard") or (dati.get("scenes") or [])
            return [s for s in elenco if isinstance(s, dict)]

        prima, dopo = scene(base), scene(altro)
        cambi: list[dict[str, Any]] = []
        for indice in range(max(len(prima), len(dopo))):
            a = prima[indice] if indice < len(prima) else {}
            b = dopo[indice] if indice < len(dopo) else {}
            if not a:
                cambi.append({"scena": indice + 1, "tipo": "aggiunta", "dopo": b.get("scene_number")})
                continue
            if not b:
                cambi.append({"scena": indice + 1, "tipo": "rimozione", "prima": a.get("scene_number")})
                continue
            for campo in ("duration_sec", "selected_asset_id", "camera_motion", "transition"):
                if a.get(campo) != b.get(campo):
                    cambi.append(
                        {
                            "scena": indice + 1,
                            "tipo": "modifica",
                            "campo": campo,
                            "prima": a.get(campo),
                            "dopo": b.get(campo),
                        }
                    )
            testi_a = [str((t or {}).get("testo") or "") for t in (a.get("screen_texts") or [])]
            testi_b = [str((t or {}).get("testo") or "") for t in (b.get("screen_texts") or [])]
            if testi_a != testi_b:
                cambi.append(
                    {"scena": indice + 1, "tipo": "testi", "prima": testi_a, "dopo": testi_b}
                )
        prefs_a = base.get("preferences") or {}
        prefs_b = altro.get("preferences") or {}
        if (prefs_a.get("tipografia") or {}) != (prefs_b.get("tipografia") or {}):
            cambi.append({"tipo": "tipografia", "prima": "impianto precedente", "dopo": "impianto diverso"})
        return cambi

    def get_project_versions(self, project_id: str) -> list[dict[str, Any]]:
        with self.db.session() as conn:
            rows = conn.execute(
                "SELECT id, project_id, version, summary, agent_name, created_at FROM project_versions WHERE project_id = ? ORDER BY version DESC",
                (project_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def restore_project_version(self, project_id: str, target_version: int) -> dict[str, Any]:
        with self.db.session() as conn:
            row = conn.execute(
                "SELECT snapshot_json FROM project_versions WHERE project_id = ? AND version = ?",
                (project_id, target_version),
            ).fetchone()
            if not row:
                raise KeyError(f"Versione {target_version} non trovata per {project_id}")
            snap = json.loads(row["snapshot_json"])
            conn.execute(
                """
                UPDATE projects SET
                    title = ?, theme = ?, preset = ?, production_mode = ?, voice_id = ?,
                    storyboard_json = ?, edit_plan_json = ?, audio_plan_json = ?,
                    qc_report_json = ?, export_bundle_json = ?, output_video_path = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    snap["title"],
                    snap["theme"],
                    snap["preset"],
                    snap["production_mode"],
                    snap["voice_id"],
                    json.dumps(snap["storyboard"], ensure_ascii=False),
                    json.dumps(snap["edit_plan"], ensure_ascii=False),
                    json.dumps(snap["audio_plan"], ensure_ascii=False),
                    json.dumps(snap["qc_report"], ensure_ascii=False),
                    json.dumps(snap["export_bundle"], ensure_ascii=False),
                    snap.get("output_video_path"),
                    utcnow_iso(),
                    project_id,
                ),
            )
        self.save_project_snapshot(
            project_id, f"Ripristino alla versione {target_version}", "KoraDirector"
        )
        return self.get_project(project_id)  # type: ignore

    # ---- Observable Job Runner -------------------------------------------

    def has_active_job(self, project_id: str) -> bool:
        terminal = (
            JobState.COMPLETATO.value,
            JobState.ERRORE.value,
            JobState.RICHIEDE_INTERVENTO.value,
        )
        with self.db.session() as conn:
            row = conn.execute(
                "SELECT id FROM jobs WHERE project_id = ? AND cancelled = 0 AND state NOT IN (?, ?, ?) LIMIT 1",
                (project_id, *terminal),
            ).fetchone()
            return row is not None

    def create_job(self, project_id: str, job_type: str = "full_production") -> dict[str, Any]:
        with self._lock:
            if self.has_active_job(project_id):
                raise RuntimeError(f"Un job di produzione è già attivo per il progetto {project_id}.")
            job_id = f"job_{uuid.uuid4().hex[:10]}"
            now = utcnow_iso()
            with self.db.session() as conn:
                conn.execute(
                    """
                    INSERT INTO jobs (
                        id, project_id, job_type, state, current_step, completed_steps_json,
                        total_steps, checkpoint_json, cancelled, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, 'Inizializzazione', '[]', 9, '{}', 0, ?, ?)
                    """,
                    (job_id, project_id, job_type, JobState.IN_PREPARAZIONE.value, now, now),
                )
        self.log_job(job_id, "INFO", "KoraDirector", f"Job '{job_type}' avviato per progetto {project_id}.")
        return self.get_job(job_id)  # type: ignore

    def log_job(self, job_id: str, level: str, agent: str, message: str) -> None:
        with self.db.session() as conn:
            conn.execute(
                "INSERT INTO job_logs (job_id, level, agent, message, created_at) VALUES (?, ?, ?, ?, ?)",
                (job_id, level, agent, message, utcnow_iso()),
            )

    def _update_job(
        self,
        job_id: str,
        state: JobState,
        step: str,
        completed_steps: list[str],
        checkpoint: Optional[dict[str, Any]] = None,
        error_message: Optional[str] = None,
        intervention_reason: Optional[str] = None,
    ) -> None:
        with self.db.session() as conn:
            conn.execute(
                """
                UPDATE jobs SET
                    state = ?, current_step = ?, completed_steps_json = ?,
                    checkpoint_json = COALESCE(?, checkpoint_json),
                    error_message = ?, intervention_reason = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    state.value,
                    step,
                    json.dumps(completed_steps, ensure_ascii=False),
                    json.dumps(checkpoint, ensure_ascii=False) if checkpoint is not None else None,
                    error_message,
                    intervention_reason,
                    utcnow_iso(),
                    job_id,
                ),
            )

    def cancel_job(self, job_id: str) -> dict[str, Any]:
        # 3.7.4 — il testo dello stato era interpolato nell'SQL e conteneva un
        # apostrofo («dall'utente»): la query falliva sempre e il pulsante
        # «annulla» dell'interfaccia non annullava niente. Ora è un parametro.
        with self.db.session() as conn:
            conn.execute(
                "UPDATE jobs SET cancelled = 1, state = ?, current_step = ?, updated_at = ? WHERE id = ?",
                (JobState.ERRORE.value, "Annullato dall'utente", utcnow_iso(), job_id),
            )
        self.log_job(job_id, "WARN", "KoraDirector", "Job annullato su richiesta dell'utente.")
        return self.get_job(job_id)  # type: ignore

    def get_job(self, job_id: str) -> Optional[dict[str, Any]]:
        with self.db.session() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if not row:
                return None
            logs = conn.execute(
                "SELECT level, agent, message, created_at FROM job_logs WHERE job_id = ? ORDER BY id ASC",
                (job_id,),
            ).fetchall()
            return {
                "id": row["id"],
                "project_id": row["project_id"],
                "job_type": row["job_type"],
                "state": row["state"],
                "current_step": row["current_step"],
                "completed_steps": json.loads(row["completed_steps_json"]),
                "total_steps": row["total_steps"],
                "error_message": row["error_message"],
                "intervention_reason": row["intervention_reason"],
                "checkpoint": json.loads(row["checkpoint_json"]),
                "cancelled": bool(row["cancelled"]),
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "logs": [dict(l) for l in logs],
            }

    def list_jobs(self, project_id: Optional[str] = None) -> list[dict[str, Any]]:
        with self.db.session() as conn:
            if project_id:
                rows = conn.execute(
                    "SELECT id FROM jobs WHERE project_id = ? ORDER BY created_at DESC",
                    (project_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT id FROM jobs ORDER BY created_at DESC LIMIT 30").fetchall()
        return [self.get_job(r["id"]) for r in rows if self.get_job(r["id"])]  # type: ignore

    # ---- 3.7.4.3 — gli stessi argomenti per ogni percorso di montaggio -----

    def firma_per_piano(self, proj: dict[str, Any], scenes: list[Any], durata_sec: float) -> dict[str, Any]:
        """La firma sonora istituzionale, montata **indipendentemente dalla voce**.

        Nel progetto reale (`prj_5a32d5e07a`) il `reel_spec` chiedeva la firma e
        la narrazione era spenta: la firma era legata al ramo del voiceover e
        spariva dal mix (`audio_plan["firma"]` era `null`). Qui la decisione
        arriva da `preferenze`, che la tratta come elemento di brand: si monta
        con la voce spenta, e riusa l'asset approvato senza chiamare Cartesia.
        """
        from kora_studio.agents import firma as _firma
        from kora_studio.agents import sonic_signature

        # 3.7.5.2 — una sola fonte: la decisione canonica (tre stati, predefinita
        # del brand, ripiego sul reel_spec). Nessun ramo la interpreta a modo suo.
        decisione = _firma.decisione(proj or {})
        config = decisione.get("config") or {}
        firma: dict[str, Any] = {
            "richiesta": bool(decisione.get("abilitata")),
            "stato": decisione.get("stato"),
            "origine": decisione.get("origine"),
            "indipendente_dalla_voce": True,
            "motivo": decisione.get("motivo"),
            "chiamate_api": 0,
            "firma_id": decisione.get("firma", {}).get("id"),
            "coerenza": decisione.get("coerenza"),
            "impronta_decisione": decisione.get("impronta"),
        }
        if not decisione.get("abilitata"):
            return firma
        # 3.7.5.3 (Fase 0-ter) — il resolver canonico riceve la decisione intera:
        # la verifica dell'hash e l'eventuale blocco sono suoi, non di questo ramo
        from kora_studio.core import firma_resolver

        risoluzione = firma_resolver.risolvi_per_reel(decisione, client=None)
        durata_firma = float(risoluzione.get("durata_sec") or 0.0)
        ultima = scenes[-1] if scenes else None
        inizio_outro = None
        if ultima is not None and getattr(ultima, "is_outro", False):
            inizio_outro = float(ultima.start_sec)
        # 3.7.5.2 — posizione: intro, outro, fine Reel o secondo dichiarato
        inizio = _firma.posizione_secondi(
            decisione,
            durata_totale=float(durata_sec),
            inizio_outro=inizio_outro,
            durata_firma=durata_firma,
        )
        firma.update(
            {
                "montabile": bool(risoluzione.get("montabile")),
                "file": risoluzione.get("file"),
                "durata_sec": durata_firma,
                "start_sec": inizio,
                "volume": risoluzione.get("volume"),
                "ducking_musica": risoluzione.get("ducking_musica"),
                "dissolvenza_musica_sec": config.get("dissolvenza_musica_sec"),
                "testo": risoluzione.get("testo") or config.get("testo"),
                "posizione": risoluzione.get("posizione") or config.get("posizione"),
                "riuso": bool(risoluzione.get("riuso")),
                "profilo": config.get("profilo"),
                "chiamate_api": int(risoluzione.get("chiamate_api") or 0),
                "sha256": risoluzione.get("sha256"),
                "sha256_atteso": risoluzione.get("sha256_atteso") or sonic_signature.SHA256_UFFICIALE,
                "sha256_verificato": bool(risoluzione.get("sha256_verificato")),
                "integrita": bool(risoluzione.get("sha256_verificato")),
                "integrita_messaggio": (risoluzione.get("blocco") or {}).get("messaggio")
                or risoluzione.get("motivo"),
                "bloccato": bool(risoluzione.get("bloccato")),
                "blocco": risoluzione.get("blocco"),
                "parametri_diversi_dall_approvato": bool(risoluzione.get("parametri_diversi")),
                "coerenza_brand": risoluzione.get("coerenza_brand"),
                "risoluzione": {
                    "contratto": risoluzione.get("contratto"),
                    "protocollo": risoluzione.get("protocollo"),
                },
                "config": config,
            }
        )
        return firma

    def argomenti_testi(self, proj: dict[str, Any], scenes: list[Any]) -> dict[str, Any]:
        """Ciò che serve al montaggio per disegnare i testi come nel pannello."""
        from kora_studio.agents import preferenze as _preferenze

        argomenti = _preferenze.argc_render(proj, scenes=scenes)
        argomenti["sorgenti_testo"] = _preferenze.sorgenti_testo(scenes, self.vault)
        return argomenti

    # ---- Full Autonomous Production Pipeline -----------------------------

    def run_production_pipeline(
        self,
        project_id: str,
        job_id: Optional[str] = None,
        include_subtitles: bool = True,
        include_no_subtitles_variant: bool = False,
        include_no_music_variant: bool = False,
        explicit_paid_authorization: bool = False,
    ) -> dict[str, Any]:
        """Execute observable 9-agent pipeline from project state to verified exported MP4."""
        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Progetto {project_id} non trovato")
        if not job_id:
            job = self.create_job(project_id, "full_production")
            job_id = job["id"]

        project_dir = PROJECTS_DIR / project_id
        project_dir.mkdir(parents=True, exist_ok=True)
        completed: list[str] = []

        def check_cancelled() -> None:
            j = self.get_job(job_id)  # type: ignore
            if j and j["cancelled"]:
                raise InterruptedError("Job annullato dall'utente")

        try:
            # 1. Analisi materiali + Brand Guardian check
            self._update_job(job_id, JobState.ANALISI_MATERIALI, "Verifica Brand Brain e Logo", completed)
            logo = self.vault.get_logo_asset()
            logo_check = self.guardian.validate_logo_asset(logo["original_path"] if logo else None)
            if not logo_check["approved"]:
                self._update_job(
                    job_id,
                    JobState.RICHIEDE_INTERVENTO,
                    "Logo originale mancante",
                    completed,
                    intervention_reason=logo_check["error"],
                )
                self.log_job(job_id, "WARN", "BrandGuardian", logo_check["error"])
                return {"project": self.get_project(project_id), "job": self.get_job(job_id)}
            completed.append("Analisi materiali")
            self.log_job(job_id, "INFO", "BrandGuardian", "Logo originale e identità KORA verificati.")
            check_cancelled()

            # 2. Concept & Storyboard
            self._update_job(job_id, JobState.CONCEPT, "Consolidamento Concept", completed)
            concept_dict = proj.get("concept") or {}
            if not concept_dict:
                concepts = self.creative.ideate_from_theme(
                    proj["theme"], duration_sec=proj["target_duration_sec"]
                )
                concept = concepts[0]
                concept_dict = concept.model_dump()
            else:
                concept = CreativeConcept(**concept_dict)
            completed.append("Concept")
            self.log_job(job_id, "INFO", "CreativeDirector", f"Concept attivo: {concept.title}")
            check_cancelled()

            self._update_job(job_id, JobState.STORYBOARD, "Costruzione Storyboard 25fps", completed)
            raw_sb = proj.get("storyboard") or []
            selected_pref = [
                str(a)
                for a in ((proj.get("preferences") or {}).get("selected_asset_ids") or [])
                if str(a).strip()
            ]
            if raw_sb:
                scenes = [StoryboardScene(**s) for s in raw_sb]
            else:
                scenes = self.creative.build_storyboard(
                    concept,
                    voice_id=proj["voice_id"],
                    fps=proj["fps"],
                    authorized_asset_ids=selected_pref or None,
                )
            # La selezione manuale vincola l'inventario, non la sequenza: nessuna
            # assegnazione ciclica. Le scene fuori inventario vengono ricollocate.
            if selected_pref:
                # 3.6.2 — la provenienza scelta dall'utente vincola davvero il montaggio:
                # con vault_only / upload_only / mixed nessuna scena esce dalla selezione.
                media_mode = normalize_media_selection((proj.get("preferences") or {}).get("media_selection"))
                self.creative.enforce_authorized_inventory(scenes, selected_pref)
                self.log_job(
                    job_id,
                    "INFO",
                    "MediaCurator",
                    f"Inventario autorizzato ({len(selected_pref)} asset · {MEDIA_SELECTION_MODES[media_mode]}): "
                    "il Cinematic Story Director sceglie l'immagine migliore per ogni scena.",
                )
            else:
                self.creative.apply_shot_plans(scenes)
            completed.append("Storyboard")
            self.log_job(
                job_id,
                "INFO",
                "CreativeDirector",
                f"Storyboard pronto: {len(scenes)} scene, {sum(s.duration_frames for s in scenes)} frame esatti ({proj['fps']} fps).",
            )
            check_cancelled()

            # 3. Media Curation & Asset preparation
            self._update_job(job_id, JobState.GENERAZIONE_ASSET, "Selezione e preparazione asset", completed)
            for sc in scenes:
                curated = self.curator.curate_for_scene(sc, theme=proj["theme"])
                if not curated["asset"]:
                    reason = f"Asset mancante per la scena {sc.scene_number}. Caricare almeno una foto o ripresa nel Media Vault."
                    self._update_job(
                        job_id,
                        JobState.RICHIEDE_INTERVENTO,
                        "Asset mancante",
                        completed,
                        intervention_reason=reason,
                    )
                    self.log_job(job_id, "WARN", "MediaCurator", reason)
                    return {"project": self.get_project(project_id), "job": self.get_job(job_id)}
                sc.selected_asset_id = curated["asset"]["id"]
                sc.production_status = "asset_pronto"
            completed.append("Generazione asset")
            self.log_job(job_id, "INFO", "MediaCurator", "Asset autentici assegnati a tutte le scene.")
            check_cancelled()

            # 4. Voiceover FIRST -> measure real speech durations -> lock exact timeline before Sound/Edit
            self._update_job(job_id, JobState.VOICEOVER, f"Preparazione voce ({proj['voice_id']})", completed)
            try:
                voice_res = self.voice_director.prepare_voiceover(
                    scenes=scenes,
                    voice_id=proj["voice_id"],
                    work_dir=project_dir,
                    explicit_paid_authorization=explicit_paid_authorization,
                    project_id=project_id,
                )
            except ValueError as exc:
                # 3.6.10 — la voce non entra nella durata: si ferma QUI, prima del
                # render, con il messaggio per l'utente. Un reel fuori tema scoperto
                # a fine montaggio è precisamente ciò che il preflight evita.
                reason = str(exc)
                self._update_job(
                    job_id,
                    JobState.RICHIEDE_INTERVENTO,
                    "Voce non compatibile con la durata",
                    completed,
                    intervention_reason=reason,
                )
                self.log_job(job_id, "WARN", "VoiceDirector", reason)
                return {"project": self.get_project(project_id), "job": self.get_job(job_id)}
            speech_durs = voice_res.get("speech_durations_by_scene") or {}
            if speech_durs and proj.get("production_mode", "AUTO") == ProductionMode.AUTO.value:
                target_frames = int(round(proj["target_duration_sec"] * proj["fps"]))
                registro_sync: dict = {}
                synced_scenes = self.voice_director.sync_scenes_to_speech_pacing(
                    scenes,
                    fps=proj["fps"],
                    measured_durations=speech_durs,
                    target_total_frames=target_frames,
                    registro=registro_sync,
                )
                voice_res["durate_modificate"] = registro_sync.get("durate_modificate") or []
                if [s.duration_frames for s in synced_scenes] != [s.duration_frames for s in scenes]:
                    scenes = synced_scenes
                    voice_res = self.voice_director.prepare_voiceover(
                        scenes=scenes,
                        voice_id=proj["voice_id"],
                        work_dir=project_dir,
                        explicit_paid_authorization=explicit_paid_authorization,
                        project_id=project_id,
                    )
                    self.log_job(
                        job_id,
                        "INFO",
                        "VoiceDirector",
                        f"Timeline riallineata alla durata vocale reale ({sum(s.duration_frames for s in scenes)} frame esatti).",
                    )
            if voice_res.get("substitution_notice"):
                self.log_job(job_id, "WARN", "VoiceDirector", voice_res["substitution_notice"])
            else:
                self.log_job(job_id, "INFO", "VoiceDirector", f"Voiceover pronto ({voice_res['status']}).")
            completed.append("Voiceover")
            check_cancelled()

            # 4b. 3.6.6 — timeline canonica: voce, scene e sottotitoli leggono gli stessi tempi
            fps_now = max(1, int(proj["fps"]))
            total_sec = sum(s.duration_frames for s in scenes) / fps_now
            voice_path = Path(voice_res["audio_path"]) if voice_res.get("audio_path") else None
            timeline: Optional[dict[str, Any]] = None
            timeline_mgr = AudioTimelineManager(fps=fps_now, project_dir=project_dir)
            if voice_path and voice_path.is_file():
                # 3.6.8 — se l'utente ha chiesto ASR/copione, la produzione non
                # ripiega sul testo creativo: usa il copione salvato o resta senza parole.
                requested_source = (
                    self.db.get_preference(f"transcript_source_{project_id}") or "estimated"
                )
                saved_script = (
                    self.db.get_preference(f"transcript_script_{project_id}") or ""
                ).strip()
                allow_storyboard_text = requested_source not in ("asr", "script")
                timeline = self._build_timeline_for(
                    project_dir=project_dir,
                    voice_path=voice_path,
                    voice_res=voice_res,
                    scenes=scenes,
                    fps=fps_now,
                    text=saved_script or None,
                    allow_storyboard_text=allow_storyboard_text,
                    caption_source=self.caption_source_for(project_id),
                )
                if not allow_storyboard_text and not (timeline.get("transcript") or {}).get("words"):
                    self.log_job(
                        job_id,
                        "WARN",
                        "AudioTimeline",
                        "Nessuna trascrizione disponibile per questa voce: la timeline resta "
                        "senza parole (nessun testo inventato). Installa il motore ASR "
                        "(./installa_asr.sh) o fornisci il copione.",
                    )
                issues = timeline_mgr.validate(timeline, total_duration_sec=total_sec)
                blocking_issues = [i for i in issues if i["severity"] == "error"]
                for issue in issues:
                    self.log_job(
                        job_id,
                        "WARN" if issue["severity"] == "warning" else "ERROR",
                        "AudioTimeline",
                        issue["message"],
                    )
                if blocking_issues:
                    reason = " ".join(i["message"] for i in blocking_issues)
                    self._update_job(
                        job_id,
                        JobState.RICHIEDE_INTERVENTO,
                        "Conflitto di sincronizzazione",
                        completed,
                        intervention_reason=reason,
                    )
                    return {"project": self.get_project(project_id), "job": self.get_job(job_id)}
                # 3.6.9 — stessa fonte della verità usata dal QC (prima qui il default era
                # «editorial» e il QC riceveva «transcript»: due risposte diverse allo stesso
                # progetto). Il default è «transcript»: i sottotitoli fedeli si riallineano,
                # quelli editoriali non vengono toccati.
                caption_source = self.caption_source_for(project_id)
                if caption_source == "transcript" and (timeline.get("transcript") or {}).get("segments"):
                    applied = self.apply_transcript_to_scenes(
                        project_id, timeline, scenes, mode="transcript"
                    )
                    if applied.get("updated_scenes"):
                        self.log_job(
                            job_id,
                            "INFO",
                            "AudioTimeline",
                            f"Sottotitoli allineati al testo pronunciato nelle scene "
                            f"{applied['updated_scenes']}.",
                        )
                    if applied.get("preserved_captions"):
                        self.log_job(
                            job_id,
                            "INFO",
                            "AudioTimeline",
                            "Sottotitoli editoriali mantenuti nelle scene "
                            f"{applied['preserved_captions']}: non sono stati riscritti con "
                            "il testo pronunciato (il Controllo Qualità li dichiara).",
                        )
                source = (timeline.get("transcript") or {}).get("alignment")
                words = len((timeline.get("transcript") or {}).get("words") or [])
                self.log_job(
                    job_id,
                    "INFO",
                    "AudioTimeline",
                    f"Timeline canonica: {timeline['total_frames']} frame · {words} parole · "
                    f"allineamento «{source}» · {len(timeline.get('caption_cues') or [])} cue.",
                )

            # 5. Sound Design & Mix
            self._update_job(job_id, JobState.SOUND_DESIGN, "Sound design e mix audio", completed)
            existing_ap = proj.get("audio_plan") or {}
            pref_music_id = (existing_ap.get("music") or {}).get("id")
            # 3.7.4.3 — tutte le preferenze lette una volta sola, con la loro
            # provenienza: voce, firma, testi. Il manifest le riporta.
            from kora_studio.agents import preferenze as _preferenze

            preferenze_progetto = _preferenze.risolvi(proj)
            for conflitto in preferenze_progetto.get("conflitti") or []:
                self.log_job(
                    job_id,
                    "INFO",
                    "Preferenze",
                    f"{' vs '.join(conflitto['chiavi'])} → vince «{conflitto['risoluzione']}»: "
                    f"{conflitto['nota']}",
                )
            # 3.7.4.3 — la firma sonora non dipende dalla narrazione: entra nel
            # piano anche quando la voce è spenta (`senza_voce: true`).
            firma_piano = self.firma_per_piano(proj, scenes, total_sec)
            if firma_piano.get("richiesta"):
                self.log_job(
                    job_id,
                    "INFO",
                    "SoundDesigner",
                    "Firma sonora: "
                    + (
                        f"montata a {firma_piano.get('start_sec')} s, "
                        f"{float(firma_piano.get('durata_sec') or 0):.2f} s, "
                        f"integrità {'ok' if firma_piano.get('integrita') else 'da verificare'}"
                        if firma_piano.get("montabile")
                        else f"non montabile ({firma_piano.get('motivo')})"
                    ),
                )
            else:
                self.log_job(
                    job_id,
                    "INFO",
                    "SoundDesigner",
                    f"Firma sonora: {firma_piano.get('motivo') or 'non richiesta'}",
                )
            audio_plan = self.sound_designer.plan_audio(
                scenes=scenes,
                preset=proj["preset"],
                preferred_music_id=pref_music_id,
                include_music=existing_ap.get("include_music", True),
                music_start_sec=float(existing_ap.get("music_start_sec") or 0.0),
                music_volume=existing_ap.get("music_volume"),
                voice_volume=float(existing_ap.get("voice_volume") or 1.05),
                firma=firma_piano,
                clip_audio=(existing_ap.get("clip_audio") or []),
            )
            mix_wav = project_dir / "audio_mix.wav"
            if voice_res.get("voice_manifest"):
                audio_plan["voice_manifest"] = voice_res["voice_manifest"]
            try:
                self.sound_designer.render_mix(
                    total_duration_sec=total_sec,
                    audio_plan=audio_plan,
                    voice_audio_path=voice_path,
                    output_wav=mix_wav,
                )
            except VoiceTruncationError as exc:
                self._update_job(
                    job_id,
                    JobState.RICHIEDE_INTERVENTO,
                    "Voce più lunga del Reel",
                    completed,
                    intervention_reason=str(exc),
                )
                self.log_job(job_id, "WARN", "SoundDesigner", str(exc))
                return {"project": self.get_project(project_id), "job": self.get_job(job_id)}
            self.mark_audio_built(project_id, note=f"job {job_id}")
            completed.append("Sound design")
            self.log_job(job_id, "INFO", "SoundDesigner", "Mix audio (voce + musica CC0 + SFX) normalizzato senza clipping.")
            check_cancelled()

            # 6. Montaggio & Rendering
            self._update_job(job_id, JobState.MONTAGGIO, "Color grading e composizione scene", completed)
            completed.append("Montaggio")
            self._update_job(job_id, JobState.RENDERING, "Rendering MP4 1080x1920 25fps", completed)
            rendered_mp4 = project_dir / f"{project_id}_preview.mp4"
            prefs = proj.get("preferences") or {}
            total_frames = sum(sc.duration_frames for sc in scenes)
            try:
                from kora_studio.agents.cinematic_editor import render_timeout_seconds

                self.log_job(
                    job_id,
                    "INFO",
                    "CinematicEditor",
                    f"Montaggio: {total_frames} frame a {proj['fps']} fps "
                    f"(limite {render_timeout_seconds(total_frames)} s, x264 veryfast). "
                    "Le scene sono già in cache: un nuovo tentativo ripete solo il montaggio.",
                )
            except Exception:
                pass
            caption_style = prefs.get("caption_style")
            if isinstance(caption_style, dict):
                caption_style = caption_style.get("preset")
            caption_overrides = prefs.get("caption_overrides")
            hyperframes_cfg = prefs.get("hyperframes")
            # 3.7.4.3 — il difetto misurato sul progetto reale: qui il montaggio
            # veniva chiamato **senza** la tipografia salvata nello Studio, quindi
            # gli override di scena non arrivavano mai a FFmpeg (scena 3: 70 px nel
            # pannello, 60 px nel video). Ora gli argomenti arrivano da un solo
            # posto (`preferenze`), gli stessi che usa la produzione da JSON.
            argomenti_testi = self.argomenti_testi(proj, scenes)
            from kora_studio.agents import render_state as _render_state

            progetto_per_impronta = {
                **proj,
                "storyboard": [scena.model_dump() for scena in scenes],
            }
            impronta_render = _render_state.impronta_progetto(
                progetto_per_impronta, scene=scenes, impianto=argomenti_testi["tipografia"]
            )
            self.log_job(
                job_id,
                "INFO",
                "TypographyStudio",
                "Tipografia al montaggio: "
                f"{len(argomenti_testi['tipografia'].get('scene') or {})} scene con override, "
                f"contrasto {'automatico' if argomenti_testi['contrasto_auto'] else 'manuale'}, "
                f"soglia {argomenti_testi['rapporto_contrasto_minimo']}:1.",
            )
            edit_res = self.editor.render_reel(
                caption_timings=self._caption_timings(timeline, scenes, fps_now),
                project_id=project_id,
                title=proj["title"],
                scenes=scenes,
                preset=proj["preset"],
                project_dir=project_dir,
                audio_mix_path=mix_wav,
                output_mp4=rendered_mp4,
                include_subtitles=include_subtitles,
                fps=proj["fps"],
                caption_style=caption_style,
                hyperframes=hyperframes_cfg,
                caption_overrides=caption_overrides,
                **argomenti_testi,
            )
            completed.append("Rendering")
            self.log_job(
                job_id,
                "INFO",
                "CinematicEditor",
                f"Render completato in {edit_res.get('render_seconds', 0)} s: {rendered_mp4.name}",
            )
            check_cancelled()

            # 7. Controllo qualità & Export Bundle
            self._update_job(job_id, JobState.CONTROLLO_QUALITA, "Verifica tecnica, visiva e narrativa", completed)
            proj_updated = {
                **proj,
                "concept": concept_dict,
                "storyboard": [s.model_dump() for s in scenes],
                "edit_plan": {**edit_res, "voice": voice_res},
                "audio_plan": audio_plan,
            }
            bundle = self.export_manager.export_bundle(
                project=proj_updated,
                scenes=scenes,
                project_dir=project_dir,
                main_mp4=rendered_mp4,
                voice_audio_path=voice_path,
                audio_plan=audio_plan,
                include_no_subtitles_variant=include_no_subtitles_variant,
                include_no_music_variant=include_no_music_variant,
                fps=proj["fps"],
                caption_source=self.caption_source_for(project_id),
            )
            completed.append("Controllo qualità")

            # Persist final state & usage tracking
            used_assets = [s.selected_asset_id for s in scenes if s.selected_asset_id]
            self.vault.mark_project_usage(used_assets, project_id)
            self.creative.anti_rep.record_reel(
                project_id=project_id,
                title=proj["title"],
                theme=proj["theme"],
                hook=concept.hook,
                ending=concept.ending,
                phrases=[s.subtitle_text for s in scenes if s.subtitle_text],
                asset_ids=used_assets,
                music_id=(audio_plan.get("music") or {}).get("id"),
                preset=proj["preset"],
            )

            with self.db.session() as conn:
                conn.execute(
                    """
                    UPDATE projects SET
                        status = ?, concept_json = ?, storyboard_json = ?,
                        edit_plan_json = ?, audio_plan_json = ?, qc_report_json = ?,
                        export_bundle_json = ?, output_video_path = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        JobState.COMPLETATO.value,
                        json.dumps(concept_dict, ensure_ascii=False),
                        json.dumps([s.model_dump() for s in scenes], ensure_ascii=False),
                        json.dumps(proj_updated["edit_plan"], ensure_ascii=False),
                        json.dumps(audio_plan, ensure_ascii=False),
                        json.dumps(bundle["qc"], ensure_ascii=False),
                        json.dumps(bundle, ensure_ascii=False),
                        bundle["reel_mp4"],
                        utcnow_iso(),
                        project_id,
                    ),
                )
            revisione_render = self.save_project_snapshot(
                project_id, "Produzione completata e verificata QC", "ExportManager"
            )
            # 3.7.4.3 — il contrassegno del render: senza di esso «il video è
            # aggiornato?» non aveva risposta e ogni scheda di esportazione
            # dichiarava `revisione: null`.
            try:
                _render_state.scrivi(
                    project_dir,
                    project=progetto_per_impronta,
                    impronta_usata=impronta_render,
                    mp4=rendered_mp4,
                    revisione=revisione_render,
                    extra={
                        "preferenze": preferenze_progetto,
                        "firma": firma_piano,
                        "tipografia": {
                            "scene_con_override": sorted(
                                str(k) for k in (argomenti_testi["tipografia"].get("scene") or {})
                            ),
                            "contrasto_automatico": argomenti_testi["contrasto_auto"],
                            "rapporto_minimo": argomenti_testi["rapporto_contrasto_minimo"],
                        },
                        "audio": {
                            "firma": bool((audio_plan.get("firma") or {}).get("file_path")),
                            "firma_sha256": (audio_plan.get("firma") or {}).get("sha256")
                            or firma_piano.get("sha256"),
                            "voce": bool(voice_path),
                        },
                    },
                )
            except Exception as exc:  # il contrassegno non deve far fallire un render riuscito
                self.log_job(
                    job_id,
                    "WARN",
                    "RenderState",
                    f"Contrassegno del render non scritto: {exc}",
                )
            self._update_job(
                job_id,
                JobState.COMPLETATO,
                "Completato",
                completed,
                checkpoint={"reel_mp4": bundle["reel_mp4"]},
            )
            self.log_job(job_id, "INFO", "ExportManager", f"Esportazione verificata pronta: {bundle['reel_mp4']}")

            # Copia automatica nella cartella di destinazione scelta alla creazione del progetto
            dest_pref = (self.get_project(project_id) or {}).get("preferences", {}).get("destination_dir")
            if dest_pref:
                try:
                    exported = self.export_project_bundle(project_id, dest_pref, archive=False)
                    self.log_job(
                        job_id,
                        "INFO",
                        "ExportManager",
                        f"Reel copiato nella cartella scelta: {exported['destination']}",
                    )
                except Exception as exc:
                    self.log_job(
                        job_id,
                        "WARN",
                        "ExportManager",
                        f"Cartella di destinazione non raggiungibile ({exc}): il Reel resta in kora_data/exports.",
                    )
            return {"project": self.get_project(project_id), "job": self.get_job(job_id)}

        except InterruptedError as exc:
            self.log_job(job_id, "WARN", "KoraDirector", str(exc))
            return {"project": self.get_project(project_id), "job": self.get_job(job_id)}
        except Exception as exc:
            self._update_job(
                job_id,
                JobState.ERRORE,
                "Errore di produzione",
                completed,
                error_message=str(exc),
            )
            with self.db.session() as conn:
                conn.execute(
                    "UPDATE projects SET status = ?, updated_at = ? WHERE id = ?",
                    (JobState.ERRORE.value, utcnow_iso(), project_id),
                )
            self.log_job(job_id, "ERROR", "KoraDirector", f"Errore: {exc}")
            return {"project": self.get_project(project_id), "job": self.get_job(job_id)}

    # --------------------------------------------------------- Cinematic Preview
    def collega_materiali(
        self,
        project_id: str,
        associazioni: dict[int, str],
        *,
        motivo: str = "Materiali ricollegati",
    ) -> dict[str, int]:
        """3.6.22 — assegna ai numeri di scena gli asset trovati (ricollega).

        `associazioni` è `{numero_scena: asset_id}`. Restituisce quante scene sono
        state davvero cambiate: nessun conteggio gonfiato per le scene già a posto.
        """
        if not associazioni:
            return {"scene_collegate": 0, "scene_richieste": 0}
        _progetto, scene = self._project_scenes(project_id)
        cambiate = 0
        richieste = 0
        for scena in scene:
            asset_id = associazioni.get(scena.scene_number)
            if not asset_id:
                continue
            richieste += 1
            if scena.selected_asset_id != asset_id:
                scena.selected_asset_id = asset_id
                cambiate += 1
        if cambiate:
            self._persist_scenes(project_id, scene, motivo)
        return {"scene_collegate": cambiate, "scene_richieste": richieste}

    def _project_scenes(self, project_id: str) -> tuple[dict[str, Any], list[StoryboardScene]]:
        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Progetto {project_id} non trovato")
        scenes = [StoryboardScene(**s) for s in (proj.get("storyboard") or [])]
        if not scenes:
            raise ValueError("Storyboard assente: progetta prima il Reel.")
        from kora_studio.agents.scene_editor import ensure_scene_uids

        if any(not s.scene_uid for s in scenes):
            ensure_scene_uids(scenes)
            self._persist_scenes(project_id, scenes, "Identità stabili delle scene")
        return proj, scenes

    def salva_preferenze(self, project_id: str, preferenze: dict[str, Any], reason: str = "") -> None:
        """3.7.2 — scrive `preferences_json` e lascia una versione ripristinabile.

        Serve al Typography Studio (e a ogni altro pannello che salva impostazioni
        di progetto): una scrittura che non crea uno snapshot non è annullabile,
        e un pannello senza ritorno indietro non è uno strumento.
        """
        with self.db.session() as conn:
            conn.execute(
                "UPDATE projects SET preferences_json = ?, updated_at = ? WHERE id = ?",
                (json.dumps(preferenze, ensure_ascii=False), utcnow_iso(), project_id),
            )
        self.save_project_snapshot(project_id, reason or "Preferenze aggiornate", "Preferenze")

    def _persist_scenes(self, project_id: str, scenes: list[StoryboardScene], reason: str) -> None:
        with self.db.session() as conn:
            conn.execute(
                "UPDATE projects SET storyboard_json = ?, updated_at = ? WHERE id = ?",
                (
                    json.dumps([s.model_dump() for s in scenes], ensure_ascii=False),
                    utcnow_iso(),
                    project_id,
                ),
            )
        self.save_project_snapshot(project_id, reason, "CinematicPreview")

    @staticmethod
    def firma_impronta(progetto: Optional[dict[str, Any]]) -> str:
        """L'impronta della decisione sulla firma: entra nel mix e nella cache.

        3.7.5.2 — senza questa riga accendere la firma non rendeva obsoleto né il
        mix né l'anteprima: il file vecchio restava «valido» e il Reel usciva
        senza firma pur dichiarandola.
        """
        from kora_studio.agents import firma as _firma

        try:
            return str(_firma.decisione(progetto or {}).get("impronta") or "")
        except Exception:
            return ""

    @staticmethod
    def audio_signature(
        scenes: list[StoryboardScene],
        fps: int = DEFAULT_FPS,
        firma_sig: str = "",
    ) -> str:
        """Impronta dei contenuti da cui dipende il mix: testo, voce, durata, ordine.

        3.7.5.2 — `firma_sig` porta l'impronta della decisione sulla firma: se
        cambia (accesa, spenta, altro asset, altro volume), il mix è obsoleto e
        l'anteprima non riusa più un audio che non corrisponde.
        """
        import hashlib

        payload = {
            "scene": [
                {
                    "n": scene.scene_number,
                    "text": scene.spoken_text.strip(),
                    "sub": scene.subtitle_text.strip(),
                    "voice": scene.voice_id,
                    "frames": scene.duration_frames,
                    "outro": scene.is_outro,
                }
                for scene in scenes
            ],
            "firma": str(firma_sig or ""),
        }
        return hashlib.sha256(
            json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()[:16]

    def audio_state(self, project_id: str) -> dict[str, Any]:
        """Il mix audio è valido solo se corrisponde ai contenuti attuali.

        Un file che esiste non è per forza aggiornato: senza sidecar di
        corrispondenza viene considerato di stato sconosciuto, non «buono».
        """
        project_dir = PROJECTS_DIR / project_id
        mix = project_dir / "audio_mix.wav"
        sidecar = project_dir / "audio_mix.json"
        if not mix.is_file():
            return {"state": "assente", "valid": False, "path": None, "detail": "nessun mix audio"}
        try:
            proj, scenes = self._project_scenes(project_id)
        except Exception:
            return {"state": "sconosciuto", "valid": False, "path": None, "detail": "storyboard non leggibile"}
        current = self.audio_signature(
            scenes,
            int(proj.get("fps") or DEFAULT_FPS),
            firma_sig=self.firma_impronta(proj),
        )
        stored = {}
        if sidecar.is_file():
            try:
                stored = json.loads(sidecar.read_text(encoding="utf-8"))
            except Exception:
                stored = {}
        if not stored:
            # Progetti creati prima dell'impronta: si accetta il mix solo se è più
            # recente dell'ultima modifica allo storyboard, e lo si dichiara.
            try:
                from datetime import datetime

                updated = proj.get("updated_at") or ""
                updated_ts = datetime.fromisoformat(str(updated).replace("Z", "+00:00")).timestamp()
            except Exception:
                updated_ts = 0.0
            if mix.stat().st_mtime >= updated_ts > 0:
                return {
                    "state": "legacy_coerente",
                    "valid": True,
                    "path": str(mix),
                    "detail": "mix più recente dell'ultima modifica: coerenza dedotta dalla data (nessuna impronta)",
                }
            return {
                "state": "sconosciuto",
                "valid": False,
                "path": str(mix),
                "detail": "mix presente ma senza impronta e più vecchio dello storyboard: da rigenerare",
            }
        if stored.get("signature") != current:
            return {
                "state": "obsoleto",
                "valid": False,
                "path": str(mix),
                "detail": "il testo o la voce sono cambiati dopo la creazione del mix",
            }
        return {"state": "aggiornato", "valid": True, "path": str(mix), "detail": "mix coerente con lo storyboard"}

    def mark_audio_built(self, project_id: str, note: str = "") -> None:
        """Scrive l'impronta accanto al mix appena generato."""
        project_dir = PROJECTS_DIR / project_id
        try:
            proj, scenes = self._project_scenes(project_id)
            payload = {
                "signature": self.audio_signature(
                    scenes,
                    int(proj.get("fps") or DEFAULT_FPS),
                    firma_sig=self.firma_impronta(proj),
                ),
                "firma": self.firma_impronta(proj),
                "scene_count": len(scenes),
                "built_at": utcnow_iso(),
                "note": note,
            }
            (project_dir / "audio_mix.json").write_text(
                json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception:
            pass

    def invalidate_audio(self, project_id: str, reason: str = "") -> dict[str, Any]:
        """Marchia il mix come obsoleto (il file resta recuperabile, ma non viene riusato)."""
        project_dir = PROJECTS_DIR / project_id
        sidecar = project_dir / "audio_mix.json"
        payload: dict[str, Any] = {"state": "obsoleto", "reason": reason, "invalidated_at": utcnow_iso()}
        try:
            if sidecar.is_file():
                try:
                    previous = json.loads(sidecar.read_text(encoding="utf-8"))
                except Exception:
                    previous = {}
                payload = {**previous, **payload}
            sidecar.parent.mkdir(parents=True, exist_ok=True)
            sidecar.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
        return payload

    def invalidate_preview(self, project_id: str) -> None:
        """Uno storyboard modificato rende l'anteprima precedente non più valida."""
        manifest = PROJECTS_DIR / project_id / "preview" / "preview_manifest.json"
        try:
            if manifest.is_file():
                manifest.unlink()
        except Exception:
            pass

    def render_scene_preview(self, project_id: str, scene_number: int) -> dict[str, Any]:
        """Anteprima di una sola scena, a bassa risoluzione e in cache.

        Non tocca il Reel completo: serve a controllare una modifica prima di
        rigenerare tutto. Il risultato è etichettato con la revisione corrente.
        """
        # RC5.2 (P4): anche l'anteprima muta la cache del progetto → sotto lock
        with produzione_lock(PROJECTS_DIR / project_id, "anteprima_scena", job_id=None):
            return self._render_scene_preview_blocco(project_id, scene_number)

    def _render_scene_preview_blocco(self, project_id: str, scene_number: int) -> dict[str, Any]:
        from kora_studio.agents.cinematic_editor import (
            PRESET_DEFINITIONS,
            PREVIEW_CRF,
            PREVIEW_FPS,
            PREVIEW_HEIGHT,
            PREVIEW_WIDTH,
        )
        from kora_studio.db.models import EditingPreset

        proj, scenes = self._project_scenes(project_id)
        scene = next((s for s in scenes if s.scene_number == int(scene_number)), None)
        if scene is None:
            raise KeyError(f"Scena {scene_number} non trovata")
        project_dir = PROJECTS_DIR / project_id
        preset_cfg = PRESET_DEFINITIONS.get(
            proj.get("preset") or "", PRESET_DEFINITIONS[EditingPreset.CINEMATIC_IDENTITY.value]
        )
        clip, stat = self.editor._render_scene_clip(
            scene,
            preset_cfg,
            project_dir / "scene_cache",
            fps=PREVIEW_FPS,
            width=PREVIEW_WIDTH,
            height=PREVIEW_HEIGHT,
            crf=PREVIEW_CRF,
        )
        return {
            "project_id": project_id,
            "scene_number": scene.scene_number,
            "scene_uid": scene.scene_uid,
            "resolution": f"{PREVIEW_WIDTH}x{PREVIEW_HEIGHT}",
            "fps": PREVIEW_FPS,
            "duration_sec": round(scene.duration_frames / PREVIEW_FPS, 3),
            "duration_frames": scene.duration_frames,
            "revision": self.audio_signature(
                scenes,
                int(proj.get("fps") or DEFAULT_FPS),
                firma_sig=self.firma_impronta(proj),
            ),
            "clip": str(clip),
            "url": f"/api/projects/{project_id}/scenes/{scene.scene_number}/preview/video",
            "audio_status": self.audio_state(project_id).get("state"),
            "cache_hit": bool(stat.get("cache_hit")),
        }

    def preview_readiness(self, project_id: str) -> dict[str, Any]:
        return self.scene_editor.readiness(project_id)

    def project_progress(self, project_id: str) -> dict[str, Any]:
        return self.scene_editor.progress(project_id)

    def render_preview(self, project_id: str, force: bool = False) -> dict[str, Any]:
        """Low-res Cinematic Preview with one review card per scene (cached)."""
        # RC5.2 (P4): sotto lock del progetto come il montaggio e l'export
        with produzione_lock(PROJECTS_DIR / project_id, "anteprima", job_id=None):
            return self._render_anteprima_blocco(project_id, force=force)

    def _render_anteprima_blocco(self, project_id: str, force: bool = False) -> dict[str, Any]:
        proj, scenes = self._project_scenes(project_id)
        project_dir = PROJECTS_DIR / project_id
        audio_state = self.audio_state(project_id)
        # mai audio vecchio con sottotitoli nuovi: se il mix non è coerente, anteprima muta
        audio_path = Path(audio_state["path"]) if audio_state.get("valid") and audio_state.get("path") else None
        argomenti_testi = self.argomenti_testi(proj, scenes)
        manifest = self.preview_renderer.render(
            project_id=project_id,
            title=proj["title"],
            scenes=scenes,
            preset=proj["preset"],
            project_dir=project_dir,
            audio_mix_path=audio_path,
            force=force,
            **argomenti_testi,
        )
        manifest["audio_status"] = audio_state["state"]
        manifest["audio_detail"] = audio_state["detail"]
        manifest["storyboard_revision"] = self.audio_signature(
            scenes,
            int(proj.get("fps") or DEFAULT_FPS),
            firma_sig=self.firma_impronta(proj),
        )
        if not manifest.get("cache_hit"):
            for scene in scenes:
                if scene.preview_status == "pending":
                    scene.preview_status = "previewed"
            self._persist_scenes(project_id, scenes, "Anteprima cinematografica generata")
        manifest["scene_approvals"] = {
            str(sc.scene_number): sc.approval_status for sc in scenes
        }
        manifest["plan_validation"] = getattr(self.creative, "last_plan_validation", {}) or {}
        return manifest

    def approve_scene(self, project_id: str, scene_number: int, approved: bool = True) -> dict[str, Any]:
        proj, scenes = self._project_scenes(project_id)
        target = next((s for s in scenes if s.scene_number == scene_number), None)
        if target is None:
            raise KeyError(f"Scena {scene_number} non trovata")
        target.approval_status = "approvata" if approved else "da_riverificare"
        target.preview_status = "approved" if approved else "previewed"
        self._persist_scenes(project_id, scenes, f"Scena {scene_number} {'approvata' if approved else 'riaperta'}")
        return {
            "scene_number": scene_number,
            "approval_status": target.approval_status,
            "approved_scenes": [s.scene_number for s in scenes if s.approval_status == "approvata"],
        }

    def revise_scene_preview(
        self,
        project_id: str,
        scene_number: int,
        instruction: str,
        regenerate_preview: bool = True,
    ) -> dict[str, Any]:
        """Conversational revision of one scene; approved scenes are never touched."""
        proj, scenes = self._project_scenes(project_id)
        target = next((s for s in scenes if s.scene_number == scene_number), None)
        if target is None:
            raise KeyError(f"Scena {scene_number} non trovata")
        if target.is_outro:
            raise ValueError("L'outro con logo è un componente brand: non è modificabile in anteprima.")
        proposal = self.scene_reviser.propose(instruction, target)
        changes = proposal["changes"]
        if not changes:
            return {"applied": False, "proposal": proposal, "scene_number": scene_number}

        preserved = [s.scene_number for s in scenes if s.scene_number != scene_number and s.approval_status == "approvata"]
        purpose = target.narrative_goal
        if "framing" in changes:
            purpose = {
                "campo_ampio": "Contesto: dove siamo, luce e architettura reale",
                "dettaglio_ravvicinato": "Dettaglio tattile: materia, texture, gesto",
                "piano_medio": "Esperienza: ospitalità e convivialità KORA",
            }.get(changes["framing"], purpose)
            target.shot_framing = changes["framing"]
        if "subtitle_text" in changes:
            target.subtitle_text = changes["subtitle_text"]
            target.spoken_text = changes.get("spoken_text", target.spoken_text)
        if "sfx" in changes:
            target.sfx_category = changes["sfx"]
        if "transition" in changes:
            target.transition = changes["transition"]
        if "camera" in changes:
            target.camera_motion = changes["camera"]
        target.narrative_goal = purpose

        # rebuild the derived shot for this scene only
        asset = self.vault.get_asset(target.selected_asset_id) if target.selected_asset_id else None
        generator = getattr(self.creative, "shot_generator", None)
        if generator is None:
            from kora_studio.agents.smart_shot_generator import SmartShotGenerator

            generator = SmartShotGenerator(self.vault)
            self.creative.shot_generator = generator
        motion_hint = "still" if target.camera_motion == CameraMotion.STATIC_BREATHE.value else None
        plan = generator.plan_for_scene(
            asset,
            purpose=purpose,
            duration_frames=target.duration_frames,
            motion_hint=motion_hint,
        ) if asset else None
        if plan:
            if "zoom_hint" in changes:
                zs, ze = plan["zoom_start"], plan["zoom_end"]
                if changes["zoom_hint"] == "in":
                    plan["trajectory"], plan["zoom_start"], plan["zoom_end"] = "push_in", min(zs, 1.02), max(ze, 1.12)
                else:
                    plan["trajectory"], plan["zoom_start"], plan["zoom_end"] = "pull_out", max(zs, 1.12), min(ze, 1.02)
            if "motion_intensity" in changes:
                factor = float(changes["motion_intensity"])
                plan["motion_intensity"] = round(factor, 3)
                span = max(0.0, plan["zoom_end"] - plan["zoom_start"]) * factor
                plan["zoom_end"] = round(min(plan["zoom_start"] + span, plan["zoom_start"] + 0.45), 4)
                if plan["zoom_end"] < plan["zoom_start"]:
                    plan["zoom_start"], plan["zoom_end"] = plan["zoom_end"], plan["zoom_start"]
            plan["motivation"] = f"{plan['motivation']} Revisione richiesta: «{instruction}»."
            target.shot_plan = plan
            target.shot_source = "smart_shot" 
            target.crop_focus = {
                "x": plan["focal_point"]["x"],
                "y": plan["focal_point"]["y"],
                "zoom": plan["zoom_end"],
            }
        target.approval_status = "modificata"
        target.preview_status = "pending"
        self._persist_scenes(project_id, scenes, f"Revisione conversazionale scena {scene_number}: {instruction}")

        result: dict[str, Any] = {
            "applied": True,
            "proposal": proposal,
            "scene_number": scene_number,
            "preserved_approved_scenes": preserved,
            "scene": target.model_dump(),
        }
        if regenerate_preview:
            manifest = self.preview_renderer.render(
                project_id=project_id,
                title=proj["title"],
                scenes=scenes,
                preset=proj["preset"],
                project_dir=PROJECTS_DIR / project_id,
                audio_mix_path=(
                    PROJECTS_DIR / project_id / "audio_mix.wav"
                    if (PROJECTS_DIR / project_id / "audio_mix.wav").is_file()
                    else None
                ),
            )
            result["preview"] = manifest
            result["card"] = next(
                (c for c in manifest["cards"] if c["scene_number"] == scene_number), None
            )
        return result

    def apply_nl_revision_and_rerender(
        self,
        project_id: str,
        instruction: str,
        explicit_paid_authorization: bool = False,
    ) -> dict[str, Any]:
        """Apply natural-language revision to targeted scenes only and selectively re-render."""
        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Progetto {project_id} non trovato")
        scenes = [StoryboardScene(**s) for s in proj["storyboard"]]
        audio_plan = proj.get("audio_plan") or {}
        new_scenes, new_audio, proposal = self.revision_engine.apply_revision(
            instruction, scenes, audio_plan
        )

        with self.db.session() as conn:
            conn.execute(
                """
                UPDATE projects SET storyboard_json = ?, audio_plan_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    json.dumps([s.model_dump() for s in new_scenes], ensure_ascii=False),
                    json.dumps(new_audio, ensure_ascii=False),
                    utcnow_iso(),
                    project_id,
                ),
            )
        self.save_project_snapshot(
            project_id,
            f"Revisione selettiva: {instruction}",
            "RevisionEngine",
        )
        job = self.create_job(project_id, "selective_revision")
        self.log_job(
            job["id"],
            "INFO",
            "RevisionEngine",
            f"Modifica applicata solo alle scene {proposal.target_scenes} / global={proposal.global_changes}. Scene preservate: {proposal.preserved_scenes}",
        )
        result = self.run_production_pipeline(
            project_id=project_id,
            job_id=job["id"],
            explicit_paid_authorization=explicit_paid_authorization,
        )
        result["revision_proposal"] = proposal.model_dump()
        return result

    def sync_project_audio_and_caption(
        self,
        project_id: str,
        caption_style: Optional[str] = None,
        hyperframes: Optional[dict[str, Any]] = None,
        music_id: Optional[str] = None,
        include_music: Optional[bool] = None,
        music_start_sec: Optional[float] = None,
        music_volume: Optional[float] = None,
        voice_volume: Optional[float] = None,
        auto_sync_scenes_to_voice: bool = False,
    ) -> dict[str, Any]:
        """Update caption style & Hyperframes options, music sync parameters, and optionally align scene durations to speech."""
        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Progetto {project_id} non trovato")

        prefs = dict(proj.get("preferences") or {})
        existing_hf = dict(prefs.get("hyperframes") or {})
        if hyperframes is not None:
            existing_hf.update(hyperframes)
            prefs["hyperframes"] = existing_hf
        if caption_style is not None:
            prefs["caption_style"] = caption_style
            existing_hf["caption_style"] = caption_style
            prefs["hyperframes"] = existing_hf
        elif existing_hf.get("caption_style"):
            prefs["caption_style"] = existing_hf["caption_style"]

        scenes = [StoryboardScene(**s) for s in (proj.get("storyboard") or [])]
        # 3.7.3 (C5) — le durate si adattano solo in produzione automatica: in
        # MANUALE/GUIDATA sono una scelta dell'utente e non si riscrivono
        durate_adattabili = str(proj.get("production_mode") or "").upper() == ProductionMode.AUTO.value
        registro_durate: dict = {}
        if auto_sync_scenes_to_voice and scenes:
            scenes = self.voice_director.sync_scenes_to_speech_pacing(
                scenes, fps=proj["fps"], adatta_durate=durate_adattabili, registro=registro_durate
            )

        existing_ap = proj.get("audio_plan") or {}
        resolved_music_id = music_id if music_id is not None else (existing_ap.get("music") or {}).get("id")
        new_ap = self.sound_designer.plan_audio(
            scenes=scenes,
            preset=proj["preset"],
            preferred_music_id=resolved_music_id,
            include_music=include_music if include_music is not None else existing_ap.get("include_music", True),
            music_start_sec=music_start_sec if music_start_sec is not None else float(existing_ap.get("music_start_sec") or 0.0),
            music_volume=music_volume if music_volume is not None else existing_ap.get("music_volume"),
            voice_volume=voice_volume if voice_volume is not None else float(existing_ap.get("voice_volume") or 1.05),
        )
        total_frames = sum(s.duration_frames for s in scenes)
        target_dur = round(total_frames / max(1, proj["fps"]), 2)
        # 3.7.3 (C5) — le durate cambiate si dichiarano nel piano audio, non si
        # nascondono: chi riapre il progetto vede cosa è stato toccato e perché
        durate_modificate = registro_durate.get("durate_modificate") or []
        if durate_modificate:
            new_ap["durate_modificate"] = durate_modificate
            new_ap["durate_note"] = (
                "la sincronizzazione con la voce ha adattato queste durate; "
                "in produzione MANUALE/GUIDATA le durate scelte dall'utente non vengono toccate"
            )

        with self.db.session() as conn:
            conn.execute(
                """
                UPDATE projects
                SET storyboard_json = ?, audio_plan_json = ?, preferences_json = ?,
                    total_frames = ?, target_duration_sec = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    json.dumps([s.model_dump() for s in scenes], ensure_ascii=False),
                    json.dumps(new_ap, ensure_ascii=False),
                    json.dumps(prefs, ensure_ascii=False),
                    total_frames,
                    target_dur,
                    utcnow_iso(),
                    project_id,
                ),
            )
        self.save_project_snapshot(
            project_id,
            "Aggiornamento sincronizzazione audio/musica/caption",
            "KoraDirector",
        )
        return self.get_project(project_id)  # type: ignore
