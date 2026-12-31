"""Exercise W1 through authenticated Studio HTTP and a fresh disk-backed Studio process state."""

import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from threading import Event, Thread

import pytest
from test_studio import request, submit

from persianasr.backends import BackendOutput
from persianasr.backends.mock import MockBackend
from persianasr.config import AppConfig
from persianasr.meeting import MockAnalysisProvider, ReportWrite
from persianasr.registry import ModelRegistry
from persianasr.schemas import Segment
from persianasr.studio import StudioServer, StudioState
from persianasr.studio_intelligence import FILENAME
from persianasr.studio_meeting import generate, prepare, read_report, update_report
from persianasr.studio_meeting_service import MeetingService
from persianasr.studio_storage import StudioRequestError
from persianasr.transcript import Candidate


@contextmanager
def running(root, regions=None, *, analysis_replay=False):
    class ExampleBackend(MockBackend):
        def transcribe(self, audio, config):
            if regions is None:
                return super().transcribe(audio, config)
            candidates = tuple(Candidate.capture(r["text"], r["start"], r["end"]) for r in regions)
            segments = tuple(
                Segment(start=r["start"], end=r["end"], raw_text=r["text"], display_text=r["text"])
                for r in regions
                if r["start"] is not None
            )
            return BackendOutput(
                raw_text="".join(r["text"] for r in regions),
                segments=segments,
                alignment_candidates=candidates,
            )

    registry = ModelRegistry()
    registry.register("mock", ExampleBackend)
    state = StudioState(root, AppConfig(), registry, analysis_replay=analysis_replay)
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


