"""Offline analysis of actual human records; synthetic QA and mismatched data fail closed."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from scripts.meeting_review_contract import (
    DIMENSIONS,
    ReviewRecord,
    content_hash,
    validate_package,
    validate_record,
)


def ratio(a, b):
    return a / b if b else None


def kappa(pairs, *, ordinal=False, minimum=10):
    n = len(pairs)
    result = {
        "paired_observations": n,
        "minimum_required": minimum,
        "exact_agreement": None,
        "kappa": None,
        "status": "insufficient_completed_judgments",
    }
    if n < minimum:
        return result
    result["exact_agreement"] = sum(a == b for a, b in pairs) / n
    labels = list(range(1, 6)) if ordinal else sorted({v for pair in pairs for v in pair})
    first, second = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)

    def disagreement(a, b):
        return ((a - b) / 4) ** 2 if ordinal else int(a != b)

    observed = sum(disagreement(a, b) for a, b in pairs) / n
    expected = sum(first[a] * second[b] * disagreement(a, b) for a in labels for b in labels) / n**2
    result.update(
        status="calculated" if expected else "undefined_constant_marginals",
        kappa=1 - observed / expected if expected else None,
    )
    return result


def human_summary(cases):
    cases = [c for c in cases if c.status == "submitted"]
    result = {
        "submitted_cases": len(cases),
        "decisions": None,
        "actions": None,
        "unsupported_claims": None,
        "topic_coverage": None,
        "critical_errors": None,
        "errors_by_severity": None,
        "errors_by_category": None,
        "ratings": None,
    }
    if not cases:
        return result
    for group in ("decisions", "actions"):
        items = [m for c in cases for m in getattr(c, group)]
        refs = sum(len(getattr(c, "reference_" + group)) for c in cases)
        tp = sum(m.verdict == "correct" for m in items)
        fp = sum(m.verdict == "incorrect" for m in items)
        unsure = sum(m.verdict == "uncertain" for m in items)
        result[group] = {
            "correct_matches": tp,
            "incorrect_items": fp,
            "uncertain_items": unsure,
            "reference_items": refs,
            "output_items": len(items),
            "unmatched_reference_items": refs - tp,
            "tp": tp,
            "fp": None if unsure else fp,
            "fn": None if unsure else refs - tp,
            "precision": None if unsure else ratio(tp, tp + fp),
            "recall": None if unsure else ratio(tp, refs),
            "status": "unresolved_judgments" if unsure else "calculated_where_denominator_nonzero",
        }
    claims = [x for c in cases for x in c.claims]
    unsupported = sum(x.support == "unsupported" for x in claims)
    unknown = sum(x.support == "uncertain" for x in claims)
    result["unsupported_claims"] = {
        "human_atomic_claims": len(claims),
        "unsupported": unsupported,
        "uncertain": unknown,
        "frequency": None if unknown else ratio(unsupported, len(claims)),
        "lower_bound": ratio(unsupported, len(claims)),
        "upper_bound": ratio(unsupported + unknown, len(claims)),
        "note": "Unique propositions inventoried by this reviewer; no cross-reviewer pooling",
    }
    topics = [t for c in cases for t in c.reference_topics]
    weights = [2 if t.importance == "essential" else 1 for t in topics]
    values = {"yes": 1, "partial": 0.5, "no": 0, "uncertain": 0}
    total = sum(weights)
    covered = sum(w * values[t.coverage] for w, t in zip(weights, topics, strict=True))
    unresolved = sum(t.coverage == "uncertain" for t in topics)
    essential = [t for t in topics if t.importance == "essential"]
    result["topic_coverage"] = {
        "reference_topics": len(topics),
        "uncertain_topics": unresolved,
        "weighted_coverage": None if unresolved else ratio(covered, total),
        "lower_bound": ratio(covered, total),
        "upper_bound": ratio(
            covered
            + sum(w for w, t in zip(weights, topics, strict=True) if t.coverage == "uncertain"),
            total,
        ),
        "essential_fully_covered": sum(t.coverage == "yes" for t in essential),
        "essential_total": len(essential),
        "essential_coverage": None
        if any(t.coverage == "uncertain" for t in essential)
        else ratio(sum(t.coverage == "yes" for t in essential), len(essential)),
    }
    errors = [e for c in cases for e in c.errors]
    result.update(
        critical_errors=sum(e.severity == "critical" for e in errors),
        errors_by_severity=dict(Counter(e.severity for e in errors)),
        errors_by_category=dict(Counter(e.category for e in errors)),
    )
    result["ratings"] = {}
    for key in DIMENSIONS:
        scores = [c.ratings[key].score for c in cases if c.ratings[key].score is not None]
        result["ratings"][key] = {
            "assessed_cases": len(scores),
            "cannot_assess": len(cases) - len(scores),
            "mean": ratio(sum(scores), len(scores)),
            "minimum": min(scores) if scores else None,
        }
    return result


def agreement(a, b):
    a = {c.case_id: c for c in a.cases if c.status == "submitted"}
    b = {c.case_id: c for c in b.cases if c.status == "submitted"}
    ids = sorted(a.keys() & b.keys())
    result = {"paired_completed_cases": len(ids), "ratings": {}, "items": {}}
    for dim in DIMENSIONS:
        result["ratings"][dim] = kappa(
            [
                (a[i].ratings[dim].score, b[i].ratings[dim].score)
                for i in ids
                if a[i].ratings[dim].score is not None and b[i].ratings[dim].score is not None
            ],
            ordinal=True,
        )
    for group in ("decisions", "actions"):
        pairs = []
        for i in ids:
            aa = {m.item_id: m.verdict for m in getattr(a[i], group)}
            bb = {m.item_id: m.verdict for m in getattr(b[i], group)}
            pairs.extend((aa[k], bb[k]) for k in sorted(aa))
        result["items"][group] = kappa(pairs)
    result["critical_error_presence"] = kappa(
        [
            (
                any(e.severity == "critical" for e in a[i].errors),
                any(e.severity == "critical" for e in b[i].errors),
            )
            for i in ids
        ]
    )
    result["note"] = (
        "Reference inventories require human alignment; no semantic agreement inferred from IDs"
    )
    return result


def analyze(package, a, b, mapping, adjudication=None, *, _test=False):
    validate_package(package)
    if (
        len(mapping) != len(package["cases"])
        or {x["case_id"] for x in mapping} != {x["case_id"] for x in package["cases"]}
        or any(
            x["automatic_group"]
            not in ("accepted_model_draft", "conservative_fallback", "evidence_composed")
            for x in mapping
        )
    ):
        raise ValueError("Coordinator case mapping does not match the frozen dataset")
    for record in (a, b, *([adjudication] if adjudication else [])):
        validate_record(record, package, allow_test=_test)
    if a.reviewer.id != "A" or b.reviewer.id != "B":
        raise ValueError("Supply separate A and B records in the assigned roles")
    names = [
        " ".join(r.reviewer.name.casefold().split())
        for r in (a, b, adjudication)
        if r is not None and r.reviewer.name and any(c.status == "submitted" for c in r.cases)
    ]
    if len(names) != len(set(names)):
        raise ValueError("Separate review roles cannot be completed by the same named person")
    n = len(package["cases"])
    pair = all(all(c.status == "submitted" for c in r.cases) for r in (a, b))
    adjudicated = adjudication is not None and all(
        c.status == "submitted" for c in adjudication.cases
    )
    if adjudication is not None and adjudication.reviewer.id != "ADJUDICATOR":
        raise ValueError("Adjudication must use its separate named role")
    result = {
        "schema_version": 1,
        "package_id": package["package_id"],
        "status": "pending_independent_review"
        if not pair
        else (
            "pending_human_adjudication" if not adjudicated else "completed_human_records_available"
        ),
        "production_generation_enabled": False,
        "human_validation_claimed": False,
        "progress": {
            r.reviewer.id: {"submitted": sum(c.status == "submitted" for c in r.cases), "total": n}
            for r in (a, b)
        },
        "independence": "Self-attestations and distinct names; coordinator verifies independence",
        "test_only": bool(package.get("test_only", False)),
        "per_reviewer_human_metrics": {r.reviewer.id: human_summary(r.cases) for r in (a, b)},
        "reviewer_agreement": agreement(a, b),
        "adjudicated_human_metrics": human_summary(adjudication.cases) if adjudication else None,
        "automatic_provenance_only": dict(Counter(x["automatic_group"] for x in mapping)),
        "accepted_vs_fallback_human_comparison": None,
        "quality_differences_descriptive": None,
        "raw_exposure": {r.reviewer.id: sum(c.raw_viewed for c in r.cases) for r in (a, b)},
        "recommended_gate": {
            "status": "pending",
            "checks": None,
            "note": "Advisory preregistered proposal, never enables production",
        },
    }
    if pair:
        groups = {
            name: {x["case_id"] for x in mapping if x["automatic_group"] == name}
            for name in ("accepted_model_draft", "conservative_fallback")
        }
        if any(x["automatic_group"] == "evidence_composed" for x in mapping):
            groups["evidence_composed"] = {
                x["case_id"] for x in mapping if x["automatic_group"] == "evidence_composed"
            }
        result["accepted_vs_fallback_human_comparison"] = {
            r.reviewer.id: {
                name: human_summary([c for c in r.cases if c.case_id in ids])
                for name, ids in groups.items()
            }
            for r in (a, b)
        }
        if adjudicated:
            result["accepted_vs_fallback_human_comparison"]["ADJUDICATOR"] = {
                name: human_summary([c for c in adjudication.cases if c.case_id in ids])
                for name, ids in groups.items()
            }
        differences = {}
        for role, values in result["accepted_vs_fallback_human_comparison"].items():
            aa, bb = values["accepted_model_draft"], values["conservative_fallback"]

            def subtract(x, y):
                return x - y if x is not None and y is not None else None

            differences[role] = {
                "rating_mean_differences": {
                    d: subtract(aa["ratings"][d]["mean"], bb["ratings"][d]["mean"])
                    if aa["ratings"] and bb["ratings"]
                    else None
                    for d in DIMENSIONS
                },
                "note": "Accepted minus conservative; different cases, not a causal comparison",
            }
        result["quality_differences_descriptive"] = differences
    if pair and adjudicated:
        metrics = result["adjudicated_human_metrics"]
        checks = {"zero_critical_errors": metrics["critical_errors"] == 0}
        for group in ("decisions", "actions"):
            for metric in ("precision", "recall"):
                v = metrics[group][metric]
                checks[group + "_" + metric + "_at_least_095"] = (
                    v >= 0.95 if v is not None else None
                )
        v = metrics["unsupported_claims"]["frequency"]
        checks["unsupported_frequency_at_most_001"] = v <= 0.01 if v is not None else None
        for metric, threshold in (("weighted_coverage", 0.9), ("essential_coverage", 1.0)):
            v = metrics["topic_coverage"][metric]
            checks[metric] = v >= threshold if v is not None else None
        all_scored = all(
            c.ratings[d].score is not None for c in adjudication.cases for d in DIMENSIONS
        )
        checks["all_dimension_scores_at_least_4"] = (
            None
            if not all_scored
            else all(
                c.ratings[d].score is not None and c.ratings[d].score >= 4
                for c in adjudication.cases
                for d in DIMENSIONS
            )
        )
        sufficient = all(
            x["paired_observations"] >= 10 for x in result["reviewer_agreement"]["ratings"].values()
        )
        checks["reviewer_agreement_sufficient"] = (
            None
            if not sufficient
            else all(
                x["paired_observations"] >= 10
                and ((x["kappa"] is not None and x["kappa"] >= 0.6) or x["exact_agreement"] == 1.0)
                for x in result["reviewer_agreement"]["ratings"].values()
            )
        )
        result["recommended_gate"].update(
            checks=checks,
            status="failed"
            if False in checks.values()
            else (
                "pending_undefined_metrics"
                if None in checks.values()
                else "proposed_human_thresholds_met"
            ),
        )
    # Every paired case requires a human resolution record; no generated adjudication answers.
    result["adjudication_queue"] = [
        {
            "case_id": x.case_id,
            "rating_disagreements": [
                d for d in DIMENSIONS if x.ratings[d].score != y.ratings[d].score
            ],
            "reference_alignment_required": True,
            "critical_presence_differs": any(e.severity == "critical" for e in x.errors)
            != any(e.severity == "critical" for e in y.errors),
        }
        for x in a.cases
        for y in b.cases
        if x.case_id == y.case_id and x.status == y.status == "submitted"
    ]
    if package.get("test_only", False):
        result["status"] = "synthetic_software_test_not_human_evaluation"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--reviewer-a", type=Path, required=True)
    parser.add_argument("--reviewer-b", type=Path, required=True)
    parser.add_argument("--adjudication", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError(
            "Choose a new output file; preserve previous analyses and reviewer records"
        )
    coordinator = args.package / "coordinator"
    package = json.loads((coordinator / "dataset.json").read_text(encoding="utf-8"))
    mapping = json.loads((coordinator / "case-map.json").read_text(encoding="utf-8"))
    manifest = json.loads((coordinator / "manifest.json").read_text(encoding="utf-8"))
    if content_hash(mapping) != manifest["case_map_sha256"]:
        raise ValueError("Coordinator group mapping digest mismatch")
    if (
        manifest["dataset_sha256"] != package["dataset_sha256"]
        or manifest["package_id"] != package["package_id"]
    ):
        raise ValueError("Coordinator dataset header digest mismatch")
    for original in manifest["original_files"]:
        path = coordinator / "originals" / (original["case_id"] + ".json")
        if hashlib.sha256(path.read_bytes()).hexdigest() != original["sha256"]:
            raise ValueError("Archived original output digest mismatch")
    records = [
        ReviewRecord.model_validate_json(p.read_bytes()) if p else None
        for p in (args.reviewer_a, args.reviewer_b, args.adjudication)
    ]
    result = analyze(package, *records[:2], mapping, records[2])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "progress": result["progress"]}))


if __name__ == "__main__":
    main()
