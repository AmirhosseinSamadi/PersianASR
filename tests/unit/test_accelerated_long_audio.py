"""Device metadata must describe actual CUDA/CPU work, including recovery between chunks."""

from persianasr.backends import BackendOutput
from persianasr.backends.mock import MockBackend
from persianasr.config import AppConfig, LongAudioConfig
from persianasr.pipeline.long_audio import transcribe_long
from persianasr.registry import ModelRegistry
from persianasr.schemas import ModelCapabilities


def test_long_audio_retains_per_chunk_execution_after_cpu_recovery(wav_factory):
    class RecoveringBackend(MockBackend):
        calls = 0

        def capabilities(self):
            return ModelCapabilities(devices=("cpu", "cuda"), segment_timestamps=True)

        def transcribe(self, audio, config):
            self.calls += 1
            original = super().transcribe(audio, config)
            return BackendOutput(
                **original.model_dump(exclude={"device", "precision"}),
                device="cuda" if self.calls == 1 else "cpu",
                precision="int8_float16" if self.calls == 1 else "int8",
            )

    registry = ModelRegistry()
    registry.register("mock", RecoveringBackend)
    result = transcribe_long(
        wav_factory(frames=32000),
        "mock",
        registry,
        AppConfig(long_audio=LongAudioConfig(chunk_seconds=1.0)),
    )
    assert [c.local_result.processing.device for c in result.chunks] == ["cuda", "cpu"]
    assert result.result.processing.device == "cpu"
    assert result.result.processing.precision == "int8"
    assert any("per-chunk metadata" in w for w in result.result.warnings)
