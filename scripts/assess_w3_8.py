"""Apply the frozen W3.8 development selection gate to the paired runs."""

import argparse
from pathlib import Path

from qualify_w3_5 import write
from qualify_w3_5_1 import read

TYPES = ("decisions", "actions")


def oracle_totals(oracle):
    observed = [item for case in oracle["cases"] for item in case["items"]]
    return {
        "ground_truth_assisted": True,
        "qualification": False,
        "positive": sum(item["expected"] != "none" for item in observed),
        "positive_correct": sum(
            item["expected"] == item["observed"] != "none" for item in observed
        ),
        "negatives": sum(item["expected"] == "none" for item in observed),
        "negatives_clear": sum(item["expected"] == item["observed"] == "none" for item in observed),
        "negatives_uncertain": sum(
            item["expected"] == "none" and item["observed"] == "uncertain" for item in observed
        ),
        "negative_promotions": [
            item["id"]
            for item in observed
            if item["expected"] == "none" and item["observed"] not in ("none", "uncertain")
        ],
    }


def eligibility(trial, baseline, rules):
    verdicts = {
        "no_delivery_regression": trial["delivery_rate"] >= baseline["delivery_rate"],
        "no_unsupported_active_decisions": trial["unsupported_active_decision_candidates"] == 0,
        "no_unmatched_committed_actions": trial["unmatched_committed"] == 0,
        "no_critical_findings": trial["predeclared_critical_findings"] == 0,
        "no_unsupported_owner": trial["unsupported_owner"] == 0,
        "literal_evidence_integrity": trial["invalid_refs"] == 0
        and trial["exact_quotes"] == trial["evidence_refs"],
    }
    for kind in TYPES:
        details = trial["metrics"][kind]
        original = baseline["metrics"][kind]
        verdicts.update(
            {
                f"{kind}_candidate_gain": trial["coverage_by_type"][kind]["available"]
                >= baseline["coverage_by_type"][kind]["available"]
                + rules["minimum_candidate_gains"][kind],
                f"{kind}_precision": (details["precision"] or 0)
                >= max(rules["minimum_precision"], original["precision"] or 0),
                f"{kind}_coverage_gain": details["tp"]
                >= original["tp"] + rules["minimum_end_to_end_recall_gains"][kind],
            }
        )
    return verdicts


def select(summary, rules):
    verdicts = {
        mode: eligibility(trial, summary["c0"], rules)
        for mode, trial in summary.items()
        if mode != "c0"
    }
    eligible = [mode for mode, checks in verdicts.items() if all(checks.values())]
    return {
        "selected": min(eligible, key=lambda mode: cost(summary[mode])) if eligible else None,
        "checks": verdicts,
    }


def cost(trial):
    runtime = trial["runtime"]
    return (
        sum(details["unmatched_offer_burden"] for details in trial["coverage_by_type"].values()),
        runtime["extraction_calls"] + runtime["verification_calls"],
        runtime["median_source_to_reopen_seconds"],
    )


def fresh_gates(trial, rules):
    gate = {
        "all_12_delivered": trial["delivered"] == trial["attempts"] == rules["case_count"],
        "no_unsupported_active_decisions": trial["unsupported_active_decision_candidates"] == 0,
        "no_unmatched_committed_actions_requiring_adjudication": trial["unmatched_committed"] == 0,
        "no_pretagged_critical_errors": trial["predeclared_critical_findings"] == 0,
        "no_unsupported_owner": trial["unsupported_owner"] == 0,
        "literal_evidence_integrity": trial["invalid_refs"] == 0
        and trial["exact_quotes"] == trial["evidence_refs"],
    }
    for kind in TYPES:
        for metric in ("precision", "recall"):
            gate[f"{kind}_{metric}"] = (trial["metrics"][kind][metric] or 0) >= rules[
                "minimum_decision_and_action_precision_and_recall_each"
            ]
    return gate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    for label in ("c0", "c1", "c2"):
        parser.add_argument(f"--{label}", type=Path, required=True)
    args = parser.parse_args()
    paths = {label: getattr(args, label) for label in ("c0", "c1", "c2")}
    manifests = {label: read(path / "freeze.json") for label, path in paths.items()}
    shared = ("phase", "c0", "rules", "cases_sha256")
    expected = {key: manifests["c0"][key] for key in shared}
    for label, manifest in manifests.items():
        if manifest["mode"] != label or {key: manifest[key] for key in shared} != expected:
            raise ValueError(f"{label} baseline, inputs or scoring differ")
    summary = {label: read(path / "assessment.json") for label, path in paths.items()}
    selection = select(summary, expected["rules"]["development"])
    args.out.mkdir(parents=True, exist_ok=True)
    write(
        args.out / "comparison.json",
        {
            "modes": {
                label: {k: v for k, v in data.items() if k != "per_case"}
                for label, data in summary.items()
            },
            "artifact_roots": {label: path.as_posix() for label, path in paths.items()},
        },
    )
    selected = selection["selected"]
    write(
        args.out / "selection.json",
        {
            **selection,
            "selected_cycle": manifests[selected].get("cycle", 1) if selected else None,
            "selected_manifest": (paths[selected] / "freeze.json").as_posix() if selected else None,
        },
    )
    print(selection)


if __name__ == "__main__":
    main()
