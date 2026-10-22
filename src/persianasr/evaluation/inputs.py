"""Strict local reference/prediction inputs. Loading never runs inference or fetches audio."""

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Literal

from pydantic import Field, field_validator, model_validator

from persianasr.audio import decode, pcm_sha256
from persianasr.errors import PersianASRError
from persianasr.schemas import Contract, ModelInfo


class EvaluationError(PersianASRError):
    pass


class EvaluationLimits(Contract):
    max_input_bytes: int = Field(default=50 * 1024 * 1024, gt=0)
    max_samples: int = Field(default=10000, gt=0)
    max_text_characters: int = Field(default=20000, gt=0)
    max_edit_cells: int = Field(default=2_000_000, gt=0)
    max_total_edit_cells: int = Field(default=100_000_000, gt=0)
    max_word_errors: int = Field(default=100000, gt=0)


class AudioReference(Contract):
    source: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    duration_seconds: float = Field(gt=0)

    @field_validator("source")
    @classmethod
    def relative_source(cls, value: str) -> str:
        windows, posix = PureWindowsPath(value), PurePosixPath(value.replace("\\", "/"))
        if windows.drive or windows.root or posix.is_absolute() or ".." in posix.parts:
            raise ValueError("Audio source must stay relative to the manifest directory")
        return value.replace("\\", "/")


class ReferenceSample(Contract):
    sample_id: str = Field(min_length=1, max_length=128)
    reference: str
    dataset: str = Field(min_length=1)
    dataset_version: str = Field(min_length=1)
    split: str = Field(min_length=1)
    domain: str | None = None
    audio: AudioReference | None = None

    @field_validator("sample_id")
    @classmethod
    def single_line_identifier(cls, value: str) -> str:
        if any(ord(character) < 32 for character in value):
            raise ValueError("Sample identifiers cannot contain control characters")
        return value


class Prediction(Contract):
    sample_id: str = Field(min_length=1, max_length=128)
    raw_text: str
    inference_seconds: float | None = Field(default=None, ge=0)
    end_to_end_seconds: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def ordered_timing(self) -> "Prediction":
        if self.inference_seconds is not None and self.end_to_end_seconds is not None:
            if self.inference_seconds > self.end_to_end_seconds:
                raise ValueError("Inference duration exceeds supplied end-to-end duration")
        return self


class InferenceHardware(Contract):
    os: str = Field(min_length=1)
    cpu: str = Field(min_length=1)
    device: str = Field(min_length=1)
    precision: str = Field(min_length=1)
    gpu: str | None = None
    ram_bytes: int | None = Field(default=None, gt=0)


class PredictionBatch(Contract):
    schema_version: Literal["1.0"] = "1.0"
    source_kind: Literal["external-unverified", "synthetic"]
    model: ModelInfo
    recorded_at: datetime | None = None
    hardware: InferenceHardware | None = None
    configuration: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    predictions: tuple[Prediction, ...]

    @model_validator(mode="after")
    def provenance(self) -> "PredictionBatch":
        if self.recorded_at is not None and self.recorded_at.utcoffset() is None:
            raise ValueError("recorded_at must include its timezone")
        ids = [prediction.sample_id for prediction in self.predictions]
        if not ids or len(set(ids)) != len(ids):
            raise ValueError("Predictions must be nonempty and sample IDs unique")
        simulated = (
            self.model.simulated or self.model.id == "mock" or self.model.runtime == "simulation"
        )
        if self.source_kind == "external-unverified" and simulated:
            raise ValueError("Simulated predictions cannot be labeled external model evidence")
        if self.source_kind == "synthetic" and not self.model.simulated:
            raise ValueError("Synthetic input must explicitly mark model.simulated=true")
        timed = any(
            p.inference_seconds is not None or p.end_to_end_seconds is not None
            for p in self.predictions
        )
        if timed and self.source_kind == "synthetic":
            raise ValueError("Synthetic input cannot supply model performance timings")
        if timed and (self.hardware is None or self.model.runtime_version is None):
            raise ValueError("Supplied timings require inference hardware and runtime version")
        return self


@dataclass(frozen=True)
class LoadedInputs:
    references: tuple[ReferenceSample, ...]
    batch: PredictionBatch
    manifest_sha256: str
    predictions_sha256: str
    audio_verified: bool


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError(f"Nonfinite JSON value: {value}")


