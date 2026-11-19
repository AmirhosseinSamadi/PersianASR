"""Immutable, versioned contracts shared by all consumers."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
        allow_inf_nan=False,
        revalidate_instances="always",
    )


class ModelCapabilities(Contract):
    languages: tuple[str, ...] = ("fa",)
    devices: tuple[str, ...] = ("cpu",)
    segment_timestamps: bool = False
    word_timestamps: bool = False
    batch: bool = False
    streaming: bool = False
    vad: bool = False
    diarization: bool = False
    decoding_options: tuple[str, ...] = ()


class ModelInfo(Contract):
    id: str = Field(min_length=1)
    revision: str = Field(min_length=1)
    runtime: str = Field(min_length=1)
    runtime_version: str | None = None
    simulated: bool = False


class AudioInfo(Contract):
    duration_seconds: float = Field(gt=0)
    sample_rate: int = Field(gt=0)
    channels: int = Field(gt=0)
    sample_width_bytes: int = Field(gt=0)
    frames: int = Field(gt=0)
    size_bytes: int = Field(gt=0)
    encoding: Literal["PCM_WAV"] = "PCM_WAV"

    @model_validator(mode="after")
    def consistent_duration(self) -> "AudioInfo":
        if abs(self.duration_seconds - self.frames / self.sample_rate) > 1e-6:
            raise ValueError("duration must equal frames / sample rate")
        return self


class Word(Contract):
    start: float = Field(ge=0)
    end: float = Field(ge=0)
    text: str

    @model_validator(mode="after")
    def interval(self) -> "Word":
        if self.end < self.start:
            raise ValueError("word end precedes start")
        return self


class Segment(Contract):
    start: float = Field(ge=0)
    end: float = Field(ge=0)
    raw_text: str
    display_text: str
    edited_text: str | None = None
    speaker_id: str | None = None
    words: tuple[Word, ...] | None = None

    @model_validator(mode="after")
    def intervals(self) -> "Segment":
        if self.end < self.start:
            raise ValueError("segment end precedes start")
        previous = self.start
        for word in self.words or ():
            if word.start < previous or word.end > self.end:
                raise ValueError("words must be ordered and contained in their segment")
            previous = word.end
        return self


class ExecutionSettings(Contract):
    task: Literal["transcribe"] = "transcribe"
    language: str = "fa"
    beam_size: int = Field(ge=1)
    do_sample: Literal[False] = False
    source_sample_rate: int = Field(gt=0)
    model_sample_rate: int = Field(gt=0)
    downmixed: bool
    resampler: str
    torch_version: str
    numpy_version: str
    scipy_version: str


class ProcessingInfo(Contract):
    duration_seconds: float = Field(ge=0)
    inference_seconds: float = Field(ge=0)
    device: str = "cpu"
    precision: str = "not-applicable"
    normalization_policy: str = "display-v1"
    execution: ExecutionSettings | None = None

    @model_validator(mode="after")
    def timings(self) -> "ProcessingInfo":
        if self.inference_seconds > self.duration_seconds:
            raise ValueError("inference time cannot exceed end-to-end time")
        return self


class TranscriptionResult(Contract):
    schema_version: Literal["1.0", "1.1"] = "1.1"
    job_id: UUID
    language: str = "fa"
    model: ModelInfo
    capabilities: ModelCapabilities
    audio: AudioInfo
    raw_text: str
    display_text: str
    edited_text: str | None = None
    segments: tuple[Segment, ...] = ()
    speakers: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    processing: ProcessingInfo

    @model_validator(mode="after")
    def consistency(self) -> "TranscriptionResult":
        if self.language not in self.capabilities.languages:
            raise ValueError("language is not supported")
        if self.processing.device not in self.capabilities.devices:
            raise ValueError("device is not supported")
        if len(set(self.speakers)) != len(self.speakers):
            raise ValueError("speaker identifiers must be unique")
        if self.speakers and not self.capabilities.diarization:
            raise ValueError("backend does not support diarization")
        previous = 0.0
        for segment in self.segments:
            if not self.capabilities.segment_timestamps:
                raise ValueError("backend does not support segment timestamps")
            if segment.start < previous or segment.end > self.audio.duration_seconds:
                raise ValueError("segments must be ordered, nonoverlapping and within audio")
            previous = segment.end
            if segment.speaker_id is not None and segment.speaker_id not in self.speakers:
                raise ValueError("undefined speaker reference")
            if segment.words is not None and not self.capabilities.word_timestamps:
                raise ValueError("backend does not support word timestamps")
        return self
