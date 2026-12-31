"""Synthetic arithmetic/UI fixtures only. Never writes judgments into the real review package."""

import json

import pytest
from pydantic import ValidationError

from scripts.analyze_meeting_independent_review import analyze, human_summary, kappa
from scripts.meeting_review_contract import (
    ReviewRecord,
    blank_record,
    content_hash,
    validate_package,
    validate_record,
)
from scripts.prepare_meeting_independent_review import blind_case, build


def test_package(n=2):
    items = []
    for i in range(n):
        item = {
            "case_id": f"QA-{i}",
            "source": [{"id": "s001", "text": "متن ساختگی آزمون نرم‌افزار"}],
            "executive_summary_text": "گزارش ساختگی",
            "report": {
                "summary": [{"id": "E01", "text": "گزارش ساختگی", "evidence": []}],
                "topics": [],
                "decisions": [{"id": "D01", "text": "مصوبهٔ ساختگی", "evidence": []}],
                "actions": [
                    {
                        "id": "A01",
                        "text": "کار ساختگی",
                        "evidence": [],
                        "owner": None,
                        "deadline": None,
                    }
                ],
            },
            "raw_model_attempts": [],
            "raw_source_map": {},
        }
        item["case_hash"] = content_hash(item)
        items.append(item)
    return {
        "package_id": "QA-NOT-REAL",
        "dataset_sha256": content_hash(items),
        "test_only": True,
        "cases": items,
    }


test_package.__test__ = False


def record(package, role="A", completed=0):
    raw = blank_record(package, role)
    raw["reviewer"].update(
        name="SYNTHETIC QA " + role, independent_of_development=True, persian_proficient=True
    )
    for c in raw["cases"][:completed]:
        c.update(
            status="submitted",
            source_confirmed=True,
            claims_confirmed=True,
            errors_confirmed=True,
            reference_saved_at="2026-01-01T00:00:00Z",
            submitted_at="2026-01-01T01:00:00Z",
            resolution_notes="Synthetic QA only",
        )
        c["reference_decisions"] = [
            {
                "id": "RD01",
                "text": "مصوبهٔ آزمون",
                "source_ids": ["s001"],
                "owner": None,
                "deadline": None,
            }
        ]
        c["reference_actions"] = [
            {
                "id": "RA01",
                "text": "کار آزمون",
                "source_ids": ["s001"],
                "owner": None,
                "deadline": None,
            }
        ]
        c["reference_topics"] = [
            {
                "id": "RT01",
                "text": "موضوع آزمون",
                "source_ids": ["s001"],
                "importance": "essential",
                "coverage": "yes",
            }
        ]
        for r in c["ratings"].values():
            r.update(choice="rated", score=5)
        for group, ref in (("decisions", "RD01"), ("actions", "RA01")):
            c[group][0].update(
                verdict="correct", reference_id=ref, owner_correct=True, deadline_correct=True
            )
        c["claims"] = [
            {
                "id": "C01",
                "text": "ادعای آزمون",
                "source_ids": ["s001"],
                "output_ids": ["E01"],
                "support": "supported",
                "note": "",
            }
        ]
    return ReviewRecord.model_validate_json(json.dumps(raw))


def mapping(package):
    return [
        {
            "case_id": c["case_id"],
            "automatic_group": "accepted_model_draft" if i % 2 else "conservative_fallback",
        }
        for i, c in enumerate(package["cases"])
    ]


def test_blank_templates_never_contain_human_judgments():
    package = test_package()
    for role in ("A", "B", "ADJUDICATOR"):
        raw = blank_record(package, role)
        r = ReviewRecord.model_validate_json(json.dumps(raw))
        assert r.reviewer.name is None and r.reviewer.independent_of_development is None
        assert all(c.status == "pending" and not c.source_confirmed for c in r.cases)
        assert all(
            v.choice is None and v.score is None for c in r.cases for v in c.ratings.values()
        )
        assert all(not c.reference_decisions and not c.claims and not c.errors for c in r.cases)
        assert all(m.verdict is None for c in r.cases for m in (*c.decisions, *c.actions))


def test_pending_does_not_turn_missing_responses_into_zero_errors_or_perfect_accuracy():
    p = test_package()
    result = analyze(p, record(p), record(p, "B"), mapping(p), _test=True)
    assert result["progress"]["A"]["submitted"] == 0
    assert result["per_reviewer_human_metrics"]["A"]["critical_errors"] is None
    assert result["per_reviewer_human_metrics"]["A"]["decisions"] is None
    assert result["accepted_vs_fallback_human_comparison"] is None
    assert result["reviewer_agreement"]["ratings"]["factual_correctness"]["kappa"] is None
    assert result["recommended_gate"]["status"] == "pending"


def test_synthetic_ui_records_are_rejected_by_normal_analysis():
    p = test_package()
    with pytest.raises(ValueError, match="Synthetic QA"):
        analyze(p, record(p, completed=2), record(p, "B", 2), mapping(p))