def put(studio, path, value):
    return request(
        studio,
        "PUT",
        path,
        json.dumps(value, ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json"},
    )


def get(studio, path):
    code, raw = request(studio, "GET", path)
    assert code == 200, raw
    return json.loads(raw)


def write_body(report, source):
    return {
        "expected_revision": 0,
        "expected_source_fingerprint": source.fingerprint,
        "overview": {k: v for k, v in report["overview"].items() if k != "duration_seconds"},
        "facts": report["facts"],
        "presentation": {k: report["presentation"][k] for k in ("quick_recap", "topics")},
        "assessed_region_ids": [r.id for r in source.regions],
        "abstentions": report["quality"]["abstentions"],
    }


def original_bytes(state, identifier):
    directory = state.store.path(identifier)
    return {
        p.relative_to(directory): p.read_bytes()
        for p in directory.rglob("*")
        if p.is_file() and p.name not in (FILENAME, "meeting-intelligence.v1.tmp")
    }


@pytest.mark.parametrize("index", [0, 1])
def test_worked_meeting_restart_and_history(
    index, tmp_path, wav_factory, meeting_examples, bound_example
):
    example = meeting_examples[index]
    root = tmp_path / "studio"
    # Use the ordinary short-job path. The unit fixture checks the unscaled example.
    regions = [
        dict(r, start=r["start"] / 4, end=r["end"] / 4) if r["start"] is not None else r
        for r in example["source_snapshot"]["regions"]
    ]
    duration = example["report"]["overview"]["duration_seconds"] // 4
    with running(root, regions) as studio:
        state = studio[1]
        job = submit(studio, wav_factory(frames=16000 * duration))
        assert job["status"] == "done", job.get("error")
        identifier = job["id"]
        base = "/api/jobs/" + identifier
        route = base + "/meeting-intelligence"
        source = prepare(state, identifier)
        edits = {r.id: r.text for r in source.regions}
        draft = {
            "revision": 0,
            "title": example["report"]["overview"]["title"],
            "text": "".join(edits.values()),
            "region_texts": edits,
        }
        for revision in range(example["source_snapshot"]["draft_revision"]):
            draft["revision"] = revision
            assert put(studio, base + "/region-draft", draft)[0] == 200
        source = prepare(state, identifier)
        expected = bound_example(example, source)["report"]
        expected["overview"]["duration_seconds"] = duration
        legacy = generate(state, identifier, provider=MockAnalysisProvider())
        old_bytes = original_bytes(state, identifier)
        empty = get(studio, route)
        assert empty == {
            "report": None,
            "current_source_fingerprint": source.fingerprint,
            "source_state": None,
            "views": None,
            "evidence_index": [],
        }
        body = write_body(expected, source)
        assert request(studio, "GET", route, token=False)[0] == 403
        assert put(studio, route, dict(body, source=expected["source"]))[0] == 400
        code, raw = put(studio, route, body)
        assert code == 200, raw
        report = json.loads(raw)
        for key in expected.keys() - {"created_at", "updated_at", "report_id"}:
            assert report[key] == expected[key]
        assert original_bytes(state, identifier) == old_bytes
        first = get(studio, route)
    with running(root) as studio:
        state = studio[1]
        assert get(studio, route + "?revision=1") == first
        assert get(studio, route)["report"] == report
        assert get(studio, base + "/meeting-report")["report"] == legacy
        assert original_bytes(state, identifier) == old_bytes
        regions = {r.id: r for r in source.regions}
        for ref in first["evidence_index"]:
            origin = regions[ref["region_id"]]
            assert ref["quote"] in origin.text and (ref["start"], ref["end"]) == (
                origin.start,
                origin.end,
            )
        assert request(studio, "GET", route + "?revision=999")[0] == 404
        assert request(studio, "GET", route + "?revision=1&revision=2")[0] == 400
        assert put(studio, route, body)[0] == 409
        sign = {
            "expected_source_fingerprint": source.fingerprint,
            "expected_revision": 1,
            "acknowledge_uncertainty": True,
        }
        assert put(studio, route + "-review", dict(sign, acknowledge_uncertainty=False))[0] == 400
        assert put(studio, route + "-review", sign)[0] == 200
        reviewed = get(studio, route)["report"]
        assert reviewed["quality"]["review"]["status"] == "reviewed"
        assert reviewed["quality"]["review"]["reviewed_at"] == reviewed["updated_at"]
        with pytest.raises(StudioRequestError, match="protected"):
            generate(state, identifier, provider=MockAnalysisProvider())
        assert put(studio, route, dict(body, expected_revision=2))[0] == 200
        assert get(studio, route)["report"] == reviewed
        body["overview"]["title"] = "بازبینی گزارش"
        code, raw = put(studio, route, dict(body, expected_revision=2))
        assert code == 200 and json.loads(raw)["revision"] == 3
        assert json.loads(raw)["quality"]["review"] == {
            "status": "needs_review",
            "reviewed_at": None,
            "note": None,
            "reviewer_label": None,
        }
        assert get(studio, route + "?revision=2")["report"] == reviewed
        assert original_bytes(state, identifier) == old_bytes
        draft["revision"] = source.draft_revision
        first_id = next(iter(edits))
        edits[first_id] = "متن اصلاح‌شده"
        draft.update(region_texts=edits, text="".join(edits.values()))
        assert put(studio, base + "/region-draft", draft)[0] == 200
        stale = get(studio, route + "?revision=1")
        assert (
            stale["source_state"] == "stale" and stale["evidence_index"] == first["evidence_index"]
        )
        assert stale["current_source_fingerprint"] != source.fingerprint
        assert (
            put(
                studio,
                route,
                dict(
                    body,
                    expected_revision=3,
                    expected_source_fingerprint=stale["current_source_fingerprint"],
                ),
            )[0]
            == 409
        )
        assert put(studio, route + "-review", dict(sign, expected_revision=3))[0] == 409
        audio = state.store.path(identifier, "input.wav")
        audio.rename(audio.with_name("synthetic-audio-backup"))
        text_only = get(studio, route + "?revision=1")
        assert text_only["source_state"] == "stale"
        assert [r["quote"] for r in text_only["evidence_index"]] == [
            r["quote"] for r in stale["evidence_index"]
        ]
        assert all(r["start"] is None and r["end"] is None for r in text_only["evidence_index"])
        state.store.path(identifier, "transcript.v1.json").rename(
            state.store.path(identifier, "synthetic-transcript-backup")
        )
        unavailable = get(studio, route + "?revision=2")
        assert unavailable["source_state"] == "unavailable" and unavailable["report"] == reviewed
        assert all(
            ref["start"] is None and ref["end"] is None for ref in unavailable["evidence_index"]
        )


@pytest.fixture
def simple(tmp_path, wav_factory):
    with running(tmp_path / "studio") as studio:
        job = submit(studio, wav_factory())
        identifier = job["id"]
        source = prepare(studio[1], identifier)
        route = "/api/jobs/" + identifier + "/meeting-intelligence"
        body = {
            "expected_revision": 0,
            "expected_source_fingerprint": source.fingerprint,
            "overview": {"meeting_date": None, "context_fact_ids": []},
            "facts": [],
            "presentation": {"quick_recap": [], "topics": []},
            "assessed_region_ids": [r.id for r in source.regions],
        }
        yield studio, identifier, route, body


def test_atomic_failure_and_limit(simple, monkeypatch):
    studio, identifier, route, body = simple
    assert put(studio, route, body)[0] == 200
    state = studio[1]
    path = state.store.path(identifier, FILENAME)
    original = path.read_bytes()
    body["expected_revision"] = 1
    body["overview"]["title"] = "ویرایش"
    replace = Path.replace

    def fail_once(self, target):
        if target == path:
            raise OSError("injected before atomic replacement")
        return replace(self, target)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "replace", fail_once)
        assert put(studio, route, body)[0] == 400
    assert path.read_bytes() == original and get(studio, route)["report"]["revision"] == 1
    with monkeypatch.context() as patch:
        patch.setattr(
            state.store,
            "limits",
            state.store.limits.model_copy(update={"max_record_bytes": len(original) + 50}),
        )
        assert put(studio, route, body)[0] == 413
    assert path.read_bytes() == original
    assert put(studio, route, body)[0] == 200
    assert get(studio, route + "?revision=1")["report"]["overview"]["title"] is None


