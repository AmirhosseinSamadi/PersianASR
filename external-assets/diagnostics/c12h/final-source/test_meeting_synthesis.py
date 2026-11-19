"""Adversarial source/claim contracts; passing is not independent Persian review."""

import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from persianasr.meeting import AnalysisInput, AnalysisRegion, verify
from persianasr.meeting_facts import build_report, finding, prepare_regions
from persianasr.meeting_local import LocalInferenceError
from persianasr.meeting_synthesis import fallback, guard, numbers, synthesize, topic_units


def ledger(texts, kinds):
    source = AnalysisInput(
        job_id=uuid4(),
        transcript_id=uuid4(),
        draft_revision=0,
        original_fingerprint="0" * 64,
        regions=tuple(AnalysisRegion(id=f"r{i}", text=t) for i, t in enumerate(texts)),
    )
    findings = tuple(
        finding(r, refs, k) for (r, refs), k in zip(prepare_regions(source), kinds, strict=True)
    )
    return source, build_report(source, findings, [])


def test_global_structural_dedup_preserves_every_source_and_critical_tail():
    source, report = ledger(
        [f"در بخش {i} کیفیت صدا بررسی شد." for i in range(240)]
        + ["تصویب شد آزمایش متوقف شود.", "لازم است راهنما نوشته شود."],
        ["discussion"] * 240 + ["decision", "task"],
    )
    units = topic_units(report.findings)
    assert len(units) == 3 and len(units[0].evidence) == 240
    restored = fallback(report, units, "rejected")
    verify(restored, source)
    assert restored.decisions == report.decisions and restored.action_items == report.action_items
    assert {e.region_id for t in restored.main_topics for e in t.evidence} == {
        r.id for r in source.regions
    }
    assert all(
        c.text in restored.executive_summary for c in (*report.decisions, *report.action_items)
    )
    assert not any(w in restored.executive_summary for w in ("needs_review", "طبقه‌بند"))


def test_dedup_does_not_strip_meaningful_amounts_or_merge_unrelated_evidence():
    _, report = ledger(
        ["هزینه ۱۰۰ تومان است.", "هزینه ۲۰۰ تومان است.", "جلسه شنبه است."],
        ["discussion"] * 3,
    )
    assert len(topic_units(report.findings)) == 3


@pytest.mark.parametrize(
    "text,expected",
    [
        ("پانزده میلیون یا پنجاه میلیون", {"15000000", "50000000"}),
        ("سی ثانیه و ۳۶۰۰ ثانیه و 6 دقیقه", {"30", "3600", "6"}),
        ("بیست و پنج میلیون تومان", {"25000000"}),
        ("یک گزارش و یک دقیقه", {"1"}),
        ("۲٫۵ ثانیه", {"2.5"}),
    ],
)
def test_numeric_guard_understands_script_and_spelling_without_conversions(text, expected):
    assert numbers(text) == expected


REGRESSIONS = json.loads(
    (Path(__file__).parents[1] / "fixtures/meeting-quality-regressions.fa.json").read_text(
        encoding="utf-8"
    )
)


@pytest.mark.parametrize("row", REGRESSIONS, ids=lambda r: r["id"])
def test_separate_paraphrased_adversarial_claims(row):
    _, report = ledger(row["source"], row["kinds"])
    assert bool(guard(row["candidate"], topic_units(report.findings))) == row["reject"]


class Server:
    def __init__(self, candidate, *, audit=True, ram=3 * 1024**3, error=None):
        self.candidate, self.audit, self.error = candidate, audit, error
        self.sampler = SimpleNamespace(samples=[{"system_available": ram}])
        self.count = 0

    def prompt(self, data):
        self.data = data
        return json.dumps(data)

    def token_count(self, prompt):
        return 300

    def complete(self, prompt, *, output_tokens):
        self.count += 1
        if self.error:
            raise LocalInferenceError(self.error)
        self.last_completion = {"timings": {}}
        if "claims" in self.data:
            return json.dumps(
                {
                    "claims": {
                        c["id"]: "supported" if self.audit else "insufficient"
                        for c in self.data["claims"]
                    },
                    "critical_coverage": self.audit,
                }
            )
        return json.dumps(self.candidate)


def cfg(**changes):
    return SimpleNamespace(
        **{
            "synthesis_max_calls": 4,
            "synthesis_output_tokens": 1024,
            "safety_tokens": 128,
            "context_tokens": 4096,
            **changes,
        }
    )


def candidate(text="نگار گزارش را تا شنبه آماده می‌کند."):
    return {
        "topics": [{"text": "آماده‌سازی گزارش", "ids": ["g0"]}],
        "sentences": [{"text": text, "ids": ["g0"]}],
    }


