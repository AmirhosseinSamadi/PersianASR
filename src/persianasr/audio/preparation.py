"""Explicit source-preserving audio preparation, independent of ASR inference."""

import math
import wave
from pathlib import Path
from typing import Literal

from pydantic import Field

from persianasr.audio import decode
from persianasr.audio.inspection import file_sha256
from persianasr.audio.media import (
    SourceAudioInfo,
    decode_pcm,
    probe,
    tool_path,
    validate_local_input,
    version,
)
from persianasr.audio.waveform import to_mono_float32
from persianasr.config import AudioLimits
from persianasr.errors import AudioError
from persianasr.schemas import AudioInfo, Contract


class PreparationConfig(Contract):
    input_limits: AudioLimits = AudioLimits()
    target_sample_rate: Literal[8000, 16000, 22050, 24000, 44100, 48000] = 16000
    max_output_bytes: int = Field(default=100 * 1024 * 1024, gt=44)
    probe_timeout_seconds: float = Field(default=10.0, gt=0, le=60)
    conversion_timeout_seconds: float = Field(default=120.0, gt=0, le=3600)


class PreparationResult(Contract):
    schema_version: Literal["1.0"] = "1.0"
    source: SourceAudioInfo
    output: AudioInfo
    output_sha256: str
    engine: Literal["native", "ffmpeg"]
    target_sample_rate: int
    downmix_method: str
    resampler: str
    quantization: str
    pre_quantization_full_scale_excess_samples: int | None
    runtime_versions: tuple[str, ...]
    warnings: tuple[str, ...]


def _native(path: Path, config: PreparationConfig, checksum: str):
    try:
        import numpy as np
    except ImportError as exc:
        raise AudioError("Native preparation requires the optional [audio] dependencies") from exc
    try:
        import scipy
    except ImportError as exc:
        raise AudioError("Native preparation requires the optional [audio] dependencies") from exc
    audio = decode(path, config.input_limits)
    info = audio.metadata
    output_frames = (
        info.frames * config.target_sample_rate + info.sample_rate - 1
    ) // info.sample_rate
    if output_frames * 2 + 44 > config.max_output_bytes:
        raise AudioError("Converted WAV would exceed the configured output-size limit")
    waveform = to_mono_float32(audio, config.target_sample_rate)
    # Normalizing RMS, denoising, dithering and semantic processing are deliberately absent.
    excess = int(((waveform > 32767 / 32768) | (waveform < -1)).sum())
    pcm = np.rint(np.clip(waveform, -1.0, 32767 / 32768) * 32768).astype("<i2").tobytes()
    source = SourceAudioInfo(
        file_name=path.name,
        size_bytes=info.size_bytes,
        sha256=checksum,
        container="wav",
        codec="pcm_u8" if info.sample_width_bytes == 1 else f"pcm_s{info.sample_width_bytes * 8}le",
        duration_seconds=info.duration_seconds,
        duration_source="pcm-frames",
        sample_rate=info.sample_rate,
        channels=info.channels,
        sample_width_bytes=info.sample_width_bytes,
    )
    warnings = []
    if source.channels > 1:
        warnings.append("Channels were averaged; opposite-polarity content can cancel")
    if not np.any(waveform) and any(
        byte != (128 if info.sample_width_bytes == 1 else 0) for byte in audio.pcm
    ):
        warnings.append("Downmix produced digital silence; channel cancellation may have occurred")
    if not any(pcm) and np.any(waveform):
        warnings.append("16-bit quantization produced digital silence from nonzero samples")
    if excess:
        warnings.append("Samples outside the target int16 range were saturated; see count")
    versions = (f"numpy=={np.__version__}", f"scipy=={scipy.__version__}")
    return source, pcm, excess, versions, warnings


def prepare_audio(
    path: Path,
    output: Path,
    *,
    engine: Literal["native", "ffmpeg"] = "native",
    config: PreparationConfig | None = None,
    ffmpeg: Path | None = None,
    ffprobe: Path | None = None,
) -> PreparationResult:
    config = config or PreparationConfig()
    if engine not in ("native", "ffmpeg"):
        raise AudioError("Unknown audio preparation engine")
    if output.exists() or output.is_symlink():
        raise AudioError("Preparation output directory already exists; choose a new directory")
    path = validate_local_input(path, config.input_limits)
    if engine == "native" and path.suffix.lower() != ".wav":
        raise AudioError(
            "Native preparation accepts PCM WAV only; select FFmpeg for compressed media"
        )
    before = path.stat()
    checksum = file_sha256(path, config.input_limits.max_bytes)
    rate = config.target_sample_rate
    if engine == "native":
        source, pcm, excess, versions, warnings = _native(path, config, checksum)
        method = "arithmetic-mean" if source.channels > 1 else "none"
        resampler = "scipy.signal.resample_poly" if source.sample_rate != rate else "none"
        quantization = "nearest-even int16 with saturation; no dither"
    else:
        decoder, prober = tool_path("ffmpeg", ffmpeg), tool_path("ffprobe", ffprobe)
        versions = (version(decoder), version(prober))
        source = probe(path, prober, config.input_limits, checksum, config.probe_timeout_seconds)
        budget = min(
            config.max_output_bytes - 44,
            math.floor(config.input_limits.max_duration_seconds * rate) * 2,
        )
        if budget < 2:
            raise AudioError("Output duration/size limits permit no complete audio sample")
        pcm = decode_pcm(path, decoder, rate, budget, config.conversion_timeout_seconds)
        excess = None  # The external converter does not expose this count; never invent it.
        method = "ffmpeg-default" if source.channels > 1 else "none"
        resampler = "ffmpeg-default" if source.sample_rate != rate else "none"
        quantization = "ffmpeg pcm_s16le; runtime defaults recorded by tool versions"
        warnings = [
            "Source duration is probe metadata; output duration is measured from decoded PCM"
        ]
        if source.channels > 1:
            warnings.append("FFmpeg channel conversion used its default matrix; review the output")
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise AudioError("Source changed during preparation; conversion was not published")
    if len(pcm) + 44 > config.max_output_bytes:
        raise AudioError("Prepared WAV exceeds the configured output-size limit")
    frames = len(pcm) // 2
    duration = frames / rate
    if frames < 1 or duration > config.input_limits.max_duration_seconds + 1 / rate:
        raise AudioError("Prepared WAV is empty or exceeds the duration limit")
    output.mkdir(parents=True, exist_ok=False)
    target = output / "prepared.wav"
    # Exclusive file creation prevents accidental replacement of a concurrently created file.
    with target.open("xb") as stream, wave.open(stream, "wb") as destination:
        destination.setparams((1, 2, rate, frames, "NONE", "not compressed"))
        destination.writeframes(pcm)
    output_limits = AudioLimits(
        max_bytes=config.max_output_bytes,
        max_duration_seconds=config.input_limits.max_duration_seconds + 1 / rate,
        max_sample_rate=max(config.input_limits.max_sample_rate, rate),
        max_channels=1,
    )
    validated = decode(target, output_limits)
    result = PreparationResult(
        source=source,
        output=validated.metadata,
        output_sha256=file_sha256(target, config.max_output_bytes),
        engine=engine,
        target_sample_rate=rate,
        downmix_method=method,
        resampler=resampler,
        quantization=quantization,
        pre_quantization_full_scale_excess_samples=excess,
        runtime_versions=versions,
        warnings=tuple(warnings),
    )
    with (output / "preparation.json").open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(result.model_dump_json(indent=2) + "\n")
    return result
