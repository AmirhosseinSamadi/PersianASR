import wave
from threading import Event
from types import SimpleNamespace
from uuid import uuid4

import pytest

from persianasr import meeting_resources as resources
from persianasr import studio_speakers as service
from persianasr.audio import DecodedAudio, decode
from persianasr.audio.waveform import to_mono_float32


@pytest.mark.parametrize("rate", [12000, 16000, 22050, 44100])
def test_normalization_matches_whole_signal_across_block_boundaries(
    rate, wav_factory, tmp_path, monkeypatch
):
    np = pytest.importorskip("numpy")
    if rate != 16000:
        pytest.importorskip("scipy")
    monkeypatch.setattr(service, "available_ram", lambda: 4 * 1024**3)
    audio = decode(wav_factory(rate=rate, channels=2, frames=rate * 21 + 19))
    signal = np.random.default_rng(42).integers(
        -32000, 32000, size=len(audio.pcm) // 2, dtype="<i2"
    )
    audio = DecodedAudio(audio.metadata, signal.tobytes())
    expected = (to_mono_float32(audio).clip(-1, 32767 / 32768) * 32768).astype("<i2")
    out = tmp_path / "out.wav"
    service.normalize_blocks(audio, out, Event())
    with wave.open(str(out)) as reader:
        assert reader.getframerate() == 16000 and reader.getnchannels() == 1
        assert reader.readframes(reader.getnframes()) == expected.tobytes()


def test_duration_budget_and_explicit_limit():
    assert resources.MIN_AVAILABLE_RAM < service.speaker_budget(120) < service.speaker_budget(121)
    assert service.speaker_budget(300) < service.speaker_budget(3600)
    with pytest.raises(ValueError):
        service.speaker_budget(3600.01)


@pytest.mark.parametrize("free", [None, 0, resources.MIN_AVAILABLE_RAM, 3100 * 1024**2])
def test_small_cpu_refuses_unavailable_or_low_headroom(monkeypatch, free):
    monkeypatch.setattr(resources, "available_ram", lambda: free)
    with pytest.raises(ValueError, match="Insufficient RAM"):
        resources.require_small_cpu_memory(120 * 32000)


def test_admission_accounts_for_audio_size(monkeypatch):
    monkeypatch.setattr(resources, "available_ram", lambda: 3300 * 1024**2)
    resources.require_small_cpu_memory(120 * 32000)
    with pytest.raises(ValueError):
        resources.require_small_cpu_memory(90 * 1024**2)


def test_interrupted_conversion_stops_at_boundary(wav_factory, tmp_path, monkeypatch):
    pytest.importorskip("numpy")
    stop = Event()
    audio = decode(wav_factory(frames=16000 * 21))
    original = service.to_mono_float32

    def interrupt(block):
        stop.set()
        return original(block)

    monkeypatch.setattr(service, "available_ram", lambda: 4 * 1024**3)
    monkeypatch.setattr(service, "to_mono_float32", interrupt)
    with pytest.raises(RuntimeError, match="cancelled"):
        service.normalize_blocks(audio, tmp_path / "partial.wav", stop)
    service.normalize_blocks(audio, tmp_path / "repeat.wav", Event())
    with wave.open(str(tmp_path / "repeat.wav")) as reader:
        assert reader.getnframes() == 21 * 16000


def test_global_labels_across_distant_intervals_and_overlap():
    source = SimpleNamespace(sample_rate=12000, frame_count=12000 * 3600)
    data = [
        dict(speaker=8, start=0, end=2),
        dict(speaker=9, start=1, end=3),
        dict(speaker=8, start=3599, end=3600),
    ]
    tracks, turns = service.tracks_and_turns(data, uuid4(), source)
    assert len(tracks) == 2
    assert turns[0].speaker_id == turns[-1].speaker_id
    assert turns[-1].end_frame == source.frame_count
    assert service.metrics(turns, 0, source.frame_count)[2] == 12000
    with pytest.raises(ValueError):
        service.tracks_and_turns([dict(speaker=0, start=3599, end=3601)], uuid4(), source)
