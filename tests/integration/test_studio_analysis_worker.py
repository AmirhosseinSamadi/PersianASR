import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

import pytest
from test_studio import request, submit
from test_studio_intelligence import get, original_bytes, put, running, write_body
from test_studio_meeting_inference import synthetic_regions

from persianasr.meeting import MockAnalysisProvider, ReportWrite
from persianasr.meeting_local import RuntimeCleanupError
from persianasr.meeting_resources import MIN_AVAILABLE_RAM
from persianasr.studio_intelligence import FILENAME, _current
from persianasr.studio_meeting import generate, update_report
from persianasr.studio_meeting_service import MeetingService
from persianasr.studio_storage import StudioRequestError


def terminal(state, identifier):
    state.pool.submit(lambda: None).result(timeout=10)
    return state.controlled_analysis.status(identifier)


def edit_source(studio, identifier, source, *, region=None):
    texts = {r.id: r.text for r in source.regions}
    if region:
        texts[region.id] = "متن ویرایش‌شده"
    assert (
        put(
            studio,
            f"/api/jobs/{identifier}/region-draft",
            {"revision": 0, "text": "".join(texts.values()), "region_texts": texts},
        )[0]
        == 200
    )


@pytest.fixture
def worker_case(tmp_path, wav_factory, meeting_examples, replay_adapter_case):
    with running(
        tmp_path / "replay", synthetic_regions(meeting_examples[0]), analysis_replay=True
    ) as studio:
        audio = wav_factory(frames=240000)
        job = submit(studio, audio)
        assert job["status"] == "done"
        identifier = job["id"]
        state = studio[1]
        _, source = _current(state, identifier)
        _, frames, _, _, expected = replay_adapter_case(0, source)
        yield studio, identifier, source, frames, expected


@pytest.mark.parametrize("index", [0, 1])
def test_generated_report_through_worker_and_reopened_workspace(
    index, tmp_path, wav_factory, meeting_examples, replay_adapter_case, replay_provider
):
    root = tmp_path / "replay"
    with running(root, synthetic_regions(meeting_examples[index]), analysis_replay=True) as studio:
        job = submit(studio, wav_factory(frames=(15 + index * 5) * 16000))
        assert job["status"] == "done", job.get("error")
        identifier = job["id"]
        state = studio[1]
        transcript, source = _current(state, identifier)
        baseline = original_bytes(state, identifier)
        _, frames, _, _, expected = replay_adapter_case(index, source)
        settings = {}
        if index == 0:
            first = frames[0]["body"]
            first["outcomes"] = [
                outcome for frame in frames for outcome in frame["body"]["outcomes"]
            ]
            frames = frames[:1]
            settings = {"max_regions_per_batch": len(source.regions)}
        worker = state.controlled_analysis
        seen = []

        def observe(_, payload):
            seen.append(worker.status(identifier))
            assert all(not model["loaded"] for model in state.registry.list())
            assert payload["batch"] == len(seen)

        provider = replay_provider(frames, on_completion=observe, **settings)
        queued = worker.start_replay(identifier, provider)
        assert queued["status"] == "queued"
        assert queued["source"] == expected["source"]
        result = terminal(state, identifier)
        assert result["status"] == "completed"
        assert result["stage"] == "saved"
        assert result["report_revision"] == 1
        assert result["processed_regions"] == result["source_regions"] == len(source.regions)
        assert result["processed_batches"] == result["prepared_batches"] == (1 if not index else 4)
        assert result["simulated"] is True and provider.closes == provider.opens == len(seen)
        assert all(view["stage"] == "processing_chunks" for view in seen)
        assert not any(
            r.text in json.dumps([result, *seen], ensure_ascii=False) for r in source.regions
        )
        assert not provider.frames
        assert original_bytes(state, identifier) == baseline
        route = f"/api/jobs/{identifier}/meeting-intelligence"
        actual = get(studio, route)
        assert actual["source_state"] == "current"
        report = actual["report"]
        assert report["facts"] == expected["facts"]
        assert report["quality"]["abstentions"] == expected["quality"]["abstentions"]
        assert report["overview"]["duration_seconds"] == transcript.duration_seconds
        assert report["generation"]["provider"]["simulated"] is True
        assert report["quality"]["review"]["status"] == "needs_review"
        ack = {
            "expected_source_fingerprint": source.fingerprint,
            "expected_revision": 1,
            "acknowledge_uncertainty": True,
        }
        assert put(studio, route + "-review", ack)[0] == 409
        if index:
            assert actual["views"]["decisions"]["conditional"] == ["b-f4"]
            assert actual["views"]["actions"]["conditional"] == ["b-f7"]
        action = next(f for f in report["facts"] if f["id"] == ("b-f7" if index else "a-f7"))
        assert action["deadline"] is None
        if not index:
            assert action["owner"] is None
        quoted = next(f for f in report["facts"] if len(f["evidence"]) > 1)["evidence"][-1]
        original_region = next(r for r in source.regions if r.id == quoted["region_id"])
        edit_source(studio, identifier, source, region=original_region)
    with running(root) as studio:
        assert studio[1].controlled_analysis.status(identifier) == {"status": "idle"}
        reopened = get(studio, route)
        assert reopened["source_state"] == "stale" and reopened["report"] == report
        assert get(studio, route + "-history")["revisions"][0]["revision"] == 1
        query = f"-region?revision=1&region={quoted['region_id']}"
        historical = get(studio, route + query)
        assert historical["region"]["text"] == original_region.text
        assert historical["source"] == expected["source"]
        assert request(studio, "POST", f"/api/jobs/{identifier}/meeting-report")[0] == 503


