"""Real loopback HTTP contracts with simulated inference; no network/model downloads."""

import json
from http.client import HTTPConnection
from threading import Event, Thread
from time import monotonic, sleep

import pytest

from persianasr.backends.mock import MockBackend
from persianasr.config import AppConfig, LongAudioConfig
from persianasr.pipeline.long_audio import LongAudioResult
from persianasr.registry import ModelRegistry
from persianasr.studio import StudioServer, StudioState


def test_close_unloads_native_resources_on_worker_after_queued_load(tmp_path):
    from threading import get_ident

    calls = []

    class OwnedBackend(MockBackend):
        def load(self):
            calls.append(("load", get_ident()))
            super().load()

        def unload(self):
            calls.append(("unload", get_ident()))
            super().unload()

    registry = ModelRegistry()
    registry.register("mock", OwnedBackend)
    state = StudioState(tmp_path / "owner-thread", AppConfig(), registry)
    loaded = state.pool.submit(registry.load, "mock")
    state.close()
    loaded.result()
    assert [kind for kind, _ in calls] == ["load", "unload"]
    assert calls[0][1] == calls[1][1] != get_ident()
    assert not registry.list()[0]["loaded"]
    state.close()  # Repeated shutdown must remain safe.


@pytest.fixture
def studio(tmp_path):
    registry = ModelRegistry()
    registry.register("mock", MockBackend)
    state = StudioState(
        tmp_path / "studio", AppConfig(long_audio=LongAudioConfig(chunk_seconds=1.0)), registry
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
        thread.join(timeout=2)


def request(studio, method, path, body=None, *, headers=None, token=True):
    server, state = studio
    data = {"X-PersianASR-Token": state.token} if token else {}
    if method == "POST":
        data["Content-Type"] = "application/octet-stream"
    data.update(headers or {})
    conn = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
    try:
        conn.request(method, path, body=body, headers=data)
        response = conn.getresponse()
        return response.status, response.read()
    finally:
        conn.close()


def wait_job(studio, identifier):
    deadline = monotonic() + 5
    while monotonic() < deadline:
        status, body = request(studio, "GET", "/api/jobs/" + identifier)
        assert status == 200
        job = json.loads(body)
        if job["status"] in ("done", "failed", "cancelled", "interrupted"):
            return job
        sleep(0.01)
    raise AssertionError("Local simulated job did not finish")


def submit(studio, path, mode="short"):
    status, body = request(studio, "POST", "/api/jobs?backend=mock&mode=" + mode, path.read_bytes())
    assert status == 202
    return wait_job(studio, json.loads(body)["id"])


def test_page_and_installed_models(studio):
    status, body = request(studio, "GET", "/", token=False)
    assert status == 200 and b'lang="fa"' in body and studio[1].token.encode() in body
    assert b"__TOKEN__" not in body
    assert b'<base href="/canvas/">' in body
    status, original = request(studio, "GET", "/classic", token=False)
    assert status == 200 and b'id="intelligence"' in original
    assert studio[1].token.encode() in original
    assert request(studio, "GET", "/canvas/fixture.js", token=False)[0] == 404
    assert request(studio, "GET", "/canvas/assets/garden.wav", token=False)[0] == 404
    status, body = request(studio, "GET", "/api/info")
    assert status == 200 and json.loads(body)["models"][0]["id"] == "mock"


@pytest.mark.parametrize(
    "asset",
    [
        "recorder.js",
        "capture-worklet.js",
        "drafts.js",
        "studio.js",
        "studio.css",
        "canvas/controls.js",
        "canvas/assets/cover-crocus.jpg",
        "canvas/assets/Vazirmatn-Regular.woff2",
    ],
)
def test_recording_assets_served_locally(studio, asset):
    status, body = request(studio, "GET", "/" + asset, token=False)
    assert status == 200
    assert b"https://" not in body
    assert request(studio, "GET", "/" + asset, headers={"Origin": "https://example.com"})[0] == 403
    assert request(studio, "GET", "/src/" + asset, token=False)[0] == 404


def test_short_upload_exports_and_simulation_labels(studio, wav_factory):
    job = submit(studio, wav_factory())
    assert job["status"] == "done" and job["result"]["model"]["simulated"]
    assert set(job["files"]) == {"txt", "json", "srt"}
    status, body = request(studio, "GET", f"/api/jobs/{job['id']}/files/txt")
    assert status == 200 and b"SIMULATED" in body
    saved = json.loads((studio[1].root / job["id"] / "status.json").read_text(encoding="utf-8"))
    assert saved["status"] == "done" and "token" not in saved


def test_retained_audio_review_is_bounded_authenticated_and_unchanged(studio, wav_factory):
    source = wav_factory()
    job = submit(studio, source)
    route = f"/api/jobs/{job['id']}/audio"
    assert request(studio, "GET", route) == (200, source.read_bytes())
    assert request(studio, "GET", route, token=False)[0] == 403
    assert request(studio, "GET", route, headers={"Origin": "https://example.com"})[0] == 403
    assert request(studio, "GET", route + "/../../input.wav")[0] == 404
    studio[1].config = studio[1].config.model_copy(
        update={"audio": studio[1].config.audio.model_copy(update={"max_bytes": 1024})}
    )
    studio[1].store.path(job["id"], "input.wav").write_bytes(b"x" * 1025)
    assert request(studio, "GET", route)[0] == 400


def test_failed_job_cannot_expose_audio_review(studio, tmp_path):
    source = tmp_path / "malformed.wav"
    source.write_bytes(b"invalid")
    job = submit(studio, source)
    assert request(studio, "GET", f"/api/jobs/{job['id']}/audio")[0] == 409


def test_long_mode_sidecar_and_progress(studio, wav_factory):
    job = submit(studio, wav_factory(frames=36000), "long")
    assert job["status"] == "done" and job["completed_chunks"] == job["total_chunks"] == 3
    status, body = request(studio, "GET", f"/api/jobs/{job['id']}/files/chunks")
    assert status == 200 and len(LongAudioResult.model_validate_json(body).chunks) == 3


def test_bad_wav_fails_without_loading_backend(studio, tmp_path):
    path = tmp_path / "invalid.wav"
    path.write_bytes(b"not a WAV")
    job = submit(studio, path)
    assert job["status"] == "failed" and not job["files"]
    assert not studio[1].registry.list()[0]["loaded"]
    assert request(studio, "GET", f"/api/jobs/{job['id']}/files/txt")[0] == 404


@pytest.mark.parametrize("width", [1, 2, 3, 4])
def test_digital_silence_upload_never_invokes_asr(studio, wav_factory, width):
    job = submit(studio, wav_factory(width=width, silent=True))
    assert job["status"] == "failed"
    assert "Digital silence" in job["error"]
    assert not job["files"] and job["result"] is None
    assert not studio[1].registry.list()[0]["loaded"]


def test_short_mode_rejects_over_30_seconds(studio, wav_factory):
    job = submit(studio, wav_factory(frames=16000 * 31))
    assert job["status"] == "failed" and "duration" in job["error"]


@pytest.mark.parametrize("path", ["/api/info", "/api/jobs/not-found", "/api/jobs/x/files/txt"])
def test_api_requires_session_token(studio, path):
    assert request(studio, "GET", path, token=False)[0] == 403


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "https://example.com"},
        {"Origin": "null"},
        {"Host": "example.com"},
        {"X-PersianASR-Token": "wrong"},
    ],
)
def test_reject_external_origin_host_and_bad_token(studio, headers):
    assert request(studio, "GET", "/api/info", headers=headers)[0] == 403


