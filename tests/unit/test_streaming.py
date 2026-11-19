import struct

import pytest

from persianasr.backends.mock import MockBackend
from persianasr.config import StreamingConfig
from persianasr.registry import ModelRegistry
from persianasr.streaming import (
    HEADER,
    Agreement,
    AudioFrame,
    FrameValidator,
    HypothesisWord,
    StreamError,
    StreamingRecognizer,
)


def word(text, index):
    return HypothesisWord(text, index * 0.2, (index + 1) * 0.2)


def test_agreement_repeated_persian_words_punctuation_zwnj_and_immutable_prefix():
    a = Agreement()
    first = [word(t, i) for i, t in enumerate(["سلام،", "سلام", "می‌روم", "امروز"])]
    assert a.update(first)[0] == []
    committed, pending = a.update(
        [word(t, i) for i, t in enumerate(["سلام", "سلام", "می‌روم", "فردا"])]
    )
    assert [w.text for w in committed] == ["سلام", "سلام", "می‌روم"]
    assert [w.text for w in pending] == ["فردا"]
    assert a.update([word("تغییر", 0)])[0] == []
    assert len(a.committed) == 3
    with pytest.raises(StreamError, match="unstable_committed_prefix"):
        a.update([word("تغییر", 0)], final=True)
    assert len(a.committed) == 3


@pytest.mark.parametrize(
    "data,code",
    [
        (b"", "invalid_audio_frame"),
        (b"x" * 3222, "invalid_audio_frame"),
        (HEADER.pack(1, 0, 1.0) + b"\0\0", "out_of_order_audio"),
        (HEADER.pack(0, 2, 1.0) + b"\0\0", "out_of_order_audio"),
        (HEADER.pack(0, 0, float("nan")) + b"\0\0", "invalid_capture_timestamp"),
    ],
)
def test_invalid_frames(data, code):
    with pytest.raises(StreamError, match=code):
        FrameValidator(1).accept(data)


def test_frame_duration_and_duplicate_rejection():
    v = FrameValidator(1)
    for seq in range(10):
        v.accept(HEADER.pack(seq, seq * 1600, seq * 100.0) + bytes(3200))
    with pytest.raises(StreamError, match="duration"):
        v.accept(HEADER.pack(10, 16000, 900.0625) + b"\0\0")
    with pytest.raises(StreamError, match="out_of_order"):
        v.accept(HEADER.pack(9, 14400, 1000.0) + b"\0\0")


class TestVAD:
    __test__ = False

    def probability(self, pcm):
        return 1.0 if any(pcm) else 0.0


def recognizer(config=None):
    registry, events = ModelRegistry(), []
    registry.register("mock", MockBackend)
    r = StreamingRecognizer(
        registry, "mock", config or StreamingConfig(), lambda k, f: events.append((k, f)), TestVAD()
    )
    return r, events


def feed(r, seconds, *, signal=True):
    pcm = struct.pack("<h", 2000 if signal else 0) * 1600
    for n in range(round(seconds * 10)):
        r.feed(AudioFrame(n, n * 1600, n * 100.0, pcm))


def test_silence_no_hallucination_and_empty_stop():
    r, events = recognizer()
    feed(r, 30, signal=False)
    r.finish()
    assert events == [] and r.calls == 0
    assert len(r.pre) <= 10 and len(r.pending) < 1024


def test_short_utterance_stop_flushes_partial_32ms_block():
    r, events = recognizer()
    feed(r, 0.1)
    r.finish()
    final = [f for k, f in events if k == "transcript.final"]
    assert len(final) == 1
    assert final[0]["audio_start"] == 0
    assert final[0]["audio_end"] == 0.1


def test_vad_endpoint_brief_pause_and_stop():
    r, events = recognizer()
    feed(r, 1)
    feed(r, 0.2, signal=False)
    assert not any(k == "transcript.final" for k, _ in events)
    feed(r, 1)
    feed(r, 0.8, signal=False)
    assert len([k for k, _ in events if k == "transcript.final"]) == 1
    r.finish()
    assert len([k for k, _ in events if k == "transcript.final"]) == 1


def test_thirty_minutes_simulated_continuous_audio_bounded_context():
    r, events = recognizer(StreamingConfig(context_seconds=6))
    feed(r, 1800)
    r.finish()
    final = [f for k, f in events if k == "transcript.final"]
    assert len(final) > 290
    assert len({f["segment_id"] for f in final}) == len(final)
    assert all(a["audio_end"] <= b["audio_start"] for a, b in zip(final, final[1:], strict=False))
    assert r.max_context_samples <= 6 * 16000
    assert len(r.audio) == 0 and len(r.pending) == 0
    assert r.processed == 1800 * 16000


def test_word_timestamp_context_trims_only_committed_samples():
    from persianasr.backends import BackendOutput
    from persianasr.schemas import ModelCapabilities, Segment, Word

    class TimedBackend(MockBackend):
        def capabilities(self):
            return ModelCapabilities(segment_timestamps=True, word_timestamps=True)

        def transcribe(self, audio, config):
            values = struct.unpack("<" + "h" * (len(audio.pcm) // 2), audio.pcm)
            words = []
            start = 0
            while start < len(values):
                end = start + 1
                while end < len(values) and values[end] == values[start]:
                    end += 1
                words.append(
                    Word(text="واژه" + str(values[start]), start=start / 16000, end=end / 16000)
                )
                start = end
            text = " ".join(w.text for w in words)
            return BackendOutput(
                raw_text=text,
                segments=(
                    Segment(
                        start=0.0,
                        end=audio.metadata.duration_seconds,
                        raw_text=text,
                        display_text=text,
                        words=tuple(words),
                    ),
                ),
            )

    registry, events = ModelRegistry(), []
    registry.register("mock", TimedBackend)
    r = StreamingRecognizer(
        registry,
        "mock",
        StreamingConfig(context_seconds=6),
        lambda k, f: events.append((k, f)),
        TestVAD(),
    )
    for n in range(120):
        r.feed(AudioFrame(n, n * 1600, (n + 1) * 100.0, struct.pack("<h", n // 2 + 1) * 1600))
    r.finish()
    finals = [f for k, f in events if k == "transcript.final"]
    text = " ".join(f["raw_text"] for f in finals)
    assert text.split() == ["واژه" + str(n) for n in range(1, 61)]
    assert r.max_context_samples <= 6 * 16000


def test_adaptive_scheduler_coalesces_updates_without_discarding_audio(monkeypatch):
    r, events = recognizer(StreamingConfig(context_seconds=6))
    clock = iter([10.0, 12.0])
    monkeypatch.setattr("persianasr.streaming.perf_counter", lambda: next(clock))
    r.audio = bytearray(struct.pack("<h", 1000) * 16000)
    r._infer(final=False)
    assert r.next_interval_samples > r.config.inference_interval_ms * 16
    assert len(r.audio) == 32000
    assert any(k == "transcript.partial" for k, _ in events)
