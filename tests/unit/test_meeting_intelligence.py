import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from persianasr.meeting_dates import CalendarDate
from persianasr.meeting_intelligence import IntelligenceReport, IntelligenceWrite, ReviewWrite
from persianasr.meeting_intelligence_history import (
    IntelligenceHistory,
    IntelligenceRead,
    IntelligenceRecord,
    projections,
)

ROOT = Path(__file__).resolve().parents[2]
CASES = json.loads(
    (ROOT / "tests/fixtures/meeting-intelligence-v1-invalid.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("index", [0, 1])
def test_full_persian_examples(index, meeting_examples, bound_example):
    sample = bound_example(meeting_examples[index])
    record = IntelligenceRecord.model_validate_json(json.dumps(sample))
    assert IntelligenceRecord.model_validate_json(record.model_dump_json()) == record
    assert record.model_dump(mode="json") == sample
    view_model, citation_index = projections(record, timed=True)
    views = view_model.model_dump(mode="json")
    evidence = [entry.model_dump(mode="json") for entry in citation_index]
    assert [ref["number"] for ref in evidence] == list(range(1, len(evidence) + 1))
    assert len({(ref["region_id"], ref["quote"]) for ref in evidence}) == len(evidence)
    if index == 0:
        assert views == {
            "decisions": {
                "current": ["a-f5"],
                "conditional": [],
                "unresolved": [],
                "history": ["a-f4"],
            },
            "actions": {"current": ["a-f6", "a-f7"], "conditional": []},
            "open_questions": ["a-f8"],
        }
        assert record.report.facts[6].owner is record.report.facts[6].deadline is None
        assert len(record.report.facts[3].evidence) == 3
        assert any(ref["start"] is None and ref["end"] is None for ref in evidence)
    else:
        assert views == {
            "decisions": {
                "current": [],
                "conditional": ["b-f4"],
                "unresolved": ["b-f5"],
                "history": ["b-f1", "b-f2"],
            },
            "actions": {"current": [], "conditional": ["b-f7"]},
            "open_questions": [],
        }
        assert record.report.facts[-2].state == "resolved"


@pytest.mark.parametrize("label,index,path,value", CASES, ids=[case[0] for case in CASES])
def test_invalid_records(label, index, path, value, meeting_examples, bound_example):
    sample = bound_example(meeting_examples[index])
    target = sample
    parts = path.split(".")
    for part in parts[:-1]:
        target = target[int(part) if isinstance(target, list) else part]
    target[parts[-1]] = value
    with pytest.raises(ValidationError):
        IntelligenceRecord.model_validate_json(json.dumps(sample))


def test_duplicate_and_reordered_evidence(meeting_examples, bound_example):
    sample = bound_example(meeting_examples[0])
    refs = sample["report"]["facts"][3]["evidence"]
    refs.reverse()
    with pytest.raises(ValidationError, match="order"):
        IntelligenceRecord.model_validate_json(json.dumps(sample))
    refs.reverse()
    refs.append(refs[0])
    with pytest.raises(ValidationError, match="Duplicate"):
        IntelligenceRecord.model_validate_json(json.dumps(sample))


@pytest.mark.parametrize(
    "calendar,date,valid",
    [
        ("persian", "1403-12-30", True),
        ("persian", "1404-12-30", False),
        ("gregorian", "2024-02-29", True),
        ("gregorian", "2025-02-29", False),
        ("persian", "1405-07-31", False),
        ("persian", "0000-01-01", False),
    ],
)
def test_calendar_dates(calendar, date, valid):
    if valid:
        assert CalendarDate(calendar=calendar, date=date).date == date
    else:
        with pytest.raises(ValidationError):
            CalendarDate(calendar=calendar, date=date)


def test_grounded_calendar_date():
    value = CalendarDate(calendar="persian", date="1406-02-14")
    assert value.matches_deadline("تا ۱۴ اردیبهشت ۱۴۰۶ هجری شمسی")
    assert not value.matches_deadline("تا ۱۴ اردیبهشت ۱۴۰۵ هجری شمسی")
    assert not value.matches_deadline("تا ۱۴ اردیبهشت ۱۴۰۶")
    assert not value.matches_deadline("تا چهارشنبه")


@pytest.mark.parametrize(
    "suffix,model",
    [
        ("", IntelligenceReport),
        ("-write", IntelligenceWrite),
        ("-review", ReviewWrite),
        ("-history", IntelligenceHistory),
        ("-read", IntelligenceRead),
    ],
)
def test_published_schemas(suffix, model):
    assert model.model_json_schema() == json.loads(
        (ROOT / f"docs/meeting-intelligence-v1{suffix}.schema.json").read_text(encoding="utf-8")
    )
