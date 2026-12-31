import json
from pathlib import Path
from uuid import UUID

import pytest

from persianasr.meeting import AnalysisContent, AnalysisInput, Claim, MockAnalysisProvider, chunks
from persianasr.meeting_adapter import (
    AdaptationError,
    EvidenceExtraction,
    assemble_report,
    from_legacy,
)
from persianasr.meeting_facts import finding
from persianasr.meeting_intelligence import IntelligenceReport, Overview, SourceIdentity
from persianasr.meeting_intelligence_history import (
    IntelligenceHistory,
    IntelligenceRecord,
    projections,
)

FIXTURES = Path(__file__).parents[1] / "fixtures"
NEGATIVE = json.loads((FIXTURES / "meeting-adapter-negative.json").read_text(encoding="utf-8"))
PROVIDER = MockAnalysisProvider.identity


def assemble(snapshot, extraction, overview, expected):
    return assemble_report(
        AnalysisInput.model_validate(snapshot.model_dump()),
        extraction,
        overview=Overview.model_validate_json(json.dumps(overview)),
        provider=PROVIDER,
        report_id=UUID(expected["report_id"]),
        revision=1,
        created_at=expected["created_at"],
    )


@pytest.mark.parametrize("index", [0, 1], ids=["split-approval", "conditional-questions"])
def test_persian_extraction_round_trip(index, adapter_case, bind_adapter_regions):
    snapshot, payload, overview, expected, aliases = adapter_case(index)
    extraction = EvidenceExtraction.from_json(json.dumps(bind_adapter_regions(payload, aliases)))
    record = assemble(snapshot, extraction, overview, expected)
    assert (
        record.model_dump_json()
        == assemble(snapshot, extraction, overview, expected).model_dump_json()
    )
    assert IntelligenceRecord.model_validate_json(record.model_dump_json()) == record
    history = IntelligenceHistory(
        schema_version="persianasr-meeting-intelligence-history-1.0", versions=(record,)
    )
    assert IntelligenceHistory.model_validate_json(history.model_dump_json()) == history

    actual = record.report.model_dump(mode="json")
    expected["presentation"]["quick_recap"] = payload["presentation"]["quick_recap"]
    expected["quality"]["review"]["status"] = "needs_review"
    expected["generation"] = {
        "mode": "evidence_composed",
        "provider": PROVIDER.model_dump(mode="json"),
    }
    assert actual == expected
    assert record.source_snapshot == snapshot
    assert IntelligenceReport.model_validate_json(record.report.model_dump_json()) == record.report
    views, evidence = projections(record, timed=True)
    if index == 0:
        assert views.decisions.current == ("a-f5",)
        assert views.decisions.history == ("a-f4",)
        assert views.actions.current == ("a-f6", "a-f7")
        unknown = next(f for f in record.report.facts if f.id == "a-f7")
        assert unknown.owner is unknown.deadline is None
        explicit = next(f for f in record.report.facts if f.id == "a-f6")
        assert explicit.owner.text == "رها"
        assert explicit.deadline.text == "تا چهارشنبه"
        assert explicit.deadline.normalized is None
        assert views.open_questions == ("a-f8",)
        assert any(e.region_id == aliases["a9"] and e.start is e.end is None for e in evidence)
        split = next(f for f in record.report.facts if f.id == "a-f4")
        assert [e.region_id for e in split.evidence if e.role == "support"] == [
            aliases["a4"],
            aliases["a5"],
        ]
    else:
        assert views.decisions.current == ()
        assert views.decisions.conditional == ("b-f4",)
        assert views.decisions.unresolved == ("b-f5",)
        assert views.decisions.history == ("b-f1", "b-f2")
        assert views.actions.conditional == ("b-f7",)
        assert views.open_questions == ()
        assert any(f.id == "b-f10" and f.state == "resolved" for f in record.report.facts)
        assert record.report.quality.abstentions[0].region_ids == (aliases["b13"],)
    assert all(
        e.quote in next(r.text for r in snapshot.regions if r.id == e.region_id) for e in evidence
    )


def mutate(value, update):
    *parents, last = update["path"].split(".")
    for name in parents:
        value = value[int(name) if isinstance(value, list) else name]
    key = int(last) if isinstance(value, list) else last
    if update["op"] == "delete":
        del value[key]
    else:
        value[key] = update["value"]


@pytest.mark.parametrize("case", NEGATIVE, ids=[item["id"] for item in NEGATIVE])
def test_malformed_and_unsafe_extraction(case, adapter_case, bind_adapter_regions):
    snapshot, payload, overview, expected, aliases = adapter_case(case["index"])
    for update in case["changes"]:
        mutate(payload, update)
    with pytest.raises(AdaptationError) as failure:
        extraction = EvidenceExtraction.from_json(
            json.dumps(bind_adapter_regions(payload, aliases))
        )
        assemble(snapshot, extraction, overview, expected)
    assert failure.value.code == case["error"]


@pytest.mark.parametrize("payload", ['{"source":{},"source":{}}', b"\xff", "{"])
def test_strict_extraction_parser(payload):
    with pytest.raises(AdaptationError, match="Invalid extraction") as failure:
        EvidenceExtraction.from_json(payload)
    assert failure.value.code == "malformed_extraction"


def test_empty_extraction_is_not_a_completed_report(adapter_case, bind_adapter_regions):
    snapshot, payload, overview, expected, aliases = adapter_case(0)
    for batch in payload["batches"]:
        for outcome in batch["outcomes"]:
            outcome["facts"] = []
    payload["presentation"] = {"quick_recap": [], "topics": []}
    with pytest.raises(AdaptationError) as failure:
        assemble(
            snapshot,
            EvidenceExtraction.from_json(json.dumps(bind_adapter_regions(payload, aliases))),
            overview,
            expected,
        )
    assert failure.value.code == "missing_content"