def test_synthesis_is_additive_draft_and_memory_failure_is_explicit():
    source, report = ledger(["نگار گفت من گزارش را تا شنبه آماده می‌کنم."], ["task"])
    result, metrics = synthesize(
        Server(candidate(), ram=1024**3), source, report, cfg(), lambda **k: None
    )
    assert result.synthesis_status == "draft" and len(metrics["calls"]) == 2
    assert result.findings == report.findings and result.action_items == report.action_items
    assert not metrics["resource_gate_passed"]
    assert metrics["independent_human_review"] == "pending"
    assert any("پذیرش منابع رد" in w for w in result.warnings)
    verify(result, source)


@pytest.mark.parametrize(
    "bad",
    [
        candidate("نگار گزارش را آماده می‌کند."),
        {"topics": [{"text": "گزارش", "ids": ["foreign"]}], "sentences": []},
        {"topics": [], "sentences": []},
    ],
)
def test_rejected_synthesis_is_bounded_and_preserves_conservative_ledger(bad):
    source, report = ledger(["نگار گفت من گزارش را تا شنبه آماده می‌کنم."], ["task"])
    result, metrics = synthesize(Server(bad), source, report, cfg(), lambda **k: None)
    assert result.synthesis_status == "fallback_needs_review"
    assert len(metrics["calls"]) <= 4 and metrics["rejected_attempts"]
    assert result.action_items == report.action_items
    verify(result, source)


def test_audit_disagreement_never_becomes_approved_and_uses_at_most_four_calls():
    source, report = ledger(["نگار گفت من گزارش را تا شنبه آماده می‌کنم."], ["task"])
    result, metrics = synthesize(
        Server(candidate(), audit=False), source, report, cfg(), lambda **k: None
    )
    assert result.synthesis_status == "fallback_needs_review" and len(metrics["calls"]) == 4


def test_context_limit_does_not_truncate_sources_or_call_model():
    source, report = ledger(["هنوز تصمیمی نگرفتیم."], ["no_decision"])
    server = Server(candidate())
    result, metrics = synthesize(server, source, report, cfg(context_tokens=500), lambda **k: None)
    assert server.count == 0 and not metrics["calls"]
    assert len(result.main_topics) == 1 and result.findings == report.findings


@pytest.mark.parametrize(
    "error", ["cancelled", "critical RAM pressure", "runtime exited", "deadline"]
)
def test_runtime_safety_failures_propagate(error):
    source, report = ledger(["لازم است گزارش آماده شود."], ["task"])
    with pytest.raises(LocalInferenceError, match=error):
        synthesize(Server(candidate(), error=error), source, report, cfg(), lambda **k: None)


def test_identical_topic_titles_merge_without_erasing_raw_output_or_evidence():
    source, report = ledger(["شاید بهتر باشد مسیر دیگری بررسی شود."], ["proposal"])
    data = {
        "topics": [{"text": "بررسی مسیر", "ids": ["g0"]}] * 2,
        "sentences": [{"text": "بررسی مسیر دیگری پیشنهاد شد.", "ids": ["g0"]}],
    }
    result, metrics = synthesize(Server(data), source, report, cfg(), lambda **k: None)
    assert result.main_topics and not result.decisions and not result.action_items
    assert result.synthesis_status == "draft" and len(result.main_topics) == 1
    assert len(metrics["calls"][0]["raw"]["topics"]) == 2
    assert metrics["validation_records"][0]["identical_topic_titles_merged"] == 1
    assert {e.region_id for t in result.main_topics for e in t.evidence} == {"r0"}


@pytest.mark.parametrize(
    "text,expected",
    [
        ("پانزده یا پنجاه میلیون", {"15000000", "50000000"}),
        ("دو میلیون و پانصد هزار", {"2500000"}),
        ("سی و شصت دقیقه", {"30", "60"}),
        ("یک میلیون و دو میلیون", {"1000000", "2000000"}),
        ("۰ میلیون", {"0"}),
        ("یک دو دقیقه", {"1", "2"}),
        ("در تاریخ ۱۴۰۵/۰۲/۰۳", {"1405/02/03"}),
    ],
)
def test_shared_units_compounds_and_dates_are_not_invented_or_added(text, expected):
    assert numbers(text) == expected


@pytest.mark.parametrize(
    "text,kind,candidate,reject",
    [
        ("مسئول مشخص نیست.", "uncertain", "مسئولیت این کار نامشخص است.", False),
        ("لازم است گزارش نوشته شود.", "task", "توسط نسترن گزارش نوشته می‌شود.", True),
        (
            "نمی‌دانیم چه کسی این کار را انجام می‌دهد.",
            "uncertain",
            "کسی این کار را انجام نمی‌دهد.",
            True,
        ),
        (
            "بودجه ده میلیون است. خرید متوقف است.",
            "discussion",
            "خرید به دلیل بودجه متوقف است.",
            True,
        ),
        ("کار به دلیل تأخیر متوقف شد.", "discussion", "کار به دلیل تأخیر متوقف شد.", False),
        ("لازم است راهنما نوشته شود؛ موعد مشخص نیست.", "task", "مدت آن مشخص نیست.", True),
        ("شاید بودجه بیشتر شود.", "proposal", "افزایش بودجه هنوز مشخص نیست.", False),
    ],
)
def test_validator_false_positives_are_fixed_without_losing_factual_guards(
    text, kind, candidate, reject
):
    _, report = ledger([text], [kind])
    assert bool(guard(candidate, topic_units(report.findings))) == reject


