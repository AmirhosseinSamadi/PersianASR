"""Compare a new 30-case native run with C1.3C and prepare a separate offline review."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from persianasr.meeting import AnalysisContent, verify
from persianasr.meeting_facts import compose_from_evidence
from persianasr.meeting_synthesis import fallback, topic_units
from scripts.analyze_meeting_independent_review import analyze
from scripts.meeting_review_contract import ReviewRecord
from scripts.prepare_meeting_independent_review import build, write
from scripts.validate_report_blocker import AREA, cases


def evaluate(native, destination):
    destination.mkdir(parents=True, exist_ok=False)
    rows, reviewer_runs = [], []
    counts = defaultdict(Counter)
    expectations = json.loads((AREA / "fresh-mechanical-expectations.json").read_bytes())["cases"]
    for name, suite, source in cases():
        path = native / (name + ".json")
        run = json.loads(path.read_bytes())
        before = json.loads((AREA / "postfix-native" / path.name).read_bytes())
        if run["status"] != "completed" or run["source"] != source.model_dump(mode="json"):
            raise ValueError(f"Missing completed run or mismatched source for {name}")
        content = AnalysisContent.model_validate_json(json.dumps(run["content"]))
        verify(content, source)
        metrics = run["metrics"]
        syn = metrics["synthesis"]
        # Replay only deterministic presentation. Keep all raw native measurements
        # and proposals intact; the review package receives the final displayed copy.
        if syn["status"] == "fallback_needs_review":
            rejected = fallback(content, topic_units(content.findings), syn["errors"][-1])
            rejected = rejected.model_copy(update={"warnings": content.warnings})
            content = compose_from_evidence(rejected, source)
            run["content"] = content.model_dump(mode="json")
        run["presentation_replayed_from"] = str(path)
        ids = {r.id for r in source.regions}
        finding_ids = {e.region_id for f in content.findings for e in f.evidence}
        topic_ids = {e.region_id for t in content.main_topics for e in t.evidence}
        old = before["content"]
        mode = content.synthesis_status
        counts[suite][mode] += 1
        prior_calls = before["metrics"]["synthesis"]["calls"]
        row = {
            "case": name,
            "suite": suite,
            "before": old["synthesis_status"],
            "display": mode,
            "native_prose": syn["status"],
            "source_regions": len(ids),
            "covered_ledger_regions": len(finding_ids & ids),
            "topic_linked_regions": len(topic_ids & ids),
            "rendered_excerpt_count": len(content.summary_evidence),
            "current_decisions": len(content.decisions),
            "actions": len(content.action_items),
            "ledger_and_extraction_equal": all(
                run["content"][k] == old[k] for k in ("findings", "decisions", "action_items")
            ),
            "accepted_prose_equal": content.executive_summary == old["executive_summary"]
            if old["synthesis_status"] == "draft"
            else None,
            "raw_calls_equal": [(c["stage"], c.get("raw")) for c in syn["calls"]]
            == [(c["stage"], c.get("raw")) for c in prior_calls],
            "source_evidence_valid": True,
            "previously_accepted_regressed": old["synthesis_status"] == "draft" and mode != "draft",
            "rejections": syn["rejected_attempts"],
            "audit_labels": dict(
                Counter(
                    v
                    for c in syn["calls"]
                    if c["stage"] == "audit" and isinstance(c.get("raw"), dict)
                    for v in c["raw"].get("claims", {}).values()
                )
            ),
            "seconds": run["seconds"],
            "minimum_available_bytes": metrics["minimum_system_available_bytes"],
            "peak_gpu_mib": metrics["peak_gpu_mib"],
            "placement": metrics["placement"],
            "resource_pass": metrics["minimum_system_available_bytes"] >= 2 * 1024**3
            and metrics["peak_gpu_mib"] <= 3584,
        }
        if name in expectations:
            expected = expectations[name]
            row["mechanical_reference_match"] = all(
                {e.region_id for c in items for e in c.evidence} == set(expected[k])
                for items, k in (
                    (content.decisions, "current_decision_regions"),
                    (content.action_items, "action_regions"),
                )
            )
        rows.append(row)
        reviewer_runs.append({"case": name, "suite": suite, "run": run})
    write(destination / "comparison.json", {"groups": dict(counts), "cases": rows})
    package_dir = destination / "offline-review"
    package, mapping = build(package_dir, reviewer_runs)

    def blank(role):
        return ReviewRecord.model_validate_json(
            (package_dir / ("reviewer-" + role) / "response.blank.json").read_bytes()
        )

    write(destination / "human-evaluation.json", analyze(package, blank("A"), blank("B"), mapping))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    evaluate(args.native, args.output)
