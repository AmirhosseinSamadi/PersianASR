"""Local dataset bundles and exact-duplicate audits. No inference or remote dataset access."""

import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator

from persianasr import __version__
from persianasr.audio import decode, pcm_sha256
from persianasr.audio.inspection import file_sha256
from persianasr.config import AudioLimits
from persianasr.errors import AudioError
from persianasr.evaluation.inputs import (
    AudioReference,
    EvaluationError,
    EvaluationLimits,
    ReferenceSample,
    read_bounded,
    read_reference_manifest,
    strict_json,
)
from persianasr.schemas import Contract
from persianasr.text import EVALUATION, normalize


class DatasetLimits(Contract):
    max_input_bytes: int = Field(default=10 * 1024 * 1024, gt=0)
    max_samples: int = Field(default=10000, gt=0)
    max_text_characters: int = Field(default=20000, gt=0)
    max_total_audio_bytes: int = Field(default=512 * 1024 * 1024, gt=0)
    max_findings: int = Field(default=10000, gt=0)
    audio: AudioLimits = AudioLimits()


class CatalogSample(Contract):
    sample_id: str = Field(min_length=1, max_length=128)
    audio_source: str = Field(min_length=1)
    reference: str
    split: str = Field(min_length=1)
    domain: str | None = None

    @field_validator("sample_id")
    @classmethod
    def identifier(cls, value: str) -> str:
        return ReferenceSample.single_line_identifier(value)

    @field_validator("audio_source")
    @classmethod
    def source_path(cls, value: str) -> str:
        return AudioReference.relative_source(value)


class DatasetCatalog(Contract):
    schema_version: Literal["1.0"] = "1.0"
    dataset: str = Field(min_length=1)
    dataset_version: str = Field(min_length=1)
    data_kind: Literal["recordings", "synthetic-fixture", "unknown"]
    license: str = Field(min_length=1)
    usage_basis: str = Field(min_length=1)
    samples: tuple[CatalogSample, ...]


class DatasetDescriptor(Contract):
    """Portable identity/provenance sidecar already emitted by build_dataset."""

    schema_version: Literal["1.0"] = "1.0"
    dataset: str = Field(min_length=1)
    dataset_version: str = Field(min_length=1)
    data_kind: Literal["recordings", "synthetic-fixture", "unknown"]
    license: str = Field(min_length=1)
    usage_basis: str = Field(min_length=1)
    declarations_verified: bool = False
    catalog_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    provenance: dict[str, str] = Field(default_factory=dict)


def load_benchmark_dataset(
    manifest: Path, descriptor: Path, limits: DatasetLimits
) -> tuple[tuple[ReferenceSample, ...], DatasetDescriptor, str, list[dict]]:
    """Reuse existing containment, audio-facts and duplicate-audit rules before inference."""
    if manifest.drive.startswith("\\\\") or descriptor.drive.startswith("\\\\"):
        raise EvaluationError("Benchmark manifests/descriptors must be local files")
    reader_limits = EvaluationLimits(
        max_input_bytes=limits.max_input_bytes,
        max_samples=limits.max_samples,
        max_text_characters=limits.max_text_characters,
    )
    samples, checksum = read_reference_manifest(manifest, reader_limits)
    data = DatasetDescriptor.model_validate_json(
        json.dumps(
            strict_json(read_bounded(descriptor, limits.max_input_bytes).decode("utf-8-sig"))
        )
    )
    if checksum != data.manifest_sha256:
        raise EvaluationError("Dataset descriptor manifest SHA256 mismatch")
    if any((s.dataset, s.dataset_version) != (data.dataset, data.dataset_version) for s in samples):
        raise EvaluationError("Manifest identity differs from the dataset descriptor")
    if len({s.split for s in samples}) != 1:
        raise EvaluationError("One benchmark must contain exactly one dataset split")
    root, records, total = manifest.resolve().parent, [], 0
    for index, sample in enumerate(samples):
        if sample.audio is None:
            raise EvaluationError(f"Benchmark sample {sample.sample_id} requires audio metadata")
        path = _contained(root, sample.audio.source)
        if path.suffix.lower() != ".wav":
            raise EvaluationError("Benchmark input must be prepared local PCM WAV")
        if total + path.stat().st_size > limits.max_total_audio_bytes:
            raise EvaluationError("Benchmark dataset exceeds its total audio-byte budget")
        facts = _audio_facts(path, limits.audio)
        total += facts["size_bytes"]
        if facts["sha256"] != sample.audio.sha256:
            raise EvaluationError(f"Audio checksum mismatch for {sample.sample_id}")
        if (
            abs(facts["duration_seconds"] - sample.audio.duration_seconds)
            > 1 / facts["sample_rate"]
        ):
            raise EvaluationError(f"Audio duration mismatch for {sample.sample_id}")
        records.append(
            {
                "sample_id": sample.sample_id,
                "record_index": index,
                "manifest_index": 0,
                "dataset": sample.dataset,
                "dataset_version": sample.dataset_version,
                "actual_sha256": facts["sha256"],
                "split": sample.split,
                **facts,
            }
        )
    findings = _duplicate_findings(records, limits)
    if any(f["severity"] == "error" for f in findings):
        raise EvaluationError("Benchmark dataset contains duplicate file/PCM audio")
    return samples, data, checksum, records


