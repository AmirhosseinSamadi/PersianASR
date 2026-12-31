"""Run native W3.7 paired trials in isolated synthetic Studio state."""

import argparse
import json
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

import assess_w3_5_r as assessment
import qualify_w3_5 as harness
import qualify_w3_5_3 as previous
import qualify_w3_5_r as logging
import w3_7_experimental as experiment
from qualify_w3_5_1 import read

from persianasr import meeting_compact, meeting_inference
from persianasr.meeting_intelligence_history import IntelligenceRecord

ROOT = harness.ROOT
PAST = ROOT / "outputs/w3_5_3-2026-12-02-qualification/freeze.json"
FIXTURES = ROOT / "tests/fixtures"
DEV = (
    "l1-qa-access",
    "l1-paper-archive",
    "market",
    "orchard",
    "wayfinding",
    "dev-names",
    "dev-context",
    "dev-prior-b",
    "negative-change-conflict",
)
BASE = previous.MODES["values"]
RULES = {
    "dev_selection": {
        "min_decision_precision_gain_absolute": 0.15,
        "min_decision_and_action_recall_each": 0.70,
        "no_regression": ["decision_recall", "action_recall", "delivery"],
        "max_unsupported_active_decisions": 0,
        "max_unsupported_owners": 0,
        "max_invalid_evidence": 0,
        "rank_ties": ["decision_recall", "action_recall", "fewer_calls", "latency"],
    },
    "fresh_gate": {
        "min_cases": 8,
        "one_attempt_each": True,
        "delivery": 1.0,
        "min_precision_recall_decisions_actions_each": 0.90,
        "max_critical_unsupported_owner_or_invalid_evidence": 0,
    },
    "scores": "W3.5-R slot, state and kind with additional exact literal and stage diagnostics",
}


def build_cases(fresh):
    base = {**previous.load(False), **previous.load(True)}
    for raw_case in read(FIXTURES / "meeting-w3-5-1.fa.json")["cases"]:
        case = json.loads(json.dumps(raw_case))
        if case["id"] != "negative-change-conflict":
            continue
        references = []
        for item in case["gold"]:
            slot = item.pop("slot")
            item["id"] = f"{case['id']}-{slot}"
            item["regions"] = item.pop("support", [slot])
            if target := item.pop("relates_to", None):
                item["relation"] = f"{case['id']}-{target}"
            references.append(item)
        case["gold"] = references
        case["guards"] = [{"code": "superseded_current", "slots": [1]}]
        base[case["id"]] = case
    files = sorted((FIXTURES / "meeting-w3-7").glob("fresh-*.fa.json"))
    cases = [read(file) for file in files] if fresh else [base[case] for case in DEV]
    if fresh and len(cases) < RULES["fresh_gate"]["min_cases"]:
        raise ValueError("A fresh phase requires at least eight independent synthetic fixtures")
    return {
        case["id"]: {
            **case,
            "level": 1,
            "variant": "fresh" if fresh else "previously-observed",
            "cohort": "w3-7-fresh" if fresh else "w3-7-paired-development",
            "word_count": len(" ".join(case["regions"]).split()),
            "source_region_ids": [f"R{n:02}" for n in range(1, len(case["regions"]) + 1)],
        }
        for case in cases
    }


