"""Additive routing metadata; persisted job modes stay compatible with older Studio."""

from typing import Literal

from pydantic import Field, model_validator

from persianasr.audio import DecodedAudio
from persianasr.config import AppConfig
from persianasr.errors import AudioError, CapabilityError
from persianasr.pipeline.long_audio import split_audio
from persianasr.schemas import Contract


class FileRouting(Contract):
    schema_version: Literal["studio-file-routing-1.0"] = "studio-file-routing-1.0"
    requested_mode: Literal["auto", "short", "long"] = "auto"
    resolved_mode: Literal["short", "long"] | None = None
    duration_seconds: float | None = Field(default=None, gt=0)
    frames: int | None = Field(default=None, gt=0)
    sample_rate: int | None = Field(default=None, gt=0)
    total_chunks: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def coherent(self):
        facts = (self.duration_seconds, self.frames, self.sample_rate, self.total_chunks)
        if self.resolved_mode is None:
            if any(v is not None for v in facts):
                raise ValueError("Unvalidated route cannot contain validated audio facts")
        elif any(v is None for v in facts):
            raise ValueError("Validated route requires complete audio facts")
        elif abs(self.duration_seconds - self.frames / self.sample_rate) > 1e-6:
            raise ValueError("Routing duration differs from source frames")
        if self.resolved_mode is not None:
            if self.requested_mode != "auto" and self.resolved_mode != self.requested_mode:
                raise ValueError("Explicit mode cannot be substituted")
            if self.resolved_mode == "short" and (
                self.frames > 30 * self.sample_rate or self.total_chunks != 1
            ):
                raise ValueError("Short routing facts exceed the short-mode contract")
        return self


def resolve_audio(audio: DecodedAudio, config: AppConfig, requested: str) -> FileRouting:
    request = FileRouting(requested_mode=requested)
    info = audio.metadata
    short = info.frames <= 30 * info.sample_rate
    route = ("short" if short else "long") if requested == "auto" else requested
    if route == "short" and not short:
        raise AudioError("Audio exceeds the explicit short-mode duration limit of 30 seconds")
    count = 1
    if route == "long":
        if config.inference.diarization or config.inference.timestamps == "word":
            raise CapabilityError("Long audio supports segment/none timestamps, no diarization")
        # Use the existing exact integer-frame planner before any model loading.
        count = len(
            split_audio(audio, config.long_audio.chunk_seconds, config.long_audio.max_chunks)
        )
    return request.model_copy(
        update={
            "resolved_mode": route,
            "duration_seconds": info.duration_seconds,
            "frames": info.frames,
            "sample_rate": info.sample_rate,
            "total_chunks": count,
        }
    )
