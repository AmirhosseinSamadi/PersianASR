"""B2 lossless regions, conservative correspondence and versioned file boundaries."""

import io
import json
from itertools import product
from uuid import uuid4

import pytest

from persianasr.audio import decode
from persianasr.backends import BackendOutput
from persianasr.backends.mock import MockBackend
from persianasr.config import AppConfig
from persianasr.errors import CapabilityError
from persianasr.exporters import render
from persianasr.registry import ModelRegistry
from persianasr.schemas import ModelCapabilities, ModelInfo, ProcessingInfo, TranscriptionResult
from persianasr.studio import StudioState
from persianasr.studio_storage import StoredJob, StudioRequestError
from persianasr.studio_transcript import (
    region_draft,
    require_transcript,
    save_region_draft,
    subtitles,
)
from persianasr.transcript import Candidate, RegionDraftWrite, Transcript, build_transcript, utf16


@pytest.fixture
def result(wav_factory):
    def create(raw):
        return TranscriptionResult(
            job_id=uuid4(),
            raw_text=raw,
            display_text=raw,
            model=ModelInfo(
                id="controlled", revision="test", runtime="fault-injection", simulated=True
            ),
            capabilities=ModelCapabilities(segment_timestamps=True),
            audio=decode(wav_factory(frames=10 * 16000)).metadata,
            processing=ProcessingInfo(duration_seconds=0.1, inference_seconds=0.05),
        )

    return create


def assert_lossless(t):
    assert "".join(r.text for r in t.regions) == t.raw_text
    assert len({r.id for r in t.regions}) == len(t.regions)
    at = units = 0
    previous = 0
    for r in t.regions:
        assert r.raw_start == at and r.utf16_start == units
        assert r.raw_end == at + len(r.text) and r.utf16_end == units + utf16(r.text)
        if r.alignment == "aligned":
            assert previous <= r.start < r.end <= t.duration_seconds
            previous = r.end
        else:
            assert r.start is r.end is None and r.issues
        at = r.raw_end
        units = r.utf16_end
    assert Transcript.model_validate_json(t.model_dump_json()) == t


def test_fully_aligned_short_and_stable_ids(result):
    r = result(" سلام دنیا!")
    c = (Candidate.capture(" سلام", 0.0, 2.0), Candidate.capture(" دنیا!", 2.0, 4.0))
    t = build_transcript(r, c)
    assert t.alignment_complete and len(t.regions) == 2
    assert build_transcript(r, c) == t
    assert_lossless(t)


@pytest.mark.parametrize(
    "start,end,issue",
    [
        (None, None, "missing_timestamps"),
        (4.0, 3.0, "invalid_interval"),
        (2.0, 11.0, "out_of_range"),
        (-1.0, 3.0, "out_of_range"),
        (float("nan"), 3.0, "nonfinite_timestamp"),
        (2.0, float("inf"), "nonfinite_timestamp"),
        (2.0, 2.0, "invalid_interval"),
    ],
)
def test_bad_middle_interval_preserves_neighbors(result, start, end, issue):
    t = build_transcript(
        result("یک دو سه"),
        (
            Candidate.capture("یک", 0.0, 1.0),
            Candidate.capture(" دو", start, end),
            Candidate.capture(" سه", 6.0, 8.0),
        ),
    )
    assert [r.alignment for r in t.regions] == ["aligned", "unaligned", "aligned"]
    assert issue in t.regions[1].issues
    assert t.regions[-1].start == 6.0 and not t.alignment_complete
    assert_lossless(t)


def test_overlap_rejects_both_participants_only(result):
    t = build_transcript(
        result("یک دو سه"),
        (
            Candidate.capture("یک", 0.0, 3.0),
            Candidate.capture(" دو", 2.0, 4.0),
            Candidate.capture(" سه", 6.0, 8.0),
        ),
    )
    assert [r.alignment for r in t.regions] == ["unaligned", "unaligned", "aligned"]
    assert all("overlap" in r.issues for r in t.regions[:2])
    assert_lossless(t)