@pytest.mark.parametrize(
    "route",
    [
        "/api/jobs?backend=missing&mode=short",
        "/api/jobs?backend=mock&mode=automatic",
        "/api/jobs?backend=mock&backend=mock&mode=short",
        "/api/jobs?mode=auto",
    ],
)
def test_reject_invalid_model_mode_query(studio, route):
    # Preflight rejection sends headers without a body. Windows may reset a rejected
    # connection with unread bytes; that transport behavior is not an HTTP contract test.
    assert request(studio, "POST", route, b"", headers={"Content-Length": "4"})[0] == 400
    assert not studio[1].jobs


@pytest.mark.parametrize(
    "headers,expected",
    [
        ({"Content-Length": "999999999"}, 413),
        ({"Content-Length": "-1"}, 413),
        ({"Content-Length": "invalid"}, 400),
        ({"Content-Type": "text/plain"}, 415),
        ({"Transfer-Encoding": "chunked"}, 400),
    ],
)
def test_reject_upload_contract_violations(studio, headers, expected):
    headers = {"Content-Length": "1", **headers}
    assert (
        request(studio, "POST", "/api/jobs?backend=mock&mode=short", b"", headers=headers)[0]
        == expected
    )


@pytest.mark.parametrize(
    "path",
    [
        "/api/jobs/missing",
        "/api/jobs/../files/status.json",
        "/api/jobs/missing/files/../../input.wav",
    ],
)
def test_no_arbitrary_file_reads(studio, path):
    assert request(studio, "GET", path)[0] == 404


def test_busy_job_is_rejected_without_queue_growth(studio, wav_factory):
    started, release = Event(), Event()

    class Blocking(MockBackend):
        def transcribe(self, audio, config):
            started.set()
            release.wait(timeout=2)
            return super().transcribe(audio, config)

    state = studio[1]
    state.registry = ModelRegistry()
    state.registry.register("mock", Blocking)
    body = wav_factory().read_bytes()
    try:
        status, first = request(studio, "POST", "/api/jobs?backend=mock&mode=short", body)
        assert status == 202 and started.wait(timeout=1)
        assert request(studio, "POST", "/api/jobs?backend=mock&mode=short", body)[0] == 409
        assert len(state.jobs) == 1
    finally:
        release.set()
    assert wait_job(studio, json.loads(first)["id"])["status"] == "done"


def test_busy_analysis_returns_conflict_for_multiblock_upload(studio, wav_factory):
    state = studio[1]
    body = wav_factory(frames=160000).read_bytes()
    state.analysis_busy = True
    try:
        status, payload = request(studio, "POST", "/api/jobs?backend=mock&mode=short", body)
        assert status == 409 and "worker" in json.loads(payload)["error"]
        assert not state.jobs and state.active is None
    finally:
        state.analysis_busy = False


def test_library_without_edits_does_not_open_transcript(studio, wav_factory, monkeypatch):
    job = submit(studio, wav_factory())
    assert job["status"] == "done"

    def unexpected_read(*args):
        pytest.fail("Loading the meeting list read an unedited transcript")

    monkeypatch.setattr("persianasr.studio_transcript.read_transcript", unexpected_read)
    row = studio[1].info()["jobs"][0]
    assert row["id"] == job["id"]
    assert row["title"] is None


