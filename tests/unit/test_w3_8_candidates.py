import importlib
from pathlib import Path
from unittest.mock import patch

import pytest

from persianasr import meeting_values
from persianasr.meeting_intelligence import SnapshotRegion


@pytest.fixture
def experiment(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    return importlib.import_module("w3_8_candidates")


def regions(*texts):
    return {
        number: SnapshotRegion(id=f"r-{number:032x}", text=text, start=None, end=None)
        for number, text in enumerate(texts, 1)
    }


def test_collective_assent_adds_distinct_literal_support(experiment):
    source = regions(
        "یکی پیشنهاد داد فهرست در اتاق شرقی باشد.",
        "همه با همین پیشنهاد موافقیم و از این پس فهرست در همان اتاق می‌ماند.",
    )
    units = experiment.architecture.segment(source)
    assert experiment.ORIGINAL_DETECT(units, source) == {}
    assert experiment.context_detect(units, source) == {2: ["decision"]}
    _, row = experiment.with_context_evidence(
        source, units, {2: ["decision"]}, set(), {}, {}, guard=True
    )
    assert row.facts[0].state == "active"
    assert {ref.region_id for ref in row.facts[0].evidence} == {item.id for item in source.values()}
    assert all(ref.role == "support" for ref in row.facts[0].evidence)


def test_explicit_reported_owner_and_due_are_exact_and_scoped(experiment):
    source = regions(
        "هستی راد صریحاً پذیرفت که فرم را تا ظهر جمعه آماده کند. هستی‌ناز فقط طرح را دید.",
        "هستی‌ناز احتمالاً نسخه را تا شنبه آماده خواهد کرد.",
        "او قول داد که شماره را تا یکشنبه آماده کند.",
    )
    values = experiment.extended_values(source, {1, 2, 3})
    assert [(span.slot, span.role, span.text(source)) for span in values.values()] == [
        (1, "o", "هستی راد"),
        (1, "d", "تا ظهر جمعه"),
        (3, "d", "تا یکشنبه"),
    ]
    assert (
        meeting_values.resolve(None, "o", 3, source[3].text, source, values, allow_implicit=True)
        is None
    )
    assert experiment.extended_values(source, {2}) == {}


def test_new_action_label_requires_accepted_responsibility(experiment):
    source = regions(
        "فرزاد احتمالاً جدول را تا فردا آماده خواهد کرد.",
        "مسئولیت بررسی فرم به فریما سپرده شد. او هنوز قبول نکرده است.",
        "فرزاد صریحاً پذیرفت که جدول را تا دوشنبه آماده کند.",
        "برگه را می‌فرستم.",
    )
    units = experiment.architecture.segment(source)
    offered = experiment.context_detect(units, source)
    assert offered == {1: ["action"], 2: ["action"], 4: ["action"], 5: ["action"]}
    kept, uncertainty = experiment.require_commitment_witness(source, units, offered, set())
    assert kept == {4: ["action"], 5: ["action"]}
    assert uncertainty == {1, 2}


def test_bounded_passes_keep_full_context_and_unique_targets(experiment):
    count = experiment.BATCH_TARGETS * 2 + 1
    targets = {unit: ["question"] for unit in range(1, count + 1)}
    context = [[unit, 1, str(unit)] for unit in targets]
    blocks = []

    def classify(provider, server, diagnostics, author_context, block, mode):
        assert author_context is context
        blocks.extend(block)
        return block, set()

    with patch.object(experiment, "ORIGINAL_CLASSIFY", classify):
        actual, uncertain = experiment.batched_classify(None, None, {}, context, targets, "c")
    assert actual == targets and not uncertain
    assert blocks == list(targets)