def test_removing_only_response_test_marker_cannot_turn_qa_into_human_evaluation():
    p = test_package(1)
    a, b = record(p, completed=1), record(p, "B", 1)
    a.test_only = b.test_only = False
    with pytest.raises(ValueError, match="Synthetic QA"):
        analyze(p, a, b, mapping(p))


def test_precision_recall_are_one_to_one_and_unmatched_reference_counts_as_missing():
    p = test_package(1)
    r = record(p, completed=1)
    c = r.cases[0]
    c.reference_decisions.append(c.reference_decisions[0].model_copy(update={"id": "RD02"}))
    validate_record(r, p, allow_test=True)
    metrics = human_summary(r.cases)
    assert metrics["decisions"]["precision"] == 1
    assert metrics["decisions"]["recall"] == 0.5
    assert metrics["decisions"]["unmatched_reference_items"] == 1


def test_uncertain_item_and_claim_do_not_inflate_precision_or_claim_support():
    p = test_package(1)
    r = record(p, completed=1)
    r.cases[0].decisions[0].verdict = "uncertain"
    r.cases[0].decisions[0].note = "Synthetic uncertainty"
    r.cases[0].claims[0].support = "uncertain"
    r.cases[0].claims[0].note = "Synthetic uncertainty"
    validate_record(r, p, allow_test=True)
    metrics = human_summary(r.cases)
    assert metrics["decisions"]["precision"] is None
    assert metrics["unsupported_claims"]["frequency"] is None
    assert metrics["unsupported_claims"]["lower_bound"] == 0
    assert metrics["unsupported_claims"]["upper_bound"] == 1


@pytest.mark.parametrize(
    "mutation,match",
    [
        (lambda r: setattr(r, "dataset_sha256", "wrong"), "different frozen"),
        (lambda r: setattr(r.cases[0], "case_hash", "wrong"), "hash mismatch"),
        (lambda r: r.cases.append(r.cases[0]), "exactly once"),
        (lambda r: r.cases[0].reference_decisions[0].source_ids.append("foreign"), "Foreign"),
        (lambda r: setattr(r.reviewer, "independent_of_development", False), "independent"),
        (lambda r: setattr(r.cases[0], "errors_confirmed", False), "error inventory"),
        (
            lambda r: setattr(r.cases[0].ratings["factual_correctness"], "choice", None),
            "Choose a score",
        ),
    ],
)
def test_completed_response_validation_fails_closed(mutation, match):
    p = test_package(1)
    r = record(p, completed=1)
    mutation(r)
    with pytest.raises(ValueError, match=match):
        validate_record(r, p, allow_test=True)


def test_duplicate_correct_matches_are_not_double_counted():
    p = test_package(1)
    d = p["cases"][0]["report"]["decisions"]
    d.append({**d[0], "id": "D02"})
    p["cases"][0]["case_hash"] = content_hash(
        {k: v for k, v in p["cases"][0].items() if k != "case_hash"}
    )
    p["dataset_sha256"] = content_hash(p["cases"])
    r = record(p, completed=1)
    r.cases[0].decisions[1] = r.cases[0].decisions[0].model_copy(update={"item_id": "D02"})
    with pytest.raises(ValueError, match="one-to-one"):
        validate_record(r, p, allow_test=True)


def test_material_owner_error_requires_critical_classification():
    p = test_package(1)
    r = record(p, completed=1)
    m = r.cases[0].actions[0]
    m.verdict, m.owner_correct, m.note = "incorrect", False, "Synthetic owner mismatch"
    with pytest.raises(ValueError, match="critical error"):
        validate_record(r, p, allow_test=True)


def test_schema_rejects_scores_outside_scale_and_undeclared_properties():
    raw = blank_record(test_package(), "A")
    raw["cases"][0]["ratings"]["factual_correctness"]["score"] = 6
    with pytest.raises(ValidationError):
        ReviewRecord.model_validate_json(json.dumps(raw))
    raw["cases"][0]["ratings"]["factual_correctness"]["score"] = True
    with pytest.raises(ValidationError):
        ReviewRecord.model_validate_json(json.dumps(raw))


def test_agreement_requires_sufficient_pairs_and_constant_marginals_are_undefined():
    assert kappa([(5, 5)] * 9, ordinal=True)["kappa"] is None
    same = kappa([(5, 5)] * 10, ordinal=True)
    assert same["exact_agreement"] == 1 and same["kappa"] is None
    assert same["status"] == "undefined_constant_marginals"
    varied = [(1, 1), (2, 2), (3, 3), (4, 4), (5, 5)] * 2
    assert kappa(varied, ordinal=True)["kappa"] == 1
    assert kappa([(True, False), (False, True)] * 5)["kappa"] == -1


def test_group_comparison_waits_for_both_complete_and_never_pools_different_reference_inventories():
    p = test_package(2)
    a, b = record(p, completed=2), record(p, "B", 1)
    assert analyze(p, a, b, mapping(p), _test=True)["accepted_vs_fallback_human_comparison"] is None
    b = record(p, "B", 2)
    result = analyze(p, a, b, mapping(p), _test=True)
    assert (
        result["accepted_vs_fallback_human_comparison"]["A"]["conservative_fallback"][
            "submitted_cases"
        ]
        == 1
    )
    assert result["adjudicated_human_metrics"] is None
    assert result["recommended_gate"]["status"] == "pending"