def test_history_and_draft_survive_restart_without_altering_original(studio, wav_factory):
    job = submit(studio, wav_factory())
    identifier = job["id"]
    original = request(studio, "GET", f"/api/jobs/{identifier}/files/json")[1]
    route = f"/api/jobs/{identifier}/draft"
    assert json.loads(request(studio, "GET", route)[1])["revision"] == 0
    status, body = request(
        studio,
        "PUT",
        route,
        json.dumps({"text": "ویرایش فارسی", "revision": 0}),
        headers={"Content-Type": "application/json"},
    )
    assert status == 200 and json.loads(body)["revision"] == 1
    assert (
        request(
            studio,
            "PUT",
            route,
            json.dumps({"text": "lost", "revision": 0}),
            headers={"Content-Type": "application/json"},
        )[0]
        == 409
    )
    state = studio[1]
    state.close()
    reopened = StudioState(state.root, state.config, state.registry)
    studio[0].state = reopened
    renewed = (studio[0], reopened)
    try:
        info = json.loads(request(renewed, "GET", "/api/info")[1])
        assert any(row["id"] == identifier for row in info["jobs"])
        assert info["active_job_id"] is None
        assert json.loads(request(renewed, "GET", route)[1])["text"] == "ویرایش فارسی"
        assert request(renewed, "GET", f"/api/jobs/{identifier}/files/json")[1] == original
    finally:
        reopened.close()


def test_segment_workspace_persists_edits_title_and_subtitles_without_mutating_result(
    studio, wav_factory
):
    job = submit(studio, wav_factory(frames=32000), mode="long")
    route = f"/api/jobs/{job['id']}"
    original = request(studio, "GET", route + "/files/json")[1]
    edits = {str(i): f"ویرایش بخش {i}" for i in range(len(job["result"]["segments"]))}
    value = {
        "text": " ".join(edits.values()),
        "segment_texts": edits,
        "title": "گفت‌وگوی آزمایشی",
        "revision": 0,
    }
    status, body = request(
        studio,
        "PUT",
        route + "/draft",
        json.dumps(value),
        headers={"Content-Type": "application/json"},
    )
    assert status == 200 and json.loads(body)["segment_texts"] == edits
    for kind in ("srt", "vtt"):
        code, data = request(studio, "GET", route + "/subtitles/" + kind)
        assert code == 200 and "ویرایش بخش 0" in data.decode("utf-8")
        assert "00:00:01" in data.decode("utf-8")
    assert request(studio, "GET", route + "/files/json")[1] == original
    # The existing persisted draft survives a real store restart without migration.
    old = studio[1]
    old.close()
    restored = StudioState(old.root, old.config, old.registry)
    studio[0].state = restored
    try:
        saved = restored.draft(job["id"])
        assert saved["title"] == value["title"] and saved["segment_texts"] == edits
        row = next(j for j in restored.info()["jobs"] if j["id"] == job["id"])
        assert row["title"] == value["title"] and row["duration_seconds"] == 2.0
        assert row["model"]["id"] == "mock" and row["updated_at"] == saved["updated_at"]
        # A stale tab cannot overwrite title/segment text, either.
        assert (
            request(
                (studio[0], restored),
                "PUT",
                route + "/draft",
                json.dumps(value),
                headers={"Content-Type": "application/json"},
            )[0]
            == 409
        )
    finally:
        restored.close()


def test_whole_text_legacy_draft_blocks_edited_subtitles_and_preserves_title(studio, wav_factory):
    job = submit(studio, wav_factory())
    route = f"/api/jobs/{job['id']}"
    for revision, value in enumerate(
        ({"text": "ویرایش", "title": "عنوان قبلی"}, {"text": "ویرایش یکپارچه"})
    ):
        assert (
            request(
                studio,
                "PUT",
                route + "/draft",
                json.dumps({**value, "revision": revision}),
                headers={"Content-Type": "application/json"},
            )[0]
            == 200
        )
    assert json.loads(request(studio, "GET", route + "/draft")[1])["title"] == "عنوان قبلی"
    for kind in ("srt", "vtt"):
        assert request(studio, "GET", route + "/subtitles/" + kind)[0] == 409
    assert request(studio, "GET", route + "/files/srt")[0] == 200


@pytest.mark.parametrize("overlays", [{}, {"9": "متن"}, {"0": "متن ناسازگار"}])
def test_invalid_segment_draft_never_replaces_previous_saved_text(studio, wav_factory, overlays):
    job = submit(studio, wav_factory())
    route = f"/api/jobs/{job['id']}/draft"
    status, _ = request(
        studio,
        "PUT",
        route,
        json.dumps({"text": "متن", "revision": 0, "segment_texts": overlays}),
        headers={"Content-Type": "application/json"},
    )
    assert status == 400
    assert json.loads(request(studio, "GET", route)[1])["revision"] == 0


def test_recovery_facts_and_explicit_retry_keep_original_failed_job(studio, wav_factory):
    job = submit(studio, wav_factory())
    state = studio[1]
    state.update(
        job["id"], status="failed", result=None, files={}, error="hybrid_boundary_unresolved"
    )
    route = f"/api/jobs/{job['id']}"
    original = state.store.path(job["id"], "input.wav").read_bytes()
    status, body = request(studio, "GET", route + "/recovery")
    facts = json.loads(body)
    assert status == 200 and facts["audio_state"] == "retained"
    assert facts["transcript_state"] == "incomplete" and facts["retry_available"]
    assert request(studio, "GET", route + "/recovery", token=False)[0] == 403
    code, result = request(studio, "POST", route + "/retry")
    identifier = json.loads(result)["id"]
    assert code == 202 and identifier != job["id"]
    new = wait_job(studio, identifier)
    assert new["retry_of"] == job["id"] and new["status"] == "done"
    assert state.get(job["id"])["status"] == "failed"
    assert state.store.path(job["id"], "input.wav").read_bytes() == original


