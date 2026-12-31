"""Immutable, bounded, checksummed long-file checkpoints. No in-place resume."""

import hashlib
import json
import os
import platform
from importlib import metadata
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from persianasr.audio import pcm_sha256
from persianasr.evaluation.inputs import strict_json
from persianasr.pipeline.long_audio import ChunkRecord, _global_time, slice_audio, split_audio
from persianasr.schemas import AudioInfo, Contract, ModelInfo
from persianasr.studio_storage import StudioRequestError, linked
from persianasr.transcript import Region, Transcript

DIRECTORY = "checkpoints.v1"


def digest(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
    ).hexdigest()


class FrameRange(Contract):
    index: int = Field(ge=0)
    start_frame: int = Field(ge=0)
    end_frame: int = Field(gt=0)


class Identity(Contract):
    schema_version: Literal["studio-checkpoint-identity-1.0"] = "studio-checkpoint-identity-1.0"
    source_pcm_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    audio: AudioInfo
    model: ModelInfo
    model_assets_sha256: str | None
    configuration: dict
    execution_profile: dict | None
    required_device: str | None
    required_compute_type: str | None
    algorithms: dict[str, str]
    runtime: dict[str, str | None]
    plan: tuple[FrameRange, ...] = Field(min_length=1, max_length=10000)

    @model_validator(mode="after")
    def coverage(self):
        end = 0
        for index, interval in enumerate(self.plan):
            if interval.index != index or interval.start_frame != end or interval.end_frame <= end:
                raise ValueError("Checkpoint plan is not exact ordered source coverage")
            end = interval.end_frame
        if end != self.audio.frames:
            raise ValueError("Checkpoint plan does not cover the full source")
        return self


def identity(audio, backend_id, config, model, execution=None):
    if model.id != backend_id:
        raise ValueError("Checkpoint model identity differs from selected backend")
    root = Path(__file__).parent
    files = [
        "audio/__init__.py",
        "audio/waveform.py",
        "backends/__init__.py",
        "pipeline/__init__.py",
        "pipeline/long_audio.py",
        "transcript.py",
        "text/__init__.py",
        "schemas/__init__.py",
        "checkpoints.py",
        "config.py",
        "registry/__init__.py",
    ]
    if model.runtime == "faster-whisper/ctranslate2":
        files += ["backends/accelerated.py", "backends/accelerated_assets.py"]
        packages = ["pydantic", "numpy", "scipy", "faster-whisper", "ctranslate2"]
        settings = config.faster_whisper
        required = (
            settings.device
            if settings.device != "auto" and not settings.allow_cpu_fallback
            else None
        )
    elif model.runtime == "transformers":
        files += ["backends/whisper.py", "backends/whisper_assets.py"]
        packages = ["pydantic", "numpy", "scipy", "torch", "transformers"]
        required = config.inference.device
    else:
        files += ["backends/mock.py"]
        packages = ["pydantic"]
        required = config.inference.device
    assets = None
    if not model.simulated and model.runtime == "transformers":
        from persianasr.backends.whisper_assets import MANIFEST, verify_assets

        verify_assets(config.whisper.model_directory, hashes=True, trusted=True)
        assets = hashlib.sha256(
            (config.whisper.model_directory / MANIFEST).read_bytes()
        ).hexdigest()
        files.append("backends/whisper-trusted-assets.json")
    elif not model.simulated and model.runtime == "faster-whisper/ctranslate2":
        assets = hashlib.sha256(
            (config.faster_whisper.model_directory / "persianasr-bundle.json").read_bytes()
        ).hexdigest()
    versions = {
        "python": platform.python_version(),
        "machine": platform.machine(),
        "system": platform.system(),
    }
    for name in packages:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = None
    return Identity(
        source_pcm_sha256=pcm_sha256(audio),
        audio=audio.metadata,
        model=model,
        model_assets_sha256=assets,
        configuration=config.model_dump(mode="json"),
        execution_profile=execution.requested.model_dump(mode="json")
        if execution and execution.requested
        else None,
        required_device=required,
        required_compute_type=None
        if required is None
        else (
            execution.requested.compute_type
            if execution and execution.requested
            else config.faster_whisper.compute_type
            if model.runtime == "faster-whisper/ctranslate2"
            and config.faster_whisper.compute_type != "auto"
            else "float32"
            if model.runtime == "transformers"
            else None
        ),
        algorithms={f: hashlib.sha256((root / f).read_bytes()).hexdigest() for f in files},
        runtime=versions,
        plan=tuple(
            FrameRange(index=i, start_frame=a, end_frame=b)
            for i, (a, b) in enumerate(
                split_audio(audio, config.long_audio.chunk_seconds, config.long_audio.max_chunks)
            )
        ),
    )


