import pytest

from persianasr.audio import decode
from persianasr.config import AudioLimits
from persianasr.errors import AudioError


@pytest.mark.parametrize("width", [1, 2, 3, 4])
def test_decode_pcm(wav_factory, width):
    audio = decode(wav_factory(width=width, channels=2))
    assert audio.metadata.duration_seconds == 0.1
    assert audio.metadata.channels == 2
    assert len(audio.pcm) == 1600 * 2 * width


@pytest.mark.parametrize("content", [b"", b"this is not audio", b"RIFF\x00\x00\x00\x00WAVE"])
def test_invalid_content(tmp_path, content):
    path = tmp_path / "invalid.wav"
    path.write_bytes(content)
    with pytest.raises(AudioError):
        decode(path)


def test_truncated(wav_factory):
    path = wav_factory()
    path.write_bytes(path.read_bytes()[:-10])
    with pytest.raises(AudioError):
        decode(path)


def test_unsupported_and_missing(tmp_path, wav_factory):
    with pytest.raises(AudioError, match="Only"):
        decode(wav_factory(name="audio.mp3"))
    with pytest.raises(AudioError, match="existing"):
        decode(tmp_path / "missing.wav")


@pytest.mark.parametrize(
    "limits",
    [
        AudioLimits(max_bytes=50),
        AudioLimits(max_duration_seconds=0.01),
        AudioLimits(max_channels=1),
        AudioLimits(max_sample_rate=8000),
    ],
)
def test_limits(wav_factory, limits):
    with pytest.raises(AudioError):
        decode(wav_factory(channels=2), limits)


def test_zero_frames_and_short_audio(wav_factory):
    with pytest.raises(AudioError):
        decode(wav_factory(frames=0))
    assert decode(wav_factory(frames=1)).metadata.frames == 1
