"""Summarize actual native evaluation artifacts; never fabricate semantic accuracy."""

import json

from persianasr.meeting import AnalysisContent, AnalysisInput, verify
from scripts.acquire_meeting_assets import ASSETS, ROOT


def main():
    dataset = json.loads((ROOT / "examples/meeting-evaluation.fa.json").read_text(encoding="utf-8"))
    results = []
    for case in dataset["cases"]:
        path = ASSETS / "diagnostics" / f"{case['id']}-37layers-4096ctx.json"
        value = json.loads(path.read_text(encoding="utf-8"))
        row = {
            "case": case["id"],
            "status": value["status"],
            "elapsed_seconds": value["elapsed_seconds"],
            "human_reference_review": case["human_review_status"],
        }
        if value["status"] == "completed":
            source = AnalysisInput.model_validate_json(json.dumps(value["source"]))
            content = AnalysisContent.model_validate_json(json.dumps(value["content"]))
            verify(content, source)
            claims = (*content.main_topics, *content.decisions, *content.action_items)
            refs = {r.region_id for c in claims for r in c.evidence}
            row.update(
                structural_evidence_valid=True,
                claim_count=len(claims),
                evidence_count=sum(len(c.evidence) for c in claims),
                decision_count=len(content.decisions),
                action_count=len(content.action_items),
                reference_decision_count=len(case["reference_decisions"]),
                reference_action_count=len(case["reference_actions"]),
                decisions_empty_despite_reference=bool(case["reference_decisions"])
                and not content.decisions,
                actions_empty_despite_reference=bool(case["reference_actions"])
                and not content.action_items,
                summary_characters=len(content.executive_summary),
                exact_owner_deadline_recovery=[
                    {
                        "expected_owner": a["responsible_person"],
                        "expected_deadline": a["due_date"],
                        "recovered": any(
                            p.responsible_person == a["responsible_person"]
                            and p.due_date == a["due_date"]
                            for p in content.action_items
                        ),
                        "action_text_semantic_match_evaluated": False,
                    }
                    for a in case["reference_actions"]
                ],
                referenced_source_ids=sorted(refs),
                metrics=value["metrics"],
            )
            if case["id"] == "no_decisions":
                row["negative_case_no_decisions"] = not content.decisions
            if case["id"] == "ambiguous":
                row["ambiguous_owners_remain_null"] = all(
                    a.responsible_person is None for a in content.action_items
                )
                row["ambiguous_owner_check_has_actions"] = bool(content.action_items)
            if case["id"] == "long":
                critical = {
                    r.region_id
                    for c in (*content.decisions, *content.action_items)
                    for r in c.evidence
                }
                row["terminal_decision_and_action_regions_retained"] = {"r241", "r242"} <= critical
        else:
            row["error"] = value["error"]
        results.append(row)
    summary = {
        "evaluation_kind": "real local model; automated structural and exact-value checks only",
        "independent_human_review": "pending",
        "cases": results,
        "semantic_scores": {
            k: None
            for k in [
                "factual_correctness",
                "topic_coverage",
                "decision_precision",
                "decision_recall",
                "action_precision",
                "action_recall",
                "owner_accuracy",
                "deadline_accuracy",
                "semantic_citation_support_rate",
                "unsupported_claim_rate",
            ]
        },
        "known_qualitative_limits": [
            "Small unreviewed synthetic dataset; not recognition accuracy.",
            "Source quotes do not prove entailment or decision/action classification.",
            "Persian style/mixed-script names and implicit commitments require human review.",
            "Literal-source guardrails can lower recall; resource headroom must be reviewed.",
            "Exact owner/deadline values do not establish a correct action description.",
            "An empty action array passes no-invented-owner checks vacuously; inspect counts.",
        ],
    }
    (ASSETS / "diagnostics/evaluation-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("Wrote actual evaluation summary; human accuracy scores remain null.")


if __name__ == "__main__":
    main()
