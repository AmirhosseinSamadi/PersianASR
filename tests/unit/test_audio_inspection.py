from dataclasses import replace

import pytest

from persianasr.audio import decode
from persianasr.audio.inspection import inspect_audio, inspect_decoded
from persianasr.errors import AudioError


@pytest.mark.parametrize("width", [1, 2, 3, 4])
def test_digital_silence(wav_factory, width):
    pytest.importorskip("numpy")
    result = inspect_audio(wav_factory(width=width, silent=True, channels=2))
    assert result.digital_silence
    assert all(channel.rms == channel.peak == 0 for channel in result.channels)
    assert all(channel.rms_dbfs is None for channel in result.channels)


@pytest.mark.parametrize("width", [1, 2, 3, 4])
def test_full_scale_exact_endpoints(wav_factory, width):
    pytest.importorskip("numpy")
    path = wav_factory(width=width, frames=2)
    audio = decode(path)
    scale = 1 << (width * 8 - 1)
    if width == 1:
        pcm = bytes([0, 255])
    else:
        pcm = (-scale).to_bytes(width, "little", signed=True)
        pcm += (scale - 1).to_bytes(width, "little", signed=True)
    result = inspect_decoded(path, replace(audio, pcm=pcm), "0" * 64)
    channel = result.channels[0]
    assert channel.peak == 1.0
    assert channel.full_scale_samples == 2
    assert not result.digital_silence
    assert any("not proven" in warning for warning in result.warnings)


def test_opposite_channels_do_not_disappear_from_inspection(wav_factory):
    pytest.importorskip("numpy")
    path = wav_factory(channels=2, frames=2)
    audio = decode(path)
    pcm = (16384).to_bytes(2, "little", signed=True)
    pcm += (-16384).to_bytes(2, "little", signed=True)
    result = inspect_decoded(path, replace(audio, pcm=pcm * 2), "0" * 64)
    assert [channel.rms for channel in result.channels] == [0.5, 0.5]
    assert [channel.dc_offset for channel in result.channels] == [0.5, -0.5]
    assert not result.digital_silence


def test_inspection_matches_known_half_scale_signal(wav_factory):
    pytest.importorskip("numpy")
    path = wav_factory(frames=2)
    audio = decode(path)
    pcm = (16384).to_bytes(2, "little", signed=True) * 2
    result = inspect_decoded(path, replace(audio, pcm=pcm), "0" * 64)
    assert result.channels[0].rms_dbfs == pytest.approx(-6.020599913)
    assert result.channels[0].full_scale_samples == 0


def test_source_change_during_inspection_is_rejected(wav_factory, monkeypatch):
    pytest.importorskip("numpy")
    from persianasr.audio import inspection

    path = wav_factory()
    original = inspection.file_sha256

    def mutate(source, limit):
        checksum = original(source, limit)
        source.write_bytes(source.read_bytes() + b"changed")
        return checksum

    monkeypatch.setattr(inspection, "file_sha256", mutate)
    with pytest.raises(AudioError, match="changed during"):
        inspect_audio(path)
