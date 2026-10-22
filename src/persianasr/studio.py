"""Small loopback-only Studio; raw WAV uploads and one local job at a time."""

import json
import logging
import secrets
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import RLock
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from persianasr.config import AppConfig
from persianasr.exporters import write_exports
from persianasr.pipeline import TranscriptionPipeline
from persianasr.pipeline.long_audio import transcribe_long
from persianasr.registry import ModelRegistry, default_registry


class StudioRequestError(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message


class StudioState:
    def __init__(self, root: Path, config: AppConfig, registry: ModelRegistry | None = None):
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.config = config
        self.registry = registry or default_registry(1, config.whisper)
        self.token = secrets.token_hex(32)
        self.lock = RLock()
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="persianasr-studio")
        self.jobs: dict[str, dict] = {}
        self.active: str | None = None

    def update(self, identifier: str, **fields) -> None:
        with self.lock:
            self.jobs[identifier].update(fields)
            temporary = self.root / identifier / "status.tmp"
            temporary.write_text(
                json.dumps(self.jobs[identifier], ensure_ascii=False), encoding="utf-8"
            )
            temporary.replace(self.root / identifier / "status.json")

    def get(self, identifier: str) -> dict:
        with self.lock:
            if identifier not in self.jobs:
                raise StudioRequestError(404, "Job not found in this server session")
            return dict(self.jobs[identifier])

    def submit(self, stream, length: int, backend: str, mode: str) -> str:
        if mode not in ("short", "long"):
            raise StudioRequestError(400, "Mode must be short or long")
        available = {str(m["id"]) for m in self.registry.list() if m["installed"]}
        if backend not in available:
            raise StudioRequestError(
                400, "Selected local model is unavailable; no fallback attempted"
            )
        with self.lock:
            if self.active:
                raise StudioRequestError(409, "Another job is active; wait for it to finish")
            if len(self.jobs) >= 20:
                raise StudioRequestError(
                    409, "Session limit is 20 jobs; restart to begin a new session"
                )
            identifier = str(uuid4())
            directory = self.root / identifier
            directory.mkdir(exist_ok=False)
            self.active = identifier
            self.jobs[identifier] = {
                "id": identifier,
                "status": "uploading",
                "backend": backend,
                "mode": mode,
                "completed_chunks": 0,
                "total_chunks": 0,
                "files": {},
            }
        try:
            with (directory / "input.wav").open("xb") as output:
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
            with self.lock:
                self.jobs[identifier].update(status="failed", error="Upload failed")
                self.active = None
            raise

    def run(self, identifier: str) -> None:
        job = self.get(identifier)
        directory = self.root / identifier
        try:
            self.update(identifier, status="running")
            config = self.config
            if job["backend"] == "mock":
                config = config.model_copy(
                    update={"inference": config.inference.model_copy(update={"beam_size": None})}
                )
            long_result = None
            if job["mode"] == "long":
                long_result = transcribe_long(
                    directory / "input.wav",
                    job["backend"],
                    self.registry,
                    config,
                    progress=lambda done, total: self.update(
                        identifier, completed_chunks=done, total_chunks=total
                    ),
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
                result = TranscriptionPipeline(self.registry, config).transcribe(
                    directory / "input.wav", job["backend"]
                )
                self.update(identifier, completed_chunks=1, total_chunks=1)
            formats = ("txt", "json")
            if result.capabilities.segment_timestamps and (result.segments or not result.raw_text):
                formats += ("srt",)
            paths = write_exports(result, directory / "exports", formats)
            files = {path.suffix[1:]: path.name for path in paths}
            if long_result:
                sidecar = directory / "exports" / f"{result.job_id}.chunks.json"
                with sidecar.open("x", encoding="utf-8") as stream:
                    stream.write(long_result.model_dump_json(indent=2))
                files["chunks"] = sidecar.name
            self.update(
                identifier, status="done", result=result.model_dump(mode="json"), files=files
            )
        except Exception as exc:
            logging.getLogger(__name__).exception("studio_job_failed")
            self.update(identifier, status="failed", error=str(exc))
        finally:
            with self.lock:
                self.active = None

    def close(self) -> None:
        self.pool.shutdown(wait=True)
        for entry in self.registry.list():
            if entry["loaded"]:
                self.registry.unload(str(entry["id"]))


class StudioServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, state: StudioState, port: int = 8765):
        self.state = state
        super().__init__(("127.0.0.1", port), StudioHandler)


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
            elif path in ("/recorder.js", "/capture-worklet.js"):
                asset = Path(__file__).with_name(path[1:])
                self.respond(200, asset.read_bytes(), "text/javascript; charset=utf-8")
            elif path == "/api/info":
                with state.lock:
                    recent = [
                        {k: j[k] for k in ("id", "status", "backend")} for j in state.jobs.values()
                    ]
                self.json(
                    200,
                    {
                        "models": state.registry.list(),
                        "max_bytes": state.config.audio.max_bytes,
                        "max_seconds": state.config.audio.max_duration_seconds,
                        "chunk_seconds": state.config.long_audio.chunk_seconds,
                        "jobs": recent,
                    },
                )
            elif path.startswith("/api/jobs/"):
                parts = path.split("/")
                job = state.get(parts[3])
                if len(parts) == 4:
                    self.json(200, job)
                elif len(parts) == 6 and parts[4] == "files":
                    if job["status"] != "done" or parts[5] not in job["files"]:
                        raise StudioRequestError(404, "Completed export not available")
                    file = state.root / job["id"] / "exports" / job["files"][parts[5]]
                    self.respond(200, file.read_bytes(), "application/octet-stream")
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


def serve(config: AppConfig, root: Path, port: int = 8765) -> None:
    if not 0 <= port <= 65535:
        raise ValueError("Port must be in [0,65535]")
    state = StudioState(root, config)
    try:
        server = StudioServer(state, port)
        try:
            print(f"PersianASR Studio: http://127.0.0.1:{server.server_port}", flush=True)
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
    finally:
        state.close()
