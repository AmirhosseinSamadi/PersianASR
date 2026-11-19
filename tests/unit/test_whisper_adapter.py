import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from persianasr.audio import decode
from persianasr.backends import BackendOutput
from persianasr.backends.mock import MockBackend
from persianasr.backends.whisper import WhisperBackend, timestamp_segments
from persianasr.backends.whisper_assets import (
    ASSET_FILES,
    MANIFEST,
    MODEL_ID,
    REVISION,
    download_plan,
    prepare,
    sha256,
    verify_assets,
)
from persianasr.cli import main
from persianasr.config import InferenceConfig, WhisperConfig
from persianasr.errors import BackendError, CapabilityError
from persianasr.pipeline import TranscriptionPipeline
from persianasr.registry import ModelRegistry


@pytest.fixture
def bundle(tmp_path):
    # Synthetic assets exercise integrity checks only; they are never treated as real weights.
    directory = tmp_path / "model"
    directory.mkdir()
    for name in ASSET_FILES:
        (directory / name).write_text("fixture", encoding="utf-8")
    (directory / "config.json").write_text(
        json.dumps({"model_type": "whisper", "num_mel_bins": 128}),
        encoding="utf-8",
    )
    manifest = {
        "model_id": MODEL_ID,
        "revision": REVISION,
        "files": {
            name: {
                "size_bytes": (directory / name).stat().st_size,
                "sha256": sha256(directory / name),
            }
            for name in ASSET_FILES
        },
    }
    (directory / MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
    return directory


def test_download_requires_explicit_approval(tmp_path):
    with pytest.raises(BackendError, match="approve-download"):
        prepare(tmp_path / "weights")
    assert not (tmp_path / "weights").exists()


def test_plan_is_metadata_only(tmp_path):
    plan = download_plan(tmp_path / "weights")
    assert plan["model_id"] == MODEL_ID
    assert plan["downloads_started"] is False
    assert not (tmp_path / "weights").exists()


def test_verify_integrity(bundle):
    assert verify_assets(bundle, hashes=True)["revision"] == REVISION
    weights = bundle / "model.safetensors"
    # Same size, different hash: listing is cheap, but actual loading must catch tampering.
    weights.write_text("changed", encoding="utf-8")
    verify_assets(bundle)
    with pytest.raises(BackendError, match="Checksum"):
        verify_assets(bundle, hashes=True)


@pytest.mark.parametrize("change", ["identity", "revision", "missing", "architecture"])
def test_invalid_assets(bundle, change):
    manifest_path = bundle / MANIFEST
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if change == "identity":
        manifest["model_id"] = "openai/whisper-tiny"
    elif change == "revision":
        manifest["revision"] = "other"
    elif change == "missing":
        (bundle / "vocab.json").unlink()
    else:
        config = bundle / "config.json"
        config.write_text(
            json.dumps({"model_type": "whisper", "num_mel_bins": 80}), encoding="utf-8"
        )
        manifest["files"]["config.json"]["size_bytes"] = config.stat().st_size
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(BackendError):
        verify_assets(bundle)


def test_timestamp_offsets_are_preserved():
    segments, warnings = timestamp_segments(
        {
            "text": "سلام دنیا",
            "offsets": [
                {"text": "سلام", "timestamp": (0.2, 0.5)},
                {"text": " دنیا", "timestamp": (0.6, 1.0)},
            ],
        },
        1.0,
    )
    assert [(s.start, s.end) for s in segments] == [(0.2, 0.5), (0.6, 1.0)]
    assert not warnings


def test_real_pilot_boundary_float_noise_exports_srt(wav_factory, tmp_path):
    """Regression from the real 14.04 s clip; no audio-end tolerance or invented interval."""
    from persianasr.exporters import write_exports

    assert 702 * 0.02 > 14.04
    offsets = {"text": "سلام", "offsets": [{"text": "سلام", "timestamp": (0.0, 702 * 0.02)}]}

    class Boundary(MockBackend):
        def transcribe(self, audio, config):
            segments, warnings = timestamp_segments(offsets, audio.metadata.duration_seconds)
            return BackendOutput(raw_text="سلام", segments=segments, warnings=warnings)

    registry = ModelRegistry()
    registry.register("mock", Boundary)
    result = TranscriptionPipeline(registry).transcribe(wav_factory(frames=224640), "mock")
    assert result.audio.duration_seconds == 14.04
    assert result.segments[0].end == 14.04
    assert not any("without alignment" in warning for warning in result.warnings)
    paths = write_exports(result, tmp_path / "regression-exports")
    assert "00:00:14,040" in next(p for p in paths if p.suffix == ".srt").read_text(
        encoding="utf-8"
    )


@pytest.mark.parametrize("end", [14.0400000001, 14.06, float("inf"), 1e308])
def test_precision_normalization_does_not_accept_real_overshoot(end):
    segments, warnings = timestamp_segments(
        {"text": "سلام", "offsets": [{"text": "سلام", "timestamp": (0.0, end)}]},
        14.04,
    )
    assert not segments and warnings


def test_precision_normalization_preserves_off_grid_time():
    end = 0.123456789
    segments, warnings = timestamp_segments(
        {"text": "سلام", "offsets": [{"text": "سلام", "timestamp": (0.0, end)}]},
        1.0,
    )
    assert segments[0].end == end and not warnings


def test_precision_normalization_does_not_hide_real_overlap():
    segments, warnings = timestamp_segments(
        {
            "text": "سلام دنیا",
            "offsets": [
                {"text": "سلام", "timestamp": (0.0, 0.5)},
                {"text": " دنیا", "timestamp": (0.5 - 1e-9, 1.0)},
            ],
        },
        1.0,
    )
    assert not segments and warnings


@pytest.mark.parametrize(
    "offset",
    [
        {"text": "سلام", "timestamp": (None, 0.5)},
        {"text": "سلام", "timestamp": (-1.0, 0.5)},
        {"text": "سلام", "timestamp": (0.8, 0.5)},
        {"text": "سلام", "timestamp": (0.0, 1.1)},
        {"text": "سلام", "timestamp": (0.0, float("nan"))},
        {"text": "سلام", "timestamp": (0.0, 0.0)},
        {"text": "ناقص", "timestamp": (0.0, 0.5)},
    ],
)
def test_invalid_offsets_never_invent_alignment(offset):
    segments, warnings = timestamp_segments({"text": "سلام", "offsets": [offset]}, 1.0)
    assert segments == ()
    assert "without alignment" in warnings[0]


def test_missing_offsets_and_silence():
    assert timestamp_segments({"text": "سلام", "offsets": []}, 1.0)[1]
    assert timestamp_segments({"text": "", "offsets": []}, 1.0) == ((), ())


def test_unsupported_features_and_unloaded_model(wav_factory):
    backend = WhisperBackend()
    with pytest.raises(CapabilityError, match="device"):
        backend.transcribe(decode(wav_factory()), InferenceConfig(device="cuda"))
    with pytest.raises(BackendError, match="not loaded"):
        backend.transcribe(decode(wav_factory()), InferenceConfig())
    backend._model = object()
    backend._processor = object()
    with pytest.raises(CapabilityError, match="no truncation"):
        backend.transcribe(decode(wav_factory(frames=16000 * 31)), InferenceConfig())


def test_load_is_local_only(bundle, monkeypatch):
    import sys

    calls = []
    # Synthetic library spies use an explicitly injected test trust reference, not publisher data.
    manifest = json.loads((bundle / MANIFEST).read_text(encoding="utf-8"))
    monkeypatch.setattr("persianasr.backends.whisper_assets.trusted_reference", lambda: manifest)

    class Model:
        @classmethod
        def from_pretrained(cls, path, **kwargs):
            calls.append(("model", path, kwargs))
            return cls()

        def to(self, device):
            assert device == "cpu"
            return self

        def eval(self):
            return self

    class Processor:
        feature_extractor = SimpleNamespace(sampling_rate=16000)

        @classmethod
        def from_pretrained(cls, path, **kwargs):
            calls.append(("processor", path, kwargs))
            return cls()

    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(float32="float32"))
    monkeypatch.setitem(
        sys.modules,
        "transformers",
        SimpleNamespace(
            WhisperForConditionalGeneration=Model,
            WhisperProcessor=Processor,
        ),
    )
    backend = WhisperBackend(WhisperConfig(model_directory=bundle))
    backend.load()
    backend.load()
    assert len(calls) == 2
    assert all(call[1] == str(bundle.resolve()) and call[2]["local_files_only"] for call in calls)
    assert all(call[2]["trust_remote_code"] is False for call in calls)
    assert calls[1][2]["use_safetensors"] is True
    backend.unload()
    assert backend._model is backend._processor is None


