"""Backend interface consumes validated decoded PCM, avoiding duplicate decoding."""

from abc import ABC, abstractmethod

from pydantic import Field

from persianasr.audio import DecodedAudio
from persianasr.config import InferenceConfig
from persianasr.errors import CapabilityError
from persianasr.schemas import Contract, ExecutionSettings, ModelCapabilities, ModelInfo, Segment
from persianasr.transcript import Candidate


class BackendOutput(Contract):
    raw_text: str
    alignment_candidates: tuple[Candidate, ...] | None = None
    segments: tuple[Segment, ...] = ()
    warnings: tuple[str, ...] = ()
    inference_seconds: float | None = Field(default=None, ge=0)
    precision: str = "not-applicable"
    execution: ExecutionSettings | None = None
    device: str | None = None


class ASRBackend(ABC):
    @abstractmethod
    def load(self) -> None: ...

    @abstractmethod
    def transcribe(self, audio: DecodedAudio, config: InferenceConfig) -> BackendOutput: ...

    @abstractmethod
    def unload(self) -> None: ...

    @abstractmethod
    def capabilities(self) -> ModelCapabilities: ...

    @abstractmethod
    def model_info(self) -> ModelInfo: ...


def validate_capabilities(caps: ModelCapabilities, config: InferenceConfig) -> None:
    checks = {
        "language": config.language in caps.languages,
        "device": config.device in caps.devices,
        "segment timestamps": config.timestamps == "none" or caps.segment_timestamps,
        "word timestamps": config.timestamps != "word" or caps.word_timestamps,
        "VAD": not config.vad or caps.vad,
        "diarization": not config.diarization or caps.diarization,
        "beam_size": config.beam_size is None or "beam_size" in caps.decoding_options,
    }
    for feature, supported in checks.items():
        if not supported:
            raise CapabilityError(f"Selected backend does not support {feature}")
