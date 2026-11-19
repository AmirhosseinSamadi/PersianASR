"""Explicit native runtime/GPU acceptance; ordinary tests never load weights."""

import os
from pathlib import Path

import pytest


@pytest.mark.runtime
def test_real_bundled_silero_silence_without_download():
    pytest.importorskip("faster_whisper")
    from persianasr.streaming import SileroVAD

    vad = SileroVAD()
    assert all(vad.probability(bytes(1024)) < 0.5 for _ in range(30))


@pytest.mark.gpu
def test_real_cuda_load_infer_reuse_and_unload():
    source = os.environ.get("PERSIANASR_GPU_AUDIO")
    if not source:
        pytest.skip("Set PERSIANASR_GPU_AUDIO to an approved local Persian WAV")
    from persianasr.audio import decode
    from persianasr.backends.accelerated import FasterWhisperBackend
    from persianasr.config import AppConfig, InferenceConfig

    config = AppConfig.from_file(
        Path(os.environ.get("PERSIANASR_GPU_CONFIG", "configs/studio-live-auto.json"))
    )
    settings = config.faster_whisper.model_copy(
        update={"device": "cuda", "allow_cpu_fallback": False}
    )
    backend = FasterWhisperBackend(settings)
    try:
        backend.load()
        instance = backend._model
        assert instance.model.device == "cuda"
        assert instance.model.compute_type == backend.precision
        for _ in range(2):
            result = backend.transcribe(decode(Path(source)), InferenceConfig(device="cuda"))
            assert result.device == "cuda" and result.raw_text.strip()
            assert backend._model is instance
            assert instance.model.device == "cuda"
    finally:
        backend.unload()
