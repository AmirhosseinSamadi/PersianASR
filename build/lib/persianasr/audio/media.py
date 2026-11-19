"""Optional FFmpeg tools: local files, fixed arguments, bounded decoding, no installation."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Literal

from pydantic import Field

from persianasr.config import AudioLimits
from persianasr.errors import AudioError
from persianasr.schemas import Contract

FORMATS = {".wav": "wav", ".mp3": "mp3", ".flac": "flac", ".ogg": "ogg"}


class SourceAudioInfo(Contract):
    file_name: str
    size_bytes: int = Field(gt=0)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    container: str = Field(min_length=1)
    codec: str = Field(min_length=1)
    duration_seconds: float = Field(gt=0)
    duration_source: Literal["pcm-frames", "ffprobe-metadata"]
    sample_rate: int = Field(gt=0)
    channels: int = Field(gt=0)
    sample_width_bytes: int | None = Field(default=None, gt=0)
    stream_index: int = Field(default=0, ge=0)


def tool_path(name: str, explicit: Path | None = None) -> Path:
    selected = str(explicit) if explicit is not None else shutil.which(name)
    if not selected or not Path(selected).is_file():
        raise AudioError(
            f"{name} is unavailable; install trusted tools or use the native WAV engine"
        )
    result = Path(selected).resolve()
    if result.suffix.lower() in (".bat", ".cmd", ".ps1"):
        raise AudioError("Media tools must be executables, not shell scripts")
    return result


def run_tool(arguments: list[str], timeout: float) -> bytes:
    try:
        completed = subprocess.run(
            arguments,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            shell=False,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise AudioError(
            "Media tool exceeded its time limit; conversion was not published"
        ) from exc
    except OSError as exc:
        raise AudioError("Unable to start the selected media executable") from exc
    if completed.returncode:
        raise AudioError(
            "Media tool rejected the input or failed; no converted result was published"
        )
    return completed.stdout


def version(path: Path) -> str:
    data = run_tool([str(path), "-version"], 10.0)
    if len(data) > 65536 or not data.strip():
        raise AudioError("Unexpected media-tool version response")
    return data.decode("utf-8", errors="replace").splitlines()[0]


def tools_status() -> dict:
    # Read-only discovery; does not launch, install or download tools.
    return {
        name: {"path": shutil.which(name), "on_path": shutil.which(name) is not None}
        for name in ("ffmpeg", "ffprobe")
    }


def validate_local_input(path: Path, limits: AudioLimits) -> Path:
    if path.drive.startswith("\\\\"):
        raise AudioError("Network/device paths are refused; select a local file")
    if path.suffix.lower() not in FORMATS:
        raise AudioError(
            "Supported media inputs are WAV, MP3, FLAC and OGG; playlists/URLs are refused"
        )
    resolved = path.resolve()
    if resolved.drive.startswith("\\\\") or not resolved.is_file():
        raise AudioError("Input must be an existing local regular file; network paths are refused")
    size = resolved.stat().st_size
    if not 0 < size <= limits.max_bytes:
        raise AudioError("Input is empty or exceeds the configured file-size limit")
    return resolved


def probe(
    path: Path, executable: Path, limits: AudioLimits, checksum: str, timeout: float
) -> SourceAudioInfo:
    path = validate_local_input(path, limits)
    data = run_tool(
        [
            str(executable),
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-f",
            FORMATS[path.suffix.lower()],
            "-select_streams",
            "a:0",
            "-show_entries",
            "format=duration,format_name:stream=index,codec_name,sample_rate,channels,duration",
            "-of",
            "json",
            str(path),
        ],
        timeout,
    )
    if len(data) > 65536:
        raise AudioError("Media probe response exceeds its metadata limit")
    try:
        parsed = json.loads(data)
        stream = parsed["streams"][0]
        raw_duration = stream.get("duration")
        if raw_duration in (None, "N/A"):
            raw_duration = parsed["format"].get("duration")
        info = SourceAudioInfo(
            file_name=path.name,
            size_bytes=path.stat().st_size,
            sha256=checksum,
            container=parsed["format"]["format_name"],
            codec=stream["codec_name"],
            duration_seconds=float(raw_duration),
            duration_source="ffprobe-metadata",
            sample_rate=int(stream["sample_rate"]),
            channels=int(stream["channels"]),
            stream_index=int(stream["index"]),
        )
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise AudioError("Probe did not provide valid finite audio metadata") from exc
    if info.duration_seconds > limits.max_duration_seconds:
        raise AudioError("Media exceeds the configured duration limit")
    if info.channels > limits.max_channels or info.sample_rate > limits.max_sample_rate:
        raise AudioError("Media exceeds source channel/sample-rate limits")
    return info


def decode_pcm(
    path: Path, executable: Path, target_rate: int, byte_budget: int, timeout: float
) -> bytes:
    # The FFmpeg output guard is larger than the acceptance budget: hitting it can only fail,
    # never silently truncate a successful result. Raw PCM packets may overshoot the guard slightly.
    pcm = run_tool(
        [
            str(executable),
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-xerror",
            "-protocol_whitelist",
            "file,pipe",
            "-f",
            FORMATS[path.suffix.lower()],
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-vn",
            "-sn",
            "-dn",
            "-map_metadata",
            "-1",
            "-ac",
            "1",
            "-ar",
            str(target_rate),
            "-c:a",
            "pcm_s16le",
            "-fs",
            str(byte_budget + 8192),
            "-f",
            "s16le",
            "pipe:1",
        ],
        timeout,
    )
    if not pcm or len(pcm) % 2:
        raise AudioError("Media decoder returned empty or incomplete PCM samples")
    if len(pcm) > byte_budget:
        raise AudioError("Decoded media exceeds output limits; no truncated result was accepted")
    return pcm