class Manifest(Contract):
    schema_version: Literal["studio-checkpoint-manifest-1.0"] = "studio-checkpoint-manifest-1.0"
    job_id: UUID
    parent_job_id: UUID | None = None
    identity: Identity
    identity_sha256: str

    @model_validator(mode="after")
    def checksum(self):
        if digest(self.identity.model_dump(mode="json")) != self.identity_sha256:
            raise ValueError("Checkpoint identity checksum mismatch")
        return self


class Payload(Contract):
    identity_sha256: str
    origin_job_id: UUID
    chunk: ChunkRecord
    transcript: Transcript

    @model_validator(mode="after")
    def coherent(self):
        result = self.chunk.local_result
        if (
            self.transcript.result_id != result.job_id
            or self.transcript.raw_text != result.raw_text
            or self.transcript.model != result.model
            or self.transcript.frames != result.audio.frames
            or self.transcript.sample_rate != result.audio.sample_rate
            or self.transcript.duration_seconds != result.audio.duration_seconds
            or self.transcript.processing != result.processing
            or len(self.transcript.sources) != 1
            or self.transcript.sources[0].result_id != result.job_id
            or self.transcript.sources[0].processing != result.processing
        ):
            raise ValueError("Checkpoint transcript differs from its recognition result")
        return self


class Checkpoint(Contract):
    schema_version: Literal["studio-chunk-checkpoint-1.0"] = "studio-chunk-checkpoint-1.0"
    payload: Payload
    sha256: str

    @model_validator(mode="after")
    def checksum(self):
        if digest(self.payload.model_dump(mode="json")) != self.sha256:
            raise ValueError("Checkpoint checksum mismatch")
        return self


class RetrySource(Contract):
    schema_version: Literal["studio-checkpoint-source-1.0"] = "studio-checkpoint-source-1.0"
    job_id: UUID
    identity_sha256: str


def read(store, path, cls):
    return cls.model_validate_json(json.dumps(strict_json(store.read(path).decode("utf-8"))))


def manifest(store, job_id):
    path = store.path(job_id, DIRECTORY, "manifest.json")
    if not path.exists():
        return None
    value = read(store, path, Manifest)
    if str(value.job_id) != job_id:
        raise ValueError("Checkpoint manifest job identity mismatch")
    return value


