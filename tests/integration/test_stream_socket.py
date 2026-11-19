"""Real WebSockets on loopback; simulated ASR/VAD, no external network or weights."""

import json
import struct
from threading import Event, Thread
from time import monotonic, sleep

import pytest

pytest.importorskip("websockets")
from websockets.exceptions import InvalidStatus
from websockets.sync.client import connect

from persianasr.backends.mock import MockBackend
from persianasr.config import AppConfig, StreamingConfig
from persianasr.registry import ModelRegistry
from persianasr.streaming import HEADER
from persianasr.studio import StudioServer, StudioState


@pytest.fixture
def live_studio(tmp_path, monkeypatch, request):
    from persianasr import studio_stream

    class VAD:
        def probability(self, pcm):
            return float(any(pcm))

    monkeypatch.setattr(studio_stream, "SileroVAD", VAD)
    registry = ModelRegistry()
    registry.register("mock", MockBackend)
    state = StudioState(
        tmp_path / "studio",
        AppConfig(
            streaming=StreamingConfig(
                enabled=True,
                backend="mock",
                max_session_seconds=30,
                policy="hybrid_utterance_finalization"
                if getattr(request, "param", None) == "hybrid"
                else "local_agreement",
            )
        ),
        registry,
    )
    server = StudioServer(state, 0)
    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()
    try:
        yield server, state
    finally:
        server.shutdown()
        server.server_close()
        state.close()
        thread.join(2)


def socket(studio, **kw):
    server, state = studio
    return connect(
        state.streaming_service.info()["url"],
        origin=kw.pop("origin", f"http://127.0.0.1:{server.server_port}"),
        proxy=None,
        open_timeout=3,
        close_timeout=2,
        **kw,
    )


@pytest.mark.parametrize("live_studio", ["hybrid"], indirect=True)
def test_live_info_exposes_limits_and_readiness_without_changing_settings(live_studio):
    state = live_studio[1]
    original = state.config.model_dump_json()
    info = state.streaming_service.info()
    assert info["experimental"] is True
    assert info["continuous_speech_requires_safe_boundary"] is True
    assert info["boundary_window_seconds"] == 24
    assert info["backend"] == "mock" and info["available"]
    assert info["backend_state"] in {"preparing", "ready"}
    assert state.config.model_dump_json() == original


def start(ws, state, **updates):
    ws.send(
        json.dumps(
            {
                "version": "1.0",
                "type": "session.start",
                "token": state.token,
                "sample_rate": 16000,
                "format": "pcm_s16le",
                **updates,
            }
        )
    )
    return json.loads(ws.recv(timeout=5))


def audio(ws, n, *, signal=True):
    ws.send(HEADER.pack(n, n * 1600, n * 100.0) + struct.pack("<h", 1000 if signal else 0) * 1600)


def stop(ws, session_id, kind="session.stop"):
    ws.send(json.dumps({"version": "1.0", "type": kind, "session_id": session_id}))
    events = []
    while True:
        event = json.loads(ws.recv(timeout=10))
        events.append(event)
        if event["type"] == "session.completed":
            return events


def test_lifecycle_stop_drains_and_draft_save(live_studio):
    _, state = live_studio
    with socket(live_studio) as ws:
        ready = start(ws, state)
        assert ready["type"] == "session.ready"
        assert ready["simulated"]
        for n in range(11):
            audio(ws, n)
        events = stop(ws, ready["session_id"])
    finals = [e for e in events if e["type"] == "transcript.final"]
    assert len(finals) == 1
    assert [e["sequence"] for e in events] == list(range(2, 2 + len(events)))
    job_id = events[-1]["job_id"]
    job = state.get(job_id)
    assert job["status"] == "done" and job["result"]["audio"]["frames"] == 17600
    assert job["files"].keys() == {"txt", "json", "srt"}
    assert state.active is None
    from persianasr.studio_storage import DraftWrite

    assert state.save_draft(job_id, DraftWrite(text="ویرایش", revision=0))["revision"] == 1
    assert "ویرایش" != state.get(job_id)["result"]["raw_text"]


