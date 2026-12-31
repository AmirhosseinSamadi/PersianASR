"""Small dependency-light CLI with explicit simulation and machine-readable output."""

import argparse
import json
import logging
import sys
from pathlib import Path

from pydantic import ValidationError

from persianasr.audio.inspection import inspect_audio
from persianasr.audio.media import tools_status
from persianasr.audio.preparation import PreparationConfig, prepare_audio
from persianasr.backends.whisper_assets import MODEL_ID, download_plan, prepare, verify_assets
from persianasr.config import AppConfig
from persianasr.doctor import environment_json
from persianasr.errors import PersianASRError
from persianasr.evaluation import cer, wer
from persianasr.evaluation.datasets import DatasetLimits, audit_datasets, build_dataset
from persianasr.evaluation.inputs import EvaluationLimits, read_bounded, strict_json
from persianasr.evaluation.offline import evaluate
from persianasr.exporters import write_exports
from persianasr.pipeline import TranscriptionPipeline
from persianasr.registry import default_registry
from persianasr.text import EVALUATION, NormalizationPolicy, normalize


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="persianasr", description="Private local Persian ASR")
    root.add_argument("--verbose", action="store_true")
    commands = root.add_subparsers(dest="command", required=True)
    doctor = commands.add_parser("doctor", help="Inspect local environment without downloads")
    doctor.add_argument("--probe-torch", action="store_true")
    doctor.add_argument("--probe-accelerated", action="store_true")
    studio = commands.add_parser("studio", help="Run local Persian Studio on 127.0.0.1")
    studio.add_argument("--config", type=Path)
    studio.add_argument("--profile", help="Explicit execution profile (file-only unless --live)")
    studio.add_argument(
        "--live", action="store_true", help="Opt-in experimental live; requires --profile"
    )
    studio.add_argument("--output", type=Path, default=Path("outputs/studio-data"))
    studio.add_argument("--port", type=int, default=8765)
    studio.add_argument("--storage-limits", type=Path, help="Bounded Studio history/storage JSON")
    benchmark = commands.add_parser(
        "benchmark", help="Run/inspect/compare local reproducible experiments"
    )
    benchmark_actions = benchmark.add_subparsers(dest="action", required=True)
    run = benchmark_actions.add_parser(
        "run", help="Validate dataset, run selected backend, score saved raw text"
    )
    run.add_argument("--manifest", required=True, type=Path)
    run.add_argument("--descriptor", type=Path, help="Default: dataset.json beside manifest")
    run.add_argument("--config", required=True, type=Path, help="Versioned experiment JSON")
    run.add_argument("--output", required=True, type=Path, help="New exclusive result directory")
    report = benchmark_actions.add_parser(
        "report", help="Read saved artifacts without inference or rewriting"
    )
    report.add_argument("--experiment", required=True, type=Path)
    report.add_argument("--json", action="store_true")
    comparison = benchmark_actions.add_parser(
        "compare", help="Require compatible dataset/policy/evidence kind"
    )
    comparison.add_argument("--experiments", required=True, nargs="+", type=Path)
    streaming = benchmark_actions.add_parser("stream", help="Paced PCM replay over local WebSocket")
    streaming.add_argument("--input", required=True, type=Path)
    streaming.add_argument("--output", required=True, type=Path)
    streaming.add_argument("--config", required=True, type=Path)
    streaming.add_argument("--reference-file", type=Path)
    models = commands.add_parser("models")
    actions = models.add_subparsers(dest="action", required=True)
    for name in ("list", "plan", "prepare", "verify"):
        action = actions.add_parser(name)
        action.add_argument("--config", type=Path)
        if name != "list":
            action.add_argument("--backend", choices=(MODEL_ID,), default=MODEL_ID)
        if name == "prepare":
            action.add_argument("--approve-download", action="store_true")
    transcribe = commands.add_parser("transcribe", help="Run a selected local backend")
    transcribe.add_argument("--backend", required=True)
    transcribe.add_argument("--input", required=True, type=Path)
    transcribe.add_argument("--output", required=True, type=Path)
    transcribe.add_argument("--config", type=Path)
    transcribe.add_argument(
        "--long-audio", action="store_true", help="Explicit sequential nonoverlapping chunk mode"
    )
    transcribe.add_argument(
        "--formats",
        nargs="+",
        choices=("txt", "json", "srt"),
        help="Default: TXT/JSON and SRT only when complete timestamps are available",
    )
    metrics = commands.add_parser(
        "metrics", help="Score supplied text pairs; not a model benchmark"
    )
    metrics.add_argument("--reference", required=True)
    metrics.add_argument("--prediction", required=True)
    metrics.add_argument("--normalization", choices=("raw", "evaluation-v1"), default="raw")
    evaluation = commands.add_parser("evaluate", help="Compare saved text offline; no model is run")
    evaluation.add_argument("--manifest", required=True, type=Path)
    evaluation.add_argument("--predictions", required=True, type=Path)
    evaluation.add_argument("--output", required=True, type=Path)
    evaluation.add_argument("--allow-synthetic", action="store_true")
    evaluation.add_argument("--verify-audio", action="store_true")
    evaluation.add_argument("--normalization-policy", type=Path)
    evaluation.add_argument("--limits", type=Path)
    audio = commands.add_parser("audio", help="Inspect and explicitly prepare local audio; no ASR")
    audio_actions = audio.add_subparsers(dest="action", required=True)
    audio_actions.add_parser("tools", help="Discover optional FFmpeg tools without installing them")
    inspection = audio_actions.add_parser(
        "inspect", help="Inspect PCM WAV metadata and signal levels"
    )
    inspection.add_argument("--input", required=True, type=Path)
    inspection.add_argument("--config", type=Path)
    preparation = audio_actions.add_parser(
        "prepare", help="Create a new mono PCM16 WAV and provenance"
    )
    preparation.add_argument("--input", required=True, type=Path)
    preparation.add_argument("--output", required=True, type=Path)
    preparation.add_argument("--engine", choices=("native", "ffmpeg"), default="native")
    preparation.add_argument("--config", type=Path)
    preparation.add_argument("--ffmpeg", type=Path)
    preparation.add_argument("--ffprobe", type=Path)
    datasets = commands.add_parser(
        "dataset", help="Build/audit local WAV/reference sets; no inference"
    )
    dataset_actions = datasets.add_subparsers(dest="action", required=True)
    builder = dataset_actions.add_parser(
        "build", help="Create a portable manifest with copied audio"
    )
    builder.add_argument("--catalog", required=True, type=Path)
    auditor = dataset_actions.add_parser(
        "audit", help="Check manifests together for file/PCM overlap"
    )
    auditor.add_argument("--manifests", required=True, nargs="+", type=Path)
    for command in (builder, auditor):
        command.add_argument("--output", required=True, type=Path)
        command.add_argument("--limits", type=Path)
    return root


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s %(name)s %(message)s",
    )
    try:
        if args.command == "doctor":
            if args.probe_accelerated:
                from persianasr.accelerator_diagnostics import inspect_accelerator

                print(json.dumps(inspect_accelerator(), indent=2))
            else:
                print(environment_json(args.probe_torch))
        elif args.command == "benchmark":
            if args.action == "stream":
                from persianasr.evaluation.streaming import run_stream_benchmark

                value = run_stream_benchmark(
                    args.input,
                    args.output,
                    AppConfig.from_file(args.config),
                    reference=read_bounded(args.reference_file, 100000).decode("utf-8")
                    if args.reference_file
                    else None,
                )
                print(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False))
                return 0 if value["status"] == "complete" else 3
            from persianasr.evaluation.benchmark import run_benchmark
            from persianasr.evaluation.experiment import (
                ExperimentConfig,
                compare_experiments,
                read_experiment,
                read_json,
                render_summary,
            )

            if args.action == "run":
                configuration = ExperimentConfig.model_validate_json(
                    json.dumps(read_json(args.config), allow_nan=False)
                )
                try:
                    result = run_benchmark(
                        args.manifest,
                        args.descriptor or args.manifest.with_name("dataset.json"),
                        args.output,
                        configuration,
                        progress=lambda done, total: print(
                            f"Completed {done}/{total} samples", file=sys.stderr
                        ),
                    )
                except KeyboardInterrupt:
                    print(
                        "Benchmark interrupted; inspect state and sample journal. No final score.",
                        file=sys.stderr,
                    )
                    return 130
                print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
                return 0 if result["status"] == "complete" else 3
            if args.action == "report":
                result = read_experiment(args.experiment)
                print(
                    json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
                    if args.json
                    else render_summary(result)
                )
                return 0 if result["status"] == "complete" else 3
            print(
                json.dumps(
                    compare_experiments(tuple(args.experiments)),
                    ensure_ascii=False,
                    indent=2,
                    allow_nan=False,
                )
            )
        elif args.command == "studio":
            from persianasr.studio import serve

            config = AppConfig.from_file(args.config) if args.config else AppConfig()
            if config.meeting_generation_enabled and config.meeting_provider_config is not None:
                from persianasr.studio_windows_job import contain_studio_children

                contain_studio_children()
            if args.live and not args.profile:
                raise ValueError("--live requires an explicit --profile")
            if args.profile:
                from persianasr.profiles import live_profile_config, profile_config

                config = (live_profile_config if args.live else profile_config)(
                    config, args.profile
                )
            from persianasr.studio_storage import StudioLimits

            limits = (
                StudioLimits.model_validate_json(
                    json.dumps(
                        strict_json(
                            read_bounded(args.storage_limits, 1024 * 1024).decode("utf-8-sig")
                        )
                    )
                )
                if args.storage_limits
                else StudioLimits()
            )
            serve(config, args.output, args.port, limits)
        elif args.command == "dataset":
            limits = (
                DatasetLimits.model_validate_json(
                    json.dumps(
                        strict_json(args.limits.read_text(encoding="utf-8-sig")),
                        allow_nan=False,
                    )
                )
                if args.limits
                else DatasetLimits()
            )
            report = (
                build_dataset(args.catalog, args.output, limits)
                if args.action == "build"
                else audit_datasets(tuple(args.manifests), args.output, limits)
            )
            print(
                json.dumps(
                    {
                        "report_kind": report["report_kind"],
                        "structural_checks_passed": report["structural_checks_passed"],
                        "sample_count": report["sample_count"],
                        "error_count": report["error_count"],
                        "warning_count": report["warning_count"],
                        "output": str(args.output.resolve()),
                    },
                    indent=2,
                )
            )
            if not report["structural_checks_passed"]:
                return 3  # Reviewable audit artifacts were written; structural problems were found.
        elif args.command == "audio":
            if args.action == "tools":
                print(json.dumps(tools_status(), indent=2))
            else:
                config = (
                    PreparationConfig.model_validate_json(args.config.read_text(encoding="utf-8"))
                    if args.config
                    else PreparationConfig()
                )
                if args.action == "inspect":
                    payload = inspect_audio(args.input, config.input_limits)
                else:
                    payload = prepare_audio(
                        args.input,
                        args.output,
                        engine=args.engine,
                        config=config,
                        ffmpeg=args.ffmpeg,
                        ffprobe=args.ffprobe,
                    )
                print(payload.model_dump_json(indent=2))
        elif args.command == "models":
            config = AppConfig.from_file(args.config) if args.config else AppConfig()
            directory = config.whisper.model_directory
            if args.action == "list":
                payload = default_registry(
                    config.max_concurrent_jobs, config.whisper, config.faster_whisper
                ).list()
            elif args.action == "plan":
                payload = download_plan(directory)
            else:
                manifest = (
                    prepare(directory, approved=args.approve_download)
                    if args.action == "prepare"
                    else verify_assets(directory, hashes=True, trusted=True)
                )
                payload = {
                    "model_id": manifest["model_id"],
                    "revision": manifest["revision"],
                    "directory": str(directory.resolve()),
                    "verified": True,
                    "verification": manifest["verification"],
                }
            print(json.dumps(payload, indent=2))
        elif args.command == "evaluate":
            policy = EVALUATION
            limits = EvaluationLimits()
            if args.normalization_policy:
                policy = NormalizationPolicy.model_validate_json(
                    json.dumps(
                        strict_json(args.normalization_policy.read_text(encoding="utf-8-sig")),
                        allow_nan=False,
                    )
                )
            if args.limits:
                limits = EvaluationLimits.model_validate_json(
                    json.dumps(
                        strict_json(args.limits.read_text(encoding="utf-8-sig")),
                        allow_nan=False,
                    )
                )
            report, paths = evaluate(
                args.manifest,
                args.predictions,
                args.output,
                allow_synthetic=args.allow_synthetic,
                verify_audio=args.verify_audio,
                policy=policy,
                limits=limits,
            )
            print(
                json.dumps(
                    {
                        "report_kind": report["report_kind"],
                        "source_kind": report["source_kind"],
                        "not_a_model_benchmark": True,
                        "samples": report["sample_count"],
                        "aggregate": report["aggregate"],
                        "exports": [str(path) for path in paths],
                    },
                    indent=2,
                )
            )
        elif args.command == "metrics":
            reference, prediction = args.reference, args.prediction
            if args.normalization == "evaluation-v1":
                reference, prediction = (
                    normalize(reference, EVALUATION),
                    normalize(prediction, EVALUATION),
                )
            print(
                json.dumps(
                    {
                        "normalization": args.normalization,
                        "wer": wer(reference, prediction).as_dict(),
                        "cer": cer(reference, prediction).as_dict(),
                    },
                    indent=2,
                )
            )
        else:
            config = AppConfig.from_file(args.config) if args.config else AppConfig()
            registry = default_registry(
                config.max_concurrent_jobs, config.whisper, config.faster_whisper
            )
            try:
                long_result = None
                if args.long_audio:
                    from persianasr.pipeline.long_audio import transcribe_long

                    long_result = transcribe_long(
                        args.input,
                        args.backend,
                        registry,
                        config,
                        progress=lambda done, total: print(
                            f"Processed chunk {done}/{total}", file=sys.stderr, flush=True
                        ),
                    )
                    result = long_result.result
                else:
                    result = TranscriptionPipeline(registry, config).transcribe(
                        args.input, args.backend
                    )
                formats = tuple(args.formats) if args.formats else ("txt", "json")
                if (
                    not args.formats
                    and result.capabilities.segment_timestamps
                    and (result.segments or not result.raw_text)
                ):
                    formats += ("srt",)
                paths = write_exports(result, args.output, formats)
                if long_result is not None:
                    provenance = args.output / f"{result.job_id}.chunks.json"
                    with provenance.open("x", encoding="utf-8", newline="\n") as stream:
                        stream.write(long_result.model_dump_json(indent=2) + "\n")
                    paths += (provenance,)
                print(
                    json.dumps(
                        {
                            "job_id": str(result.job_id),
                            "simulated": result.model.simulated,
                            "warnings": result.warnings,
                            "exports": [str(path) for path in paths],
                        },
                        indent=2,
                    )
                )
            finally:
                # Unload known entries even after errors; never hide an original failure.
                for entry in registry.list():
                    if entry["loaded"]:
                        try:
                            registry.unload(str(entry["id"]))
                        except PersianASRError:
                            logging.getLogger(__name__).error("backend_cleanup_failed")
    except (PersianASRError, ValidationError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0
