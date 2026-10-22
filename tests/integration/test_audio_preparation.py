import hashlib
import json
import struct
import wave

import pytest

from persianasr.audio import decode
from persianasr.audio.inspection import inspect_audio
from persianasr.audio.preparation import PreparationConfig, prepare_audio
from persianasr.cli import main
from persianasr.config import AudioLimits
from persianasr.errors import AudioError


@pytest.fixture(autouse=True)
def optional_audio_runtime():
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")


@pytest.mark.parametrize("width", [1, 2, 3, 4])
def test_native_converts_pcm_and_preserves_source(wav_factory, tmp_path, width):
    source = wav_factory(width=width, channels=2, rate=8000, frames=800)
    original = source.read_bytes()
    output = tmp_path / "prepared"
    result = prepare_audio(source, output)
    target = decode(output / "prepared.wav")
    assert target.metadata.sample_rate == 16000
    assert target.metadata.channels == 1
    assert target.metadata.sample_width_bytes == 2
    assert target.metadata.frames == 1600
    assert source.read_bytes() == original
    assert result.source.channels == 2
    assert result.source.sample_rate == 8000
    assert result.source.sample_width_bytes == width
    assert result.source.sha256 == hashlib.sha256(original).hexdigest()
    assert (
        result.output_sha256 == hashlib.sha256((output / "prepared.wav").read_bytes()).hexdigest()
    )
    stored = json.loads((output / "preparation.json").read_text(encoding="utf-8"))
    assert stored["engine"] == "native"
    assert stored["resampler"] == "scipy.signal.resample_poly"


def test_pcm16_same_rate_preserves_samples(wav_factory, tmp_path):
    source = wav_factory()
    output = tmp_path / "prepared"
    result = prepare_audio(source, output)
    assert decode(source).pcm == decode(output / "prepared.wav").pcm
    assert result.resampler == result.downmix_method == "none"


def test_silence_stays_silent(wav_factory, tmp_path):
    source = wav_factory(silent=True, width=1, rate=8000)
    prepare_audio(source, tmp_path / "prepared")
    assert inspect_audio(tmp_path / "prepared" / "prepared.wav").digital_silence


def test_channel_cancellation_is_reported(wav_factory, tmp_path):
    source = wav_factory(channels=2, frames=10)
    with wave.open(str(source), "wb") as stream:
        stream.setparams((2, 2, 16000, 10, "NONE", "not compressed"))
        stream.writeframes(struct.pack("<hh", 16000, -16000) * 10)
    result = prepare_audio(source, tmp_path / "prepared")
    assert any("cancellation" in warning for warning in result.warnings)
    assert inspect_audio(tmp_path / "prepared" / "prepared.wav").digital_silence


@pytest.mark.parametrize(
    "configuration",
    [
        PreparationConfig(max_output_bytes=50),
        PreparationConfig(input_limits=AudioLimits(max_duration_seconds=0.01)),
    ],
)
def test_limits_reject_before_creating_output(wav_factory, tmp_path, configuration):
    output = tmp_path / "prepared"
    with pytest.raises(AudioError):
        prepare_audio(wav_factory(), output, config=configuration)
    assert not output.exists()


def test_no_overwrite_or_automatic_engine_fallback(wav_factory, tmp_path):
    source = wav_factory()
    output = tmp_path / "already-exists"
    output.mkdir()
    with pytest.raises(AudioError, match="already exists"):
        prepare_audio(source, output)
    compressed = tmp_path / "recording.mp3"
    compressed.write_bytes(b"not an MP3")
    with pytest.raises(AudioError, match="Native"):
        prepare_audio(compressed, tmp_path / "other")


def test_audio_cli_inspect_prepare_and_missing_input(wav_factory, tmp_path, capsys):
    path = wav_factory()
    assert main(["audio", "inspect", "--input", str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["audio"]["frames"] == 1600
    assert main(["audio", "prepare", "--input", str(path), "--output", str(tmp_path / "out")]) == 0
    assert json.loads(capsys.readouterr().out)["engine"] == "native"
    assert main(["audio", "inspect", "--input", str(tmp_path / "missing.wav")]) == 2
    assert "error:" in capsys.readouterr().err


def test_source_change_during_conversion_is_rejected(wav_factory, tmp_path, monkeypatch):
    from persianasr.audio import preparation

    source = wav_factory()
    original = preparation.to_mono_float32

    def mutate(audio, rate):
        waveform = original(audio, rate)
        source.write_bytes(source.read_bytes() + b"changed")
        return waveform

    monkeypatch.setattr(preparation, "to_mono_float32", mutate)
    with pytest.raises(AudioError, match="changed during"):
        prepare_audio(source, tmp_path / "unpublished")
    assert not (tmp_path / "unpublished").exists()
