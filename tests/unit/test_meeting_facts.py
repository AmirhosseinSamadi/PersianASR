"""Evidence-first invariants; deterministic checks do not claim semantic accuracy."""

import json
from uuid import uuid4

import pytest

from persianasr.meeting import AnalysisContent, AnalysisInput, AnalysisRegion, FactFinding, verify
from persianasr.meeting_facts import build_report, finding, prepare_regions, slot_map, source_kind


def source(*texts):
    return AnalysisInput(
        job_id=uuid4(),
        transcript_id=uuid4(),
        draft_revision=0,
        original_fingerprint="0" * 64,
        regions=tuple(AnalysisRegion(id=f"region-{i}", text=t) for i, t in enumerate(texts)),
    )


def classify(src, kinds):
    return tuple(
        finding(r, refs, k) for (r, refs), k in zip(prepare_regions(src), kinds, strict=True)
    )


def test_factual_wording_is_never_taken_from_model_and_owners_are_local():
    src = source("آرمان گفت من پیش‌نویس را تا پنجشنبه آماده می‌کنم.", "مریم در جلسه حضور دارد.")
    findings = classify(src, ["task", "discussion"])
    report = build_report(src, findings, ["region-0"])
    action = report.action_items[0]
    assert action.text == src.regions[0].text == action.evidence[0].quote
    assert action.responsible_person == "آرمان" and action.due_date == "پنجشنبه"
    bad = findings[0].model_dump()
    bad["text"] = "کار فرد دیگری"
    with pytest.raises(ValueError, match="exact source"):
        FactFinding.model_validate(bad)


@pytest.mark.parametrize(
    "text,kind",
    [
        ("شاید بهتر باشد پایگاه داده عوض شود.", "proposal"),
        ("اگر بودجه برسد من کار را انجام می‌دهم.", "tentative"),
        ("هنوز تصمیمی نگرفتیم.", "no_decision"),
        ("نگار گفت من این کار را نمی‌کنم.", "uncertain"),
        ("کار تکمیل شد.", "completed"),
    ],
)
def test_uncertain_negative_completed_sources_never_become_automatic_tasks(text, kind):
    src = source(text)
    assert source_kind(text) == kind
    findings = classify(src, ["task"])
    result = build_report(src, findings, [])
    assert not result.action_items and not result.decisions
    assert result.findings[0].verification == "contradicted"
    assert result.findings[0].evidence[0].quote == text


def test_disagreement_and_insufficient_evidence_are_retained_for_review():
    src = source("نیاز داریم گزارش را بررسی کنیم.", "لازم است پیش‌نویس آماده شود.")
    report = build_report(src, classify(src, ["decision", "discussion"]), [])
    assert [f.verification for f in report.findings] == [
        "insufficient_evidence",
        "requires_human_review",
    ]
    assert not report.decisions and not report.action_items


def test_unknown_deadline_does_not_delete_known_task_or_owner():
    src = source("نگار گفت من راهنما را می‌نویسم؛ موعد مشخص نشده است.")
    action = build_report(src, classify(src, ["task"]), []).action_items[0]
    assert action.responsible_person == "نگار" and action.due_date is None


@pytest.mark.parametrize(
    "text",
    [
        "نباید هیچ‌یک از این دو زمان را نتیجهٔ قطعی معرفی کنیم.",
        "اندازه‌گیری رطوبت هنوز آماده نیست و نباید مناسب بودن آن را قطعی دانست.",
        "نباید دستگاه را خاموش کنیم.",
    ],
)
def test_negative_modal_does_not_match_the_positive_task_cue(text):
    src = source(text)
    assert source_kind(text) != "task"
    report = build_report(src, classify(src, ["task"]), ["region-0"])
    assert not report.action_items
    assert report.findings[0].verification == "insufficient_evidence"
    assert report.findings[0].evidence[0].quote == text
    assert report.findings[0].responsible_person is None
    assert report.findings[0].due_date is None
    verify(report, src)


@pytest.mark.parametrize(
    "text",
    [
        "باید راهنمای دستگاه نوشته شود.",
        "نباید رقم را قطعی بدانیم؛ باید خطای اندازه‌گیری بررسی شود.",
        "لازم است گزارش نوشته شود؛ مسئول و موعد تعیین نشده است.",
    ],
)
def test_explicit_work_cues_remain_tasks_with_unknown_fields(text):
    src = source(text)
    report = build_report(src, classify(src, ["task"]), ["region-0"])
    assert len(report.action_items) == 1
    assert report.action_items[0].responsible_person is None
    assert report.action_items[0].due_date is None


def test_boundary_cue_and_question_keep_both_original_region_ids():
    src = source("تصویب شد", "آزمایش متوقف شود.")
    findings = classify(src, ["decision", "decision"])
    assert {e.region_id for e in findings[1].evidence} == {"region-0", "region-1"}
    verify(build_report(src, findings, []), src)
    question = source("می‌خواهیم ببینیم", "این مشکل حل شده یا نه")
    findings = classify(question, ["uncertain", "uncertain"])
    assert all("یا نه" in f.text for f in findings)
    assert not build_report(question, findings, ["region-1"]).decisions
    conditional = source("اگر نتیجه مناسب باشد", "بعد به مرحلهٔ آزمایش می‌رویم")
    findings = classify(conditional, ["tentative", "tentative"])
    assert "اگر" in findings[1].text
    assert not build_report(conditional, findings, ["region-1"]).action_items