def test_incomplete_coverage_keeps_unique_safe_anchors(result):
    t = build_transcript(
        result("یک متن گمشده سه"),
        (Candidate.capture("یک", 0.0, 1.0), Candidate.capture("سه", 6.0, 8.0)),
    )
    assert len(t.regions) == 3 and t.regions[1].text == " متن گمشده "
    assert [r.alignment for r in t.regions] == ["aligned", "unaligned", "aligned"]
    assert_lossless(t)


def test_repeated_phrases_only_align_with_exact_sequence_correspondence(result):
    r = result("سلام سلام پایان")
    exact = build_transcript(
        r,
        (
            Candidate.capture("سلام", 0.0, 1.0),
            Candidate.capture("سلام", 2.0, 3.0),
            Candidate.capture("پایان", 4.0, 5.0),
        ),
    )
    partial = build_transcript(
        r, (Candidate.capture("سلام", 0.0, 1.0), Candidate.capture("پایان", 4.0, 5.0))
    )
    assert exact.alignment_complete
    assert partial.regions[0].text == "سلام سلام " and partial.regions[0].start is None
    assert partial.regions[-1].start == 4.0
    assert_lossless(exact)
    assert_lossless(partial)


def test_unicode_offsets_and_normalization_are_lossless(result):
    raw = "يک ا\u0653ب،🙂 می\u200cروم!"
    t = build_transcript(
        result(raw),
        (
            Candidate.capture("یک", 0.0, 1.0),
            Candidate.capture("آب،🙂", 2.0, 3.0),
            Candidate.capture("می\u200cروم!", 4.0, 5.0),
        ),
    )
    assert t.alignment_complete and t.raw_text == raw
    assert t.regions[-1].utf16_start == t.regions[-1].raw_start + 1
    assert_lossless(t)


def test_punctuation_and_zwnj_are_not_guessed_away(result):
    for raw, observed in [("می\u200cروم", "میروم"), ("سلام؟", "سلام!")]:
        t = build_transcript(result(raw), (Candidate.capture(observed, 0.0, 1.0),))
        assert not t.alignment_complete and all(r.start is None for r in t.regions)
        assert_lossless(t)


def test_invariants_across_unicode_and_missing_interval_combinations(result):
    for texts in [("سلام", "سلام", "🙂"), ("ا\u0653", "يک", "می\u200cروم"), ("الف،", "ب!", "ج")]:
        for mask in product((False, True), repeat=3):
            raw = " ".join(texts)
            candidates = tuple(
                Candidate.capture(text, None if bad else i * 2.0, None if bad else i * 2.0 + 1.0)
                for i, (text, bad) in enumerate(zip(texts, mask, strict=True))
            )
            t = build_transcript(result(raw), candidates)
            assert t.alignment_complete == (not any(mask))
            assert_lossless(t)


@pytest.fixture
def state_factory(tmp_path):
    states = []

    def create(partial=True):
        class Controlled(MockBackend):
            count = 0

            def model_info(self):
                return ModelInfo(
                    id="controlled", revision="test", runtime="fault-injection", simulated=True
                )

            def transcribe(self, audio, config):
                self.count += 1
                duration = audio.metadata.duration_seconds
                text = ("ابتدا", "میانه", "پایان")[(self.count - 1) % 3]
                invalid = partial and self.count == 2
                return BackendOutput(
                    raw_text=text,
                    alignment_candidates=(
                        Candidate.capture(
                            text, None if invalid else 0.0, None if invalid else duration
                        ),
                    ),
                )

        registry = ModelRegistry()
        registry.register("controlled", Controlled)
        state = StudioState(tmp_path / str(len(states)), AppConfig(), registry)
        states.append(state)
        return state

    yield create
    for state in states:
        state.close()


def submit(state, path):
    body = path.read_bytes()
    key = state.submit(io.BytesIO(body), len(body), "controlled")
    state.pool.submit(lambda: None).result(timeout=10)
    assert state.get(key)["status"] == "done", state.get(key)["error"]
    return key


