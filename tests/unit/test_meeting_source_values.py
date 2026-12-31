import pytest

from persianasr import meeting_values
from persianasr.meeting_adapter import AdaptationError
from persianasr.meeting_compact import expand, grammar
from persianasr.meeting_intelligence import SnapshotRegion
from persianasr.meeting_semantics import plan, reconcile


def regions(*texts):
    return {
        slot: SnapshotRegion(id=f"r-{slot:032x}", text=text, start=None, end=None)
        for slot, text in enumerate(texts, 1)
    }


def response(*rows):
    return {"b": 1, "r": [{"i": index, "f": facts} for index, facts in enumerate(rows, 1)]}


def test_source_value_references_preserve_literal_owner_deadline_and_receipt():
    source = regions(
        "من، شهرزاد، فرم را تا پنج‌شنبه می‌فرستم؛ شهرناز فقط طرح را دید.",
        "گوینده: شهرناز راد | من عکس را تا ظهر شنبه تحویل می‌دهم.",
        "برگه را می‌فرستم.",
    )
    owned = set(source)
    values = meeting_values.build(source, owned)
    assert meeting_values.display(values, source) == [
        [1, 1, "o", "شهرزاد"],
        [2, 1, "d", "تا پنج‌شنبه"],
        [3, 2, "o", "شهرناز راد"],
        [4, 2, "d", "تا ظهر شنبه"],
    ]
    first, second, unknown = expand(
        response([{"k": "action", "o": 1, "d": 2}], [{"k": "action"}], [{"k": "action"}]),
        1,
        owned,
        source,
        {},
        values=values,
    )
    assert first.facts[0].owner.text == "شهرزاد"
    assert first.facts[0].deadline.text == "تا پنج‌شنبه"
    assert first.facts[0].deadline.normalized is None
    assert second.facts[0].owner.text == "شهرناز راد"
    assert second.facts[0].owner.evidence[0].region_id == source[2].id
    assert unknown.facts[0].owner is unknown.facts[0].deadline is None
    assert "uint" in next(
        line
        for line in grammar(1, (1,), value_references=True).splitlines()
        if line.startswith("owner-due")
    )


@pytest.mark.parametrize("reference", [2, 3, 99])
def test_wrong_role_other_region_or_fabricated_reference_rejected(reference):
    source = regions("من، بینا، فرم را تا شنبه می‌فرستم.", "من، بیتا، برگه را تا جمعه می‌فرستم.")
    values = meeting_values.build(source, source)
    with pytest.raises(AdaptationError, match="out of scope"):
        expand(
            response([{"k": "action", "o": reference}], []),
            1,
            set(source),
            source,
            {},
            values=values,
        )
    assert all(value.slot == 1 for value in meeting_values.build(source, {1}).values())


def test_ambiguous_names_stay_unknown_until_unique_literal_quote():
    first = "من، مانی، نامه را می‌فرستم."
    second = "من، مانیا، عکس را می‌فرستم."
    source = regions(f"{first} {second}")
    values = meeting_values.build(source, source)
    assert (
        expand(response([{"k": "action"}]), 1, {1}, source, {}, values=values)[0].facts[0].owner
        is None
    )
    with pytest.raises(AdaptationError, match="ambiguous"):
        expand(response([{"k": "action", "o": 1}]), 1, {1}, source, {}, values=values)
    (row,) = expand(
        response([{"k": "action", "q": second, "o": 2}]), 1, {1}, source, {}, values=values
    )
    assert row.facts[0].owner.text == "مانیا"


def test_repeated_quote_and_related_deadline_are_excluded():
    text = "من، مهربان، فرم را می‌فرستم."
    source = regions(f"{text} {text} پیشنهاد شد کار دیگری تا شنبه تمام شود.")
    values = meeting_values.build(source, source)
    assert {value.role for value in values.values()} == {"o"}
    with pytest.raises(AdaptationError, match="ambiguous"):
        expand(response([{"k": "action", "q": text, "o": 1}]), 1, {1}, source, {}, values=values)


def test_necessity_and_open_question_have_distinct_reconciliation():
    source = regions(
        "لازم است فرم را بازبینی کنیم. هنوز کسی مسئولیت این کار را قبول نکرده است.",
        "آیا لازم است کاغذ تغییر کند؟ پاسخی نداریم.",
        "شمارهٔ برگه هنوز روشن نیست.",
    )
    outcomes = expand(response(*([[{"k": "question"}]] * 3)), 1, set(source), source, {})
    rows, checks = plan(outcomes, source, review_types=True)
    assert [(check.slot, check.reason) for check in checks] == [
        (1, "question_type"),
        (2, "necessity"),
        (3, "question_type"),
    ]
    reply = {
        "checks": [
            {"i": 1, "r": "question_type", "v": "contradicted"},
            {"i": 3, "r": "question_type", "v": "supported"},
        ]
    }
    withheld, direct, implicit = reconcile(
        rows, checks, source, reply, verified=[checks[0], checks[2]]
    )
    assert not withheld.facts and withheld.abstention.code == "ambiguous_reference"
    assert direct.facts[0].kind == implicit.facts[0].kind == "open_question"
    rows, checks = plan(outcomes, source)
    assert reconcile(rows, checks, source)[0].facts[0].kind == "open_question"
