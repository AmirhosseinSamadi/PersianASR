"""Explicit simulation, never speech recognition or a benchmark participant."""

from persianasr.audio import DecodedAudio
from persianasr.backends import ASRBackend, BackendOutput, validate_capabilities
from persianasr.config import InferenceConfig
from persianasr.errors import BackendError
from persianasr.schemas import ModelCapabilities, ModelInfo, Segment


class MockBackend(ASRBackend):
    def __init__(self) -> None:
        self.loaded = False

    def load(self) -> None:
        self.loaded = True

    def unload(self) -> None:
        self.loaded = False

    def model_info(self) -> ModelInfo:
        return ModelInfo(id="mock", revision="mock-v1", runtime="simulation", simulated=True)

    def capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(segment_timestamps=True)

    def transcribe(self, audio: DecodedAudio, config: InferenceConfig) -> BackendOutput:
        validate_capabilities(self.capabilities(), config)
        if not self.loaded:
            raise BackendError("Mock backend is not loaded")
        # Exact digital silence only; this is neither VAD nor low-volume detection.
        neutral = 128 if audio.metadata.sample_width_bytes == 1 else 0
        if all(byte == neutral for byte in audio.pcm):
            return BackendOutput(raw_text="")
        text = "[SIMULATED] این متن آزمایشی است و از صوت تشخیص داده نشده است."
        segments = (
            ()
            if config.timestamps == "none"
            else (
                Segment(
                    start=0.0, end=audio.metadata.duration_seconds, raw_text=text, display_text=text
                ),
            )
        )
        return BackendOutput(raw_text=text, segments=segments)
