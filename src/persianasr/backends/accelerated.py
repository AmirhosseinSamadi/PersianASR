"""Optional local-only CTranslate2 adapter; no downloads or device guesses at inference."""

import gc
import hashlib
import importlib.metadata
import json
import re
import sys
from pathlib import Path
from time import perf_counter

from persianasr.audio.waveform import to_mono_float32
from persianasr.backends import ASRBackend, BackendOutput, validate_capabilities
from persianasr.config import FasterWhisperConfig
from persianasr.errors import BackendError, CapabilityError
from persianasr.schemas import ModelCapabilities, ModelInfo, Segment, Word

FILES = ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt")
OPTIONAL_FILES = ("preprocessor_config.json",)
TURBO_FILES = (
    "model.bin",
    "config.json",
    "tokenizer.json",
    "vocabulary.json",
    "preprocessor_config.json",
)


def check_cuda_libraries():
    """Prevent known fatal Windows cuDNN shim failures before calling native inference."""
    if sys.platform != "win32":
        return
    from persianasr.cuda_runtime import load_cuda_library

    for library in (
        "cublas64_12.dll",
        "cublasLt64_12.dll",
        "cudnn64_9.dll",
        "cudnn_graph64_9.dll",
        "cudnn_ops64_9.dll",
        "cudnn_cnn64_9.dll",
        "cudnn_heuristic64_9.dll",
        "cudnn_engines_precompiled64_9.dll",
        "cudnn_engines_runtime_compiled64_9.dll",
    ):
        try:
            load_cuda_library(library)
        except OSError as exc:
            raise BackendError("CUDA 12/cuDNN 9 dependency missing: " + library) from exc


def bundle_manifest(directory: Path) -> dict:
    """Explicit local trust record; verifies bytes, not publisher authenticity."""
    from persianasr.evaluation.inputs import strict_json

    path = directory / "persianasr-bundle.json"
    if (
        not directory.is_dir()
        or directory.is_symlink()
        or path.is_symlink()
        or (path.stat().st_size > 65536)
    ):
        raise BackendError("Missing or oversized accelerated model manifest")
    value = strict_json(path.read_text(encoding="utf-8"))
    turbo = value.get("model_size") == "large-v3-turbo"
    required = TURBO_FILES if turbo else FILES
    if (
        value.get("schema_version") != "ct2-bundle-1.0"
        or value.get("model_size") not in ("base", "small", "medium", "large-v3-turbo")
        or not re.fullmatch(r"[0-9a-f]{40}", value.get("revision", ""))
        or not set(required) <= set(value.get("files", {})) <= set(required + OPTIONAL_FILES)
    ):
        raise BackendError("Invalid accelerated model identity")
    for name in OPTIONAL_FILES:
        if (directory / name).exists() and name not in value["files"]:
            raise BackendError("Unverified optional model configuration")
    alternative = "vocabulary.txt" if turbo else "vocabulary.json"
    if (directory / alternative).exists():
        raise BackendError("Unexpected alternative vocabulary; prepare a clean pinned bundle")
    for name, expected in value["files"].items():
        file = directory / name
        if file.is_symlink() or not file.is_file():
            raise BackendError("Accelerated model bundle contains missing or linked files")
        # Stream hashes; model.bin must not be copied into Python memory.
        digest = hashlib.sha256()
        with file.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        if digest.hexdigest() != expected:
            raise BackendError("Accelerated model digest mismatch")
    return value


def matches_compute_type(device: str, requested: str, actual: str) -> bool:
    """Keep the request distinct from CTranslate2's effective CPU INT8 name."""
    return requested == actual or (
        device == "cpu" and requested == "int8" and actual == "int8_float32"
    )


def cpu_compute_type(requested, ct2):
    precision = "int8" if requested == "auto" else requested
    if precision not in ct2.get_supported_compute_types("cpu"):
        raise BackendError("Unsupported CPU compute type")
    return precision


def select_device(settings: FasterWhisperConfig, ct2) -> tuple[str, str, tuple[str, ...]]:
    warnings = ()
    if settings.device != "cpu":
        try:
            if ct2.get_cuda_device_count() < 1:
                raise RuntimeError("No CUDA device")
            types = ct2.get_supported_compute_types("cuda", 0)
            precision = "int8_float16" if settings.compute_type == "auto" else settings.compute_type
            if precision not in types:
                raise RuntimeError("Unsupported CUDA compute type")
            check_cuda_libraries()
            return "cuda", precision, ()
        except Exception as exc:
            if not settings.allow_cpu_fallback:
                raise BackendError("CUDA unavailable or compute type unsupported") from exc
            warnings = ("CUDA unavailable or incompatible; explicit CPU int8 fallback selected",)
    precision = cpu_compute_type("int8" if warnings else settings.compute_type, ct2)
    return "cpu", precision, warnings


