"""Explicit, validated configuration. Unsupported switches are never ignored."""

from pathlib import Path
from typing import Literal

from pydantic import Field

from persianasr.schemas import Contract


class AudioLimits(Contract):
    max_bytes: int = Field(default=100 * 1024 * 1024, gt=0)
    max_duration_seconds: float = Field(default=3600.0, gt=0)
    max_channels: int = Field(default=2, ge=1, le=8)
    max_sample_rate: int = Field(default=192000, ge=8000)


class InferenceConfig(Contract):
    language: str = "fa"
    device: Literal["cpu", "cuda"] = "cpu"
    timestamps: Literal["none", "segment", "word"] = "segment"
    vad: bool = False
    diarization: bool = False
    beam_size: int | None = Field(default=None, ge=1)


class WhisperConfig(Contract):
    # This directory is never fetched implicitly by transcribe or models list.
    model_directory: Path = Path("models/whisper-large-v3")


class FasterWhisperConfig(Contract):
    enabled: bool = False
    model_size: Literal["base", "small", "medium", "large-v3-turbo"] = "small"
    model_directory: Path = Path("models/faster-whisper-small")
    device: Literal["auto", "cpu", "cuda"] = "auto"
    compute_type: Literal["auto", "int8_float16", "float16", "float32", "int8"] = "auto"
    allow_cpu_fallback: bool = True
    experimental_medium: bool = False
    experimental_turbo: bool = False
    cpu_threads: int = Field(default=4, ge=1, le=64)


class StreamingConfig(Contract):
    enabled: bool = False
    measure_timings: bool = False
    defer_on_boundary: bool = False
    policy: Literal["local_agreement", "hybrid_utterance_finalization"] = "local_agreement"
    hybrid_window_seconds: int = Field(default=24, ge=6, le=30)
    hybrid_overlap_ms: int = Field(default=800, ge=160, le=2000)
    backend: str = "faster-whisper/small"
    max_session_seconds: int = Field(default=1800, ge=1, le=3600)
    queue_frames: int = Field(default=32, ge=2, le=100)
    inference_interval_ms: int = Field(default=800, ge=500, le=2000)
    adaptive_scheduling: bool = True
    context_seconds: int = Field(default=10, ge=6, le=12)
    speech_threshold: float = Field(default=0.5, gt=0, lt=1)
    min_speech_ms: int = Field(default=160, ge=32, le=1000)
    min_silence_ms: int = Field(default=600, ge=64, le=2000)
    pre_speech_ms: int = Field(default=320, ge=32, le=1000)
    post_speech_ms: int = Field(default=160, ge=32, le=1000)
    beam_size: int = Field(default=1, ge=1, le=5)


class LongAudioConfig(Contract):
    chunk_seconds: float = Field(default=20.0, gt=0, le=30)
    max_chunks: int = Field(default=360, ge=1, le=10000)


class AppConfig(Contract):
    audio: AudioLimits = AudioLimits()
    inference: InferenceConfig = InferenceConfig()
    whisper: WhisperConfig = WhisperConfig()
    faster_whisper: FasterWhisperConfig = FasterWhisperConfig()
    streaming: StreamingConfig = StreamingConfig()
    long_audio: LongAudioConfig = LongAudioConfig()
    file_profiles_enabled: bool = False
    default_file_profile: Literal[
        "legacy-large-cpu", "small-gpu-strict", "turbo-gpu-strict", "small-cpu"
    ] = "legacy-large-cpu"
    file_model_root: Path = Path("models")
    max_concurrent_jobs: int = Field(default=1, ge=1, le=8)
    meeting_generation_enabled: bool = False
    meeting_provider_config: Path | None = None

    @classmethod
    def from_file(cls, path: Path) -> "AppConfig":
        return cls.model_validate_json(path.read_text(encoding="utf-8"))
