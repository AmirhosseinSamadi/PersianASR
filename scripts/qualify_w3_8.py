"""Reproduce the W3.8 paired candidate coverage study and isolated holdout."""

import argparse
import json
from functools import partial
from pathlib import Path
from unittest.mock import patch

import assess_w3_5_r as assessment
import assess_w3_7 as prior_summary
import qualify_w3_5 as harness
import qualify_w3_5_3 as scorer
import qualify_w3_5_r as observation
import qualify_w3_7 as previous
import w3_8_candidates as candidates
from qualify_w3_5_1 import read

from persianasr import meeting_inference
from persianasr.meeting_intelligence_history import IntelligenceRecord

ROOT = harness.ROOT
OLD = ROOT / "outputs/w3_7-2026-12-02-qualification"
FIXTURES = ROOT / "tests/fixtures/meeting-w3-8"
CONTROLS = FIXTURES / "development-controls.fa.json"
DEV = ("depot", "film", "robotics", "supplies", "theatre", "swim")
MODES = ("oracle", "c0", "c1", "c2")
TYPES = ("decisions", "actions", "questions")
RULES = {
    "development": {
        "minimum_candidate_gains": {"decisions": 1, "actions": 1},
        "minimum_precision": 0.90,
        "preserve_or_improve": [
            "decision_precision",
            "action_precision",
            "decision_recall",
            "action_recall",
            "delivery",
        ],
        "minimum_end_to_end_recall_gains": {"decisions": 1, "actions": 1},
        "max_unsupported_active_decisions_or_fabricated_commitments": 0,
        "max_critical_unsupported_owner_or_invalid_evidence": 0,
        "rank_ties": ["false_candidate_burden", "provider_calls", "readback_latency"],
    },
    "fresh": {
        "case_count": 12,
        "one_attempt_each": True,
        "delivery": 1.0,
        "minimum_decision_and_action_precision_and_recall_each": 0.90,
        "max_critical_unsupported_active_unsupported_owner_or_invalid_evidence": 0,
        "release_target_unchanged": 0.95,
    },
    "matching": "One-to-one primary slot and report kind/state. Stage scores use task type at "
    "primary source slot, conditional on at least one offered unit. Negative burden "
    "means unmatched unit-task offers, including extra offers at an already matched slot.",
}


def load(phase):
    controls = read(CONTROLS)
    if phase == "fresh":
        rows = [read(path) for path in sorted(FIXTURES.glob("fresh-*.fa.json"))]
        if len(rows) != RULES["fresh"]["case_count"]:
            raise ValueError("A fresh run needs all 12 held-out files")
    else:
        archive = read(OLD / "cases.json")
        rows = [*(archive[key] for key in DEV), *controls["cases"]]
        if phase == "oracle":
            rows = [row for row in rows if row["id"] in controls["oracle"]]
    return {
        row["id"]: {
            **row,
            "level": 1,
            "variant": "fresh"
            if phase == "fresh"
            else ("observed" if row["id"] in DEV else "adapted-development-control"),
            "cohort": f"w3-8-{phase}",
            "word_count": len(" ".join(row["regions"]).split()),
            "source_region_ids": [f"R{n:02}" for n in range(1, len(row["regions"]) + 1)],
        }
        for row in rows
    }


def freeze(root, cases, mode, phase, cycle):
    archived = read(OLD / "freeze.json")
    if archived["mode"] != "c" or archived["cycle"] != 2 or archived["config"] != previous.BASE:
        raise ValueError("The archived W3.7 C cycle 2 selection differs")
    observed = {**archived["production_sha256"], **archived["experiment_sha256"]}
    if any(harness.digest(ROOT / file) != digest for file, digest in observed.items()):
        raise ValueError("The frozen C0 engine, scorer or original fixtures differ")
    files = [
        Path(__file__).resolve(),
        Path(candidates.__file__).resolve(),
        ROOT / "scripts/prepare_w3_7_review.py",
        ROOT / "scripts/assess_w3_7.py",
        ROOT / "scripts/assess_w3_8.py",
        OLD / "freeze.json",
        OLD / "cases.json",
        CONTROLS,
        *sorted(FIXTURES.glob("fresh-*.fa.json")),
    ]
    for path in (FIXTURES / "PROTOCOL.md", root / "selection.json"):
        if path.is_file():
            files.append(path)
    manifest = {
        "phase": phase,
        "mode": mode,
        "cycle": cycle,
        "c0": archived,
        "rules": RULES,
        "experiment_sha256": {
            file.relative_to(ROOT).as_posix(): harness.digest(file) for file in files
        },
        "cases_sha256": observation.digest_text(
            json.dumps(cases, ensure_ascii=False, sort_keys=True)
        ),
    }
    if phase == "fresh":
        selection = read(root / "selection.json")
        selected = read(ROOT / selection["selected_manifest"])
        if any(
            manifest["experiment_sha256"][name] != digest
            for name, digest in selected["experiment_sha256"].items()
        ):
            raise ValueError("Selected development implementation differs from the fresh engine")
    if (root / "freeze.json").exists():
        if read(root / "freeze.json") != manifest or read(root / "cases.json") != cases:
            raise ValueError("Frozen experiment inputs differ")
    else:
        harness.write(root / "freeze.json", manifest)
        harness.write(root / "cases.json", cases)