@pytest.mark.parametrize("origin", ["https://attacker.example", None])
def test_origin_required(live_studio, origin):
    with pytest.raises(InvalidStatus):
        with socket(live_studio, origin=origin):
            pass


def test_bad_auth_and_duplicate_start_fields(live_studio):
    _, state = live_studio
    with socket(live_studio) as ws:
        event = start(ws, state, token="wrong")
        assert event["type"] == "session.error" and event["code"] == "authentication_failed"
    assert not state.jobs
    with socket(live_studio) as ws:
        ws.send('{"type":"session.start","type":"session.stop"}')
        assert json.loads(ws.recv(timeout=5))["code"] == "invalid_message"


def test_out_of_order_fails_and_preserves_accepted_audio(live_studio):
    _, state = live_studio
    with socket(live_studio) as ws:
        start(ws, state)
        audio(ws, 0)
        audio(ws, 2)
        events = []
        while True:
            event = json.loads(ws.recv(timeout=5))
            events.append(event)
            if event["type"] == "session.completed":
                break
    assert any(e.get("code") == "out_of_order_audio" for e in events)
    assert events[-1]["audio_seconds"] == 0.1
    assert state.get(events[-1]["job_id"])["result"]["warnings"]


@pytest.mark.parametrize(
    "empty,kind", [(True, "session.stop"), (False, "session.stop"), (False, "session.cancel")]
)
def test_silence_empty_cancel(live_studio, empty, kind):
    _, state = live_studio
    with socket(live_studio) as ws:
        ready = start(ws, state)
        if not empty:
            audio(ws, 0, signal=False)
        events = stop(ws, ready["session_id"], kind)
    assert not any(e["type"] == "transcript.final" for e in events)
    if empty or kind == "session.cancel":
        assert events[-1]["job_id"] is None
    else:
        assert state.get(events[-1]["job_id"])["result"]["raw_text"] == ""


@pytest.mark.parametrize("live_studio", ["legacy", "hybrid"], indirect=True)
def test_disconnect_drains_and_releases_slot(live_studio):
    _, state = live_studio
    with socket(live_studio) as ws:
        ready = start(ws, state)
        for n in range(5):
            audio(ws, n)
    deadline = monotonic() + 5
    while state.active and monotonic() < deadline:
        sleep(0.01)
    job = state.get(ready["session_id"])
    assert state.active is None and job["status"] == "done"
    assert job["result"]["audio"]["frames"] == 8000
    assert (state.store.path(job["id"], "live.json")).is_file()


def test_active_session_blocks_upload_and_second_session(live_studio):
    _, state = live_studio
    with socket(live_studio) as ws:
        ready = start(ws, state)
        with socket(live_studio) as second:
            assert start(second, state)["code"] == "studio_busy"
        stop(ws, ready["session_id"])


def test_existing_job_cancel_action_cancels_a_live_session(live_studio):
    _, state = live_studio
    with socket(live_studio) as ws:
        ready = start(ws, state)
        audio(ws, 0)
        state.cancel(ready["session_id"])
        while True:
            event = json.loads(ws.recv(timeout=3))
            if event["type"] == "session.completed":
                break
        assert event["cancelled"] is True and event["job_id"] is None
        assert state.get(ready["session_id"])["status"] == "cancelled"
        assert state.active is None


@pytest.mark.parametrize("live_studio", ["legacy", "hybrid"], indirect=True)
def test_overload_notifies_before_native_work_finishes_and_drains_accepted_audio(live_studio):
    _, state = live_studio
    entered, release = Event(), Event()
    backend = state.registry.load("mock")
    original = backend.transcribe

    def slow(*args, **kw):
        entered.set()
        assert release.wait(5)
        return original(*args, **kw)

    backend.transcribe = slow
    try:
        with socket(live_studio) as ws:
            start(ws, state)
            for n in range(10):
                audio(ws, n)
            assert entered.wait(2)
            for n in range(10, 50):
                audio(ws, n)
            event = json.loads(ws.recv(timeout=2))
            assert event["type"] == "session.error"
            assert event["code"] == "audio_backpressure"
            assert not release.is_set()
            release.set()
            while event["type"] != "session.completed":
                event = json.loads(ws.recv(timeout=5))
            assert event["rejected_frames"] >= 1 and event["peak_queue_depth"] == 32
            assert event["accepted_frames"] * 0.1 == pytest.approx(event["audio_seconds"])
            job = state.get(event["job_id"])
            assert job["status"] == "done" and job["result"]["warnings"]
            assert job["result"]["audio"]["frames"] == event["accepted_frames"] * 1600
    finally:
        release.set()