def test_recovery_never_promises_retry_for_busy_missing_or_non_durable_audio(studio, wav_factory):
    job = submit(studio, wav_factory())
    state = studio[1]
    route = f"/api/jobs/{job['id']}/recovery"
    assert json.loads(request(studio, "GET", route)[1])["retry_blocker"] == "unsupported_status"
    state.update(job["id"], status="failed", result=None, files={}, error="test")
    with state.lock:
        state.active = job["id"]
    assert json.loads(request(studio, "GET", route)[1])["retry_blocker"] == "job_active"
    with state.lock:
        state.active = None
    state.update(job["id"], persistence_warning="test write not durable")
    facts = json.loads(request(studio, "GET", route)[1])
    assert facts["audio_state"] == "unverified" and not facts["retry_available"]
    state.update(job["id"], persistence_warning=None)
    state.store.path(job["id"], "input.wav").unlink()
    facts = json.loads(request(studio, "GET", route)[1])
    assert facts["retry_blocker"] == "audio_unavailable" and not facts["retry_available"]


def test_empty_draft_is_saved_and_revision_checked(studio, wav_factory):
    job = submit(studio, wav_factory())
    route = f"/api/jobs/{job['id']}/draft"
    for revision, text in enumerate(("edited", "")):
        status, body = request(
            studio,
            "PUT",
            route,
            json.dumps({"text": text, "revision": revision}),
            headers={"Content-Type": "application/json"},
        )
        assert status == 200 and json.loads(body)["text"] == text
    assert json.loads(request(studio, "GET", route)[1])["text"] == ""


@pytest.mark.parametrize(
    "payload",
    [
        '{"text":"one","text":"two","revision":0}',
        '{"text":"one","revision":"0"}',
        '{"text":"one","revision":0,"unknown":true}',
    ],
)
def test_invalid_draft_preserves_previous_text(studio, wav_factory, payload):
    job = submit(studio, wav_factory())
    route = f"/api/jobs/{job['id']}/draft"
    assert (
        request(studio, "PUT", route, payload, headers={"Content-Type": "application/json"})[0]
        == 400
    )
    assert json.loads(request(studio, "GET", route)[1])["revision"] == 0


def test_restart_marks_unfinished_legacy_job_interrupted_and_preserves_corruption(tmp_path):
    from uuid import uuid4

    root = tmp_path / "history"
    identifier = str(uuid4())
    directory = root / identifier
    directory.mkdir(parents=True)
    saved = {
        "id": identifier,
        "status": "running",
        "backend": "mock",
        "mode": "short",
        "completed_chunks": 0,
        "total_chunks": 0,
        "files": {},
    }
    (directory / "status.json").write_text(json.dumps(saved))
    broken = root / str(uuid4())
    broken.mkdir()
    (broken / "status.json").write_bytes(b'{"status":')
    state = StudioState(root, AppConfig(), ModelRegistry())
    try:
        assert state.get(identifier)["status"] == "interrupted"
        assert state.active is None and state.store.warnings
        assert (broken / "status.json").read_bytes() == b'{"status":'
        assert state.get(identifier)["result"] is None
    finally:
        state.close()


def test_output_directory_has_one_owner(tmp_path):
    root = tmp_path / "owned"
    first = StudioState(root, AppConfig(), ModelRegistry())
    try:
        with pytest.raises(ValueError, match="owns"):
            StudioState(root, AppConfig(), ModelRegistry())
    finally:
        first.close()
    second = StudioState(root, AppConfig(), ModelRegistry())
    second.close()


@pytest.mark.parametrize("mode", ["short", "long"])
def test_cancel_waits_for_active_inference_and_stops_remaining_work(studio, wav_factory, mode):
    started, release, unloaded = Event(), Event(), Event()
    calls = []
    in_call = False

    class Blocking(MockBackend):
        def transcribe(self, audio, config):
            nonlocal in_call
            in_call = True
            calls.append(1)
            started.set()
            release.wait(timeout=3)
            in_call = False
            return super().transcribe(audio, config)

        def unload(self):
            assert not in_call
            super().unload()
            unloaded.set()

    state = studio[1]
    state.registry = ModelRegistry()
    state.registry.register("mock", Blocking)
    body = wav_factory(frames=36000).read_bytes()
    try:
        status, body_id = request(studio, "POST", "/api/jobs?backend=mock&mode=" + mode, body)
        identifier = json.loads(body_id)["id"]
        assert status == 202 and started.wait(timeout=1)
        route = f"/api/jobs/{identifier}/cancel"
        assert request(studio, "POST", route)[0] == 202
        assert state.get(identifier)["status"] == "cancelling"
        assert state.active == identifier and not unloaded.is_set()
        assert (
            request(
                studio,
                "POST",
                "/api/jobs?backend=mock&mode=short",
                b"",
                headers={"Content-Length": "1"},
            )[0]
            == 409
        )
    finally:
        release.set()
    job = wait_job(studio, identifier)
    assert job["status"] == "cancelled" and job["result"] is None and not job["files"]
    assert unloaded.wait(timeout=1) and len(calls) == 1
    assert not (state.root / identifier / "exports").exists()
    assert request(studio, "POST", route)[0] == 409