def strict_json(text: str):
    try:
        return json.loads(text, object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    except RecursionError as exc:
        raise ValueError("Evaluation JSON nesting is too deep") from exc


def read_bounded(path: Path, limit: int) -> bytes:
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise EvaluationError("Evaluation input exceeds the configured byte limit")
    return data


def read_reference_manifest(
    manifest: Path,
    limits: EvaluationLimits | None = None,
    *,
    allow_duplicates: bool = False,
) -> tuple[tuple[ReferenceSample, ...], str]:
    """Read bounded strict JSONL; auditing may retain duplicates to report them explicitly."""
    limits = limits or EvaluationLimits()
    manifest_bytes = read_bounded(manifest, limits.max_input_bytes)
    samples = []
    ids, audio_hashes = set(), set()
    for number, line in enumerate(manifest_bytes.decode("utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        if len(samples) >= limits.max_samples:
            raise EvaluationError("Manifest exceeds the configured sample limit")
        try:
            parsed = strict_json(line)
            sample = ReferenceSample.model_validate_json(json.dumps(parsed, allow_nan=False))
        except ValueError as exc:
            raise EvaluationError(f"Invalid manifest record at line {number}: {exc}") from exc
        if not allow_duplicates and sample.sample_id in ids:
            raise EvaluationError(f"Duplicate reference sample ID: {sample.sample_id}")
        if len(sample.reference) > limits.max_text_characters:
            raise EvaluationError("Reference exceeds the configured text-length limit")
        if sample.audio is not None:
            if not allow_duplicates and sample.audio.sha256 in audio_hashes:
                raise EvaluationError("Duplicate audio hash in evaluation manifest")
            audio_hashes.add(sample.audio.sha256)
        ids.add(sample.sample_id)
        samples.append(sample)
    if not samples:
        raise EvaluationError("Reference manifest has no samples")
    return tuple(samples), hashlib.sha256(manifest_bytes).hexdigest()


def load_inputs(
    manifest: Path,
    predictions: Path,
    *,
    allow_synthetic: bool = False,
    verify_audio: bool = False,
    limits: EvaluationLimits | None = None,
) -> LoadedInputs:
    limits = limits or EvaluationLimits()
    samples, manifest_checksum = read_reference_manifest(manifest, limits)
    ids = {sample.sample_id for sample in samples}
    prediction_bytes = read_bounded(predictions, limits.max_input_bytes)
    parsed_batch = strict_json(prediction_bytes.decode("utf-8-sig"))
    batch = PredictionBatch.model_validate_json(json.dumps(parsed_batch, allow_nan=False))
    if len(batch.predictions) > limits.max_samples:
        raise EvaluationError("Predictions exceed the configured sample limit")
    if batch.source_kind == "synthetic" and not allow_synthetic:
        raise EvaluationError("Synthetic examples require --allow-synthetic; not a model benchmark")
    for prediction in batch.predictions:
        if len(prediction.raw_text) > limits.max_text_characters:
            raise EvaluationError("Prediction exceeds the configured text-length limit")
    if ids != {prediction.sample_id for prediction in batch.predictions}:
        raise EvaluationError("Reference and prediction sample IDs must match exactly")
    by_id = {sample.sample_id: sample for sample in samples}
    for prediction in batch.predictions:
        if prediction.inference_seconds is not None or prediction.end_to_end_seconds is not None:
            if by_id[prediction.sample_id].audio is None:
                raise EvaluationError(
                    "Supplied timings require corresponding audio duration metadata"
                )
    if verify_audio:
        root = manifest.resolve().parent
        pcm_hashes = set()
        for sample in samples:
            if sample.audio is None:
                raise EvaluationError("Audio verification requires audio metadata for every sample")
            path = (root / sample.audio.source).resolve()
            if not path.is_relative_to(root):
                raise EvaluationError("Resolved audio path escapes the manifest directory")
            audio = decode(path)
            if (
                hashlib.sha256(read_bounded(path, 100 * 1024 * 1024)).hexdigest()
                != sample.audio.sha256
            ):
                raise EvaluationError(f"Audio checksum mismatch for {sample.sample_id}")
            tolerance = 1 / audio.metadata.sample_rate
            if abs(audio.metadata.duration_seconds - sample.audio.duration_seconds) > tolerance:
                raise EvaluationError(f"Audio duration mismatch for {sample.sample_id}")
            fingerprint = pcm_sha256(audio)
            if fingerprint in pcm_hashes:
                raise EvaluationError("Duplicate PCM audio detected during audio verification")
            pcm_hashes.add(fingerprint)
    return LoadedInputs(
        tuple(samples),
        batch,
        manifest_checksum,
        hashlib.sha256(prediction_bytes).hexdigest(),
        verify_audio,
    )