def test_concurrent_writers_and_existing_exports(simple):
    studio, identifier, route, body = simple
    base = "/api/jobs/" + identifier
    paths = [
        "/audio",
        "/transcript",
        "/draft",
        "/region-draft",
        "/files/txt",
        "/files/json",
        "/files/srt",
        "/subtitles/srt",
        "/subtitles/vtt",
        "/region-subtitles/srt",
        "/region-subtitles/vtt",
    ]
    before = {p: request(studio, "GET", base + p) for p in paths}
    assert all(status == 200 for status, _ in before.values())
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(put, studio, route, body) for _ in range(2)]
        assert sorted(f.result()[0] for f in futures) == [200, 409]
    assert {p: request(studio, "GET", base + p) for p in paths} == before
    assert request(studio, "POST", base + "/meeting-report")[0] == 503


def test_unreadable_new_history_preserves_legacy(simple):
    studio, identifier, route, body = simple
    state = studio[1]
    legacy = generate(state, identifier, provider=MockAnalysisProvider())
    assert put(studio, route, body)[0] == 200
    path = state.store.path(identifier, FILENAME)
    original = json.loads(path.read_bytes())
    for raw in (
        b"{",
        b'{"versions":[],"versions":[]}',
        json.dumps(dict(original, schema_version="future")).encode(),
    ):
        path.write_bytes(raw)
        assert request(studio, "GET", route)[0] == 409
        assert put(studio, route, dict(body, expected_revision=1))[0] == 409
        assert path.read_bytes() == raw and read_report(state, identifier)["report"] == legacy


def test_legacy_review_blocks_creation(simple):
    studio, identifier, route, body = simple
    state = studio[1]
    legacy = generate(state, identifier, provider=MockAnalysisProvider())
    fields = {k: v for k, v in legacy.items() if k in ReportWrite.model_fields}
    fields["review_status"] = "reviewed"
    reviewed = update_report(state, identifier, ReportWrite.model_validate_json(json.dumps(fields)))
    before = original_bytes(state, identifier)
    assert put(studio, route, body)[0] == 409
    assert (
        original_bytes(state, identifier) == before
        and read_report(state, identifier)["report"] == reviewed
    )
    assert not state.store.path(identifier, FILENAME).exists()


