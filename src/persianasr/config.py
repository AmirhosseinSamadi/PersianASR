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


class LongAudioConfig(Contract):
    chunk_seconds: float = Field(default=20.0, gt=0, le=30)
    max_chunks: int = Field(default=360, ge=1, le=10000)


class AppConfig(Contract):
    audio: AudioLimits = AudioLimits()
    inference: InferenceConfig = InferenceConfig()
    whisper: WhisperConfig = WhisperConfig()
    long_audio: LongAudioConfig = LongAudioConfig()
    max_concurrent_jobs: int = Field(default=1, ge=1, le=8)

    @classmethod
    def from_file(cls, path: Path) -> "AppConfig":
        return cls.model_validate_json(path.read_text(encoding="utf-8"))
