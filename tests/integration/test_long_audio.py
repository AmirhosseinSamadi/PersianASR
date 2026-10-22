"""Frame preservation and orchestration tests; fake transcripts never claim ASR accuracy."""

import json
from dataclasses import replace

import pytest

from persianasr.audio import decode
from persianasr.backends import BackendOutput
from persianasr.backends.mock import MockBackend
from persianasr.cli import main
from persianasr.config import AppConfig, InferenceConfig, LongAudioConfig
from persianasr.errors import BackendError, CapabilityError
from persianasr.pipeline.long_audio import (
    LongAudioResult,
    slice_audio,
    split_audio,
    transcribe_long,
)
from persianasr.registry import ModelRegistry
from persianasr.schemas import Segment


class Repeated(MockBackend):
    def transcribe(self, audio, config):
        return BackendOutput(
            raw_text="تکرار",
            segments=(
                Segment(
                    start=0.0,
                    end=audio.metadata.duration_seconds,
                    raw_text="تکرار",
                    display_text="تکرار",
                ),
            ),
        )


def registry(backend=None):
    result = ModelRegistry()
    result.register("mock", lambda: backend or Repeated())
    return result


def config(**kwargs):
    return AppConfig(long_audio=LongAudioConfig(chunk_seconds=1.0), **kwargs)


@pytest.mark.parametrize("channels", [1, 2])
@pytest.mark.parametrize("width", [1, 2, 3, 4])
def test_every_pcm_frame_once_in_order(wav_factory, channels, width):
    audio = decode(wav_factory(channels=channels, width=width, rate=44100, frames=1001))
    size = 1001 * channels * width
    audio = replace(audio, pcm=bytes(i % 251 for i in range(size)))
    ranges = split_audio(audio, 0.007, 10)
    assert ranges == ((0, 308), (308, 616), (616, 924), (924, 1001))
    chunks = [slice_audio(audio, a, b) for a, b in ranges]
    assert b"".join(c.pcm for c in chunks) == audio.pcm
    assert sum(c.metadata.frames for c in chunks) == 1001
    assert all(
        c.metadata.channels == channels and c.metadata.sample_width_bytes == width for c in chunks
    )


def test_merge_keeps_repeated_speech_and_global_timestamps(wav_factory):
    path = wav_factory(frames=36000)
    updates = []
    result = transcribe_long(
        path, "mock", registry(), config(), progress=lambda a, b: updates.append((a, b))
    )
    assert result.result.raw_text == "تکرار\nتکرار\nتکرار"
    assert [(s.start, s.end) for s in result.result.segments] == [(0, 1), (1, 2), (2, 2.25)]
    assert updates == [(1, 3), (2, 3), (3, 3)]
    assert result.alignment_complete and result.result.model.simulated
    assert LongAudioResult.model_validate_json(result.model_dump_json()) == result


def test_partial_alignment_withholds_whole_srt_but_preserves_text(wav_factory):
    class Partial(Repeated):
        calls = 0

        def transcribe(self, audio, cfg):
            self.calls += 1
            if self.calls == 2:
                return BackendOutput(raw_text="بدون زمان")
            return super().transcribe(audio, cfg)

    result = transcribe_long(wav_factory(frames=36000), "mock", registry(Partial()), config())
    assert result.result.raw_text == "تکرار\nبدون زمان\nتکرار"
    assert not result.alignment_complete and not result.result.segments
    assert result.chunks[0].local_result.segments
    assert any("merged SRT withheld" in w for w in result.result.warnings)


def test_missing_middle_chunk_is_failure_not_partial_success(wav_factory):
    class Broken(Repeated):
        calls = 0

        def transcribe(self, audio, cfg):
            self.calls += 1
            if self.calls == 2:
                raise BackendError("deliberate test failure")
            return super().transcribe(audio, cfg)

    backend = Broken()
    with pytest.raises(BackendError, match="chunk 2/3 failed"):
        transcribe_long(wav_factory(frames=36000), "mock", registry(backend), config())
    assert backend.calls == 2