def test_one_person_cannot_fill_two_independent_roles():
    p = test_package(1)
    a, b = record(p, completed=1), record(p, "B", 1)
    b.reviewer.name = a.reviewer.name
    with pytest.raises(ValueError, match="same named person"):
        analyze(p, a, b, mapping(p), _test=True)


def test_dataset_changes_and_mapping_swaps_are_detected():
    p = test_package(1)
    validate_package(p)
    p["cases"][0]["source"][0]["text"] = "tampered"
    with pytest.raises(ValueError, match="digest mismatch"):
        validate_package(p)


def test_independent_display_order_does_not_change_dataset_identity():
    p = test_package(2)
    p["cases"].reverse()
    validate_package(p)
    validate_record(record(p), p, allow_test=True)


def synthetic_run():
    text = '</script><img src=x onerror="alert(1)"> متن آزمون ساختگی'
    return {
        "source": {"regions": [{"id": "qa-original-secret", "text": text}]},
        "content": {
            "executive_summary": "خلاصهٔ ساختگی\n\nبدون داوری واقعی",
            "main_topics": [],
            "decisions": [],
            "action_items": [],
            "summary_evidence": [],
            "synthesis_status": "draft",
        },
        "metrics": {
            "synthesis": {
                "calls": [{"stage": "synthesis", "raw": {"text": text}}],
                "unit_sources": {"g0": ["qa-original-secret"]},
            }
        },
    }


def test_blinding_preserves_words_and_evidence_but_removes_provenance_labels(tmp_path):
    run = synthetic_run()
    item, region_ids = blind_case(run, "J-001")
    assert item["source"][0]["text"] == run["source"]["regions"][0]["text"]
    assert item["executive_summary_text"] == run["content"]["executive_summary"]
    assert region_ids == {"qa-original-secret": "s001"}
    out = tmp_path / "synthetic-review-only"
    package, _ = build(
        out,
        [{"case": "qa-original-secret", "suite": "synthetic_software_test", "run": run}],
        test_only=True,
    )
    validate_package(package)
    page = (out / "reviewer-A/index.html").read_text(encoding="utf-8")
    assert "qa-original-secret" not in page and "synthesis_status" not in page
    assert "automatic_group" not in page
    assert "</script><img src=x" not in page
    assert "\\u003c/script" in page
    assert (out / "reviewer-A/response.blank.json").read_bytes() != (
        out / "reviewer-B/response.blank.json"
    ).read_bytes()
    with pytest.raises(ValueError, match="Preserve existing"):
        build(out, [], test_only=True)


def test_adjudication_is_human_record_not_average_of_two_scores():
    p = test_package(10)
    a, b = record(p, completed=10), record(p, "B", 10)
    result = analyze(p, a, b, mapping(p), _test=True)
    assert result["adjudicated_human_metrics"] is None
    adjudicator = record(p, "ADJUDICATOR", 10)
    result = analyze(p, a, b, mapping(p), adjudicator, _test=True)
    assert result["adjudicated_human_metrics"]["submitted_cases"] == 10
    assert result["status"] == "synthetic_software_test_not_human_evaluation"
    assert result["human_validation_claimed"] is False


def test_unsupported_frequency_and_weighted_topic_partial_credit_are_human_counts():
    p = test_package(1)
    r = record(p, completed=1)
    c = r.cases[0]
    c.claims.append(
        c.claims[0].model_copy(
            update={
                "id": "C02",
                "text": "ادعای دیگر آزمون",
                "support": "unsupported",
                "note": "QA only",
            }
        )
    )
    c.reference_topics[0].coverage = "partial"
    validate_record(r, p, allow_test=True)
    summary = human_summary(r.cases)
    assert summary["unsupported_claims"]["frequency"] == 0.5
    assert summary["topic_coverage"]["weighted_coverage"] == 0.5
    assert summary["topic_coverage"]["essential_coverage"] == 0


def test_cannot_assess_does_not_become_failed_quality_score_or_gate_pass():
    p = test_package(10)
    a, b, adj = record(p, completed=10), record(p, "B", 10), record(p, "ADJUDICATOR", 10)
    adj.cases[0].ratings["factual_correctness"].choice = "cannot_assess"
    adj.cases[0].ratings["factual_correctness"].score = None
    adj.cases[0].ratings["factual_correctness"].note = "Synthetic ambiguity"
    result = analyze(p, a, b, mapping(p), adj, _test=True)
    assert result["recommended_gate"]["checks"]["all_dimension_scores_at_least_4"] is None
    assert result["recommended_gate"]["status"] == "pending_undefined_metrics"


def test_identical_atomic_claims_are_not_counted_twice():
    p = test_package(1)
    r = record(p, completed=1)
    r.cases[0].claims.append(r.cases[0].claims[0].model_copy(update={"id": "C02"}))
    with pytest.raises(ValueError, match="identical human claim twice"):
        validate_record(r, p, allow_test=True)