def _contained(root: Path, relative: str) -> Path:
    if root.drive.startswith("\\\\"):
        raise EvaluationError("Dataset roots must be local directories")
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()) or path.drive.startswith("\\\\"):
        raise EvaluationError("Resolved dataset audio path escapes its local source directory")
    return path


def _audio_facts(path: Path, limits: AudioLimits) -> dict:
    before = path.stat()
    decoded = decode(path, limits)
    checksum = file_sha256(path, limits.max_bytes)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise EvaluationError("Dataset source changed while being verified")
    info = decoded.metadata
    fingerprint = pcm_sha256(decoded)
    return {
        "sha256": checksum,
        "pcm_sha256": fingerprint,
        "duration_seconds": info.duration_seconds,
        "sample_rate": info.sample_rate,
        "channels": info.channels,
        "sample_width_bytes": info.sample_width_bytes,
        "frames": info.frames,
        "size_bytes": info.size_bytes,
    }


def _duplicate_findings(records: list[dict], limits: DatasetLimits) -> list[dict]:
    findings = []
    keys = (
        ("duplicate_sample_id", "sample_id", "error"),
        ("duplicate_file", "actual_sha256", "error"),
        ("duplicate_pcm", "pcm_sha256", "error"),
        ("repeated_reference", "normalized_reference", "warning"),
    )
    for code, field, severity in keys:
        groups = defaultdict(list)
        for row in records:
            if row.get(field) is not None and row.get(field) != "":
                groups[row[field]].append(row)
        for value, members in groups.items():
            if len(members) < 2:
                continue
            if code == "duplicate_pcm" and len({row["actual_sha256"] for row in members}) == 1:
                continue  # Identical file bytes already reported; avoid redundant issues.
            cross_split = len({row["split"] for row in members}) > 1
            if code == "repeated_reference" and not cross_split:
                continue  # Common text within one split is not an error by itself.
            findings.append(
                {
                    "code": code,
                    "severity": severity,
                    "cross_split": cross_split,
                    "matched_value": value,
                    "members": [
                        {
                            key: row[key]
                            for key in (
                                "manifest_index",
                                "record_index",
                                "sample_id",
                                "dataset",
                                "dataset_version",
                                "split",
                            )
                        }
                        for row in members
                    ],
                }
            )
            if len(findings) > limits.max_findings:
                raise EvaluationError("Dataset findings exceed the configured limit")
    return findings


def _report(
    records: list[dict], findings: list[dict], inputs: list[dict], limits: DatasetLimits
) -> dict:
    errors = sum(issue["severity"] == "error" for issue in findings)
    warnings = len(findings) - errors
    return {
        "schema_version": "1.0",
        "report_kind": "local_dataset_audit",
        "persianasr_version": __version__,
        "structural_checks_passed": errors == 0,
        "sample_count": len(records),
        "error_count": errors,
        "warning_count": warnings,
        "speech_references_verified": False,
        "training_leakage_excluded": False,
        "license_and_usage_declarations_verified": False,
        "inputs": inputs,
        "samples": records,
        "findings": findings,
        "reference_normalization": EVALUATION.model_dump(mode="json"),
        "limits": limits.model_dump(mode="json"),
        "pcm_fingerprint_version": "persianasr-pcm-v1",
        "limitations": [
            "Checks establish file/PCM identity, not spoken content, consent or license rights.",
            "PCM hashes include rate/channels/width; resampling or re-encoding may evade them.",
            "Repeated text across splits requires review, not a finding of copied audio.",
            "Unseen training data and near-duplicate acoustics were not investigated.",
        ],
    }