def test_budget_rejected_before_loading(wav_factory):
    backend = Repeated()
    cfg = AppConfig(long_audio=LongAudioConfig(chunk_seconds=1.0, max_chunks=2))
    with pytest.raises(ValueError, match="max_chunks"):
        transcribe_long(wav_factory(frames=36000), "mock", registry(backend), cfg)
    assert not backend.loaded


def test_silence_does_not_create_phantom_text(wav_factory):
    result = transcribe_long(
        wav_factory(frames=36000, silent=True), "mock", registry(MockBackend()), config()
    )
    assert result.result.raw_text == "" and result.result.segments == ()


@pytest.mark.parametrize(
    "inference", [InferenceConfig(timestamps="word"), InferenceConfig(diarization=True)]
)
def test_cross_chunk_unsupported_features_fail_early(wav_factory, inference):
    with pytest.raises(CapabilityError, match="Long audio"):
        transcribe_long(wav_factory(), "mock", registry(), config(inference=inference))


def test_cli_long_sidecar_and_srt(wav_factory, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("persianasr.cli.default_registry", lambda *args: registry())
    cfg = tmp_path / "config.json"
    cfg.write_text(config().model_dump_json(), encoding="utf-8")
    output = tmp_path / "exports"
    assert (
        main(
            [
                "transcribe",
                "--backend",
                "mock",
                "--long-audio",
                "--config",
                str(cfg),
                "--input",
                str(wav_factory(frames=36000)),
                "--output",
                str(output),
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert "Processed chunk 3/3" in captured.err
    assert len(payload["exports"]) == 4
    sidecar = next(output.glob("*.chunks.json"))
    assert len(LongAudioResult.model_validate_json(sidecar.read_text()).chunks) == 3


def test_cli_failed_chunk_creates_no_exports(wav_factory, tmp_path, monkeypatch, capsys):
    class Broken(Repeated):
        def transcribe(self, audio, cfg):
            raise BackendError("deliberate failure")

    monkeypatch.setattr("persianasr.cli.default_registry", lambda *args: registry(Broken()))
    output = tmp_path / "exports"
    assert (
        main(
            [
                "transcribe",
                "--backend",
                "mock",
                "--long-audio",
                "--input",
                str(wav_factory()),
                "--output",
                str(output),
            ]
        )
        == 2
    )
    assert not output.exists()
    assert "chunk 1/1 failed" in capsys.readouterr().err


def test_tiny_chunk_rejected(wav_factory):
    with pytest.raises(ValueError, match="no complete audio frame"):
        split_audio(decode(wav_factory()), 0.0000001, 10)


def test_fractional_chunk_times_use_source_frame_boundaries(wav_factory):
    cfg = AppConfig(long_audio=LongAudioConfig(chunk_seconds=0.007, max_chunks=10))
    result = transcribe_long(wav_factory(rate=44100, frames=1001), "mock", registry(), cfg)
    assert [(s.start, s.end) for s in result.result.segments] == [
        (0, 308 / 44100),
        (308 / 44100, 616 / 44100),
        (616 / 44100, 924 / 44100),
        (924 / 44100, 1001 / 44100),
    ]


def test_incomplete_segment_text_withholds_merged_alignment(wav_factory):
    class Incomplete(Repeated):
        def transcribe(self, audio, cfg):
            return super().transcribe(audio, cfg).model_copy(update={"raw_text": "تکرار جاافتاده"})

    result = transcribe_long(wav_factory(), "mock", registry(Incomplete()), config())
    assert result.result.raw_text == "تکرار جاافتاده"
    assert not result.alignment_complete and not result.result.segments


def test_sidecar_rejects_edited_merged_text(wav_factory):
    result = transcribe_long(wav_factory(), "mock", registry(), config())
    payload = json.loads(result.model_dump_json())
    payload["result"]["raw_text"] = "changed"
    with pytest.raises(ValueError, match="Merged text differs"):
        LongAudioResult.model_validate_json(json.dumps(payload))
