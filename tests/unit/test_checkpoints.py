"""B3 deterministic commit/retry fault boundaries; no native model is loaded."""

import io
import wave
from pathlib import Path
from threading import Event, get_ident

import pytest

from persianasr.backends import BackendOutput
from persianasr.backends.mock import MockBackend
from persianasr.checkpoints import (
    DIRECTORY,
    PartialResult,
    manifest,
    scan,
)
from persianasr.config import AppConfig
from persianasr.errors import BackendError
from persianasr.registry import ModelRegistry
from persianasr.schemas import ModelCapabilities, ModelInfo
from persianasr.studio import StudioState
from persianasr.studio_checkpoints import partial
from persianasr.studio_storage import StudioRequestError
from persianasr.transcript import Candidate


@pytest.fixture
def harness(tmp_path):
    states = []
    control = {
        "fail": None,
        "revision": "stable-v1",
        "partial": False,
        "calls": [],
        "threads": [],
        "block": None,
    }
    entered, release = Event(), Event()

    class Controlled(MockBackend):
        def model_info(self):
            return ModelInfo(
                id="mock", revision=control["revision"], runtime="simulation", simulated=True
            )

        def capabilities(self):
            return ModelCapabilities(devices=("cpu", "cuda"), segment_timestamps=True)

        def load(self):
            if control.get("load_fail"):
                raise BackendError("controlled initialization failure")
            super().load()
            control["threads"].append(("load", get_ident()))

        def unload(self):
            super().unload()
            control["threads"].append(("unload", get_ident()))

        def transcribe(self, audio, config):
            code = int.from_bytes(audio.pcm[:2], "little")
            control["calls"].append(code)
            if code == control["block"]:
                entered.set()
                assert release.wait(5)
            if code == control["fail"]:
                raise BackendError("controlled chunk inference failure")
            text = {100: "ابتدا", 200: "متن میانه", 300: "پایان"}[code]
            bad = control["partial"] and code == 200
            return BackendOutput(
                raw_text=text,
                alignment_candidates=(
                    Candidate.capture(
                        text, None if bad else 0.0, None if bad else audio.metadata.duration_seconds
                    ),
                ),
                device=config.device,
                precision="int8_float16" if config.device == "cuda" else "not-applicable",
            )

    def create(root=None, config=None, limits=None):
        registry = ModelRegistry()
        registry.register("mock", Controlled)
        state = StudioState(
            root or tmp_path / str(len(states)), config or AppConfig(), registry, limits=limits
        )
        states.append(state)
        return state

    path = tmp_path / "three.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        for value, seconds in ((100, 20), (200, 20), (300, 5)):
            w.writeframes(value.to_bytes(2, "little") * (seconds * 16000))
    yield create, control, path, entered, release
    release.set()
    for s in states:
        s.close()


def submit(state, path):
    body = path.read_bytes()
    key = state.submit(io.BytesIO(body), len(body), "mock")
    finish(state)
    return key


def finish(state):
    state.pool.submit(lambda: None).result(timeout=10)


def checkpoint_path(state, key, index):
    return state.store.path(key, DIRECTORY, f"chunk-{index:05d}.json")


def test_success_commits_source_results_regions_and_durable_progress(harness):
    create, control, path, *_ = harness
    state = create()
    key = submit(state, path)
    job = state.public_job(key)
    assert (
        job["status"] == "done"
        and job["completed_chunks"] == 3
        and job["checkpoints"]["durable_chunks"] == 3
    )
    header = manifest(state.store, key)
    entries, invalid, temp = scan(state.store, key, header)
    assert len(entries) == 3 and not invalid and not temp and control["calls"] == [100, 200, 300]
    assert [e.payload.chunk.start_frame for e in entries.values()] == [0, 320000, 640000]
    assert all(
        e.payload.transcript.raw_text == e.payload.chunk.local_result.raw_text
        for e in entries.values()
    )
    with pytest.raises(StudioRequestError):
        partial(state, key)


def test_inference_failure_restart_retry_reuses_only_committed_chunks(harness):
    create, control, path, *_ = harness
    state = create()
    control["fail"] = 200
    key = submit(state, path)
    assert state.get(key)["status"] == "failed" and state.get(key)["result"] is None
    assert "chunk 2; 1/3 durable checkpoints retained" in state.get(key)["error"]
    p = partial(state, key)
    assert not p.complete and len(p.chunks) == 1 and [r.index for r in p.missing] == [1, 2]
    original = state.store.read(checkpoint_path(state, key, 0))
    state.close()
    control["fail"] = None
    reopened = create(state.root)
    child = reopened.retry(key)
    finish(reopened)
    job = reopened.public_job(child)
    assert (
        job["status"] == "done"
        and job["retry_of"] == key
        and control["calls"] == [100, 200, 200, 300]
    )
    assert job["checkpoints"]["reused_chunks"] == 1
    assert reopened.store.read(checkpoint_path(reopened, key, 0)) == original
    assert reopened.store.read(checkpoint_path(reopened, child, 0)) == original
    assert reopened.get(key)["status"] == "failed" and not reopened.get(key)["files"]


