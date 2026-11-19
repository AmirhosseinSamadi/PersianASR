"""Local audio metadata and descriptive signal statistics; no speech/quality classifier."""

import hashlib
import importlib.metadata
from math import log10, sqrt
from pathlib import Path
from typing import Literal

from pydantic import Field

from persianasr.audio import DecodedAudio, decode
from persianasr.audio.media import validate_local_input
from persianasr.config import AudioLimits
from persianasr.errors import AudioError
from persianasr.schemas import AudioInfo, Contract


class ChannelStatistics(Contract):
    channel_index: int = Field(ge=0)
    sample_count: int = Field(gt=0)
    peak: float = Field(ge=0, le=1)
    rms: float = Field(ge=0, le=1)
    rms_dbfs: float | None
    dc_offset: float = Field(ge=-1, le=1)
    full_scale_samples: int = Field(ge=0)


class AudioInspection(Contract):
    schema_version: Literal["1.0"] = "1.0"
    file_name: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    audio: AudioInfo
    digital_silence: bool
    channels: tuple[ChannelStatistics, ...]
    warnings: tuple[str, ...]
    numpy_version: str


def file_sha256(path: Path, max_bytes: int) -> str:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            size += len(block)
            if size > max_bytes:
                raise AudioError("Source exceeds file-size limit while hashing")
            digest.update(block)
    return digest.hexdigest()


def pcm_integers(pcm: bytes, width: int):
    """Decode centered PCM integers without downmixing or float32 rounding."""
    import numpy as np

    if width == 1:
        return np.frombuffer(pcm, dtype=np.uint8).astype(np.int16) - 128
    if width == 3:
        octets = np.frombuffer(pcm, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        values = octets[:, 0] | (octets[:, 1] << 8) | (octets[:, 2] << 16)
        return (values ^ 0x800000) - 0x800000
    return np.frombuffer(pcm, dtype=f"<i{width}")


def inspect_decoded(path: Path, audio: DecodedAudio, checksum: str) -> AudioInspection:
    try:
        import numpy as np
    except ImportError as exc:
        raise AudioError("Signal inspection requires the optional [audio] dependencies") from exc
    channels, width = audio.metadata.channels, audio.metadata.sample_width_bytes
    scale = float(1 << (width * 8 - 1))
    sums, squares, peaks = np.zeros(channels), np.zeros(channels), np.zeros(channels)
    endpoints = np.zeros(channels, dtype=np.int64)
    block_bytes = 65536 * channels * width
    for offset in range(0, len(audio.pcm), block_bytes):
        integers = pcm_integers(audio.pcm[offset : offset + block_bytes], width).reshape(
            -1, channels
        )
        values = integers.astype(np.float64) / scale
        sums += values.sum(axis=0)
        squares += np.square(values).sum(axis=0)
        peaks = np.maximum(peaks, np.abs(values).max(axis=0))
        endpoints += ((integers == -int(scale)) | (integers == int(scale) - 1)).sum(axis=0)
    statistics = []
    for channel in range(channels):
        rms = sqrt(float(squares[channel]) / audio.metadata.frames)
        statistics.append(
            ChannelStatistics(
                channel_index=channel,
                sample_count=audio.metadata.frames,
                peak=float(peaks[channel]),
                rms=rms,
                rms_dbfs=20 * log10(rms) if rms else None,
                dc_offset=float(sums[channel]) / audio.metadata.frames,
                full_scale_samples=int(endpoints[channel]),
            )
        )
    silent = not any(channel.peak for channel in statistics)
    warnings = []
    if silent:
        warnings.append("Exact digital silence; this is not speech activity detection")
    elif all(channel.rms_dbfs is not None and channel.rms_dbfs < -45 for channel in statistics):
        warnings.append("Low-level signal under the fixed engineering threshold (-45 dBFS)")
    if any(channel.full_scale_samples for channel in statistics):
        warnings.append("Full-scale sample endpoints present; clipping is possible, not proven")
    return AudioInspection(
        file_name=path.name,
        sha256=checksum,
        audio=audio.metadata,
        digital_silence=silent,
        channels=tuple(statistics),
        warnings=tuple(warnings),
        numpy_version=importlib.metadata.version("numpy"),
    )


def inspect_audio(path: Path, limits: AudioLimits | None = None) -> AudioInspection:
    limits = limits or AudioLimits()
    path = validate_local_input(path, limits)
    before = path.stat()
    audio = decode(path, limits)
    checksum = file_sha256(path, limits.max_bytes)
    result = inspect_decoded(path, audio, checksum)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise AudioError("Source changed during inspection; retry with a stable file")
    return result
