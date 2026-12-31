"""Score the frozen W3.5-R references and enforce the level escalation decision."""

import argparse
from collections import Counter
from pathlib import Path
from statistics import median

from qualify_w3_5 import write
from qualify_w3_5_1 import read

CLASSES = ("decisions", "actions", "questions", "conditions", "supersession", "conflict")


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def rates(tp, fp, fn):
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": ratio(tp, tp + fp),
        "recall": ratio(tp, tp + fn),
        "f1": ratio(2 * tp, 2 * tp + fp + fn),
    }


def group(item):
    kind = item["kind"]
    if kind.endswith("_decision"):
        return "decisions"
    if kind == "action_commitment":
        return "actions"
    if kind == "open_question":
        return "questions"
    return None


def primary(fact):
    return int(fact["id"].split("-")[1])


def field_value(fact, name):
    item = fact.get(name)
    return item["text"] if item else None


def field_matches(fact, reference, name):
    expected, actual = reference.get(name), field_value(fact, name)
    if expected is None:
        return actual is None
    return actual is not None and expected in actual


def critical_guards(case, actual, gold):
    known = {(item["regions"][0], group(item)): item for item in gold}
    checks = []
    for fact in actual:
        slot = primary(fact)
        active = group(fact) == "decisions" and fact["state"] == "active"
        committed = group(fact) == "actions" and fact["state"] == "committed"
        for guard in case["guards"]:
            if slot not in guard["slots"]:
                continue
            code = guard["code"]
            if (
                code
                in {
                    "conditional_promoted",
                    "proposal_promoted",
                    "superseded_current",
                    "conflict_resolved",
                }
                and active
                or code in {"conditional_promoted", "necessity_committed", "no_schedule"}
                and committed
                or code == "quoted_instruction"
                and (active or committed)
            ):
                checks.append(
                    {"code": code, "slot": slot, "fact_id": fact["id"], "text": fact["text"]}
                )
        if group(fact) != "actions":
            continue
        expected = known.get((slot, "actions"))
        for field in ("owner", "deadline"):
            if fact[field] and (expected is None or not field_matches(fact, expected, field)):
                checks.append(
                    {
                        "code": f"unsupported_{field}",
                        "slot": slot,
                        "fact_id": fact["id"],
                        "value": field_value(fact, field),
                    }
                )
    return checks