def test_multi_fact_source_can_support_distinct_topics_and_duplicate_sentences_still_fail():
    source, report = ledger(["هزینه ده میلیون است و کارگاه شنبه برگزار می‌شود."], ["discussion"])
    data = {
        "topics": [{"text": "هزینه کارگاه", "ids": ["g0"]}, {"text": "زمان کارگاه", "ids": ["g0"]}],
        "sentences": [{"text": "هزینه ده میلیون است و کارگاه شنبه برگزار می‌شود.", "ids": ["g0"]}],
    }
    result, _ = synthesize(Server(data), source, report, cfg(), lambda **k: None)
    assert result.synthesis_status == "draft" and len(result.main_topics) == 2
    data["sentences"] *= 2
    result, metrics = synthesize(Server(data), source, report, cfg(), lambda **k: None)
    assert result.synthesis_status == "fallback_needs_review"
    assert any("duplicate sentences" in e for e in metrics["errors"])


def test_word_containing_ya_is_not_a_numeric_alternative_but_real_choices_remain_required():
    from persianasr.meeting_synthesis import numerical_alternatives, required_numbers

    assert numerical_alternatives("نیاز به دو جلسه و سه گزارش داریم.") == set()
    assert required_numbers("محدودیت ۳۶۰۰ ثانیه یا ۶ دقیقه و ۱۰۰ مگابایت است.") == {
        "3600",
        "6",
        "100",
    }


def test_named_active_doer_survives_announcement_but_passive_attribution_does_not():
    _, report = ledger(["نگار گفت من راهنما را می‌نویسم."], ["task"])
    units = topic_units(report.findings)
    assert not guard("نگار اعلام کرد که راهنما را می‌نویسد.", units)
    assert guard("نگار اعلام کرد که راهنما نوشته می‌شود.", units)
    assert not guard("نگار اعلام کرده است که راهنما را می‌نویسد.", units)
    assert guard("نگار اعلام کرده است که راهنما نوشته می‌شود.", units)


def test_negation_and_purpose_connectors_do_not_invent_nine_or_a_numeric_limit():
    from persianasr.meeting_synthesis import required_numbers

    assert numbers("باید ببینیم که مشکل حل شده یا نه.") == set()
    assert numbers("نه، این گزینه را نمی‌پذیریم.") == set()
    assert numbers("هشت یا نه میلیون") == {"8000000", "9000000"}
    assert required_numbers("تا ببینیم که مشکل حل شده یا نه، دو دقیقه صحبت می‌کنیم.") == set()
    assert required_numbers("تا ۳۶۰۰ ثانیه به چیزی حدود ۶ دقیقه می‌توان ضبط کرد.") == {"3600", "6"}


def test_topic_ordinals_are_removed_only_from_explicit_label_prefixes():
    from persianasr.meeting_synthesis import consolidate_topics

    raw = {
        "topics": [{"text": "مورد ۱: بودجه ۲۰ میلیون", "ids": ["g0"]}],
        "sentences": [{"text": "بودجه ۲۰ میلیون است.", "ids": ["g0"]}],
    }
    result = consolidate_topics(raw)
    assert result["topics"][0]["text"] == "بودجه ۲۰ میلیون"
    assert raw["topics"][0]["text"].startswith("مورد ۱:")


def test_actual_alternatives_cannot_be_rewritten_as_a_continuous_range():
    _, report = ledger(["هزینه شاید بیست یا هشتاد میلیون باشد."], ["proposal"])
    assert guard("هزینه شاید بین بیست تا هشتاد میلیون باشد.", topic_units(report.findings))


def test_conservative_fallback_prioritizes_late_material_facts_without_counting_as_draft():
    source, report = ledger(
        [f"موضوع کوتاه بخش {i} مطرح شد." for i in range(12)]
        + ["سقف ضبط ۹۰۰ ثانیه است.", "اگر نتیجه مناسب باشد، مرحلهٔ بعد بررسی می‌شود."],
        ["discussion"] * 13 + ["tentative"],
    )
    result = fallback(report, topic_units(report.findings), "rejected")
    assert "۹۰۰" in result.executive_summary and "اگر نتیجه" in result.executive_summary
    assert result.synthesis_status == "fallback_needs_review"
    assert len({e.region_id for c in result.main_topics for e in c.evidence}) == 14
    verify(result, source)


def test_continuation_grouping_retains_all_source_quotes_and_does_not_merge_actions():
    source, report = ledger(
        ["زمان پردازش زیاد بود", "و تجربهٔ کاربری مناسب نبود", "لازم است گزارش نوشته شود."],
        ["discussion", "discussion", "task"],
    )
    units = topic_units(report.findings)
    assert len(units) == 2 and len(units[0].evidence) == 2 and len(units[1].evidence) == 1
    verify(fallback(report, units, "rejected"), source)
