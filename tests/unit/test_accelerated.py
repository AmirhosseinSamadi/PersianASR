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
            model=SimpleNamespace(unload_model=lambda: unloaded.append(kwargs["device"])),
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
    assert bool(first.warnings) == bool(failure)
    assert all(row["local_files_only"] and row["num_workers"] == 1 for row in created)
    backend.unload()
    assert unloaded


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