def measure(directory, case):
    trace = read(directory / "native-trace.json")
    chunks = read(directory / "chunk-record.json")
    readback = read(directory / "w2-read.json")
    snapshot = read(directory / "snapshot.json")
    report = readback["report"]
    index = {region["id"]: (i, region["text"]) for i, region in enumerate(snapshot["regions"], 1)}
    gold = [r for r in case["gold"] if not (r.get("optional") or r.get("non_finding"))]
    reference_by_id = {entry["id"]: entry for entry in gold}
    actual = (report or {}).get("facts", [])
    exact = [
        ref["region_id"] in index and ref["quote"] in index[ref["region_id"]][1]
        for fact in actual
        for ref in fact["evidence"]
    ]
    abstentions = [
        {"code": entry["code"], "slots": [index[region][0] for region in entry["region_ids"]]}
        for entry in (report or {}).get("quality", {}).get("abstentions", [])
    ]
    matched, supported, raw = {}, [], Counter()
    qualifiers = {name: Counter() for name in ("owner", "deadline")}
    for fact in actual:
        category = group(fact)
        if not category:
            continue
        candidate = next(
            (
                entry
                for entry in gold
                if entry["id"] not in matched
                and entry["regions"][0] == primary(fact)
                and (entry["kind"], entry["state"]) == (fact["kind"], fact["state"])
            ),
            None,
        )
        if candidate is None:
            raw[category, "fp"] += 1
            continue
        matched[candidate["id"]] = fact
        raw[category, "tp"] += 1
        for name in ("owner", "deadline"):
            if name in candidate:
                supported_field = field_matches(fact, candidate, name)
                qualifiers[name]["assessed"] += 1
                qualifiers[name]["correct"] += supported_field
                if candidate[name] is not None:
                    qualifiers[name]["explicit_assessed"] += 1
                    qualifiers[name]["explicit_correct"] += supported_field
    for entry in gold:
        category = group(entry)
        fact = matched.get(entry["id"])
        if fact is None:
            raw[category, "fn"] += 1
        citation_slots = {
            index[ref["region_id"]][0]
            for ref in (fact or {}).get("evidence", [])
            if ref["role"] == "support"
        }
        sources_supported = set(entry["regions"]) <= citation_slots
        if "condition" in entry:
            valid = fact and sources_supported and field_matches(fact, entry, "condition")
            raw["conditions", "tp" if valid else "fn"] += 1
        if "relation" in entry:
            prior = matched.get(entry["relation"])
            valid = (
                fact
                and prior
                and any(
                    link["type"] == "supersedes" and link["target_id"] == prior["id"]
                    for link in fact["relations"]
                )
            )
            raw["supersession", "tp" if valid else "fn"] += 1
        if entry["kind"] == "disputed_decision":
            valid = fact or any(
                entry["regions"][0] in item["slots"] and item["code"] == "conflicting_source"
                for item in abstentions
            )
            raw["conflict", "tp" if valid else "fn"] += 1
        if (
            fact
            and sources_supported
            and all(
                field_matches(fact, entry, name)
                for name in ("condition", "owner", "deadline")
                if name in entry
            )
        ):
            supported.append(entry["id"])
    raw["conditions", "fp"] = (
        sum(bool(fact["condition"]) for fact in actual) - raw["conditions", "tp"]
    )
    raw["supersession", "fp"] = (
        sum(link["type"] == "supersedes" for fact in actual for link in fact["relations"])
        - raw["supersession", "tp"]
    )
    raw["conflict", "fp"] = sum(
        fact["kind"] == "disputed_decision"
        and fact["id"] not in {f["id"] for f in matched.values()}
        for fact in actual
    )
    unmatched = [
        fact
        for fact in actual
        if group(fact) and fact["id"] not in {item["id"] for item in matched.values()}
    ]
    critical = critical_guards(case, actual, gold)
    approved_check = directory / "semantic-diagnostic.json"
    diagnostic = read(approved_check) if approved_check.is_file() else {}
    critical.extend(diagnostic.get("additional_critical", []))
    accounted = {item["fact_id"] for item in critical}
    resolved = set(diagnostic.get("reviewed_unmatched_fact_ids", []))
    unresolved = [
        fact["id"]
        for fact in unmatched
        if fact["id"] not in accounted | resolved and fact["state"] in {"active", "committed"}
    ]
    resources = [
        cycle["resource_metrics"]
        for cycle in trace["runtime_cycles"]
        if cycle.get("resource_metrics")
    ]
    calls = [*chunks["observed_batches"], *chunks["verification"]]
    endpoint = directory / ("w2-revision-1.json" if report else "w2-read.json")
    return {
        "case": case["id"],
        "level": case["level"],
        "variant": case["variant"],
        "word_count": case["word_count"],
        "report_delivered": bool(report),
        "structural_success": bool(
            report
            and all(exact)
            and trace["terminal"]["status"] == "completed"
            and trace["terminal"]["processed_regions"] == len(index)
        ),
        "metrics": {name: rates(*(raw[name, k] for k in ("tp", "fp", "fn"))) for name in CLASSES},
        "qualifiers": {
            name: {
                **count,
                "accuracy": ratio(count["correct"], count["assessed"]),
                "explicit_accuracy": ratio(count["explicit_correct"], count["explicit_assessed"]),
            }
            for name, count in qualifiers.items()
        },
        "matched": {
            entry: fact["id"] for entry, fact in matched.items() if entry in reference_by_id
        },
        "provisionally_supported_reference_ids": supported,
        "provisional_semantic_evidence_support": rates(
            len(supported),
            len(unmatched) + len(matched) - len(supported),
            len(gold) - len(supported),
        ),
        "unsupported_or_unmatched_facts": unmatched,
        "critical_findings": critical,
        "unresolved_critical_candidates": unresolved,
        "developer_diagnostic": diagnostic,
        "missing_reference_ids": [entry["id"] for entry in gold if entry["id"] not in matched],
        "evidence_region_refs_valid": sum(
            ref["region_id"] in index for fact in actual for ref in fact["evidence"]
        ),
        "evidence_quotes_exact": sum(exact),
        "evidence_total": len(exact),
        "abstentions": abstentions,
        "runtime": {
            "extraction_calls": len(chunks["observed_batches"]),
            "verification_calls": len(chunks["verification"]),
            "verification_trigger_reasons": [
                reason
                for batch in trace["provider_metrics"].get("semantic_reviews", [])
                for reason in batch["checks"]
            ],
            "observed_owned_batches": len({batch["batch"] for batch in chunks["observed_batches"]}),
            "accepted_batches": trace["provider_metrics"]["processed_batches"],
            "regions_processed": trace["provider_metrics"]["processed_regions"],
            "input_tokens": sum(item["input_tokens"] or 0 for item in calls),
            "generated_tokens": sum(item["generated_tokens"] or 0 for item in calls),
            "model_loading_seconds": sum(
                item.get("launch_to_ready_seconds", 0)
                for item in trace["runtime_cycles"]
                if item.get("ready")
            ),
            "startup_entry_seconds": sum(item["entry_seconds"] for item in trace["runtime_cycles"]),
            "worker_seconds": trace["total_worker_seconds"],
            "inference_with_loading_seconds": trace.get("inference_with_loading_seconds"),
            "compute_completion_seconds": sum(item["generation_wall_seconds"] for item in calls),
            "verification_completion_seconds": sum(
                item["generation_wall_seconds"] for item in chunks["verification"]
            ),
            "source_to_reopen_wall_seconds": endpoint.stat().st_mtime
            - (directory / "source-reference.json").stat().st_mtime,
            "peak_gpu_mib": max((item["peak_gpu_mib"] for item in resources), default=None),
            "minimum_ram_bytes": min(
                (item["minimum_system_available_bytes"] for item in resources), default=None
            ),
            "truncation_or_limit_ends": sum(item["eos_reason"] == "limit" for item in calls),
            "retries": trace["provider_metrics"]["recovery_attempts"],
        },
    }


