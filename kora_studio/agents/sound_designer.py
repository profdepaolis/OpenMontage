"""Sound Designer agent — scene-matched SFX, licensed CC0 music, ducking, and peak-safe mix."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from kora_studio.agents.audio_timeline import VoiceTruncationError
from kora_studio.agents.audio_qc import verifica_audio
from kora_studio.db.models import StoryboardScene
from kora_studio.media_tools import run_ffmpeg
from kora_studio.vault.sound_library import SoundLibrary

# 3.6.6 — nessun ritardo "magico": l'offset della voce è dichiarato nel manifest.
VOICE_START_OFFSET_SEC = 0.0

#: 3.7.0 — sinonimi univoci tra il vocabolario dei JSON esterni e il catalogo reale.
#: Solo equivalenze certe (`mare` = onde del mare): nulla di inventato, e ogni
#: sostituzione viene dichiarata nel piano audio (`alias_applicati`).
ALIAS_SFX = {
    "mare": "onde",
    "sea": "onde",
    "onde_del_mare": "onde",
    "spiaggia": "ambiente_spiaggia",
    "beach": "ambiente_spiaggia",
    "wind": "vento",
    "vento_marino": "vento",
    "clacson": "passi",  # non usato: mantenuto esplicito per non indovinare
}
_ALIAS_SICURI = {k: v for k, v in ALIAS_SFX.items() if k != "clacson"}


class MixAudioVuoto(RuntimeError):
    """Nessuna sorgente audio reale: il Reel uscirebbe muto senza dirlo.

    3.7.0 — Errore 01. Non si esporta silenzio per omissione: o l'utente ha
    chiesto un Reel muto (`senza_audio`), o la produzione si ferma qui con
    l'elenco di ciò che manca.
    """


class SoundDesigner:
    """Selects coherent, licensed SFX and music and mixes them safely under voiceover."""

    def __init__(self, sound_library: SoundLibrary, engine: Any = None) -> None:
        self.sound_library = sound_library
        self.engine = engine

    def attach_engine_manager(self, engine: Any) -> None:
        self.engine = engine

    def _engine_cues(
        self,
        scenes: list[StoryboardScene],
        by_cat: dict[str, list[dict[str, Any]]],
        production_id: Any = None,
    ) -> Optional[dict[str, Any]]:
        """Il Sound Director configurabile sceglie musica e cue dentro il catalogo REALE."""
        if self.engine is None:
            return None
        import json

        from kora_studio.ai_engine.base import EngineError

        music = [s for s in self.sound_library.list_sounds() if s["category"].startswith("musica")]
        prompt = (
            "Sei il Sound Designer di KORA Beach Club. Scegli una traccia dal catalogo reale e, per ogni "
            "scena, una categoria di suono presente nel catalogo. Nessun suono inventato. "
            'Rispondi SOLO con JSON: {"music_id": str, "cues": [{"scene_number": int, "category": str, "why": str}]}'
        )
        payload = {
            "scene": [
                {"n": sc.scene_number, "goal": sc.narrative_goal, "asset": sc.selected_asset_id, "sec": sc.duration_sec}
                for sc in scenes
            ],
            "music_catalog": [{"id": m["id"], "name": m["name"]} for m in music],
            "sfx_categories": sorted(by_cat.keys()),
        }
        try:
            result = self.engine.call(
                "sound_designer",
                [{"role": "system", "content": prompt}, {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
                json_mode=True,
                timeout=45,
                production_id=production_id,
            )
        except EngineError:
            return None
        try:
            start = result.text.find("{")
            end = result.text.rfind("}")
            data = json.loads(result.text[start : end + 1]) if start >= 0 and end > start else {}
        except ValueError:
            return None
        if not isinstance(data, dict):
            return None
        valid_music = {m["id"] for m in music}
        cues: dict[int, str] = {}
        for cue in data.get("cues") or []:
            if not isinstance(cue, dict):
                continue
            number = cue.get("scene_number")
            category = cue.get("category")
            if isinstance(number, int) and category in by_cat:
                cues[number] = category
        music_id = data.get("music_id") if data.get("music_id") in valid_music else None
        return {"music_id": music_id, "cues": cues, "engine": f"{result.provider}/{result.model}"}

    def select_music(self, preset: str, preferred_music_id: Optional[str] = None) -> Optional[dict[str, Any]]:
        if preferred_music_id:
            found = self.sound_library.get_sound(preferred_music_id)
            if found:
                return found
        all_sounds = self.sound_library.list_sounds()
        if "editorial" in preset.lower() or "seasonal" in preset.lower():
            for s in all_sounds:
                if s["category"] == "musica_ambient":
                    return s
        for s in all_sounds:
            if s["category"] == "musica_cinematic":
                return s
        for s in all_sounds:
            if s["category"] == "musica_ambient":
                return s
        return None

    def plan_audio(
        self,
        scenes: list[StoryboardScene],
        preset: str,
        preferred_music_id: Optional[str] = None,
        include_music: bool = True,
        music_start_sec: float = 0.0,
        music_volume: Optional[float] = None,
        voice_volume: float = 1.05,
        production_id: Any = None,
        consenti_silenzio: bool = False,
        ambienti: Optional[dict[str, Any]] = None,
        firma: Optional[dict[str, Any]] = None,
        clip_audio: Optional[list[dict[str, Any]]] = None,
    ) -> dict[str, Any]:
        all_sounds = self.sound_library.list_sounds()
        by_cat: dict[str, list[dict[str, Any]]] = {}
        for s in all_sounds:
            by_cat.setdefault(s["category"], []).append(s)

        music = self.select_music(preset, preferred_music_id) if include_music else None
        cues: Optional[dict[str, Any]] = None
        if include_music and not preferred_music_id:
            cues = self._engine_cues(scenes, by_cat, production_id=production_id)
            if cues and cues.get("music_id"):
                music = self.sound_library.get_sound(cues["music_id"]) or music
        sfx_cues: list[dict[str, Any]] = []
        alias_applicati: dict[str, str] = {}
        volumi_ambienti = {k: v for k, v in (ambienti or {}).items() if isinstance(v, (int, float))}
        for scene in scenes:
            cat = (cues or {}).get("cues", {}).get(scene.scene_number, scene.sfx_category)
            if not cat or cat in ("nessuno", "none"):
                continue
            originale = cat
            if cat not in by_cat and cat.lower() in _ALIAS_SICURI:
                cat = _ALIAS_SICURI[cat.lower()]
                alias_applicati[originale] = cat
            if cat not in by_cat:
                continue
            sfx = by_cat[cat][0]
            # Keep SFX subtle and physically justified by scene content
            gain = 0.22 if not scene.is_outro else 0.16
            if cat in ("tazzine", "bicchieri"):
                gain = 0.28
            # il JSON può dichiarare il volume dell'ambiente (vento 0.5, mare 0.35…)
            for chiave in (cat, originale):
                if chiave in volumi_ambienti:
                    gain = float(volumi_ambienti[chiave])
                    break
            sfx_cues.append(
                {
                    "scene_number": scene.scene_number,
                    "sound_id": sfx["id"],
                    "sound_name": sfx["name"],
                    "category": cat,
                    "file_path": sfx["file_path"],
                    "license": sfx["license"],
                    "start_sec": round(scene.start_sec + 0.15, 3),
                    "duration_sec": min(sfx["duration_sec"], max(0.8, scene.duration_sec - 0.2)),
                    "gain": gain,
                }
            )

        # 3.7.1 — audio originale delle clip: rispettato, mai inventato
        clip_cues: list[dict[str, Any]] = []
        for voce in clip_audio or []:
            percorso = Path(str(voce.get("file_path") or ""))
            if not percorso.is_file():
                continue
            clip_cues.append(
                {
                    "scene_number": voce.get("scene_number"),
                    "file_path": str(percorso),
                    "start_sec": round(float(voce.get("start_sec") or 0.0), 3),
                    "duration_sec": round(max(0.05, float(voce.get("duration_sec") or 0.0)), 3),
                    "trim_in_sec": round(float(voce.get("trim_in_sec") or 0.0), 3),
                    "gain": float(voce.get("gain") or 0.35),
                }
            )

        # 3.7.1 — firma sonora: elemento autonomo, non un voiceover
        firma_piano: Optional[dict[str, Any]] = None
        if firma and firma.get("montabile") and Path(str(firma.get("file") or "")).is_file():
            firma_piano = {
                "file_path": str(firma["file"]),
                "testo": firma.get("testo"),
                "durata_sec": round(float(firma.get("durata_sec") or 0.0), 3),
                "start_sec": round(max(0.0, float(firma.get("start_sec") or 0.0)), 3),
                "volume": float(firma.get("volume") or 0.9),
                "ducking_musica": bool(firma.get("ducking_musica")),
                "dissolvenza_musica_sec": float(firma.get("dissolvenza_musica_sec") or 0.8),
                "riuso": bool(firma.get("riuso")),
            }

        return {
            "music": music,
            "cue_source": (cues or {}).get("engine", "deterministic") if include_music else "disabled",
            "include_music": include_music,
            "music_start_sec": max(0.0, float(music_start_sec)),
            "music_volume": music_volume,
            "voice_volume": float(voice_volume),
            "sfx_cues": sfx_cues,
            "clip_audio": clip_cues,
            "firma": firma_piano,
            # 3.7.0 — il silenzio è una scelta dichiarata, non un effetto collaterale
            "silenzio_esplicito": bool(consenti_silenzio),
            "alias_applicati": alias_applicati,
            "ambienti_richiesti": volumi_ambienti,
        }


    @staticmethod
    def voice_manifest(
        manifest: Optional[dict[str, Any]],
        voice_audio_path: Path,
        total_duration_sec: float,
    ) -> dict[str, Any]:
        """Manifest audio esplicito: nessuna deduzione dal nome del file.

        Se il progetto non ne ha ancora uno (progetti creati prima della 3.6.6)
        si assume offset 0 e si misura la durata reale del file.
        """
        data = dict(manifest or {})
        duration = float(data.get("source_duration_sec") or 0.0)
        if duration <= 0:
            from kora_studio.agents.audio_timeline import media_duration

            duration = media_duration(voice_audio_path)
        padding = max(0.0, float(data.get("end_padding_sec") or 0.0))
        effective = float(data.get("effective_duration_sec") or max(0.0, duration - padding))
        offset = float(data.get("start_offset_sec") if data.get("start_offset_sec") is not None else VOICE_START_OFFSET_SEC)
        end_sec = offset + effective
        if total_duration_sec and end_sec > float(total_duration_sec) + 0.02:
            raise VoiceTruncationError(
                f"La voce finirebbe a {end_sec:.2f}s contro un Reel di {total_duration_sec:.2f}s: "
                "l'ultima parola verrebbe tagliata. Allunga il Reel, accorcia il copione o "
                "riduci le pause eliminabili prima di esportare."
            )
        return {
            "start_offset_sec": offset,
            "end_padding_sec": padding,
            "source_duration_sec": round(duration, 3),
            "effective_duration_sec": round(effective, 3),
            "timeline_duration_sec": round(float(total_duration_sec or 0.0), 3),
            "end_sec": round(end_sec, 3),
            "is_scene_aligned": bool(data.get("is_scene_aligned")),
        }

    @staticmethod
    def _voice_filter(idx: int, offset_sec: float, effective_sec: float, volume: float) -> str:
        delay_ms = max(0, int(round(float(offset_sec) * 1000)))
        parts = [f"[{idx}:a]aresample=48000", "aformat=channel_layouts=stereo"]
        if effective_sec and effective_sec > 0:
            parts.append(f"atrim=0:{float(effective_sec):.3f}")
            parts.append("asetpts=PTS-STARTPTS")
        if delay_ms:
            parts.append(f"adelay={delay_ms}|{delay_ms}")
        parts.append(f"volume={float(volume):.3f}[vo]")
        return ",".join(parts)

    @staticmethod
    def _ducking_filter(*, start_sec: float, duration_sec: float, rampa: float = 0.8) -> str:
        """Abbassa la musica mentre parla la firma, con rampe, senza gradini.

        Espressione deterministica (nessun sidechain imprevedibile): 1 → 0,45
        in `rampa` secondi prima dell'ingresso, ritorno a 1 in `rampa` dopo.
        """
        inizio = max(0.0, float(start_sec))
        fine = inizio + max(0.2, float(duration_sec))
        rampa = max(0.05, float(rampa))
        a0 = max(0.0, inizio - rampa)
        a1 = inizio
        a2 = fine
        a3 = fine + rampa
        profondo = 0.45
        espressione = (
            f"if(lt(t,{a0:.3f}),1,"
            f"if(lt(t,{a1:.3f}),1-{1 - profondo:.3f}*(t-{a0:.3f})/{rampa:.3f},"
            f"if(lt(t,{a2:.3f}),{profondo:.3f},"
            f"if(lt(t,{a3:.3f}),{profondo:.3f}+{1 - profondo:.3f}*(t-{a2:.3f})/{rampa:.3f},1))))"
        )
        return f"volume='{espressione}':eval=frame"

    def render_mix(
        self,
        total_duration_sec: float,
        audio_plan: dict[str, Any],
        voice_audio_path: Optional[Path],
        output_wav: Path,
    ) -> Path:
        """Mix voiceover + music (ducked, with custom offset) + scene SFX with fade-in/out and anti-clipping limiter."""
        output_wav.parent.mkdir(parents=True, exist_ok=True)
        silenzio_voluto = bool(audio_plan.get("silenzio_esplicito"))
        has_voice = bool(voice_audio_path and voice_audio_path.is_file())
        music = audio_plan.get("music") if audio_plan.get("include_music", True) else None
        musica_richiesta = bool(music)
        has_music = bool(music and Path(music["file_path"]).is_file())
        cue_richieste = [c for c in audio_plan.get("sfx_cues", [])]
        # 3.7.4 — un cue con gain 0 è una scelta (traccia muta), non un file mancante:
        # resta nel piano ma non entra nel mix, e non fa dichiarare «nessuna sorgente».
        sfx_cues = [
            c for c in cue_richieste if Path(c["file_path"]).is_file() and float(c.get("gain") or 0) > 0
        ][:16]
        clip_cues = [c for c in (audio_plan.get("clip_audio") or []) if Path(c["file_path"]).is_file()][:12]
        firma = audio_plan.get("firma") or {}
        # 3.7.4 — una firma «muta» nel mixer resta nel manifest ma non nel mix
        firma_ok = bool(firma.get("file_path") and Path(str(firma["file_path"])).is_file()) and not firma.get("muto")

        # 3.7.0 — Errore 01: si ferma QUI, non a fine montaggio con un MP4 muto.
        if not silenzio_voluto:
            if not has_voice and not has_music and not sfx_cues and not clip_cues and not firma_ok:
                mancanti: list[str] = []
                if musica_richiesta and not has_music:
                    mancanti.append(
                        f"musica «{(music or {}).get('name', 'traccia scelta')}» non trovata su disco"
                    )
                if voice_audio_path and not has_voice:
                    mancanti.append(f"voiceover non trovato ({voice_audio_path})")
                if cue_richieste and not sfx_cues:
                    mancanti.append(f"{len(cue_richieste)} effetti sonori non trovati su disco")
                dettaglio = (" Cause: " + "; ".join(mancanti) + ".") if mancanti else ""
                raise MixAudioVuoto(
                    "Nessuna sorgente audio reale per il mix: il Reel uscirebbe muto. "
                    "Aggiungi musica o effetti, genera il voiceover, oppure dichiara il Reel "
                    "intenzionalmente muto («senza_audio»)." + dettaglio
                )
            if musica_richiesta and not has_music:
                raise MixAudioVuoto(
                    f"La musica richiesta non è disponibile su disco ({(music or {}).get('file_path')}): "
                    "non la sostituisco con un'altra traccia. Ricarica il file o disattiva la musica."
                )

        # Build deterministic FFmpeg filter_complex starting from silent stereo bed
        inputs: list[str] = [
            "-f",
            "lavfi",
            "-t",
            f"{total_duration_sec:.3f}",
            "-i",
            "anullsrc=channel_layout=stereo:sample_rate=48000",
        ]
        filter_parts: list[str] = ["[0:a]volume=1.0[base]"]
        mix_labels = ["[base]"]
        idx = 1

        if has_voice and voice_audio_path:
            manifest = self.voice_manifest(
                audio_plan.get("voice_manifest"), voice_audio_path, total_duration_sec
            )
            inputs.extend(["-i", str(voice_audio_path)])
            vo_vol = float(audio_plan.get("voice_volume") or 1.05)
            filter_parts.append(
                self._voice_filter(
                    idx, manifest["start_offset_sec"], manifest["effective_duration_sec"], vo_vol
                )
            )
            mix_labels.append("[vo]")
            idx += 1

        if has_music and music:
            music_start = max(0.0, float(audio_plan.get("music_start_sec") or 0.0))
            if music_start > 0.0:
                inputs.extend(["-stream_loop", "-1", "-ss", f"{music_start:.3f}", "-i", str(music["file_path"])])
            else:
                inputs.extend(["-stream_loop", "-1", "-i", str(music["file_path"])])
            default_mvol = 0.17 if has_voice else 0.42
            raw_mvol = audio_plan.get("music_volume")
            music_vol = float(raw_mvol) if raw_mvol is not None else default_mvol
            # 3.7.4 — le dissolvenze della musica vengono dal Mixer (default 1,0/1,8 s)
            fade_in_sec = max(0.0, float(audio_plan.get("music_fade_in_sec", 1.0) if audio_plan.get("music_fade_in_sec") is not None else 1.0))
            fade_out_sec = max(0.0, float(audio_plan.get("music_fade_out_sec", 1.8) if audio_plan.get("music_fade_out_sec") is not None else 1.8))
            fade_out_start = max(0.0, total_duration_sec - fade_out_sec)
            duck = ""
            if firma_ok and firma.get("ducking_musica"):
                duck = "," + self._ducking_filter(
                    start_sec=float(firma.get("start_sec") or 0.0),
                    duration_sec=float(firma.get("durata_sec") or 0.0),
                    rampa=float(firma.get("dissolvenza_musica_sec") or 0.8),
                )
            filter_parts.append(
                f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"atrim=0:{total_duration_sec:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d={fade_in_sec:.3f},afade=t=out:st={fade_out_start:.3f}:d={fade_out_sec:.3f},"
                f"volume={music_vol:.3f}{duck}[mus]"
            )
            mix_labels.append("[mus]")
            idx += 1

        for k, cue in enumerate(sfx_cues):
            inputs.extend(["-i", str(cue["file_path"])])
            delay_ms = max(0, int(round(cue["start_sec"] * 1000)))
            cue_dur = max(0.4, float(cue["duration_sec"]))
            fade_st = max(0.1, cue_dur - 0.35)
            gain = float(cue.get("gain", 0.22)) * (0.65 if has_voice else 1.0)
            filter_parts.append(
                f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"atrim=0:{cue_dur:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.15,afade=t=out:st={fade_st:.3f}:d=0.35,"
                f"volume={gain:.3f},adelay={delay_ms}|{delay_ms}[sfx{k}]"
            )
            mix_labels.append(f"[sfx{k}]")
            idx += 1

        for k, clip in enumerate(clip_cues):
            inputs.extend(["-ss", f"{float(clip['trim_in_sec']):.3f}", "-i", str(clip["file_path"])])
            delay_ms = max(0, int(round(float(clip["start_sec"]) * 1000)))
            durata_clip = max(0.1, float(clip["duration_sec"]))
            fade_st = max(0.05, durata_clip - 0.25)
            filter_parts.append(
                f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"atrim=0:{durata_clip:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.12,afade=t=out:st={fade_st:.3f}:d=0.25,"
                f"volume={float(clip['gain']):.3f},adelay={delay_ms}|{delay_ms}[clip{k}]"
            )
            mix_labels.append(f"[clip{k}]")
            idx += 1

        if firma_ok:
            inputs.extend(["-i", str(firma["file_path"])])
            attesa_ms = max(0, int(round(float(firma.get("start_sec") or 0.0) * 1000)))
            durata_firma = max(0.2, float(firma.get("durata_sec") or 0.2))
            firma_in = max(0.0, float(firma.get("fade_in_sec", 0.06) or 0.0))
            firma_out = max(0.0, float(firma.get("fade_out_sec", 0.2) or 0.0))
            coda = max(0.0, durata_firma - firma_out)
            filter_parts.append(
                f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"atrim=0:{durata_firma:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d={firma_in:.3f},afade=t=out:st={coda:.3f}:d={firma_out:.3f},"
                f"volume={float(firma.get('volume') or 0.9):.3f},"
                f"adelay={attesa_ms}|{attesa_ms}[firma]"
            )
            mix_labels.append("[firma]")
            idx += 1

        n_mix = len(mix_labels)
        filter_parts.append(
            f"{''.join(mix_labels)}amix=inputs={n_mix}:duration=first:normalize=0,"
            f"alimiter=limit=0.891:attack=5:release=60[mixout]"
        )

        # 3.7.0 — la presenza dello stream non basta: si misura l'energia.
        # RC5.2 (P2-bis): il mix si scrive su `.tmp/`, si misura là dentro e solo
        # dopo compare al suo percorso finale (rename atomico).
        from kora_studio.media_tools import percorso_tmp, pubblica_atomico

        output_tmp = percorso_tmp(output_wav)
        run_ffmpeg(
            [
                "-y",
                "-nostdin",
                "-loglevel",
                "error",
                *inputs,
                "-filter_complex",
                ";".join(filter_parts),
                "-map",
                "[mixout]",
                "-t",
                f"{total_duration_sec:.3f}",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-f", "wav",
                str(output_tmp),
            ],
            timeout=120,
        )
        esito = verifica_audio(output_tmp, atteso_audio=not silenzio_voluto)
        audio_plan["mix_verifica"] = esito
        if esito["stato"] == "muto" and not silenzio_voluto:
            # il temporaneo NON pubblica: il wav finale resta quello precedente (o non esiste)
            raise MixAudioVuoto(
                "Il mix è stato creato ma è silenzio digitale: " + esito["messaggio"]
            )
        pubblica_atomico(output_tmp, output_wav)
        return output_wav
