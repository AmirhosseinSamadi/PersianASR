"""Replay acceptance on disposable jobs using the existing W1 write and W2 read paths."""

from pathlib import Path
from uuid import UUID

import pytest
from test_studio import request, submit
from test_studio_intelligence import get, put, running, write_body

from persianasr.meeting_intelligence import Overview, Preconditions
from persianasr.meeting_local import LocalInferenceError
from persianasr.studio_intelligence import (
    FILENAME,
    _commit,
    _current,
    _preconditions,
    history,
    protect_reviewed,
)
from persianasr.studio_meeting import history as legacy_history
from persianasr.studio_storage import StudioRequestError


def replay_and_append(studio, job, fixture, make_provider, *, on_completion=None, mutate=None):
    """Test harness only. A production admission/worker and commit path is future work."""
    _, state = studio
    with state.lock:
        transcript, snapshot = _current(state, job)
        saved = history(state, job)
        legacy = legacy_history(state, job)
        protect_reviewed(state, job)
        if legacy.versions and legacy.versions[-1].report.review_status == "reviewed":
            raise StudioRequestError(409, "Reviewed legacy report is protected")
        preconditions = Preconditions(
            expected_revision=len(saved.versions), expected_source_fingerprint=snapshot.fingerprint
        )
    _, frames, overview, presentation, expected = fixture(0, snapshot)
    if mutate:
        mutate(frames)
    provider = make_provider(frames, on_completion=on_completion)
    record = provider.infer_canonical(
        snapshot,
        overview=Overview.model_validate(
            overview.model_dump() | {"duration_seconds": transcript.duration_seconds}
        ),
        presentation=presentation,
        report_id=UUID(expected["report_id"]),
        revision=preconditions.expected_revision + 1,
        created_at=expected["created_at"],
    )
    with state.lock:
        try:
            protect_reviewed(state, job)
            _, current, current_history, _ = _preconditions(state, job, preconditions)
            if (
                provider.cancel.is_set()
                or current_history != saved
                or legacy_history(state, job) != legacy
            ):
                raise StudioRequestError(409, "Replay admission is no longer current")
            _commit(state, job, current_history, current, record.report)
        except (OSError, StudioRequestError) as exc:
            provider.metrics["persistence"] = "failed"
            provider.metrics["persistence_failure"] = type(exc).__name__
            raise
        provider.metrics["persistence"] = "committed"
    return record, provider.metrics


def synthetic_regions(example):
    return [
        dict(region, start=region["start"] / 4, end=region["end"] / 4)
        if region["start"] is not None
        else region
        for region in example["source_snapshot"]["regions"]
    ]


def test_replay_w1_append_and_w2_read(
    tmp_path, wav_factory, meeting_examples, replay_adapter_case, replay_provider
):
    with running(tmp_path / "studio", synthetic_regions(meeting_examples[0])) as studio:
        job = submit(studio, wav_factory(frames=240000))
        assert job["status"] == "done"
        job_id = job["id"]
        record, metrics = replay_and_append(studio, job_id, replay_adapter_case, replay_provider)
        assert metrics["persistence"] == "committed"
    with running(tmp_path / "studio") as studio:
        route = f"/api/jobs/{job_id}/meeting-intelligence"
        body = get(studio, route)
        assert body["source_state"] == "current"
        assert body["report"] == record.report.model_dump(mode="json")
        assert body["views"]["decisions"]["current"] == ["a-f5"]
        assert body["views"]["decisions"]["history"] == ["a-f4"]
        support = next(f for f in record.report.facts if f.id == "a-f4").evidence[1]
        actual = get(studio, route + f"-region?revision=1&region={support.region_id}")
        assert support.quote in actual["region"]["text"]
        assert actual["source"] == record.report.source.model_dump(mode="json")
        assert request(studio, "POST", f"/api/jobs/{job_id}/meeting-report")[0] == 503


@pytest.mark.parametrize(
    "failure", ["source_edit", "replace_failure", "review_during_run", "missing_response"]
)
def test_replay_failure_preserves_report(
    failure,
    tmp_path,
    wav_factory,
    meeting_examples,
    adapter_case,
    replay_adapter_case,
    replay_provider,
    monkeypatch,
):
    with running(tmp_path / "studio", synthetic_regions(meeting_examples[0])) as studio:
        job = submit(studio, wav_factory(frames=240000))
        assert job["status"] == "done"
        job_id = job["id"]
        _, state = studio
        _, snapshot = _current(state, job_id)
        _, _, _, prior, _ = adapter_case(0, snapshot)
        base = f"/api/jobs/{job_id}"
        route = base + "/meeting-intelligence"
        assert put(studio, route, write_body(prior, snapshot))[0] == 200
        original = get(studio, route)["report"]
        path = state.store.path(job_id, FILENAME)
        committed = path.read_bytes()
        providers = []

        def make_provider(*args, **kwargs):
            provider = replay_provider(*args, **kwargs)
            providers.append(provider)
            return provider

        def during_run(_, payload):
            nonlocal committed
            if payload["batch"] != 1:
                return
            if failure == "source_edit":
                edits = {region.id: region.text for region in snapshot.regions}
                edits[snapshot.regions[0].id] = "متن تازه"
                assert (
                    put(
                        studio,
                        base + "/region-draft",
                        {"revision": 0, "text": "".join(edits.values()), "region_texts": edits},
                    )[0]
                    == 200
                )
            if failure == "review_during_run":
                assert (
                    put(
                        studio,
                        route + "-review",
                        {
                            "expected_revision": 1,
                            "expected_source_fingerprint": snapshot.fingerprint,
                            "acknowledge_uncertainty": True,
                        },
                    )[0]
                    == 200
                )
                committed = path.read_bytes()

        def fail_replace(temporary, target):
            if target == path:
                raise OSError("Injected failure before replacement")
            return replace(temporary, target)

        replace = Path.replace
        with monkeypatch.context() as patch:
            if failure == "replace_failure":
                patch.setattr(Path, "replace", fail_replace)
            error = {
                "source_edit": StudioRequestError,
                "replace_failure": OSError,
                "review_during_run": StudioRequestError,
                "missing_response": LocalInferenceError,
            }[failure]
            with pytest.raises(error):
                replay_and_append(
                    studio,
                    job_id,
                    replay_adapter_case,
                    make_provider,
                    on_completion=during_run,
                    mutate=list.pop if failure == "missing_response" else None,
                )
        metrics = providers[0].metrics
        assert path.read_bytes() == committed
        assert get(studio, route + "?revision=1")["report"] == original
        assert metrics["persistence"] == (
            "not_attempted" if failure == "missing_response" else "failed"
        )
        if failure == "review_during_run":
            assert get(studio, route)["report"]["quality"]["review"]["status"] == "reviewed"
        else:
            assert get(studio, route)["report"]["revision"] == 1