def test_failure_after_commit_before_progress_remains_discoverable(harness, monkeypatch):
    create, control, path, *_ = harness
    state = create()
    original = state.update

    def update(key, **fields):
        if fields.get("completed_chunks") == 2:
            raise StudioRequestError(507, "controlled post-commit progress failure")
        return original(key, **fields)

    monkeypatch.setattr(state, "update", update)
    key = submit(state, path)
    assert state.get(key)["status"] == "failed" and state.get(key)["completed_chunks"] == 1
    assert state.public_job(key)["checkpoints"]["durable_chunks"] == 2
    monkeypatch.setattr(state, "update", original)
    child = state.retry(key)
    finish(state)
    assert state.get(child)["status"] == "done" and control["calls"] == [100, 200, 300]


def test_failed_atomic_rename_never_appears_committed_or_reused(harness, monkeypatch):
    create, control, path, *_ = harness
    state = create()
    original = Path.replace

    def replace(source, target):
        if target.name == "chunk-00001.json":
            raise PermissionError("controlled rename denial")
        return original(source, target)

    monkeypatch.setattr(Path, "replace", replace)
    key = submit(state, path)
    view = state.public_job(key)["checkpoints"]
    assert state.get(key)["status"] == "failed" and view["durable_chunks"] == 1
    assert (
        view["temporary_files"] == ["chunk-00001.tmp"]
        and not checkpoint_path(state, key, 1).exists()
    )
    temporary = state.store.path(key, DIRECTORY, "chunk-00001.tmp").read_bytes()
    monkeypatch.setattr(Path, "replace", original)
    child = state.retry(key)
    finish(state)
    assert (
        state.get(child)["status"] == "done"
        and state.store.path(key, DIRECTORY, "chunk-00001.tmp").read_bytes() == temporary
    )
    assert control["calls"] == [100, 200, 200, 300]


@pytest.mark.parametrize("change", ["audio", "model", "decode", "plan", "algorithm"])
def test_identity_changes_block_reuse_before_new_job_or_model_load(harness, change, monkeypatch):
    create, control, path, *_ = harness
    state = create()
    control["fail"] = 200
    key = submit(state, path)
    if change == "audio":
        p = state.store.path(key, "input.wav")
        body = bytearray(p.read_bytes())
        body[44] = 101
        p.write_bytes(body)
    elif change == "model":
        control["revision"] = "different-model-revision"
    elif change == "decode":
        state.file_config = state.file_config.model_copy(
            update={
                "inference": state.file_config.inference.model_copy(update={"timestamps": "none"})
            }
        )
    elif change == "plan":
        state.file_config = state.file_config.model_copy(
            update={
                "long_audio": state.file_config.long_audio.model_copy(
                    update={"chunk_seconds": 10.0}
                )
            }
        )
    else:
        import persianasr.studio_checkpoints as cp

        original = cp.identity

        def changed(*a, **kw):
            value = original(*a, **kw)
            return value.model_copy(
                update={"algorithms": {**value.algorithms, "simulated-change": "different"}}
            )

        monkeypatch.setattr(cp, "identity", changed)
    before = len(state.jobs)
    calls = list(control["calls"])
    with pytest.raises(StudioRequestError, match="identity|changed"):
        state.retry(key)
    assert len(state.jobs) == before and control["calls"] == calls


def test_corrupt_checkpoint_blocks_reuse_but_valid_neighbors_remain_readable(harness):
    create, control, path, *_ = harness
    state = create()
    control["fail"] = 300
    key = submit(state, path)
    checkpoint_path(state, key, 1).write_text('{"corrupt":true}', encoding="utf-8")
    p = partial(state, key)
    assert len(p.chunks) == 1 and p.invalid[0]["index"] == 1
    assert [r.index for r in p.missing] == [1, 2]
    assert state.recovery(key)["retry_available"] is False
    with pytest.raises(StudioRequestError, match="Corrupt"):
        state.retry(key)
    assert checkpoint_path(state, key, 1).read_text() == '{"corrupt":true}'


def test_corrupt_manifest_is_not_replaced_or_reinterpreted(harness):
    create, control, path, *_ = harness
    state = create()
    control["fail"] = 200
    key = submit(state, path)
    p = state.store.path(key, DIRECTORY, "manifest.json")
    p.write_text("{")
    assert state.public_job(key)["checkpoints"]["blocker"]
    with pytest.raises(StudioRequestError):
        state.retry(key)
    assert p.read_text() == "{"


def test_cancel_commits_active_valid_result_then_stops_scheduling(harness):
    create, control, path, entered, release = harness
    state = create()
    control["block"] = 200
    body = path.read_bytes()
    key = state.submit(io.BytesIO(body), len(body), "mock")
    assert entered.wait(5)
    state.cancel(key)
    release.set()
    finish(state)
    assert state.get(key)["status"] == "cancelled" and control["calls"] == [100, 200]
    assert (
        state.public_job(key)["checkpoints"]["durable_chunks"] == 2 and not state.get(key)["files"]
    )
    child = state.retry(key)
    finish(state)
    assert state.get(child)["status"] == "done" and control["calls"] == [100, 200, 300]


