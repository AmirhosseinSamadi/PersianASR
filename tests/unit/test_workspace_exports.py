"""Segment-only subtitle safety; no ASR model or invented word times."""

from uuid import uuid4

import pytest

from persianasr.audio import decode
from persianasr.errors import CapabilityError
from persianasr.exporters import render
from persianasr.schemas import (
    ModelCapabilities,
    ModelInfo,
    ProcessingInfo,
    Segment,
    TranscriptionResult,
)


@pytest.fixture
def transcript(wav_factory):
    return TranscriptionResult(
        job_id=uuid4(),
        model=ModelInfo(id="fixture", revision="v1", runtime="test"),
        capabilities=ModelCapabilities(segment_timestamps=True),
        audio=decode(wav_factory(frames=16000)).metadata,
        raw_text="سلام دنیا",
        display_text="سلام دنیا",
        segments=(
            Segment(start=0.0, end=0.5, raw_text="سلام", display_text="سلام"),
            Segment(start=0.5, end=1.0, raw_text="دنیا", display_text="دنیا"),
        ),
        processing=ProcessingInfo(duration_seconds=0.1, inference_seconds=0.05),
    )


def test_edited_vtt_preserves_original_intervals_and_escapes_cue_markup(transcript):
    original = transcript.model_dump_json()
    changed = transcript.model_copy(
        update={
            "edited_text": "<ویرایش> & متن دنیا",
            "segments": (
                transcript.segments[0].model_copy(update={"edited_text": "<ویرایش> & متن"}),
                transcript.segments[1],
            ),
        }
    )
    vtt = render(changed, "vtt", edited=True)
    assert vtt.startswith("WEBVTT\n\n1\n00:00:00.000 --> 00:00:00.500\n")
    assert "&lt;ویرایش&gt; &amp; متن" in vtt
    assert "00:00:00.500 --> 00:00:01.000" in vtt
    assert "ویرایش" in render(changed, "srt", edited=True)
    assert transcript.model_dump_json() == original


@pytest.mark.parametrize("kind", ["srt", "vtt"])
@pytest.mark.parametrize(
    "problem", ["zero", "submillisecond", "overlap", "outside", "missing", "uncertain", "partial"]
)
def test_subtitles_reject_unverified_timing_instead_of_filling_gaps(transcript, kind, problem):
    changes = {}
    if problem in ("zero", "submillisecond", "overlap", "outside"):
        start, end = {
            "zero": (0.0, 0.0),
            "submillisecond": (0.0, 0.0001),
            "overlap": (0.0, 0.8),
            "outside": (-0.1, 0.5),
        }[problem]
        changes["segments"] = (
            transcript.segments[0].model_copy(update={"start": start, "end": end}),
            transcript.segments[1],
        )
    elif problem == "missing":
        changes["segments"] = ()
    elif problem == "uncertain":
        changes["warnings"] = ("Uncertain segment timestamps",)
    else:
        changes["display_text"] = "سلام دنیا متن بدون زمان"
    with pytest.raises(CapabilityError):
        render(transcript.model_copy(update=changes), kind)


def test_incomplete_word_alignment_does_not_invent_words_or_invalidate_valid_segments(transcript):
    result = transcript.model_copy(
        update={"warnings": ("Incomplete word alignment; entire segment retained",)}
    )
    assert "سلام" in render(result, "vtt")
    assert result.segments[0].words is None


def test_empty_edited_segment_omits_cue_without_shifting_other_timestamps(transcript):
    result = transcript.model_copy(
        update={
            "edited_text": " دنیا",
            "segments": (
                transcript.segments[0].model_copy(update={"edited_text": ""}),
                transcript.segments[1],
            ),
        }
    )
    text = render(result, "vtt", edited=True)
    assert "1\n00:00:00.500 --> 00:00:01.000\nدنیا" in text
    assert "00:00:00.000" not in text