def test_unaligned_text_exports_without_fake_srt(wav_factory, tmp_path, monkeypatch, capsys):
    class Unaligned(MockBackend):
        def transcribe(self, audio, config):
            return BackendOutput(raw_text="سلام", warnings=("missing model timestamps",))

    def registry(*args):
        result = ModelRegistry()
        result.register("mock", Unaligned)
        return result

    monkeypatch.setattr("persianasr.cli.default_registry", registry)
    assert (
        main(
            [
                "transcribe",
                "--backend",
                "mock",
                "--input",
                str(wav_factory()),
                "--output",
                str(tmp_path / "out"),
            ]
        )
        == 0
    )
    payload = json.loads(capsys.readouterr().out)
    assert len(payload["exports"]) == 2
    assert payload["warnings"][0] == "missing model timestamps"
    assert all(Path(path).suffix in (".json", ".txt") for path in payload["exports"])


def test_real_backend_metadata_reaches_result(wav_factory):
    class Timed(MockBackend):
        def transcribe(self, audio, config):
            return BackendOutput(
                raw_text="", inference_seconds=0.0, precision="float32", warnings=("test warning",)
            )

    registry = ModelRegistry()
    registry.register("mock", Timed)
    result = TranscriptionPipeline(registry).transcribe(wav_factory(), "mock")
    assert result.processing.precision == "float32"
    assert result.processing.inference_seconds == 0.0
    assert "test warning" in result.warnings


