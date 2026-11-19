"""A1 contracts, compatibility and file profile integration; no native weights."""

import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from persianasr.backends.mock import MockBackend
from persianasr.config import AppConfig
from persianasr.errors import BackendError
from persianasr.profiles import PROFILES, execution_fingerprint, profile, profile_config
from persianasr.registry import ModelRegistry
from persianasr.studio import StudioState
from persianasr.studio_storage import DraftWrite, StoredJob, StudioRequestError


def test_profiles_are_explicit_and_file_only():
    assert set(PROFILES) == {
        "legacy-large-cpu",
        "small-gpu-strict",
        "turbo-gpu-strict",
        "small-cpu",
    }
    for key, p in PROFILES.items():
        config = profile_config(AppConfig(), key)
        assert config.default_file_profile == key
        assert not config.streaming.enabled and p.file_transcription
        assert not p.allow_cpu_fallback
        assert config.inference.device == p.device
        assert config.inference.beam_size == p.beam_size
    with pytest.raises(ValueError, match="Unknown"):
        profile("large")
    live = AppConfig.model_validate_json('{"streaming":{"enabled":true}}')
    with pytest.raises(ValueError, match="live"):
        profile_config(live, "small-gpu-strict")


def test_fingerprints_distinguish_cpu_gpu_but_are_stable():
    config = AppConfig()
    assert execution_fingerprint(config, "small-cpu") == execution_fingerprint(config, "small-cpu")
    assert execution_fingerprint(config, "small-cpu") != execution_fingerprint(
        config, "small-gpu-strict"
    )
    legacy = profile_config(profile_config(config, "small-gpu-strict"), "legacy-large-cpu")
    assert not legacy.faster_whisper.enabled


def test_runtime_selection_is_explicit_and_never_falls_back(tmp_path, monkeypatch):
    from persianasr.studio_launcher import select_runtime

    monkeypatch.delenv("PERSIANASR_PYTHON", raising=False)
    for name in (".venv312", ".venv-verify"):
        p = tmp_path / name / "Scripts/python.exe"
        p.parent.mkdir(parents=True)
        p.touch()
    ref, args = select_runtime(["--port", "9999"], tmp_path)
    assert ref == (tmp_path / ".venv-verify/Scripts/python.exe").resolve()
    gpu, args = select_runtime(["--profile", "small-gpu-strict", "--port", "9999"], tmp_path)
    assert gpu == (tmp_path / ".venv312/Scripts/python.exe").resolve()
    assert args[:2] == ["--port", "9999"]
    assert select_runtime(["--runtime", "reference", "--profile", "small-cpu"], tmp_path)[0] == ref
    monkeypatch.setenv("PERSIANASR_PYTHON", str(tmp_path / "absent.exe"))
    with pytest.raises(ValueError, match="does not exist"):
        select_runtime(["--profile", "small-gpu-strict"], tmp_path)
    with pytest.raises(ValueError, match="Unknown"):
        select_runtime(["--profile", "unknown"], tmp_path)


def test_launcher_dispatches_without_starting_reference_app(monkeypatch):
    from persianasr import studio_launcher as launcher

    target = Path(sys.executable).resolve().parent / "other.exe"
    monkeypatch.setattr(launcher.sys, "argv", ["launcher", "--profile", "turbo-gpu-strict"])
    monkeypatch.setattr(
        launcher,
        "select_runtime",
        lambda args, root: (target, ["--runtime", "accelerated", "--profile", "turbo-gpu-strict"]),
    )
    calls = []
    monkeypatch.setattr(
        launcher.subprocess,
        "Popen",
        lambda args, **kw: (calls.append(args) or SimpleNamespace(wait=lambda: 7)),
    )
    assert launcher.main() == 7
    assert calls[0][0] == str(target)
    assert calls[0][-1] == "turbo-gpu-strict"


def test_registry_profile_reuse_switch_and_quarantine():
    registry = ModelRegistry()
    created = []

    class Backend(MockBackend):
        fail_unload = False

        def unload(self):
            if self.fail_unload:
                raise RuntimeError("native cleanup failed")
            super().unload()

    def factory():
        item = Backend()
        created.append(item)
        return item

    registry.register("mock", factory, resource_group="accelerated")
    registry.configure("mock", factory, "gpu")
    first = registry.load("mock")
    registry.configure("mock", factory, "gpu")
    assert registry.load("mock") is first
    registry.configure("mock", factory, "cpu")
    assert not first.loaded
    second = registry.load("mock")
    assert second is not first and len(created) == 2
    second.fail_unload = True
    with pytest.raises(BackendError, match="unload"):
        registry.configure("mock", factory, "gpu")
    assert registry.list()[0]["failure"] == "unload_failed"
    with pytest.raises(BackendError, match="quarantined"):
        registry.configure("mock", factory, "cpu")
    second.fail_unload = False
    registry.unload("mock")


