import json

import pytest

from persianasr.audio import decode
from persianasr.backends import BackendOutput
from persianasr.backends.mock import MockBackend
from persianasr.cli import main
from persianasr.config import AppConfig, InferenceConfig
from persianasr.errors import BackendError, CapabilityError
from persianasr.evaluation import score_result
from persianasr.exporters import render, srt_timestamp, write_exports
from persianasr.pipeline import TranscriptionPipeline
from persianasr.registry import ModelRegistry, default_registry
from persianasr.schemas import Segment, TranscriptionResult


def run(path):
    return TranscriptionPipeline(default_registry()).transcribe(path, "mock")


def test_full_pipeline_and_exports(wav_factory, tmp_path):
    result = run(wav_factory())
    assert result.model.simulated
    assert result.segments[0].start == 0.0
    assert result.segments[0].end == result.audio.duration_seconds
    assert result.processing.duration_seconds >= result.processing.inference_seconds >= 0
    assert result.segments[0].words is None
    paths = write_exports(result, tmp_path / "exports")
    assert len(paths) == 3
    assert "SIMULATED" in paths[0].read_text(encoding="utf-8")
    assert TranscriptionResult.model_validate_json(paths[1].read_text(encoding="utf-8")) == result
    srt = paths[2].read_text(encoding="utf-8")
    assert srt.startswith("1\n00:00:00,000 --> 00:00:00,100\n")
    assert "SIMULATED" in srt
    with pytest.raises(CapabilityError, match="excluded"):
        score_result("reference", result)


@pytest.mark.parametrize("width", [1, 2, 3, 4])
def test_silence_produces_empty_result(wav_factory, width):
    result = run(wav_factory(width=width, silent=True))
    assert result.raw_text == result.display_text == ""
    assert result.segments == ()
    assert render(result, "srt") == ""


def test_raw_preserved(wav_factory):
    class Orthographic(MockBackend):
        def transcribe(self, audio, config):
            return BackendOutput(
                raw_text="كي  ",
                segments=(Segment(start=0.0, end=0.1, raw_text="كي  ", display_text="ki"),),
            )

    registry = ModelRegistry()
    registry.register("mock", Orthographic)
    result = TranscriptionPipeline(registry).transcribe(wav_factory(), "mock")
    assert result.raw_text == result.segments[0].raw_text == "كي  "
    assert result.display_text == result.segments[0].display_text == "کی"


@pytest.mark.parametrize("exception", [RuntimeError("broken"), MemoryError("OOM")])
def test_inference_failure(wav_factory, exception):
    class Failing(MockBackend):
        def transcribe(self, audio, config):
            raise exception

    registry = ModelRegistry()
    registry.register("mock", Failing)
    with pytest.raises(BackendError, match="no fallback"):
        TranscriptionPipeline(registry).transcribe(wav_factory(), "mock")
    # The semaphore must still be usable after failure.
    with registry.lease("mock"):
        pass


def test_unloaded_backend(wav_factory):
    with pytest.raises(BackendError, match="not loaded"):
        MockBackend().transcribe(decode(wav_factory()), InferenceConfig())


def test_srt_capability_and_edits(wav_factory):
    result = run(wav_factory())
    edited = TranscriptionResult.model_validate({**result.model_dump(), "edited_text": "Edited"})
    assert "Edited" in render(edited, "txt", edited=True)
    assert edited.raw_text == result.raw_text
    with pytest.raises(CapabilityError, match="segment-level"):
        render(edited, "srt", edited=True)
    config = AppConfig(inference=InferenceConfig(timestamps="none"))
    no_segments = TranscriptionPipeline(default_registry(), config).transcribe(
        wav_factory(), "mock"
    )
    with pytest.raises(CapabilityError):
        render(no_segments, "srt")


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (59.9996, "00:01:00,000"),
        (3600.001, "01:00:00,001"),
        (0.0004, "00:00:00,000"),
    ],
)
def test_srt_rounding(seconds, expected):
    assert srt_timestamp(seconds) == expected


def test_cli_commands(wav_factory, tmp_path, capsys):
    assert main(["models", "list"]) == 0
    assert len(json.loads(capsys.readouterr().out)) == 5
    assert main(["metrics", "--reference", "one two", "--prediction", "one"]) == 0
    assert json.loads(capsys.readouterr().out)["wer"]["rate"] == 0.5
    path = wav_factory()
    assert (
        main(
            [
                "transcribe",
                "--backend",
                "mock",
                "--input",
                str(path),
                "--output",
                str(tmp_path / "out"),
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["simulated"] is True
    assert (
        main(
            [
                "transcribe",
                "--backend",
                "missing",
                "--input",
                str(path),
                "--output",
                str(tmp_path / "out"),
            ]
        )
        == 2
    )
    assert "error:" in capsys.readouterr().err


def test_config_from_json(tmp_path):
    path = tmp_path / "config.json"
    path.write_text('{"inference": {"timestamps": "none"}}', encoding="utf-8")
    assert AppConfig.from_file(path).inference.timestamps == "none"