@pytest.mark.parametrize("timestamps", ["none", "segment"])
def test_generation_settings_and_raw_text(wav_factory, monkeypatch, timestamps):
    """Fake runtime exercises orchestration; this is not a real-model test."""
    import sys
    from contextlib import nullcontext

    calls = {}

    class Processor:
        def __init__(self):
            self.tokenizer = self

        def __call__(self, waveform, **kwargs):
            calls["features"] = kwargs
            return SimpleNamespace(input_features="features", attention_mask="mask")

        def decode(self, tokens, **kwargs):
            calls["decode"] = kwargs
            if kwargs.get("output_offsets"):
                return {
                    "text": "كي  ",
                    "offsets": [
                        {"text": "كي  ", "timestamp": (0.0, 0.1)},
                    ],
                }
            return "كي  "

    class Model:
        def generate(self, **kwargs):
            calls["generate"] = kwargs
            return [[1, 2]]

    monkeypatch.setitem(
        sys.modules,
        "torch",
        SimpleNamespace(
            inference_mode=nullcontext,
            __version__="unit-test-runtime",
        ),
    )
    monkeypatch.setattr("persianasr.backends.whisper.to_mono_float32", lambda audio: "waveform")
    monkeypatch.setattr(
        "persianasr.backends.whisper.importlib.metadata.version", lambda name: "test"
    )
    backend = WhisperBackend()
    backend._model = Model()
    backend._processor = Processor()
    output = backend.transcribe(
        decode(wav_factory()),
        InferenceConfig(
            timestamps=timestamps,
            beam_size=3,
        ),
    )
    assert output.raw_text == "كي  "
    assert output.execution.beam_size == 3
    assert output.precision == "float32"
    assert output.inference_seconds >= 0
    assert calls["generate"]["language"] == "fa"
    assert calls["generate"]["task"] == "transcribe"
    assert calls["generate"]["num_beams"] == 3
    assert calls["generate"]["do_sample"] is False
    assert calls["generate"]["return_timestamps"] is (timestamps == "segment")
    assert calls["decode"]["clean_up_tokenization_spaces"] is False
    assert bool(output.segments) is (timestamps == "segment")


def test_prepare_command_without_approval_is_nonzero(capsys):
    assert main(["models", "prepare"]) == 2
    assert "approve-download" in capsys.readouterr().err
