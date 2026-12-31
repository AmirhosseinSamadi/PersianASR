import json
from uuid import uuid4

import pytest

from persianasr.meeting_intelligence import SourceIdentity
from persianasr.speaker_attribution import (
    AudioSource,
    Edit,
    Event,
    History,
    NativeRun,
    Track,
    Turn,
    append,
    metrics,
    project,
    turn_order,
)


@pytest.fixture
def speaker_history():
    job, run_id = uuid4(), uuid4()
    a, b = Track(id=uuid4(), ordinal=1), Track(id=uuid4(), ordinal=2)
    source = SourceIdentity(
        job_id=job, transcript_id=uuid4(), draft_revision=0, fingerprint="a" * 64
    )
    audio = AudioSource(
        audio_sha256="b" * 64,
        sample_rate=16000,
        frame_count=80000,
        channels=1,
        sample_width_bytes=2,
        byte_length=160044,
    )
    turns = tuple(
        sorted(
            (
                Turn(
                    id=uuid4(),
                    speaker_id=a.id,
                    start_frame=16000,
                    end_frame=48000,
                    origin="model",
                    event_id=run_id,
                ),
                Turn(
                    id=uuid4(),
                    speaker_id=b.id,
                    start_frame=32000,
                    end_frame=64000,
                    origin="model",
                    event_id=run_id,
                ),
            ),
            key=turn_order,
        )
    )
    run = NativeRun(
        id=run_id,
        artifacts=("c" * 64, "d" * 64),
        source=source,
        audio=audio,
        original_transcript_fingerprint="e" * 64,
        settings_digest="f" * 64,
        tracks=(a, b),
        turns=turns,
    )
    return append(History(job_id=job), run, source, "2026-12-10T00:00:00Z")


def apply(history, edit, created=None):
    run = history.runs[0]
    return append(
        history,
        run,
        run.source,
        "2026-12-10T00:00:01Z",
        Event(id=uuid4(), edit=edit, created_track=created),
    )


def test_overlap_uses_union_and_preserves_machine_turns(speaker_history):
    run, tracks, turns, *_ = project(speaker_history, 1)
    a, b = tracks
    assert metrics(turns, 0, 80000) == ({a: 32000, b: 32000}, 48000, 16000)
    merged = apply(speaker_history, Edit(operation="merge", speaker=b, target=a))
    assert metrics(project(merged, 2)[2], 0, 80000) == ({a: 48000}, 48000, 0)
    assert project(merged, 1)[2] == run.turns


def test_split_and_unknown_have_recoverable_provenance(speaker_history):
    _, tracks, turns, *_ = project(speaker_history, 1)
    a = next(iter(tracks))
    split = apply(
        speaker_history,
        Edit(
            operation="split", speaker=a, turns=(turns[0].id,), start_frame=20000, end_frame=26000
        ),
        uuid4(),
    )
    _, _, effective, *_ = project(History.model_validate_json(split.model_dump_json()), 2)
    fragment = next(turn for turn in effective if turn.start_frame == 20000)
    assert fragment.end_frame == 26000 and fragment.origin == "human"
    unknown = apply(split, Edit(operation="reassign", turns=(fragment.id,)))
    assert any(turn.speaker_id is None for turn in project(unknown, 3)[2])
    assert project(unknown, 1)[2] == turns


def test_tampering_with_run_or_revision_is_rejected(speaker_history):
    value = speaker_history.model_dump(mode="json")
    value["runs"][0]["turns"][0]["end_frame"] -= 1
    with pytest.raises(ValueError, match="history chain"):
        History.model_validate_json(json.dumps(value))