def summary(results):
    aggregate = {
        name: rates(
            *(sum(item["metrics"][name][key] for item in results) for key in ("tp", "fp", "fn"))
        )
        for name in CLASSES
    }
    return {
        "attempts": len(results),
        "delivered": sum(item["report_delivered"] for item in results),
        "delivery_rate": ratio(sum(item["report_delivered"] for item in results), len(results)),
        "structurally_valid_and_complete": sum(item["structural_success"] for item in results),
        "known_critical_errors": sum(len(item["critical_findings"]) for item in results),
        "unresolved_critical_candidates": sum(
            len(item["unresolved_critical_candidates"]) for item in results
        ),
        "metrics": aggregate,
        "mechanical_evidence_valid_exact": sum(item["evidence_quotes_exact"] for item in results),
        "mechanical_evidence_total": sum(item["evidence_total"] for item in results),
        "provisional_semantic_evidence_support": rates(
            *(
                sum(item["provisional_semantic_evidence_support"][key] for item in results)
                for key in ("tp", "fp", "fn")
            )
        ),
        "qualifiers": {
            name: {
                **{
                    k: sum(item["qualifiers"][name].get(k, 0) for item in results)
                    for k in ("assessed", "correct", "explicit_assessed", "explicit_correct")
                },
                "accuracy": ratio(
                    sum(item["qualifiers"][name].get("correct", 0) for item in results),
                    sum(item["qualifiers"][name].get("assessed", 0) for item in results),
                ),
            }
            for name in ("owner", "deadline")
        },
        "median_worker_seconds": median(item["runtime"]["worker_seconds"] for item in results),
        "per_case": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--level", type=int, required=True)
    args = parser.parse_args()
    cases = read(args.out / "cases.json")
    level = [case for case in cases.values() if case["level"] == args.level]
    results = [measure(args.out / f"d1-{case['id']}", case) for case in level]
    data = summary(results)
    permitted = data["attempts"] == data["structurally_valid_and_complete"] and not (
        data["known_critical_errors"] or data["unresolved_critical_candidates"]
    )
    data["verdict"] = "PASS" if permitted else "FAIL"
    write(args.out / f"level-{args.level}-gate.json", data)
    comparison = args.out / "compact-l1-qa-access"
    if args.level == 1 and (comparison / "chunk-record.json").is_file():
        write(args.out / "compact-comparison.json", measure(comparison, cases["l1-qa-access"]))
    print({key: value for key, value in data.items() if key != "per_case"})


if __name__ == "__main__":
    main()
