import pytest

from persianasr.meeting_adapter import AdaptationError
from persianasr.meeting_compact import expand
from persianasr.meeting_intelligence import SnapshotRegion
from persianasr.meeting_semantics import plan, reconcile, request_payload


def prepare(texts, kinds):
    regions = {
        i: SnapshotRegion(id=f"r-{i:032x}", text=text, start=None, end=None)
        for i, text in enumerate(texts, 1)
    }
    receipts = [
        {"i": i, "f": [] if kind is None else [{"k": kind}]} for i, kind in enumerate(kinds, 1)
    ]
    outcomes = expand({"b": 1, "r": receipts}, 1, set(regions), regions, {})
    return regions, *plan(outcomes, regions)


def judgment(check, *, verdict="supported", **fields):
    return {"checks": [{"i": check.slot, "v": verdict, "r": check.reason, **fields}]}


@pytest.mark.parametrize("marker", ["به شرط اینکه", "مگر اینکه", "در صورت"])
def test_split_condition_requires_literal_full_witness(marker):
    regions, rows, checks = prepare(
        [
            "تصویب شد خروجی منتشر شود",
            f"{marker} تیم حقوقی و امنیت هر دو موافقت کنند.",
        ],
        ["decision", None],
    )
    (check,) = checks
    unsafe = reconcile(rows.copy(), checks, regions, judgment(check, c="امنیت هر دو موافقت کنند"))
    assert not unsafe[0].facts and unsafe[0].abstention
    supported = reconcile(
        rows.copy(), checks, regions, judgment(check, c="تیم حقوقی و امنیت هر دو موافقت کنند")
    )
    retained = supported[0].facts[0]
    assert retained.state == "pending_condition"
    assert retained.condition.text.startswith(marker)
    assert retained.condition.evidence[0].region_id == regions[2].id
    assert {ref.region_id for ref in retained.evidence} == {
        region.id for region in regions.values()
    }


def test_rules_retain_explicit_commitment_and_flag_necessity():
    regions, rows, checks = prepare(
        ["لازم است گزارش ارسال شود؛ کسی مسئولیتش را قبول نکرده.", "متعهد می‌شوم نامه را بفرستم."],
        ["action", "action"],
    )
    checked = reconcile(rows, checks, regions)
    assert checked[0].abstention and not checked[0].facts
    assert checked[1].facts[0].state == "committed"
    assert checked[1].facts[0].owner is checked[1].facts[0].deadline is None


def test_predecessor_cannot_be_chosen_by_recency():
    regions, rows, checks = prepare(
        [
            "تصویب شد نسخهٔ A بماند.",
            "تصویب شد گزینهٔ Q مجاز باشد.",
            "تصمیم گرفتیم نسخهٔ B جایگزین مصوبهٔ نسخهٔ A شود.",
        ],
        ["decision", "decision", "revision"],
    )
    (check,) = checks
    assert request_payload(checks, rows, regions, predecessors=True)["checks"][0]["options"] == [
        {"i": 1, "text": regions[1].text},
    ]
    with pytest.raises(AdaptationError, match="replacement"):
        reconcile(rows.copy(), checks, regions, judgment(check, p=2), predecessors=True)
    replaced = reconcile(rows.copy(), checks, regions, judgment(check, p=1), predecessors=True)
    assert replaced[0].facts[0].state == "superseded"
    assert replaced[1].facts[0].state == "active"
    assert replaced[2].facts[0].relations[0].target_id == replaced[0].facts[0].id
    assert replaced[2].facts[0].evidence[-1].quote == regions[1].text


def test_earlier_mention_of_the_new_version_cannot_become_its_own_predecessor():
    regions, rows, checks = prepare(
        [
            "تصویب شد نسخهٔ B بماند.",
            "تصمیم گرفتیم نسخهٔ B جایگزین مصوبهٔ نسخهٔ A شود.",
        ],
        ["decision", "revision"],
    )
    (check,) = checks
    assert check.predecessor_slot is None
    with pytest.raises(AdaptationError, match="replacement"):
        reconcile(rows, checks, regions, judgment(check, p=1), predecessors=True)


def test_explicit_unresolved_conflict_does_not_leave_both_active():
    regions, rows, checks = prepare(
        [
            "تصویب شد ثبت نام باز بماند.",
            "تصویب شد ثبت نام بسته بماند.",
            "این دو مصوبه متناقض‌اند و هنوز روشن نیست کدام مصوبه معتبر است.",
        ],
        ["decision", "decision", "dispute"],
    )
    outcomes = reconcile(rows, checks, regions)
    assert all(outcome.abstention.code == "conflicting_source" for outcome in outcomes)
    assert [fact.state for row in outcomes for fact in row.facts] == ["disputed"]


def test_verification_scope_mismatch_fails_closed():
    regions, rows, checks = prepare(
        ["تصویب شد منتشر کنیم", "به شرط اینکه حقوقی تأیید کند."], ["decision", None]
    )
    with pytest.raises(AdaptationError, match="scope"):
        reconcile(
            rows,
            checks,
            regions,
            {"checks": [{"i": 99, "v": "supported", "r": "condition", "c": "حقوقی تأیید کند"}]},
        )
