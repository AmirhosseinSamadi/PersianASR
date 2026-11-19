"""Sequential measured inference through the existing pipeline, then existing offline scoring."""

import hashlib
import importlib.metadata
import json
import os
import random
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from persianasr import __version__
from persianasr.audio.inspection import file_sha256
from persianasr.backends import validate_capabilities
from persianasr.backends.whisper_assets import MODEL_ID, verify_assets
from persianasr.doctor import inspect_environment
from persianasr.errors import PersianASRError
from persianasr.evaluation import rtf
from persianasr.evaluation.datasets import DatasetLimits, _contained, load_benchmark_dataset
from persianasr.evaluation.experiment import (
    BenchmarkSummary,
    ExperimentConfig,
    SampleRecord,
    fingerprint,
    render_summary,
    write_json,
)
from persianasr.evaluation.inputs import (
    EvaluationError,
    LoadedInputs,
    Prediction,
    PredictionBatch,
    read_bounded,
)
from persianasr.evaluation.offline import build_report, write_report
from persianasr.pipeline import TranscriptionPipeline
from persianasr.registry import ModelRegistry, default_registry
from persianasr.text import normalize


def _environment() -> dict:
    inspected = inspect_environment()
    value = {key: inspected[key] for key in ("os", "python", "cpu", "logical_cpus", "ram_bytes")}
    value["dependencies"] = {}
    for name in (
        "pydantic",
        "numpy",
        "scipy",
        "torch",
        "transformers",
        "safetensors",
        "huggingface-hub",
        "faster-whisper",
        "ctranslate2",
        "onnxruntime",
    ):
        try:
            value["dependencies"][name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            value["dependencies"][name] = None
    return value


def _code_identity() -> dict:
    package = Path(__file__).resolve().parents[1]
    root = package.parent.parent if package.parent.name == "src" else package
    value = {"git_revision": None, "git_dirty": None}
    try:
        revision = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        status = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if revision.returncode == 0:
            value["git_revision"] = revision.stdout.strip()
        if status.returncode == 0:
            value["git_dirty"] = bool(status.stdout.strip())
    except (OSError, subprocess.TimeoutExpired):
        pass
    files = [p for p in package.rglob("*") if p.suffix in (".py", ".json", ".html", ".js")]
    files += [
        root / name
        for name in ("pyproject.toml", "requirements-dev.lock", "requirements-whisper-cpu.lock")
    ]
    hashes = {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(files)
        if p.is_file()
    }
    value.update(source_fingerprint=fingerprint(hashes), source_files=hashes)
    return value


def _seed(config: ExperimentConfig) -> dict:
    random.seed(config.seed)
    if config.backend != MODEL_ID:
        return {"python_seed": config.seed, "torch": "not-configured-for-this-backend"}
    import numpy as np
    import torch

    np.random.seed(config.seed)
    torch.manual_seed(config.seed)
    torch.set_num_threads(config.torch_threads)
    if torch.get_num_interop_threads() != config.torch_interop_threads:
        try:
            torch.set_num_interop_threads(config.torch_interop_threads)
        except RuntimeError as exc:
            raise EvaluationError(
                "Cannot set Torch inter-op threads; run in a fresh process"
            ) from exc
    torch.use_deterministic_algorithms(config.deterministic_algorithms)
    return {
        "python_seed": config.seed,
        "numpy_seed": config.seed,
        "torch_seed": config.seed,
        "torch_threads": torch.get_num_threads(),
        "torch_interop_threads": torch.get_num_interop_threads(),
        "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
    }


def _state(output: Path, value: dict) -> None:
    # Only this experiment's state changes. Raw result files and journal records are immutable.
    temporary = output / "state.tmp"
    with temporary.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, allow_nan=False)
        stream.flush()
    temporary.replace(output / "state.json")


