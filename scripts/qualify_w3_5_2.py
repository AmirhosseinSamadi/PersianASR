"""Reproduce the W3.5.2 controlled semantic comparison on the installed model."""

import argparse
import json
from pathlib import Path
from unittest.mock import patch

import qualify_w3_5 as harness
import qualify_w3_5_1 as compact_runner

FIXTURE = harness.ROOT / "tests/fixtures/meeting-w3-5-2-fresh.fa.json"
POLICIES = {"a": "off", "b": "rules", "c": "verify", "d": "reconcile", "d1": "focused"}


def cases():
    development = compact_runner.read(compact_runner.FIXTURE)["cases"]
    for case in development:
        case["cohort"] = "development"
        case["title"] = case["title"].replace("W3.5.1", "W3.5.2")
        if case["id"] == "negative-condition":
            case["conditional_only_slots"] = [1, 2]
    return {case["id"]: case for case in (*development, *compact_runner.read(FIXTURE)["cases"])}


def freeze(output):
    files = (
        FIXTURE,
        Path(__file__).resolve(),
        Path(harness.__file__).resolve(),
        Path(compact_runner.__file__).resolve(),
        compact_runner.FIXTURE,
        harness.PROFILE,
        *(
            harness.ROOT / "src/persianasr" / name
            for name in (*harness.ENGINE, "meeting_compact.py", "meeting_semantics.py")
        ),
    )
    manifest = {path.relative_to(harness.ROOT).as_posix(): harness.digest(path) for path in files}
    path = output / "freeze.json"
    if path.exists():
        if compact_runner.read(path) != manifest:
            raise RuntimeError("Frozen experiment files changed. Select a fresh output directory.")
    else:
        harness.write(path, manifest)


def assess(directory, case, trace):
    # The existing scorer verifies literal expected qualifiers. Unknown values use a strict check.
    adjusted = {
        **case,
        "gold": [
            {
                key: value
                for key, value in item.items()
                if value is not None or key not in {"owner", "deadline"}
            }
            for item in case["gold"]
        ],
    }
    result = compact_runner.score(directory, adjusted)
    findings = result["actual_findings"]
    keys = {(item["slot"], item["kind"], item["state"]): item for item in case["gold"]}
    report = compact_runner.read(directory / "w2-read.json")["report"]
    source = compact_runner.read(directory / "snapshot.json")
    slots = {region["id"]: index for index, region in enumerate(source["regions"], 1)}
    problems = result["problems"]
    claims = [(fact["slot"], fact["kind"], fact["state"]) for fact in findings]
    for fact, key in zip(findings, claims, strict=True):
        for field in ("owner", "deadline"):
            expected = keys.get(key, {})
            if field in expected and expected[field] is None and fact[field] is not None:
                problems.append(f"Expected unknown {field} for {key}")
    critical = [
        fact["slot"]
        for fact in findings
        if fact["slot"] in case.get("conditional_only_slots", [])
        and fact["kind"].endswith("_decision")
        and fact["state"] == "active"
    ]
    abstained = (
        {
            slots[region_id]
            for item in report["quality"]["abstentions"]
            for region_id in item["region_ids"]
        }
        if report
        else set()
    )
    if set(case.get("abstain_slots", [])) - abstained:
        problems.append("Expected visible uncertainty was absent")
    if critical:
        problems.append(f"Critical unconditional promotion in slots {critical}")
    result.update(
        {
            "critical_conditional_to_unconditional": critical,
            "abstained_slots": sorted(abstained),
            "cohort": case["cohort"],
            "verdict": "PASS" if not problems else "FAIL",
            "native_calls": len(trace["completions"]),
            "input_tokens": [item.get("tokens_evaluated") for item in trace["completions"]],
            "output_tokens": [item.get("tokens_predicted") for item in trace["completions"]],
            "worker_seconds": trace.get("total_worker_seconds"),
        }
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--approach", choices=POLICIES, required=True)
    parser.add_argument("--case", required=True)
    args = parser.parse_args()
    output = args.out.resolve()
    parent = (harness.ROOT / "outputs").resolve()
    if not output.is_relative_to(parent) or output == parent:
        parser.error("Use an isolated run directory under outputs/")
    fixtures = cases()
    if args.case not in fixtures:
        parser.error("Unknown frozen case")
    case = fixtures[args.case]
    output.mkdir(parents=True, exist_ok=True)
    freeze(output)
    config, artifacts = harness.runtime_settings()
    config = config.model_copy(
        update={
            "canonical_extraction": "compact_receipts",
            "semantic_verification": POLICIES[args.approach],
        }
    )
    name = f"{args.approach}-{args.case}"
    with patch.object(
        harness, "observing_native", compact_runner.observe(harness.observing_native)
    ):
        trace = harness.run_case(output, case, config, artifacts, name)
    cycles = trace["runtime_cycles"]
    if (
        not cycles
        or trace.get("remaining_llama_processes")
        or any(
            not cycle.get("ready")
            or not cycle.get("process_exited")
            or (cycle.get("resource_metrics", {}).get("minimum_system_available_bytes") or 0)
            < 2 * 1024**3
            or not 0 <= (cycle.get("resource_metrics", {}).get("peak_gpu_mib") or -1) <= 3584
            for cycle in cycles
        )
    ):
        raise SystemExit("Resource safety or cleanup was not confirmed. Stop the series.")
    directory = output / name
    result = assess(directory, case, trace)
    harness.write(directory / "assessment.json", result)
    print(json.dumps({key: value for key, value in result.items() if key != "actual_findings"}))


if __name__ == "__main__":
    main()