def test_queued_cancel_never_loads_model(studio, wav_factory):
    release = Event()
    state = studio[1]
    state.pool.submit(lambda: release.wait(timeout=3))
    try:
        status, body = request(
            studio, "POST", "/api/jobs?backend=mock&mode=short", wav_factory().read_bytes()
        )
        identifier = json.loads(body)["id"]
        assert status == 202
        assert request(studio, "POST", f"/api/jobs/{identifier}/cancel")[0] == 202
    finally:
        release.set()
    assert wait_job(studio, identifier)["status"] == "cancelled"
    assert not state.registry.list()[0]["loaded"]


def test_retry_creates_a_new_job_and_explicit_delete_frees_history(studio, wav_factory):
    failed = submit(studio, wav_factory(frames=16000 * 31))
    identifier = failed["id"]
    assert failed["status"] == "failed"
    assert request(studio, "POST", f"/api/jobs/{identifier}/retry")[0] == 202
    deadline = monotonic() + 2
    while studio[1].active and monotonic() < deadline:
        sleep(0.01)
    jobs = list(studio[1].jobs.values())
    retried = next(job for job in jobs if job["id"] != identifier)
    assert retried["retry_of"] == identifier and retried["status"] == "failed"
    assert studio[1].get(identifier)["status"] == "failed"
    assert request(studio, "DELETE", f"/api/jobs/{identifier}")[0] == 200
    assert not (studio[1].root / identifier).exists()
    assert request(studio, "GET", f"/api/jobs/{identifier}")[0] == 404
    assert (studio[1].root / retried["id"]).exists()


@pytest.mark.parametrize(
    "method,suffix", [("POST", "/cancel"), ("POST", "/retry"), ("PUT", "/draft"), ("DELETE", "")]
)
def test_new_mutating_routes_require_token_and_same_origin(studio, method, suffix):
    route = "/api/jobs/missing" + suffix
    assert request(studio, method, route, token=False)[0] == 403
    assert request(studio, method, route, headers={"Origin": "https://example.com"})[0] == 403


def test_history_and_storage_caps_are_enforced(studio, wav_factory):
    state = studio[1]
    state.store.limits = state.store.limits.model_copy(update={"max_jobs": 1})
    job = submit(studio, wav_factory())
    body = wav_factory().read_bytes()
    # These guards reject before reading audio. Sending a body can reset the response
    # connection on Windows; a declared length keeps the same preflight assertion.
    headers = {"Content-Length": str(len(body))}
    assert request(studio, "POST", "/api/jobs?backend=mock&mode=short", headers=headers)[0] == 409
    assert request(studio, "DELETE", f"/api/jobs/{job['id']}")[0] == 200
    state.store.limits = state.store.limits.model_copy(update={"max_storage_bytes": 1})
    assert request(studio, "POST", "/api/jobs?backend=mock&mode=short", headers=headers)[0] == 507
    assert not state.jobs


def test_unsafe_stored_export_path_is_not_restored(tmp_path):
    from uuid import uuid4

    root = tmp_path / "unsafe"
    identifier = str(uuid4())
    directory = root / identifier
    directory.mkdir(parents=True)
    content = json.dumps(
        {
            "id": identifier,
            "status": "failed",
            "backend": "mock",
            "mode": "short",
            "files": {"json": "../../secret.json"},
        }
    ).encode()
    (directory / "status.json").write_bytes(content)
    state = StudioState(root, AppConfig(), ModelRegistry())
    try:
        assert not state.jobs and state.store.warnings
        assert (directory / "status.json").read_bytes() == content
    finally:
        state.close()


def test_storage_write_failure_is_visible_and_does_not_leave_busy_forever(
    studio, wav_factory, monkeypatch
):
    import io

    state = studio[1]
    blocked = Event()
    state.pool.submit(lambda: blocked.wait(timeout=2))
    identifier = state.submit(
        io.BytesIO(wav_factory().read_bytes()), wav_factory().stat().st_size, "mock", "short"
    )

    def disk_full(*args):
        raise OSError("private path must not appear in public status")

    monkeypatch.setattr(state.store, "write", disk_full)
    blocked.set()
    job = wait_job(studio, identifier)
    assert job["status"] == "failed" and job["persistence_warning"]
    assert "private path" not in json.dumps(job)
    deadline = monotonic() + 1
    while state.active and monotonic() < deadline:
        sleep(0.01)
    assert state.active is None and state.store.warnings


def test_draft_character_budget_and_terminal_action_guards(studio, wav_factory):
    job = submit(studio, wav_factory())
    route = f"/api/jobs/{job['id']}"
    studio[1].store.limits = studio[1].store.limits.model_copy(update={"max_draft_characters": 2})
    assert (
        request(
            studio,
            "PUT",
            route + "/draft",
            json.dumps({"text": "too long", "revision": 0}),
            headers={"Content-Type": "application/json"},
        )[0]
        == 413
    )
    assert request(studio, "POST", route + "/retry")[0] == 409
    assert request(studio, "POST", route + "/cancel")[0] == 409
    assert json.loads(request(studio, "GET", route + "/draft")[1])["revision"] == 0


def test_interrupted_recovery_remains_visible_when_disk_quota_is_exceeded(tmp_path):
    from uuid import uuid4

    from persianasr.studio_storage import StudioLimits

    root = tmp_path / "full-history"
    identifier = str(uuid4())
    directory = root / identifier
    directory.mkdir(parents=True)
    raw = json.dumps(
        {"id": identifier, "status": "running", "backend": "mock", "mode": "short", "files": {}}
    ).encode()
    (directory / "status.json").write_bytes(raw)
    state = StudioState(
        root, AppConfig(), ModelRegistry(), limits=StudioLimits(max_storage_bytes=1)
    )
    try:
        assert state.get(identifier)["status"] == "interrupted"
        assert state.get(identifier)["persistence_warning"]
        assert (directory / "status.json").read_bytes() == raw
    finally:
        state.close()


