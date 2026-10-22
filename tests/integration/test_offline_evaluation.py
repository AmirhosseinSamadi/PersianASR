import csv
import hashlib
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from persianasr.cli import main
from persianasr.evaluation.inputs import EvaluationError, EvaluationLimits, load_inputs
from persianasr.evaluation.offline import build_report, evaluate
from persianasr.text import NormalizationPolicy


@pytest.fixture
def inputs(tmp_path):
    def create(references=None, predictions=None, **metadata):
        references = (
            references
            if references is not None
            else [
                {"sample_id": "one", "reference": "سلام دنیا"},
                {"sample_id": "two", "reference": "عربي كيان"},
                {"sample_id": "empty", "reference": ""},
            ]
        )
        predictions = (
            predictions
            if predictions is not None
            else [
                {"sample_id": "empty", "raw_text": "واژه"},
                {"sample_id": "two", "raw_text": "عربی کیان"},
                {"sample_id": "one", "raw_text": "سلام"},
            ]
        )
        manifest, prediction_file = tmp_path / "manifest.jsonl", tmp_path / "predictions.json"
        rows = [
            {"dataset": "test", "dataset_version": "v1", "split": "test", **row}
            for row in references
        ]
        manifest.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8"
        )
        batch = {
            "source_kind": "synthetic",
            "model": {"id": "mock", "revision": "v1", "runtime": "simulation", "simulated": True},
            "predictions": predictions,
            **metadata,
        }
        prediction_file.write_text(json.dumps(batch, ensure_ascii=False), encoding="utf-8")
        return manifest, prediction_file

    return create


def test_reports_counts_raw_text_and_order(inputs, tmp_path):
    manifest, predictions = inputs()
    report, paths = evaluate(manifest, predictions, tmp_path / "report", allow_synthetic=True)
    assert len(paths) == 7
    assert report["not_a_model_benchmark"] is True
    assert report["aggregate"]["raw"]["wer"]["rate"] == 1.0
    assert report["aggregate"]["normalized"]["wer"]["rate"] == 0.5
    assert report["aggregate"]["raw"]["wer"]["reference_units"] == 4
    assert report["empty_references"]["raw"] == 1
    assert [row["sample_id"] for row in report["samples"]] == ["one", "two", "empty"]
    assert report["samples"][1]["reference"] == "عربي كيان"
    assert report["samples"][1]["normalized_reference"] == "عربی کیان"
    assert report["samples"][2]["raw"]["wer"]["rate"] is None
    assert report["timing"]["inference_seconds"]["rtf"] is None
    summary = json.loads((tmp_path / "report" / "summary.json").read_text(encoding="utf-8"))
    assert (
        summary["input_hashes"]["manifest_sha256"]
        == hashlib.sha256(manifest.read_bytes()).hexdigest()
    )
    assert summary["provenance"]["source_kind"] == "synthetic"
    assert (
        len(list(csv.DictReader((tmp_path / "report" / "samples.csv").open(encoding="utf-8")))) == 3
    )


def test_synthetic_requires_flag_and_no_output_on_failure(inputs, tmp_path):
    manifest, predictions = inputs()
    with pytest.raises(EvaluationError, match="allow-synthetic"):
        evaluate(manifest, predictions, tmp_path / "out")
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    "kind", ["duplicate-reference", "duplicate-prediction", "missing", "extra"]
)
def test_ids_must_match_exactly(inputs, kind):
    references = [{"sample_id": "one", "reference": "hello"}]
    predictions = [{"sample_id": "one", "raw_text": "hello"}]
    if kind == "duplicate-reference":
        references *= 2
    elif kind == "duplicate-prediction":
        predictions *= 2
    elif kind == "missing":
        predictions[0]["sample_id"] = "wrong"
    else:
        predictions.append({"sample_id": "extra", "raw_text": ""})
    manifest, predicted = inputs(references, predictions)
    with pytest.raises((EvaluationError, ValidationError)):
        load_inputs(manifest, predicted, allow_synthetic=True)


@pytest.mark.parametrize(
    "text",
    [
        '{"sample_id":"x","sample_id":"y"}',
        '{"sample_id":"x","reference":NaN}',
        '{"sample_id":"x","reference":123}',
    ],
)
def test_invalid_manifest_json(inputs, text):
    manifest, predicted = inputs()
    manifest.write_text(text, encoding="utf-8")
    with pytest.raises(EvaluationError):
        load_inputs(manifest, predicted, allow_synthetic=True)


@pytest.mark.parametrize(
    "limits",
    [
        EvaluationLimits(max_input_bytes=10),
        EvaluationLimits(max_samples=1),
        EvaluationLimits(max_text_characters=2),
        EvaluationLimits(max_edit_cells=4),
        EvaluationLimits(max_total_edit_cells=10),
        EvaluationLimits(max_word_errors=1),
    ],
)
def test_resource_limits_fail_before_output(inputs, tmp_path, limits):
    manifest, predictions = inputs()
    with pytest.raises(EvaluationError):
        evaluate(manifest, predictions, tmp_path / "out", allow_synthetic=True, limits=limits)
    assert not (tmp_path / "out").exists()


