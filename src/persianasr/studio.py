"""Small loopback-only Studio; raw WAV uploads and one local job at a time."""

import json
import logging
import secrets
import sys
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, RLock
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from persianasr.audio import decode
from persianasr.config import AppConfig
from persianasr.exporters import render, subtitle_timing_issue, write_exports
from persianasr.pipeline import TranscriptionPipeline
from persianasr.pipeline.long_audio import transcribe_long
from persianasr.registry import ModelRegistry, default_registry
from persianasr.studio_storage import (
    TERMINAL,
    DraftWrite,
    SavedDraft,
    StoredJob,
    StudioLimits,
    StudioRequestError,
    StudioStore,
    utc_now,
)


class StudioCancelled(Exception):
    """Cooperative cancellation: raised only outside active backend calls."""


class StudioSilentAudio(Exception):
    """Exact digital silence, not a voice-activity or acoustic-quality judgement."""


class StudioState:
    def __init__(
        self,
        root: Path,
        config: AppConfig,
        registry: ModelRegistry | None = None,
        *,
        limits: StudioLimits | None = None,
        analysis_replay: bool = False,
    ):
        self.config = config
        # File selection must not disable or mutate the independently configured live service.
        from persianasr.config import StreamingConfig

        self.file_config = config.model_copy(update={"streaming": StreamingConfig()})
        self.registry = registry or default_registry(1, config.whisper, config.faster_whisper)
        self.file_profiles = []
        if config.file_profiles_enabled:
            from persianasr.profiles import profile, studio_readiness

            profile(config.default_file_profile)
            self.file_profiles = studio_readiness(self.file_config, isolate_cuda=registry is None)
            if registry is None:
                from persianasr.backends.accelerated import FasterWhisperBackend
                from persianasr.profiles import profile_config

                self.registry = default_registry(1, config.whisper)
                for key in ("small-gpu-strict", "turbo-gpu-strict"):
                    resolved = profile_config(self.file_config, key)
                    model_id = profile(key).model_id
                    present = (
                        resolved.faster_whisper.model_directory / "persianasr-bundle.json"
                    ).is_file()
                    self.registry.register(
                        model_id,
                        (lambda settings=resolved.faster_whisper: FasterWhisperBackend(settings))
                        if present
                        else None,
                        "Local assets; execution readiness is profile-specific",
                        resource_group="accelerated",
                    )
        self.models = self.registry.list()
        self.lock = RLock()
        self.store = StudioStore(root, limits or StudioLimits())
        self.root = self.store.root
        try:
            self.jobs = self.store.recover()
        except BaseException:
            self.store.close()
            raise
        self.token = secrets.token_hex(32)
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="persianasr-studio")
        self.active: str | None = None
        self.cancellations: dict[str, Event] = {}
        self.checkpoint_views = {}
        self.chunk_activity = {}
        self.closed = False
        self.streaming_service = None
        self.analysis_busy = False
        from persianasr.studio_analysis_worker import ControlledAnalysisWorker
        from persianasr.studio_assistant import MeetingAssistant
        from persianasr.studio_meeting_service import configured_service
        from persianasr.studio_speakers import SpeakerService

        self.controlled_analysis = ControlledAnalysisWorker(self, allow_replay=analysis_replay)
        self.speakers = SpeakerService(self)
        self.meeting_service = None
        try:
            self.assistant = MeetingAssistant(self)
            self.meeting_service = configured_service(self)
        except BaseException:
            self.close()
            raise

    def update(self, identifier: str, **fields) -> None:
        with self.lock:
            value = {**self.jobs[identifier], **fields, "updated_at": utc_now()}
            value = StoredJob.model_validate_json(json.dumps(value)).model_dump(mode="json")
            try:
                self.store.write(self.store.path(identifier, "status.json"), value)
            except (OSError, StudioRequestError):
                value["persistence_warning"] = "State could not be saved to disk"
                self.jobs[identifier] = value
                warning = "Job state could not be persisted; check available disk space"
                if warning not in self.store.warnings:
                    self.store.warnings.append(warning)
                raise
            self.jobs[identifier] = value

    def get(self, identifier: str) -> dict:
        with self.lock:
            if identifier not in self.jobs:
                raise StudioRequestError(404, "Job not found")
            return json.loads(json.dumps(self.jobs[identifier]))

    def file_execution(self, identifier: str):
        from persianasr.profiles import FileExecution

        path = self.store.path(identifier, "execution.json")
        if not path.exists():
            return None
        return FileExecution.model_validate_json(self.store.read(path))

    def file_routing(self, identifier: str):
        from persianasr.file_routing import FileRouting

        for name in ("routing.json", "routing-request.json"):
            path = self.store.path(identifier, name)
            if path.exists():
                return FileRouting.model_validate_json(self.store.read(path))
        return None

    def public_job(self, identifier: str) -> dict:
        job = self.get(identifier)
        try:
            execution = self.file_execution(identifier)
            if execution:
                job["execution"] = execution.model_dump(mode="json")
        except (OSError, ValueError, StudioRequestError):
            job["execution_warning"] = "Execution record unreadable; original file preserved"
        try:
            routing = self.file_routing(identifier)
            if routing:
                job["routing"] = routing.model_dump(mode="json")
        except (OSError, ValueError, StudioRequestError):
            job["routing_warning"] = "Routing metadata unreadable; original file preserved"
        if job["status"] == "done":
            from persianasr.studio_transcript import read_transcript

            try:
                transcript = read_transcript(self, identifier)
                if transcript is not None:
                    job["transcript"] = transcript.model_dump(mode="json")
            except StudioRequestError as exc:
                job["transcript_warning"] = str(exc)
        from persianasr.studio_checkpoints import summary

        checkpoint_view = summary(self, identifier)
        if checkpoint_view is not None:
            job["checkpoints"] = checkpoint_view
        from persianasr.studio_documents import metadata

        try:
            if name := metadata(self, identifier).name:
                job["library_name"] = name
        except (OSError, ValueError, StudioRequestError):
            job["library_warning"] = "Library metadata unavailable"
        return job

    def info(self) -> dict:
        with self.lock:
            history = []
            for j in self.jobs.values():
                draft = {}
                if j["status"] == "done":
                    try:
                        if self.store.path(j["id"], "draft.json").exists():
                            draft = self.store.draft(j["id"])
                        elif self.store.path(j["id"], "region-draft.v1.json").exists():
                            from persianasr.studio_transcript import region_draft

                            draft = region_draft(self, j["id"])
                    except StudioRequestError:
                        pass  # Opening the job reports the preserved unreadable draft.
                result = j.get("result") or {}
                history.append(
                    {
                        **{k: j[k] for k in ("id", "status", "backend", "mode", "created_at")},
                        "title": draft.get("title"),
                        "updated_at": draft.get("updated_at") or j["updated_at"],
                        "duration_seconds": result.get("audio", {}).get("duration_seconds"),
                        "model": result.get("model"),
                    }
                )
            models = self.registry.list()
            failures = {m["id"]: m["failure"] for m in models if m["failure"]}
            profiles = [
                {
                    **p,
                    "available": p["available"] and p["model_id"] not in failures,
                    "reason": failures.get(p["model_id"]) or p.get("reason"),
                }
                for p in self.file_profiles
            ]
            used = self.store.usage()
            reserve = 8 * self.store.limits.max_record_bytes
            recording_bytes = max(
                0,
                min(
                    self.config.audio.max_bytes,
                    self.store.limits.max_storage_bytes - used - reserve,
                ),
            )
            if len(self.jobs) >= self.store.limits.max_jobs:
                recording_bytes = 0
            return {
                "default_mode": "auto",
                "supported_modes": ["auto", "short", "long"],
                "recording": {
                    "max_bytes": recording_bytes,
                    "max_seconds": min(
                        self.config.audio.max_duration_seconds,
                        max(
                            30.0,
                            self.config.long_audio.chunk_seconds
                            * self.config.long_audio.max_chunks,
                        ),
                    ),
                    "chunk_seconds": self.config.long_audio.chunk_seconds,
                    "max_chunks": self.config.long_audio.max_chunks,
                    "available": recording_bytes > 44 and not self.closed,
                    "storage_reserve_bytes": reserve,
                },
                "max_chunks": self.config.long_audio.max_chunks,
                "models": models,
                "file_profiles": profiles,
                "default_file_profile": self.config.default_file_profile,
                "default_backend": "openai/whisper-large-v3",
                "runtime": {"interpreter": __import__("sys").executable},
                "max_bytes": self.config.audio.max_bytes,
                "max_seconds": self.config.audio.max_duration_seconds,
                "chunk_seconds": self.config.long_audio.chunk_seconds,
                "active_job_id": self.active,
                "jobs": history,
                "storage": {
                    "used_bytes": used,
                    **self.store.limits.model_dump(mode="json"),
                },
                "warnings": list(self.store.warnings),
                "streaming": self.streaming_service.info()
                if self.streaming_service
                else {"enabled": False},
            }

    def submit(
        self,
        stream,
        length: int,
        backend: str,
        mode: str = "auto",
        *,
        retry_of=None,
        profile_id: str | None = None,
        checkpoint_source=None,
    ) -> str:
        from persianasr.profiles import FileExecution, execution_fingerprint, profile

        with self.lock:
            if self.analysis_busy:
                raise StudioRequestError(409, "Meeting analysis owns the inference worker")

        if profile_id is None and self.file_profiles and backend != "mock":
            default = profile(self.config.default_file_profile)
            choices = {
                "openai/whisper-large-v3": "legacy-large-cpu",
                "faster-whisper/small": "small-gpu-strict",
                "faster-whisper/large-v3-turbo": "turbo-gpu-strict",
            }
            profile_id = default.id if default.model_id == backend else choices.get(backend)
        execution = FileExecution(
            requested_backend=backend,
            requested_device=(
                self.config.faster_whisper.device
                if backend.startswith("faster-whisper/")
                else self.config.inference.device
            ),
        )
        if profile_id is not None:
            entry = next((p for p in self.file_profiles if p["id"] == profile_id), None)
            quarantined = any(m["id"] == backend and m["failure"] for m in self.registry.list())
            if entry is None or not entry["available"] or quarantined:
                raise StudioRequestError(
                    400, "Selected file profile unavailable; no substitution attempted"
                )
            selected = profile(profile_id)
            if backend != selected.model_id:
                raise StudioRequestError(400, "Profile and backend do not match")
            execution = FileExecution(
                requested=selected,
                requested_backend=backend,
                requested_device=selected.device,
                fingerprint=execution_fingerprint(self.file_config, profile_id),
            )
        if mode not in ("auto", "short", "long"):
            raise StudioRequestError(400, "Mode must be auto, short or long")
        if not 0 < length <= self.config.audio.max_bytes:
            raise StudioRequestError(413, "Upload exceeds configured byte limit")
        available = {str(m["id"]) for m in self.models if m["installed"]}
        if backend not in available:
            raise StudioRequestError(
                400, "Selected local model is unavailable; no fallback attempted"
            )
        with self.lock:
            if self.closed:
                raise StudioRequestError(503, "Studio is shutting down")
            if self.active or self.analysis_busy:
                raise StudioRequestError(409, "Another job or meeting analysis is active")
            if len(self.jobs) >= self.store.limits.max_jobs:
                raise StudioRequestError(409, "History limit reached; delete old terminal jobs")
            self.store.ensure_capacity(length + 8 * self.store.limits.max_record_bytes)
            identifier = str(uuid4())
            directory = self.store.path(identifier)
            directory.mkdir(exist_ok=False)
            self.active = identifier
            self.cancellations[identifier] = Event()
            self.jobs[identifier] = StoredJob(
                id=identifier,
                status="uploading",
                backend=backend,
                mode="short" if mode == "auto" else mode,
                created_at=utc_now(),
                updated_at=utc_now(),
                retry_of=retry_of,
            ).model_dump(mode="json")
        try:
            import hashlib

            self.update(identifier)
            speaker_digest = hashlib.sha256()
            with self.store.path(identifier, "input.wav").open("xb") as output:
                remaining = length
                while remaining:
                    block = stream.read(min(65536, remaining))
                    if not block:
                        raise StudioRequestError(400, "Upload ended before Content-Length")
                    output.write(block)
                    speaker_digest.update(block)
                    remaining -= len(block)
            if backend != "mock":
                self.store.write(
                    self.store.path(identifier, "speaker-audio-receipt.v1.json"),
                    {
                        "schema_version": "studio-speaker-audio-receipt-1.0",
                        "job_id": identifier,
                        "audio_sha256": speaker_digest.hexdigest(),
                    },
                )
            if execution:
                self.store.write(
                    self.store.path(identifier, "execution.json"), execution.model_dump(mode="json")
                )
            from persianasr.file_routing import FileRouting

            # Immutable request and resolved records avoid rewriting a sidecar being polled.
            self.store.write(
                self.store.path(identifier, "routing-request.json"),
                FileRouting(requested_mode=mode).model_dump(mode="json"),
            )
            if checkpoint_source is not None:
                self.store.write(
                    self.store.path(identifier, "checkpoint-source.v1.json"),
                    checkpoint_source.model_dump(mode="json"),
                )
            self.update(identifier, status="queued")
            self.pool.submit(self.run, identifier)
            return identifier
        except Exception:
            try:
                self.update(identifier, status="failed", error="Upload failed")
            finally:
                with self.lock:
                    self.active = None
            raise

    def check_cancelled(self, identifier: str):
        if self.cancellations[identifier].is_set():
            raise StudioCancelled

    def cancel(self, identifier: str) -> dict:
        with self.lock:
            job = self.get(identifier)
            if job["status"] in TERMINAL:
                raise StudioRequestError(409, "Job has already finished")
            if job["status"] == "uploading":
                raise StudioRequestError(409, "Upload is still in progress")
            self.cancellations[identifier].set()
            self.update(identifier, status="cancelling")
            return self.get(identifier)

    def retry(self, identifier: str) -> str:
        with self.lock:
            job = self.get(identifier)
            if job["status"] not in {"failed", "cancelled", "interrupted"}:
                raise StudioRequestError(409, "Only unsuccessful jobs can be retried")
            if self.active or self.analysis_busy:
                raise StudioRequestError(409, "Another job or meeting analysis is active")
            entry = next((m for m in self.registry.list() if m["id"] == job["backend"]), None)
            if entry and entry["failure"]:
                try:
                    self.pool.submit(self.registry.unload, job["backend"]).result()
                except Exception as exc:
                    raise StudioRequestError(409, "Model cleanup failed; restart Studio") from exc
            path = self.store.path(identifier, "input.wav")
            if not path.is_file():
                raise StudioRequestError(409, "Original audio is unavailable")
            execution = self.file_execution(identifier)
            routing = self.file_routing(identifier)
            from persianasr.checkpoints import DIRECTORY, RetrySource
            from persianasr.studio_checkpoints import validate_reuse

            source = None
            if self.store.path(identifier, DIRECTORY).exists():
                try:
                    header = validate_reuse(self, identifier)
                    if header is None:
                        raise ValueError("Checkpoint manifest missing; files preserved")
                    if job["persistence_warning"]:
                        self.update(identifier, persistence_warning=None)
                    source = RetrySource(
                        job_id=header.job_id, identity_sha256=header.identity_sha256
                    )
                except (ValueError, OSError) as exc:
                    raise StudioRequestError(409, str(exc)) from exc
            with path.open("rb") as stream:
                return self.submit(
                    stream,
                    path.stat().st_size,
                    job["backend"],
                    routing.requested_mode if routing else job["mode"],
                    retry_of=identifier,
                    checkpoint_source=source,
                    profile_id=(
                        execution.requested.id if execution and execution.requested else None
                    ),
                )

    def draft(self, identifier: str) -> dict:
        with self.lock:
            if self.get(identifier)["status"] != "done":
                raise StudioRequestError(409, "Drafts require a completed transcription")
            return self.store.draft(identifier)

    def recovery(self, identifier: str) -> dict:
        """Read-only recovery facts; retry remains the existing explicit POST action."""
        with self.lock:
            job = self.get(identifier)
            audio = self.store.path(identifier, "input.wav")
            audio_available = audio.is_file() and audio.stat().st_size > 44
            terminal = job["status"] in TERMINAL
            durable = not job["persistence_warning"]
            installed = any(m["id"] == job["backend"] and m["installed"] for m in self.models)
            if not durable:
                reason = "state_not_durable"
            elif not terminal or self.active == identifier:
                reason = "job_active"
            elif self.active:
                reason = "worker_busy"
            elif job["status"] not in {"failed", "cancelled", "interrupted"}:
                reason = "unsupported_status"
            elif not audio_available:
                reason = "audio_unavailable"
            elif not installed:
                reason = "model_unavailable"
            elif self.closed:
                reason = "server_closing"
            else:
                reason = None
            from persianasr.studio_checkpoints import summary, validate_reuse

            checkpoints = summary(self, identifier)
            detail = None
            if (
                checkpoints is not None
                and reason in (None, "state_not_durable")
                and job["status"] in {"failed", "cancelled", "interrupted"}
                and not self.active
                and installed
                and not self.closed
            ):
                try:
                    if checkpoints.get("blocker"):
                        raise ValueError(checkpoints["blocker"])
                    validate_reuse(self, identifier)
                    from persianasr.checkpoints import DIRECTORY

                    checkpoint_bytes = sum(
                        p.stat().st_size
                        for p in self.store.path(identifier, DIRECTORY).iterdir()
                        if p.name.endswith(".json")
                    )
                    self.store.ensure_capacity(
                        audio.stat().st_size
                        + 8 * self.store.limits.max_record_bytes
                        + checkpoint_bytes
                    )
                    reason = None
                except Exception as exc:
                    reason = "checkpoint_reuse_blocked"
                    detail = str(exc)[:1000]
            return {
                "checkpoints": checkpoints,
                "checkpoint_detail": detail,
                "metadata_repair_required": bool(job["persistence_warning"] and checkpoints),
                "job_id": identifier,
                "status": job["status"],
                "audio_state": "retained"
                if terminal and durable and audio_available
                else "pending"
                if not terminal
                else "unverified",
                "transcript_state": "complete"
                if job["status"] == "done"
                and not any("ended early" in w for w in job["result"]["warnings"])
                else "incomplete",
                "retry_available": reason is None,
                "retry_blocker": reason,
            }

    def save_draft(self, identifier: str, value: DraftWrite) -> dict:
        with self.lock:
            old = self.draft(identifier)
            if value.revision != old["revision"]:
                raise StudioRequestError(409, "Draft changed in another tab; reload saved draft")
            if len(value.text) > self.store.limits.max_draft_characters:
                raise StudioRequestError(413, "Draft exceeds configured text limit")
            result = self.get(identifier)["result"]
            if value.segment_texts is not None:
                segments = result["segments"]
                if set(value.segment_texts) != {str(i) for i in range(len(segments))}:
                    raise StudioRequestError(
                        400, "Segment edits require every original segment index"
                    )
                combined = " ".join(value.segment_texts[str(i)] for i in range(len(segments)))
                if not segments or combined != value.text:
                    raise StudioRequestError(
                        400, "Segment edits must match the complete edited text"
                    )
            title = value.title if "title" in value.model_fields_set else old.get("title")
            draft = SavedDraft(
                text=value.text,
                revision=value.revision + 1,
                updated_at=utc_now(),
                title=title,
                segment_texts=value.segment_texts,
            )
            data = draft.model_dump(mode="json")
            self.store.write(self.store.path(identifier, "draft.json"), data)
            return data

    def subtitles(self, identifier: str, kind: str) -> bytes:
        """Export only persisted user text with original, verified segment intervals."""
        if kind not in ("srt", "vtt"):
            raise StudioRequestError(404, "Unsupported subtitle format")
        with self.lock:
            job = self.get(identifier)
            saved = self.draft(identifier)
            from persianasr.schemas import TranscriptionResult

            result = TranscriptionResult.model_validate_json(json.dumps(job["result"]))
            edits = saved.get("segment_texts")
            if edits is None and saved["text"] is not None and saved["text"] != result.display_text:
                raise StudioRequestError(409, "Whole-text edits have no verified segment alignment")
            if edits is not None:
                if set(edits) != {str(i) for i in range(len(result.segments))}:
                    raise StudioRequestError(
                        409, "Saved segment indexes no longer match the result"
                    )
                if " ".join(edits[str(i)] for i in range(len(result.segments))) != saved["text"]:
                    raise StudioRequestError(409, "Saved segment text is inconsistent")
                result = result.model_copy(
                    update={
                        "segments": tuple(
                            s.model_copy(update={"edited_text": edits[str(i)]})
                            for i, s in enumerate(result.segments)
                        ),
                        "edited_text": saved["text"],
                    }
                )
            from persianasr.errors import CapabilityError

            try:
                data = render(result, kind, edited=edits is not None).encode("utf-8")
            except CapabilityError as exc:
                raise StudioRequestError(409, str(exc)) from exc
            if len(data) > self.store.limits.max_export_bytes:
                raise StudioRequestError(413, "Subtitle export exceeds byte limit")
            return data

    def delete(self, identifier: str):
        with self.lock:
            if (
                self.analysis_busy
                or self.get(identifier)["status"] not in TERMINAL
                or self.active == identifier
            ):
                raise StudioRequestError(409, "Cannot delete an active job")
            self.store.delete(identifier)
            del self.jobs[identifier]
            self.cancellations.pop(identifier, None)
            self.controlled_analysis.forget(identifier)
            self.assistant.tasks.pop(identifier, None)

    def export(self, identifier: str, kind: str) -> bytes:
        with self.lock:
            job = self.get(identifier)
            if job["status"] != "done" or kind not in job["files"]:
                raise StudioRequestError(404, "Completed export not available")
            file = self.store.path(identifier, "exports", job["files"][kind])
            return self.store.read(file, self.store.limits.max_export_bytes)

    def audio(self, identifier: str) -> bytes:
        """Read only a completed job's retained input, within the upload byte budget."""
        with self.lock:
            if self.get(identifier)["status"] != "done":
                raise StudioRequestError(409, "Audio review requires a completed transcription")
            return self.store.read(
                self.store.path(identifier, "input.wav"), self.config.audio.max_bytes
            )

    def run(self, identifier: str) -> None:
        job = self.get(identifier)
        execution = None
        journal = None
        guarded_cpu = False

        def boundary():
            self.check_cancelled(identifier)
            if guarded_cpu:
                from persianasr.meeting_resources import MIN_AVAILABLE_RAM, available_ram

                if (available_ram() or 0) < MIN_AVAILABLE_RAM:
                    raise ValueError("Insufficient available RAM at ASR checkpoint")

        stage = "processing"
        try:
            execution = self.file_execution(identifier)
            with self.lock:
                self.check_cancelled(identifier)
                self.update(identifier, status="running")
            config = self.file_config
            if execution and execution.requested:
                from persianasr.profiles import execution_fingerprint, profile, profile_config

                selected = execution.requested
                if selected != profile(selected.id) or selected.model_id != job["backend"]:
                    raise ValueError("Execution profile identity mismatch")
                if execution.fingerprint != execution_fingerprint(config, selected.id):
                    raise ValueError("Execution profile changed; submit a new job")
                config = profile_config(config, selected.id)
            if job["backend"] == "mock":
                config = config.model_copy(
                    update={"inference": config.inference.model_copy(update={"beam_size": None})}
                )
            # Keep this product safeguard in Studio; research/core silence contracts stay intact.
            audio = decode(self.store.path(identifier, "input.wav"), config.audio)
            from persianasr.file_routing import resolve_audio

            request = self.file_routing(identifier)
            routing = resolve_audio(
                audio, config, request.requested_mode if request else job["mode"]
            )
            self.store.write(
                self.store.path(identifier, "routing.json"), routing.model_dump(mode="json")
            )
            self.update(
                identifier,
                mode=routing.resolved_mode,
                total_chunks=routing.total_chunks,
                completed_chunks=0,
            )
            silent = (
                audio.pcm.count(128) == len(audio.pcm)
                if audio.metadata.sample_width_bytes == 1
                else not any(audio.pcm)
            )
            if silent:
                raise StudioSilentAudio
            self.check_cancelled(identifier)
            if routing.resolved_mode == "long":
                from persianasr.studio_checkpoints import prepare

                journal = prepare(self, identifier, audio, config, execution)
            del audio
            if execution and execution.requested:
                from persianasr.backends.accelerated import FasterWhisperBackend
                from persianasr.backends.whisper import WhisperBackend

                stage = "initialization"
                factory = (
                    (lambda: WhisperBackend(config.whisper))
                    if (execution.requested.backend == "transformers")
                    else (lambda: FasterWhisperBackend(config.faster_whisper))
                )
                self.registry.configure(job["backend"], factory, execution.fingerprint)
                if journal is None or len(journal.entries) < len(journal.header.identity.plan):
                    guarded_cpu = selected.id == "small-cpu" and sys.platform == "win32"
                    if guarded_cpu:
                        from persianasr.meeting_resources import require_small_cpu_memory

                        size = self.store.path(identifier, "input.wav").stat().st_size
                        require_small_cpu_memory(size)
                    loaded = self.registry.load(job["backend"])
                    native = getattr(getattr(loaded, "_model", None), "model", None)
                    execution = execution.model_copy(
                        update={
                            "actual_model_id": loaded.model_info().id,
                            "actual_backend": loaded.model_info().runtime,
                            "actual_device": getattr(native, "device", execution.requested.device),
                            "actual_compute_type": getattr(
                                native, "compute_type", execution.requested.compute_type
                            ),
                            "fallback_occurred": False,
                        }
                    )
                    del native, loaded
                    boundary()
            stage = "inference"
            long_result = None
            transcripts = []
            if routing.resolved_mode == "long":
                long_result = transcribe_long(
                    self.store.path(identifier, "input.wav"),
                    job["backend"],
                    self.registry,
                    config,
                    transcript_sink=transcripts.append,
                    journal=journal,
                    progress=lambda done, total: self.update(
                        identifier, completed_chunks=done, total_chunks=total
                    ),
                    check_cancelled=boundary,
                )
                result = long_result.result
            else:
                config = config.model_copy(
                    update={
                        "audio": config.audio.model_copy(
                            update={
                                "max_duration_seconds": min(30.0, config.audio.max_duration_seconds)
                            }
                        )
                    }
                )
                self.check_cancelled(identifier)
                result = TranscriptionPipeline(self.registry, config).transcribe(
                    self.store.path(identifier, "input.wav"),
                    job["backend"],
                    transcript_sink=transcripts.append,
                )
                self.check_cancelled(identifier)
                self.update(identifier, completed_chunks=1, total_chunks=1)
            boundary()
            stage = "processing"
            if execution:
                from persianasr.profiles import ChunkExecution

                chunk_execution = (
                    tuple(
                        ChunkExecution(
                            index=c.index,
                            device=c.local_result.processing.device,
                            compute_type=c.local_result.processing.precision,
                            warnings=c.local_result.warnings,
                        )
                        for c in long_result.chunks
                    )
                    if long_result
                    else ()
                )
                devices = {c.device for c in chunk_execution}
                precisions = {c.compute_type for c in chunk_execution}
                execution = execution.model_copy(
                    update={
                        "chunks": chunk_execution,
                        "actual_model_id": result.model.id,
                        "actual_backend": result.model.runtime,
                        "actual_device": "mixed" if len(devices) > 1 else result.processing.device,
                        "actual_compute_type": (
                            "mixed" if len(precisions) > 1 else result.processing.precision
                        ),
                        "fallback_occurred": (
                            execution.requested_device == "cuda"
                            and result.processing.device != "cuda"
                        )
                        or any(
                            "fallback" in w.lower() or "retried once on CPU" in w
                            for w in result.warnings
                        ),
                    }
                )
                self.store.write(
                    self.store.path(identifier, "execution.json"), execution.model_dump(mode="json")
                )
            transcript = transcripts[0]
            transcript_size = len(transcript.model_dump_json().encode("utf-8"))
            if transcript_size > self.store.limits.max_record_bytes:
                raise ValueError("Transcript exceeds Studio metadata limit")
            formats = ("txt", "json")
            if subtitle_timing_issue(result) is None:
                formats += ("srt",)
            sizes = [len(render(result, kind).encode("utf-8")) for kind in formats]
            sidecar = long_result.model_dump_json(indent=2) if long_result else None
            if sidecar:
                sizes.append(len(sidecar.encode("utf-8")))
            if max(sizes) > self.store.limits.max_export_bytes:
                raise ValueError("Export exceeds Studio byte limit")
            # Validate result and capacity before any exports are published.
            candidate = {
                **self.get(identifier),
                "status": "done",
                "result": result.model_dump(mode="json"),
                "files": {},
            }
            result_size = len(
                StoredJob.model_validate_json(json.dumps(candidate))
                .model_dump_json()
                .encode("utf-8")
            )
            if result_size > self.store.limits.max_record_bytes:
                raise ValueError("Result exceeds Studio metadata limit")
            with self.lock:
                self.check_cancelled(identifier)
                self.store.ensure_capacity(sum(sizes) + 2 * result_size + transcript_size)
                self.store.write(
                    self.store.path(identifier, "transcript.v1.json"),
                    transcript.model_dump(mode="json"),
                )
                paths = write_exports(result, self.store.path(identifier, "exports"), formats)
                files = {path.suffix[1:]: path.name for path in paths}
                if sidecar:
                    name = f"{result.job_id}.chunks.json"
                    with self.store.path(identifier, "exports", name).open(
                        "x", encoding="utf-8", newline="\n"
                    ) as stream:
                        stream.write(sidecar)
                    files["chunks"] = name
                self.update(
                    identifier, status="done", result=result.model_dump(mode="json"), files=files
                )
        except StudioCancelled:
            try:
                self.update(
                    identifier, status="cancelled", error="Cancelled at a safe processing boundary"
                )
            except (OSError, StudioRequestError):
                pass
        except Exception as exc:
            logging.getLogger(__name__).error(
                "studio_job_failed", extra={"job_id": identifier, "category": type(exc).__name__}
            )
            if execution:
                if "initialization failed" in str(exc).lower():
                    stage = "initialization"
                execution = execution.model_copy(
                    update={
                        "failure_stage": stage,
                        "failure_code": type(exc).__name__,
                    }
                )
                try:
                    self.store.write(
                        self.store.path(identifier, "execution.json"),
                        execution.model_dump(mode="json"),
                    )
                except (OSError, StudioRequestError):
                    pass  # Existing job failure and persistence-warning path remains authoritative.
            message = (
                "Digital silence: no signal in WAV; check microphone input and record again"
                if isinstance(exc, StudioSilentAudio)
                else "Audio validation failed: " + str(exc)
                if type(exc).__name__ == "AudioError"
                else str(exc)
                if isinstance(exc, (ValueError, StudioRequestError))
                else "Local processing failed; check model availability and configured limits"
            )
            if journal is not None:
                activity = self.chunk_activity.get(identifier)
                location = (
                    ("chunk " + str(activity["index"] + 1))
                    if activity and stage == "inference"
                    else stage
                )
                message += (
                    f" [{location}; {len(journal.entries)}/{len(journal.header.identity.plan)} "
                    "durable checkpoints retained]"
                )
            try:
                self.update(identifier, status="failed", error=message, result=None, files={})
            except (OSError, StudioRequestError):
                pass  # update retained an explicit non-durable failure in memory.
        finally:
            try:
                if guarded_cpu or self.get(identifier)["status"] == "cancelled":
                    self.registry.unload(job["backend"])
            except Exception:
                self.update(
                    identifier, status="failed", error="Model cleanup failed; restart Studio"
                )
            finally:
                with self.lock:
                    self.models = self.registry.list()
                    self.active = None
                    self.chunk_activity.pop(identifier, None)

    def close(self) -> None:
        with self.lock:
            if self.closed:
                return
            self.closed = True
            self.controlled_analysis.cancel_active()
            if hasattr(self, "assistant"):
                self.assistant.cancel()
            self.speakers.cancellation.set()
            if self.meeting_service:
                self.meeting_service.cancel.set()
            if self.active and self.jobs[self.active]["status"] not in TERMINAL:
                self.cancellations[self.active].set()
        try:
            if self.streaming_service:
                self.streaming_service.close()

            def unload_models():
                # Inspect after queued file jobs finish: they may still load a model.
                for entry in self.registry.list():
                    if entry["loaded"]:
                        self.registry.unload(str(entry["id"]))

            try:
                # Native CUDA resources belong to the inference worker. Destroy them
                # there before that thread exits, after any queued work has drained.
                self.pool.submit(unload_models).result()
            finally:
                self.pool.shutdown(wait=True)
        finally:
            self.store.close()


class StudioServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, state: StudioState, port: int = 8765):
        self.state = state
        super().__init__(("127.0.0.1", port), StudioHandler)
        if state.config.streaming.enabled:
            from persianasr.studio_stream import StreamingService

            try:
                state.streaming_service = StreamingService(state, self.server_port)
            except BaseException:
                super().server_close()
                raise


class StudioHandler(BaseHTTPRequestHandler):
    server: StudioServer

    def setup(self):
        super().setup()
        self.connection.settimeout(30)

    def log_message(self, format, *args):
        logging.getLogger(__name__).debug(format, *args)

    def guard(self, *, api: bool) -> None:
        host = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host") != host:
            raise StudioRequestError(403, "Invalid local host")
        origin = self.headers.get("Origin")
        if origin is not None and origin != f"http://{host}":
            raise StudioRequestError(403, "Cross-origin access is not allowed")
        if api and not secrets.compare_digest(
            self.headers.get("X-PersianASR-Token", "").encode(), self.server.state.token.encode()
        ):
            raise StudioRequestError(403, "Invalid session token; reload Studio")

    def respond(self, status: int, data: bytes, mime: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        try:
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            # Navigation closed the client. A second response cannot be delivered.
            self.close_connection = True

    def json(self, status: int, data: dict) -> None:
        self.respond(status, json.dumps(data, ensure_ascii=False).encode(), "application/json")

    def do_GET(self):
        try:
            path = urlsplit(self.path).path
            self.guard(api=path.startswith("/api/"))
            state = self.server.state
            if path in ("/", "/classic"):
                base = Path(__file__).parent
                page = (base / ("canvas/index.html" if path == "/" else "studio.html")).read_text(
                    encoding="utf-8"
                )
                self.respond(
                    200, page.replace("__TOKEN__", state.token).encode(), "text/html; charset=utf-8"
                )
            elif path.startswith("/canvas/"):
                name = path.removeprefix("/canvas/")
                styles = {"tokens.css", "workspace.css", "app.css", "assistant.css"}
                scripts = {
                    "app.js",
                    "appearance.js",
                    "report.js",
                    "controls.js",
                    "speakers.js",
                    "assistant.js",
                    "documents.js",
                }
                images = {
                    "assets/" + key + ".jpg"
                    for key in (
                        "saffron-dream",
                        "iris-garden",
                        "sorbet",
                        "moonlight",
                        "nocturne",
                        "cover-crocus",
                        "cover-geometry",
                        "cover-water",
                    )
                }
                base = Path(__file__).with_name("canvas")
                if name in styles:
                    mime = "text/css; charset=utf-8"
                elif name in scripts:
                    mime = "text/javascript; charset=utf-8"
                elif name in images:
                    mime = "image/jpeg"
                elif name in {"assets/Vazirmatn-Regular.woff2", "assets/Vazirmatn-Bold.woff2"}:
                    base = base.parent
                    mime = "font/woff2"
                else:
                    raise StudioRequestError(404, "Canvas asset unavailable")
                self.respond(200, (base / name).read_bytes(), mime)
            elif path in (
                "/recorder.js",
                "/capture-worklet.js",
                "/drafts.js",
                "/studio.js",
                "/workspace.js",
                "/meeting.js",
                "/intelligence.js",
                "/intelligence.css",
                "/studio.css",
                "/live.js",
                "/live-worklet.js",
                "/live-ui.js",
            ):
                asset = Path(__file__).with_name(path[1:])
                mime = "text/css" if path.endswith(".css") else "text/javascript"
                self.respond(200, asset.read_bytes(), mime + "; charset=utf-8")
            elif path in ("/assets/Vazirmatn-Regular.woff2", "/assets/Vazirmatn-Bold.woff2"):
                font = Path(__file__).with_name("assets") / path.rsplit("/", 1)[1]
                self.respond(200, font.read_bytes(), "font/woff2")
            elif path == "/assets/Vazirmatn-OFL.txt":
                license_path = Path(__file__).with_name("assets") / "Vazirmatn-OFL.txt"
                self.respond(200, license_path.read_bytes(), "text/plain; charset=utf-8")
            elif path == "/api/info":
                self.json(200, state.info())
            elif path == "/api/library":
                from persianasr.studio_documents import catalog

                query = parse_qs(urlsplit(self.path).query, keep_blank_values=True)
                if set(query) - {"q"} or len(query.get("q", [""])) != 1:
                    raise StudioRequestError(400, "Invalid library query")
                self.json(200, catalog(state, query.get("q", [""])[0]))
            elif path.startswith("/api/jobs/"):
                parts = path.split("/")
                job = state.get(parts[3])
                if len(parts) == 4:
                    self.json(200, state.public_job(job["id"]))
                elif len(parts) == 5 and parts[4] == "speakers":
                    self.json(200, state.speakers.read(job["id"], urlsplit(self.path).query))
                elif len(parts) == 5 and parts[4] == "speaker-analysis":
                    self.json(200, state.speakers.status(job["id"]))
                elif len(parts) == 5 and parts[4] == "meeting-assistant":
                    if urlsplit(self.path).query:
                        raise StudioRequestError(400, "Conversation accepts no query")
                    self.json(200, state.assistant.read(job["id"]))
                elif len(parts) == 5 and parts[4] == "meeting-assistant-citation":
                    cited = state.assistant.citation(job["id"], urlsplit(self.path).query)
                    if isinstance(cited, bytes):
                        self.respond(200, cited, "audio/wav")
                    else:
                        self.json(200, cited)
                elif len(parts) == 5 and parts[4] == "speaker-audio":
                    wave = state.speakers.audio(job["id"], urlsplit(self.path).query)
                    self.respond(200, wave, "audio/wav")
                elif len(parts) == 5 and parts[4] == "transcript":
                    from persianasr.studio_transcript import require_transcript

                    self.json(200, require_transcript(state, job["id"]).model_dump(mode="json"))
                elif len(parts) == 5 and parts[4] == "meeting-analysis":
                    if state.meeting_service is None:
                        raise StudioRequestError(503, "Meeting provider is disabled")
                    self.json(200, state.meeting_service.status(job["id"]))
                elif len(parts) == 5 and parts[4] == "meeting-report":
                    from persianasr.studio_meeting import read_report

                    self.json(200, read_report(state, job["id"]))
                elif len(parts) == 5 and parts[4] == "meeting-intelligence":
                    from persianasr.studio_intelligence import read

                    self.json(
                        200,
                        read(
                            state,
                            job["id"],
                            urlsplit(self.path).query,
                            finding_review=self.headers.get("X-PersianASR-Finding-Review") == "1",
                        ),
                    )
                elif len(parts) == 5 and parts[4] == "meeting-intelligence-history":
                    from persianasr.studio_intelligence import workspace_history

                    self.json(200, workspace_history(state, job["id"]))
                elif len(parts) == 5 and parts[4] == "meeting-intelligence-region":
                    from persianasr.studio_intelligence import workspace_region

                    self.json(200, workspace_region(state, job["id"], urlsplit(self.path).query))
                elif len(parts) == 5 and parts[4] in (
                    "meeting-reviewed-summary",
                    "meeting-reviewed-summary-export",
                ):
                    from persianasr.studio_reviewed_summary import export, read

                    operation = export if parts[4].endswith("-export") else read
                    self.json(200, operation(state, job["id"], urlsplit(self.path).query))
                elif len(parts) == 5 and parts[4] == "region-draft":
                    from persianasr.studio_transcript import region_draft

                    self.json(200, region_draft(state, job["id"]))
                elif len(parts) == 5 and parts[4] == "draft":
                    self.json(200, state.draft(job["id"]))
                elif len(parts) == 5 and parts[4] == "partial":
                    from persianasr.studio_checkpoints import partial

                    data = partial(state, job["id"]).model_dump_json().encode("utf-8")
                    self.respond(200, data, "application/json")
                elif len(parts) == 5 and parts[4] == "recovery":
                    self.json(200, state.recovery(job["id"]))
                elif len(parts) == 5 and parts[4] == "audio":
                    self.respond(200, state.audio(job["id"]), "audio/wav")
                elif len(parts) == 6 and parts[4] == "files":
                    self.respond(200, state.export(job["id"], parts[5]), "application/octet-stream")
                elif len(parts) == 6 and parts[4] == "region-subtitles":
                    from persianasr.studio_transcript import subtitles

                    if parts[5] not in ("srt", "vtt"):
                        raise StudioRequestError(404, "Unsupported subtitle format")
                    self.respond(
                        200, subtitles(state, job["id"], parts[5]), "text/plain; charset=utf-8"
                    )
                elif len(parts) == 6 and parts[4] == "subtitles":
                    mime = "text/vtt" if parts[5] == "vtt" else "application/x-subrip"
                    self.respond(
                        200, state.subtitles(job["id"], parts[5]), mime + "; charset=utf-8"
                    )
                else:
                    raise StudioRequestError(404, "Route not found")
            else:
                raise StudioRequestError(404, "Route not found")
        except StudioRequestError as exc:
            self.json(exc.status, {"error": exc.message})
        except (OSError, ValueError, IndexError):
            self.json(400, {"error": "Unable to read local request/export"})

    def finish_rejected_upload(self, length: int) -> None:
        """Give a loopback client time to receive the conflict before closing on unread PCM."""
        import socket
        from time import monotonic

        try:
            self.connection.shutdown(socket.SHUT_WR)
            deadline = monotonic() + 0.25
            while length:
                remaining = deadline - monotonic()
                if remaining <= 0:
                    break
                self.connection.settimeout(remaining)
                block = self.rfile.read1(min(65536, length))
                if not block:
                    break
                length -= len(block)
        except OSError:
            pass  # The response is already sent. The client may have abandoned the upload.

    def do_POST(self):
        upload_length = 0
        try:
            self.guard(api=True)
            route = urlsplit(self.path)
            parts = route.path.split("/")
            if len(parts) == 5 and parts[1:3] == ["api", "jobs"]:
                if parts[4] == "meeting-assistant":
                    from persianasr.studio_assistant import Ask

                    if (
                        route.query
                        or self.headers.get("Transfer-Encoding")
                        or len(self.headers.get_all("Content-Length", [])) != 1
                    ):
                        raise StudioRequestError(400, "Specify one bounded question body")
                    length = int(self.headers["Content-Length"])
                    if not 0 < length <= 4096:
                        raise StudioRequestError(413, "Question exceeds byte limit")
                    if self.headers.get_content_type() != "application/json":
                        raise StudioRequestError(415, "Question requires JSON")
                    from persianasr.evaluation.inputs import strict_json

                    value = Ask.model_validate(strict_json(self.rfile.read(length).decode("utf-8")))
                    self.json(202, self.server.state.assistant.ask(parts[3], value))
                    return
                if parts[4] == "speaker-analysis":
                    import re

                    count = re.fullmatch(r"count=([1-9]|1[0-6])", route.query)
                    if (
                        (route.query and not count)
                        or self.headers.get("Transfer-Encoding")
                        or (self.headers.get("Content-Length", "0") != "0")
                    ):
                        raise StudioRequestError(400, "Invalid speaker analysis request")
                    requested = int(count[1]) if count else None
                    self.json(202, self.server.state.speakers.start(parts[3], requested))
                    return
                if (
                    route.query
                    or self.headers.get("Transfer-Encoding")
                    or (self.headers.get("Content-Length", "0") != "0")
                ):
                    raise StudioRequestError(400, "Job actions accept no request body or query")
                if parts[4] == "meeting-report":
                    from persianasr.studio_meeting import generate

                    if self.server.state.meeting_service is None:
                        self.json(200, generate(self.server.state, parts[3]))
                    else:
                        self.json(202, self.server.state.meeting_service.start(parts[3]))
                elif parts[4] == "meeting-cancel":
                    if self.server.state.meeting_service is None:
                        raise StudioRequestError(503, "Meeting provider is disabled")
                    self.json(202, self.server.state.meeting_service.cancel_task(parts[3]))
                elif parts[4] == "cancel":
                    self.json(202, self.server.state.cancel(parts[3]))
                elif parts[4] == "speaker-cancel":
                    self.json(202, self.server.state.speakers.cancel(parts[3]))
                elif parts[4] == "meeting-assistant-cancel":
                    self.json(202, self.server.state.assistant.cancel(parts[3]))
                elif parts[4] == "retry":
                    self.json(202, {"id": self.server.state.retry(parts[3])})
                else:
                    raise StudioRequestError(404, "Route not found")
                return
            if route.path != "/api/jobs":
                raise StudioRequestError(404, "Route not found")
            if self.headers.get("Transfer-Encoding"):
                raise StudioRequestError(400, "Chunked uploads are not accepted")
            if self.headers.get("Content-Length") is None:
                raise StudioRequestError(411, "Content-Length required")
            if len(self.headers.get_all("Content-Length", [])) != 1:
                raise StudioRequestError(400, "Specify one Content-Length")
            length = int(self.headers["Content-Length"])
            if not 0 < length <= self.server.state.config.audio.max_bytes:
                raise StudioRequestError(413, "Upload is empty or exceeds configured byte limit")
            if self.headers.get_content_type() not in ("audio/wav", "application/octet-stream"):
                raise StudioRequestError(415, "Upload a raw PCM WAV file")
            query = parse_qs(route.query, keep_blank_values=True)
            if set(query) not in (
                {"backend", "mode"},
                {"profile", "mode"},
                {"backend", "profile", "mode"},
                {"backend"},
                {"profile"},
                {"backend", "profile"},
            ) or any(len(v) != 1 for v in query.values()):
                raise StudioRequestError(400, "Specify one backend and one mode")
            profile_id = query.get("profile", [None])[0]
            backend = query.get("backend", [None])[0]
            if profile_id is not None:
                from persianasr.profiles import PROFILES

                selected = PROFILES.get(profile_id)
                if selected is None:
                    raise StudioRequestError(400, "Unknown file execution profile")
                backend = backend or selected.model_id
            upload_length = length
            identifier = self.server.state.submit(
                self.rfile, length, backend, query.get("mode", ["auto"])[0], profile_id=profile_id
            )
            self.json(202, {"id": identifier})
        except StudioRequestError as exc:
            self.close_connection = True
            self.json(exc.status, {"error": exc.message})
            if upload_length and exc.status == 409:
                self.finish_rejected_upload(upload_length)
        except (OSError, ValueError):
            self.close_connection = True
            self.json(400, {"error": "Unable to accept WAV upload"})

    def do_PUT(self):
        try:
            self.guard(api=True)
            route = urlsplit(self.path)
            parts = route.path.split("/")
            if (
                route.query
                or len(parts) != 5
                or parts[1:3] != ["api", "jobs"]
                or parts[4]
                not in (
                    "draft",
                    "region-draft",
                    "meeting-report",
                    "meeting-intelligence",
                    "meeting-intelligence-review",
                    "meeting-intelligence-finding-review",
                    "meeting-reviewed-summary",
                    "speakers",
                    "library-entry",
                    "publication",
                )
            ):
                raise StudioRequestError(404, "Route not found")
            if (
                self.headers.get("Transfer-Encoding")
                or len(self.headers.get_all("Content-Length", [])) != 1
            ):
                raise StudioRequestError(400, "Specify one bounded Content-Length")
            length = int(self.headers["Content-Length"])
            if not 0 < length <= self.server.state.store.limits.max_record_bytes:
                raise StudioRequestError(413, "Draft request exceeds byte limit")
            if self.headers.get_content_type() != "application/json":
                raise StudioRequestError(415, "Draft requires JSON")
            data = self.rfile.read(length)
            if len(data) != length:
                raise StudioRequestError(400, "Incomplete draft request")
            from persianasr.evaluation.inputs import strict_json

            body = json.dumps(strict_json(data.decode("utf-8")))
            if parts[4] in ("library-entry", "publication"):
                from persianasr.studio_documents import Entry, Publication, publish, update_entry

                if parts[4] == "library-entry":
                    entry = Entry.model_validate_json(body)
                    self.json(200, update_entry(self.server.state, parts[3], entry))
                else:
                    options = Publication.model_validate_json(body)
                    data = publish(self.server.state, parts[3], options)
                    self.respond(200, data, "application/octet-stream")
                return
            if parts[4] == "meeting-intelligence":
                from persianasr.meeting_intelligence import IntelligenceWrite
                from persianasr.studio_intelligence import save

                value = IntelligenceWrite.model_validate_json(body)
                self.json(200, save(self.server.state, parts[3], value))
            elif parts[4] == "meeting-intelligence-review":
                from persianasr.meeting_intelligence import ReviewWrite
                from persianasr.studio_intelligence import review

                value = ReviewWrite.model_validate_json(body)
                self.json(200, review(self.server.state, parts[3], value))
            elif parts[4] == "meeting-intelligence-finding-review":
                from persianasr.meeting_finding_review import FindingWrite
                from persianasr.studio_intelligence import change_findings

                value = FindingWrite.model_validate_json(body)
                self.json(200, change_findings(self.server.state, parts[3], value))
            elif parts[4] == "meeting-reviewed-summary":
                from persianasr.studio_reviewed_summary import SummaryWrite, save

                value = SummaryWrite.model_validate_json(body)
                self.json(200, save(self.server.state, parts[3], value))
            elif parts[4] == "speakers":
                self.json(200, self.server.state.speakers.edit(parts[3], body))
            elif parts[4] == "meeting-report":
                from persianasr.meeting import ReportWrite
                from persianasr.studio_meeting import update_report

                value = ReportWrite.model_validate_json(body)
                self.json(200, update_report(self.server.state, parts[3], value))
            elif parts[4] == "region-draft":
                from persianasr.studio_transcript import save_region_draft
                from persianasr.transcript import RegionDraftWrite

                value = RegionDraftWrite.model_validate_json(body)
                self.json(200, save_region_draft(self.server.state, parts[3], value))
            else:
                value = DraftWrite.model_validate_json(body)
                self.json(200, self.server.state.save_draft(parts[3], value))
        except StudioRequestError as exc:
            self.close_connection = True
            self.json(exc.status, {"error": exc.message})
        except (OSError, ValueError):
            self.close_connection = True
            self.json(400, {"error": "Unable to save draft; existing text preserved"})

    def do_DELETE(self):
        try:
            self.guard(api=True)
            route = urlsplit(self.path)
            parts = route.path.split("/")
            if (
                route.query
                or parts[1:3] != ["api", "jobs"]
                or not (len(parts) == 4 or len(parts) == 5 and parts[4] == "meeting-assistant")
            ):
                raise StudioRequestError(404, "Route not found")
            if (
                self.headers.get("Transfer-Encoding")
                or self.headers.get("Content-Length", "0") != "0"
            ):
                raise StudioRequestError(400, "Delete accepts no request body")
            state = self.server.state
            if len(parts) == 5:
                self.json(200, state.assistant.clear(parts[3]))
            else:
                state.delete(parts[3])
                self.json(200, {"deleted": True})
        except StudioRequestError as exc:
            self.close_connection = True
            self.json(exc.status, {"error": exc.message})
        except (OSError, ValueError):
            self.json(400, {"error": "Unable to delete job"})


def serve(
    config: AppConfig, root: Path, port: int = 8765, limits: StudioLimits | None = None
) -> None:
    if not 0 <= port <= 65535:
        raise ValueError("Port must be in [0,65535]")
    state = StudioState(root, config, limits=limits)
    try:
        server = StudioServer(state, port)
        try:
            print(f"PersianASR Studio: http://127.0.0.1:{server.server_port}", flush=True)
            server.serve_forever()
        except KeyboardInterrupt:
            print(
                "Stopping Studio; active inference finishes its current safe boundary.", flush=True
            )
        finally:
            server.server_close()
    finally:
        state.close()
