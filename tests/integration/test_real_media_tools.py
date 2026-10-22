"""These tests run actual local tools; they never install them or download any media."""

import shutil
import subprocess
from pathlib import Path

import pytest

from persianasr.audio import decode
from persianasr.audio.preparation import prepare_audio
from persianasr.errors import AudioError

pytestmark = pytest.mark.media_tools


@pytest.fixture
def tools():
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        pytest.skip(
            "FFmpeg/ffprobe not installed on PATH; actual compressed-codec integration unverified"
        )
    return Path(ffmpeg), Path(ffprobe)


def test_actual_flac_roundtrip(tools, wav_factory, tmp_path):
    ffmpeg, ffprobe = tools
    original = wav_factory()
    compressed = tmp_path / "fixture.flac"
    subprocess.run(
        [
            str(ffmpeg),
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(original),
            "-c:a",
            "flac",
            str(compressed),
        ],
        check=True,
        timeout=20,
    )
    result = prepare_audio(
        compressed, tmp_path / "prepared", engine="ffmpeg", ffmpeg=ffmpeg, ffprobe=ffprobe
    )
    assert result.source.codec == "flac"
    assert decode(original).pcm == decode(tmp_path / "prepared" / "prepared.wav").pcm


def test_actual_corrupt_compressed_file_fails(tools, tmp_path):
    ffmpeg, ffprobe = tools
    source = tmp_path / "corrupt.mp3"
    source.write_bytes(b"this is not audio")
    with pytest.raises(AudioError):
        prepare_audio(
            source, tmp_path / "prepared", engine="ffmpeg", ffmpeg=ffmpeg, ffprobe=ffprobe
        )
    assert not (tmp_path / "prepared").exists()
