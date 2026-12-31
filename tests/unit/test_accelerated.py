"""Hardware-free tests: ordinary CI never imports CUDA or fetches checkpoints."""

import hashlib
import json
import sys
from types import SimpleNamespace

import pytest

from persianasr.backends.accelerated import (
    FILES,
    FasterWhisperBackend,
    bundle_manifest,
    matches_compute_type,
    select_device,
)
from persianasr.config import FasterWhisperConfig, InferenceConfig
from persianasr.errors import BackendError
from persianasr.registry import ModelRegistry


@pytest.fixture
def cuda_libraries(monkeypatch):
    monkeypatch.setattr("persianasr.backends.accelerated.check_cuda_libraries", lambda: None)


@pytest.fixture(autouse=True)
def isolated_native_libraries(cuda_libraries):
    pass


@pytest.fixture
def bundle(tmp_path):
    hashes = {}
    for name in FILES:
        (tmp_path / name).write_bytes(b"test fixture")
        hashes[name] = hashlib.sha256(b"test fixture").hexdigest()
    (tmp_path / "persianasr-bundle.json").write_text(
        json.dumps(
            {
                "schema_version": "ct2-bundle-1.0",
                "model_size": "small",
                "revision": "a" * 40,
                "files": hashes,
            }
        )
    )
    return tmp_path


def ct2(count=1, mismatch=False):
    def types(device, index=0):
        if mismatch and device == "cuda":
            raise RuntimeError("cuDNN mismatch")
        return {"int8_float16", "float16"} if device == "cuda" else {"int8", "float32"}

    return SimpleNamespace(get_cuda_device_count=lambda: count, get_supported_compute_types=types)


@pytest.mark.parametrize("runtime", [ct2(0), ct2(mismatch=True)])
def test_unavailable_and_library_mismatch(runtime):
    assert select_device(FasterWhisperConfig(), runtime)[:2] == ("cpu", "int8")
    with pytest.raises(BackendError, match="CUDA"):
        select_device(FasterWhisperConfig(allow_cpu_fallback=False), runtime)


def test_precision_selection():
    assert select_device(FasterWhisperConfig(), ct2()) == ("cuda", "int8_float16", ())
    with pytest.raises(BackendError, match="CPU compute"):
        select_device(FasterWhisperConfig(device="cpu", compute_type="float16"), ct2())


@pytest.mark.parametrize(
    ("device", "requested", "actual", "matches"),
    [
        ("cpu", "int8", "int8_float32", True),
        ("cpu", "int8", "int8", True),
        ("cpu", "float32", "float32", True),
        ("cpu", "float32", "int8_float32", False),
        ("cpu", "int8", "float32", False),
        ("cpu", "int8", "int8_float16", False),
        ("cuda", "int8_float16", "int8_float16", True),
        ("cuda", "int8_float16", "int8_float32", False),
        ("cuda", "int8", "int8_float32", False),
    ],
)
def test_runtime_compute_compatibility_is_narrow(device, requested, actual, matches):
    assert matches_compute_type(device, requested, actual) is matches


@pytest.mark.parametrize("device", ["cpu", "cuda"])
def test_explicit_types_must_be_supported(device):
    selected = "float32" if device == "cpu" else "float16"
    settings = FasterWhisperConfig(device=device, compute_type=selected, allow_cpu_fallback=False)
    assert select_device(settings, ct2()) == (device, selected, ())
    # Each type is supported by the other device only in the injected runtime.
    invalid = "float16" if device == "cpu" else "float32"
    with pytest.raises(BackendError, match=device.upper()):
        select_device(settings.model_copy(update={"compute_type": invalid}), ct2())


def test_bundle_tamper_and_identity(bundle):
    assert bundle_manifest(bundle)["model_size"] == "small"
    (bundle / "model.bin").write_bytes(b"changed")
    with pytest.raises(BackendError, match="digest"):
        bundle_manifest(bundle)


