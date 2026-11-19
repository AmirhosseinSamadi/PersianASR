"""Synthetic benchmark orchestration; no predictions here are evidence of real ASR quality."""

import hashlib
import json
from pathlib import Path

import pytest

from persianasr.backends import BackendOutput
from persianasr.backends.mock import MockBackend
from persianasr.cli import main
from persianasr.config import AppConfig, InferenceConfig
from persianasr.errors import BackendError, CapabilityError
from persianasr.evaluation.benchmark import run_benchmark
from persianasr.evaluation.datasets import DatasetLimits, build_dataset, load_benchmark_dataset
from persianasr.evaluation.experiment import (
    ExperimentConfig,
    RunTiming,
    SampleRecord,
    compare_experiments,
    fingerprint,
    read_experiment,
)
from persianasr.evaluation.inputs import EvaluationError, EvaluationLimits
from persianasr.evaluation.offline import evaluate
from persianasr.registry import ModelRegistry
from persianasr.text import NormalizationPolicy


@pytest.fixture
def benchmark_data(tmp_path, wav_factory):
    wav_factory("first.wav", frames=1600)
    wav_factory("second.wav", frames=3200)
    catalog = {
        "schema_version": "1.0",
        "dataset": "SYNTHETIC",
        "dataset_version": "test-v1",
        "data_kind": "synthetic-fixture",
        "license": "CC0-1.0",
        "usage_basis": "Generated PCM, no speech",
        "samples": [
            {
                "sample_id": "z-first",
                "audio_source": "first.wav",
                "reference": "سلام دنیا",
                "split": "test",
            },
            {
                "sample_id": "a-second",
                "audio_source": "second.wav",
                "reference": "کیان",
                "split": "test",
            },
        ],
    }
    source = tmp_path / "catalog.json"
    source.write_text(json.dumps(catalog), encoding="utf-8")
    dataset = tmp_path / "dataset"
    build_dataset(source, dataset)
    return dataset


@pytest.fixture
def experiment_config():
    return ExperimentConfig(
        backend="mock", allow_simulated=True, pipeline=AppConfig(inference=InferenceConfig())
    )


def registry_for(backend):
    registry = ModelRegistry()
    registry.register("mock", backend)
    return registry


class SyntheticText(MockBackend):
    loads = 0

    def load(self):
        type(self).loads += 1
        super().load()

    def transcribe(self, audio, config):
        return BackendOutput(raw_text="سلام" if audio.metadata.frames == 1600 else "كيان")


def run(dataset, output, config, backend=SyntheticText, **kwargs):
    return run_benchmark(
        dataset / "manifest.jsonl",
        dataset / "dataset.json",
        output,
        config,
        registry=registry_for(backend),
        **kwargs,
    )


def rewrite(dataset, edit):
    manifest = dataset / "manifest.jsonl"
    rows = [json.loads(line) for line in manifest.read_text(encoding="utf-8").splitlines()]
    edit(rows)
    manifest.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8"
    )
    descriptor = dataset / "dataset.json"
    data = json.loads(descriptor.read_text(encoding="utf-8"))
    data["manifest_sha256"] = hashlib.sha256(manifest.read_bytes()).hexdigest()
    descriptor.write_text(json.dumps(data), encoding="utf-8")


