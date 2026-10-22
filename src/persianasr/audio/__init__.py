"""Bounded PCM WAV validation and decoding using Python's verified wave decoder."""

import hashlib
import wave
from dataclasses import dataclass
from pathlib import Path

from persianasr.config import AudioLimits
from persianasr.errors import AudioError
from persianasr.schemas import AudioInfo


@dataclass(frozen=True)
class DecodedAudio:
    metadata: AudioInfo
    pcm: bytes


def pcm_sha256(audio: DecodedAudio) -> str:
    """Fingerprint exact PCM plus its interpretation; not an acoustic near-duplicate detector."""
    info = audio.metadata
    digest = hashlib.sha256(
        f"persianasr-pcm-v1\0{info.sample_rate}\0{info.channels}\0{info.sample_width_bytes}\0".encode()
    )
    digest.update(audio.pcm)
    return digest.hexdigest()


def decode(path: Path, limits: AudioLimits | None = None) -> DecodedAudio:
    """Decode all frames in bounded blocks and reject truncated or inconsistent PCM.

    Only uncompressed PCM WAV is accepted in M1. No resampling/denoising occurs.
    """
    limits = limits or AudioLimits()
    try:
        if path.suffix.lower() != ".wav":
            raise AudioError(
                "Only uncompressed PCM .wav is supported by the core; use audio prepare"
            )
        if not path.is_file():
            raise AudioError("Input must be an existing regular WAV file")
        size = path.stat().st_size
        if size == 0 or size > limits.max_bytes:
            raise AudioError("Audio is empty or exceeds the configured file-size limit")
        with wave.open(str(path), "rb") as source:
            channels, width, rate, frames, compression, _ = source.getparams()
            if compression != "NONE" or width not in (1, 2, 3, 4):
                raise AudioError("Unsupported WAV encoding or PCM sample width")
            if not 1 <= channels <= limits.max_channels:
                raise AudioError("Channel count exceeds the configured limit")
            if not 1 <= rate <= limits.max_sample_rate or frames <= 0:
                raise AudioError("Invalid sample rate or empty audio frames")
            duration = frames / rate
            if duration > limits.max_duration_seconds:
                raise AudioError("Audio exceeds the configured duration limit")
            expected = frames * channels * width
            if expected > limits.max_bytes or expected > size:
                raise AudioError("Declared PCM length exceeds limits or available file content")
            chunks = []
            remaining = frames
            while remaining:
                count = min(65536, remaining)
                block = source.readframes(count)
                if len(block) != count * channels * width:
                    raise AudioError("Truncated or corrupt PCM WAV data")
                chunks.append(block)
                remaining -= count
            metadata = AudioInfo(
                duration_seconds=duration,
                sample_rate=rate,
                channels=channels,
                sample_width_bytes=width,
                frames=frames,
                size_bytes=size,
            )
            return DecodedAudio(metadata, b"".join(chunks))
    except AudioError:
        raise
    except (OSError, ValueError, EOFError, wave.Error) as exc:
        raise AudioError("Unable to decode PCM WAV input") from exc