def stage_counts(trace, case):
    stage = trace["provider_metrics"]["w3_7"]
    unit_to_slot = {number: slot for number, slot, _ in stage["units"]}
    scores = {}
    for kind in TYPES:
        targets = [
            item["regions"][0]
            for item in case["gold"]
            if not (item.get("non_finding") or item.get("optional"))
            and assessment.group(item) == kind
        ]
        offered = [
            unit_to_slot[int(unit)]
            for unit, names in stage["candidate_types"].items()
            if any(candidates.architecture.GROUP[name] + "s" == kind for name in names)
        ]
        classified = [
            unit_to_slot[int(unit)]
            for unit, names in stage.get("classified", {}).items()
            if any(candidates.architecture.GROUP[name] + "s" == kind for name in names)
        ]
        available = sum(min(offered.count(slot), targets.count(slot)) for slot in set(targets))
        recovered = sum(min(classified.count(slot), targets.count(slot)) for slot in set(targets))
        scores[kind] = {
            "reference": len(targets),
            "available": available,
            "generated": len(offered),
            "unmatched_offer_burden": len(offered) - available,
            "classification": assessment.rates(
                recovered, len(classified) - recovered, available - recovered
            ),
        }
    return scores


def oracle_score(trace, chunks, annotations):
    units = trace["provider_metrics"]["w3_7"]["units"]
    observed = {
        (unit, batch["pass"]): label
        for batch in chunks["observed_batches"]
        for (unit, _), label in zip(
            batch["input"]["targets"], batch["response_json"]["labels"], strict=True
        )
    }
    return [
        {
            **item,
            "observed": observed[
                (
                    next(n for n, s, q in units if s == item["slot"] and q == item["unit_quote"]),
                    candidates.architecture.GROUP[item["label"]],
                )
            ],
        }
        for item in annotations
    ]


def run(root, case, mode, label, config, artifacts, targets, cycle):
    redirect = partial(candidates.extract, mode=mode, targets=targets, cycle=cycle)
    destination = root / f"{label}-{case['id']}"
    with (
        patch.object(harness, "observing_native", observation.observe),
        patch.object(meeting_inference, "_extract", redirect),
    ):
        trace = harness.run_case(root, case, config, artifacts, destination.name)
    previous.verify_resource(trace)
    readback = read(destination / "w2-read.json")
    report = readback["report"]
    if report:
        snapshot = read(destination / "snapshot.json")
        IntelligenceRecord.model_validate_json(
            json.dumps({"source_snapshot": snapshot, "report": report})
        )
        if (
            read(destination / "w2-revision-1.json")["report"] != report
            or readback["source_state"] != "current"
        ):
            raise RuntimeError("Current and historical reads differ")
    chunks = previous.adapted_trace(trace)
    harness.write(destination / "chunk-record.json", chunks)
    if mode == "oracle":
        result = {
            "case": case["id"],
            "ground_truth_assisted": True,
            "items": oracle_score(trace, chunks, targets),
        }
    else:
        result = scorer.score(destination, case)
        result["attribution"] = previous.stage_attribution(trace, chunks, result, case, report)
        result["coverage"] = stage_counts(trace, case)
        result["unmatched_committed"] = sum(
            fact["kind"] == "action_commitment" and fact["state"] == "committed"
            for fact in result["unsupported_or_unmatched_facts"]
        )
    harness.write(destination / "assessment.json", result)


def combine(root, cases, label, mode):
    rows = [read(root / f"{label}-{case}" / "assessment.json") for case in cases]
    if mode == "oracle":
        return {"ground_truth_assisted": True, "qualification": False, "cases": rows}
    end = previous.aggregate(root, cases, label)
    overall = prior_summary.overview(end)
    coverage = {}
    for kind in TYPES:
        entries = [row["coverage"][kind] for row in rows]
        total = {
            name: sum(row[name] for row in entries)
            for name in ("reference", "available", "generated", "unmatched_offer_burden")
        }
        total["recall"] = assessment.ratio(total["available"], total["reference"])
        total["classification"] = assessment.rates(
            *(sum(row["classification"][key] for row in entries) for key in ("tp", "fp", "fn"))
        )
        coverage[kind] = total
    return {
        **overall,
        "coverage_by_type": coverage,
        "unmatched_committed": sum(row["unmatched_committed"] for row in rows),
        "per_case": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--mode", required=True, choices=MODES)
    parser.add_argument("--cycle", type=int, choices=(1, 2), default=1)
    parser.add_argument(
        "--phase", choices=("development", "oracle", "fresh"), default="development"
    )
    parser.add_argument("--freeze-only", action="store_true")
    args = parser.parse_args()
    root = args.out.resolve()
    if root.parent != ROOT / "outputs":
        parser.error("Use an isolated child of outputs")
    if (args.phase == "oracle") != (args.mode == "oracle"):
        parser.error("The oracle uses its own phase")
    if args.cycle == 2 and args.mode != "c1":
        parser.error("Only C1 has a second development cycle")
    if args.phase == "fresh":
        selection = read(root / "selection.json")
        if (
            args.mode not in ("c1", "c2")
            or selection["selected"] != args.mode
            or selection["selected_cycle"] != args.cycle
        ):
            parser.error("The frozen development selection must admit the fresh candidate")
    root.mkdir(exist_ok=True, parents=True)
    cases = load(args.phase)
    freeze(root, cases, args.mode, args.phase, args.cycle)
    if args.freeze_only:
        print([(case["id"], case["word_count"]) for case in cases.values()])
        return
    harness.write(root / "execution-started.json", {"phase": args.phase, "attempts_per_case": 1})
    config, checks = harness.runtime_settings()
    config = config.model_copy(update=previous.BASE)
    label = "d1" if args.phase == "fresh" else args.mode
    oracle = read(CONTROLS)["oracle"] if args.mode == "oracle" else {}
    for case in cases.values():
        run(root, case, args.mode, label, config, checks, oracle.get(case["id"], []), args.cycle)
    harness.write(root / "assessment.json", combine(root, cases, label, args.mode))


if __name__ == "__main__":
    main()