def test_invalid_middle_chunk_neighbors_global_times_and_legacy_projection(
    state_factory, wav_factory
):
    state = state_factory()
    key = submit(state, wav_factory(frames=45 * 16000))
    job = state.public_job(key)
    t = require_transcript(state, key)
    assert job["routing"]["resolved_mode"] == "long" and job["total_chunks"] == 3
    assert t.raw_text == "ابتدا\nمیانه\nپایان" and len(t.sources) == 3
    meaningful = [r for r in t.regions if r.text.strip()]
    assert [(r.start, r.end, r.source_chunk) for r in meaningful] == [
        (0.0, 20.0, 0),
        (None, None, 1),
        (40.0, 45.0, 2),
    ]
    assert not t.alignment_complete and job["result"]["segments"] == []
    assert "srt" not in job["files"] and "میانه" in state.export(key, "txt").decode()
    assert "میانه" in json.loads(state.export(key, "json"))["raw_text"]
    assert StoredJob.model_validate_json(state.store.read(state.store.path(key, "status.json")))
    assert_lossless(t)
    with pytest.raises(StudioRequestError, match="Complete subtitles unavailable"):
        subtitles(state, key, "srt")
    with pytest.raises(CapabilityError):
        render(TranscriptionResult.model_validate_json(json.dumps(job["result"])), "srt")


def test_region_edit_reload_and_original_immutable(state_factory, wav_factory):
    state = state_factory()
    key = submit(state, wav_factory(frames=45 * 16000))
    t = require_transcript(state, key)
    before = {
        name: state.store.read(state.store.path(key, name))
        for name in ("status.json", "transcript.v1.json")
    }
    edits = {r.id: ("ویرایش " + r.text if r.text.strip() else r.text) for r in t.regions}
    text = "".join(edits[r.id] for r in t.regions)
    saved = save_region_draft(
        state, key, RegionDraftWrite(text=text, revision=0, region_texts=edits)
    )
    assert saved["revision"] == 1 and not state.store.path(key, "draft.json").exists()
    assert region_draft(state, key) == saved
    for name, body in before.items():
        assert state.store.read(state.store.path(key, name)) == body
    state.close()
    reopened = StudioState(state.root, AppConfig(), state.registry)
    try:
        assert region_draft(reopened, key) == saved
        assert require_transcript(reopened, key) == t
    finally:
        reopened.close()


def test_region_validation_revision_conflict_and_subtitle_eligibility(state_factory, wav_factory):
    state = state_factory(partial=False)
    key = submit(state, wav_factory(frames=5 * 16000))
    t = require_transcript(state, key)
    assert t.alignment_complete
    edits = {r.id: "ویرایش" for r in t.regions}
    saved = save_region_draft(
        state, key, RegionDraftWrite(text="ویرایش", revision=0, region_texts=edits)
    )
    for kind in ("srt", "vtt"):
        assert "ویرایش" in subtitles(state, key, kind).decode()
    with pytest.raises(StudioRequestError, match="another tab"):
        save_region_draft(state, key, RegionDraftWrite(text="stale", revision=0))
    for bad in ({"0": "بد"}, {r.id: "بد" for r in t.regions}):
        with pytest.raises(StudioRequestError):
            save_region_draft(
                state,
                key,
                RegionDraftWrite(
                    text="wrong combined", revision=saved["revision"], region_texts=bad
                ),
            )
    save_region_draft(state, key, RegionDraftWrite(text="whole edit", revision=1))
    with pytest.raises(StudioRequestError, match="Whole-text edits"):
        subtitles(state, key, "vtt")


def test_corrupt_sidecar_and_old_draft_are_preserved_not_reinterpreted(state_factory, wav_factory):
    state = state_factory(False)
    key = submit(state, wav_factory())
    legacy = state.store.path(key, "draft.json")
    legacy.write_text('{"historical":true}')
    with pytest.raises(StudioRequestError, match="Legacy draft exists"):
        region_draft(state, key)
    assert legacy.read_text() == '{"historical":true}'
    sidecar = state.store.path(key, "transcript.v1.json")
    sidecar.write_text("{}")
    assert "transcript_warning" in state.public_job(key)
    assert sidecar.read_text() == "{}" and state.get(key)["status"] == "done"


