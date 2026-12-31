import json
from uuid import UUID

import pytest

from persianasr.meeting_adapter import AdaptationError
from persianasr.meeting_compact import KINDS, expand, grammar
from persianasr.meeting_intelligence import STATES, PresentationWrite


def test_compact_tags_are_valid_type_state_pairs():
    assert all(state in STATES.get(kind, {None}) for kind, state in KINDS.values())


def test_bound_grammar_requires_each_owned_receipt():
    root = grammar(2, (4, 5)).splitlines()[0]
    assert 'ws "2" ws' in root
    assert 'receipt-4 ws "," ws receipt-5' in root
    assert "receipt)*" not in root


def test_compact_native_transport_contract_and_adapter(replay_adapter_case, replay_provider):
    source, _, overview, _, expected = replay_adapter_case(0)
    receipts = [{"i": num, "f": []} for num in range(1, len(source.regions) + 1)]
    receipts[0]["f"] = [{"k": "proposal"}]
    receipts[1]["f"] = [{"k": "decision", "e": [3]}]
    provider = replay_provider(
        [{"body": {"b": 1, "r": receipts}}],
        canonical_extraction="compact_typed",
        max_regions_per_batch=len(source.regions),
        output_tokens=1536,
    )
    record = provider.infer_canonical(
        source,
        overview=overview.model_copy(update={"context_fact_ids": ()}),
        presentation=PresentationWrite(quick_recap=(), topics=()),
        report_id=UUID(expected["report_id"]),
        revision=1,
        created_at=expected["created_at"],
    )
    assert record.report.source.model_dump(mode="json") == expected["source"]
    assert [(fact.kind, fact.state) for fact in record.report.facts] == [
        ("proposal", None),
        ("confirmed_decision", "active"),
    ]
    assert record.report.facts[1].evidence[1].quote == source.regions[2].text.strip()
    completion = next(body for route, body in provider.requests if route == "/completion")
    assert "grammar" in completion and "json_schema" not in completion
    assert source.regions[0].id not in completion["prompt"]
    assert provider.completions[0] == {
        "b": 1,
        "own": {str(num): region.text for num, region in enumerate(source.regions, 1)},
        "ctx": {},
    }


@pytest.mark.parametrize(
    "batch,receipts,code",
    [
        (2, [{"i": 1, "f": []}], "source_mismatch"),
        (1, [{"i": 2, "f": []}], "incomplete_coverage"),
        (1, [{"i": 1, "f": []}, {"i": 1, "f": []}], "incomplete_coverage"),
        (1, [{"i": 1, "f": [{"k": "decision", "e": [2]}]}], "invalid_evidence"),
        (1, [{"i": 1, "f": [{"k": "decision", "q": "فقط متن ساختگی"}]}], "invalid_evidence"),
        (1, [{"i": 1, "f": [{"k": "action", "o": "نام ساختگی"}]}], "invalid_evidence"),
    ],
)
def test_invalid_compact_values_fail_closed(replay_adapter_case, batch, receipts, code):
    snapshot, *_ = replay_adapter_case(0)
    with pytest.raises(AdaptationError) as failure:
        expand({"b": batch, "r": receipts}, 1, {1}, {1: snapshot.regions[0]}, {})
    assert failure.value.code == code


def test_explicit_compact_history_links_and_literal_qualifiers(replay_adapter_case):
    snapshot, *_ = replay_adapter_case(0)
    first, second = snapshot.regions[:2]
    receipts = [
        {"i": 1, "f": [{"k": "prior"}]},
        {"i": 2, "f": [{"k": "revision", "rel": [["supersedes", 1, 1]]}]},
    ]
    by_slot = {1: first, 2: second}
    outcomes = expand({"b": 1, "r": receipts}, 1, set(by_slot), by_slot, {})
    earlier = outcomes[0].facts[0]
    later = outcomes[1].facts[0]
    assert earlier.state == "superseded"
    assert later.relations[0].target_id == earlier.id
    history = next(ref for ref in later.evidence if ref.role == "history")
    assert history.quote == first.text.strip()
    assert history.region_id == first.id
    assert json.loads(later.model_dump_json())["owner"] is None
