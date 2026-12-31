import json
import struct
import wave
from pathlib import Path

import pytest


@pytest.fixture
def wav_factory(tmp_path):
    def create(name="sample.wav", *, channels=1, width=2, rate=16000, frames=1600, silent=False):
        path = tmp_path / name
        value = 128 if width == 1 else 0
        if not silent:
            value += 1
        sample = bytes([value]) if width == 1 else struct.pack("<i", value)[:width]
        with wave.open(str(path), "wb") as stream:
            stream.setparams((channels, width, rate, frames, "NONE", "not compressed"))
            stream.writeframes(sample * frames * channels)
        return Path(path)

    return create


@pytest.fixture
def meeting_examples():
    path = Path(__file__).parent / "fixtures" / "meeting-intelligence-v1.fa.json"
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def bound_example():
    """Bind the specification's readable aliases to actual canonical region identities."""
    from copy import deepcopy
    from uuid import UUID

    from persianasr.meeting_intelligence import Snapshot, SourceIdentity
    from persianasr.transcript import region_id

    def bind(example, snapshot=None):
        sample = deepcopy(example)
        source = sample["source_snapshot"]
        aliases = [r["id"] for r in source["regions"]]
        if snapshot is None:
            offset = 0
            for region in source["regions"]:
                end = offset + len(region["text"])
                region["id"] = region_id(UUID(source["transcript_id"]), offset, end)
                offset = end
            snapshot = Snapshot.model_validate_json(json.dumps(source))
        ids = dict(zip(aliases, (r.id for r in snapshot.regions), strict=True))
        report = sample["report"]
        for fact in report["facts"]:
            for field in (fact, fact["owner"], fact["condition"], fact["deadline"]):
                if field:
                    for ref in field["evidence"]:
                        ref["region_id"] = ids[ref["region_id"]]
        for item in report["quality"]["abstentions"]:
            item["region_ids"] = [ids[alias] for alias in item["region_ids"]]
        report["source"] = SourceIdentity.bind(snapshot).model_dump(mode="json")
        return {"source_snapshot": snapshot.model_dump(mode="json"), "report": report}

    return bind


@pytest.fixture
def adapter_case(meeting_examples, bound_example):
    """Bind the scripted extraction independently of the W1 expected report."""
    from copy import deepcopy

    from persianasr.meeting_intelligence import Snapshot

    path = Path(__file__).parent / "fixtures" / "meeting-adapter-positive.fa.json"
    fixtures = json.loads(path.read_text(encoding="utf-8"))

    def bind(index, source=None):
        fixture = deepcopy(fixtures[index])
        example = meeting_examples[fixture["source_fixture_index"]]
        expected = bound_example(example, source)
        snapshot = Snapshot.model_validate_json(json.dumps(expected["source_snapshot"]))
        aliases = {
            alias["id"]: region.id
            for alias, region in zip(
                example["source_snapshot"]["regions"], snapshot.regions, strict=True
            )
        }
        extraction = {
            "source": expected["report"]["source"],
            "batches": fixture["batches"],
            "presentation": fixture["presentation"],
        }
        return snapshot, extraction, fixture["overview"], expected["report"], aliases

    return bind


@pytest.fixture
def bind_adapter_regions():
    def bind(payload, aliases):
        for batch in payload["batches"]:
            batch["context_region_ids"] = [aliases.get(r, r) for r in batch["context_region_ids"]]
            for outcome in batch["outcomes"]:
                outcome["region_id"] = aliases.get(outcome["region_id"], outcome["region_id"])
                if outcome["abstention"]:
                    item = outcome["abstention"]
                    item["region_ids"] = [aliases.get(r, r) for r in item["region_ids"]]
                for fact in outcome["facts"]:
                    for item in (
                        fact,
                        fact.get("owner"),
                        fact.get("condition"),
                        fact.get("deadline"),
                    ):
                        if item:
                            for ref in item.get("evidence", []):
                                ref["region_id"] = aliases.get(ref["region_id"], ref["region_id"])
        return payload

    return bind


@pytest.fixture
def replay_provider():
    from meeting_replay_fixture import ReplayProvider

    return ReplayProvider


@pytest.fixture
def replay_adapter_case(adapter_case, bind_adapter_regions):
    """Replay each authored outcome at its fixed batch index through the provider."""
    from persianasr.meeting_intelligence import Overview, PresentationWrite

    def bind(index, source=None):
        snapshot, payload, overview, expected, aliases = adapter_case(index, source)
        bind_adapter_regions(payload, aliases)
        outcomes = {o["region_id"]: o for batch in payload["batches"] for o in batch["outcomes"]}
        ids = tuple(region.id for region in snapshot.regions)
        frames = [
            {
                "body": {
                    "source": payload["source"],
                    "batch": number,
                    "outcomes": [outcomes[r] for r in ids[start : start + 4]],
                }
            }
            for number, start in enumerate(range(0, len(ids), 4), 1)
        ]
        return (
            snapshot,
            frames,
            Overview.model_validate_json(json.dumps(overview)),
            PresentationWrite.model_validate_json(json.dumps(payload["presentation"])),
            expected,
        )

    return bind