def _render_report(report: dict) -> str:
    return (
        "# Local dataset audit\n\n"
        f"Samples: {report['sample_count']}  \n"
        f"Structural checks passed: {report['structural_checks_passed']}  \n"
        f"Error findings: {report['error_count']}; warnings: {report['warning_count']}.\n\n"
        "No model ran. Spoken content, usage rights and freedom from training leakage "
        "are not certified by this report.\n\n"
        "Detailed findings and exact members are in audit.json. "
        "File-byte duplicates and PCM-identical files with different headers are separate checks. "
        "Cross-split repeated normalized text is a review warning.\n"
    )


def _publish_audit(report: dict, output: Path) -> None:
    with (output / "audit.json").open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    with (output / "REPORT.md").open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(_render_report(report))


def _new_output(output: Path) -> None:
    if output.exists() or output.is_symlink():
        raise EvaluationError("Dataset output directory already exists; choose a new directory")


def build_dataset(catalog_path: Path, output: Path, limits: DatasetLimits | None = None) -> dict:
    limits = limits or DatasetLimits()
    _new_output(output)
    if catalog_path.drive.startswith("\\\\"):
        raise EvaluationError("Catalog must be a local file")
    data = read_bounded(catalog_path, limits.max_input_bytes)
    catalog = DatasetCatalog.model_validate_json(
        json.dumps(strict_json(data.decode("utf-8-sig")), allow_nan=False)
    )
    if not catalog.samples or len(catalog.samples) > limits.max_samples:
        raise EvaluationError("Catalog must have a nonempty, bounded sample list")
    ids = [sample.sample_id for sample in catalog.samples]
    if len(set(ids)) != len(ids):
        raise EvaluationError("Catalog sample IDs must be unique")
    root = catalog_path.resolve().parent
    total_bytes = 0
    references, records, sources = [], [], []
    for index, sample in enumerate(catalog.samples):
        if len(sample.reference) > limits.max_text_characters:
            raise EvaluationError("Catalog reference exceeds text-length limit")
        path = _contained(root, sample.audio_source)
        if total_bytes + path.stat().st_size > limits.max_total_audio_bytes:
            raise EvaluationError("Dataset exceeds total audio-byte limit")
        facts = _audio_facts(path, limits.audio)
        total_bytes += facts["size_bytes"]
        if total_bytes > limits.max_total_audio_bytes:
            raise EvaluationError("Dataset exceeds total audio-byte limit")
        destination = f"audio/{index:06d}-{facts['sha256'][:12]}.wav"
        reference = ReferenceSample(
            sample_id=sample.sample_id,
            reference=sample.reference,
            dataset=catalog.dataset,
            dataset_version=catalog.dataset_version,
            split=sample.split,
            domain=sample.domain,
            audio=AudioReference(
                source=destination,
                sha256=facts["sha256"],
                duration_seconds=facts["duration_seconds"],
            ),
        )
        references.append(reference)
        records.append(
            {
                "manifest_index": 0,
                "record_index": index,
                "sample_id": sample.sample_id,
                "dataset": catalog.dataset,
                "dataset_version": catalog.dataset_version,
                "split": sample.split,
                "domain": sample.domain,
                "source": destination,
                "original_relative_source": sample.audio_source,
                "normalized_reference": normalize(sample.reference, EVALUATION),
                "audio_verified": True,
                "actual_sha256": facts["sha256"],
                **facts,
            }
        )
        sources.append(path)
    findings = _duplicate_findings(records, limits)
    catalog_checksum = hashlib.sha256(data).hexdigest()
    report = _report(
        records,
        findings,
        [{"catalog_sha256": catalog_checksum, "file_name": catalog_path.name}],
        limits,
    )
    manifest = "".join(sample.model_dump_json() + "\n" for sample in references)
    descriptor = {
        "schema_version": "1.0",
        "dataset": catalog.dataset,
        "dataset_version": catalog.dataset_version,
        "data_kind": catalog.data_kind,
        "license": catalog.license,
        "usage_basis": catalog.usage_basis,
        "declarations_verified": False,
        "catalog_sha256": catalog_checksum,
        "manifest_sha256": hashlib.sha256(manifest.encode("utf-8")).hexdigest(),
    }
    output.mkdir(parents=True, exist_ok=False)
    (output / "audio").mkdir()
    for source, reference in zip(sources, references, strict=True):
        destination = output / reference.audio.source
        checksum = hashlib.sha256()
        size = 0
        with source.open("rb") as reader, destination.open("xb") as writer:
            for block in iter(lambda: reader.read(1024 * 1024), b""):
                size += len(block)
                if size > limits.audio.max_bytes:
                    raise EvaluationError("Audio source grew while copying; bundle incomplete")
                checksum.update(block)
                writer.write(block)
        if checksum.hexdigest() != reference.audio.sha256:
            raise EvaluationError("Audio source changed before copy completed; bundle incomplete")
    with (output / "manifest.jsonl").open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(manifest)
    with (output / "dataset.json").open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(descriptor, ensure_ascii=False, indent=2) + "\n")
    _publish_audit(report, output)
    return report


