"""Explicit optional tests. Random model smoke is NOT Persian ASR validation."""

import importlib.util
import os
import struct
from pathlib import Path

import pytest

from persianasr.audio import decode
from persianasr.audio.waveform import to_mono_float32
from persianasr.backends.whisper_assets import MODEL_ID
from persianasr.config import AppConfig
from persianasr.exporters import write_exports
from persianasr.pipeline import TranscriptionPipeline
from persianasr.registry import default_registry


@pytest.mark.runtime
@pytest.mark.parametrize("width", [1, 2, 3, 4])
def test_pcm_signed_full_scale(wav_factory, width):
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    audio = decode(wav_factory(width=width, frames=2))
    if width == 1:
        pcm = bytes([0, 255])
    else:
        low, high = -(1 << (width * 8 - 1)), (1 << (width * 8 - 1)) - 1
        pcm = low.to_bytes(width, "little", signed=True) + high.to_bytes(
            width, "little", signed=True
        )
    from dataclasses import replace

    waveform = to_mono_float32(replace(audio, pcm=pcm))
    assert waveform.dtype == np.float32
    assert waveform[0] == -1.0
    assert waveform[1] == pytest.approx(1.0, abs=0.01)


@pytest.mark.runtime
def test_stereo_downmix_and_resampling(wav_factory):
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    from dataclasses import replace

    audio = decode(wav_factory(channels=2, rate=8000, frames=800))
    opposite_channels = struct.pack("<hh", -12000, 12000) * 800
    waveform = to_mono_float32(replace(audio, pcm=opposite_channels))
    assert len(waveform) == 1600
    assert np.max(np.abs(waveform)) == 0


@pytest.mark.runtime
def test_random_weight_runtime_smoke(tmp_path):
    """No pretrained weights, downloads, recognized speech or accuracy claim."""
    torch = pytest.importorskip("torch")
    if importlib.util.find_spec("transformers") is None:
        pytest.skip("Optional Transformers runtime is not installed")
    from transformers import WhisperConfig, WhisperForConditionalGeneration

    configuration = WhisperConfig(
        vocab_size=16,
        num_mel_bins=128,
        d_model=8,
        encoder_layers=1,
        decoder_layers=1,
        encoder_attention_heads=2,
        decoder_attention_heads=2,
        encoder_ffn_dim=16,
        decoder_ffn_dim=16,
        max_source_positions=1500,
        max_target_positions=16,
        decoder_start_token_id=1,
        bos_token_id=1,
        eos_token_id=2,
        pad_token_id=0,
        suppress_tokens=None,
        begin_suppress_tokens=None,
    )
    model = WhisperForConditionalGeneration(configuration).eval()
    model.generation_config.suppress_tokens = []
    model.generation_config.begin_suppress_tokens = []
    model.generation_config.no_timestamps_token_id = 5
    model.generation_config.is_multilingual = False
    # Generated untrained fixture: exercise the real local-only Safetensors loader as well.
    model.save_pretrained(tmp_path / "untrained-fixture", safe_serialization=True)
    model = (
        WhisperForConditionalGeneration.from_pretrained(
            tmp_path / "untrained-fixture",
            local_files_only=True,
            use_safetensors=True,
            dtype=torch.float32,
        )
        .to("cpu")
        .eval()
    )
    # An untrained generic config has no pretrained language metadata; define it explicitly.
    model.generation_config.is_multilingual = False
    model.generation_config.no_timestamps_token_id = 5
    model.generation_config.suppress_tokens = []
    model.generation_config.begin_suppress_tokens = []
    with torch.inference_mode():
        tokens = model.generate(
            torch.zeros(1, 128, 3000),
            generation_config=model.generation_config,
            return_timestamps=False,
            is_multilingual=False,
            max_new_tokens=2,
            do_sample=False,
        )
    assert tokens.shape[0] == 1
    assert tokens.shape[1] >= 1


@pytest.mark.real_model
def test_real_persian_recording(tmp_path):
    """Run only with explicitly supplied legitimate Persian audio and prepared local assets."""
    source = os.environ.get("PERSIANASR_REAL_AUDIO")
    if not source:
        pytest.skip(
            "Set PERSIANASR_REAL_AUDIO to a short consented Persian WAV; no fixture supplied"
        )
    configuration = os.environ.get("PERSIANASR_REAL_CONFIG")
    config = AppConfig.from_file(Path(configuration)) if configuration else AppConfig()
    registry = default_registry(config.max_concurrent_jobs, config.whisper)
    try:
        result = TranscriptionPipeline(registry, config).transcribe(Path(source), MODEL_ID)
        assert not result.model.simulated
        assert result.model.runtime_version
        assert any("\u0600" <= letter <= "\u06ff" for letter in result.raw_text)
        assert result.segments, "The supplied speech did not yield complete model timestamps"
        assert result.processing.precision == "float32"
        assert result.processing.execution is not None
        write_exports(result, tmp_path / "real-result")
    finally:
        registry.unload(MODEL_ID)