def test_edit_admission(simple):
    studio, identifier, route, body = simple
    state = studio[1]
    sign = {
        "expected_source_fingerprint": body["expected_source_fingerprint"],
        "expected_revision": 1,
        "acknowledge_uncertainty": True,
    }
    for field in ("source", "generation", "revision", "quality", "views", "created_at"):
        assert put(studio, route, dict(body, **{field: "forged"}))[0] == 400
    assert put(studio, route, dict(body, expected_source_fingerprint="0" * 64))[0] == 409
    assert put(studio, route, dict(body, assessed_region_ids=["r-" + "a" * 32]))[0] == 400
    assert put(studio, route, dict(body, assessed_region_ids=[]))[0] == 200
    assert get(studio, route)["report"]["quality"]["source_coverage"] == "partial"
    assert put(studio, route + "-review", sign)[0] == 409
    assert (
        request(
            studio,
            "PUT",
            route,
            b'{"facts":[],"facts":[]}',
            headers={"Content-Type": "application/json"},
        )[0]
        == 400
    )
    state.store.write(
        state.store.path(identifier, "draft.json"), {"text": "synthetic unbound text"}
    )
    assert get(studio, route)["source_state"] == "unavailable"
    assert put(studio, route, dict(body, expected_revision=1))[0] == 409


def test_cross_format_review_during_legacy_generation(simple):
    studio, identifier, route, body = simple
    state = studio[1]
    assert put(studio, route, body)[0] == 200
    started, resume = Event(), Event()

    class WaitingProvider(MockAnalysisProvider):
        def infer(self, source, source_chunks):
            started.set()
            assert resume.wait(5)
            return super().infer(source, source_chunks)

    sign = {
        "expected_source_fingerprint": body["expected_source_fingerprint"],
        "expected_revision": 1,
        "acknowledge_uncertainty": True,
    }
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(generate, state, identifier, provider=WaitingProvider())
        try:
            assert started.wait(5)
            assert put(studio, route + "-review", sign)[0] == 200
        finally:
            resume.set()
        with pytest.raises(StudioRequestError, match="protected"):
            future.result()
    with pytest.raises(StudioRequestError, match="protected"):
        MeetingService(state, None).start(identifier)
    assert not state.store.path(identifier, "meeting-report.v1.json").exists()
    assert get(studio, route)["report"]["quality"]["review"]["status"] == "reviewed"


def test_workspace_history_and_exact_snapshot_region(simple):
    studio, identifier, route, body = simple
    old_source = prepare(studio[1], identifier)
    old_region = old_source.regions[0]
    assert get(studio, route + "-history") == {"revisions": []}
    assert put(studio, route, body)[0] == 200
    update = deepcopy(body)
    update["expected_revision"] = 1
    update["overview"]["title"] = "عنوان تازه"
    assert put(studio, route, update)[0] == 200
    result = get(studio, route + "-history")
    assert [item["revision"] for item in result["revisions"]] == [2, 1]
    assert result["revisions"][1]["review_status"] == "unreviewed"
    assert result["revisions"][0]["review_status"] == "needs_review"
    path = route + f"-region?revision=1&region={old_region.id}"
    original = get(studio, path)
    assert original["source"]["fingerprint"] == old_source.fingerprint
    assert original["region"] == {"id": old_region.id, "text": old_region.text}
    edits = {r.id: "ویرایش تازه" for r in old_source.regions}
    assert (
        put(
            studio,
            f"/api/jobs/{identifier}/region-draft",
            {"revision": 0, "text": "".join(edits.values()), "region_texts": edits},
        )[0]
        == 200
    )
    assert get(studio, path) == original
    assert get(studio, route + "?revision=1")["source_state"] == "stale"
    assert request(studio, "GET", path, token=False)[0] == 403
    assert request(studio, "GET", route + "-history", token=False)[0] == 403
    assert request(studio, "GET", path + "&revision=2")[0] == 400
    assert request(studio, "GET", route + "-region?revision=1&region=r-" + "0" * 32)[0] == 404


@pytest.mark.parametrize(
    "asset",
    [
        "intelligence.js",
        "intelligence.css",
        "assets/Vazirmatn-Regular.woff2",
        "assets/Vazirmatn-Bold.woff2",
        "assets/Vazirmatn-OFL.txt",
    ],
)
def test_production_workspace_assets(simple, asset):
    studio, *_ = simple
    status, data = request(studio, "GET", "/" + asset, token=False)
    assert status == 200 and data
    if asset.endswith(".woff2"):
        assert data.startswith(b"wOF2")
