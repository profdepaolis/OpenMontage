"""Export Manager agent — final MP4, cover, IG caption, variants, editable project, report."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from PIL import Image, ImageDraw, ImageFont, ImageOps

from kora_studio.agents.cinematic_editor import CinematicEditor, _load_font
from kora_studio.agents.quality_controller import QualityController
from kora_studio.agents.sound_designer import SoundDesigner
from kora_studio.brand.brand_brain import BrandBrain
from kora_studio.config import DEFAULT_FPS, DEFAULT_HEIGHT, DEFAULT_WIDTH, EXPORTS_DIR
from kora_studio.db.models import StoryboardScene
from kora_studio.media_tools import produzione_lock, run_ffmpeg
from kora_studio.vault.media_vault import MediaVault


def _qc_block_message(report: Any, diagnosis: Optional[dict[str, Any]] = None) -> str:
    """Messaggio di blocco leggibile: solo i controlli che bloccano davvero.

    3.6.9 — prima elencava anche i controlli non superati ma non bloccanti
    (es. «trascrizione non verificata»), facendo credere che fossero la causa
    dello stop. Ora i due gruppi sono separati.
    """
    def _blocking(check: Any) -> bool:
        blocks = getattr(check, "blocks_delivery", None)
        if callable(blocks):
            return bool(blocks())
        return not check.passed and getattr(check, "severity", "error") == "error"

    checks = list(getattr(report, "checks", []) or [])
    detail = "; ".join(f"{c.name}: {c.detail}" for c in checks if _blocking(c))
    warnings = [c for c in checks if not c.passed and not _blocking(c)]
    hint = ((diagnosis or {}).get("suggestion") or "").strip()
    # La diagnosi di ripiego ripete i nostri stessi dettagli: inutile e confusa.
    if hint and hint.startswith("Correggere i controlli falliti"):
        hint = ""
    if hint and hint not in detail:
        detail = f"{detail} Diagnosi: {hint}"
    message = "Esportazione bloccata dal Controllo Qualità: " + (detail or "controlli bloccanti superati.")
    if warnings:
        message += (
            " — Avvisi (non bloccanti): "
            + "; ".join(f"{c.name}: {c.detail}" for c in warnings[:4])
        )
    return message


class ExportManager:
    """Produces the complete verified export bundle required by Section 19."""

    def __init__(
        self,
        vault: MediaVault,
        brand_brain: BrandBrain,
        editor: CinematicEditor,
        sound_designer: SoundDesigner,
        qc: QualityController,
        copywriter: Any = None,
    ) -> None:
        self.vault = vault
        self.brand_brain = brand_brain
        self.editor = editor
        self.sound_designer = sound_designer
        self.qc = qc
        self.copywriter = copywriter

    def attach_engine_manager(self, engine: Any) -> None:
        from kora_studio.agents.copywriter import Copywriter

        self.copywriter = Copywriter(engine, guardian=None)

    def generate_vertical_cover(
        self,
        scenes: list[StoryboardScene],
        title: str,
        output_png: Path,
    ) -> Path:
        """Create a 1080x1920 vertical Instagram cover from the strongest authentic scene."""
        target_asset = None
        for sc in scenes:
            if sc.is_outro or not sc.selected_asset_id:
                continue
            a = self.vault.get_asset(sc.selected_asset_id)
            if a and a["media_type"] == "image":
                target_asset = a
                break
        if not target_asset:
            for sc in scenes:
                if sc.is_outro or not sc.selected_asset_id:
                    continue
                a = self.vault.get_asset(sc.selected_asset_id)
                if a:
                    target_asset = a
                    break

        output_png.parent.mkdir(parents=True, exist_ok=True)
        if target_asset and target_asset["media_type"] == "image":
            src = Path(target_asset["working_path"] or target_asset["original_path"])
            with Image.open(src) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                im = ImageOps.fit(im, (DEFAULT_WIDTH, DEFAULT_HEIGHT), method=Image.Resampling.LANCZOS)
        elif target_asset and target_asset["media_type"] == "video":
            frame_tmp = output_png.with_name("cover_frame.png")
            run_ffmpeg(
                [
                    "-y",
                    "-loglevel",
                    "error",
                    "-ss",
                    "1.0",
                    "-i",
                    str(target_asset["original_path"]),
                    "-frames:v",
                    "1",
                    "-vf",
                    f"scale={DEFAULT_WIDTH}:{DEFAULT_HEIGHT}:force_original_aspect_ratio=increase,crop={DEFAULT_WIDTH}:{DEFAULT_HEIGHT}",
                    str(frame_tmp),
                ],
                timeout=30,
            )
            with Image.open(frame_tmp) as im:
                im = im.convert("RGB").copy()
        else:
            im = Image.new("RGB", (DEFAULT_WIDTH, DEFAULT_HEIGHT), (35, 78, 104))

        # Subtle bottom gradient scrim + KORA editorial cover typography
        overlay = Image.new("RGBA", (DEFAULT_WIDTH, DEFAULT_HEIGHT), (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)
        for y in range(int(DEFAULT_HEIGHT * 0.55), DEFAULT_HEIGHT):
            alpha = int(165 * ((y - DEFAULT_HEIGHT * 0.55) / (DEFAULT_HEIGHT * 0.45)))
            odraw.line([(0, y), (DEFAULT_WIDTH, y)], fill=(12, 13, 12, alpha))

        composited = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(composited)
        title_font = _load_font(56)
        sub_font = _load_font(28, italic=True)
        import textwrap

        lines = textwrap.wrap(title, width=22)[:2]
        y_cursor = int(DEFAULT_HEIGHT * (0.71 if len(lines) > 1 else 0.75))
        for line in lines:
            draw.text((88, y_cursor), line, fill=(247, 243, 234), font=title_font)
            y_cursor += 68
        draw.text(
            (88, y_cursor + 10),
            "KORA Beach Club · Policoro · The Art of Being",
            fill=(218, 206, 184),
            font=sub_font,
        )
        composited.save(output_png, "PNG")
        return output_png

    def generate_instagram_caption(
        self,
        title: str,
        message: str,
        theme: str,
        production_id: Optional[str] = None,
    ) -> dict[str, Any]:
        profile = self.brand_brain.get_current()
        contact = profile.get("contact", {})
        loc = contact.get("address", "Lungomare destro · Policoro (MT)")
        wa = contact.get("whatsapp", "352 0379963")
        caption = (
            f"{title}.\n\n"
            f"{message}\n\n"
            "KORA · The Art of Being\n\n"
            f"📍 {loc}\n"
            f"📲 Info e WhatsApp {wa}"
        )
        template = {
            "caption": caption,
            "hashtags": [
                "#KoraBeachClub",
                "#TheArtOfBeing",
                "#Policoro",
                "#OspitalitàMediterranea",
                "#Basilicata",
                "#MareIonio",
                "#TempoRitrovato",
            ],
        }
        if self.copywriter is not None:
            written = self.copywriter.write(
                title=title,
                message=message,
                theme=theme,
                contact=contact,
                production_id=production_id,
                fallback=template,
            )
            return written
        return {
            "caption": template["caption"],
            "hashtags": template["hashtags"],
            "full_post_text": f"{caption}\n\n{' '.join(template['hashtags'])}",
            "source": "deterministic_template",
        }

    def export_bundle(
        self,
        project: dict[str, Any],
        scenes: list[StoryboardScene],
        project_dir: Path,
        main_mp4: Path,
        voice_audio_path: Optional[Path],
        audio_plan: dict[str, Any],
        include_no_subtitles_variant: bool = False,
        include_no_music_variant: bool = False,
        fps: int = DEFAULT_FPS,
        caption_source: str = "",
    ) -> dict[str, Any]:
        project_id = project["id"]
        export_dir = EXPORTS_DIR / project_id
        export_dir.mkdir(parents=True, exist_ok=True)
        # RC5.2 (P4): l'export muta gli artefatti del progetto → sotto lock
        with produzione_lock(project_dir, "export", job_id=None):
            return self._export_bundle_blocco(
                project=project,
                scenes=scenes,
                project_dir=project_dir,
                main_mp4=main_mp4,
                voice_audio_path=voice_audio_path,
                audio_plan=audio_plan,
                include_no_subtitles_variant=include_no_subtitles_variant,
                include_no_music_variant=include_no_music_variant,
                fps=fps,
                caption_source=caption_source,
            )

    def _export_bundle_blocco(
        self,
        *,
        project: dict[str, Any],
        scenes: list[StoryboardScene],
        project_dir: Path,
        main_mp4: Path,
        voice_audio_path: Optional[Path],
        audio_plan: dict[str, Any],
        include_no_subtitles_variant: bool = False,
        include_no_music_variant: bool = False,
        fps: int = DEFAULT_FPS,
        caption_source: str = "",
    ) -> dict[str, Any]:
        project_id = project["id"]
        export_dir = EXPORTS_DIR / project_id
        export_dir.mkdir(parents=True, exist_ok=True)
        expected_duration = sum(s.duration_frames for s in scenes) / fps

        # 1. Verify main MP4 passes QC before exporting
        voice_source = str((audio_plan or {}).get("source_used") or "").strip().lower()
        voiceover_present = bool(
            voice_audio_path
            and Path(voice_audio_path).is_file()
            and voice_source
            not in ("", "nessuna", "none", "senza_voce", "voce_assente")
        )
        qc_report = self.qc.inspect_reel(
            mp4_path=main_mp4,
            scenes=scenes,
            expected_duration_sec=expected_duration,
            expect_audio=True,
            work_dir=project_dir,
            voiceover_present=voiceover_present,
            caption_source=caption_source or str((project.get("preferences") or {}).get("caption_source") or ""),
        )
        if not qc_report.passed:
            diagnosis = None
            try:
                diagnosis = self.qc.diagnose(qc_report)
            except Exception:
                diagnosis = None
            raise RuntimeError(_qc_block_message(qc_report, diagnosis))

        final_mp4 = export_dir / f"{project_id}_reel_final.mp4"
        if main_mp4.resolve() != final_mp4.resolve():
            import shutil

            # 3.7.4 — l'esportazione precedente non si perde: va in `storico/` con
            # la sua data e la sua scheda di revisione. Prima veniva sovrascritta.
            revisione_precedente = _revisione_della_scheda(final_mp4)
            conserva_esportazione_precedente(final_mp4, revisione_precedente)
            shutil.copy2(main_mp4, final_mp4)

        # 3.7.3 (§5) — ogni esportazione dichiara **quale revisione** contiene.
        # Il nome del file è sempre lo stesso (`<progetto>_reel_final.mp4`), quindi
        # senza questa scheda due esportazioni diverse sono indistinguibili a
        # posteriori. La scheda sta accanto al video e ne riporta l'impronta.
        revisione_export = _dichiara_revisione(
            project=project,
            project_dir=project_dir,
            final_mp4=final_mp4,
            origin_mp4=main_mp4,
            durata_sec=expected_duration,
        )

        # 2. Cover PNG
        cover_png = export_dir / f"{project_id}_copertina.png"
        self.generate_vertical_cover(scenes, project["title"], cover_png)

        # 3. Instagram caption + hashtags
        concept = project.get("concept", {})
        ig = self.generate_instagram_caption(
            project["title"],
            concept.get("message", project["theme"]),
            project["theme"],
            production_id=project_id,
        )
        caption_txt = export_dir / f"{project_id}_caption_instagram.txt"
        caption_txt.write_text(ig["full_post_text"], encoding="utf-8")

        # 4. Optional clean variants (no subtitles / no music)
        # 3.7.4.3 — ogni variante porta la stessa tipografia del master: prima le
        # varianti «pulite» venivano montate senza impianto, quindi diverso dal
        # Reel che si era appena approvato.
        from kora_studio.agents import preferenze as _preferenze

        argomenti_testi = _preferenze.argc_render(project, scenes=scenes)

        no_sub_mp4: Optional[Path] = None
        if include_no_subtitles_variant:
            no_sub_mp4 = export_dir / f"{project_id}_senza_sottotitoli.mp4"
            mix_wav = project_dir / "audio_mix.wav"
            self.editor.render_reel(
                project_id=project_id,
                title=project["title"],
                scenes=scenes,
                preset=project["preset"],
                project_dir=project_dir,
                audio_mix_path=mix_wav if mix_wav.is_file() else None,
                output_mp4=no_sub_mp4,
                include_subtitles=False,
                fps=fps,
                **argomenti_testi,
            )

        no_music_mp4: Optional[Path] = None
        if include_no_music_variant:
            no_music_mp4 = export_dir / f"{project_id}_senza_musica.mp4"
            no_mus_plan = {**audio_plan, "include_music": False, "music": None}
            # 3.7.5 — anche la variante passa dal piano: la musica è spenta
            # **nel piano**, non in un secondo insieme di argomenti.
            import copy as _copy

            piano_variante = _copy.deepcopy(argomenti_testi.get("piano") or {})
            musica = (piano_variante.get("audio") or {}).get("musica")
            if isinstance(musica, dict):
                musica.update({"muto": True, "volume": 0.0})
            piano_variante["variante"] = "senza_musica"
            no_mus_wav = project_dir / "audio_mix_nomusic.wav"
            self.sound_designer.render_mix(
                total_duration_sec=expected_duration,
                audio_plan=no_mus_plan,
                voice_audio_path=voice_audio_path,
                output_wav=no_mus_wav,
            )
            self.editor.render_reel(
                project_id=project_id,
                title=project["title"],
                scenes=scenes,
                preset=project["preset"],
                project_dir=project_dir,
                audio_mix_path=no_mus_wav,
                output_mp4=no_music_mp4,
                include_subtitles=True,
                fps=fps,
                **{**argomenti_testi, "piano": piano_variante, "piano_audio": piano_variante.get("audio")},
            )

        # 5. Editable project JSON
        editable_json = export_dir / f"{project_id}_progetto_modificabile.json"
        editable_json.write_text(
            json.dumps(
                {
                    "project": project,
                    "scenes": [s.model_dump() for s in scenes],
                    "audio_plan": audio_plan,
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        # 5b. 3.6.6 — artefatti di sincronizzazione: cue, SRT, VTT, ASS, transcript, timeline
        sync_files: dict[str, Any] = {}
        timeline_path = project_dir / "project_timeline.json"
        if timeline_path.is_file():
            try:
                from kora_studio.agents.audio_timeline import cues_to_ass, cues_to_srt, cues_to_vtt

                timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
                cues = timeline.get("caption_cues") or []
                cues_json = export_dir / f"{project_id}_cues.json"
                cues_json.write_text(json.dumps(cues, ensure_ascii=False, indent=2), encoding="utf-8")
                srt_path = export_dir / f"{project_id}_sottotitoli.srt"
                srt_path.write_text(cues_to_srt(cues), encoding="utf-8")
                vtt_path = export_dir / f"{project_id}_sottotitoli.vtt"
                vtt_path.write_text(cues_to_vtt(cues), encoding="utf-8")
                ass_path = export_dir / f"{project_id}_sottotitoli.ass"
                ass_path.write_text(cues_to_ass(cues), encoding="utf-8")
                timeline_out = export_dir / f"{project_id}_timeline.json"
                timeline_out.write_text(
                    json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                transcript_out = export_dir / f"{project_id}_transcript.json"
                transcript_out.write_text(
                    json.dumps(timeline.get("transcript") or {}, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                sync_files = {
                    # 3.7.4.3 — quante cue ci sono, e perché se sono zero
                    "cues": len(cues),
                    "cues_json": str(cues_json),
                    "srt": str(srt_path),
                    "vtt": str(vtt_path),
                    "ass": str(ass_path),
                    "timeline_json": str(timeline_out),
                    "transcript_json": str(transcript_out),
                }
                if not cues:
                    sync_files["nota"] = (
                        "nessuna cue: senza transcript non ci sono parole da sincronizzare; "
                        "i testi a schermo sono quelli editoriali del pannello Tipografia"
                    )
            except Exception as exc:  # l'export del reel non dipende dagli artefatti accessori
                sync_files = {"error": f"artefatti di sincronizzazione non scritti: {exc}"}

        # 6. Technical report JSON & Markdown
        report_data = {
            "project_id": project_id,
            "title": project["title"],
            "preset": project["preset"],
            "spec": {
                "format": "MP4",
                "video_codec": "H.264 (libx264)",
                "resolution": f"{DEFAULT_WIDTH}x{DEFAULT_HEIGHT}",
                "aspect_ratio": "9:16",
                "fps": fps,
                "audio_codec": "AAC 48kHz Stereo",
                "color_space": "Rec.709 (bt709)",
                "total_frames": sum(s.duration_frames for s in scenes),
                "duration_sec": round(expected_duration, 3),
            },
            "revisione": revisione_export,
            "qc": qc_report.model_dump(),
            "files": {
                "reel_mp4": str(final_mp4),
                "cover_png": str(cover_png),
                "caption_txt": str(caption_txt),
                "no_subtitles_mp4": str(no_sub_mp4) if no_sub_mp4 else None,
                "no_music_mp4": str(no_music_mp4) if no_music_mp4 else None,
                "editable_project_json": str(editable_json),
                "revisione_json": revisione_export.get("scheda"),
                **sync_files,
            },
        }
        report_json = export_dir / f"{project_id}_report_tecnico.json"
        report_json.write_text(json.dumps(report_data, indent=2, ensure_ascii=False), encoding="utf-8")

        report_md = export_dir / f"{project_id}_report_tecnico.md"
        status_tag = {
            "superato": "OK",
            "non_superato": "FAIL",
            "non_applicabile": "N/A",
            "non_verificato": "N/V",
        }
        checks_md = "\n".join(
            f"- [{status_tag.get(c.status, '?')}] **{c.name}** ({c.category}) · {c.status_label}: {c.detail}"
            for c in qc_report.checks
        )
        counts = qc_report.metrics.get("qc_status_counts") or {}
        report_md.write_text(
            f"# Report Tecnico — {project['title']}\n\n"
            f"- Formato: MP4 H.264 / AAC · 1080×1920 (9:16) · {fps} fps · Rec.709\n"
            f"- Durata: {expected_duration:.2f} s ({sum(s.duration_frames for s in scenes)} frame)\n"
            f"- Esito QC: {'SUPERATO' if qc_report.passed else 'NON SUPERATO'}\n"
            f"- Stati: {counts.get('superato', 0)} superati · "
            f"{counts.get('non_superato', 0)} non superati · "
            f"{counts.get('non_applicabile', 0)} non applicabili · "
            f"{counts.get('non_verificato', 0)} non verificati\n\n"
            f"## Verifiche\n{checks_md}\n",
            encoding="utf-8",
        )

        return {
            "reel_mp4": str(final_mp4),
            "cover_png": str(cover_png),
            "caption": ig["caption"],
            "hashtags": ig["hashtags"],
            "caption_txt": str(caption_txt),
            "no_subtitles_mp4": str(no_sub_mp4) if no_sub_mp4 else None,
            "no_music_mp4": str(no_music_mp4) if no_music_mp4 else None,
            "editable_project_json": str(editable_json),
            "report_json": str(report_json),
            "report_md": str(report_md),
            "qc": qc_report.model_dump(),
            "subtitles": sync_files,
            "revisione": revisione_export,
        }


def _revisione_della_scheda(video: Path) -> Optional[int]:
    """La revisione dichiarata dalla scheda accanto al video (se c'è)."""
    scheda = Path(video).with_suffix(".revisione.json")
    if not scheda.is_file():
        return None
    try:
        dati = json.loads(scheda.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    valore = dati.get("revisione")
    try:
        return int(valore) if valore is not None else None
    except (TypeError, ValueError):
        return None


def conserva_esportazione_precedente(video: Path, revisione: Optional[int] = None) -> Optional[Path]:
    """Sposta in `storico/` il video che sta per essere sostituito (3.7.4).

    Il nome dell'esportazione è fisso (`<progetto>_reel_final.mp4`): senza questo
    passaggio, rigenerare il Reel cancella l'unica copia di quello vecchio — e con
    essa la possibilità di confrontare, o di tornare indietro. La scheda
    `.revisione.json` viaggia con il file, così ogni copia dice cosa contiene.
    """
    import datetime
    import shutil

    video = Path(video)
    if not video.is_file():
        return None
    storico = video.parent / "storico"
    storico.mkdir(parents=True, exist_ok=True)
    timbro = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    etichetta = f"_rev{revisione}" if revisione is not None else "_revnd"
    destinazione = storico / f"{video.stem}{etichetta}_{timbro}{video.suffix.lower()}"
    scheda = video.with_suffix(".revisione.json")
    contenuto_scheda: Optional[dict[str, Any]] = None
    if scheda.is_file():
        try:
            contenuto_scheda = json.loads(scheda.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            contenuto_scheda = None
    shutil.move(str(video), destinazione)
    if contenuto_scheda is not None:
        # 3.7.4.3 — la copia archiviata dice **quando** è stata archiviata e con
        # quale nome: prima il file si chiamava `_revnd_…` e la scheda non lo
        # spiegava, così due esportazioni diverse sembravano la stessa.
        contenuto_scheda["archiviato_il"] = datetime.datetime.now().astimezone().isoformat(
            timespec="seconds"
        )
        contenuto_scheda["archivio"] = destinazione.name
        (storico / f"{destinazione.stem}.revisione.json").write_text(
            json.dumps(contenuto_scheda, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return destinazione


def _dichiara_revisione(
    *,
    project: dict[str, Any],
    project_dir: Path,
    final_mp4: Path,
    origin_mp4: Path,
    durata_sec: float,
) -> dict[str, Any]:
    """Scrive `<progetto>_reel_final.revisione.json` accanto al video esportato.

    Il file dichiara revisione, data, impronta SHA-256 del video e del manifest di
    render da cui è stato copiato: è il modo per sapere, fra sei mesi, quale
    revisione contiene un MP4 che si chiama sempre allo stesso modo.
    """
    import hashlib
    from datetime import datetime, timezone

    def _sha(percorso: Path) -> Optional[str]:
        try:
            return hashlib.sha256(percorso.read_bytes()).hexdigest()
        except OSError:
            return None

    progetto_dir = Path(project_dir)
    manifest_render = {}
    try:
        from kora_studio.agents import render_state

        manifest_render = render_state.leggi(progetto_dir) or {}
    except Exception:  # la scheda non deve far fallire un export già riuscito
        manifest_render = {}

    # 3.7.4.3 — la revisione è **quella del progetto**: `current_version` esiste
    # sempre, mentre `project["revisione"]` non è mai stato scritto da nessuno.
    # Sul progetto reale ogni scheda dichiarava `revisione: null`.
    revisione = (
        manifest_render.get("revisione")
        or project.get("current_version")
        or project.get("revisione")
        or (project.get("render") or {}).get("revisione")
    )
    try:
        revisione = int(revisione) if revisione is not None else None
    except (TypeError, ValueError):
        revisione = None

    impronta_progetto = manifest_render.get("impronta")
    if not impronta_progetto:
        # il manifest può mancare (render fatto da una versione precedente): si
        # calcola l'impronta attesa invece di lasciare il campo vuoto
        try:
            from kora_studio.agents import render_state

            impronta_progetto = render_state.impronta_progetto(project)
        except Exception:
            impronta_progetto = None

    try:
        from kora_studio import __version__ as versione_motore
    except Exception:  # pragma: no cover — solo se il pacchetto è incompleto
        versione_motore = ""

    # 3.7.4.3 — perché i sottotitoli sono vuoti. Sul progetto reale
    # `*_cues.json` era `[]` e nessun documento diceva che il progetto non aveva
    # transcript (narrazione spenta): sembrava un guasto del sync.
    sottotitoli: dict[str, Any] = {"cues": None, "fonte": None}
    timeline_path = progetto_dir / "project_timeline.json"
    if timeline_path.is_file():
        try:
            timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
            cues = timeline.get("caption_cues") or []
            transcript = timeline.get("transcript") or {}
            sottotitoli = {
                "cues": len(cues),
                "fonte": (transcript or {}).get("alignment")
                or (project.get("preferences") or {}).get("caption_source")
                or "nessuna",
            }
            if not cues:
                sottotitoli["nota"] = (
                    "nessuna cue: senza transcript non ci sono parole da sincronizzare; "
                    "i testi a schermo restano quelli editoriali del pannello Tipografia"
                )
        except Exception:  # la scheda non deve far fallire un export già riuscito
            sottotitoli = {"cues": None, "fonte": None, "errore": "timeline illeggibile"}
    else:
        sottotitoli = {
            "cues": None,
            "fonte": None,
            "nota": "nessuna timeline del progetto: nessuna cue da dichiarare",
        }

    adesso = datetime.now().astimezone()
    scheda = {
        "versione_motore": versione_motore,
        "progetto": project.get("id"),
        "titolo": project.get("title"),
        "revisione": revisione,
        "revisione_video": manifest_render.get("revisione"),
        "revisione_video_dichiarata": manifest_render.get("revisione") is not None,
        # 3.7.4.3 — l'esportazione crea essa stessa una revisione (metadati,
        # copertina, varianti): la scheda dice la revisione **che contiene il
        # video**, che può essere più bassa di `current_version` al momento in cui
        # la si legge. Senza questa riga i due numeri sembravano contraddirsi.
        "revisione_nota": "revisione che contiene il video: l'esportazione stessa ne crea una successiva",
        "impronta_progetto": impronta_progetto,
        "impronta_video": manifest_render.get("mp4_sha256"),
        # 3.7.4.3 — un solo istante detto in due modi: locale (con fuso) e UTC,
        # così la scheda e il nome in `storico/` (ora locale) non si contraddicono
        "esportato_il": adesso.isoformat(timespec="seconds"),
        "esportato_il_utc": adesso.astimezone(timezone.utc).isoformat(timespec="seconds"),
        "file": final_mp4.name,
        "sha256": _sha(final_mp4),
        "sorgente": str(origin_mp4),
        "sorgente_sha256": _sha(Path(origin_mp4)) if Path(origin_mp4).is_file() else None,
        "durata_sec": round(float(durata_sec or 0.0), 3),
        "sottotitoli": sottotitoli,
        "nota": (
            "il nome del video è stabile: è questa scheda a dire quale revisione contiene"
        ),
    }
    scheda_path = final_mp4.with_suffix(".revisione.json")
    scheda_path.write_text(
        json.dumps(scheda, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return {**scheda, "scheda": str(scheda_path)}