def atomic(store, path, value):
    # The existing writer fsyncs the complete temporary file before atomic rename.
    # Checkpoints are immutable, and retry always uses a fresh job directory.
    if path.exists() or path.with_suffix(".tmp").exists():
        raise ValueError("Checkpoint destination or temporary file already exists; preserved")
    store.write(path, value.model_dump(mode="json"))
    if os.name != "nt":
        fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def validate_checkpoint(value, header, index, audio=None):
    p = value.payload
    expected = header.identity.plan[index]
    c = p.chunk
    if (
        p.identity_sha256 != header.identity_sha256
        or c.index != index
        or c.start_frame != expected.start_frame
        or c.end_frame != expected.end_frame
        or c.local_result.model != header.identity.model
        or c.local_result.audio.sample_rate != header.identity.audio.sample_rate
        or c.local_result.audio.channels != header.identity.audio.channels
        or c.local_result.audio.sample_width_bytes != header.identity.audio.sample_width_bytes
    ):
        raise ValueError("Checkpoint source, interval, format or model identity mismatch")
    required = header.identity.required_device
    if required is not None and c.local_result.processing.device != required:
        raise ValueError("Checkpoint actual device differs from required execution device")
    precision = header.identity.required_compute_type
    actual = c.local_result.processing.precision
    if precision is not None and actual != precision:
        from persianasr.backends.accelerated import matches_compute_type

        if (
            header.identity.model.runtime != "faster-whisper/ctranslate2"
            or not matches_compute_type(c.local_result.processing.device, precision, actual)
        ):
            raise ValueError("Checkpoint actual compute type differs from requested execution")
    if (
        audio is not None
        and pcm_sha256(slice_audio(audio, c.start_frame, c.end_frame)) != c.pcm_sha256
    ):
        raise ValueError("Checkpoint PCM fingerprint mismatch")
    return value


def scan(store, job_id, header, audio=None):
    directory = store.path(job_id, DIRECTORY)
    names = []
    for i, p in enumerate(directory.iterdir()):
        if i >= len(header.identity.plan) * 2 + 10:
            raise ValueError("Checkpoint directory scan limit exceeded")
        if linked(p) or not p.is_file():
            raise ValueError("Linked or unexpected checkpoint artifact")
        names.append(p.name)
    allowed = {"manifest.json"} | {f"chunk-{r.index:05d}.json" for r in header.identity.plan}
    unknown = [n for n in names if n not in allowed and not n.endswith(".tmp")]
    if unknown:
        raise ValueError("Unknown committed checkpoint artifacts; preserved")
    valid, invalid = {}, []
    for interval in header.identity.plan:
        path = store.path(job_id, DIRECTORY, f"chunk-{interval.index:05d}.json")
        if not path.exists():
            continue
        try:
            valid[interval.index] = validate_checkpoint(
                read(store, path, Checkpoint), header, interval.index, audio
            )
        except (ValueError, OSError, StudioRequestError) as exc:
            invalid.append({"index": interval.index, "reason": str(exc)})
    return valid, invalid, sorted(n for n in names if n.endswith(".tmp"))


class Journal:
    def __init__(self, store, job_id, expected, *, parent_job_id=None, activity=None):
        self.store, self.job_id, self.activity = store, job_id, activity
        directory = store.path(job_id, DIRECTORY)
        directory.mkdir(exist_ok=True)
        self.header = Manifest(
            job_id=UUID(job_id),
            parent_job_id=UUID(parent_job_id) if parent_job_id else None,
            identity=expected,
            identity_sha256=digest(expected.model_dump(mode="json")),
        )
        existing = manifest(store, job_id)
        if existing is None:
            atomic(store, store.path(job_id, DIRECTORY, "manifest.json"), self.header)
        elif existing != self.header:
            raise ValueError("Existing checkpoint manifest is incompatible; preserved")
        self.entries = {}

    def import_source(self, source_job_id, audio, check_cancelled=None):
        source = manifest(self.store, source_job_id)
        if source is None or source.identity != self.header.identity:
            raise ValueError("Retry checkpoint identity changed; no reuse permitted")
        if source.identity.required_device is None:
            raise ValueError(
                "Automatic/fallback execution cannot be resumed; use a new explicit job"
            )
        entries, invalid, _ = scan(self.store, source_job_id, source, audio)
        if invalid:
            raise ValueError("Corrupt committed checkpoint blocks reuse; original files preserved")
        for i, value in entries.items():
            if check_cancelled:
                check_cancelled()
            atomic(
                self.store, self.store.path(self.job_id, DIRECTORY, f"chunk-{i:05d}.json"), value
            )
            self.entries[i] = value

    def begin(self, index, phase):
        if self.activity:
            self.activity(index, phase)

    def get(self, index, audio):
        value = self.entries.get(index)
        if value is not None:
            validate_checkpoint(value, self.header, index, audio)
        return value

    def commit(self, chunk, transcript):
        self.begin(chunk.index, "committing")
        payload = Payload(
            identity_sha256=self.header.identity_sha256,
            origin_job_id=UUID(self.job_id),
            chunk=chunk,
            transcript=transcript,
        )
        value = Checkpoint(payload=payload, sha256=digest(payload.model_dump(mode="json")))
        validate_checkpoint(value, self.header, chunk.index)
        atomic(
            self.store,
            self.store.path(self.job_id, DIRECTORY, f"chunk-{chunk.index:05d}.json"),
            value,
        )
        self.entries[chunk.index] = value
        self.begin(chunk.index, "committed")
        return value