def freeze(root, cases, fresh, mode, cycle):
    original = read(PAST)
    if original["modes"]["values"] != BASE:
        raise ValueError("W3.5.3 baseline settings differ")
    production = {
        path: value
        for path, value in original["sha256"].items()
        if path.startswith("src/") or path.startswith("configs/")
    }
    if any(harness.digest(ROOT / path) != digest for path, digest in production.items()):
        raise ValueError("W3.5.3 production sources or profile differ")
    extra = [
        Path(__file__),
        Path(experiment.__file__),
        Path(assessment.__file__),
        ROOT / "scripts/qualify_w3_5.py",
        ROOT / "scripts/qualify_w3_5_1.py",
        ROOT / "scripts/qualify_w3_5_3.py",
        ROOT / "scripts/qualify_w3_5_r.py",
        ROOT / "scripts/prepare_w3_5_r_review.py",
        PAST,
        *sorted((FIXTURES / "meeting-w3-7").glob("*.json")),
    ]
    manifest = {
        "phase": "fresh" if fresh else "development",
        "mode": mode,
        "cycle": cycle,
        "config": BASE,
        "rules": RULES,
        "production_sha256": production,
        "experiment_sha256": {
            path.resolve().relative_to(ROOT).as_posix(): harness.digest(path) for path in extra
        },
        "cases_sha256": logging.digest_text(json.dumps(cases, ensure_ascii=False, sort_keys=True)),
    }
    if (root / "freeze.json").exists():
        if read(root / "freeze.json") != manifest or read(root / "cases.json") != cases:
            raise RuntimeError("Frozen experiment inputs differ")
    else:
        harness.write(root / "freeze.json", manifest)
        harness.write(root / "cases.json", cases)


def adapted_trace(trace):
    prompts = {item["prompt_sha256"]: item["payload"] for item in trace["prompt_events"]}
    observed, dependencies = [], []
    for request, reply in zip(trace["native_requests"], trace["completions"], strict=True):
        body = prompts[logging.digest_text(request["request"]["prompt"])]
        row = {
            "pass": body["pass"],
            "input_tokens": reply["tokens_evaluated"],
            "generated_tokens": reply["tokens_predicted"],
            "generation_wall_seconds": reply["wall_seconds"],
            "eos_reason": reply["stop_type"],
            "response_json": logging.response_json(reply),
            "input": body,
            "batch": 1,
        }
        (dependencies if body["pass"] == "dependencies" else observed).append(row)
    return {"observed_batches": observed, "verification": dependencies}


def stage_attribution(trace, chunks, result, case, report):
    metrics = trace["provider_metrics"]
    experimental = metrics.get("w3_7")
    if experimental is None:
        proposed = [
            {
                "slot": receipt["i"],
                "kind": meeting_compact.KINDS[fact["k"]][0],
                "state": meeting_compact.KINDS[fact["k"]][1],
            }
            for batch in chunks["observed_batches"]
            for receipt in (batch.get("response_json") or {}).get("r", [])
            for fact in receipt["f"]
        ]
        offered = None
    else:
        slots = {unit: slot for unit, slot, _ in experimental["units"]}
        offered = {
            (slots[int(unit)], experiment.GROUP[kind] + "s")
            for unit, kinds in experimental["candidate_types"].items()
            for kind in kinds
        }
        proposed = [
            {
                "slot": slots[int(unit)],
                "kind": meeting_compact.KINDS[kind][0],
                "state": meeting_compact.KINDS[kind][1],
            }
            for unit, kinds in experimental.get("classified", {}).items()
            for kind in kinds
        ]
    stages = []
    actual = (report or {}).get("facts", [])
    for item in case["gold"]:
        if item.get("non_finding") or item.get("optional"):
            continue
        slot = item["regions"][0]
        group = assessment.group(item)
        candidates = [p for p in proposed if p["slot"] == slot]
        typed = any(assessment.group(p) == group for p in candidates)
        exact = any((p["kind"], p["state"]) == (item["kind"], item["state"]) for p in candidates)
        match = result["matched"].get(item["id"])
        if match:
            effect = (
                "matched"
                if item["id"] in result["provisionally_supported_reference_ids"]
                else "qualifier_or_support_loss"
            )
        elif offered is not None and (slot, group) not in offered:
            effect = "candidate_detection"
        elif not candidates:
            effect = "no_positive_screen" if offered is not None else "detection_or_classification"
        elif not typed:
            effect = "semantic_type"
        elif item.get("relation") or "condition" in item or item["state"] == "superseded":
            effect = "status_or_dependency"
        elif not exact:
            effect = "status"
        elif metrics.get("conversion") == "failed":
            effect = "canonical_conversion"
        elif report is None:
            effect = "report_unavailable"
        else:
            effect = "reconciliation"
        stages.append(
            {
                "reference": item["id"],
                "offered": None if offered is None else (slot, group) in offered,
                "typed": typed,
                "state_exact_before_reconciliation": exact,
                "stage": effect,
            }
        )
    extras = [
        {"fact": fact["id"], "slot": assessment.primary(fact), "evidence": fact["evidence"]}
        for fact in actual
        if fact["kind"].endswith("_decision")
        and fact["state"] == "active"
        and fact["id"] not in result["matched"].values()
    ]
    return {
        "references": stages,
        "pre_reconciliation_predictions": proposed,
        "unsupported_active_candidates": extras,
        "canonical": metrics["conversion"],
        "terminal": trace["terminal"]["status"],
        "native_error": trace.get("inference_error"),
    }


