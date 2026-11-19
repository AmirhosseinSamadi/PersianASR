"""Versioned experiment contracts, portable identities and read-only artifact inspection."""

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from persianasr.config import AppConfig, AudioLimits, InferenceConfig
from persianasr.evaluation import ErrorCounts, rtf
from persianasr.evaluation.inputs import (
    EvaluationError,
    EvaluationLimits,
    read_bounded,
    strict_json,
)
from persianasr.schemas import Contract, ModelInfo, TranscriptionResult
from persianasr.text import EVALUATION, NormalizationPolicy


def fingerprint(value) -> str:
    encoded = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class ExperimentConfig(Contract):
    schema_version: Literal["benchmark-config-1.0"] = "benchmark-config-1.0"
    backend: str = Field(min_length=1)
    expected_model_revision: str | None = None
    expected_manifest_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    allow_simulated: bool = False
    seed: int = Field(default=0, ge=0, le=2**32 - 1)
    torch_threads: int = Field(default=4, ge=1, le=256)
    torch_interop_threads: int = Field(default=1, ge=1, le=256)
    deterministic_algorithms: bool = False
    pipeline: AppConfig = AppConfig(
        audio=AudioLimits(max_duration_seconds=30.0), inference=InferenceConfig(beam_size=1)
    )
    normalization: NormalizationPolicy = EVALUATION
    evaluation_limits: EvaluationLimits = EvaluationLimits()
    max_total_audio_bytes: int = Field(default=512 * 1024 * 1024, gt=0)

    @model_validator(mode="after")
    def artifact_budget(self):
        if self.evaluation_limits.max_input_bytes > 50 * 1024 * 1024:
            raise ValueError("Benchmark artifact inputs are capped at 50 MiB")
        return self

    def portable(self) -> dict:
        value = self.model_dump(mode="json")
        # Physical model location is not model identity and may contain a private user path.
        value["pipeline"]["whisper"]["model_directory"] = "<local-assets-identified-by-digests>"
        value["pipeline"]["faster_whisper"]["model_directory"] = (
            "<local-assets-identified-by-digests>"
        )
        return value


class SampleRecord(Contract):
    schema_version: Literal["benchmark-sample-1.0"] = "benchmark-sample-1.0"
    sample_id: str
    status: Literal["success", "failed"]
    raw_text: str | None = None
    display_text: str | None = None
    evaluation_text: str | None = None
    audio_seconds: float = Field(gt=0)
    attempt_wall_seconds: float = Field(ge=0)
    inference_seconds: float | None = Field(default=None, ge=0)
    pipeline_seconds: float | None = Field(default=None, ge=0)
    result_file: str | None = None
    error_category: str | None = None
    error_details: str | None = None
    stage: Literal["audio-validation", "inference", "result-validation", "complete"]

    @model_validator(mode="after")
    def status_fields(self):
        if self.status == "success":
            if (
                self.raw_text is None
                or self.display_text is None
                or self.evaluation_text is None
                or self.result_file is None
            ):
                raise ValueError(
                    "Successful records require actual text and transcription artifact"
                )
            if self.error_category is not None or self.stage != "complete":
                raise ValueError("Successful records cannot declare a failure")
        elif (
            self.raw_text is not None or self.result_file is not None or self.error_category is None
        ):
            raise ValueError("Failed records require an error and cannot claim a prediction")
        if self.inference_seconds is not None and self.pipeline_seconds is not None:
            if self.inference_seconds > self.pipeline_seconds:
                raise ValueError("Inference timing exceeds pipeline timing")
        return self


class SavedCounts(Contract):
    substitutions: int = Field(ge=0)
    deletions: int = Field(ge=0)
    insertions: int = Field(ge=0)
    reference_units: int = Field(ge=0)
    errors: int = Field(ge=0)
    rate: float | None = Field(ge=0)

    @model_validator(mode="after")
    def consistent_counts(self):
        counts = ErrorCounts(
            self.substitutions, self.deletions, self.insertions, self.reference_units
        )
        if self.model_dump() != counts.as_dict():
            raise ValueError("Saved rates/counts disagree with the existing metric contract")
        return self


class SavedView(Contract):
    wer: SavedCounts
    cer: SavedCounts


