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
        if job["status"] in ("done", "failed"):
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
    status, body = request(studio, "GET", "/api/info")
    assert status == 200 and json.loads(body)["models"][0]["id"] == "mock"


@pytest.mark.parametrize("asset", ["recorder.js", "capture-worklet.js"])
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
        "/api/jobs?backend=mock",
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
