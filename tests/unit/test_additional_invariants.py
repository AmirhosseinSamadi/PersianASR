from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from pydantic import ValidationError

from persianasr.backends.mock import MockBackend
from persianasr.errors import BackendError
from persianasr.registry import ModelRegistry, default_registry
from persianasr.schemas import ModelInfo, Segment


def test_copied_invalid_segment_is_revalidated():
    segment = Segment(start=0.0, end=1.0, raw_text="", display_text="")
    invalid = segment.model_copy(update={"start": -1.0})
    with pytest.raises(ValidationError):
        Segment.model_validate(invalid)


def test_model_identity_is_not_silently_substituted():
    registry = ModelRegistry()
    registry.register("different", MockBackend)
    with pytest.raises(BackendError, match="initialization"):
        registry.load("different")


def test_failed_initialization_and_cleanup_retains_retryable_instance():
    class Broken(MockBackend):
        fail_cleanup = True

        def load(self):
            raise RuntimeError("failed to load")

        def unload(self):
            if self.fail_cleanup:
                raise RuntimeError("failed to unload")
            super().unload()

    instance = Broken()
    registry = ModelRegistry()
    registry.register("mock", lambda: instance)
    with pytest.raises(BackendError):
        registry.load("mock")
    assert registry.list()[0]["loaded"]
    assert registry.list()[0]["failure"] == "initialization_failed"
    instance.fail_cleanup = False
    registry.unload("mock")
    assert not registry.list()[0]["loaded"]


def test_global_limit_applies_across_different_backends():
    class Other(MockBackend):
        def model_info(self):
            return ModelInfo(id="other", revision="v1", runtime="test", simulated=True)

    registry = default_registry()
    registry.register("other", Other)
    first_entered, release, second_waiting, second_entered = Event(), Event(), Event(), Event()

    def first():
        with registry.lease("mock"):
            first_entered.set()
            assert release.wait(3)

    def second():
        second_waiting.set()
        with registry.lease("other"):
            second_entered.set()

    with ThreadPoolExecutor(max_workers=2) as pool:
        first_job = pool.submit(first)
        assert first_entered.wait(3)
        second_job = pool.submit(second)
        assert second_waiting.wait(3)
        assert not second_entered.is_set()
        release.set()
        first_job.result(timeout=3)
        second_job.result(timeout=3)
    assert second_entered.is_set()
