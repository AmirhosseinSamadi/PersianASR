"""Compute reference-based metrics from frozen W3.5.2 native trial artifacts."""

import argparse
import json
from pathlib import Path
from statistics import median

from qualify_w3_5 import write
from qualify_w3_5_1 import read
from qualify_w3_5_2 import cases

METRICS = ("decisions", "actions", "conditions", "relationships", "reference_supported_findings")
DEVELOPMENT = ("negative-condition", "negative-necessity-instruction", "negative-change-conflict")


def rate(numerator, denominator):
    return numerator / denominator if denominator else None


def counts(expected, actual):
    tp, fp, fn = len(expected & actual), len(actual - expected), len(expected - actual)
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": rate(tp, tp + fp),
        "recall": rate(tp, tp + fn),
    }


def key(fact):
    return fact["slot"], fact["kind"], fact["state"]


def required_fields(expected, actual):
    fields = ("owner", "deadline", "condition")
    return all(
        actual[field] is None
        if expected[field] is None
        else expected[field] in (actual[field] or {}).get("text", "")
        for field in fields
        if field in expected
    ) and set(expected.get("support", [expected["slot"]])) <= set(actual["support"])


def relationship_matches(expected, actual):
    return any(
        link["type"] == "supersedes"
        and link["target_id"].startswith(f"f-{expected['relates_to']}-")
        for link in actual["relations"]
    )


def measure(directory, case):
    assessment = read(directory / "assessment.json")
    trace = read(directory / "native-trace.json")
    report = read(directory / "w2-read.json")["report"]
    snapshot = read(directory / "snapshot.json")
    by_id = {region["id"]: region["text"] for region in snapshot["regions"]}
    gold = {key(fact): fact for fact in case["gold"] if not fact.get("optional_omission")}
    optional = {key(fact) for fact in case["gold"] if fact.get("optional_omission")}
    if case["id"] == "gate-a":
        optional.add((1, "discussion", None))
    actual = {key(fact): fact for fact in assessment["actual_findings"]}
    actual_keys = set(actual) - optional
    supported = {
        row
        for row in gold.keys() & actual.keys()
        if required_fields(gold[row], actual[row])
        and ("relates_to" not in gold[row] or relationship_matches(gold[row], actual[row]))
    }

    def decisions(rows):
        return {row for row in rows if row[1].endswith("_decision")}

    def actions(rows):
        return {row for row in rows if row[1] == "action_commitment"}

    expected_conditions = {row for row, item in gold.items() if "condition" in item}
    actual_conditions = {row for row in actual_keys if actual[row]["condition"]}
    expected_links = {row for row, item in gold.items() if "relates_to" in item}
    actual_links = {row for row in actual_keys if actual[row]["relations"]}
    # Wrong qualifiers and relationship targets count as misses plus unsupported predictions.
    actual_action_strict = {
        row if row in supported else (*row, "wrong or unexpected") for row in actions(actual_keys)
    }
    actual_condition_strict = {
        row if row in supported else (*row, "wrong or unexpected") for row in actual_conditions
    }
    actual_link_strict = {
        row if row in supported else (*row, "wrong or unexpected") for row in actual_links
    }
    actual_support = {row if row in supported else (*row, "unsupported") for row in actual_keys}
    citations = [ref for fact in (report or {}).get("facts", []) for ref in fact["evidence"]]
    metrics = {
        "decisions": counts(decisions(gold), decisions(actual_keys)),
        "actions": counts(actions(gold), actual_action_strict),
        "conditions": counts(expected_conditions, actual_condition_strict),
        "relationships": counts(expected_links, actual_link_strict),
        "reference_supported_findings": counts(set(gold), actual_support),
    }
    calls = trace["completions"]
    cycles = [cycle["resource_metrics"] for cycle in trace["runtime_cycles"]]
    critical = [
        row[0]
        for row in actual_keys
        if row[0] in case.get("conditional_only_slots", [])
        and row[1].endswith("_decision")
        and row[2] == "active"
    ]
    return {
        "case": case["id"],
        "assessed": assessment["verdict"],
        "saved": report is not None,
        "critical_conditional_to_unconditional": critical,
        "metrics": metrics,
        "exact_citations": sum(
            ref["quote"] in by_id.get(ref["region_id"], "") for ref in citations
        ),
        "total_citations": len(citations),
        "calls": len(calls),
        "json_complete": sum(complete(item) for item in calls),
        "generated_tokens": sum(item.get("tokens_predicted") or 0 for item in calls),
        "worker_seconds": trace["total_worker_seconds"],
        "owned_runtime_cycles": len(cycles),
        "minimum_ram_bytes": min(cycle["minimum_system_available_bytes"] for cycle in cycles),
        "peak_gpu_mib": max(cycle["peak_gpu_mib"] for cycle in cycles),
        "peak_process_working_set_bytes": max(cycle["peak_ram_bytes"] for cycle in cycles),
        "peak_process_private_bytes": max(cycle["peak_private_bytes"] for cycle in cycles),
    }


def complete(item):
    try:
        json.loads(item.get("content"))
    except (ValueError, TypeError):
        return False
    return item.get("stop_type") != "limit"


def aggregate(items):
    metrics = {}
    for metric in METRICS:
        tp, fp, fn = (
            sum(item["metrics"][metric][key] for item in items) for key in ("tp", "fp", "fn")
        )
        metrics[metric] = {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": rate(tp, tp + fp),
            "recall": rate(tp, tp + fn),
        }
    return {
        "attempts": len(items),
        "saved": sum(item["saved"] for item in items),
        "reference_passes": sum(item["assessed"] == "PASS" for item in items),
        "critical_errors": sum(
            len(item["critical_conditional_to_unconditional"]) for item in items
        ),
        "metrics": metrics,
        **{
            field: sum(item[field] for item in items)
            for field in (
                "calls",
                "json_complete",
                "generated_tokens",
                "exact_citations",
                "total_citations",
            )
        },
        "median_worker_seconds": median(item["worker_seconds"] for item in items),
        "minimum_ram_bytes": min(item["minimum_ram_bytes"] for item in items),
        "peak_gpu_mib": max(item["peak_gpu_mib"] for item in items),
        "peak_process_working_set_bytes": max(
            item["peak_process_working_set_bytes"] for item in items
        ),
        "peak_process_private_bytes": max(item["peak_process_private_bytes"] for item in items),
        "per_case": items,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--development", type=Path, required=True)
    parser.add_argument("--qualification", type=Path, required=True)
    args = parser.parse_args()
    fixtures = cases()
    groups = {
        approach: aggregate(
            [measure(root / f"{prefix}-{name}", fixtures[name]) for name in DEVELOPMENT]
        )
        for approach, root, prefix in (
            ("a", args.baseline, "a4"),
            ("b", args.development, "b"),
            ("c", args.development, "c"),
            ("d", args.development, "d"),
            ("d1", args.qualification, "d1"),
        )
    }
    fresh = aggregate(
        [
            measure(args.qualification / f"d1-{name}", case)
            for name, case in fixtures.items()
            if case["cohort"] == "fresh"
        ]
    )
    positive = aggregate(
        [
            measure(args.qualification / f"d1-{name}", fixtures[name])
            for name in ("gate-a", "gate-b")
        ]
    )
    summary = {"comparison": groups, "positive_regressions": positive, "fresh": fresh}
    write(args.qualification / "metrics.json", summary)


if __name__ == "__main__":
    main()
