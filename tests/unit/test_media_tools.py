import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from persianasr.audio import decode
from persianasr.audio.media import decode_pcm, probe, run_tool, tool_path, validate_local_input
from persianasr.audio.preparation import prepare_audio
from persianasr.config import AudioLimits
from persianasr.errors import AudioError


def metadata(**changes):
    return {
        "format": {"format_name": "mp3", "duration": "0.1"},
        "streams": [
            {
                "index": 0,
                "codec_name": "mp3",
                "sample_rate": "16000",
                "channels": 1,
                **changes,
            }
        ],
    }


def test_tool_discovery_does_not_download_or_run(monkeypatch):
    monkeypatch.setattr("persianasr.audio.media.shutil.which", lambda name: None)
    with pytest.raises(AudioError, match="unavailable"):
        tool_path("ffmpeg")


def test_shell_launchers_are_refused(tmp_path):
    launcher = tmp_path / "ffmpeg.cmd"
    launcher.write_text("not executed", encoding="utf-8")
    with pytest.raises(AudioError, match="shell scripts"):
        tool_path("ffmpeg", launcher)


def test_process_arguments_are_not_shell_commands(monkeypatch):
    calls = []

    def execute(arguments, **kwargs):
        calls.append((arguments, kwargs))
        return SimpleNamespace(returncode=0, stdout=b"result")

    monkeypatch.setattr("persianasr.audio.media.subprocess.run", execute)
    assert run_tool(["tool.exe", "C:/input with space;name.wav"], 5.0) == b"result"
    assert calls[0][1]["shell"] is False
    assert calls[0][1]["stdin"] == subprocess.DEVNULL
    assert calls[0][1]["timeout"] == 5.0


@pytest.mark.parametrize("failure", ["timeout", "process", "missing"])
def test_process_failures_are_clear(monkeypatch, failure):
    def execute(*args, **kwargs):
        if failure == "timeout":
            raise subprocess.TimeoutExpired("ffmpeg", 1)
        if failure == "missing":
            raise OSError("not available")
        return SimpleNamespace(returncode=1, stdout=b"")

    monkeypatch.setattr("persianasr.audio.media.subprocess.run", execute)
    with pytest.raises(AudioError):
        run_tool(["ffmpeg"], 1.0)


@pytest.mark.parametrize("name", ["playlist.m3u", "input.mp4", "input.m4a", "input.txt"])
def test_unsupported_containers_are_rejected_before_probe(tmp_path, name):
    path = tmp_path / name
    path.write_bytes(b"not media")
    with pytest.raises(AudioError, match="Supported media"):
        validate_local_input(path, AudioLimits())


def test_probe_uses_first_audio_and_fixed_protocols(tmp_path, monkeypatch):
    path = tmp_path / "name with spaces;input.mp3"
    path.write_bytes(b"simulated container; not a real MP3")
    calls = []

    def execute(arguments, timeout):
        calls.append(arguments)
        return json.dumps(metadata(duration="N/A")).encode()

    monkeypatch.setattr("persianasr.audio.media.run_tool", execute)
    result = probe(path, Path("ffprobe.exe"), AudioLimits(), "a" * 64, 10)
    assert result.duration_seconds == 0.1
    assert result.duration_source == "ffprobe-metadata"
    assert result.sample_width_bytes is None
    assert calls[0][calls[0].index("-protocol_whitelist") + 1] == "file"
    assert calls[0][calls[0].index("-select_streams") + 1] == "a:0"
    assert calls[0][-1] == str(path.resolve())


@pytest.mark.parametrize(
    "change",
    [
        {"duration": "nan"},
        {"duration": "-1"},
        {"channels": 9},
        {"sample_rate": "0"},
        {"sample_rate": "384000"},
    ],
)
def test_invalid_probe_metadata(tmp_path, monkeypatch, change):
    path = tmp_path / "input.mp3"
    path.write_bytes(b"fixture")
    monkeypatch.setattr(
        "persianasr.audio.media.run_tool", lambda *args: json.dumps(metadata(**change)).encode()
    )
    with pytest.raises(AudioError):
        probe(path, Path("ffprobe.exe"), AudioLimits(), "a" * 64, 10)


@pytest.mark.parametrize("payload", [b"", b"odd", b"\0" * 12])
def test_decoder_never_accepts_oversize_or_incomplete_pcm(monkeypatch, payload):
    monkeypatch.setattr("persianasr.audio.media.run_tool", lambda *args: payload)
    with pytest.raises(AudioError):
        decode_pcm(Path("input.flac"), Path("ffmpeg.exe"), 16000, 10, 10)


def test_ffmpeg_pipeline_contract_with_simulated_responses(tmp_path, monkeypatch):
    """Only a subprocess contract test. Actual codec execution has its own opt-in tests."""
    source = tmp_path / "input.mp3"
    source.write_bytes(b"simulated MP3 container")
    decoder, prober = tmp_path / "ffmpeg.exe", tmp_path / "ffprobe.exe"
    decoder.write_bytes(b"not executed")
    prober.write_bytes(b"not executed")
    calls = []

    def execute(arguments, timeout):
        calls.append(arguments)
        if "-version" in arguments:
            return b"simulated-tool-version\n"
        if arguments[0] == str(prober):
            return json.dumps(metadata()).encode()
        return b"\0\0" * 1600

    monkeypatch.setattr("persianasr.audio.media.run_tool", execute)
    result = prepare_audio(
        source, tmp_path / "output", engine="ffmpeg", ffmpeg=decoder, ffprobe=prober
    )
    assert result.engine == "ffmpeg"
    assert result.output.frames == 1600
    assert result.pre_quantization_full_scale_excess_samples is None
    assert result.runtime_versions == ("simulated-tool-version", "simulated-tool-version")
    assert decode(tmp_path / "output" / "prepared.wav").metadata.sample_rate == 16000
    conversion = next(call for call in calls if "-fs" in call)
    assert conversion[conversion.index("-map") + 1] == "0:a:0"
    assert conversion[-1] == "pipe:1"