def test_unknown_metadata_and_missing_presentation_stay_unknown(adapter_case, bind_adapter_regions):
    snapshot, payload, _, expected, aliases = adapter_case(0)
    payload["presentation"] = {"quick_recap": [], "topics": []}
    overview = {
        "title": None,
        "meeting_date": None,
        "duration_seconds": None,
        "context_fact_ids": [],
    }
    extraction = EvidenceExtraction.from_json(json.dumps(bind_adapter_regions(payload, aliases)))
    report = assemble(snapshot, extraction, overview, expected).report
    assert report.overview.model_dump(mode="json") == overview
    assert report.presentation.quick_recap == report.presentation.topics == ()
    assert report.facts


def test_canonical_order_is_independent_of_batch_arrival(adapter_case, bind_adapter_regions):
    snapshot, payload, overview, expected, aliases = adapter_case(0)
    bind_adapter_regions(payload, aliases)
    original = assemble(
        snapshot, EvidenceExtraction.from_json(json.dumps(payload)), overview, expected
    )
    payload["batches"].reverse()
    for batch in payload["batches"]:
        batch["outcomes"].reverse()
        for outcome in batch["outcomes"]:
            for fact in outcome["facts"]:
                fact["evidence"].reverse()
    payload["presentation"]["topics"].reverse()
    for topic in payload["presentation"]["topics"]:
        topic["fact_ids"].reverse()
    assert (
        assemble(snapshot, EvidenceExtraction.from_json(json.dumps(payload)), overview, expected)
        == original
    )


def test_old_snapshot_remains_authoritative_after_source_change(adapter_case, bind_adapter_regions):
    snapshot, payload, overview, expected, aliases = adapter_case(0)
    extraction = EvidenceExtraction.from_json(json.dumps(bind_adapter_regions(payload, aliases)))
    original = assemble(snapshot, extraction, overview, expected)
    first = snapshot.regions[0].model_copy(update={"text": "این متن تازه است."})
    new = snapshot.model_copy(
        update={
            "draft_revision": snapshot.draft_revision + 1,
            "regions": (first, *snapshot.regions[1:]),
        }
    )
    with pytest.raises(AdaptationError) as failure:
        assemble(new, extraction, overview, expected)
    assert failure.value.code == "source_mismatch"
    assert assemble(snapshot, extraction, overview, expected) == original


def test_real_legacy_finding_type_can_be_lifted(adapter_case):
    snapshot, _, overview, expected, _ = adapter_case(0)
    region = chunks(snapshot)[0][0]
    item = finding(region, (region,), "discussion")
    claim = Claim(text=item.text, evidence=item.evidence, support="referenced")
    old = AnalysisContent(
        executive_summary=item.text,
        findings=(item,),
        main_topics=(claim,),
        summary_evidence=(claim,),
    )
    processed = tuple(r.id for r in snapshot.regions)
    binding = SourceIdentity.bind(snapshot)
    extraction = from_legacy(snapshot, old, binding=binding, processed_region_ids=processed)
    overview["context_fact_ids"] = [item.finding_id]
    record = assemble(snapshot, extraction, overview, expected)
    assert record.report.facts[0].text == item.text
    assert record.report.presentation.topics[0].title == claim.text
    assert record.report.presentation.quick_recap[0].text == old.executive_summary
    assert record.report.facts[0].evidence[0].quote == item.evidence[0].quote
    with pytest.raises(AdaptationError) as failure:
        from_legacy(snapshot, old, binding=binding, processed_region_ids=processed[:-1])
    assert failure.value.code == "incomplete_coverage"


@pytest.mark.parametrize(
    "legacy_kind,source_text",
    [
        ("task", "لازم است هزینه‌ها بررسی شود."),
        ("tentative", "اگر مجوز برسد، تصویب شد آزمایش اجرا شود."),
        ("uncertain", "چه کسی گزارش را بررسی می‌کند؟"),
    ],
)
def test_legacy_mapping_does_not_invent_semantics(legacy_kind, source_text, adapter_case):
    snapshot, *_ = adapter_case(0)
    region = snapshot.regions[0].model_copy(update={"text": source_text})
    snapshot = snapshot.model_copy(update={"regions": (region, *snapshot.regions[1:])})
    result = AnalysisContent(
        executive_summary="", findings=(finding(region, (region,), legacy_kind),)
    )
    with pytest.raises(AdaptationError) as failure:
        from_legacy(
            snapshot,
            result,
            binding=SourceIdentity.bind(snapshot),
            processed_region_ids=tuple(r.id for r in snapshot.regions),
        )
    assert failure.value.code == "unsupported_mapping"


@pytest.mark.parametrize(
    "unrepresentable",
    [
        {"warnings": ("محدودیت مهم",)},
        {"executive_summary": "خلاصهٔ بدون مرجع"},
        {"synthesis_status": "draft"},
        {"synthesis_status": "fallback_needs_review"},
    ],
)
def test_legacy_unmapped_content_is_rejected(unrepresentable, adapter_case):
    snapshot, *_ = adapter_case(0)
    content = AnalysisContent.model_validate({"executive_summary": "", **unrepresentable})
    with pytest.raises(AdaptationError) as failure:
        from_legacy(
            snapshot,
            content,
            binding=SourceIdentity.bind(snapshot),
            processed_region_ids=tuple(r.id for r in snapshot.regions),
        )
    assert failure.value.code == "unsupported_mapping"
