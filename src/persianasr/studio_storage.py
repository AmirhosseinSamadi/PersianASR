"""Bounded local Studio snapshots, drafts and exclusive single-process ownership."""

import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from time import sleep
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from persianasr.evaluation.inputs import strict_json
from persianasr.schemas import Contract, TranscriptionResult

TERMINAL = frozenset({"done", "failed", "cancelled", "interrupted"})


def linked(path: Path) -> bool:
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class StudioRequestError(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message
        super().__init__(message)


class StudioLimits(Contract):
    max_jobs: int = Field(default=100, ge=1, le=1000)
    max_storage_bytes: int = Field(default=2 * 1024**3, gt=0)
    max_record_bytes: int = Field(default=8 * 1024**2, gt=0)
    max_export_bytes: int = Field(default=32 * 1024**2, gt=0)
    max_draft_characters: int = Field(default=200000, gt=0, le=1000000)


class StoredJob(Contract):
    schema_version: Literal["studio-job-1.0"] = "studio-job-1.0"
    id: str
    status: Literal[
        "uploading", "queued", "running", "cancelling", "done", "failed", "cancelled", "interrupted"
    ]
    backend: str = Field(min_length=1)
    mode: Literal["short", "long"]
    completed_chunks: int = Field(default=0, ge=0)
    total_chunks: int = Field(default=0, ge=0)
    files: dict[str, str] = Field(default_factory=dict)
    result: TranscriptionResult | None = None
    error: str | None = None
    persistence_warning: str | None = None
    created_at: str = "unknown"
    updated_at: str = "unknown"
    retry_of: str | None = None

    @model_validator(mode="after")
    def coherent(self):
        if str(UUID(self.id)) != self.id:
            raise ValueError("Job ID must be a canonical UUID")
        if self.retry_of is not None and str(UUID(self.retry_of)) != self.retry_of:
            raise ValueError("Invalid retry identity")
        if self.completed_chunks > self.total_chunks and self.total_chunks:
            raise ValueError("Invalid chunk progress")
        if self.status == "done" and self.result is None:
            raise ValueError("Completed job requires a validated result")
        if self.status != "done" and (self.result is not None or self.files):
            raise ValueError("Unfinished job cannot expose success artifacts")
        for kind, name in self.files.items():
            suffix = "chunks.json" if kind == "chunks" else kind
            if kind not in {"txt", "json", "srt", "chunks"} or name != (
                str(self.result.job_id) + "." + suffix
            ):
                raise ValueError("Invalid export filename")
        return self


class DraftWrite(Contract):
    text: str = Field(max_length=1000000)
    revision: int = Field(ge=0)
    title: str | None = Field(default=None, max_length=200)
    segment_texts: dict[str, str] | None = None


class SavedDraft(DraftWrite):
    schema_version: Literal["studio-draft-1.0"] = "studio-draft-1.0"
    updated_at: str


class StudioStore:
    def __init__(self, root: Path, limits: StudioLimits):
        self.root, self.limits = root.resolve(), limits
        self.root.mkdir(parents=True, exist_ok=True)
        self.warnings: list[str] = []
        lock_path = self.root / ".studio.lock"
        if linked(lock_path):
            raise ValueError("Studio ownership file cannot be a symlink")
        self.owner = lock_path.open("a+b")
        try:
            self.owner.seek(0, 2)
            if self.owner.tell() == 0:
                self.owner.write(b"0")
                self.owner.flush()
            self.owner.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(self.owner.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.owner.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self.owner.close()
            raise ValueError("Another Studio process owns this output directory") from exc

    def close(self):
        if self.owner.closed:
            return
        if os.name == "nt":
            import msvcrt

            self.owner.seek(0)
            msvcrt.locking(self.owner.fileno(), msvcrt.LK_UNLCK, 1)
        self.owner.close()

    def path(self, identifier: str, *parts: str) -> Path:
        try:
            if str(UUID(identifier)) != identifier:
                raise ValueError
        except ValueError as exc:
            raise StudioRequestError(404, "Job not found") from exc
        path = self.root / identifier
        for piece in (identifier, *parts):
            candidate = self.root / piece if piece == identifier else path / piece
            if linked(candidate):
                raise StudioRequestError(409, "Symlinked Studio artifacts are not allowed")
            path = candidate
        if not path.resolve().is_relative_to(self.root):
            raise StudioRequestError(409, "Artifact escapes the Studio directory")
        return path

    def read(self, path: Path, limit: int | None = None) -> bytes:
        with path.open("rb") as stream:
            content = stream.read((limit or self.limits.max_record_bytes) + 1)
        if len(content) > (limit or self.limits.max_record_bytes):
            raise ValueError("Stored artifact exceeds its byte limit")
        return content

    def usage(self) -> int:
        total, count = 0, 0
        for directory, dirs, names in os.walk(self.root, followlinks=False):
            dirs[:] = [d for d in dirs if not linked(Path(directory) / d)]
            for name in names:
                path = Path(directory) / name
                count += 1
                if count > 25000:
                    raise StudioRequestError(
                        507, "Storage contains too many files; review it locally"
                    )
                if not linked(path):
                    total += path.stat().st_size
        return total

    def ensure_capacity(self, extra: int):
        if self.usage() + extra > self.limits.max_storage_bytes:
            raise StudioRequestError(507, "Studio storage limit reached; delete old completed jobs")

    def write(self, path: Path, value):
        content = (json.dumps(value, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
        self.write_bytes(path, content)

    def write_bytes(self, path: Path, content: bytes):
        if len(content) > self.limits.max_record_bytes:
            raise StudioRequestError(413, "Studio metadata exceeds its byte limit")
        self.ensure_capacity(len(content))
        temporary = path.with_suffix(".tmp")
        if linked(path) or linked(temporary):
            raise StudioRequestError(409, "Symlinked metadata is not allowed")
        with temporary.open("wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        for attempt in range(5):
            # Windows readers/scanners can briefly deny atomic replacement. Retain
            # the old record on permanent failure; never bypass path/quota checks.
            if linked(path) or linked(temporary):
                raise StudioRequestError(409, "Symlinked metadata is not allowed")
            try:
                temporary.replace(path)
                break
            except PermissionError as exc:
                if getattr(exc, "winerror", None) not in (5, 32, 33) or attempt == 4:
                    raise
                sleep(0.01 * 2**attempt)

    def recover(self) -> dict[str, dict]:
        jobs = {}
        directories = []
        for index, path in enumerate(self.root.iterdir()):
            if index >= 5000:
                self.warnings.append("History scan limit reached; review the output folder locally")
                break
            if path.is_dir() and not linked(path):
                directories.append(path)
        for directory in sorted(directories, key=lambda p: p.stat().st_mtime, reverse=True):
            try:
                status = self.path(directory.name, "status.json")
                if not status.exists():
                    continue
                value = strict_json(self.read(status).decode("utf-8"))
                job = StoredJob.model_validate_json(json.dumps(value)).model_dump(mode="json")
                if job["id"] != directory.name:
                    raise ValueError("Stored job directory identity mismatch")
                if len(jobs) >= self.limits.max_jobs:
                    self.warnings.append("History limit reached; older files remain on disk")
                    break
                if job["status"] not in TERMINAL:
                    job.update(
                        status="interrupted",
                        error="Server stopped before completion",
                        updated_at=utc_now(),
                    )
                    try:
                        self.write(status, job)
                    except (OSError, StudioRequestError):
                        job["persistence_warning"] = "Recovery status could not be saved"
                        self.warnings.append("Recovered state is not durable; check disk space")
                jobs[job["id"]] = job
            except (OSError, ValueError, TypeError, StudioRequestError):
                self.warnings.append("An unreadable history record was preserved and not loaded")
        return dict(reversed(list(jobs.items())))

    def draft(self, identifier: str) -> dict:
        path = self.path(identifier, "draft.json")
        if not path.exists():
            return {"text": None, "revision": 0, "updated_at": None}
        try:
            return SavedDraft.model_validate_json(self.read(path)).model_dump(mode="json")
        except (ValueError, OSError) as exc:
            raise StudioRequestError(
                409, "Saved draft is unreadable; original file preserved"
            ) from exc

    def delete(self, identifier: str):
        directory = self.path(identifier)
        # Verify every recursive target before deletion; never follow user-created links.
        if directory.parent != self.root or not directory.is_dir():
            raise StudioRequestError(409, "Invalid job directory")
        for base, dirs, files in os.walk(directory, followlinks=False):
            for name in (*dirs, *files):
                path = Path(base) / name
                if linked(path) or not path.resolve().is_relative_to(directory):
                    raise StudioRequestError(409, "Linked job content cannot be deleted by Studio")
        shutil.rmtree(directory)
