"""B1 automatic routing, early rejection and backward-compatible persistence."""

import io
import json
from pathlib import Path

import pytest

from persianasr.backends.mock import MockBackend
from persianasr.config import AppConfig, AudioLimits, LongAudioConfig
from persianasr.file_routing import FileRouting
from persianasr.pipeline.long_audio import LongAudioResult
from persianasr.registry import ModelRegistry
from persianasr.studio import StudioState
from persianasr.studio_storage import StoredJob, StudioLimits, StudioRequestError


@pytest.fixture
def state_factory(tmp_path):
    states = []

    def create(config=None, limits=None):
        registry = ModelRegistry()
        registry.register("mock", MockBackend)
        state = StudioState(
            tmp_path / str(len(states)), config or AppConfig(), registry, limits=limits
        )
        states.append(state)
        return state

    yield create
    for state in states:
        state.close()


def submit(state, path, mode="auto"):
    data = path.read_bytes()
    key = state.submit(io.BytesIO(data), len(data), "mock", mode)
    state.pool.submit(lambda: None).result(timeout=10)
    return state.public_job(key)


@pytest.mark.parametrize(
    "seconds,route,chunks", [(29.9, "short", 1), (30.0, "short", 1), (30.1, "long", 2)]
)
def test_auto_threshold_preserves_legacy_storage(
    state_factory, wav_factory, seconds, route, chunks
):
    state = state_factory()
    job = submit(state, wav_factory(frames=round(seconds * 16000)))
    assert job["status"] == "done"
    assert job["mode"] == job["routing"]["resolved_mode"] == route
    assert job["routing"]["requested_mode"] == "auto"
    assert job["routing"]["frames"] == round(seconds * 16000)
    assert job["completed_chunks"] == job["total_chunks"] == chunks
    raw = state.store.path(job["id"], "status.json").read_bytes()
    assert "routing" not in json.loads(raw)
    assert StoredJob.model_validate_json(raw).mode == route
    if route == "long":
        result = LongAudioResult.model_validate_json(state.export(job["id"], "chunks"))
        cursor = 0
        for chunk in result.chunks:
            assert chunk.start_frame == cursor
            cursor = chunk.end_frame
        assert cursor == result.result.audio.frames == round(seconds * 16000)
        assert result.result.segments[1].start == 20
        assert result.result.segments[-1].end == seconds
    assert {"txt", "json", "srt"} <= set(job["files"])


@pytest.mark.parametrize("mode,seconds,route", [("short", 29.9, "short"), ("long", 1.0, "long")])
def test_explicit_legacy_modes(state_factory, wav_factory, mode, seconds, route):
    state = state_factory()
    job = submit(state, wav_factory(frames=round(seconds * 16000)), mode)
    assert job["status"] == "done" and job["mode"] == route
    assert job["routing"]["requested_mode"] == mode


@pytest.mark.parametrize("kind", ["short", "duration", "chunks", "corrupt"])
def test_invalid_audio_never_loads_model(state_factory, wav_factory, kind):
    config = (
        AppConfig(audio=AudioLimits(max_duration_seconds=30)) if kind == "duration" else AppConfig()
    )
    if kind == "chunks":
        config = AppConfig(long_audio=LongAudioConfig(chunk_seconds=20, max_chunks=1))
    state = state_factory(config)
    mode = "short" if kind == "short" else "auto"
    path = wav_factory(frames=31 * 16000)
    if kind == "corrupt":
        path.write_bytes(b"not PCM WAV")
    job = submit(state, path, mode)
    assert job["status"] == "failed" and job["result"] is None
    assert not any(m["loaded"] for m in state.registry.list())
    if kind == "short":
        assert "30 seconds" in job["error"]
    if kind == "duration":
        assert "duration limit" in job["error"]
    if kind == "chunks":
        assert "max_chunks" in job["error"]


def test_recording_budget_uses_storage_headroom_and_history_limit(state_factory):
    state = state_factory(limits=StudioLimits(max_storage_bytes=100_000, max_record_bytes=1000))
    info = state.info()
    assert info["default_mode"] == "auto"
    budget = info["recording"]
    assert budget["max_bytes"] == 100_000 - info["storage"]["used_bytes"] - 8000
    assert budget["max_seconds"] == 3600
    assert budget["available"]
    state.store.limits = StudioLimits(max_storage_bytes=1000, max_record_bytes=1000)
    assert state.info()["recording"]["max_bytes"] == 0
    assert not state.info()["recording"]["available"]


def test_upload_bytes_still_rejected_before_job_creation(state_factory):
    state = state_factory(AppConfig(audio=AudioLimits(max_bytes=64)))
    with pytest.raises(StudioRequestError) as error:
        state.submit(io.BytesIO(b"x" * 65), 65, "mock")
    assert error.value.status == 413 and not state.jobs
    assert not state.registry.list()[0]["loaded"]


