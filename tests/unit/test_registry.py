from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest

from persianasr.backends import validate_capabilities
from persianasr.backends.mock import MockBackend
from persianasr.config import InferenceConfig
from persianasr.errors import BackendError, CapabilityError
from persianasr.registry import ModelRegistry, default_registry


def test_lazy_duplicate_unknown_and_unavailable():
    registry = default_registry()
    assert all(not entry["loaded"] for entry in registry.list())
    with pytest.raises(BackendError):
        registry.load("missing")
    with pytest.raises(BackendError, match="unavailable"):
        registry.load("BuzzASR/persian")
    with pytest.raises(BackendError):
        registry.register("mock", MockBackend)
    first = registry.load("mock")
    assert registry.load("mock") is first
    registry.unload("mock")
    assert not first.loaded
    assert registry.load("mock") is not first


@pytest.mark.parametrize(
    "settings",
    [
        {"language": "en"},
        {"device": "cuda"},
        {"timestamps": "word"},
        {"vad": True},
        {"diarization": True},
        {"beam_size": 2},
    ],
)
def test_capability_errors(settings):
    with pytest.raises(CapabilityError):
        validate_capabilities(MockBackend().capabilities(), InferenceConfig(**settings))


def test_load_failure_cleanup_and_retry():
    class Broken(MockBackend):
        def load(self):
            self.loaded = True
            raise RuntimeError("failed")

    instance = Broken()
    registry = ModelRegistry()
    registry.register("mock", lambda: instance)
    with pytest.raises(BackendError, match="initialization"):
        registry.load("mock")
    assert not instance.loaded
    with pytest.raises(BackendError, match="quarantined"):
        registry.load("mock")
    registry.unload("mock")
    assert registry.list()[0]["failure"] is None


def test_unload_failure_retains_instance():
    class Broken(MockBackend):
        fail = True

        def unload(self):
            if self.fail:
                raise RuntimeError("failed")
            super().unload()

    instance = Broken()
    registry = ModelRegistry()
    registry.register("mock", lambda: instance)
    registry.load("mock")
    with pytest.raises(BackendError, match="unload"):
        registry.unload("mock")
    assert registry.list()[0]["loaded"]
    with pytest.raises(BackendError, match="quarantined"):
        registry.load("mock")
    instance.fail = False
    registry.unload("mock")
    assert not registry.list()[0]["loaded"]


def test_factory_failure():
    def fail():
        raise RuntimeError("factory failed")

    registry = ModelRegistry()
    registry.register("bad", fail)
    with pytest.raises(BackendError):
        registry.load("bad")


def test_concurrent_load_returns_same_instance():
    registry = default_registry()
    with ThreadPoolExecutor(max_workers=4) as pool:
        instances = list(pool.map(lambda _: registry.load("mock"), range(8)))
    assert all(instance is instances[0] for instance in instances)


def test_unload_waits_for_active_lease():
    registry = default_registry()
    entered, release, unloading = Event(), Event(), Event()

    def inference():
        with registry.lease("mock") as backend:
            entered.set()
            assert release.wait(3)
            assert backend.loaded

    def unload():
        unloading.set()
        registry.unload("mock")

    with ThreadPoolExecutor(max_workers=2) as pool:
        active = pool.submit(inference)
        assert entered.wait(3)
        pending = pool.submit(unload)
        assert unloading.wait(3)
        assert not pending.done()
        release.set()
        active.result(timeout=3)
        pending.result(timeout=3)
    assert not registry.list()[0]["loaded"]
