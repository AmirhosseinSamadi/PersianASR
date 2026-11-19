"""Small loopback-only Studio; raw WAV uploads and one local job at a time."""

import json
import logging
import secrets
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
    ):
        self.config = config
        self.registry = registry or default_registry(1, config.whisper, config.faster_whisper)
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
        self.closed = False
        self.streaming_service = None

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

    def info(self) -> dict:
        with self.lock:
            history = []
            for j in self.jobs.values():
                draft = {}
                if j["status"] == "done":
                    try:
                        draft = self.store.draft(j["id"])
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
            return {
                "models": self.models,
                "max_bytes": self.config.audio.max_bytes,
                "max_seconds": self.config.audio.max_duration_seconds,
                "chunk_seconds": self.config.long_audio.chunk_seconds,
                "active_job_id": self.active,
                "jobs": history,
                "storage": {
                    "used_bytes": self.store.usage(),
                    **self.store.limits.model_dump(mode="json"),
                },
                "warnings": list(self.store.warnings),
                "streaming": self.streaming_service.info()
                if self.streaming_service
                else {"enabled": False},
            }

    def submit(self, stream, length: int, backend: str, mode: str, *, retry_of=None) -> str:
        if mode not in ("short", "long"):
            raise StudioRequestError(400, "Mode must be short or long")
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
            if self.active:
                raise StudioRequestError(409, "Another job is active; wait for it to finish")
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
                mode=mode,
                created_at=utc_now(),
                updated_at=utc_now(),
                retry_of=retry_of,
            ).model_dump(mode="json")
        try:
            self.update(identifier)
            with self.store.path(identifier, "input.wav").open("xb") as output:
                remaining = length
                while remaining:
                    block = stream.read(min(65536, remaining))
                    if not block:
                        raise StudioRequestError(400, "Upload ended before Content-Length")
                    output.write(block)
                    remaining -= len(block)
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
            if self.active:
                raise StudioRequestError(409, "Another job is active; wait for it to finish")
            entry = next((m for m in self.registry.list() if m["id"] == job["backend"]), None)
            if entry and entry["failure"]:
                try:
                    self.registry.unload(job["backend"])
                except Exception as exc:
                    raise StudioRequestError(409, "Model cleanup failed; restart Studio") from exc
            path = self.store.path(identifier, "input.wav")
            if not path.is_file():
                raise StudioRequestError(409, "Original audio is unavailable")
            with path.open("rb") as stream:
                return self.submit(
                    stream, path.stat().st_size, job["backend"], job["mode"], retry_of=identifier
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
            return {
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
            if self.get(identifier)["status"] not in TERMINAL or self.active == identifier:
                raise StudioRequestError(409, "Cannot delete an active job")
            self.store.delete(identifier)
            del self.jobs[identifier]
            self.cancellations.pop(identifier, None)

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
        try:
            with self.lock:
                self.check_cancelled(identifier)
                self.update(identifier, status="running")
            config = self.config
            if job["backend"] == "mock":
                config = config.model_copy(
                    update={"inference": config.inference.model_copy(update={"beam_size": None})}
                )
            # Keep this product safeguard in Studio; research/core silence contracts stay intact.
            audio = decode(self.store.path(identifier, "input.wav"), config.audio)
            silent = (
                audio.pcm.count(128) == len(audio.pcm)
                if audio.metadata.sample_width_bytes == 1
                else not any(audio.pcm)
            )
            del audio
            if silent:
                raise StudioSilentAudio
            self.check_cancelled(identifier)
            long_result = None
            if job["mode"] == "long":
                long_result = transcribe_long(
                    self.store.path(identifier, "input.wav"),
                    job["backend"],
                    self.registry,
                    config,
                    progress=lambda done, total: self.update(
                        identifier, completed_chunks=done, total_chunks=total
                    ),
                    check_cancelled=lambda: self.check_cancelled(identifier),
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
                    self.store.path(identifier, "input.wav"), job["backend"]
                )
                self.check_cancelled(identifier)
                self.update(identifier, completed_chunks=1, total_chunks=1)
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
                self.store.ensure_capacity(sum(sizes) + 2 * result_size)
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
            message = (
                "Digital silence: no signal in WAV; check microphone input and record again"
                if isinstance(exc, StudioSilentAudio)
                else "Audio validation failed: check WAV format, duration and size"
                if type(exc).__name__ == "AudioError"
                else "Local processing failed; check model availability and configured limits"
            )
            try:
                self.update(identifier, status="failed", error=message, result=None, files={})
            except (OSError, StudioRequestError):
                pass  # update retained an explicit non-durable failure in memory.
        finally:
            try:
                if self.get(identifier)["status"] == "cancelled":
                    self.registry.unload(job["backend"])
            except Exception:
                self.update(
                    identifier, status="failed", error="Model cleanup failed; restart Studio"
                )
            finally:
                with self.lock:
                    self.models = self.registry.list()
                    self.active = None

    def close(self) -> None:
        with self.lock:
            if self.closed:
                return
            self.closed = True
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
        self.end_headers()
        self.wfile.write(data)

    def json(self, status: int, data: dict) -> None:
        self.respond(status, json.dumps(data, ensure_ascii=False).encode(), "application/json")

    def do_GET(self):
        try:
            path = urlsplit(self.path).path
            self.guard(api=path.startswith("/api/"))
            state = self.server.state
            if path == "/":
                page = Path(__file__).with_name("studio.html").read_text(encoding="utf-8")
                self.respond(
                    200, page.replace("__TOKEN__", state.token).encode(), "text/html; charset=utf-8"
                )
            elif path in (
                "/recorder.js",
                "/capture-worklet.js",
                "/drafts.js",
                "/studio.js",
                "/workspace.js",
                "/studio.css",
                "/live.js",
                "/live-worklet.js",
                "/live-ui.js",
            ):
                asset = Path(__file__).with_name(path[1:])
                mime = "text/css" if path.endswith(".css") else "text/javascript"
                self.respond(200, asset.read_bytes(), mime + "; charset=utf-8")
            elif path == "/api/info":
                self.json(200, state.info())
            elif path.startswith("/api/jobs/"):
                parts = path.split("/")
                job = state.get(parts[3])
                if len(parts) == 4:
                    self.json(200, job)
                elif len(parts) == 5 and parts[4] == "draft":
                    self.json(200, state.draft(job["id"]))
                elif len(parts) == 5 and parts[4] == "recovery":
                    self.json(200, state.recovery(job["id"]))
                elif len(parts) == 5 and parts[4] == "audio":
                    self.respond(200, state.audio(job["id"]), "audio/wav")
                elif len(parts) == 6 and parts[4] == "files":
                    self.respond(200, state.export(job["id"], parts[5]), "application/octet-stream")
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

    def do_POST(self):
        try:
            self.guard(api=True)
            route = urlsplit(self.path)
            parts = route.path.split("/")
            if len(parts) == 5 and parts[1:3] == ["api", "jobs"]:
                if (
                    route.query
                    or self.headers.get("Transfer-Encoding")
                    or (self.headers.get("Content-Length", "0") != "0")
                ):
                    raise StudioRequestError(400, "Job actions accept no request body or query")
                if parts[4] == "cancel":
                    self.json(202, self.server.state.cancel(parts[3]))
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
            if set(query) != {"backend", "mode"} or any(len(v) != 1 for v in query.values()):
                raise StudioRequestError(400, "Specify one backend and one mode")
            identifier = self.server.state.submit(
                self.rfile, length, query["backend"][0], query["mode"][0]
            )
            self.json(202, {"id": identifier})
        except StudioRequestError as exc:
            self.close_connection = True
            self.json(exc.status, {"error": exc.message})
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
                or parts[4] != "draft"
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

            value = DraftWrite.model_validate_json(json.dumps(strict_json(data.decode("utf-8"))))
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
            if route.query or len(parts) != 4 or parts[1:3] != ["api", "jobs"]:
                raise StudioRequestError(404, "Route not found")
            if (
                self.headers.get("Transfer-Encoding")
                or self.headers.get("Content-Length", "0") != "0"
            ):
                raise StudioRequestError(400, "Delete accepts no request body")
            self.server.state.delete(parts[3])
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