def test_old_completed_job_without_routing_metadata_still_reopens(state_factory, wav_factory):
    state = state_factory()
    job = submit(state, wav_factory())
    for name in ("routing.json", "routing-request.json"):
        state.store.path(job["id"], name).unlink()
    assert "routing" not in state.public_job(job["id"])
    assert state.get(job["id"])["mode"] == "short"
    with pytest.raises(ValueError):
        FileRouting(requested_mode="automatic")


@pytest.mark.parametrize("persistent", [False, True])
def test_windows_atomic_replacement_retries_are_bounded_and_preserve_old_data(
    tmp_path, monkeypatch, persistent
):
    from persianasr import studio_storage

    store = studio_storage.StudioStore(tmp_path / "store", StudioLimits())
    target = store.root / "note.json"
    store.write(target, {"old": True})
    original = Path.replace
    calls = []

    def replace(path, destination):
        calls.append(True)
        if persistent or len(calls) == 1:
            error = PermissionError("Windows sharing/access failure")
            error.winerror = 5
            raise error
        return original(path, destination)

    monkeypatch.setattr(Path, "replace", replace)
    monkeypatch.setattr(studio_storage, "sleep", lambda value: None)
    try:
        if persistent:
            with pytest.raises(PermissionError):
                store.write(target, {"new": True})
            assert len(calls) == 5 and json.loads(target.read_text()) == {"old": True}
        else:
            store.write(target, {"new": True})
            assert len(calls) == 2 and json.loads(target.read_text()) == {"new": True}
    finally:
        store.close()


def test_atomic_retry_rechecks_symlink_guard(tmp_path, monkeypatch):
    from persianasr import studio_storage

    store = studio_storage.StudioStore(tmp_path / "store", StudioLimits())
    target = store.root / "note.json"
    store.write(target, {"old": True})
    changed = []

    def replace(*args):
        changed.append(True)
        error = PermissionError("sharing failure")
        error.winerror = 32
        raise error

    monkeypatch.setattr(Path, "replace", replace)
    monkeypatch.setattr(studio_storage, "linked", lambda path: bool(changed))
    monkeypatch.setattr(studio_storage, "sleep", lambda value: None)
    try:
        with pytest.raises(StudioRequestError, match="Symlinked"):
            store.write(target, {"new": True})
        assert len(changed) == 1 and json.loads(target.read_text()) == {"old": True}
    finally:
        store.close()


def test_auto_long_cancel_stops_after_active_chunk_without_success_artifacts(
    state_factory, wav_factory
):
    from threading import Event

    started, release = Event(), Event()
    calls = []

    class Blocking(MockBackend):
        def transcribe(self, audio, config):
            calls.append(audio.metadata.frames)
            started.set()
            release.wait(5)
            return super().transcribe(audio, config)

    state = state_factory()
    state.registry = ModelRegistry()
    state.registry.register("mock", Blocking)
    body = wav_factory(frames=31 * 16000).read_bytes()
    key = state.submit(io.BytesIO(body), len(body), "mock", "auto")
    try:
        assert started.wait(3)
        assert state.public_job(key)["routing"]["resolved_mode"] == "long"
        assert state.get(key)["total_chunks"] == 2
        assert state.cancel(key)["status"] == "cancelling"
    finally:
        release.set()
    state.pool.submit(lambda: None).result(timeout=5)
    assert state.get(key)["status"] == "cancelled"
    assert len(calls) == 1 and calls[0] == 20 * 16000
    assert state.get(key)["result"] is None and not state.get(key)["files"]


@pytest.mark.parametrize("kind", ["short", "duration", "chunks"])
def test_profile_validation_precedes_native_configuration(
    state_factory, wav_factory, monkeypatch, kind
):
    import persianasr.profiles as profiles

    monkeypatch.setattr(
        profiles,
        "readiness",
        lambda config, key: {**profiles.profile(key).model_dump(mode="json"), "available": True},
    )
    config = AppConfig(
        file_profiles_enabled=True,
        default_file_profile="turbo-gpu-strict",
        audio=AudioLimits(max_duration_seconds=30 if kind == "duration" else 3600),
        long_audio=LongAudioConfig(max_chunks=1 if kind == "chunks" else 180),
    )
    state = state_factory(config)
    model = "faster-whisper/large-v3-turbo"
    state.registry.register(model, MockBackend, resource_group="accelerated")
    state.models = state.registry.list()
    configured = []
    monkeypatch.setattr(state.registry, "configure", lambda *args: configured.append(True))
    body = wav_factory(frames=31 * 16000).read_bytes()
    key = state.submit(
        io.BytesIO(body),
        len(body),
        model,
        "short" if kind == "short" else "auto",
        profile_id="turbo-gpu-strict",
    )
    state.pool.submit(lambda: None).result(timeout=5)
    assert state.get(key)["status"] == "failed" and not configured
    assert state.public_job(key)["execution"]["failure_code"] in ("AudioError", "ValueError")
    assert all(not m["loaded"] for m in state.registry.list())