def test_explicit_retry_releases_initialization_quarantine(studio, wav_factory):
    attempts = []

    class InitiallyUnavailable(MockBackend):
        def load(self):
            attempts.append(1)
            if len(attempts) == 1:
                raise RuntimeError("unavailable")
            super().load()

    state = studio[1]
    state.registry = ModelRegistry()
    state.registry.register("mock", InitiallyUnavailable)
    failed = submit(studio, wav_factory())
    assert failed["status"] == "failed" and state.registry.list()[0]["failure"]
    deadline = monotonic() + 1
    while state.active and monotonic() < deadline:
        sleep(0.01)
    code, body = request(studio, "POST", f"/api/jobs/{failed['id']}/retry")
    assert code == 202
    retried = wait_job(studio, json.loads(body)["id"])
    assert retried["status"] == "done" and len(attempts) == 2
    assert state.get(failed["id"])["status"] == "failed"


def test_a1_profile_http_rejects_unknown_mismatch_and_disabled(studio, wav_factory):
    server, state = studio
    source = wav_factory().read_bytes()
    for query in (
        "profile=unknown&mode=short",
        "profile=small-gpu-strict&mode=short",
        "profile=small-cpu&backend=mock&mode=short",
        "profile=small-cpu&profile=small-cpu&mode=short",
    ):
        status, body = request(studio, "POST", "/api/jobs?" + query, source)
        assert status == 400
    assert not state.jobs


def test_a1_legacy_http_exposes_sidecar_without_changing_stored_job(studio, wav_factory):
    server, state = studio
    job = submit(studio, wav_factory())
    status, body = request(studio, "GET", "/api/jobs/" + job["id"])
    public = json.loads(body)
    assert status == 200 and public["execution"]["requested"] is None
    assert public["execution"]["actual_model_id"] == public["result"]["model"]["id"]
    stored = json.loads(state.store.path(job["id"], "status.json").read_text(encoding="utf-8"))
    assert "execution" not in stored
    assert stored["schema_version"] == "studio-job-1.0"


@pytest.mark.parametrize("query", ["backend=mock&mode=auto", "backend=mock"])
def test_b1_auto_http_upload_above_30_seconds(studio, wav_factory, query):
    path = wav_factory(frames=31 * 16000)
    status, body = request(studio, "POST", "/api/jobs?" + query, path.read_bytes())
    assert status == 202
    job = wait_job(studio, json.loads(body)["id"])
    assert job["status"] == "done" and job["mode"] == "long"
    assert job["routing"]["resolved_mode"] == "long"
    assert job["routing"]["total_chunks"] == 31
    assert job["completed_chunks"] == job["total_chunks"] == 31


@pytest.mark.parametrize("suffix", ["transcript", "region-draft", "region-subtitles/srt"])
def test_b2_versioned_routes_require_token_and_reject_external_origin(studio, suffix):
    route = "/api/jobs/missing/" + suffix
    assert request(studio, "GET", route, token=False)[0] == 403
    assert request(studio, "GET", route, headers={"Origin": "https://external.example"})[0] == 403


def test_b2_http_transcript_and_region_draft_boundary(studio, wav_factory):
    job = submit(studio, wav_factory())
    route = "/api/jobs/" + job["id"]
    code, body = request(studio, "GET", route + "/transcript")
    assert code == 200
    t = json.loads(body)
    assert t["schema_version"] == "persianasr-transcript-1.0" and t["alignment_complete"]
    assert "transcript" not in json.loads(
        studio[1].store.path(job["id"], "status.json").read_text()
    )
    edits = {r["id"]: r["text"] + " ویرایش" for r in t["regions"]}
    data = json.dumps(
        {
            "text": "".join(edits[r["id"]] for r in t["regions"]),
            "region_texts": edits,
            "revision": 0,
        }
    )
    headers = {"Content-Type": "application/json"}
    assert (
        request(studio, "PUT", route + "/region-draft", data, headers=headers, token=False)[0]
        == 403
    )
    code, saved = request(studio, "PUT", route + "/region-draft", data, headers=headers)
    assert code == 200 and json.loads(saved)["revision"] == 1
    assert json.loads(request(studio, "GET", route + "/draft")[1])["revision"] == 0
    assert request(studio, "PUT", route + "/region-draft", data, headers=headers)[0] == 409
    for kind in ("srt", "vtt"):
        assert request(studio, "GET", route + "/region-subtitles/" + kind)[0] == 200
    assert (
        request(
            studio,
            "PUT",
            route + "/region-draft",
            data,
            headers={**headers, "Origin": "https://external.example"},
        )[0]
        == 403
    )


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_b3_partial_endpoint_keeps_token_and_origin_guards(studio, method):
    path = "/api/jobs/missing/partial"
    assert request(studio, method, path, token=False)[0] == 403
    assert request(studio, method, path, headers={"Origin": "https://external.example"})[0] == 403