class PartialChunk(Contract):
    offset_scope: Literal["chunk-original-raw-text"] = "chunk-original-raw-text"
    source: FrameRange
    origin_job_id: UUID
    recognition: ChunkRecord
    transcript: Transcript
    global_regions: tuple[Region, ...]


class PartialResult(Contract):
    schema_version: Literal["studio-partial-result-1.0"] = "studio-partial-result-1.0"
    job_id: UUID
    complete: Literal[False] = False
    status: Literal[
        "uploading", "queued", "running", "cancelling", "failed", "cancelled", "interrupted"
    ]
    identity_sha256: str
    audio: AudioInfo
    source_verified: bool
    completed: tuple[FrameRange, ...]
    missing: tuple[FrameRange, ...]
    invalid: tuple[dict, ...]
    chunks: tuple[PartialChunk, ...]
    error: str | None

    @model_validator(mode="after")
    def coverage(self):
        ranges = sorted(self.completed + self.missing, key=lambda r: r.index)
        cursor = 0
        for i, r in enumerate(ranges):
            if r.index != i or r.start_frame != cursor or r.end_frame <= cursor:
                raise ValueError(
                    "Partial coverage must partition the whole source without duplicates"
                )
            cursor = r.end_frame
        if cursor != self.audio.frames or tuple(c.source for c in self.chunks) != self.completed:
            raise ValueError("Partial recognition differs from completed coverage")
        for c in self.chunks:
            if (
                c.recognition.index != c.source.index
                or c.recognition.start_frame != c.source.start_frame
                or c.recognition.end_frame != c.source.end_frame
            ):
                raise ValueError("Partial source interval differs from recognition")
            if len(c.global_regions) != len(c.transcript.regions):
                raise ValueError("Partial regions omit recognized text")
            for local, global_region in zip(c.transcript.regions, c.global_regions, strict=True):
                expected = local.model_copy(
                    update={
                        "source_chunk": c.source.index,
                        "start": None
                        if local.start is None
                        else _global_time(
                            local.start,
                            c.source.start_frame,
                            c.source.end_frame,
                            self.audio.sample_rate,
                        ),
                        "end": None
                        if local.end is None
                        else _global_time(
                            local.end,
                            c.source.start_frame,
                            c.source.end_frame,
                            self.audio.sample_rate,
                        ),
                    }
                )
                if global_region != expected:
                    raise ValueError(
                        "Partial global timestamps differ from validated local regions"
                    )
        return self


def partial_chunks(header, entries):
    result = []
    for i, value in sorted(entries.items()):
        c, t = value.payload.chunk, value.payload.transcript
        regions = tuple(
            r.model_copy(
                update={
                    "source_chunk": i,
                    "start": None
                    if r.start is None
                    else _global_time(
                        r.start, c.start_frame, c.end_frame, header.identity.audio.sample_rate
                    ),
                    "end": None
                    if r.end is None
                    else _global_time(
                        r.end, c.start_frame, c.end_frame, header.identity.audio.sample_rate
                    ),
                }
            )
            for r in t.regions
        )
        result.append(
            PartialChunk(
                source=header.identity.plan[i],
                origin_job_id=value.payload.origin_job_id,
                recognition=c,
                transcript=t,
                global_regions=regions,
            )
        )
    return tuple(result)
