"""Pinned, local-only Whisper large-v3 inference. CPU, float32, <=30 s in this milestone."""

import gc
import importlib.metadata
from math import isfinite, ulp
from time import perf_counter

from pydantic import ValidationError

from persianasr.audio import DecodedAudio
from persianasr.audio.waveform import to_mono_float32
from persianasr.backends import ASRBackend, BackendOutput, validate_capabilities
from persianasr.backends.whisper_assets import MODEL_ID, REVISION, verify_assets
from persianasr.config import InferenceConfig, WhisperConfig
from persianasr.errors import BackendError, CapabilityError
from persianasr.schemas import ExecutionSettings, ModelCapabilities, ModelInfo, Segment


def _canonical_token_time(value: float) -> float:
    """Remove only binary noise near Whisper's 20 ms token grid, never clip to audio.

    The pinned tokenizer multiplies integer timestamp positions by 0.02. For example,
    702 * 0.02 produces 14.040000000000001 although 702 / 50 is 14.04. Normalize only
    within four floating-point ULPs of that same token position; keep other values intact.
    """
    if 0 <= value <= 30:
        canonical = round(value * 50) / 50
        if abs(value - canonical) <= 4 * max(ulp(value), ulp(canonical)):
            return canonical
    return value


def timestamp_candidates(decoded):
    """Capture each model text region even when its timing payload is malformed."""
    from persianasr.transcript import Candidate

    offsets = decoded.get("offsets")
    if not isinstance(offsets, (list, tuple)):
        return ()
    candidates = []
    for offset in offsets:
        if not isinstance(offset, dict) or not isinstance(offset.get("text"), str):
            continue
        pair = offset.get("timestamp")
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            pair = (None, None)
        candidate = Candidate.capture(offset["text"], *pair)
        candidates.append(
            candidate.model_copy(
                update={
                    "start": None
                    if candidate.start is None
                    else _canonical_token_time(candidate.start),
                    "end": None if candidate.end is None else _canonical_token_time(candidate.end),
                }
            )
        )
    return tuple(candidates)


def timestamp_segments(
    decoded: dict, duration: float
) -> tuple[tuple[Segment, ...], tuple[str, ...]]:
    """Incomplete/invalid model intervals produce unaligned text, never invented timestamps."""
    raw = decoded["text"]
    segments = []
    previous = 0.0
    try:
        for offset in decoded.get("offsets", ()):
            start, end = offset["timestamp"]
            start, end = _canonical_token_time(float(start)), _canonical_token_time(float(end))
            if not isfinite(start) or not isfinite(end) or start < previous or end > duration:
                raise ValueError("Unordered, nonfinite or out-of-audio model timestamp")
            segment = Segment(
                start=start, end=end, raw_text=offset["text"], display_text=offset["text"]
            )
            if segment.raw_text.strip() and end <= start:
                raise ValueError("Nonempty text has a zero-length interval")
            segments.append(segment)
            previous = end
        assembled = "".join(segment.raw_text for segment in segments)
        if "".join(assembled.split()) != "".join(raw.split()):
            raise ValueError("Model timestamp segments do not cover all recognized text")
    except (KeyError, TypeError, ValueError, ValidationError):
        return (), (
            "Model timestamps were incomplete or invalid; text retained without alignment. "
            "SRT is unavailable for this result.",
        )
    return tuple(segments), ()


class WhisperBackend(ASRBackend):
    def __init__(self, settings: WhisperConfig | None = None) -> None:
        self.settings = settings or WhisperConfig()
        self._model = None
        self._processor = None

    def capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(segment_timestamps=True, decoding_options=("beam_size",))

    def model_info(self) -> ModelInfo:
        try:
            version = importlib.metadata.version("transformers")
        except importlib.metadata.PackageNotFoundError:
            version = None
        return ModelInfo(
            id=MODEL_ID, revision=REVISION, runtime="transformers", runtime_version=version
        )

    def load(self) -> None:
        if self._model is not None:
            return
        verify_assets(self.settings.model_directory, hashes=True, trusted=True)
        try:
            import torch
            from transformers import WhisperForConditionalGeneration, WhisperProcessor

            local = str(self.settings.model_directory.resolve())
            # Trust is anchored before library loading. Named classes/offline flags alone are
            # not a general security guarantee for affected Transformers versions (see SECURITY.md).
            self._processor = WhisperProcessor.from_pretrained(
                local, local_files_only=True, trust_remote_code=False
            )
            self._model = (
                WhisperForConditionalGeneration.from_pretrained(
                    local,
                    local_files_only=True,
                    use_safetensors=True,
                    trust_remote_code=False,
                    dtype=torch.float32,
                )
                .to("cpu")
                .eval()
            )
            if self._processor.feature_extractor.sampling_rate != 16000:
                raise BackendError("Unexpected processor sample rate")
        except Exception as exc:
            self.unload()
            raise BackendError(
                "Local Whisper initialization failed; no download/fallback attempted"
            ) from exc

    def unload(self) -> None:
        self._model = None
        self._processor = None
        gc.collect()

    def transcribe(self, audio: DecodedAudio, config: InferenceConfig) -> BackendOutput:
        validate_capabilities(self.capabilities(), config)
        if self._model is None or self._processor is None:
            raise BackendError("Whisper is not loaded")
        if audio.metadata.duration_seconds > 30:
            raise CapabilityError(
                "This Whisper adapter supports at most 30 seconds; no truncation applied"
            )
        import torch

        waveform = to_mono_float32(audio)
        inputs = self._processor(
            waveform,
            sampling_rate=16000,
            return_tensors="pt",
            return_attention_mask=True,
        )
        beam_size = config.beam_size or 1
        with torch.inference_mode():
            started = perf_counter()
            tokens = self._model.generate(
                input_features=inputs.input_features,
                attention_mask=inputs.attention_mask,
                language="fa",
                task="transcribe",
                num_beams=beam_size,
                do_sample=False,
                return_timestamps=config.timestamps != "none",
            )
            inference_seconds = perf_counter() - started
        if config.timestamps == "none":
            raw = self._processor.tokenizer.decode(
                tokens[0], skip_special_tokens=True, clean_up_tokenization_spaces=False
            )
            segments, warnings = (), ()
        else:
            decoded = self._processor.tokenizer.decode(
                tokens[0],
                skip_special_tokens=True,
                clean_up_tokenization_spaces=False,
                output_offsets=True,
            )
            raw = decoded["text"]
            segments, warnings = timestamp_segments(decoded, audio.metadata.duration_seconds)
        candidates = () if config.timestamps == "none" else timestamp_candidates(decoded)
        return BackendOutput(
            alignment_candidates=candidates,
            raw_text=raw,
            segments=segments,
            warnings=warnings,
            precision="float32",
            inference_seconds=inference_seconds,
            execution=ExecutionSettings(
                beam_size=beam_size,
                source_sample_rate=audio.metadata.sample_rate,
                model_sample_rate=16000,
                downmixed=audio.metadata.channels > 1,
                resampler="scipy.signal.resample_poly"
                if audio.metadata.sample_rate != 16000
                else "none",
                torch_version=torch.__version__,
                numpy_version=importlib.metadata.version("numpy"),
                scipy_version=importlib.metadata.version("scipy"),
            ),
        )