def test_serialization_and_cross_batch_reconciliation_preserve_unique_findings():
    src = source(
        "تصویب شد آزمایش دوشنبه باشد.",
        *(f"موضوع مستقل شمارهٔ {i} بررسی شد." for i in range(70)),
        "تصمیم قبلی لغو شد؛ اکنون تصویب شد آزمایش پنجشنبه باشد.",
        "پارسا گفت من راهنما را تا جمعه می‌نویسم.",
    )
    kinds = ["decision"] + ["discussion"] * 70 + ["revision", "task"]
    all_findings = classify(src, kinds)
    # Same reconciliation independent of serialization at an arbitrary batch boundary.
    first = [FactFinding.model_validate_json(f.model_dump_json()) for f in all_findings[:35]]
    second = all_findings[35:]
    report = build_report(src, (*first, *second), ["region-1"])
    restored = AnalysisContent.model_validate_json(report.model_dump_json())
    assert len(restored.findings) == len(src.regions) == 73
    assert restored.findings[0].superseded_by == (restored.findings[-2].finding_id,)
    assert len(restored.decisions) == len(restored.action_items) == 1
    assert restored.decisions[0].evidence[0].region_id == "region-71"
    assert restored.action_items[0].evidence[0].region_id == "region-72"
    assert json.loads(report.model_dump_json()) == json.loads(restored.model_dump_json())


def test_ambiguous_supersession_does_not_invent_a_target_or_keep_obsolete_consensus():
    src = source("تصویب شد آزمایش شروع شود.", "تصویب شد خرید انجام شود.", "تصمیم قبلی لغو شد.")
    report = build_report(src, classify(src, ["decision", "decision", "cancellation"]), [])
    assert len(report.findings) == 3 and not report.decisions
    assert all(not f.superseded_by for f in report.findings)
    assert all(f.verification == "requires_human_review" for f in report.findings[:2])


def test_identical_repeated_approval_is_superseded_with_every_original_region_retained():
    src = source(
        "تصویب شد آزمون چهارشنبه باشد.",
        "تصویب شد آزمون چهارشنبه باشد.",
        "تصمیم قبلی لغو شد؛ اکنون تصویب شد آزمون پنجشنبه باشد.",
    )
    report = build_report(src, classify(src, ["decision", "decision", "revision"]), [])
    assert len(report.findings) == 3 and len(report.decisions) == 1
    target = report.findings[2].finding_id
    assert all(f.superseded_by == (target,) for f in report.findings[:2])
    assert report.decisions[0].evidence[0].region_id == "region-2"
    verify(report, src)


def test_nonlocal_owner_and_deadline_are_not_transferred():
    src = source("کاوه گفت من تا جمعه گزارش را می‌نویسم.", "لازم است راهنما نوشته شود.")
    report = build_report(src, classify(src, ["task", "task"]), [])
    assert report.action_items[1].responsible_person is None
    assert report.action_items[1].due_date is None


def test_compact_keys_retain_bijection_for_long_uuid_region_ids():
    src = source("تصویب شد شروع کنیم.", "لازم است گزارش نوشته شود.")
    src = src.model_copy(
        update={
            "regions": tuple(r.model_copy(update={"id": "r-" + str(uuid4())}) for r in src.regions)
        }
    )
    prepared = prepare_regions(src)
    keys = slot_map(prepared)
    assert set(keys) == {"s0", "s1"}
    assert list(keys.values()) == [r.id for r in src.regions]
    report = build_report(src, classify(src, ["decision", "task"]), list(keys.values()))
    assert report.action_items[0].evidence[0].region_id == src.regions[1].id


def test_investigative_question_is_reviewable_not_an_automatic_assignment():
    src = source("باید ببینیم که برنامه چگونه کار می‌کند.", "آیا نتیجه درست است؟")
    report = build_report(src, classify(src, ["task", "discussion"]), [])
    assert not report.action_items and len(report.findings) == 2
    assert report.findings[0].verification == "contradicted"
    # A decision to investigate is still an explicit decision, even with a question object.
    decision = source("تصویب شد بررسی کنیم آیا نتیجه درست است.")
    assert build_report(decision, classify(decision, ["decision"]), []).decisions


def test_composed_report_quotes_current_state_and_preserves_cancellation_history():
    from persianasr.meeting_facts import compose_from_evidence

    src = source("تصویب شد انتشار دوشنبه باشد.", "تصمیم قبلی لغو شد.", "شاید دوباره بررسی کنیم.")
    findings = classify(src, ["decision", "cancellation", "tentative"])
    base = build_report(src, findings, [r.id for r in src.regions])
    rejected = base.model_copy(update={"synthesis_status": "fallback_needs_review"})
    result = compose_from_evidence(rejected, src)
    assert result.synthesis_status == "evidence_composed"
    assert result.findings == base.findings and result.decisions == base.decisions == ()
    assert "لغو ثبت‌شده" in result.executive_summary and "دوشنبه" not in result.executive_summary
    assert result.summary_evidence and all(c.evidence for c in result.summary_evidence)
    assert verify(result, src) == result
    assert compose_from_evidence(base, src) is base


def test_composer_keeps_fallback_without_a_complete_ledger_or_safe_excerpt():
    from persianasr.meeting_facts import compose_from_evidence

    src = source("متن " * 185)
    base = build_report(src, classify(src, ["discussion"]), [])
    rejected = base.model_copy(update={"synthesis_status": "fallback_needs_review"})
    assert compose_from_evidence(rejected, src) is rejected
    missing = rejected.model_copy(update={"findings": ()})
    assert compose_from_evidence(missing, src) is missing