@pytest.mark.parametrize("change", ["source", "report", "review", "legacy_edit", "legacy_review"])
def test_worker_preserves_concurrent_source_and_history(worker_case, replay_provider, change):
    studio, identifier, source, frames, expected = worker_case
    state = studio[1]
    route = f"/api/jobs/{identifier}/meeting-intelligence"
    worker = state.controlled_analysis
    if change.startswith("legacy"):
        old_legacy = generate(state, identifier, provider=MockAnalysisProvider())
    body = write_body(expected, source)
    assert put(studio, route, body)[0] == 200
    saved = state.store.path(identifier, FILENAME)
    committed = saved.read_bytes()
    legacy_bytes = None

    def mutate(_, payload):
        nonlocal committed, legacy_bytes
        if payload["batch"] != 1:
            return
        if change == "source":
            edit_source(studio, identifier, source)  # Identical text still changes the revision.
        elif change == "review":
            assert (
                put(
                    studio,
                    route + "-review",
                    {
                        "expected_revision": 1,
                        "expected_source_fingerprint": source.fingerprint,
                        "acknowledge_uncertainty": True,
                    },
                )[0]
                == 200
            )
        elif change == "report":
            edit = dict(
                body, expected_revision=1, overview=dict(body["overview"], title="عنوان تازه")
            )
            assert put(studio, route, edit)[0] == 200
        else:
            fields = {key: old_legacy[key] for key in ReportWrite.model_fields}
            fields["executive_summary"] = "ویرایش نسخهٔ قدیمی"
            fields["review_status"] = "reviewed" if change == "legacy_review" else "edited"
            update_report(state, identifier, ReportWrite.model_validate_json(json.dumps(fields)))
            legacy_bytes = state.store.path(identifier, "meeting-report.v1.json").read_bytes()
        committed = saved.read_bytes()

    provider = replay_provider(frames, on_completion=mutate)
    worker.start_replay(identifier, provider)
    result = terminal(state, identifier)
    assert result["status"] == "failed"
    assert (
        result["error"]
        == {
            "source": "source_changed",
            "report": "report_changed",
            "review": "review_protected",
            "legacy_edit": "report_changed",
            "legacy_review": "review_protected",
        }[change]
    )
    assert provider.metrics["status"] == "assembled"
    assert saved.read_bytes() == committed
    if change.startswith("legacy"):
        assert state.store.path(identifier, "meeting-report.v1.json").read_bytes() == legacy_bytes
    if change in ("review", "legacy_review"):
        with pytest.raises(StudioRequestError, match="Reviewed"):
            worker.start_replay(identifier, replay_provider(frames))
    assert not state.analysis_busy