class FasterWhisperBackend(ASRBackend):
    def __init__(self, settings: FasterWhisperConfig):
        self.settings = settings
        self._model = None
        self._identity = None
        self.device = "cpu"
        self.precision = "int8"
        self.warnings = ()

    def capabilities(self):
        return ModelCapabilities(
            devices=("cpu", "cuda"),
            segment_timestamps=True,
            word_timestamps=True,
            streaming=True,
            decoding_options=("beam_size",),
        )

    def model_info(self):
        if self._identity is None:
            self._identity = bundle_manifest(self.settings.model_directory)
        try:
            version = importlib.metadata.version("faster-whisper")
        except importlib.metadata.PackageNotFoundError:
            version = None
        identity = hashlib.sha256(json.dumps(self._identity, sort_keys=True).encode()).hexdigest()
        return ModelInfo(
            id="faster-whisper/" + self.settings.model_size,
            revision=self._identity["revision"] + ":" + identity,
            runtime="faster-whisper/ctranslate2",
            runtime_version=version,
        )

    def load(self):
        if self._model is not None:
            return
        if self.settings.model_size == "medium" and not self.settings.experimental_medium:
            raise BackendError("Medium requires experimental_medium=true; VRAM fit unverified")
        if self.settings.model_size == "large-v3-turbo" and not self.settings.experimental_turbo:
            raise BackendError(
                "Turbo requires experimental_turbo=true; production defaults unchanged"
            )
        self._identity = bundle_manifest(self.settings.model_directory)
        if self._identity["model_size"] != self.settings.model_size:
            raise BackendError("Configured model size does not match bundle identity")
        try:
            import ctranslate2
            from faster_whisper import WhisperModel

            self.device, self.precision, self.warnings = select_device(self.settings, ctranslate2)
            try:
                self._load_selected_model(WhisperModel)
            except Exception:
                if self.device != "cuda" or not self.settings.allow_cpu_fallback:
                    raise
                self.unload()
                self.device, self.precision = "cpu", cpu_compute_type("int8", ctranslate2)
                self.warnings += ("CUDA model initialization failed; CPU int8 fallback selected",)
                self._load_selected_model(WhisperModel)
        except Exception as exc:
            self.unload()
            raise BackendError(
                "Accelerated initialization failed; check local bundle and CUDA/cuDNN libraries"
            ) from exc

    def _load_selected_model(self, factory):
        self._model = factory(
            str(self.settings.model_directory.resolve()),
            device=self.device,
            compute_type=self.precision,
            cpu_threads=self.settings.cpu_threads,
            num_workers=1,
            local_files_only=True,
        )
        native = self._model.model
        actual_device = getattr(native, "device", self.device)
        actual_precision = getattr(native, "compute_type", self.precision)
        if actual_device != self.device or not matches_compute_type(
            self.device, self.precision, actual_precision
        ):
            raise BackendError("Native execution differs from requested device/compute")

    def unload(self):
        if self._model is not None:
            # Native unload before losing ownership; failure must quarantine the registry entry.
            self._model.model.unload_model()
        self._model = None
        gc.collect()

    def transcribe(self, audio, config):
        validate_capabilities(self.capabilities(), config)
        if self._model is None:
            raise BackendError("Accelerated model is not loaded")
        if audio.metadata.duration_seconds > 30:
            raise CapabilityError("Accelerated calls are limited to 30 seconds; use long audio")
        waveform = to_mono_float32(audio)
        started = perf_counter()
        try:
            result, _ = self._model.transcribe(
                waveform,
                language="fa",
                task="transcribe",
                beam_size=config.beam_size or 1,
                temperature=0,
                condition_on_previous_text=False,
                vad_filter=False,
                word_timestamps=config.timestamps == "word",
            )
            # Inference is lazy: consume inside timing, lock and exception boundary.
            rows = list(result)
        except Exception as exc:
            if self.device != "cuda" or not self.settings.allow_cpu_fallback:
                raise BackendError("Accelerated inference failed; no implicit retry") from exc
            self.unload()
            import ctranslate2
            from faster_whisper import WhisperModel

            try:
                self.device, self.precision = "cpu", cpu_compute_type("int8", ctranslate2)
                self._load_selected_model(WhisperModel)
                self.warnings += ("CUDA inference failed (possibly OOM); retried once on CPU int8",)
                return self.transcribe(audio, config)
            except Exception as fallback_exc:
                self.unload()
                raise BackendError(
                    "CPU recovery failed; restart or unload the model"
                ) from fallback_exc
        elapsed = perf_counter() - started
        segments = []
        warnings = self.warnings
        duration = audio.metadata.duration_seconds
        from persianasr.transcript import Candidate

        candidates = tuple(Candidate.capture(row.text, row.start, row.end) for row in rows)
        try:
            previous = 0.0
            for row in rows:
                # CT2 timestamps may exceed the last sample by one token grid step.
                start, end = max(previous, min(row.start, duration)), min(row.end, duration)
                if end <= start or not row.text.strip():
                    continue
                words = None
                if config.timestamps == "word":
                    items, last = [], start
                    for word in row.words or ():
                        a, b = max(last, word.start, start), min(word.end, end)
                        if b > a:
                            items.append(Word(start=a, end=b, text=word.word))
                            last = b
                    words = tuple(items)
                    # Compare code points without spacing before accepting complete alignment.
                    if "".join("".join(w.text for w in words).split()) != "".join(row.text.split()):
                        words = None
                        warnings += ("Incomplete word alignment; entire segment retained",)
                segments.append(
                    Segment(
                        start=start,
                        end=end,
                        raw_text=row.text,
                        display_text=row.text,
                        words=words,
                    )
                )
                previous = end
        except (TypeError, ValueError):
            segments = []
            warnings += ("Invalid segment alignment; raw text retained without timestamps",)
        raw = "".join(row.text for row in rows)
        if "".join("".join(s.raw_text for s in segments).split()) != "".join(raw.split()):
            segments = []
            warnings += ("Incomplete segment alignment; raw text retained without timestamps",)
        return BackendOutput(
            alignment_candidates=candidates if config.timestamps != "none" else (),
            raw_text=raw,
            segments=tuple(segments) if config.timestamps != "none" else (),
            inference_seconds=elapsed,
            precision=getattr(self._model.model, "compute_type", self.precision),
            device=getattr(self._model.model, "device", self.device),
            warnings=warnings,
        )