def test_b3_failed_long_job_partial_contract_and_retry_reuse(studio, wav_factory):
    from persianasr.errors import BackendError

    class Fault(MockBackend):
        calls = 0

        def transcribe(self, audio, config):
            self.calls += 1
            if self.calls == 2:
                raise BackendError("controlled HTTP chunk failure")
            return super().transcribe(audio, config)

    state = studio[1]
    state.registry = ModelRegistry()
    state.registry.register("mock", Fault)
    state.models = state.registry.list()
    job = submit(studio, wav_factory(frames=31 * 16000), "auto")
    assert job["status"] == "failed" and job["result"] is None and not job["files"]
    route = "/api/jobs/" + job["id"]
    code, body = request(studio, "GET", route + "/partial")
    p = json.loads(body)
    assert (
        code == 200
        and p["schema_version"] == "studio-partial-result-1.0"
        and p["complete"] is False
    )
    assert len(p["completed"]) == 1 and len(p["missing"]) == 30 and len(p["chunks"]) == 1
    assert request(studio, "GET", route + "/files/json")[0] == 404
    assert request(studio, "GET", route + "/transcript")[0] == 404
    assert request(studio, "GET", route + "/subtitles/srt")[0] == 409
    assert json.loads(request(studio, "GET", route + "/recovery")[1])["retry_available"]
    code, body = request(studio, "POST", route + "/retry")
    assert code == 202
    child = wait_job(studio, json.loads(body)["id"])
    assert child["status"] == "done" and child["retry_of"] == job["id"]
    assert (
        child["checkpoints"]["reused_chunks"] == 1
        and request(studio, "GET", route + "/partial")[0] == 200
    )
    assert request(studio, "GET", "/api/jobs/" + child["id"] + "/partial")[0] == 409


def test_b3_partial_http_body_obeys_exact_export_byte_limit(studio, wav_factory):
    from persianasr.errors import BackendError

    class Fault(MockBackend):
        calls = 0

        def transcribe(self, audio, config):
            self.calls += 1
            if self.calls == 2:
                raise BackendError("controlled quota fixture")
            return super().transcribe(audio, config)

    state = studio[1]
    state.registry = ModelRegistry()
    state.registry.register("mock", Fault)
    state.models = state.registry.list()
    job = submit(studio, wav_factory(frames=31 * 16000), "auto")
    route = "/api/jobs/" + job["id"] + "/partial"
    code, body = request(studio, "GET", route)
    assert code == 200
    state.store.limits = state.store.limits.model_copy(update={"max_export_bytes": len(body) - 1})
    assert request(studio, "GET", route)[0] == 413
    state.store.limits = state.store.limits.model_copy(update={"max_export_bytes": len(body)})
    code, repeated = request(studio, "GET", route)
    assert code == 200 and len(repeated) == len(body)


# C1.1 foundation routes retain the Studio security and bounded JSON boundary.
def test_c11_meeting_http_foundation_review(studio, wav_factory):
    from persianasr.meeting import MockAnalysisProvider
    from persianasr.studio_meeting import generate

    job = submit(studio, wav_factory())
    path = "/api/jobs/" + job["id"] + "/meeting-report"
    status, raw = request(studio, "GET", path)
    assert status == 200
    assert json.loads(raw)["generation_available"] is False
    assert request(studio, "POST", path)[0] == 503
    assert request(studio, "POST", path + "?provider=mock")[0] == 400
    assert request(studio, "POST", path, b"{}")[0] == 400
    report = generate(studio[1], job["id"], provider=MockAnalysisProvider())
    body = {
        k: report[k]
        for k in (
            "revision",
            "source_fingerprint",
            "executive_summary",
            "main_topics",
            "decisions",
            "action_items",
            "warnings",
            "review_status",
        )
    }
    body.update(executive_summary="Manual foundation review", review_status="reviewed")
    headers = {"Content-Type": "application/json"}
    status, raw = request(studio, "PUT", path, json.dumps(body), headers=headers)
    assert status == 200 and json.loads(raw)["revision"] == 2
    assert request(studio, "PUT", path, json.dumps(body), headers=headers)[0] == 409
    status, raw = request(studio, "GET", path)
    assert status == 200 and json.loads(raw)["report"]["review_status"] == "reviewed"
    body.update(revision=2, source_fingerprint="invalid")
    assert request(studio, "PUT", path, json.dumps(body), headers=headers)[0] == 409
    assert request(studio, "PUT", path, "{}", headers=headers)[0] == 400
    assert request(studio, "PUT", path, "{}")[0] == 415
    for method in ("GET", "POST", "PUT"):
        assert request(studio, method, path, token=False)[0] == 403
        assert (
            request(studio, method, path, headers={"Origin": "https://external.invalid"})[0] == 403
        )
    assert request(studio, "GET", "/meeting.js")[0] == 200


def test_c11_meeting_request_limits(studio, wav_factory):
    job = submit(studio, wav_factory())
    path = "/api/jobs/" + job["id"] + "/meeting-report"
    assert (
        request(
            studio,
            "PUT",
            path,
            None,  # Reject oversized framing before any body is sent; avoids Windows TCP reset.
            headers={
                "Content-Type": "application/json",
                "Content-Length": str(studio[1].store.limits.max_record_bytes + 1),
            },
        )[0]
        == 413
    )


def test_c13b_generation_origin_survives_edits_and_tracks_regeneration(studio, wav_factory):
    from persianasr.meeting import AnalysisContent, MockAnalysisProvider, ReportWrite
    from persianasr.studio_meeting import generate, read_report, update_report

    class Provider(MockAnalysisProvider):
        mode = "fallback_needs_review"

        def infer(self, source, source_chunks):
            return AnalysisContent(
                executive_summary="Test only", synthesis_status=self.mode
            ).model_dump_json()

    job = submit(studio, wav_factory())
    assert read_report(studio[1], job["id"])["generation_synthesis_status"] is None
    provider = Provider()
    original = generate(studio[1], job["id"], provider=provider)
    body = {key: original[key] for key in ReportWrite.model_fields}
    # A client can edit synthesis_status; it cannot rewrite the original generation record.
    body.update(synthesis_status="draft", review_status="edited")
    update_report(studio[1], job["id"], ReportWrite.model_validate_json(json.dumps(body)))
    result = read_report(studio[1], job["id"])
    assert result["report"]["synthesis_status"] == "draft"
    assert result["generation_synthesis_status"] == "fallback_needs_review"
    assert result["generation_revision"] == 1
    provider.mode = "draft"
    generated = generate(studio[1], job["id"], provider=provider)
    result = read_report(studio[1], job["id"])
    assert generated["report_id"] != original["report_id"]
    assert result["generation_synthesis_status"] == "draft"
    assert result["generation_revision"] == 3