class SavedScores(Contract):
    raw: SavedView
    normalized: SavedView


class Coverage(Contract):
    total_samples: int = Field(gt=0)
    successful_samples: int = Field(ge=0)
    failed_samples: int = Field(ge=0)
    skipped_samples: Literal[0]
    not_attempted_samples: Literal[0]
    failure_rate: float = Field(ge=0, le=1)
    sample_coverage: float = Field(ge=0, le=1)
    evaluated_audio_seconds: float = Field(gt=0)
    successful_audio_seconds: float = Field(ge=0)
    audio_coverage: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def counts_and_rates(self):
        if self.successful_samples + self.failed_samples != self.total_samples:
            raise ValueError("Coverage must disclose all sample outcomes")
        if self.failure_rate != self.failed_samples / self.total_samples:
            raise ValueError("Failure rate is inconsistent")
        if self.sample_coverage != self.successful_samples / self.total_samples:
            raise ValueError("Sample coverage is inconsistent")
        if self.audio_coverage != self.successful_audio_seconds / self.evaluated_audio_seconds:
            raise ValueError("Audio coverage is inconsistent")
        return self


class RunTiming(Contract):
    source: Literal["measured-by-benchmark-pipeline", "not-model-performance"]
    model_load_seconds: float | None = Field(ge=0)
    load_scope: str
    successful_audio_seconds: float = Field(ge=0)
    failed_attempt_wall_seconds: float = Field(ge=0)
    experiment_loop_and_scoring_seconds: float = Field(ge=0)
    pipeline_scope: str
    inference_scope: str
    inference_seconds: float | None = Field(ge=0)
    pipeline_seconds: float | None = Field(ge=0)
    inference_rtf: float | None = Field(ge=0)
    pipeline_rtf: float | None = Field(ge=0)

    @model_validator(mode="after")
    def measured_timings(self):
        fields = (
            self.inference_seconds,
            self.pipeline_seconds,
            self.inference_rtf,
            self.pipeline_rtf,
        )
        if self.source == "not-model-performance" and self.model_load_seconds is not None:
            raise ValueError("Simulation cannot claim a model load measurement")
        if self.source == "not-model-performance" or not self.successful_audio_seconds:
            if any(v is not None for v in fields):
                raise ValueError("No model RTF is valid for simulation or zero successful duration")
        else:
            if any(v is None for v in fields):
                raise ValueError("Real successful samples require both timing scopes")
            if self.pipeline_seconds < self.inference_seconds:
                raise ValueError("Pipeline time is smaller than its generation time")
            if self.inference_rtf != rtf(self.inference_seconds, self.successful_audio_seconds):
                raise ValueError("Inference RTF disagrees with the existing metric definition")
            if self.pipeline_rtf != rtf(self.pipeline_seconds, self.successful_audio_seconds):
                raise ValueError("Pipeline RTF disagrees with the existing metric definition")
        return self


class BenchmarkSummary(Contract):
    schema_version: Literal["benchmark-summary-1.0"] = "benchmark-summary-1.0"
    experiment_id: str
    status: Literal["complete", "partial", "failed"]
    source_kind: Literal["real-asr", "synthetic"]
    headline_eligible: bool
    model: ModelInfo
    dataset_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    configuration_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    scoring_implementation_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    missing_prediction_policy: Literal["failed-as-empty"]
    normalization_policy: NormalizationPolicy
    metric_definitions: dict[str, str]
    scores: SavedScores
    coverage: Coverage
    timing: RunTiming
    inference_identity: str
    timing_identity: str
    limitations: tuple[str, ...]

    @model_validator(mode="after")
    def evidence_and_status(self):
        simulated = (
            self.model.simulated or self.model.id == "mock" or self.model.runtime == "simulation"
        )
        if (self.source_kind == "synthetic") != simulated:
            raise ValueError("Experiment evidence kind disagrees with model simulation metadata")
        expected_timing = "not-model-performance" if simulated else "measured-by-benchmark-pipeline"
        if self.timing.source != expected_timing or (
            self.timing.successful_audio_seconds != self.coverage.successful_audio_seconds
        ):
            raise ValueError("Timing evidence or duration disagrees with coverage")
        expected = (
            "complete"
            if self.coverage.failed_samples == 0
            else "partial"
            if self.coverage.successful_samples
            else "failed"
        )
        if self.status != expected or self.headline_eligible != (
            not simulated and self.coverage.successful_samples > 0
        ):
            raise ValueError("Status/headline eligibility hides missing predictions or simulation")
        return self


