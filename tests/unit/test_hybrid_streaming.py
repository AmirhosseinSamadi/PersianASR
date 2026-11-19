"""Deterministic sample ownership; no model weights or native runtime required."""

import hashlib
import struct

import pytest

from persianasr.backends.mock import MockBackend
from persianasr.config import StreamingConfig
from persianasr.hybrid_streaming import HybridRecognizer
from persianasr.registry import ModelRegistry
from persianasr.streaming import AudioFrame, StreamError


class VAD:
    def probability(self, pcm):
        return float(any(pcm))


def recognizer(**overrides):
    registry, calls, events = ModelRegistry(), [], []

    class Backend(MockBackend):
        def transcribe(self, audio, config):
            calls.append(bytes(audio.pcm))
            return super().transcribe(audio, config)

    registry.register("mock", Backend)
    config = StreamingConfig(
        policy="hybrid_utterance_finalization",
        backend="mock",
        min_speech_ms=32,
        pre_speech_ms=64,
        post_speech_ms=32,
        **overrides,
    )
    r = HybridRecognizer(registry, "mock", config, lambda k, f: events.append((k, f)), VAD())
    return r, calls, events


def feed(r, pcm):
    for at in range(0, len(pcm), 3200):
        block = pcm[at : at + 3200]
        offset = r.received
        r.feed(AudioFrame(offset // 1600, offset, 1000 + (offset + len(block) // 2) / 16, block))


def signal(blocks, value=1000):
    return struct.pack("<h", value) * blocks * 512


def assert_coverage(r, pcm, events):
    report = r.coverage_report()
    assert report["complete"] and report["unaccounted_samples"] == 0
    assert report["received_samples"] == len(pcm) // 2
    cursor = 0
    by_id = {e["utterance_id"]: e for k, e in events if k == "transcript.final"}
    for region in report["regions"]:
        a, b = region["start_sample"], region["end_sample"]
        assert a == cursor and b > a
        cursor = b
        if region["kind"] == "finalized_utterance":
            final = by_id[region["utterance_id"]]
            assert final["start_sample"] == a and final["end_sample"] == b
            assert (
                final["source_inference"]["pcm_sha256"]
                == hashlib.sha256(pcm[a * 2 : b * 2]).hexdigest()
            )
            assert final["revision"] == 1 and final["finalization_state"] == "finalized"
    assert cursor == len(pcm) // 2


def test_vad_endpoints_preserve_exact_audio_and_commit_whole_utterances():
    r, calls, events = recognizer(min_silence_ms=64)
    pcm = signal(10, 0) + signal(10) + signal(4, 0) + signal(5, 2000) + signal(3, 0) + b"\0\0" * 3
    feed(r, pcm)
    r.finish()
    finals = [e for k, e in events if k == "transcript.final"]
    assert len(finals) == len({e["utterance_id"] for e in finals}) == 2
    assert len(calls) == 2
    assert_coverage(r, pcm, events)
    count = len(events)
    r.finish()
    assert len(events) == count


def test_previews_never_commit_and_stop_finalizes_actual_short_tail():
    r, _, events = recognizer()
    pcm = signal(45)
    feed(r, pcm)
    previews = [e for k, e in events if k == "transcript.partial"]
    assert len(previews) >= 1 and not any(k == "transcript.final" for k, _ in events)
    assert [e["revision"] for e in previews] == list(range(1, len(previews) + 1))
    r.finish()
    assert sum(k == "transcript.final" for k, _ in events) == 1
    assert_coverage(r, pcm, events)

    r, calls, events = recognizer()
    short = struct.pack("<h", 1000) * 1003
    feed(r, short)
    r.finish()
    assert calls == [short]  # VAD padding must never enter ASR or accounting.
    assert_coverage(r, short, events)


def test_silence_is_accounted_without_inference():
    r, calls, events = recognizer()
    pcm = bytes(32006)
    feed(r, pcm)
    r.finish()
    assert calls == [] and events == []
    assert_coverage(r, pcm, events)


def test_bounded_split_uses_vad_gap_and_disjoint_final_cores_with_retained_overlap():
    r, _, events = recognizer(hybrid_window_seconds=6, hybrid_overlap_ms=160)
    pcm = signal(110) + signal(4, 0) + signal(110, 2000)
    feed(r, pcm)
    r.finish()
    finals = [e for k, e in events if k == "transcript.final"]
    assert len(finals) == 2
    assert finals[0]["finalization_reason"] == "bounded_vad_gap"
    assert finals[0]["end_sample"] == finals[1]["start_sample"]
    assert r.max_context_samples <= 6 * 16000 + 512
    assert_coverage(r, pcm, events)


def test_uninterrupted_audio_without_safe_boundary_fails_without_discarding_buffer():
    r, _, _ = recognizer(hybrid_window_seconds=6)
    with pytest.raises(StreamError, match="hybrid_boundary_unresolved"):
        feed(r, signal(200))
    assert r.audio and r.accounted == 0
    assert not r.coverage_report()["complete"]
    assert len(r.audio) // 2 <= 6 * 16000 + 512


def test_default_policy_and_invalid_policy_are_explicit():
    assert StreamingConfig().policy == "local_agreement"
    with pytest.raises(ValueError):
        StreamingConfig(policy="silent-fallback")


def test_failed_final_decode_does_not_delete_or_account_pending_speech():
    r, _, events = recognizer()
    pcm = signal(10)
    feed(r, pcm)
    backend = r.registry.load("mock")

    def fail(*args, **kwargs):
        raise RuntimeError("controlled decoder failure")

    backend.transcribe = fail
    before = bytes(r.audio)
    with pytest.raises(RuntimeError, match="controlled decoder failure"):
        r.finish()
    assert bytes(r.audio) == before == pcm
    assert not any(k == "transcript.final" for k, _ in events)
    assert not r.coverage_report()["complete"]
    assert r.coverage_report()["unaccounted_samples"] == len(pcm) // 2


def test_a2_deferred_tail_is_bounded_exact_and_finalized_only_after_stop():
    r, calls, events = recognizer(defer_on_boundary=True, hybrid_window_seconds=6)
    pcm = signal(40) + signal(24, 0) + signal(1100)
    r.deferred_reader = lambda a, b: pcm[a * 2 : b * 2]
    feed(r, pcm)
    committed = [e for k, e in events if k == "transcript.final"]
    assert committed and any(k == "transcript.partial" for k, _ in events)
    assert r.deferred_start is not None and not r.audio and not r.pending
    assert r.max_context_samples <= 6 * 16000 + 512
    assert not r.coverage_report()["complete"]
    count = len(calls)
    r.finish()
    assert len(calls) > count
    finals = [e for k, e in events if k == "transcript.final"]
    assert finals[: len(committed)] == committed
    assert len({e["segment_id"] for e in finals}) == len(finals)
    deferred = [e for e in finals if e.get("policy") == "deferred_after_stop"]
    assert len(deferred) >= 2
    assert deferred[0]["source_audio_start_sample"] == r.deferred_start
    assert deferred[0]["audio_start"] >= committed[-1]["audio_end"]
    report = r.coverage_report()
    assert report["complete"] and report["unaccounted_samples"] == 0
    assert report["deferred_pending_samples"] == 0
    cursor = 0
    for region in report["regions"]:
        assert region["start_sample"] == cursor
        cursor = region["end_sample"]
    assert cursor == len(pcm) // 2
    before = len(events)
    r.finish()
    assert len(events) == before


def test_a2_deferred_missing_alignment_retains_raw_text_and_never_invents_times():
    from persianasr.backends import BackendOutput

    r, _, events = recognizer(defer_on_boundary=True, hybrid_window_seconds=6)
    pcm = signal(210)
    r.deferred_reader = lambda a, b: pcm[a * 2 : b * 2]
    feed(r, pcm)
    backend = r.registry.load("mock")
    backend.transcribe = lambda *a: BackendOutput(raw_text="unaligned recognized text")
    with pytest.raises(StreamError, match="deferred_alignment_unavailable"):
        r.finish()
    saved = [e for k, e in events if k == "session.unaligned"]
    assert saved[0]["raw_text"] == "unaligned recognized text"
    assert not any(k == "transcript.final" for k, _ in events)
    assert not r.coverage_report()["complete"]


def test_a2_cancel_deferred_keeps_unprocessed_coverage_explicit():
    r, _, events = recognizer(defer_on_boundary=True, hybrid_window_seconds=6)
    pcm = signal(210)
    r.deferred_reader = lambda a, b: pcm[a * 2 : b * 2]
    feed(r, pcm)
    r.cancel_requested = lambda: True
    r.finish()
    assert not r.coverage_report()["complete"]
    assert r.coverage_report()["deferred_pending_samples"] > 0
    assert not any(k == "transcript.final" for k, _ in events)