@pytest.mark.parametrize("failure", ["load", "out of memory", None])
def test_load_reuse_and_recovery(bundle, monkeypatch, wav_factory, failure):
    from persianasr.audio import decode

    created, unloaded = [], []

    def factory(path, **kwargs):
        created.append(kwargs)
        if failure == "load" and kwargs["device"] == "cuda":
            raise RuntimeError("DLL error")

        def transcribe(*a, **kw):
            assert kw["language"] == "fa" and kw["condition_on_previous_text"] is False
            if failure == "out of memory" and kwargs["device"] == "cuda":
                raise RuntimeError("CUDA out of memory")
            return iter([SimpleNamespace(start=0.0, end=0.1, text=" سلام", words=[])]), None

        return SimpleNamespace(
            transcribe=transcribe,
            model=SimpleNamespace(
                device=kwargs["device"],
                compute_type="int8_float32" if kwargs["device"] == "cpu" else "int8_float16",
                unload_model=lambda: unloaded.append(kwargs["device"]),
            ),
        )

    monkeypatch.setitem(sys.modules, "ctranslate2", ct2())
    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=factory))
    backend = FasterWhisperBackend(FasterWhisperConfig(model_directory=bundle))
    backend.load()
    audio = decode(wav_factory())
    first = backend.transcribe(audio, InferenceConfig())
    backend.load()
    second = backend.transcribe(audio, InferenceConfig())
    assert first.raw_text == second.raw_text == " سلام"
    assert len(created) == (2 if failure else 1)
    assert first.device == ("cpu" if failure else "cuda")
    assert first.precision == ("int8_float32" if failure else "int8_float16")
    assert bool(first.warnings) == bool(failure)
    assert all(row["local_files_only"] and row["num_workers"] == 1 for row in created)
    backend.unload()
    assert unloaded == (["cuda", "cpu"] if failure == "out of memory" else [first.device])


def test_cuda_fallback_fails_when_cpu_int8_unsupported(bundle, monkeypatch, wav_factory):
    from persianasr.audio import decode

    calls = []

    def factory(path, **opts):
        assert opts["device"] == "cuda"
        calls.append("load")

        def inference(*a, **k):
            raise RuntimeError("controlled CUDA inference failure")

        return SimpleNamespace(
            transcribe=inference,
            model=SimpleNamespace(unload_model=lambda: calls.append("unload")),
        )

    runtime = ct2()
    runtime.get_supported_compute_types = (
        lambda device, index=0: {"int8_float16"} if device == "cuda" else {"float32"}
    )
    monkeypatch.setitem(sys.modules, "ctranslate2", runtime)
    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=factory))
    backend = FasterWhisperBackend(FasterWhisperConfig(model_directory=bundle))
    backend.load()
    with pytest.raises(BackendError, match="CPU recovery failed") as error:
        backend.transcribe(decode(wav_factory()), InferenceConfig())
    assert str(error.value.__cause__) == "Unsupported CPU compute type"
    assert calls == ["load", "unload"] and backend._model is None


@pytest.mark.parametrize(
    ("device", "requested", "actual"),
    [("cpu", "int8", "float32"), ("cuda", "int8_float16", "int8_float32")],
)
def test_strict_native_compute_mismatch_unloads(bundle, monkeypatch, device, requested, actual):
    unloaded = []
    model = SimpleNamespace(
        device=device, compute_type=actual, unload_model=lambda: unloaded.append(device)
    )
    monkeypatch.setitem(sys.modules, "ctranslate2", ct2())
    monkeypatch.setitem(
        sys.modules,
        "faster_whisper",
        SimpleNamespace(WhisperModel=lambda *a, **k: SimpleNamespace(model=model)),
    )
    backend = FasterWhisperBackend(
        FasterWhisperConfig(
            model_directory=bundle,
            device=device,
            compute_type=requested,
            allow_cpu_fallback=False,
        )
    )
    with pytest.raises(BackendError, match="initialization failed") as error:
        backend.load()
    assert str(error.value.__cause__) == "Native execution differs from requested device/compute"
    assert unloaded == [device] and backend._model is None