def test_existing_directory_not_overwritten(inputs, tmp_path):
    manifest, predictions = inputs()
    output = tmp_path / "existing"
    output.mkdir()
    sentinel = output / "keep.txt"
    sentinel.write_text("keep", encoding="utf-8")
    with pytest.raises(EvaluationError, match="already exists"):
        evaluate(manifest, predictions, output, allow_synthetic=True)
    assert sentinel.read_text(encoding="utf-8") == "keep"


def test_csv_formula_escape_preserves_json(inputs, tmp_path):
    manifest, predictions = inputs(
        [{"sample_id": "one", "reference": "=1+1"}],
        [{"sample_id": "one", "raw_text": "  @formula"}],
    )
    evaluate(manifest, predictions, tmp_path / "out", allow_synthetic=True)
    with (tmp_path / "out" / "samples.csv").open(encoding="utf-8", newline="") as stream:
        row = next(csv.DictReader(stream))
    assert row["reference"] == "'=1+1"
    assert row["prediction"] == "'  @formula"
    original = json.loads((tmp_path / "out" / "samples.jsonl").read_text(encoding="utf-8"))
    assert original["reference"] == "=1+1"


def test_custom_normalization_policy_is_recorded(inputs):
    manifest, predictions = inputs(
        [{"sample_id": "one", "reference": "۱۲"}],
        [{"sample_id": "one", "raw_text": "12"}],
    )
    loaded = load_inputs(manifest, predictions, allow_synthetic=True)
    report = build_report(loaded, policy=NormalizationPolicy(digits="latin"))
    assert report["aggregate"]["raw"]["wer"]["rate"] == 1.0
    assert report["aggregate"]["normalized"]["wer"]["rate"] == 0.0
    assert report["normalization_policy"]["digits"] == "latin"


def test_supplied_timing_is_weighted_and_explicitly_unverified(inputs):
    audio_one = {"source": "one.wav", "sha256": "a" * 64, "duration_seconds": 2.0}
    audio_two = {"source": "two.wav", "sha256": "b" * 64, "duration_seconds": 8.0}
    manifest, predictions = inputs(
        [
            {"sample_id": "one", "reference": "a", "audio": audio_one},
            {"sample_id": "two", "reference": "b", "audio": audio_two},
        ],
        [
            {
                "sample_id": "one",
                "raw_text": "a",
                "inference_seconds": 1.0,
                "end_to_end_seconds": 2.0,
            },
            {"sample_id": "two", "raw_text": "b", "inference_seconds": 1.0},
        ],
        source_kind="external-unverified",
        model={
            "id": "externally-supplied",
            "revision": "v1",
            "runtime": "external",
            "runtime_version": "v1",
            "simulated": False,
        },
        hardware={
            "os": "declared-os",
            "cpu": "declared-cpu",
            "device": "cpu",
            "precision": "float32",
        },
    )
    report = build_report(load_inputs(manifest, predictions))
    assert report["timing"]["inference_seconds"]["rtf"] == 0.2
    assert report["timing"]["end_to_end_seconds"]["rtf"] == 1.0
    assert report["timing"]["end_to_end_seconds"]["timed_samples"] == 1
    assert report["timing"]["measured_by_this_tool"] is False
    assert report["audio_verified"] is False


def test_mock_cannot_claim_external_evidence(inputs):
    manifest, predictions = inputs(source_kind="external-unverified")
    with pytest.raises(ValidationError, match="Simulated"):
        load_inputs(manifest, predictions)


def test_synthetic_cannot_claim_performance_timings(inputs):
    manifest, predictions = inputs(
        predictions=[
            {"sample_id": "one", "raw_text": "", "inference_seconds": 0.1},
            {"sample_id": "two", "raw_text": ""},
            {"sample_id": "empty", "raw_text": ""},
        ]
    )
    with pytest.raises(ValidationError, match="performance"):
        load_inputs(manifest, predictions, allow_synthetic=True)


@pytest.mark.parametrize(
    "path", ["../outside.wav", "/root/audio.wav", "C:\\audio.wav", "C:audio.wav"]
)
def test_audio_paths_must_be_relative(inputs, path):
    manifest, predictions = inputs(
        [
            {
                "sample_id": "one",
                "reference": "",
                "audio": {
                    "source": path,
                    "sha256": "a" * 64,
                    "duration_seconds": 1.0,
                },
            }
        ],
        [{"sample_id": "one", "raw_text": ""}],
    )
    with pytest.raises(EvaluationError, match="relative"):
        load_inputs(manifest, predictions, allow_synthetic=True)


