import hashlib
import json
import struct
from pathlib import Path

import pytest
from pydantic import ValidationError

from persianasr.audio import decode, pcm_sha256
from persianasr.cli import main
from persianasr.evaluation.datasets import DatasetLimits, audit_datasets, build_dataset
from persianasr.evaluation.inputs import EvaluationError, load_inputs, read_reference_manifest


@pytest.fixture
def catalog(tmp_path):
    def create(samples, **metadata):
        path = tmp_path / "catalog.json"
        path.write_text(
            json.dumps(
                {
                    "dataset": "software-fixture",
                    "dataset_version": "v1",
                    "data_kind": "synthetic-fixture",
                    "license": "fixture declaration",
                    "usage_basis": "Generated PCM; not actual speech",
                    "samples": samples,
                    **metadata,
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        return path

    return create


def entry(path, sample_id="one", split="test", reference=""):
    return {
        "sample_id": sample_id,
        "audio_source": path.name,
        "reference": reference,
        "split": split,
    }


def different_header(source, target):
    # A valid extra RIFF chunk changes file identity without changing decoded audio.
    data = source.read_bytes() + b"JUNK" + struct.pack("<I", 4) + b"test"
    data = data[:4] + struct.pack("<I", len(data) - 8) + data[8:]
    target.write_bytes(data)
    return target


def test_build_portable_dataset_and_audit(wav_factory, catalog, tmp_path):
    source = wav_factory()
    before = source.read_bytes()
    report = build_dataset(catalog([entry(source, reference="متن آزمایشی")]), tmp_path / "bundle")
    assert report["structural_checks_passed"]
    samples, digest = read_reference_manifest(tmp_path / "bundle" / "manifest.jsonl")
    assert len(samples) == 1
    assert samples[0].reference == "متن آزمایشی"
    copied = tmp_path / "bundle" / samples[0].audio.source
    assert copied.read_bytes() == before == source.read_bytes()
    assert samples[0].audio.duration_seconds == 0.1
    descriptor = json.loads((tmp_path / "bundle" / "dataset.json").read_text(encoding="utf-8"))
    assert descriptor["manifest_sha256"] == digest
    assert descriptor["license"] == "fixture declaration"
    assert descriptor["declarations_verified"] is False
    audited = audit_datasets((tmp_path / "bundle" / "manifest.jsonl",), tmp_path / "audit")
    assert audited["structural_checks_passed"]
    assert audited["samples"][0]["audio_verified"]
    assert not audited["speech_references_verified"]


def test_same_audio_across_splits_is_reported_not_removed(wav_factory, catalog, tmp_path):
    path = wav_factory()
    report = build_dataset(
        catalog([entry(path, "train-one", "train"), entry(path, "test-one", "test")]),
        tmp_path / "bundle",
    )
    assert not report["structural_checks_passed"]
    duplicate = next(issue for issue in report["findings"] if issue["code"] == "duplicate_file")
    assert duplicate["cross_split"]
    assert len(duplicate["members"]) == 2
    # The manifest keeps both examples for review; the normal evaluator rejects duplicate hashes.
    with pytest.raises(EvaluationError, match="Duplicate audio hash"):
        read_reference_manifest(tmp_path / "bundle" / "manifest.jsonl")
    samples, _ = read_reference_manifest(
        tmp_path / "bundle" / "manifest.jsonl", allow_duplicates=True
    )
    assert len(samples) == 2


def test_pcm_duplicate_ignores_header_and_evaluator_guard(wav_factory, catalog, tmp_path):
    first = wav_factory()
    second = different_header(first, tmp_path / "extra-header.wav")
    assert (
        hashlib.sha256(first.read_bytes()).digest() != hashlib.sha256(second.read_bytes()).digest()
    )
    assert pcm_sha256(decode(first)) == pcm_sha256(decode(second))
    report = build_dataset(
        catalog([entry(first, "one", "train"), entry(second, "two", "test")]), tmp_path / "bundle"
    )
    assert any(issue["code"] == "duplicate_pcm" for issue in report["findings"])
    predictions = tmp_path / "predictions.json"
    predictions.write_text(
        json.dumps(
            {
                "source_kind": "synthetic",
                "model": {
                    "id": "mock",
                    "revision": "v1",
                    "runtime": "simulation",
                    "simulated": True,
                },
                "predictions": [
                    {"sample_id": "one", "raw_text": ""},
                    {"sample_id": "two", "raw_text": ""},
                ],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(EvaluationError, match="Duplicate PCM"):
        load_inputs(
            tmp_path / "bundle" / "manifest.jsonl",
            predictions,
            allow_synthetic=True,
            verify_audio=True,
        )


def test_repeated_text_is_review_warning_not_automatic_audio_leak(wav_factory, catalog, tmp_path):
    first = wav_factory(name="one.wav", frames=100)
    second = wav_factory(name="two.wav", frames=200)
    report = build_dataset(
        catalog([entry(first, "one", "train", "عربي"), entry(second, "two", "test", "عربی")]),
        tmp_path / "bundle",
    )
    assert report["structural_checks_passed"]
    assert report["warning_count"] == 1
    assert report["findings"][0]["code"] == "repeated_reference"


@pytest.mark.parametrize("source", ["../outside.wav", "C:\\outside.wav", "/outside.wav"])
def test_catalog_paths_cannot_escape(catalog, tmp_path, source):
    path = catalog([{"sample_id": "one", "audio_source": source, "reference": "", "split": "test"}])
    with pytest.raises(ValidationError):
        build_dataset(path, tmp_path / "out")
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    "limits",
    [
        DatasetLimits(max_samples=1),
        DatasetLimits(max_input_bytes=10),
        DatasetLimits(max_total_audio_bytes=10),
        DatasetLimits(max_text_characters=1),
        DatasetLimits(max_findings=1),
    ],
)
def test_limits_abort_before_publishing(wav_factory, catalog, tmp_path, limits):
    audio = wav_factory()
    path = catalog([entry(audio, "one", "train", "عربي"), entry(audio, "two", "test", "عربی")])
    with pytest.raises(EvaluationError):
        build_dataset(path, tmp_path / "out", limits)
    assert not (tmp_path / "out").exists()


def test_existing_output_and_duplicate_catalog_ids_are_refused(wav_factory, catalog, tmp_path):
    audio = wav_factory()
    path = catalog([entry(audio)])
    output = tmp_path / "existing"
    output.mkdir()
    with pytest.raises(EvaluationError, match="already exists"):
        build_dataset(path, output)
    path = catalog([entry(audio), entry(audio)])
    with pytest.raises(EvaluationError, match="unique"):
        build_dataset(path, tmp_path / "new")


def test_multi_manifest_audit_detects_cross_set_identity(wav_factory, catalog, tmp_path):
    audio = wav_factory()
    build_dataset(catalog([entry(audio, "train", "train")]), tmp_path / "train")
    build_dataset(catalog([entry(audio, "test", "test")]), tmp_path / "test")
    report = audit_datasets(
        (tmp_path / "train" / "manifest.jsonl", tmp_path / "test" / "manifest.jsonl"),
        tmp_path / "audit",
    )
    assert report["sample_count"] == 2
    assert any(
        issue["code"] == "duplicate_file" and issue["cross_split"] for issue in report["findings"]
    )


def test_audit_reports_missing_corrupt_and_changed_files(wav_factory, catalog, tmp_path):
    audio = wav_factory()
    build_dataset(catalog([entry(audio)]), tmp_path / "bundle")
    manifest = tmp_path / "bundle" / "manifest.jsonl"
    rows, _ = read_reference_manifest(manifest)
    copied = manifest.parent / rows[0].audio.source
    changed = bytearray(copied.read_bytes())
    changed[-1] ^= 1
    copied.write_bytes(changed)
    report = audit_datasets((manifest,), tmp_path / "changed-audit")
    assert any(issue["code"] == "audio_hash_mismatch" for issue in report["findings"])
    copied.write_bytes(b"corrupt WAV")
    report = audit_datasets((manifest,), tmp_path / "corrupt-audit")
    assert report["findings"][0]["code"] == "audio_unreadable"
    copied.unlink()
    report = audit_datasets((manifest,), tmp_path / "missing-audit")
    assert report["findings"][0]["code"] == "audio_unreadable"


def test_text_only_manifest_is_not_certified_as_audio_dataset(tmp_path):
    path = tmp_path / "text.jsonl"
    path.write_text(
        json.dumps(
            {
                "sample_id": "one",
                "reference": "",
                "dataset": "text",
                "dataset_version": "v1",
                "split": "test",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    report = audit_datasets((path,), tmp_path / "audit")
    assert not report["structural_checks_passed"]
    assert report["findings"][0]["code"] == "missing_audio"


def test_cli_reports_structural_findings_with_exit_three(wav_factory, catalog, tmp_path, capsys):
    audio = wav_factory()
    path = catalog([entry(audio, "one", "train"), entry(audio, "two", "test")])
    assert (
        main(["dataset", "build", "--catalog", str(path), "--output", str(tmp_path / "out")]) == 3
    )
    assert json.loads(capsys.readouterr().out)["structural_checks_passed"] is False
    assert (tmp_path / "out" / "audit.json").exists()


def test_pcm_fingerprint_includes_channel_interpretation(wav_factory):
    mono = decode(wav_factory(name="mono.wav", frames=1600))
    stereo = decode(wav_factory(name="stereo.wav", frames=800, channels=2))
    assert mono.pcm == stereo.pcm
    assert pcm_sha256(mono) != pcm_sha256(stereo)


def test_audit_retains_duplicate_ids_to_report_them(wav_factory, catalog, tmp_path):
    build_dataset(catalog([entry(wav_factory())]), tmp_path / "bundle")
    manifest = tmp_path / "bundle" / "manifest.jsonl"
    original = manifest.read_text(encoding="utf-8")
    manifest.write_text(original + original, encoding="utf-8")
    report = audit_datasets((manifest,), tmp_path / "audit")
    assert report["sample_count"] == 2
    assert any(issue["code"] == "duplicate_sample_id" for issue in report["findings"])


def test_audit_detects_duration_mismatch(wav_factory, catalog, tmp_path):
    build_dataset(catalog([entry(wav_factory())]), tmp_path / "bundle")
    manifest = tmp_path / "bundle" / "manifest.jsonl"
    row = json.loads(manifest.read_text(encoding="utf-8"))
    row["audio"]["duration_seconds"] = 2.0
    manifest.write_text(json.dumps(row) + "\n", encoding="utf-8")
    report = audit_datasets((manifest,), tmp_path / "audit")
    assert any(issue["code"] == "audio_duration_mismatch" for issue in report["findings"])
    assert not report["samples"][0]["audio_verified"]


def test_combined_audit_limits_apply_across_manifests(wav_factory, catalog, tmp_path):
    path = wav_factory()
    build_dataset(catalog([entry(path)]), tmp_path / "one")
    build_dataset(catalog([entry(path)]), tmp_path / "two")
    with pytest.raises(EvaluationError, match="Combined manifests"):
        audit_datasets(
            (tmp_path / "one" / "manifest.jsonl", tmp_path / "two" / "manifest.jsonl"),
            tmp_path / "audit",
            DatasetLimits(max_samples=1),
        )
    assert not (tmp_path / "audit").exists()


def test_copy_change_cannot_publish_a_complete_manifest(
    wav_factory, catalog, tmp_path, monkeypatch
):
    from persianasr.evaluation import datasets

    source = wav_factory()
    path = catalog([entry(source)])
    original = datasets._duplicate_findings

    def mutate(records, limits):
        findings = original(records, limits)
        data = bytearray(source.read_bytes())
        data[-1] ^= 1
        source.write_bytes(data)
        return findings

    monkeypatch.setattr(datasets, "_duplicate_findings", mutate)
    with pytest.raises(EvaluationError, match="changed before copy"):
        build_dataset(path, tmp_path / "incomplete")
    assert not (tmp_path / "incomplete" / "manifest.jsonl").exists()
    assert not (tmp_path / "incomplete" / "audit.json").exists()


def test_cli_clean_build_audit_and_evaluate_are_compatible(tmp_path, capsys):
    examples = Path(__file__).resolve().parents[2] / "examples"
    bundle, audit, scores = tmp_path / "bundle", tmp_path / "audit", tmp_path / "scores"
    assert (
        main(
            [
                "dataset",
                "build",
                "--catalog",
                str(examples / "dataset-catalog.json"),
                "--output",
                str(bundle),
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["structural_checks_passed"]
    assert (
        main(
            [
                "dataset",
                "audit",
                "--manifests",
                str(bundle / "manifest.jsonl"),
                "--output",
                str(audit),
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["sample_count"] == 1
    assert (
        main(
            [
                "evaluate",
                "--manifest",
                str(bundle / "manifest.jsonl"),
                "--predictions",
                str(examples / "dataset-predictions.json"),
                "--output",
                str(scores),
                "--verify-audio",
                "--allow-synthetic",
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["not_a_model_benchmark"] is True