def test_c12b_async_report_progress_and_worker_admission(studio, wav_factory, monkeypatch):
    from types import SimpleNamespace

    import persianasr.studio_meeting_service as service
    from persianasr.meeting import AnalysisContent, MockAnalysisProvider, ProviderIdentity
    from persianasr.studio_meeting_service import MeetingService

    started, release = Event(), Event()

    class Controlled(MockAnalysisProvider):
        identity = ProviderIdentity(
            provider="contract-only", model="fixture", revision="1", simulated=False
        )

        def progress(self, **fields):
            pass

        def infer(self, source, source_chunks):
            started.set()
            release.wait(5)
            return AnalysisContent(executive_summary="گزارش آزمایشی قرارداد").model_dump_json()

    monkeypatch.setattr(service, "LlamaMeetingProvider", lambda *args, **kwargs: Controlled())
    job = submit(studio, wav_factory())
    studio[1].meeting_service = MeetingService(studio[1], SimpleNamespace(model_id="fixture"))
    path = "/api/jobs/" + job["id"]
    try:
        assert request(studio, "POST", path + "/meeting-report")[0] == 202
        assert started.wait(2)
        status, body = request(studio, "GET", path + "/meeting-analysis")
        assert status == 200 and json.loads(body)["status"] == "running"
        assert (
            request(studio, "POST", "/api/jobs?backend=mock", wav_factory().read_bytes())[0] == 409
        )
        assert request(studio, "POST", path + "/meeting-report")[0] == 409
        assert request(studio, "GET", path + "/meeting-analysis", token=False)[0] == 403
    finally:
        release.set()
    studio[1].pool.submit(lambda: None).result(timeout=5)
    status, body = request(studio, "GET", path + "/meeting-report")
    saved = json.loads(body)
    assert saved["generation_available"] and saved["report"]["review_status"] == "needs_review"
    assert saved["analysis"]["status"] == "completed"
    assert not studio[1].analysis_busy
    assert not any(m["loaded"] for m in studio[1].registry.list())


def test_c12b_cancel_preserves_previous_report(studio, wav_factory, monkeypatch):
    from types import SimpleNamespace

    import persianasr.studio_meeting_service as service
    from persianasr.meeting import MockAnalysisProvider, ProviderIdentity
    from persianasr.studio_meeting import generate
    from persianasr.studio_meeting_service import MeetingService

    entered = Event()

    class Cancelled(MockAnalysisProvider):
        identity = ProviderIdentity(
            provider="contract-only", model="fixture", revision="1", simulated=False
        )

        def __init__(self, cancel):
            self.cancel = cancel

        def infer(self, *args):
            entered.set()
            self.cancel.wait(5)
            raise RuntimeError("cancelled fixture")

    monkeypatch.setattr(service, "LlamaMeetingProvider", lambda config, cancel: Cancelled(cancel))
    job = submit(studio, wav_factory())
    generate(studio[1], job["id"], provider=MockAnalysisProvider())
    path = studio[1].store.path(job["id"], "meeting-report.v1.json")
    before = path.read_bytes()
    studio[1].meeting_service = MeetingService(studio[1], SimpleNamespace(model_id="fixture"))
    endpoint = "/api/jobs/" + job["id"]
    assert request(studio, "POST", endpoint + "/meeting-report")[0] == 202
    assert entered.wait(2)
    assert request(studio, "POST", endpoint + "/meeting-cancel", token=False)[0] == 403
    assert request(studio, "POST", endpoint + "/meeting-cancel")[0] == 202
    studio[1].pool.submit(lambda: None).result(timeout=5)
    status, body = request(studio, "GET", endpoint + "/meeting-analysis")
    assert status == 200 and json.loads(body)["status"] == "cancelled"
    assert not studio[1].analysis_busy and path.read_bytes() == before


def test_c12c_reviewed_report_blocks_native_admission(studio, wav_factory):
    from types import SimpleNamespace

    from persianasr.meeting import MockAnalysisProvider, ReportWrite
    from persianasr.studio_meeting import generate, update_report
    from persianasr.studio_meeting_service import MeetingService

    job = submit(studio, wav_factory())
    report = generate(studio[1], job["id"], provider=MockAnalysisProvider())
    body = {k: report[k] for k in ReportWrite.model_fields}
    body["review_status"] = "reviewed"  # Simulated security fixture, not a quality judgment.
    update_report(studio[1], job["id"], ReportWrite.model_validate_json(json.dumps(body)))
    path = studio[1].store.path(job["id"], "meeting-report.v1.json")
    before = path.read_bytes()
    studio[1].meeting_service = MeetingService(studio[1], SimpleNamespace(model_id="fixture"))
    status, _ = request(studio, "POST", "/api/jobs/" + job["id"] + "/meeting-report")
    assert status == 409 and path.read_bytes() == before
    assert not studio[1].analysis_busy