def test_verify_actual_audio_and_reject_mismatch(inputs, wav_factory):
    audio = wav_factory()
    metadata = {
        "source": audio.name,
        "sha256": hashlib.sha256(audio.read_bytes()).hexdigest(),
        "duration_seconds": 0.1,
    }
    manifest, predictions = inputs(
        [{"sample_id": "one", "reference": "", "audio": metadata}],
        [{"sample_id": "one", "raw_text": ""}],
    )
    assert load_inputs(
        manifest, predictions, allow_synthetic=True, verify_audio=True
    ).audio_verified
    changed = bytearray(audio.read_bytes())
    changed[-1] ^= 1
    audio.write_bytes(changed)
    with pytest.raises(EvaluationError, match="checksum"):
        load_inputs(manifest, predictions, allow_synthetic=True, verify_audio=True)


def test_text_only_manifest_cannot_verify_audio(inputs):
    manifest, predictions = inputs()
    with pytest.raises(EvaluationError, match="audio metadata"):
        load_inputs(manifest, predictions, allow_synthetic=True, verify_audio=True)


def test_cli_offline_demo(tmp_path, capsys):
    examples = Path(__file__).resolve().parents[2] / "examples" / "evaluation"
    args = [
        "evaluate",
        "--manifest",
        str(examples / "manifest.jsonl"),
        "--predictions",
        str(examples / "predictions.json"),
        "--output",
        str(tmp_path / "report"),
    ]
    assert main(args) == 2
    assert "allow-synthetic" in capsys.readouterr().err
    assert main([*args, "--allow-synthetic"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["not_a_model_benchmark"] is True
    assert result["samples"] == 3


def test_group_scores_use_counts(inputs):
    manifest, predictions = inputs(
        [
            {"sample_id": "short", "reference": "a", "domain": "lecture"},
            {"sample_id": "long", "reference": "b " * 9, "domain": "lecture"},
            {"sample_id": "other", "reference": "c", "domain": "conversation"},
        ],
        [
            {"sample_id": "short", "raw_text": "wrong"},
            {"sample_id": "long", "raw_text": "b " * 9},
            {"sample_id": "other", "raw_text": "c"},
        ],
    )
    report = build_report(load_inputs(manifest, predictions, allow_synthetic=True))
    lecture = next(group for group in report["groups"] if group["domain"] == "lecture")
    assert lecture["raw"]["wer"]["rate"] == 0.1
    assert lecture["sample_count"] == 2


def test_duplicate_audio_hash_is_rejected(inputs):
    audio = {"source": "one.wav", "sha256": "a" * 64, "duration_seconds": 0.1}
    manifest, predictions = inputs(
        [
            {"sample_id": "one", "reference": "", "audio": audio},
            {"sample_id": "two", "reference": "", "audio": {**audio, "source": "two.wav"}},
        ],
        [{"sample_id": "one", "raw_text": ""}, {"sample_id": "two", "raw_text": ""}],
    )
    with pytest.raises(EvaluationError, match="Duplicate audio hash"):
        load_inputs(manifest, predictions, allow_synthetic=True)


@pytest.mark.parametrize(
    "field,value",
    [
        ("inference_seconds", -1.0),
        ("inference_seconds", float("inf")),
        ("end_to_end_seconds", -1.0),
    ],
)
def test_invalid_supplied_timings(inputs, field, value):
    manifest, predictions = inputs(
        [{"sample_id": "one", "reference": ""}],
        [{"sample_id": "one", "raw_text": "", field: value}],
    )
    with pytest.raises(ValueError):
        load_inputs(manifest, predictions, allow_synthetic=True)


def test_declared_duration_must_match_audio(inputs, wav_factory):
    path = wav_factory()
    manifest, predictions = inputs(
        [
            {
                "sample_id": "one",
                "reference": "",
                "audio": {
                    "source": path.name,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "duration_seconds": 1.0,
                },
            }
        ],
        [{"sample_id": "one", "raw_text": ""}],
    )
    with pytest.raises(EvaluationError, match="duration mismatch"):
        load_inputs(manifest, predictions, allow_synthetic=True, verify_audio=True)


def test_empty_manifest_and_unknown_field(inputs):
    manifest, predictions = inputs()
    manifest.write_text("\n", encoding="utf-8")
    with pytest.raises(EvaluationError, match="no samples"):
        load_inputs(manifest, predictions, allow_synthetic=True)
    manifest, predictions = inputs(
        references=[
            {
                "sample_id": "one",
                "reference": "",
                "unexpected": True,
            }
        ],
        predictions=[{"sample_id": "one", "raw_text": ""}],
    )
    with pytest.raises(EvaluationError, match="Extra inputs"):
        load_inputs(manifest, predictions, allow_synthetic=True)