def test_failed_recognizer_retains_accepted_pcm_without_publishing_success(live_studio):
    import wave

    from websockets.exceptions import ConnectionClosed

    from persianasr.streaming import StreamError

    _, state = live_studio
    entered, release = Event(), Event()
    backend = state.registry.load("mock")

    def fail(*args, **kw):
        entered.set()
        assert release.wait(5)
        raise StreamError("unstable_committed_prefix")

    backend.transcribe = fail
    try:
        with socket(live_studio) as ws:
            ready = start(ws, state)
            for n in range(20):
                audio(ws, n)
            assert entered.wait(2)
            ws.send(
                json.dumps(
                    {"version": "1.0", "type": "session.ping", "session_id": ready["session_id"]}
                )
            )
            metrics = json.loads(ws.recv(timeout=2))
            assert metrics["type"] == "session.metrics" and metrics["queue_depth"] > 0
            release.set()
            events = []
            try:
                while True:
                    events.append(json.loads(ws.recv(timeout=5)))
            except ConnectionClosed:
                pass
        deadline = monotonic() + 5
        while state.active and monotonic() < deadline:
            sleep(0.01)
        job = state.get(ready["session_id"])
        assert state.active is None and job["status"] == "failed"
        assert job["result"] is None and not job["files"]
        errors = [e for e in events if e["type"] == "session.error"]
        assert [e["code"] for e in errors] == ["unstable_committed_prefix"]
        assert errors[0]["accepted_frames"] == 20
        with wave.open(str(state.store.path(job["id"], "input.wav")), "rb") as source:
            assert source.getnframes() == 20 * 1600
        assert not any(e["type"] == "session.completed" for e in events)
    finally:
        release.set()


@pytest.mark.parametrize("live_studio", ["legacy", "hybrid"], indirect=True)
def test_stop_during_active_inference_drains_every_accepted_frame(live_studio):
    _, state = live_studio
    entered, release = Event(), Event()
    backend = state.registry.load("mock")
    original = backend.transcribe

    def delayed(*args, **kw):
        entered.set()
        assert release.wait(5)
        return original(*args, **kw)

    backend.transcribe = delayed
    try:
        with socket(live_studio) as ws:
            ready = start(ws, state)
            for n in range(16):
                audio(ws, n)
            assert entered.wait(2)
            ws.send(
                json.dumps(
                    {"version": "1.0", "type": "session.stop", "session_id": ready["session_id"]}
                )
            )
            with pytest.raises(TimeoutError):
                ws.recv(timeout=0.05)
            assert state.active == ready["session_id"]
            release.set()
            events = []
            while not events or events[-1]["type"] != "session.completed":
                events.append(json.loads(ws.recv(timeout=5)))
        completed = events[-1]
        assert completed["accepted_frames"] == 16 and completed["rejected_frames"] == 0
        assert completed["processed_audio_seconds"] == 1.6
        job = state.get(ready["session_id"])
        assert job["status"] == "done" and job["result"]["audio"]["frames"] == 25600
        assert state.active is None
    finally:
        release.set()


def test_persistent_final_records_are_idempotent_and_reject_revision(live_studio):
    from persianasr.streaming import StreamError
    from persianasr.studio_stream import LiveJob

    _, state = live_studio
    job = LiveJob(state)
    value = {
        "segment_id": "utterance-1",
        "raw_text": "متن",
        "text": "متن",
        "audio_start": 0,
        "audio_end": 1,
    }
    try:
        job.final(value)
        job.final(dict(value))
        assert len(job.finals) == 1 and job.characters == len("متن")
        value["raw_text"] = "تغییر"
        assert job.finals[0]["raw_text"] == "متن"
        with pytest.raises(StreamError, match="immutable_final_revision"):
            job.final(value)
        persisted = json.loads(state.store.path(job.id, "live.json").read_text(encoding="utf-8"))
        assert persisted["segments"] == job.finals
    finally:
        state.update(job.id, status="cancelled", error="test cleanup")
        job.release()