@pytest.mark.parametrize(
    "failure,error",
    [
        ("provider", "provider_failed"),
        ("malformed", "malformed_extraction"),
        ("truncated", "provider_failed"),
        ("evidence", "invalid_evidence"),
        ("incomplete", "incomplete_coverage"),
        ("conversion", "unsupported_mapping"),
        ("coverage_at_commit", "incomplete_coverage"),
        ("evidence_at_commit", "invalid_report"),
        ("ram", "ram_floor"),
        ("gpu", "provider_failed"),
        ("replace", "persistence_failed"),
        ("quota", "persistence_failed"),
        ("termination", "worker_interrupted"),
    ],
)
def test_failure_preserves_committed_bytes_and_allows_retry(
    worker_case, replay_provider, monkeypatch, failure, error
):
    studio, identifier, source, frames, expected = worker_case
    state = studio[1]
    route = f"/api/jobs/{identifier}/meeting-intelligence"
    assert put(studio, route, write_body(expected, source))[0] == 200
    saved = state.store.path(identifier, FILENAME)
    committed = saved.read_bytes()
    batch = frames[:]
    settings = {}
    if failure == "provider":
        batch[1] = {"error": True}
    if failure == "malformed":
        batch[:0] = [{"raw": "{"}, {"raw": "{"}]
    if failure == "truncated":
        batch[0] = dict(batch[0], truncated=True)
    if failure in {"evidence", "incomplete", "conversion"}:
        batch = json.loads(json.dumps(batch))
        if failure == "evidence":
            batch[0]["body"]["outcomes"][0]["facts"][0]["evidence"][0]["quote"] = "نقل ساختگی"
        elif failure == "incomplete":
            batch[0]["body"]["outcomes"].pop()
        else:
            batch[1]["body"]["outcomes"][1]["facts"][0]["relations"] = []
    if failure == "ram":
        settings["samples"] = {"minimum_system_available_bytes": MIN_AVAILABLE_RAM - 1}
    if failure == "gpu":
        settings["samples"] = {
            "minimum_system_available_bytes": MIN_AVAILABLE_RAM,
            "peak_gpu_mib": 3585,
        }

    def interrupt(*args):
        raise SystemExit("private worker error")

    if failure == "termination":
        settings["on_completion"] = interrupt
    provider = replay_provider(batch, **settings)
    replace = Path.replace

    def fail_replace(path, target):
        if target == saved:
            raise OSError("private local storage path")
        return replace(path, target)

    def invalidate_after_assembly(*args, **kwargs):
        record = infer(*args, **kwargs)
        if failure == "coverage_at_commit":
            provider.metrics["processed_regions"] -= 1
            return record
        report = record.report
        first = report.facts[0]
        bad_ref = first.evidence[0].model_copy(update={"quote": "نقل ساختگی"})
        bad_fact = first.model_copy(update={"evidence": (bad_ref,)})
        return record.model_copy(
            update={"report": report.model_copy(update={"facts": (bad_fact, *report.facts[1:])})}
        )

    infer = provider.infer_canonical
    with monkeypatch.context() as patch:
        if failure in {"coverage_at_commit", "evidence_at_commit"}:
            patch.setattr(provider, "infer_canonical", invalidate_after_assembly)
        if failure == "replace":
            patch.setattr(Path, "replace", fail_replace)
        if failure == "quota":
            patch.setattr(
                state.store,
                "limits",
                state.store.limits.model_copy(update={"max_record_bytes": len(committed)}),
            )
        state.controlled_analysis.start_replay(identifier, provider)
        result = terminal(state, identifier)
    assert result["status"] == "failed" and result["error"] == error, result
    assert "report_revision" not in result
    assert "private worker error" not in json.dumps(result)
    assert "private local storage path" not in json.dumps(result)
    assert not state.analysis_busy and provider.closes == provider.opens
    assert saved.read_bytes() == committed
    state.controlled_analysis.start_replay(identifier, replay_provider(frames))
    assert terminal(state, identifier)["report_revision"] == 2
    assert get(studio, route + "?revision=1")["report"]["generation"]["mode"] == "manual"


def test_queued_and_running_cancellation_and_exclusive_admission(worker_case, replay_provider):
    studio, identifier, _, frames, _ = worker_case
    state = studio[1]
    worker = state.controlled_analysis
    gate = Event()
    state.pool.submit(gate.wait, 5)
    first = replay_provider(frames)
    try:
        worker.start_replay(identifier, first)
        assert worker.status(identifier)["status"] == "queued"
        with pytest.raises(StudioRequestError, match="active"):
            worker.start_replay(identifier, replay_provider(frames))
        assert worker.cancel_task(identifier)["status"] == "cancelling"
    finally:
        gate.set()
    assert terminal(state, identifier)["status"] == "cancelled" and first.opens == 0
    started, resume = Event(), Event()

    def hold(_, payload):
        if payload["batch"] == 1:
            started.set()
            assert resume.wait(5)

    second = replay_provider(frames, on_completion=hold)
    worker.start_replay(identifier, second)
    try:
        assert started.wait(5)
        assert worker.status(identifier)["stage"] == "processing_chunks"
        with pytest.raises(StudioRequestError, match="active"):
            MeetingService(state, None).start(identifier)
        assert request(studio, "POST", "/api/jobs?backend=mock", b"upload")[0] == 409
        assert worker.cancel_task(identifier)["status"] == "cancelling"
    finally:
        resume.set()
    assert terminal(state, identifier)["status"] == "cancelled"
    assert not state.store.path(identifier, FILENAME).exists()
    assert second.opens == second.closes == 1