def verify_resource(trace):
    if (
        trace.get("remaining_llama_processes")
        or not trace["runtime_cycles"]
        or any(
            not (cycle.get("ready") and cycle.get("process_exited"))
            or cycle["resource_metrics"]["minimum_system_available_bytes"] < 2 * 1024**3
            or not 0 <= cycle["resource_metrics"]["peak_gpu_mib"] <= 3584
            or cycle["active_asr_job"]
            or cycle["registry_loaded"]
            for cycle in trace["runtime_cycles"]
        )
    ):
        raise SystemExit("Resource safety or cleanup unverified. Stop the series.")


def run(root, case, mode, label, config, artifacts, cycle):
    redirect = (
        nullcontext()
        if mode == "a"
        else patch.object(meeting_inference, "_extract", experiment.adapter(mode, cycle))
    )
    destination = root / f"{label}-{case['id']}"
    with patch.object(harness, "observing_native", logging.observe), redirect:
        trace = harness.run_case(root, case, config, artifacts, destination.name)
    verify_resource(trace)
    report = read(destination / "w2-read.json")["report"]
    snapshot = read(destination / "snapshot.json")
    if report:
        IntelligenceRecord.model_validate_json(
            json.dumps({"source_snapshot": snapshot, "report": report})
        )
        if read(destination / "w2-revision-1.json")["report"] != report:
            raise RuntimeError("Current and historical reads differ")
    chunks = (
        logging.chunk_trace(trace, case, report, snapshot) if mode == "a" else adapted_trace(trace)
    )
    harness.write(destination / "chunk-record.json", chunks)
    result = previous.score(destination, case)
    result["attribution"] = stage_attribution(trace, chunks, result, case, report)
    harness.write(destination / "assessment.json", result)


def aggregate(root, cases, label):
    rows = [read(root / f"{label}-{case}" / "assessment.json") for case in cases]
    result = assessment.summary(rows)
    result["unmatched_active_decision_candidates"] = sum(
        len(row["attribution"]["unsupported_active_candidates"]) for row in rows
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mode", choices=("a", "b", "c"), required=True)
    parser.add_argument("--phase", choices=("dev", "fresh"), default="dev")
    parser.add_argument("--cycle", type=int, choices=(1, 2), default=1)
    parser.add_argument("--freeze-only", action="store_true")
    args = parser.parse_args()
    fresh = args.phase == "fresh"
    root = args.out.resolve()
    if root.parent != ROOT / "outputs":
        parser.error("Use an isolated direct child of outputs")
    if fresh:
        from_selection = read(root / "selection.json")
        if (
            from_selection["selected"] != args.mode
            or from_selection["selected_cycle"] != args.cycle
        ):
            parser.error("The frozen development selection must admit the fresh candidate")
    root.mkdir(exist_ok=True, parents=True)
    cases = build_cases(fresh)
    freeze(root, cases, fresh, args.mode, args.cycle)
    if args.freeze_only:
        print(list(cases))
        return
    harness.write(root / "execution-started.json", {"phase": args.phase, "attempts_per_case": 1})
    config, checks = harness.runtime_settings()
    config = config.model_copy(update=BASE)
    label = "d1" if fresh else args.mode
    for case in cases.values():
        run(root, case, args.mode, label, config, checks, args.cycle)
    harness.write(root / "assessment.json", aggregate(root, cases, label))


if __name__ == "__main__":
    main()