def test_end_to_end_reuses_scorer_and_preserves_text(benchmark_data, experiment_config, tmp_path):
    SyntheticText.loads = 0
    output = tmp_path / "run"
    report = run(benchmark_data, output, experiment_config)
    assert SyntheticText.loads == 1
    assert report["status"] == "complete" and report["source_kind"] == "synthetic"
    assert not report["headline_eligible"]
    assert report["scores"]["raw"]["wer"]["rate"] == pytest.approx(2 / 3)
    assert report["scores"]["normalized"]["wer"]["rate"] == pytest.approx(1 / 3)
    assert report["timing"]["inference_rtf"] is None
    assert report["timing"]["pipeline_rtf"] is None
    records = [
        SampleRecord.model_validate_json(line)
        for line in (output / "predictions.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert [r.sample_id for r in records] == ["z-first", "a-second"]  # Manifest order, not lexical.
    assert records[1].raw_text == "كيان" and records[1].display_text == "کیان"
    assert records[1].evaluation_text == "کیان"
    assert read_experiment(output)["scores"] == report["scores"]
    scored, _ = evaluate(
        output / "manifest.jsonl",
        output / "predictions.json",
        tmp_path / "independent-score",
        allow_synthetic=True,
    )
    assert scored["aggregate"] == report["scores"]
    assert "synthetic" in (output / "REPORT.md").read_text(encoding="utf-8")
    assert not list(output.rglob("*.wav"))


def test_failures_are_not_excluded_or_leaked(benchmark_data, experiment_config, tmp_path):
    class Failure(SyntheticText):
        def transcribe(self, audio, config):
            if audio.metadata.frames == 3200:
                raise BackendError("secret-token and private-user-path must never be persisted")
            return super().transcribe(audio, config)

    out = tmp_path / "partial"
    report = run(benchmark_data, out, experiment_config, Failure)
    assert report["status"] == "partial"
    assert report["coverage"]["failed_samples"] == 1
    assert report["coverage"]["sample_coverage"] == 0.5
    assert report["coverage"]["audio_coverage"] == pytest.approx(1 / 3)
    counts = report["scores"]["normalized"]["wer"]
    assert counts["deletions"] == 2 and counts["reference_units"] == 3
    journal = (out / "predictions.jsonl").read_text(encoding="utf-8")
    assert "secret-token" not in journal and "private-user-path" not in journal
    failed = json.loads(journal.splitlines()[1])
    assert failed["raw_text"] is None and failed["stage"] == "inference"
    assert failed["inference_seconds"] is None and failed["result_file"] is None


def test_entirely_failed_is_diagnostic_not_a_headline(benchmark_data, experiment_config, tmp_path):
    class Failure(MockBackend):
        def transcribe(self, audio, config):
            raise BackendError("no result")

    out = tmp_path / "failed"
    report = run(benchmark_data, out, experiment_config, Failure)
    assert report["status"] == "failed" and not report["headline_eligible"]
    assert report["coverage"]["failure_rate"] == 1
    assert report["timing"]["pipeline_rtf"] is None
    assert report["scores"]["raw"]["wer"]["deletions"] == 3
    assert read_experiment(out)["status"] == "failed"


@pytest.mark.parametrize(
    "change",
    [
        "duplicate",
        "traversal",
        "absolute",
        "missing-audio",
        "wrong-split",
        "zero-duration",
        "identity",
        "format",
    ],
)
def test_invalid_dataset_rejected_before_loading(
    benchmark_data, experiment_config, tmp_path, change
):
    def edit(rows):
        if change == "duplicate":
            rows[1]["sample_id"] = rows[0]["sample_id"]
        if change == "traversal":
            rows[0]["audio"]["source"] = "../escape.wav"
        if change == "absolute":
            rows[0]["audio"]["source"] = "C:/private/audio.wav"
        if change == "missing-audio":
            rows[0]["audio"]["source"] = "missing.wav"
        if change == "wrong-split":
            rows[1]["split"] = "development"
        if change == "zero-duration":
            rows[0]["audio"]["duration_seconds"] = 0
        if change == "identity":
            rows[0]["dataset_version"] = "changed"
        if change == "format":
            rows[0]["audio"]["source"] = "sample.mp3"

    rewrite(benchmark_data, edit)
    SyntheticText.loads = 0
    with pytest.raises((EvaluationError, ValueError, OSError)):
        run(benchmark_data, tmp_path / "invalid", experiment_config)
    assert SyntheticText.loads == 0
    assert not (tmp_path / "invalid").exists()


def test_checksums_and_frozen_identity(benchmark_data, experiment_config, tmp_path):
    config = experiment_config.model_copy(update={"expected_manifest_sha256": "0" * 64})
    with pytest.raises(EvaluationError, match="frozen manifest"):
        run(benchmark_data, tmp_path / "bad-pin", config)
    rewrite(benchmark_data, lambda rows: rows[0]["audio"].update(sha256="0" * 64))
    with pytest.raises(EvaluationError, match="checksum"):
        run(benchmark_data, tmp_path / "bad-audio", experiment_config)


def test_descriptor_hash_mismatch(benchmark_data, experiment_config, tmp_path):
    with (benchmark_data / "manifest.jsonl").open("a", encoding="utf-8") as stream:
        stream.write("\n")
    with pytest.raises(EvaluationError, match="descriptor manifest SHA256"):
        run(benchmark_data, tmp_path / "changed", experiment_config)


def test_pcm_duplicates_reuse_dataset_audit(benchmark_data):
    rows = [
        json.loads(x)
        for x in (benchmark_data / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    first = (benchmark_data / rows[0]["audio"]["source"]).read_bytes()
    modified = bytearray(first + b"JUNK\x02\x00\x00\x00xx")
    modified[4:8] = (len(modified) - 8).to_bytes(4, "little")
    (benchmark_data / rows[1]["audio"]["source"]).write_bytes(modified)
    rewrite(
        benchmark_data,
        lambda records: records[1]["audio"].update(
            sha256=hashlib.sha256(modified).hexdigest(), duration_seconds=0.1
        ),
    )
    with pytest.raises(EvaluationError, match="duplicate file/PCM"):
        load_benchmark_dataset(
            benchmark_data / "manifest.jsonl", benchmark_data / "dataset.json", DatasetLimits()
        )


def test_settings_identity_is_portable_and_resolved(experiment_config):
    other = experiment_config.model_copy(
        update={
            "pipeline": experiment_config.pipeline.model_copy(
                update={
                    "whisper": experiment_config.pipeline.whisper.model_copy(
                        update={"model_directory": Path("D:/elsewhere/model")}
                    )
                }
            )
        }
    )
    assert fingerprint(other.portable()) == fingerprint(experiment_config.portable())
    assert experiment_config.portable()["normalization"]["zwnj"] == "preserve"
    assert fingerprint(experiment_config.portable()) != fingerprint(
        experiment_config.model_copy(update={"seed": 1}).portable()
    )


def test_mock_requires_opt_in_and_no_fallback(benchmark_data, experiment_config, tmp_path):
    with pytest.raises(EvaluationError, match="allow_simulated"):
        run(
            benchmark_data,
            tmp_path / "not-allowed",
            experiment_config.model_copy(update={"allow_simulated": False}),
        )
    with pytest.raises(EvaluationError, match="unavailable"):
        run(
            benchmark_data,
            tmp_path / "unknown",
            experiment_config.model_copy(update={"backend": "missing"}),
        )
    assert not (tmp_path / "unknown").exists()


def test_output_exclusive_and_saved_artifacts_checked(benchmark_data, experiment_config, tmp_path):
    out = tmp_path / "run"
    run(benchmark_data, out, experiment_config)
    before = (out / "predictions.jsonl").read_bytes()
    with pytest.raises(EvaluationError, match="already exists"):
        run(benchmark_data, out, experiment_config)
    assert (out / "predictions.jsonl").read_bytes() == before
    (out / "results/000000.json").write_text("{}")
    with pytest.raises(EvaluationError, match="checksum mismatch"):
        read_experiment(out)


def test_interruption_is_inspectable_not_scored(benchmark_data, experiment_config, tmp_path):
    class Interrupted(SyntheticText):
        def transcribe(self, audio, config):
            if audio.metadata.frames == 3200:
                raise KeyboardInterrupt
            return super().transcribe(audio, config)

    out = tmp_path / "interrupted"
    with pytest.raises(KeyboardInterrupt):
        run(benchmark_data, out, experiment_config, Interrupted)
    report = read_experiment(out)
    assert report["status"] == "incomplete" and report["scores"] is None
    assert report["coverage"]["durable_records"] == 1
    assert report["recorded_state"]["active_sample_id"] == "a-second"
    assert not (out / "metrics.json").exists()


def test_compare_policy_dataset_and_inference_controls(benchmark_data, experiment_config, tmp_path):
    run(benchmark_data, tmp_path / "one", experiment_config)
    run(benchmark_data, tmp_path / "two", experiment_config.model_copy(update={"seed": 7}))
    result = compare_experiments((tmp_path / "one", tmp_path / "two"))
    assert result["compatible"] and not result["automatic_superiority_claim"]
    assert not result["inference_settings_match"] and not result["timing_conditions_match"]
    run(
        benchmark_data,
        tmp_path / "policy",
        experiment_config.model_copy(update={"normalization": NormalizationPolicy(zwnj="space")}),
    )
    with pytest.raises(EvaluationError, match="incompatible"):
        compare_experiments((tmp_path / "one", tmp_path / "policy"))
    rewrite(benchmark_data, lambda rows: rows[0].update(reference="مرجع متفاوت"))
    run(benchmark_data, tmp_path / "different-dataset", experiment_config)
    with pytest.raises(EvaluationError, match="incompatible"):
        compare_experiments((tmp_path / "one", tmp_path / "different-dataset"))


@pytest.mark.parametrize("reference,prediction,rate", [("", "", 0.0), ("", "واژه", None)])
def test_empty_references_have_defined_policy(
    benchmark_data, experiment_config, tmp_path, reference, prediction, rate
):
    class Empty(MockBackend):
        def transcribe(self, audio, config):
            return BackendOutput(raw_text=prediction)

    rewrite(benchmark_data, lambda rows: [row.update(reference=reference) for row in rows])
    report = run(benchmark_data, tmp_path / "empty", experiment_config, Empty)
    assert report["scores"]["raw"]["wer"]["rate"] == rate


def test_resource_budgets_and_nonfinite_config(benchmark_data, experiment_config, tmp_path):
    with pytest.raises(ValueError):
        ExperimentConfig.model_validate_json(
            '{"backend":"mock","pipeline":{"audio":{"max_duration_seconds":NaN}}}'
        )
    tiny = experiment_config.model_copy(
        update={"evaluation_limits": EvaluationLimits(max_total_edit_cells=1)}
    )
    out = tmp_path / "limited"
    with pytest.raises(EvaluationError, match="budget"):
        run(benchmark_data, out, tiny)
    assert read_experiment(out)["status"] == "incomplete"


def test_cli_commands_and_exit_codes(
    benchmark_data, experiment_config, tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(
        "persianasr.evaluation.benchmark.default_registry",
        lambda *args: registry_for(SyntheticText),
    )
    config = tmp_path / "config.json"
    config.write_text(experiment_config.model_dump_json(), encoding="utf-8")
    out = tmp_path / "cli"
    args = [
        "benchmark",
        "run",
        "--manifest",
        str(benchmark_data / "manifest.jsonl"),
        "--config",
        str(config),
        "--output",
        str(out),
    ]
    assert main(args) == 0
    capsys.readouterr()
    assert main(["benchmark", "report", "--experiment", str(out), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["source_kind"] == "synthetic"
    assert main(args) == 2
    capsys.readouterr()
    assert main(["benchmark", "compare", "--experiments", str(out), str(out)]) == 0
    assert json.loads(capsys.readouterr().out)["compatible"]


def test_timing_contract_uses_existing_rtf_and_rejects_invalid_measurements():
    # Arithmetic fixture only: these numbers are not measurements of a model.
    timing = dict(
        source="measured-by-benchmark-pipeline",
        model_load_seconds=3.0,
        load_scope="fixture",
        successful_audio_seconds=10.0,
        failed_attempt_wall_seconds=1.0,
        experiment_loop_and_scoring_seconds=8.0,
        pipeline_scope="fixture",
        inference_scope="fixture",
        inference_seconds=2.0,
        pipeline_seconds=5.0,
        inference_rtf=0.2,
        pipeline_rtf=0.5,
    )
    assert RunTiming.model_validate_json(json.dumps(timing)).pipeline_rtf == 0.5
    for edit in (
        {"inference_rtf": 0.3},
        {"successful_audio_seconds": 0.0},
        {"pipeline_seconds": float("inf")},
        {"source": "not-model-performance"},
    ):
        with pytest.raises(ValueError):
            RunTiming.model_validate_json(json.dumps({**timing, **edit}))


def test_audio_changed_after_preflight_is_explicit_failure(
    benchmark_data, experiment_config, tmp_path
):
    def change_after_first(done, total):
        if done == 1:
            row = json.loads((benchmark_data / "manifest.jsonl").read_text().splitlines()[1])
            path = benchmark_data / row["audio"]["source"]
            path.write_bytes(path.read_bytes() + b"changed")

    out = tmp_path / "changed-during-run"
    report = run(benchmark_data, out, experiment_config, progress=change_after_first)
    assert report["status"] == "partial" and report["coverage"]["failed_samples"] == 1
    row = json.loads((out / "predictions.jsonl").read_text().splitlines()[1])
    assert row["stage"] == "audio-validation" and row["raw_text"] is None


def test_revision_capability_and_total_audio_limits(benchmark_data, experiment_config, tmp_path):
    for name, edit, match in (
        ("revision", {"expected_model_revision": "unknown-checkpoint"}, "revision"),
        ("bytes", {"max_total_audio_bytes": 1}, "byte budget"),
        ("capability", {"pipeline": AppConfig(inference=InferenceConfig(beam_size=2))}, "beam"),
    ):
        with pytest.raises((EvaluationError, CapabilityError), match=match):
            run(benchmark_data, tmp_path / name, experiment_config.model_copy(update=edit))
        assert not (tmp_path / name).exists()


def test_truncated_journal_is_incomplete_and_read_only(benchmark_data, experiment_config, tmp_path):
    def interrupt(done, total):
        raise KeyboardInterrupt

    out = tmp_path / "truncated"
    with pytest.raises(KeyboardInterrupt):
        run(benchmark_data, out, experiment_config, progress=interrupt)
    journal = out / "predictions.jsonl"
    with journal.open("ab") as stream:
        stream.write(b'{"raw_text":"\xd8')
    before = journal.read_bytes()
    summary = read_experiment(out)
    assert summary["journal_error"] and summary["scores"] is None
    assert summary["coverage"]["durable_records"] == 1
    assert journal.read_bytes() == before
    with pytest.raises(EvaluationError, match="incomplete"):
        compare_experiments((out, out))


def test_empty_manifest_and_unknown_descriptor_fail_before_load(
    benchmark_data, experiment_config, tmp_path
):
    descriptor = benchmark_data / "dataset.json"
    original = descriptor.read_bytes()
    value = json.loads(original)
    value["schema_version"] = "future-version"
    descriptor.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(ValueError):
        run(benchmark_data, tmp_path / "schema", experiment_config)
    descriptor.write_bytes(original)
    (benchmark_data / "manifest.jsonl").write_text("")
    with pytest.raises(EvaluationError, match="no samples"):
        run(benchmark_data, tmp_path / "empty-manifest", experiment_config)


def test_artifact_index_cannot_escape_output(benchmark_data, experiment_config, tmp_path):
    out = tmp_path / "unsafe-index"
    run(benchmark_data, out, experiment_config)
    path = out / "artifacts.json"
    index = json.loads(path.read_text())
    index["files"]["../secret.json"] = "0" * 64
    path.write_text(json.dumps(index))
    with pytest.raises(EvaluationError):
        read_experiment(out)


@pytest.mark.parametrize("interrupt,expected", [(False, 3), (True, 130)])
def test_cli_failure_and_interruption_are_nonzero(
    benchmark_data, experiment_config, tmp_path, monkeypatch, capsys, interrupt, expected
):
    class Broken(MockBackend):
        def transcribe(self, audio, config):
            if interrupt:
                raise KeyboardInterrupt
            raise BackendError("private/path/transcript not for public diagnostics")

    monkeypatch.setattr(
        "persianasr.evaluation.benchmark.default_registry", lambda *args: registry_for(Broken)
    )
    config = tmp_path / "config.json"
    config.write_text(experiment_config.model_dump_json(), encoding="utf-8")
    out = tmp_path / "cli-failure"
    assert (
        main(
            [
                "benchmark",
                "run",
                "--manifest",
                str(benchmark_data / "manifest.jsonl"),
                "--config",
                str(config),
                "--output",
                str(out),
            ]
        )
        == expected
    )
    captured = capsys.readouterr()
    assert "private/path" not in captured.out + captured.err
    assert main(["benchmark", "report", "--experiment", str(out)]) == 3
    if not interrupt:
        with pytest.raises(EvaluationError, match="entirely failed"):
            compare_experiments((out, out))