@pytest.fixture
def profile_state(tmp_path, monkeypatch):
    import persianasr.profiles as profiles

    def ready(config, key):
        return {
            **profile(key).model_dump(mode="json"),
            "available": True,
            "assets_present": True,
            "runtime_ready": True,
            "reason": None,
        }

    monkeypatch.setattr(profiles, "readiness", ready)
    # Empty manifests prove registration is lazy; no load/hash occurs on inventory.
    for size in ("small", "large-v3-turbo"):
        d = tmp_path / "models" / ("faster-whisper-" + size)
        d.mkdir(parents=True)
        (d / "persianasr-bundle.json").write_text("{}")
    config = AppConfig(file_model_root=tmp_path / "models")
    config = profile_config(config, "turbo-gpu-strict")
    state = StudioState(tmp_path / "store", config)
    try:
        yield state
    finally:
        state.close()


def test_inventory_both_canonical_models_and_explicit_default(profile_state):
    info = profile_state.info()
    assert {"faster-whisper/small", "faster-whisper/large-v3-turbo"} <= {
        m["id"] for m in info["models"]
    }
    assert all(not m["loaded"] for m in info["models"])
    assert info["default_file_profile"] == "turbo-gpu-strict"
    assert info["streaming"] == {"enabled": False}
    assert len(info["file_profiles"]) == 4


def test_unknown_unavailable_and_mismatched_profiles_never_substitute(profile_state):
    for key, backend in (("missing", "mock"), ("small-cpu", "mock")):
        with pytest.raises(StudioRequestError):
            profile_state.submit(io.BytesIO(b"x"), 1, backend, "short", profile_id=key)
    profile_state.file_profiles[0]["available"] = False
    with pytest.raises(StudioRequestError, match="unavailable"):
        profile_state.submit(
            io.BytesIO(b"x"), 1, "openai/whisper-large-v3", "short", profile_id="legacy-large-cpu"
        )
    assert not profile_state.jobs


def test_legacy_job_schema_draft_and_execution_sidecar(tmp_path, wav_factory):
    registry = ModelRegistry()
    registry.register("mock", MockBackend)
    state = StudioState(tmp_path / "store", AppConfig(), registry)
    try:
        source = wav_factory().read_bytes()
        key = state.submit(io.BytesIO(source), len(source), "mock", "short")
        state.pool.submit(lambda: None).result(timeout=5)
        job = state.get(key)
        assert job["status"] == "done"
        report = state.public_job(key)["execution"]
        assert report["requested"] is None and report["requested_backend"] == "mock"
        assert report["actual_model_id"] == job["result"]["model"]["id"]
        assert report["actual_device"] == job["result"]["processing"]["device"]
        assert report["fallback_occurred"] is False
        raw = (state.root / key / "status.json").read_bytes()
        assert "execution" not in json.loads(raw)
        StoredJob.model_validate_json(raw)
        state.save_draft(key, DraftWrite(text="edited", revision=0))
        # An old record without the optional sidecar still reads and preserves the draft.
        (state.root / key / "execution.json").unlink()
    finally:
        state.close()
    reopened = StudioState(tmp_path / "store", AppConfig(), registry)
    try:
        assert "execution" not in reopened.public_job(key)
        assert reopened.draft(key)["text"] == "edited"
        assert (reopened.root / key / "status.json").read_bytes() == raw
    finally:
        reopened.close()