def test_historical_job_without_sidecar_remains_legacy(state_factory, wav_factory):
    state = state_factory(False)
    key = submit(state, wav_factory())
    path = state.store.path(key, "transcript.v1.json")
    path.unlink()
    assert "transcript" not in state.public_job(key)
    with pytest.raises(StudioRequestError) as exc:
        require_transcript(state, key)
    assert exc.value.status == 404 and not path.exists()


@pytest.mark.parametrize("payload", [None, (), "invalid", [{"text": "دو", "timestamp": [2.0]}]])
def test_whisper_malformed_offsets_retain_raw_text(result, payload):
    from persianasr.backends.whisper import timestamp_candidates

    t = build_transcript(
        result("یک دو سه"), timestamp_candidates({"text": "یک دو سه", "offsets": payload})
    )
    assert not t.alignment_complete
    assert_lossless(t)


def test_whisper_candidate_capture_preserves_valid_neighbors(result):
    from persianasr.backends.whisper import timestamp_candidates, timestamp_segments

    decoded = {
        "text": "یک دو سه",
        "offsets": [
            {"text": "یک", "timestamp": (0.0, 1.0)},
            {"text": " دو", "timestamp": (None, None)},
            {"text": " سه", "timestamp": (6.0, 8.0)},
        ],
    }
    assert timestamp_segments(decoded, 10.0)[0] == ()
    t = build_transcript(result(decoded["text"]), timestamp_candidates(decoded))
    assert [r.start for r in t.regions] == [0.0, None, 6.0]
    assert_lossless(t)


@pytest.mark.parametrize("middle", [(None, None), (float("nan"), 3.0), (3.0, 12.0), (3.0, 2.0)])
def test_accelerated_raw_candidates_survive_legacy_clipping_or_failure(
    result, wav_factory, monkeypatch, middle
):
    from types import SimpleNamespace

    from persianasr.backends.accelerated import FasterWhisperBackend
    from persianasr.config import FasterWhisperConfig, InferenceConfig

    monkeypatch.setattr("persianasr.backends.accelerated.to_mono_float32", lambda audio: [])
    rows = [
        SimpleNamespace(text="یک", start=0.0, end=1.0),
        SimpleNamespace(text=" دو", start=middle[0], end=middle[1]),
        SimpleNamespace(text=" سه", start=6.0, end=8.0),
    ]
    backend = FasterWhisperBackend(FasterWhisperConfig(device="cpu"))
    backend._model = SimpleNamespace(
        transcribe=lambda *args, **kw: (iter(rows), None),
        model=SimpleNamespace(device="cpu", compute_type="int8"),
    )
    output = backend.transcribe(decode(wav_factory(frames=10 * 16000)), InferenceConfig())
    assert output.raw_text == "یک دو سه"
    t = build_transcript(result(output.raw_text), output.alignment_candidates)
    assert [r.start for r in t.regions] == [0.0, None, 6.0]
    assert_lossless(t)


@pytest.mark.parametrize(
    "field,value",
    [
        ("raw_start", 1),
        ("raw_end", 100),
        ("utf16_end", 100),
        ("id", "r-wrong"),
        ("source_chunk", 5),
        ("end", 20.0),
        ("start", None),
        ("speaker_id", "invented"),
    ],
)
def test_contract_rejects_corrupt_identity_coverage_and_timing(result, field, value):
    t = build_transcript(result("سلام"), (Candidate.capture("سلام", 0.0, 1.0),))
    data = json.loads(t.model_dump_json())
    data["regions"][0][field] = value
    with pytest.raises(ValueError):
        Transcript.model_validate_json(json.dumps(data))


def test_global_uncertainty_without_candidates_is_not_upgraded(result):
    from persianasr.schemas import Segment

    original = result("سلام").model_copy(
        update={
            "warnings": ("Uncertain segment timestamps",),
            "segments": (Segment(start=0.0, end=1.0, raw_text="سلام", display_text="سلام"),),
        }
    )
    t = build_transcript(original)
    assert not t.alignment_complete and t.regions[0].start is None
    assert_lossless(t)