@pytest.mark.parametrize("mode", ["short", "long"])
@pytest.mark.parametrize("admitted", [True, False])
def test_studio_keeps_cpu_request_and_effective_type_separate(
    bundle, monkeypatch, wav_factory, mode, admitted
):
    from io import BytesIO

    from persianasr import meeting_resources, profiles
    from persianasr.config import AppConfig, LongAudioConfig
    from persianasr.profiles import profile_config
    from persianasr.studio import StudioState

    local_bundle = bundle / "models/faster-whisper-small"
    local_bundle.mkdir(parents=True)
    for name in (*FILES, "persianasr-bundle.json"):
        (local_bundle / name).write_bytes((bundle / name).read_bytes())
    config = profile_config(
        AppConfig(
            file_model_root=local_bundle.parent, long_audio=LongAudioConfig(chunk_seconds=1.0)
        ),
        "small-cpu",
    )
    lifecycle = []

    def factory(path, **opts):
        assert (opts["device"], opts["compute_type"]) == ("cpu", "int8")
        lifecycle.append("load")
        return SimpleNamespace(
            model=SimpleNamespace(
                device="cpu",
                compute_type="int8_float32",
                unload_model=lambda: lifecycle.append("unload"),
            ),
            transcribe=lambda *a, **k: (
                iter([SimpleNamespace(start=0.1, end=0.4, text=" متن", words=[])]),
                None,
            ),
        )

    monkeypatch.setitem(sys.modules, "ctranslate2", ct2())
    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=factory))
    # Keep the simulated runtime independent of host load and out-of-process CUDA probes.
    free = (5 if admitted else 3) * 1024**3
    monkeypatch.setattr(meeting_resources, "available_ram", lambda: free)
    monkeypatch.setattr(meeting_resources, "system_commit", lambda: (0, 5 * 1024**3))
    monkeypatch.setattr(
        profiles,
        "studio_readiness",
        lambda cfg, **kw: [profiles.readiness(cfg, key) for key in profiles.PROFILES],
    )
    if not admitted and sys.platform != "win32":
        pytest.skip("Windows Small CPU preflight only")
    state = StudioState(bundle / "jobs", config)
    try:
        # Published dependency requirements are separate from CI's injected runtime.
        next(p for p in state.file_profiles if p["id"] == "small-cpu")["available"] = True
        data = wav_factory(frames=32000).read_bytes()
        job = state.submit(
            BytesIO(data), len(data), "faster-whisper/small", mode, profile_id="small-cpu"
        )
        state.pool.submit(lambda: None).result(timeout=10)
        row = state.public_job(job)
        if not admitted:
            assert row["status"] == "failed" and "Insufficient RAM" in row["error"]
            assert not lifecycle and not row["files"]
            assert row["execution"]["failure_stage"] == "initialization"
            return
        assert row["status"] == "done", row["error"]
        assert row["execution"]["requested"]["compute_type"] == "int8"
        assert row["execution"]["actual_compute_type"] == "int8_float32"
        assert row["execution"]["actual_device"] == "cpu"
        assert row["execution"]["fallback_occurred"] is False
        assert row["total_chunks"] == (2 if mode == "long" else 1)
        if mode == "long":
            assert row["checkpoints"]["durable_chunks"] == 2
            assert [r["start"] for r in row["transcript"]["regions"]] == [0.1, 1.1]
            assert {r["compute_type"] for r in row["execution"]["chunks"]} == {"int8_float32"}
    finally:
        state.close()
    assert lifecycle == ["load", "unload"]


def test_resource_group_switching():
    from persianasr.backends.mock import MockBackend

    class Backend(MockBackend):
        def __init__(self, name):
            self.name = name

        def model_info(self):
            return super().model_info().model_copy(update={"id": self.name})

    registry = ModelRegistry(2)
    for name in ("base", "small"):
        registry.register(name, lambda n=name: Backend(n), resource_group="gpu")
    with registry.lease("base"):
        assert registry.list()[0]["loaded"]
    with registry.lease("small"):
        assert not registry.list()[0]["loaded"]
        assert registry.list()[1]["loaded"]


def test_resource_group_serializes_switch_during_active_inference():
    from threading import Event, Thread

    from persianasr.backends.mock import MockBackend

    first_entered, release, second_started, second_entered = Event(), Event(), Event(), Event()
    registry = ModelRegistry(2)

    class Backend(MockBackend):
        def __init__(self, name):
            super().__init__()
            self.name = name

        def model_info(self):
            return super().model_info().model_copy(update={"id": self.name})

    for name in ("a", "b"):
        registry.register(name, lambda n=name: Backend(n), resource_group="gpu")

    def first():
        with registry.lease("a"):
            first_entered.set()
            release.wait(3)

    def second():
        second_started.set()
        with registry.lease("b"):
            second_entered.set()

    a, b = Thread(target=first), Thread(target=second)
    a.start()
    try:
        assert first_entered.wait(1)
        b.start()
        assert second_started.wait(1)
        assert not second_entered.wait(0.05)
        assert [m["loaded"] for m in registry.list()] == [True, False]
    finally:
        release.set()
        a.join(2)
        if b.ident:
            b.join(2)
    assert second_entered.is_set()
    assert [m["loaded"] for m in registry.list()] == [False, True]
    registry.unload("b")


def test_missing_secondary_cuda_library_falls_back_before_model_construction(monkeypatch):
    def missing():
        raise BackendError("missing graph DLL")

    monkeypatch.setattr("persianasr.backends.accelerated.check_cuda_libraries", missing)
    assert select_device(FasterWhisperConfig(), ct2())[:2] == ("cpu", "int8")
    with pytest.raises(BackendError, match="CUDA"):
        select_device(FasterWhisperConfig(allow_cpu_fallback=False), ct2())
