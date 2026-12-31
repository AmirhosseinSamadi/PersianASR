"""Run supplementary native controls on the unchanged profile and previously authored sources."""

import argparse
import json
from pathlib import Path

from qualify_w3_5 import ROOT, digest, freeze, run_case, runtime_settings, write

WORKED = ROOT / "tests/fixtures/meeting-intelligence-v1.fa.json"
MINIMAL = {
    "id": "minimal-decision",
    "cohort": "development-control",
    "title": "آزمون مصنوعی W3.5 | یک مصوبه",
    "regions": ["تصویب شد گزارش داخلی بماند."],
    "gold": [
        {
            "id": "minimal-d1",
            "class": "decision",
            "state": "active",
            "meaning": "گزارش داخلی می‌ماند.",
            "regions": [1],
        }
    ],
    "constraints": [],
}


def controls():
    yield MINIMAL
    for number, example in enumerate(json.loads(WORKED.read_text(encoding="utf-8")), 1):
        source = example["source_snapshot"]["regions"]
        report = example["report"]
        yield {
            "id": f"w33-case-{number}",
            "cohort": "development-control",
            "title": f"آزمون مصنوعی W3.5 | نمونهٔ W3.3 شمارهٔ {number}",
            "regions": [region["text"].strip("\n") for region in source],
            "reference_region_ids": [region["id"] for region in source],
            "reference_w1_report": report,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    output = args.out.resolve()
    parent = (ROOT / "outputs").resolve()
    if not output.is_relative_to(parent) or output == parent:
        parser.error("Use a new control directory under the repository outputs/ directory")
    output.mkdir(parents=True)
    freeze(output)
    cases = tuple(controls())
    write(
        output / "control-references.json",
        {
            "harness_sha256": digest(Path(__file__)),
            "prior_worked_examples_sha256": digest(WORKED),
            "cases": cases,
        },
    )
    for case in cases:
        config, artifacts = runtime_settings()
        trace = run_case(output, case, config, artifacts, case["id"])
        if trace.get("harness_error") or trace.get("remaining_llama_processes"):
            break
        cycles = trace["runtime_cycles"]
        if not cycles or any(
            not cycle.get("ready")
            or not cycle.get("process_exited")
            or cycle.get("ram_pressure_latched")
            or (resource := cycle.get("resource_metrics") or {}).get(
                "minimum_system_available_bytes"
            )
            is None
            or resource["minimum_system_available_bytes"] < 2 * 1024**3
            or resource.get("peak_gpu_mib") is None
            or not 0 <= resource["peak_gpu_mib"] <= 3584
            for cycle in cycles
        ):
            break


if __name__ == "__main__":
    main()