def test_partial_alignment_and_global_offsets_survive_reuse_without_placeholders(harness):
    create, control, path, *_ = harness
    state = create()
    control.update(partial=True, fail=300)
    key = submit(state, path)
    p = partial(state, key)
    assert p.chunks[0].global_regions[0].start == 0.0
    assert (
        p.chunks[1].global_regions[0].start is None
        and p.chunks[1].transcript.raw_text == "متن میانه"
    )
    assert PartialResult.model_validate_json(p.model_dump_json()) == p
    control["fail"] = None
    child = state.retry(key)
    finish(state)
    t = state.public_job(child)["transcript"]
    assert t["raw_text"] == "ابتدا\nمتن میانه\nپایان" and not t["alignment_complete"]
    assert [r["start"] for r in t["regions"]] == [0.0, None, 40.0]
    assert "srt" not in state.get(child)["files"]


def test_storage_exhaustion_keeps_commits_and_can_retry_after_capacity_returns(
    harness, monkeypatch
):
    create, control, path, *_ = harness
    state = create()
    original = state.store.ensure_capacity

    def capacity(extra):
        if control["calls"] == [100, 200]:
            raise StudioRequestError(507, "controlled storage full")
        return original(extra)

    monkeypatch.setattr(state.store, "ensure_capacity", capacity)
    key = submit(state, path)
    assert (
        state.public_job(key)["checkpoints"]["durable_chunks"] == 1
        and state.get(key)["status"] == "failed"
    )
    monkeypatch.setattr(state.store, "ensure_capacity", original)
    assert state.recovery(key)["retry_available"]
    child = state.retry(key)
    finish(state)
    assert state.get(child)["status"] == "done"


def test_gpu_provenance_and_all_cached_retry_never_reload_or_infer(harness, monkeypatch):
    create, control, path, *_ = harness
    config = AppConfig(inference=AppConfig().inference.model_copy(update={"device": "cuda"}))
    state = create(config=config)
    original = state.update

    def fail_final(key, **fields):
        if fields.get("status") == "done":
            raise OSError("controlled final promotion failure")
        return original(key, **fields)

    monkeypatch.setattr(state, "update", fail_final)
    key = submit(state, path)
    assert (
        state.get(key)["status"] == "failed"
        and partial(state, key).chunks[0].recognition.local_result.processing.device == "cuda"
    )
    monkeypatch.setattr(state, "update", original)
    loads = len([x for x in control["threads"] if x[0] == "load"])
    child = state.retry(key)
    finish(state)
    assert state.get(child)["status"] == "done" and control["calls"] == [100, 200, 300]
    assert len([x for x in control["threads"] if x[0] == "load"]) == loads
    assert state.public_job(child)["checkpoints"]["reused_chunks"] == 3
    assert state.get(child)["result"]["processing"]["inference_seconds"] == 0.0


def test_orphan_tmp_counts_toward_quota_and_is_never_automatically_deleted(harness):
    create, control, path, *_ = harness
    state = create()
    control["fail"] = 200
    key = submit(state, path)
    p = state.store.path(key, DIRECTORY, "orphan.tmp")
    before = state.store.usage()
    p.write_bytes(b"x" * 123)
    assert state.store.usage() == before + 123
    assert "orphan.tmp" in state.public_job(key)["checkpoints"]["temporary_files"]
    control["fail"] = None
    child = state.retry(key)
    finish(state)
    assert state.get(child)["status"] == "done" and p.read_bytes() == b"x" * 123


def test_initialization_failure_after_import_keeps_reused_data_and_worker_ownership(harness):
    create, control, path, *_ = harness
    state = create()
    control["fail"] = 200
    key = submit(state, path)
    state.pool.submit(state.registry.unload, "mock").result()
    control.update(fail=None, load_fail=True)
    child = state.retry(key)
    finish(state)
    assert (
        state.get(child)["status"] == "failed"
        and state.public_job(child)["checkpoints"]["durable_chunks"] == 1
    )
    assert state.registry.list()[0]["failure"] == "initialization_failed"
    control["load_fail"] = False
    retry = state.retry(child)
    finish(state)
    assert state.get(retry)["status"] == "done" and control["calls"] == [100, 200, 200, 300]
    assert len({thread for action, thread in control["threads"]}) == 1


def test_checksum_and_source_interval_corruption_are_rejected(harness):
    import json

    from persianasr.checkpoints import Checkpoint, read

    create, control, path, *_ = harness
    state = create()
    control["fail"] = 200
    key = submit(state, path)
    p = checkpoint_path(state, key, 0)
    data = json.loads(p.read_text(encoding="utf-8"))
    data["payload"]["chunk"]["pcm_sha256"] = "0" * 64
    p.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        read(state.store, p, Checkpoint)
    assert not partial(state, key).chunks and partial(state, key).invalid