def run_benchmark(
    manifest: Path,
    descriptor: Path,
    output: Path,
    config: ExperimentConfig,
    *,
    registry: ModelRegistry | None = None,
    progress=None,
) -> dict:
    invoked_at = datetime.now(timezone.utc)
    if output.drive.startswith("\\\\") or config.pipeline.whisper.model_directory.drive.startswith(
        "\\\\"
    ):
        raise EvaluationError("Benchmark output and model assets must be local")
    if output.exists() or output.is_symlink():
        raise EvaluationError("Experiment output already exists; choose a new directory")
    if config.backend == MODEL_ID and output.resolve().is_relative_to(
        config.pipeline.whisper.model_directory.resolve()
    ):
        raise EvaluationError("Experiment output cannot be inside the model bundle")
    registry = registry or default_registry(
        config.pipeline.max_concurrent_jobs, config.pipeline.whisper, config.pipeline.faster_whisper
    )
    available = {str(m["id"]) for m in registry.list() if m["installed"]}
    if config.backend not in available:
        raise EvaluationError("Selected backend is unavailable; no fallback or download attempted")
    limits = config.evaluation_limits
    samples, dataset, checksum, facts = load_benchmark_dataset(
        manifest,
        descriptor,
        DatasetLimits(
            max_input_bytes=limits.max_input_bytes,
            max_samples=limits.max_samples,
            max_text_characters=limits.max_text_characters,
            max_total_audio_bytes=config.max_total_audio_bytes,
            audio=config.pipeline.audio,
        ),
    )
    if config.expected_manifest_sha256 and checksum != config.expected_manifest_sha256:
        raise EvaluationError("Experiment's frozen manifest SHA256 does not match")
    resolved = config.portable()
    snapshot = {
        "schema_version": "benchmark-manifest-1.0",
        "descriptor": dataset.model_dump(mode="json"),
        "manifest_sha256": checksum,
        "ordering": "manifest-line-order-v1",
        "samples": [s.model_dump(mode="json") for s in samples],
        "verified_audio": facts,
    }
    environment, code = _environment(), _code_identity()
    scoring_implementation = fingerprint(
        {
            key.split("persianasr/")[-1]: value
            for key, value in code["source_files"].items()
            if any(
                key.endswith(suffix)
                for suffix in (
                    "evaluation/__init__.py",
                    "evaluation/offline.py",
                    "evaluation/alignment.py",
                    "text/__init__.py",
                )
            )
        }
    )
    random_settings = _seed(config)
    state = None
    already_loaded = next(m["loaded"] for m in registry.list() if m["id"] == config.backend)
    load_started = perf_counter()
    backend = registry.load(config.backend)
    load_seconds = perf_counter() - load_started
    sampler = None
    try:
        validate_capabilities(backend.capabilities(), config.pipeline.inference)
        model = backend.model_info()
        synthetic = model.simulated or model.id == "mock" or model.runtime == "simulation"
        if synthetic and not config.allow_simulated:
            raise EvaluationError("Simulated benchmarks require explicit allow_simulated=true")
        if not synthetic and dataset.data_kind != "recordings":
            raise EvaluationError("Real ASR evaluation requires declared recording data provenance")
        if config.expected_model_revision and config.expected_model_revision != model.revision:
            raise EvaluationError("Loaded model revision differs from the frozen experiment")
        asset_verification = None
        accelerator = None
        if config.backend.startswith("faster-whisper/"):
            from persianasr.accelerator_diagnostics import inspect_accelerator
            from persianasr.backends.accelerated import bundle_manifest

            asset_verification = bundle_manifest(config.pipeline.faster_whisper.model_directory)
            accelerator = inspect_accelerator()
        if config.backend == MODEL_ID:
            # Loading already checked bytes; retain the independent verification semantics.
            verified_assets = verify_assets(
                config.pipeline.whisper.model_directory, hashes=True, trusted=True
            )
            asset_verification = {
                **verified_assets["verification"],
                "files": verified_assets["files"],
                "bundle_fingerprint": fingerprint(verified_assets["files"]),
            }
        output.mkdir(parents=True, exist_ok=False)
        (output / "results").mkdir()
        identifier, timestamp = str(uuid4()), invoked_at
        state = {
            "schema_version": "benchmark-state-1.0",
            "experiment_id": identifier,
            "status": "running",
            "total_samples": len(samples),
            "durable_records": 0,
            "active_sample_id": None,
        }
        _state(output, state)
        write_json(output / "resolved_config.json", resolved)
        write_json(output / "manifest_snapshot.json", snapshot)
        manifest_bytes = read_bounded(manifest, limits.max_input_bytes)
        if hashlib.sha256(manifest_bytes).hexdigest() != checksum:
            raise EvaluationError("Manifest changed after dataset validation")
        with (output / "manifest.jsonl").open("xb") as stream:
            stream.write(manifest_bytes)
        provenance = {
            "schema_version": "benchmark-provenance-1.0",
            "experiment_id": identifier,
            "started_at_utc": timestamp.isoformat(),
            "application_version": __version__,
            "model": model.model_dump(mode="json"),
            "asset_verification": asset_verification,
            "accelerator": accelerator,
            "execution": {
                "device": getattr(backend, "device", config.pipeline.inference.device),
                "precision": getattr(backend, "precision", None),
                "beam_size": config.pipeline.inference.beam_size,
            },
            "environment": environment,
            "code": code,
            "random_settings": random_settings,
            "runner_settings": {
                "concurrency": 1,
                "warmup_samples": 0,
                "ordering": "manifest-line-order-v1",
                "repetitions": 1,
            },
            "model_already_loaded": already_loaded,
            "model_load_seconds": None if synthetic else load_seconds,
            "revision_note": "Unknown stays unknown; no checkpoint identity is inferred.",
            "nondeterminism": (
                "Seeds do not guarantee bitwise equivalence across kernels, versions, threads "
                "or hardware; caches and load state affect time."
            ),
        }
        write_json(output / "provenance.json", provenance)
        records, journal_size = [], 0
        if config.backend.startswith("faster-whisper/"):
            from persianasr.accelerator_diagnostics import GpuSampler

            sampler = GpuSampler()
            sampler.start()
        pipeline = TranscriptionPipeline(registry, config.pipeline)
        started = perf_counter()
        try:
            with (output / "predictions.jsonl").open(
                "x", encoding="utf-8", newline="\n"
            ) as journal:
                for index, (sample, fact) in enumerate(zip(samples, facts, strict=True)):
                    state["active_sample_id"] = sample.sample_id
                    _state(output, state)
                    stage, attempt = "audio-validation", perf_counter()
                    try:
                        path = _contained(manifest.resolve().parent, sample.audio.source)
                        if (
                            file_sha256(path, config.pipeline.audio.max_bytes)
                            != sample.audio.sha256
                        ):
                            raise EvaluationError("Audio changed since preflight")
                        stage = "inference"
                        result = pipeline.transcribe(path, config.backend)
                        stage = "result-validation"
                        evaluation_text = normalize(result.raw_text, config.normalization)
                        if (
                            result.model != model
                            or max(
                                len(result.raw_text), len(evaluation_text), len(result.display_text)
                            )
                            > limits.max_text_characters
                        ):
                            raise EvaluationError(
                                "Model identity changed or output text exceeds budget"
                            )
                        if (
                            file_sha256(path, config.pipeline.audio.max_bytes)
                            != sample.audio.sha256
                        ):
                            raise EvaluationError("Audio changed during inference")
                        relative = f"results/{index:06d}.json"
                        serialized = result.model_dump(mode="json")
                        if len(json.dumps(serialized, ensure_ascii=False).encode("utf-8")) > (
                            limits.max_input_bytes - 1024
                        ):
                            raise EvaluationError("Transcription artifact exceeds its byte budget")
                        write_json(output / relative, serialized)
                        record = SampleRecord(
                            sample_id=sample.sample_id,
                            status="success",
                            raw_text=result.raw_text,
                            display_text=result.display_text,
                            evaluation_text=evaluation_text,
                            audio_seconds=fact["duration_seconds"],
                            attempt_wall_seconds=perf_counter() - attempt,
                            inference_seconds=None
                            if synthetic
                            else result.processing.inference_seconds,
                            pipeline_seconds=None
                            if synthetic
                            else result.processing.duration_seconds,
                            result_file=relative,
                            stage="complete",
                        )
                    except (PersianASRError, OSError, ValueError) as exc:
                        record = SampleRecord(
                            sample_id=sample.sample_id,
                            status="failed",
                            audio_seconds=fact["duration_seconds"],
                            attempt_wall_seconds=perf_counter() - attempt,
                            stage=stage,
                            error_category=type(exc).__name__,
                            error_details="Sample failed at "
                            + stage
                            + "; no fallback, transcript or timing was substituted.",
                        )
                    line = record.model_dump_json() + "\n"
                    journal_size += len(line.encode("utf-8"))
                    if journal_size > limits.max_input_bytes:
                        raise EvaluationError("Experiment sample journal exceeds its byte budget")
                    journal.write(line)
                    journal.flush()
                    os.fsync(journal.fileno())
                    records.append(record)
                    state.update(durable_records=len(records), active_sample_id=None)
                    _state(output, state)
                    if progress:
                        progress(len(records), len(samples))
            if sampler:
                write_json(output / "accelerator_metrics.json", sampler.finish())
            predictions = tuple(
                Prediction(
                    sample_id=r.sample_id, raw_text=r.raw_text if r.status == "success" else ""
                )
                for r in records
            )
            batch = PredictionBatch(
                source_kind="synthetic" if synthetic else "external-unverified",
                model=model,
                recorded_at=timestamp,
                configuration={
                    "origin": "benchmark-runner",
                    "missing_predictions": "failed-as-empty",
                },
                predictions=predictions,
            )
            write_json(output / "predictions.json", batch.model_dump(mode="json"))
            scored = build_report(
                LoadedInputs(
                    samples,
                    batch,
                    checksum,
                    hashlib.sha256((output / "predictions.json").read_bytes()).hexdigest(),
                    True,
                ),
                policy=config.normalization,
                limits=limits,
            )
            write_report(scored, output / "scores")
            successful = [r for r in records if r.status == "success"]
            success_audio = sum(r.audio_seconds for r in successful)
            total_audio = sum(r.audio_seconds for r in records)
            timing = {
                "source": "measured-by-benchmark-pipeline"
                if not synthetic
                else "not-model-performance",
                "model_load_seconds": None if synthetic else load_seconds,
                "load_scope": (
                    "registry.load before samples; includes model checks/loading, "
                    "excluded from per-sample RTF"
                ),
                "successful_audio_seconds": success_audio,
                "failed_attempt_wall_seconds": sum(
                    r.attempt_wall_seconds for r in records if r.status == "failed"
                ),
                "experiment_loop_and_scoring_seconds": perf_counter() - started,
                "pipeline_scope": (
                    "existing pipeline wall time incl decode, adapter waveform processing/"
                    "generation/schema; excludes preloaded model, file-hash rechecks, "
                    "exports, scoring, teardown"
                ),
                "inference_scope": (
                    "backend-provided generation seconds, or adapter-call seconds when "
                    "backend omits timing; result.processing is authoritative"
                ),
                "inference_seconds": None,
                "pipeline_seconds": None,
                "inference_rtf": None,
                "pipeline_rtf": None,
            }
            if successful and not synthetic:
                timing["inference_seconds"] = sum(r.inference_seconds for r in successful)
                timing["pipeline_seconds"] = sum(r.pipeline_seconds for r in successful)
                timing["inference_rtf"] = rtf(timing["inference_seconds"], success_audio)
                timing["pipeline_rtf"] = rtf(timing["pipeline_seconds"], success_audio)
            status = (
                "complete"
                if len(successful) == len(records)
                else "partial"
                if successful
                else "failed"
            )
            summary = {
                "schema_version": "benchmark-summary-1.0",
                "experiment_id": identifier,
                "status": status,
                "source_kind": "synthetic" if synthetic else "real-asr",
                "headline_eligible": bool(successful) and not synthetic,
                "model": model.model_dump(mode="json"),
                "dataset_fingerprint": fingerprint(snapshot),
                "configuration_fingerprint": fingerprint(resolved),
                "policy_fingerprint": fingerprint(
                    {
                        "normalization": resolved["normalization"],
                        "metric_version": "persianasr-edit-counts-v1",
                        "missing": "failed-as-empty",
                        "implementation": scoring_implementation,
                    }
                ),
                "scoring_implementation_fingerprint": scoring_implementation,
                "missing_prediction_policy": "failed-as-empty",
                "normalization_policy": resolved["normalization"],
                "metric_definitions": scored["metric_definitions"],
                "scores": scored["aggregate"],
                "coverage": {
                    "total_samples": len(records),
                    "successful_samples": len(successful),
                    "failed_samples": len(records) - len(successful),
                    "skipped_samples": 0,
                    "not_attempted_samples": 0,
                    "failure_rate": (len(records) - len(successful)) / len(records),
                    "sample_coverage": len(successful) / len(records),
                    "evaluated_audio_seconds": total_audio,
                    "successful_audio_seconds": success_audio,
                    "audio_coverage": success_audio / total_audio,
                },
                "timing": timing,
                "inference_identity": fingerprint(
                    {"pipeline": resolved["pipeline"], "random": random_settings}
                ),
                "timing_identity": fingerprint(
                    {
                        "environment": environment,
                        "random": random_settings,
                        "loaded": already_loaded,
                        "source_fingerprint": code["source_fingerprint"],
                        "runner_settings": provenance["runner_settings"],
                        "successful_sample_ids": [r.sample_id for r in successful],
                    }
                ),
                "limitations": [
                    "Local experiment; no general Persian quality or training-independence claim.",
                    "Every failure is scored empty; all-failed scores are diagnostic only.",
                    "Offline scores label imported predictions external-unverified; "
                    "execution evidence is in the enclosing experiment.",
                ],
            }
            summary = BenchmarkSummary.model_validate_json(
                json.dumps(summary, allow_nan=False)
            ).model_dump(mode="json")
            write_json(output / "metrics.json", summary)
            with (output / "REPORT.md").open("x", encoding="utf-8") as stream:
                stream.write(render_summary(summary))
            state.update(status=status)
            _state(output, state)
            files = {
                p.relative_to(output).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(output.rglob("*"))
                if p.is_file()
            }
            write_json(
                output / "artifacts.json",
                {"schema_version": "benchmark-artifacts-1.0", "files": files},
            )
            return summary
        except BaseException:
            state.update(status="interrupted")
            _state(output, state)
            raise
    finally:
        if sampler:
            sampler.finish()
        try:
            registry.unload(config.backend)
        except Exception:
            if state is not None:
                state.update(status="cleanup-failed")
                _state(output, state)
            raise