@pytest.mark.parametrize("failure", ["initialization", "inference", None])
def test_profile_job_native_truth_and_strict_failure(
    profile_state, wav_factory, monkeypatch, failure
):
    from persianasr.backends import BackendOutput, accelerated
    from persianasr.schemas import ModelCapabilities, ModelInfo, Segment

    class Backend:
        def __init__(self, settings):
            self._model = SimpleNamespace(
                model=SimpleNamespace(device="cuda", compute_type="int8_float16")
            )

        def model_info(self):
            return ModelInfo(
                id="faster-whisper/large-v3-turbo", revision="test", runtime="test-native"
            )

        def capabilities(self):
            return ModelCapabilities(
                devices=("cpu", "cuda"), segment_timestamps=True, decoding_options=("beam_size",)
            )

        def load(self):
            if failure == "initialization":
                raise RuntimeError("load failed")

        def unload(self):
            pass

        def transcribe(self, audio, config):
            assert config.device == "cuda" and config.beam_size == 5
            if failure == "inference":
                raise RuntimeError("decode failed")
            return BackendOutput(
                raw_text="hello",
                device="cuda",
                precision="int8_float16",
                segments=(Segment(start=0, end=0.1, raw_text="hello", display_text="hello"),),
            )

    monkeypatch.setattr(accelerated, "FasterWhisperBackend", Backend)
    source = wav_factory().read_bytes()
    key = profile_state.submit(
        io.BytesIO(source),
        len(source),
        "faster-whisper/large-v3-turbo",
        "short",
        profile_id="turbo-gpu-strict",
    )
    profile_state.pool.submit(lambda: None).result(timeout=5)
    job = profile_state.public_job(key)
    assert job["execution"]["requested"]["id"] == "turbo-gpu-strict"
    if failure:
        assert job["status"] == "failed" and job["result"] is None
        assert job["execution"]["failure_stage"] == failure
    else:
        assert job["status"] == "done" and len(job["result"]["segments"]) == 1
        assert job["execution"]["actual_device"] == "cuda"
        assert job["execution"]["actual_compute_type"] == "int8_float16"
        assert job["execution"]["fallback_occurred"] is False
        assert set(job["files"]) == {"txt", "json", "srt"}


def test_missing_gpu_is_not_reported_ready(monkeypatch):
    import persianasr.profiles as profiles
    from persianasr.backends import accelerated

    monkeypatch.setattr(
        profiles.metadata,
        "version",
        lambda name: {
            "pydantic": "2.12.3",
            "numpy": "1.26.4",
            "scipy": "1.13.1",
            "faster-whisper": "1.2.1",
            "ctranslate2": "4.6.2",
        }[name],
    )
    monkeypatch.setitem(sys.modules, "ctranslate2", SimpleNamespace())
    monkeypatch.setattr(
        accelerated,
        "select_device",
        lambda *args: ((_ for _ in ()).throw(BackendError("CUDA unavailable"))),
    )
    info = profiles.readiness(AppConfig(), "small-gpu-strict")
    assert not info["runtime_ready"] and not info["available"]


def test_direct_cli_rejects_invalid_profile_without_starting_server(capsys):
    from persianasr.cli import main

    assert main(["studio", "--profile", "not-a-profile"]) != 0
    assert "Unknown file execution profile" in capsys.readouterr().err


def test_runtime_dispatch_waits_for_child_cleanup_after_ctrl_c(monkeypatch):
    from persianasr import studio_launcher as launcher

    target = Path(sys.executable).resolve().parent / "other.exe"
    monkeypatch.setattr(launcher.sys, "argv", ["launcher"])
    monkeypatch.setattr(launcher, "select_runtime", lambda args, root: (target, []))
    calls = []

    def wait():
        calls.append(True)
        if len(calls) == 1:
            raise KeyboardInterrupt
        return 0

    monkeypatch.setattr(launcher.subprocess, "Popen", lambda *a, **kw: SimpleNamespace(wait=wait))
    assert launcher.main() == 0
    assert len(calls) == 2


def test_inventory_marks_quarantined_model_profiles_unavailable(profile_state):
    entry = profile_state.registry._entries["faster-whisper/small"]
    entry.failure = "initialization_failed"
    profiles = profile_state.info()["file_profiles"]
    assert all(not p["available"] for p in profiles if p["model_id"] == "faster-whisper/small")
    assert next(p for p in profiles if p["id"] == "turbo-gpu-strict")["available"]
    with pytest.raises(StudioRequestError, match="unavailable"):
        profile_state.submit(
            io.BytesIO(b"x"), 1, "faster-whisper/small", "short", profile_id="small-cpu"
        )
    entry.failure = None


def test_a2_live_opt_in_preserves_file_resolution_and_requires_explicit_profile():
    from persianasr.profiles import live_profile_config

    config = live_profile_config(AppConfig(), "turbo-gpu-strict")
    assert config.file_profiles_enabled and config.streaming.enabled
    assert config.streaming.defer_on_boundary
    assert config.streaming.backend == "faster-whisper/large-v3-turbo"
    assert not config.faster_whisper.allow_cpu_fallback
    file_view = config.model_copy(update={"streaming": AppConfig().streaming})
    assert profile_config(file_view, "small-cpu").faster_whisper.device == "cpu"
    with pytest.raises(ValueError, match="accelerated"):
        live_profile_config(AppConfig(), "legacy-large-cpu")
    from persianasr.cli import main

    assert main(["studio", "--live"]) != 0