def test_hybrid_snapshot_failure_cannot_leave_failed_job_running(live_studio, monkeypatch):
    from websockets.exceptions import ConnectionClosed

    _, state = live_studio
    state.config = state.config.model_copy(
        update={
            "streaming": state.config.streaming.model_copy(
                update={"policy": "hybrid_utterance_finalization"}
            )
        }
    )
    original_write = state.store.write

    def snapshot_failure(path, value):
        if path.name == "coverage.json":
            raise OSError("controlled coverage write failure")
        return original_write(path, value)

    monkeypatch.setattr(state.store, "write", snapshot_failure)

    def decoder_failure(*args, **kwargs):
        raise RuntimeError("controlled native failure")

    state.registry.load("mock").transcribe = decoder_failure
    with socket(live_studio) as ws:
        ready = start(ws, state)
        for n in range(5):
            audio(ws, n)
        ws.send(
            json.dumps(
                {"version": "1.0", "type": "session.stop", "session_id": ready["session_id"]}
            )
        )
        events = []
        try:
            while True:
                events.append(json.loads(ws.recv(timeout=5)))
        except ConnectionClosed:
            pass
    deadline = monotonic() + 5
    while state.active and monotonic() < deadline:
        sleep(0.01)
    job = state.get(ready["session_id"])
    assert job["status"] == "failed" and state.active is None
    assert "coverage snapshot failed" in job["error"]
    assert not job["files"] and job["result"] is None
    assert any(e["type"] == "session.error" for e in events)
    assert not any(e["type"] == "session.completed" for e in events)


@pytest.mark.parametrize("live_studio", ["hybrid"], indirect=True)
def test_unresolved_boundary_reports_saved_audio_recovery_and_never_completes(live_studio):
    import wave

    from websockets.exceptions import ConnectionClosed

    _, state = live_studio
    events = []
    with socket(live_studio) as ws:
        ready = start(ws, state)
        for n in range(240):
            audio(ws, n)
            sleep(0.005)
        while True:
            try:
                events.append(json.loads(ws.recv(timeout=8)))
            except ConnectionClosed:
                break
    pending = [e for e in events if e.get("code") == "hybrid_boundary_unresolved"]
    assert len(pending) == 1 and pending[0]["recoverable"] is True
    assert pending[0]["recovery"] == "reprocess_saved_audio"
    assert pending[0]["job_id"] == ready["session_id"]
    assert not any(e["type"] in ("session.completed", "transcript.final") for e in events)
    assert state.get(ready["session_id"])["status"] == "failed"
    path = state.root / ready["session_id"] / "input.wav"
    with wave.open(str(path)) as f:
        assert f.getnframes() == 240 * 1600
    assert state.active is None


@pytest.mark.parametrize("live_studio", ["hybrid"], indirect=True)
def test_a2_deferred_socket_persists_exact_audio_and_final_segments(live_studio):
    import wave

    server, state = live_studio
    state.config = state.config.model_copy(
        update={
            "streaming": state.config.streaming.model_copy(
                update={"defer_on_boundary": True, "hybrid_window_seconds": 6}
            )
        }
    )
    with socket(live_studio) as ws:
        ready = start(ws, state)
        for n in range(75):
            audio(ws, n)
            sleep(0.01)  # Exercise deferral, not the separate intentional backpressure path.
        events = stop(ws, ready["session_id"])
    assert any(e["type"] == "transcript.partial" for e in events)
    assert any(e["type"] == "session.deferred" for e in events)
    assert events[-1]["type"] == "session.completed"
    key = ready["job_id"]
    assert state.get(key)["status"] == "done"
    assert state.get(key)["result"]["segments"]
    with wave.open(str(state.store.path(key, "input.wav")), "rb") as source:
        assert source.getnframes() == 75 * 1600
    coverage = json.loads(state.store.path(key, "coverage.json").read_text())
    assert coverage["complete"] and coverage["unaccounted_samples"] == 0
    assert coverage["saved_but_not_processed_samples"] == 0