def test_cancel_after_conversion_preserves_previous_revision(
    worker_case, replay_provider, monkeypatch
):
    studio, identifier, source, frames, expected = worker_case
    state = studio[1]
    worker = state.controlled_analysis
    route = f"/api/jobs/{identifier}/meeting-intelligence"
    assert put(studio, route, write_body(expected, source))[0] == 200
    saved = state.store.path(identifier, FILENAME)
    committed = saved.read_bytes()
    entered, resume = Event(), Event()
    provider = replay_provider(frames)
    progress = worker._progress

    def hold(attempt, *, stage, **counts):
        progress(attempt, stage=stage, **counts)
        if stage == "checking_persistence":
            entered.set()
            assert resume.wait(5)

    monkeypatch.setattr(worker, "_progress", hold)
    worker.start_replay(identifier, provider)
    try:
        assert entered.wait(5)
        assert worker.status(identifier)["stage"] == "checking_persistence"
        assert worker.cancel_task(identifier)["status"] == "cancelling"
    finally:
        resume.set()
    result = terminal(state, identifier)
    assert result["status"] == "cancelled" and "report_revision" not in result
    assert provider.metrics["status"] == "assembled" and saved.read_bytes() == committed


def test_cancel_while_atomic_replace_wins_returns_completed(
    worker_case, replay_provider, monkeypatch
):
    studio, identifier, _, frames, _ = worker_case
    state = studio[1]
    worker = state.controlled_analysis
    saved = state.store.path(identifier, FILENAME)
    entered, resume, cancelling = Event(), Event(), Event()
    replace = Path.replace

    def hold(path, target):
        if target == saved:
            entered.set()
            assert resume.wait(5)
        return replace(path, target)

    def cancel():
        cancelling.set()
        return worker.cancel_task(identifier)

    monkeypatch.setattr(Path, "replace", hold)
    worker.start_replay(identifier, replay_provider(frames))
    with ThreadPoolExecutor(max_workers=1) as executor:
        try:
            assert entered.wait(5)
            future = executor.submit(cancel)
            assert cancelling.wait(5)
            assert not future.done()
        finally:
            resume.set()
        result = future.result(timeout=5)
    assert result["status"] == "completed" and result["report_revision"] == 1
    assert get(studio, f"/api/jobs/{identifier}/meeting-intelligence")["report"]["revision"] == 1


def test_replay_requires_explicit_session_and_native_validation(
    tmp_path, wav_factory, replay_provider, worker_case
):
    studio, identifier, _, frames, _ = worker_case
    replay = replay_provider(frames)
    worker = studio[1].controlled_analysis
    with pytest.raises(StudioRequestError, match="native Studio"):
        worker.start(identifier, replay.config)
    with running(tmp_path / "ordinary") as ordinary:
        identifier = submit(ordinary, wav_factory())["id"]
        state = ordinary[1]
        with pytest.raises(StudioRequestError, match="isolated simulated"):
            state.controlled_analysis.start_replay(identifier, replay)
        state.controlled_analysis.start(identifier, replay.config)
        result = terminal(state, identifier)
        assert result["status"] == "failed" and result["error"] == "provider_failed"
        assert result["simulated"] is False and replay.opens == 0
        assert not state.store.path(identifier, FILENAME).exists()


def test_unverified_runtime_cleanup_retains_exclusive_slot(worker_case, replay_provider):
    studio, identifier, _, frames, _ = worker_case
    state, worker = studio[1], studio[1].controlled_analysis

    def cleanup_failure(*args):
        raise RuntimeCleanupError("Synthetic unconfirmed exit")

    worker.start_replay(identifier, replay_provider(frames, on_completion=cleanup_failure))
    result = terminal(state, identifier)
    assert result["status"] == "failed" and result["error"] == "runtime_cleanup_failed"
    assert state.analysis_busy and not state.store.path(identifier, FILENAME).exists()
    with pytest.raises(StudioRequestError, match="active"):
        worker.start_replay(identifier, replay_provider(frames))
