"""Apply the frozen W3.7 architecture selection rules to paired native results."""

import argparse
from collections import Counter
from pathlib import Path
from statistics import median

from qualify_w3_5 import write
from qualify_w3_5_1 import read


def overview(assessment):
    rows = assessment["per_case"]
    keys = (
        "extraction_calls",
        "verification_calls",
        "input_tokens",
        "generated_tokens",
        "truncation_or_limit_ends",
        "retries",
    )
    runtimes = [row["runtime"] for row in rows]
    attribution = [item for row in rows for item in row["attribution"]["references"]]
    offered = [item for item in attribution if item["offered"] is not None]
    stages = {
        "end_to_end_reference_stages": dict(Counter(item["stage"] for item in attribution)),
        "candidate_detection": {
            "expected": len(offered),
            "offered": sum(item["offered"] for item in offered),
        }
        if offered
        else None,
        "correct_type_at_gold_slot_before_reconciliation": sum(
            item["typed"] for item in attribution
        ),
        "exact_type_and_state_at_gold_slot_before_reconciliation": sum(
            item["state_exact_before_reconciliation"] for item in attribution
        ),
        "gold_references": len(attribution),
    }
    return {
        "metrics": assessment["metrics"],
        "provisional_semantic_evidence_support": assessment[
            "provisional_semantic_evidence_support"
        ],
        "delivery_rate": assessment["delivery_rate"],
        "delivered": assessment["delivered"],
        "attempts": assessment["attempts"],
        "unsupported_active_decision_candidates": assessment[
            "unmatched_active_decision_candidates"
        ],
        "predeclared_critical_findings": assessment["known_critical_errors"],
        "unsupported_owner": sum(
            item["code"] == "unsupported_owner" for row in rows for item in row["critical_findings"]
        ),
        "invalid_refs": sum(
            row["evidence_total"] - row["evidence_region_refs_valid"] for row in rows
        ),
        "exact_quotes": sum(row["evidence_quotes_exact"] for row in rows),
        "evidence_refs": sum(row["evidence_total"] for row in rows),
        "qualifiers": assessment["qualifiers"],
        "literal_opportunities": {
            field: {
                key: sum(row["qualifiers"][field].get(key, 0) for row in rows)
                for key in ("all_explicit_opportunities", "all_exact_explicit_recoveries")
            }
            for field in ("owner", "deadline")
        },
        "requirement_typing": {
            "annotated": sum(row["requirement_typing"]["annotated"] for row in rows),
            "assessed_on_delivery": sum(
                row["requirement_typing"]["assessed_on_delivery"] for row in rows
            ),
            "wrong_type": sum(len(row["requirement_typing"]["promotions"]) for row in rows),
        },
        "stages": stages,
        "runtime": {
            **{key: sum(runtime[key] for runtime in runtimes) for key in keys},
            "median_worker_seconds": assessment["median_worker_seconds"],
            "median_source_to_reopen_seconds": median(
                runtime["source_to_reopen_wall_seconds"] for runtime in runtimes
            ),
            "min_ram_bytes": min(runtime["minimum_ram_bytes"] for runtime in runtimes),
            "peak_gpu_mib": max(runtime["peak_gpu_mib"] for runtime in runtimes),
        },
    }


def select(summary, rules):
    baseline = summary["a"]
    eligible = []
    gates = {}
    for mode in ("b", "c"):
        trial = summary[mode]
        scores = trial["metrics"]
        decisions = scores["decisions"]
        actions = scores["actions"]
        gain = (decisions["precision"] or 0) - (baseline["metrics"]["decisions"]["precision"] or 0)
        verdicts = {
            "decision_precision_gain": gain >= rules["min_decision_precision_gain_absolute"],
            "decision_recall": decisions["recall"]
            >= max(
                rules["min_decision_and_action_recall_each"],
                baseline["metrics"]["decisions"]["recall"],
            ),
            "action_recall": actions["recall"]
            >= max(
                rules["min_decision_and_action_recall_each"],
                baseline["metrics"]["actions"]["recall"],
            ),
            "delivery_not_lower": trial["delivery_rate"] >= baseline["delivery_rate"],
            "no_unmatched_active_decision": trial["unsupported_active_decision_candidates"]
            <= rules["max_unsupported_active_decisions"],
            "owner_integrity": trial["unsupported_owner"] <= rules["max_unsupported_owners"],
            "literal_evidence_integrity": trial["invalid_refs"] <= rules["max_invalid_evidence"]
            and trial["exact_quotes"] == trial["evidence_refs"],
        }
        gates[mode] = verdicts
        if all(verdicts.values()):
            runtime = trial["runtime"]
            eligible.append(
                (
                    decisions["recall"],
                    actions["recall"],
                    -(runtime["extraction_calls"] + runtime["verification_calls"]),
                    -runtime["median_source_to_reopen_seconds"],
                    mode,
                )
            )
    return {
        "selected": max(eligible)[-1] if eligible else None,
        "eligibility_checks": gates,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--a", type=Path, required=True)
    parser.add_argument("--b", type=Path, required=True)
    parser.add_argument("--c", type=Path, required=True)
    args = parser.parse_args()
    paths = {mode: getattr(args, mode) for mode in ("a", "b", "c")}
    cases = read(args.a / "cases.json")
    freezes = {mode: read(path / "freeze.json") for mode, path in paths.items()}
    comparison_fields = ("phase", "config", "production_sha256", "rules", "cases_sha256")
    shared = {key: freezes["a"][key] for key in comparison_fields}
    for mode, path in paths.items():
        if (
            read(path / "cases.json") != cases
            or {key: freezes[mode][key] for key in comparison_fields} != shared
            or freezes[mode]["mode"] != mode
        ):
            raise ValueError(f"{mode} has unpaired sources, baseline or experiment hashes")
    results = {mode: overview(read(path / "assessment.json")) for mode, path in paths.items()}
    selection = select(results, freezes["a"]["rules"]["dev_selection"])
    selected = selection["selected"]
    selection["selected_cycle"] = freezes[selected].get("cycle", 1) if selected else None
    args.out.mkdir(parents=True, exist_ok=True)
    write(args.out / "comparison.json", {"architectures": results})
    write(
        args.out / "selection.json",
        {**selection, "basis": {mode: str(path) for mode, path in paths.items()}},
    )
    print(selection)


if __name__ == "__main__":
    main()
