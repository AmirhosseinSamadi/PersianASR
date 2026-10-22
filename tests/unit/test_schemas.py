import json
from uuid import uuid4

import pytest
from pydantic import ValidationError

from persianasr.audio import decode
from persianasr.schemas import (
    ModelCapabilities,
    ModelInfo,
    ProcessingInfo,
    Segment,
    TranscriptionResult,
    Word,
)


def result_data(wav_factory):
    return dict(
        job_id=uuid4(),
        model=ModelInfo(id="test", revision="v1", runtime="test"),
        capabilities=ModelCapabilities(segment_timestamps=True),
        audio=decode(wav_factory()).metadata,
        raw_text="كي",
        display_text="کی",
        segments=(Segment(start=0.0, end=0.1, raw_text="كي", display_text="کی"),),
        processing=ProcessingInfo(duration_seconds=0.2, inference_seconds=0.1),
    )


def test_roundtrip_raw_and_edits(wav_factory):
    result = TranscriptionResult(**result_data(wav_factory))
    edited = TranscriptionResult(**{**result_data(wav_factory), "edited_text": "ویرایش"})
    assert edited.raw_text == "كي"
    assert edited.display_text == "کی"
    assert TranscriptionResult.model_validate_json(result.model_dump_json()) == result
    assert json.loads(result.model_dump_json())["raw_text"] == "كي"
    with pytest.raises(ValidationError):
        result.raw_text = "mutation"


@pytest.mark.parametrize(
    ("start", "end"), [(-1.0, 1.0), (2.0, 1.0), (float("nan"), 1.0), (0.0, float("inf"))]
)
def test_bad_interval(start, end):
    with pytest.raises(ValidationError):
        Segment(start=start, end=end, raw_text="", display_text="")


@pytest.mark.parametrize(
    "change",
    [
        {"schema_version": "2.0"},
        {"language": "en"},
        {"speakers": ("s1",)},
        {"unknown": True},
        {"capabilities": ModelCapabilities()},
        {"segments": (Segment(start=0.0, end=0.2, raw_text="", display_text=""),)},
        {"segments": (Segment(start=0.0, end=0.1, raw_text="", display_text="", speaker_id="x"),)},
        {
            "segments": (
                Segment(start=0.05, end=0.1, raw_text="", display_text=""),
                Segment(start=0.0, end=0.05, raw_text="", display_text=""),
            )
        },
        {"segments": (Segment(start=0.0, end=0.1, raw_text="", display_text="", words=()),)},
    ],
)
def test_result_invariants(wav_factory, change):
    with pytest.raises(ValidationError):
        TranscriptionResult(**{**result_data(wav_factory), **change})


def test_word_containment_and_order():
    with pytest.raises(ValidationError):
        Segment(
            start=1.0,
            end=2.0,
            raw_text="",
            display_text="",
            words=(Word(start=0.0, end=1.0, text="x"),),
        )


def test_strict_types_and_timing():
    with pytest.raises(ValidationError):
        Segment(start="0", end=1.0, raw_text="", display_text="")
    with pytest.raises(ValidationError):
        ProcessingInfo(duration_seconds=1.0, inference_seconds=2.0)
