"""Offline text evaluation. Supplied predictions/timings are never certified as measured ASR."""

import csv
import io
import json
import platform
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from persianasr import __version__
from persianasr.evaluation import ErrorCounts, aggregate, cer, rtf, wer
from persianasr.evaluation.alignment import align_errors
from persianasr.evaluation.inputs import (
    EvaluationError,
    EvaluationLimits,
    LoadedInputs,
    load_inputs,
)
from persianasr.text import EVALUATION, NormalizationPolicy, normalize


def _json(value) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def _csv(rows: list[dict], columns: tuple[str, ...]) -> str:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        safe = {}
        for key in columns:
            value = row.get(key)
            # CSV is intended for human inspection too; quoting alone does not stop formulas.
            if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
                value = "'" + value
            safe[key] = value
        writer.writerow(safe)
    return stream.getvalue()


def _counts_for(rows: list[dict], view: str) -> dict:
    result = {}
    for metric in ("wer", "cer"):
        counts = [
            ErrorCounts(
                **{
                    key: row[view][metric][key]
                    for key in (
                        "substitutions",
                        "deletions",
                        "insertions",
                        "reference_units",
                    )
                }
            )
            for row in rows
        ]
        result[metric] = aggregate(counts).as_dict()
    return result


def _timing_summary(inputs: LoadedInputs) -> dict:
    refs = {sample.sample_id: sample for sample in inputs.references}
    summary = {"source": "supplied-unverified", "measured_by_this_tool": False}
    for field in ("inference_seconds", "end_to_end_seconds"):
        timed = [
            (getattr(prediction, field), refs[prediction.sample_id].audio.duration_seconds)
            for prediction in inputs.batch.predictions
            if getattr(prediction, field) is not None
        ]
        summary[field] = {
            "timed_samples": len(timed),
            "total_seconds": sum(seconds for seconds, _ in timed) if timed else None,
            "audio_seconds": sum(duration for _, duration in timed) if timed else None,
            "rtf": rtf(sum(seconds for seconds, _ in timed), sum(duration for _, duration in timed))
            if timed
            else None,
        }
    return summary


def build_report(
    inputs: LoadedInputs,
    *,
    policy: NormalizationPolicy = EVALUATION,
    limits: EvaluationLimits | None = None,
) -> dict:
    limits = limits or EvaluationLimits()
    predictions = {prediction.sample_id: prediction for prediction in inputs.batch.predictions}
    rows, errors = [], []
    used_cells = 0
    confusion = {view: Counter() for view in ("raw", "normalized")}
    for sample in inputs.references:
        prediction = predictions[sample.sample_id]
        views = {
            "raw": (sample.reference, prediction.raw_text),
            "normalized": (
                normalize(sample.reference, policy),
                normalize(prediction.raw_text, policy),
            ),
        }
        row = {
            "sample_id": sample.sample_id,
            "dataset": sample.dataset,
            "dataset_version": sample.dataset_version,
            "split": sample.split,
            "domain": sample.domain,
            "reference": sample.reference,
            "prediction": prediction.raw_text,
            "normalized_reference": views["normalized"][0],
            "normalized_prediction": views["normalized"][1],
            "declared_audio_seconds": sample.audio.duration_seconds if sample.audio else None,
            "supplied_inference_seconds": prediction.inference_seconds,
            "supplied_end_to_end_seconds": prediction.end_to_end_seconds,
        }
        for view, (reference, predicted) in views.items():
            if max(len(reference), len(predicted)) > limits.max_text_characters:
                raise EvaluationError("Normalized text exceeds the configured length limit")
            word_cells = (len(reference.split()) + 1) * (len(predicted.split()) + 1)
            char_cells = (len(reference) + 1) * (len(predicted) + 1)
            if max(word_cells, char_cells) > limits.max_edit_cells:
                raise EvaluationError(f"Edit-cell budget exceeded for sample {sample.sample_id}")
            used_cells += word_cells + char_cells
            if used_cells > limits.max_total_edit_cells:
                raise EvaluationError("Total evaluation edit-cell budget exceeded")
            row[view] = {
                "wer": wer(reference, predicted).as_dict(),
                "cer": cer(reference, predicted).as_dict(),
            }
            for edit in align_errors(reference.split(), predicted.split(), limits.max_edit_cells):
                if len(errors) >= limits.max_word_errors:
                    raise EvaluationError("Word-error report exceeds the configured record limit")
                errors.append({"sample_id": sample.sample_id, "view": view, **edit.as_dict()})
                confusion[view][(edit.operation, edit.reference, edit.prediction)] += 1
        rows.append(row)
    groups = {}
    for row in rows:
        key = (row["dataset"], row["dataset_version"], row["split"], row["domain"])
        groups.setdefault(key, []).append(row)
    group_reports = [
        {
            "dataset": key[0],
            "dataset_version": key[1],
            "split": key[2],
            "domain": key[3],
            "sample_count": len(group_rows),
            **{view: _counts_for(group_rows, view) for view in ("raw", "normalized")},
        }
        for key, group_rows in groups.items()
    ]
    return {
        "report_schema_version": "1.0",
        "report_kind": "offline_text_evaluation",
        "not_a_model_benchmark": True,
        "source_kind": inputs.batch.source_kind,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sample_count": len(rows),
        "audio_verified": inputs.audio_verified,
        "input_hashes": {
            "manifest_sha256": inputs.manifest_sha256,
            "predictions_sha256": inputs.predictions_sha256,
        },
        "evaluator": {
            "persianasr_version": __version__,
            "python": platform.python_version(),
            "os": platform.platform(),
        },
        "provenance": inputs.batch.model_dump(mode="json", exclude={"predictions"}),
        "normalization_policy": policy.model_dump(mode="json"),
        "metric_definitions": {
            "rates": "fractions; corpus sum(errors)/sum(reference_units)",
            "cer_units": "Unicode code points, including whitespace and ZWNJ",
            "empty_reference": "empty/empty=0; insertions with zero reference units=null",
            "alignment": "word errors; zero-based indices; ties: substitution, deletion, insertion",
        },
        "warnings": [
            "No model was run; supplied model metadata, predictions and timings are unverified.",
            "Audio verification checks file identity and duration, not spoken content.",
            "CSV formula-like text is prefixed with an apostrophe; JSON retains original text.",
        ],
        "aggregate": {view: _counts_for(rows, view) for view in ("raw", "normalized")},
        "empty_references": {
            view: sum(row[view]["wer"]["reference_units"] == 0 for row in rows)
            for view in ("raw", "normalized")
        },
        "timing": _timing_summary(inputs),
        "groups": group_reports,
        "samples": rows,
        "word_errors": errors,
        "confusions": {
            view: [
                {"operation": key[0], "reference": key[1], "prediction": key[2], "count": count}
                for key, count in confusion[view].most_common()
            ]
            for view in ("raw", "normalized")
        },
    }


