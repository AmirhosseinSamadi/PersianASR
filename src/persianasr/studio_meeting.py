"""Studio meeting sidecars: atomic revision history, no changes to ASR artifacts."""

import json
from time import monotonic
from uuid import UUID

from persianasr.meeting import (
    AnalysisInput,
    AnalysisRegion,
    MeetingReport,
    ReportHistory,
    ReportRecord,
    analyze,
    digest,
    verify,
)
from persianasr.schemas import TranscriptionResult
from persianasr.studio_storage import StudioRequestError, utc_now
from persianasr.studio_transcript import read_transcript, region_draft
from persianasr.transcript import build_transcript


def prepare(state, identifier):
    job = state.get(identifier)
    if job["status"] != "done":
        raise StudioRequestError(409, "Meeting analysis requires a completed transcript")
    transcript = read_transcript(state, identifier)
    if transcript is None:
        transcript = build_transcript(
            TranscriptionResult.model_validate_json(json.dumps(job["result"]))
        )
        draft = state.draft(identifier)
        if draft.get("text") not in (None, transcript.raw_text):
            raise StudioRequestError(409, "Historical edited draft lacks canonical region evidence")
    else:
        draft = region_draft(state, identifier)
    edits = draft.get("region_texts")
    if edits is None and draft.get("text") not in (None, transcript.raw_text):
        raise StudioRequestError(
            409, "Whole-text edits lack region evidence; save region edits first"
        )
    return AnalysisInput(
        job_id=UUID(identifier),
        transcript_id=transcript.result_id,
        draft_revision=draft["revision"],
        original_fingerprint=digest(transcript.model_dump(mode="json")),
        regions=tuple(
            AnalysisRegion(id=r.id, text=edits[r.id] if edits else r.text, start=r.start, end=r.end)
            for r in transcript.regions
        ),
    )


def history(state, identifier):
    state.get(identifier)
    path = state.store.path(identifier, "meeting-report.v1.json")
    if not path.exists():
        return ReportHistory()
    try:
        value = ReportHistory.model_validate_json(state.store.read(path))
        if any(str(v.source.job_id) != identifier for v in value.versions):
            raise ValueError("Report belongs to another job")
        return value
    except (ValueError, OSError) as exc:
        raise StudioRequestError(409, "Meeting report unreadable; existing file preserved") from exc


def read_report(state, identifier):
    with state.lock:
        saved = history(state, identifier)
        source = prepare(state, identifier)
        report = saved.versions[-1].report if saved.versions else None
        # Editing preserves report_id. Derive generation provenance from immutable
        # history, not from editable synthesis_status or the first unrelated report.
        generated = next(
            (v.report for v in saved.versions if report and v.report.report_id == report.report_id),
            None,
        )
        return {
            "generation_available": state.meeting_service is not None,
            "blocker": "No validated local Persian meeting-analysis provider configured"
            if state.meeting_service is None
            else "گزارش هوش مصنوعی نیازمند بازبینی است؛ فقط متن ذخیره‌شده منبع است.",
            "model": state.meeting_service.config.model_id if state.meeting_service else None,
            "source_fingerprint": source.fingerprint,
            "source_regions": [r.model_dump(mode="json") for r in source.regions],
            "report": report.model_dump(mode="json") if report else None,
            "generation_synthesis_status": generated.synthesis_status if generated else None,
            "generation_revision": generated.revision if generated else None,
            "source_changed": bool(report and report.source_fingerprint != source.fingerprint),
            "version_count": len(saved.versions),
            "analysis": state.meeting_service.status(identifier) if state.meeting_service else None,
        }


def commit(state, identifier, saved, source, report):
    value = ReportHistory(versions=(*saved.versions, ReportRecord(source=source, report=report)))
    state.store.write(
        state.store.path(identifier, "meeting-report.v1.json"), value.model_dump(mode="json")
    )
    return report.model_dump(mode="json")


def generate(state, identifier, *, provider=None, _admitted=False):
    real = provider is not None and not provider.identity.simulated
    if real and not _admitted:
        with state.lock:
            if state.analysis_busy:
                raise StudioRequestError(409, "Meeting analysis is already active")
            state.analysis_busy = True
    try:
        return _generate(state, identifier, provider=provider)
    finally:
        if real and not _admitted:
            with state.lock:
                state.analysis_busy = False


def _generate(state, identifier, *, provider=None):
    from persianasr.studio_intelligence import protect_reviewed

    # HTTP callers cannot select/inject a test provider. Production is fail-closed.
    if provider is None:
        state.get(identifier)
        raise StudioRequestError(
            503, "No validated local Persian meeting-analysis provider configured"
        )
    with state.lock:
        if not provider.identity.simulated and (
            state.active is not None or any(m["loaded"] for m in state.registry.list())
        ):
            raise StudioRequestError(409, "Local analysis requires idle, unloaded ASR resources")
        source, saved = prepare(state, identifier), history(state, identifier)
        intelligence = protect_reviewed(state, identifier)
        if saved.versions and saved.versions[-1].report.review_status == "reviewed":
            raise StudioRequestError(
                409, "Reviewed report is protected; create a separate analysis job"
            )
    try:
        content = analyze(provider, source)
    except Exception as exc:
        from persianasr.meeting_local import LocalInferenceError

        message = (
            str(exc)
            if isinstance(exc, LocalInferenceError)
            else "Meeting provider failed or returned invalid output"
        )
        raise StudioRequestError(502, message) from exc
    with state.lock:
        if (
            protect_reviewed(state, identifier) != intelligence
            or prepare(state, identifier).fingerprint != source.fingerprint
            or history(state, identifier) != saved
        ):
            raise StudioRequestError(409, "Source or report changed during generation; reload")
        now = utc_now()
        report = MeetingReport(
            **content.model_dump(),
            source_job_id=source.job_id,
            source_transcript_id=source.transcript_id,
            source_fingerprint=source.fingerprint,
            source_draft_revision=source.draft_revision,
            generated_at=now,
            updated_at=now,
            provider=provider.identity,
            review_status="unreviewed" if provider.identity.simulated else "needs_review",
            revision=len(saved.versions) + 1,
        )
        tick = monotonic()
        result = commit(state, identifier, saved, source, report)
        if hasattr(provider, "metrics"):
            provider.metrics["persistence_seconds"] = monotonic() - tick
        return result


def update_report(state, identifier, value):
    with state.lock:
        source, saved = prepare(state, identifier), history(state, identifier)
        if not saved.versions:
            raise StudioRequestError(404, "No meeting report to review")
        old = saved.versions[-1].report
        if (
            value.revision != old.revision
            or value.source_fingerprint != source.fingerprint
            or old.source_fingerprint != source.fingerprint
        ):
            raise StudioRequestError(409, "Report or source changed; reload before review")
        verify(value, source)
        data = old.model_dump(mode="json")
        data.update(value.model_dump(mode="json"))
        if value.executive_summary != old.executive_summary:
            data.update(synthesis_status="edited_needs_review", summary_evidence=[])
        elif any(
            getattr(value, field) != getattr(old, field)
            for field in ("main_topics", "decisions", "action_items")
        ):
            data.update(synthesis_status="edited_needs_review")
        data.update(revision=old.revision + 1, updated_at=utc_now())
        report = MeetingReport.model_validate_json(json.dumps(data))
        return commit(state, identifier, saved, source, report)
