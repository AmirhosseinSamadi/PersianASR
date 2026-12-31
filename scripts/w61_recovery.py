"""Interrupt native ASR after one commit, restart, then cancel and restart global diarization."""

import json
import os
import tempfile
import time
from pathlib import Path

from w61_fixture import OUT, ROOT, sha

from persianasr.config import AppConfig
from persianasr.meeting_resources import MIN_AVAILABLE_RAM, ResourceSampler
from persianasr.profiles import profile_config
from persianasr.studio import StudioState


def run(root, receipt):
    config = profile_config(AppConfig(), "small-cpu")
    path = ROOT / "2.wav"
    assert sha(path) == json.loads((OUT / "reference.json").read_bytes())["files"]["2"]["sha256"]
    state = StudioState(root, config)
    try:
        update = state.update

        def stop(job, **fields):
            update(job, **fields)
            if fields.get("completed_chunks") == 1:
                state.cancel(job)

        state.update = stop
        with path.open("rb") as f:
            job = state.submit(
                f, path.stat().st_size, "faster-whisper/small", profile_id="small-cpu"
            )
        state.pool.submit(lambda: None).result(timeout=100)
        partial = state.public_job(job)
        receipt["cancelled_asr"] = partial["status"]
        receipt["retained"] = partial["completed_chunks"]
        assert partial["status"] == "cancelled" and partial["completed_chunks"] == 1
        assert not partial["files"] and not any(m["loaded"] for m in state.registry.list())
    finally:
        state.close()
    state = StudioState(root, config)
    try:
        child = state.retry(job)
        state.pool.submit(lambda: None).result(timeout=160)
        complete = state.public_job(child)
        receipt["resumed_asr"] = complete["status"]
        assert complete["status"] == "done", complete["error"]
        receipt["reused"] = complete["checkpoints"]["reused_chunks"]
        assert receipt["reused"] == 1
        assert not any(m["loaded"] for m in state.registry.list())
        assert sha(state.store.path(child, "input.wav")) == sha(path)
        receipt["chunk_ranges"] = [
            (c["start_frame"], c["end_frame"])
            for c in json.loads(state.export(child, "chunks"))["chunks"]
        ]
        assert receipt["chunk_ranges"] == [(i * 320000, (i + 1) * 320000) for i in range(6)]
        service = state.speakers
        service.start(child, 2)
        deadline = time.monotonic() + 30
        while not list(root.glob("speaker-*/result.jsonl")) and time.monotonic() < deadline:
            time.sleep(0.1)
        time.sleep(2)
        service.cancel(child)
        state.pool.submit(lambda: None).result(timeout=30)
        receipt["cancelled_speaker"] = service.status(child)["status"]
        assert receipt["cancelled_speaker"] == "cancelled"
        assert not service.path(child).exists() and not list(root.glob("speaker-*"))
        service.start(child, 2)
        state.pool.submit(lambda: None).result(timeout=200)
        receipt["completed_speaker"] = service.status(child)
        assert service.status(child)["status"] == "completed"
        assert len(service.history(child).revisions) == 1
        assert len(service.read(child)["tracks"]) == 2
        receipt["speaker_history_sha256"] = sha(service.path(child))
    finally:
        state.close()
    state = StudioState(root, config)
    try:
        assert sha(state.speakers.path(child)) == receipt["speaker_history_sha256"]
        assert state.speakers.read(child)["status"] == "ready"
        receipt["restored"] = True
    finally:
        state.close()


if __name__ == "__main__":
    r = {}
    monitor = ResourceSampler(os.getpid())
    start = time.monotonic()
    try:
        run(Path(tempfile.mkdtemp(dir=ROOT)), r)
    finally:
        r["seconds"] = time.monotonic() - start
        r["resources"] = monitor.close()
        (OUT / "recovery.json").write_text(json.dumps(r, indent=2))
    assert r["resources"]["minimum_system_available_bytes"] >= MIN_AVAILABLE_RAM
    assert r["resources"]["peak_gpu_mib"] <= 3584
    print("PASS", r["seconds"])