def write_json(path: Path, value) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def read_json(path: Path, limit: int = 50 * 1024 * 1024):
    return strict_json(read_bounded(path, limit).decode("utf-8"))


def artifact_path(root: Path, relative: str) -> Path:
    from persianasr.evaluation.inputs import AudioReference

    safe = AudioReference.relative_source(relative)
    path = (root / safe).resolve()
    if not path.is_relative_to(root.resolve()):
        raise EvaluationError("Experiment artifact escapes its directory")
    return path


def _read_experiment(root: Path) -> dict:
    """Inspect incomplete runs honestly; verify completed artifacts against their local index."""
    state = read_json(root / "state.json")
    if state.get("schema_version") != "benchmark-state-1.0":
        raise EvaluationError("Unsupported experiment state schema")
    if state["status"] not in ("complete", "partial", "failed"):
        records, journal_error = [], None
        if (root / "predictions.jsonl").exists():
            for line in (
                read_bounded(root / "predictions.jsonl", 50 * 1024 * 1024)
                .decode("utf-8", errors="replace")
                .splitlines()
            ):
                try:
                    records.append(SampleRecord.model_validate_json(line))
                except ValueError:
                    journal_error = (
                        "Incomplete or invalid journal record; no final score is trusted"
                    )
                    break
        return {
            "schema_version": "benchmark-summary-1.0",
            "status": "incomplete",
            "recorded_state": state,
            "headline_eligible": False,
            "scores": None,
            "coverage": {
                "total_samples": state["total_samples"],
                "durable_records": len(records),
                "durable_successes": sum(r.status == "success" for r in records),
                "unfinished_or_not_attempted": state["total_samples"] - len(records),
            },
            "journal_error": journal_error,
        }
    index = read_json(root / "artifacts.json")
    required = {
        "metrics.json",
        "state.json",
        "resolved_config.json",
        "provenance.json",
        "manifest_snapshot.json",
        "predictions.json",
        "predictions.jsonl",
        "REPORT.md",
        "manifest.jsonl",
    }
    if index.get("schema_version") != "benchmark-artifacts-1.0" or not required <= set(
        index["files"]
    ):
        raise EvaluationError("Experiment artifact index is incomplete")
    for name, expected in index["files"].items():
        path = artifact_path(root, name)
        if hashlib.sha256(read_bounded(path, 50 * 1024 * 1024)).hexdigest() != expected:
            raise EvaluationError("Saved experiment artifact checksum mismatch: " + name)
    summary = BenchmarkSummary.model_validate_json(
        json.dumps(read_json(root / "metrics.json"), allow_nan=False)
    ).model_dump(mode="json")
    snapshot = read_json(root / "manifest_snapshot.json")
    if summary["dataset_fingerprint"] != fingerprint(snapshot):
        raise EvaluationError("Saved dataset identity is inconsistent")
    if summary["configuration_fingerprint"] != fingerprint(
        read_json(root / "resolved_config.json")
    ):
        raise EvaluationError("Saved configuration identity is inconsistent")
    if summary["policy_fingerprint"] != fingerprint(
        {
            "normalization": summary["normalization_policy"],
            "metric_version": "persianasr-edit-counts-v1",
            "missing": summary["missing_prediction_policy"],
            "implementation": summary["scoring_implementation_fingerprint"],
        }
    ):
        raise EvaluationError("Saved scoring policy identity is inconsistent")
    if summary["experiment_id"] != state["experiment_id"] or summary["status"] != state["status"]:
        raise EvaluationError("Experiment summary/state identity mismatch")
    records = [
        SampleRecord.model_validate_json(line)
        for line in read_bounded(root / "predictions.jsonl", 50 * 1024 * 1024)
        .decode("utf-8")
        .splitlines()
    ]
    if len(records) != summary["coverage"]["total_samples"] or len(
        {r.sample_id for r in records}
    ) != len(records):
        raise EvaluationError("Completed experiment is missing sample records")
    if [r.sample_id for r in records] != [s["sample_id"] for s in snapshot["samples"]]:
        raise EvaluationError("Prediction IDs or ordering differ from the manifest snapshot")
    if sum(r.status == "success" for r in records) != summary["coverage"]["successful_samples"]:
        raise EvaluationError("Coverage disagrees with the sample journal")
    for record in records:
        if record.result_file:
            if record.result_file not in index["files"]:
                raise EvaluationError("Transcription artifact is absent from the checksum index")
            result = TranscriptionResult.model_validate_json(
                read_bounded(artifact_path(root, record.result_file), 50 * 1024 * 1024)
            )
            if result.raw_text != record.raw_text or result.display_text != record.display_text:
                raise EvaluationError("Prediction differs from its transcription artifact")
            if result.model.model_dump(mode="json") != summary["model"]:
                raise EvaluationError("Prediction model differs from experiment provenance")
    return summary