def audit_datasets(
    manifests: tuple[Path, ...], output: Path, limits: DatasetLimits | None = None
) -> dict:
    """Inspect local manifests together, keeping invalid audio as explicit findings."""
    limits = limits or DatasetLimits()
    _new_output(output)
    if not manifests:
        raise EvaluationError("Supply at least one reference manifest")
    reader_limits = EvaluationLimits(
        max_input_bytes=limits.max_input_bytes,
        max_samples=limits.max_samples,
        max_text_characters=limits.max_text_characters,
    )
    records, findings, input_descriptors = [], [], []
    total_bytes = 0
    for manifest_index, manifest in enumerate(manifests):
        if manifest.drive.startswith("\\\\"):
            raise EvaluationError("Audit manifests must be local files")
        samples, checksum = read_reference_manifest(manifest, reader_limits, allow_duplicates=True)
        if len(records) + len(samples) > limits.max_samples:
            raise EvaluationError("Combined manifests exceed the configured sample limit")
        input_descriptors.append(
            {"manifest_index": manifest_index, "file_name": manifest.name, "sha256": checksum}
        )
        root = manifest.resolve().parent
        for record_index, sample in enumerate(samples):
            row = {
                "manifest_index": manifest_index,
                "record_index": record_index,
                "sample_id": sample.sample_id,
                "dataset": sample.dataset,
                "dataset_version": sample.dataset_version,
                "split": sample.split,
                "domain": sample.domain,
                "normalized_reference": normalize(sample.reference, EVALUATION),
                "source": sample.audio.source if sample.audio else None,
                "declared_sha256": sample.audio.sha256 if sample.audio else None,
                "audio_verified": False,
            }
            records.append(row)

            def issue(
                code: str,
                message: str,
                manifest_id=manifest_index,
                record_id=record_index,
                sample_id=sample.sample_id,
            ) -> None:
                findings.append(
                    {
                        "severity": "error",
                        "code": code,
                        "message": message,
                        "manifest_index": manifest_id,
                        "record_index": record_id,
                        "sample_id": sample_id,
                    }
                )
                if len(findings) > limits.max_findings:
                    raise EvaluationError("Dataset findings exceed the configured limit")

            if sample.audio is None:
                issue("missing_audio", "The record has no audio metadata")
                continue
            try:
                path = _contained(root, sample.audio.source)
                if total_bytes + path.stat().st_size > limits.max_total_audio_bytes:
                    raise EvaluationError("Combined audio exceeds the configured byte limit")
                facts = _audio_facts(path, limits.audio)
                total_bytes += facts["size_bytes"]
                if total_bytes > limits.max_total_audio_bytes:
                    raise EvaluationError("Combined audio exceeds the configured byte limit")
            except EvaluationError:
                raise  # Resource/containment/source-stability failures abort the operation.
            except (OSError, AudioError) as exc:
                issue("audio_unreadable", str(exc))
                continue
            row.update(facts)
            row["actual_sha256"] = facts["sha256"]
            matches = True
            if facts["sha256"] != sample.audio.sha256:
                issue("audio_hash_mismatch", "Actual bytes differ from the declared SHA-256")
                matches = False
            if (
                abs(facts["duration_seconds"] - sample.audio.duration_seconds)
                > 1 / facts["sample_rate"]
            ):
                issue("audio_duration_mismatch", "Actual duration differs by more than one sample")
                matches = False
            row["audio_verified"] = matches
    findings.extend(_duplicate_findings(records, limits))
    if len(findings) > limits.max_findings:
        raise EvaluationError("Dataset findings exceed the configured limit")
    report = _report(records, findings, input_descriptors, limits)
    output.mkdir(parents=True, exist_ok=False)
    _publish_audit(report, output)
    return report