def write_report(report: dict, output: Path) -> tuple[Path, ...]:
    if output.exists() or output.is_symlink():
        raise EvaluationError("Report output directory already exists; choose a new directory")
    source_kind = report["source_kind"]
    summary = {key: value for key, value in report.items() if key not in ("samples", "word_errors")}
    sample_rows = []
    for sample in report["samples"]:
        row = {
            "source_kind": source_kind,
            **{key: value for key, value in sample.items() if key not in ("raw", "normalized")},
        }
        for view in ("raw", "normalized"):
            for metric in ("wer", "cer"):
                for key, value in sample[view][metric].items():
                    row[f"{view}_{metric}_{key}"] = value
        sample_rows.append(row)
    error_rows = [{"source_kind": source_kind, **error} for error in report["word_errors"]]
    sample_columns = tuple(sample_rows[0])
    error_columns = (
        "source_kind",
        "sample_id",
        "view",
        "operation",
        "reference_index",
        "prediction_index",
        "reference",
        "prediction",
    )
    metric_lines = [
        "# Offline text evaluation\n\n",
        f"Source kind: **{source_kind}**. No inference was executed in this report.\n\n",
        "Synthetic fixtures test the software; external predictions remain unverified.\n\n",
        f"Samples: {report['sample_count']}. Rates below are fractions, not percentages.\n\n",
        "| View | Metric | Substitutions | Deletions | Insertions | Reference units | Rate |\n",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |\n",
    ]
    for view in ("raw", "normalized"):
        for metric in ("wer", "cer"):
            counts = report["aggregate"][view][metric]
            rate = "undefined" if counts["rate"] is None else f"{counts['rate']:.6f}"
            metric_lines.append(
                f"| {view} | {metric.upper()} | {counts['substitutions']} | "
                f"{counts['deletions']} | {counts['insertions']} | "
                f"{counts['reference_units']} | {rate} |\n"
            )
    metric_lines.append(
        "\nRaw references and predictions are preserved in samples.jsonl. "
        "Normalization settings, input SHA-256 hashes, groups and confusion counts "
        "are recorded in summary.json. Word-level errors are in word_errors.jsonl/CSV.\n\n"
        "Missing timing values remain null. Supplied timings are not measured by this tool. "
        "CSV formula-like strings are escaped; JSON preserves the original text.\n"
    )
    contents = {
        "REPORT.md": "".join(metric_lines),
        "summary.json": _json(summary),
        "samples.jsonl": "".join(
            json.dumps({"source_kind": source_kind, **row}, ensure_ascii=False, allow_nan=False)
            + "\n"
            for row in report["samples"]
        ),
        "samples.csv": _csv(sample_rows, sample_columns),
        "word_errors.jsonl": "".join(
            json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n" for row in error_rows
        ),
        "word_errors.csv": _csv(error_rows, error_columns),
        "README.txt": (
            "OFFLINE TEXT EVALUATION — NOT A VERIFIED MODEL BENCHMARK\n"
            f"Source kind: {source_kind}\nNo inference was executed. "
            "Synthetic examples do not measure ASR accuracy.\n"
            "Input hashes, normalization, counts and supplied provenance are in summary.json.\n"
            "Raw text is preserved in JSON. CSV cells resembling formulas are escaped.\n"
            "Output directories are exclusive; filesystem failures can leave partial output.\n"
        ),
    }
    output.mkdir(parents=True, exist_ok=False)
    paths = []
    for filename, content in contents.items():
        path = output / filename
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
        paths.append(path)
    return tuple(paths)


def evaluate(
    manifest: Path,
    predictions: Path,
    output: Path,
    *,
    allow_synthetic: bool = False,
    verify_audio: bool = False,
    policy: NormalizationPolicy = EVALUATION,
    limits: EvaluationLimits | None = None,
) -> tuple[dict, tuple[Path, ...]]:
    if output.exists() or output.is_symlink():
        raise EvaluationError("Report output directory already exists; choose a new directory")
    inputs = load_inputs(
        manifest,
        predictions,
        allow_synthetic=allow_synthetic,
        verify_audio=verify_audio,
        limits=limits,
    )
    report = build_report(inputs, policy=policy, limits=limits)
    return report, write_report(report, output)