def read_experiment(root: Path) -> dict:
    try:
        return _read_experiment(root)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise EvaluationError(
            "Invalid or incomplete experiment artifacts: " + type(exc).__name__
        ) from exc


def render_summary(summary: dict) -> str:
    if summary["status"] == "incomplete":
        return (
            "# Incomplete benchmark\n\nNo final scores. "
            "Inspect state.json and the durable sample journal.\n\n"
            + json.dumps(summary["coverage"], indent=2)
            + "\n"
        )
    c = summary["coverage"]
    lines = [
        "# PersianASR experiment\n\n",
        f"Kind: **{summary['source_kind']}**; status: **{summary['status']}**.\n\n",
        f"Samples: {c['total_samples']}; successful: {c['successful_samples']}; "
        f"failed: {c['failed_samples']}; skipped: 0.\n\n",
        f"Success coverage: {c['sample_coverage']:.4f}; failure rate: {c['failure_rate']:.4f}.\n\n",
        "Failed samples are scored as empty predictions, never removed from the denominator.\n",
        "No headline ASR claim is eligible for synthetic or entirely failed runs.\n\n",
        "| View | Metric | S | D | I | Reference units | Rate (fraction) |\n",
        "|---|---|---:|---:|---:|---:|---:|\n",
    ]
    for view in ("raw", "normalized"):
        for metric in ("wer", "cer"):
            v = summary["scores"][view][metric]
            lines.append(
                f"|{view}|{metric}|{v['substitutions']}|{v['deletions']}|{v['insertions']}|"
                f"{v['reference_units']}|{v['rate']}|\n"
            )
    lines += [
        "\nTiming (successful samples only):\n\n```json\n",
        json.dumps(summary["timing"], indent=2),
        "\n```\n\nModel load and failed-attempt wall time are separate. "
        "See metrics.json for timing scopes.\n",
        "Raw/display/evaluation text, failures and original transcription schemas are preserved.\n",
        "Small local experiments do not establish general Persian quality "
        "or training independence.\n",
    ]
    return "".join(lines)


def compare_experiments(paths: tuple[Path, ...]) -> dict:
    if not 2 <= len(paths) <= 16:
        raise EvaluationError("Comparison requires between two and sixteen experiments")
    summaries = [read_experiment(p) for p in paths]
    if any(s["status"] not in ("complete", "partial") for s in summaries):
        raise EvaluationError("Cannot compare incomplete or entirely failed experiments")
    first = summaries[0]
    keys = ("dataset_fingerprint", "policy_fingerprint", "source_kind", "missing_prediction_policy")
    if any(any(s[k] != first[k] for k in keys) for s in summaries[1:]):
        raise EvaluationError("Experiments have incompatible dataset, policy or evidence kind")
    return {
        "schema_version": "benchmark-comparison-1.0",
        "compatible": True,
        "automatic_superiority_claim": False,
        "timing_conditions_match": all(
            s["timing_identity"] == first["timing_identity"]
            and s["inference_identity"] == first["inference_identity"]
            for s in summaries
        ),
        "inference_settings_match": all(
            s["inference_identity"] == first["inference_identity"] for s in summaries
        ),
        "experiments": summaries,
    }
