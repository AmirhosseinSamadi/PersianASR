"""Opt-in file profiles. Identity stays canonical; execution is a separate choice."""

import hashlib
import importlib.metadata as metadata
import json
from typing import Literal

from pydantic import Field

from persianasr.config import AppConfig, FasterWhisperConfig
from persianasr.schemas import Contract


class ExecutionProfile(Contract):
    id: str
    label: str
    model_id: str
    backend: Literal["transformers", "faster-whisper/ctranslate2"]
    device: Literal["cpu", "cuda"]
    compute_type: Literal["float32", "int8", "int8_float16"]
    allow_cpu_fallback: bool = False
    beam_size: int = Field(ge=1, le=5)
    file_transcription: Literal[True] = True


PROFILES = {
    p.id: p
    for p in (
        ExecutionProfile(
            id="legacy-large-cpu",
            label="Whisper Large-v3 · Legacy CPU",
            model_id="openai/whisper-large-v3",
            backend="transformers",
            device="cpu",
            compute_type="float32",
            beam_size=1,
        ),
        ExecutionProfile(
            id="small-gpu-strict",
            label="Whisper Small · GPU (strict)",
            model_id="faster-whisper/small",
            backend="faster-whisper/ctranslate2",
            device="cuda",
            compute_type="int8_float16",
            beam_size=1,
        ),
        ExecutionProfile(
            id="turbo-gpu-strict",
            label="Whisper Large-v3-Turbo · GPU (strict)",
            model_id="faster-whisper/large-v3-turbo",
            backend="faster-whisper/ctranslate2",
            device="cuda",
            compute_type="int8_float16",
            beam_size=5,
        ),
        ExecutionProfile(
            id="small-cpu",
            label="Whisper Small · CPU",
            model_id="faster-whisper/small",
            backend="faster-whisper/ctranslate2",
            device="cpu",
            compute_type="int8",
            beam_size=1,
        ),
    )
}


def profile(identifier: str) -> ExecutionProfile:
    try:
        return PROFILES[identifier]
    except KeyError as exc:
        raise ValueError("Unknown file execution profile: " + identifier) from exc


def profile_config(config: AppConfig, identifier: str) -> AppConfig:
    selected = profile(identifier)
    if config.streaming.enabled:
        raise ValueError("File profiles cannot be combined with live streaming in A1")
    inference = config.inference.model_copy(
        update={
            "device": selected.device,
            "beam_size": selected.beam_size,
        }
    )
    settings = FasterWhisperConfig()
    if selected.backend != "transformers":
        size = selected.model_id.split("/")[1]
        settings = FasterWhisperConfig(
            enabled=True,
            model_size=size,
            model_directory=config.file_model_root / ("faster-whisper-" + size),
            device=selected.device,
            compute_type=selected.compute_type,
            allow_cpu_fallback=selected.allow_cpu_fallback,
            experimental_turbo=size == "large-v3-turbo",
        )
    return config.model_copy(
        update={
            "file_profiles_enabled": True,
            "default_file_profile": identifier,
            "inference": inference,
            "faster_whisper": settings,
        }
    )


def live_profile_config(config: AppConfig, identifier: str) -> AppConfig:
    """Explicit A2 launch only. A1 file-profile resolution remains file-only."""
    from persianasr.config import StreamingConfig

    selected = profile(identifier)
    if selected.backend != "faster-whisper/ctranslate2":
        raise ValueError("Experimental live requires an accelerated profile")
    file_config = profile_config(config, identifier)
    return file_config.model_copy(
        update={
            "streaming": StreamingConfig(
                enabled=True,
                measure_timings=True,
                defer_on_boundary=True,
                policy="hybrid_utterance_finalization",
                backend=selected.model_id,
                beam_size=selected.beam_size,
            )
        }
    )


def execution_fingerprint(config: AppConfig, identifier: str) -> str:
    resolved = profile_config(config, identifier)
    value = {
        "profile": profile(identifier).model_dump(mode="json"),
        "whisper": resolved.whisper.model_dump(mode="json"),
        "accelerated": resolved.faster_whisper.model_dump(mode="json"),
        "inference": resolved.inference.model_dump(mode="json"),
    }
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def readiness(config: AppConfig, identifier: str) -> dict:
    selected = profile(identifier)
    resolved = profile_config(config, identifier)
    accelerated = selected.backend != "transformers"
    directory = (
        resolved.faster_whisper.model_directory if accelerated else resolved.whisper.model_directory
    )
    manifest = "persianasr-bundle.json" if accelerated else "persianasr-manifest.json"
    # Legacy asset helper knows its manifest naming and structural requirements.
    if accelerated:
        present = (directory / manifest).is_file()
    else:
        from persianasr.backends.whisper_assets import asset_status

        present, _ = asset_status(directory)
    required = {"pydantic": "2.12.3", "numpy": "1.26.4", "scipy": "1.13.1"}
    required.update(
        {"faster-whisper": "1.2.1", "ctranslate2": "4.6.2"}
        if accelerated
        else {"torch": "2.8.0", "transformers": "4.57.6"}
    )
    reason = None
    try:
        for name, expected in required.items():
            if metadata.version(name).split("+")[0] != expected:
                raise ValueError("Incompatible dependency: " + name)
        if accelerated:
            import ctranslate2

            from persianasr.backends.accelerated import select_device

            select_device(resolved.faster_whisper, ctranslate2)
    except Exception as exc:
        reason = (
            str(exc)
            if isinstance(exc, (ValueError, metadata.PackageNotFoundError))
            else ("Requested device/compute runtime unavailable (" + type(exc).__name__ + ")")
        )
    return {
        **selected.model_dump(mode="json"),
        "assets_present": bool(present),
        "runtime_ready": reason is None,
        "available": bool(present) and reason is None,
        "reason": reason or (None if present else "Local model assets missing"),
        "asset_verification": "on_load",
        "model_directory": str(directory),
    }


def studio_readiness(config: AppConfig, *, isolate_cuda: bool) -> list[dict]:
    """Keep inactive CUDA runtime handles out of a CPU Studio on Windows."""
    import subprocess
    import sys

    cuda = [key for key, p in PROFILES.items() if p.device == "cuda"]
    if isolate_cuda and sys.platform == "win32" and config.default_file_profile == "small-cpu":
        try:
            result = subprocess.run(
                [sys.executable, "-B", "-m", "persianasr.profile_probe"],
                input=json.dumps(str(config.file_model_root)).encode(),
                capture_output=True,
                check=True,
                timeout=30,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            rows = json.loads(result.stdout)
            if list(rows) == cuda and all(rows[k]["id"] == k for k in cuda):
                return [rows[k] if k in rows else readiness(config, k) for k in PROFILES]
        except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError):
            pass
    # Support installations without a child module entry point. Still run all checks.
    return [readiness(config, k) for k in PROFILES]


class ChunkExecution(Contract):
    index: int = Field(ge=0)
    device: str
    compute_type: str
    warnings: tuple[str, ...] = ()


class FileExecution(Contract):
    schema_version: Literal["studio-file-execution-1.0"] = "studio-file-execution-1.0"
    requested: ExecutionProfile | None = None
    requested_backend: str
    requested_device: str
    fingerprint: str | None = None
    actual_model_id: str | None = None
    actual_backend: str | None = None
    actual_device: str | None = None
    actual_compute_type: str | None = None
    fallback_occurred: bool | None = None
    chunks: tuple[ChunkExecution, ...] = ()
    failure_stage: Literal["initialization", "inference", "processing"] | None = None
    failure_code: str | None = None
