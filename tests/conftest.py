import struct
import wave
from pathlib import Path

import pytest


@pytest.fixture
def wav_factory(tmp_path):
    def create(name="sample.wav", *, channels=1, width=2, rate=16000, frames=1600, silent=False):
        path = tmp_path / name
        value = 128 if width == 1 else 0
        if not silent:
            value += 1
        sample = bytes([value]) if width == 1 else struct.pack("<i", value)[:width]
        with wave.open(str(path), "wb") as stream:
            stream.setparams((channels, width, rate, frames, "NONE", "not compressed"))
            stream.writeframes(sample * frames * channels)
        return Path(path)

    return create
