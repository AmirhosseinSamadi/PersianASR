"""Internal W1 generation on the existing Studio inference worker."""

from copy import deepcopy
from dataclasses import dataclass, field
from threading import Event
from uuid import UUID, uuid4

from persianasr.meeting import MeetingReport
from persianasr.meeting_adapter import AdaptationError
from persianasr.meeting_finding_review import Report11
from persianasr.meeting_inference import RESOURCE_FIELDS
from persianasr.meeting_intelligence import (
    IntelligenceReport,
    Overview,
    PresentationWrite,
    Snapshot,
    SourceIdentity,
)
from persianasr.meeting_intelligence_history import IntelligenceRecord
from persianasr.meeting_local import (
    LlamaMeetingProvider,
    LocalInferenceError,
    LocalLLMConfig,
    MemoryFloorError,
    RuntimeCleanupError,
)
from persianasr.studio_intelligence import _commit, _current, history
from persianasr.studio_meeting import history as legacy_history
from persianasr.studio_meeting_service import release_asr, require_analysis_slot
from persianasr.studio_storage import StudioRequestError, utc_now
from persianasr.studio_transcript import region_draft

_COUNTS = ("source_regions", "prepared_batches", "processed_batches", "processed_regions")
_PROGRESS = {"processing_chunks", "validating_evidence", "reconciling", "assembling_report"}


class _Cancelled(Exception):
    pass


class _Rejected(Exception):
    pass


def _check_cancel(cancel):
    if cancel.is_set():
        raise _Cancelled


def _histories(state, identifier):
    saved = history(state, identifier)
    legacy = legacy_history(state, identifier)
    current = saved.versions[-1].report if saved.versions else None
    previous = legacy.versions[-1].report if legacy.versions else None
    if (current and current.quality.review.status == "reviewed") or (
        previous and previous.review_status == "reviewed"
    ):
        raise _Rejected("review_protected")
    if isinstance(current, Report11):
        raise _Rejected("review_protected")
    return saved, (current, previous)


@dataclass(frozen=True)
class _Attempt:
    identifier: str
    snapshot: Snapshot
    source: SourceIdentity
    reports: tuple[IntelligenceReport | None, MeetingReport | None]
    overview: Overview
    revision: int
    report_id: UUID = field(default_factory=uuid4)
    created_at: str = field(default_factory=utc_now)
    cancel: Event = field(default_factory=Event)


class ControlledAnalysisWorker:
    def __init__(self, state, *, allow_replay=False):
        self.state = state
        self._allow_replay = allow_replay
        self._active = None
        self._statuses = {}

    def status(self, identifier):
        with self.state.lock:
            self.state.get(identifier)
            return deepcopy(self._statuses.get(identifier, {"status": "idle"}))

    def start(self, identifier, config: LocalLLMConfig):
        """Explicit internal native admission using the existing pinned runtime checks."""
        if self._allow_replay or not isinstance(config, LocalLLMConfig):
            raise StudioRequestError(409, "Native analysis requires a native Studio session")
        return self._start(identifier, LlamaMeetingProvider(config))

    def start_replay(self, identifier, provider):
        """In-process qualification seam for a deliberately isolated replay session."""
        if not self._allow_replay or not provider.identity.simulated:
            raise StudioRequestError(409, "Replay requires an isolated simulated session")
        return self._start(identifier, provider)

    def _start(self, identifier, provider):
        with self.state.lock:
            require_analysis_slot(self.state)
            transcript, snapshot = _current(self.state, identifier)
            try:
                saved, reports = _histories(self.state, identifier)
            except _Rejected as exc:
                raise StudioRequestError(409, "Reviewed report is protected") from exc
            title = region_draft(self.state, identifier).get("title")
            attempt = _Attempt(
                identifier,
                snapshot,
                SourceIdentity.bind(snapshot),
                reports,
                Overview(
                    title=title if title and title.strip() else None,
                    duration_seconds=transcript.duration_seconds,
                    meeting_date=None,
                    context_fact_ids=(),
                ),
                len(saved.versions) + 1,
            )
            self._active = attempt
            self.state.analysis_busy = True
            queued = {
                "status": "queued",
                "stage": "preparing_source",
                "source": attempt.source.model_dump(mode="json"),
                "simulated": provider.identity.simulated,
            }
            self._statuses[identifier] = queued
            try:
                self.state.pool.submit(self._run, attempt, provider)
            except Exception:
                self._finish(attempt, provider, "failed", error="worker_unavailable")
                return self.status(identifier)
            return deepcopy(queued)

    def _progress(self, attempt, *, stage, **counts):
        with self.state.lock:
            self._statuses[attempt.identifier] = {
                **self._statuses[attempt.identifier],
                "status": "running",
                "stage": stage,
                **{key: counts[key] for key in (*_COUNTS, "batch") if key in counts},
            }

    def _provider_progress(self, attempt, *, stage, **counts):
        if stage in _PROGRESS:
            self._progress(
                attempt,
                stage=stage,
                **{
                    key: value for key, value in counts.items() if type(value) is int and value >= 0
                },
            )

    def _finish(self, attempt, provider, status, *, error=None, retain_slot=False):
        with self.state.lock:
            progress = self._statuses[attempt.identifier]
            progress["status"] = status
            progress["stage"] = "saved" if status == "completed" else status
            for key in (*_COUNTS, "recovery_attempts"):
                value = provider.metrics.get(key)
                if type(value) is int and value >= 0:
                    progress[key] = value
            resources = provider.metrics.get("resources")
            if resources:
                progress["resources"] = [
                    {key: item[key] for key in RESOURCE_FIELDS if key in item} for item in resources
                ]
            if error is None and status == "completed":
                progress["report_revision"] = attempt.revision
            elif error is not None:
                progress["error"] = error
            self._active = None
            self.state.analysis_busy = retain_slot

    def _save(self, attempt, provider, record):
        """Called with the Studio lock held through the final outcome."""
        state, identifier = self.state, attempt.identifier
        try:
            _, snapshot = _current(state, identifier)
        except (StudioRequestError, OSError, ValueError) as exc:
            raise _Rejected("source_changed") from exc
        if SourceIdentity.bind(snapshot) != attempt.source:
            raise _Rejected("source_changed")
        try:
            saved, reports = _histories(state, identifier)
        except StudioRequestError as exc:
            raise _Rejected("report_changed") from exc
        if reports != attempt.reports or len(saved.versions) + 1 != attempt.revision:
            raise _Rejected("report_changed")
        metrics = provider.metrics
        completed_batches = metrics.get("processed_batches")
        if (
            metrics.get("status") != "assembled"
            or metrics.get("conversion") != "succeeded"
            or metrics.get("source") != attempt.source.model_dump(mode="json")
            or metrics.get("source_regions") != len(snapshot.regions)
            or metrics.get("processed_regions") != len(snapshot.regions)
            or type(completed_batches) is not int
            or not 0 < completed_batches <= len(snapshot.regions)
            or metrics.get("prepared_batches") != completed_batches
        ):
            raise _Rejected("incomplete_coverage")
        report = record.report
        if (
            record.source_snapshot != snapshot
            or report.source != attempt.source
            or report.report_id != attempt.report_id
            or report.revision != attempt.revision
            or report.created_at != attempt.created_at
            or report.updated_at != attempt.created_at
            or report.generation.mode != "evidence_composed"
            or report.generation.provider != provider.identity
            or report.overview != attempt.overview
            or report.quality.review.status != "needs_review"
            or report.quality.source_coverage != "complete"
        ):
            raise _Rejected("invalid_report")
        # Revalidate exact quotes, relationships and the current snapshot before the write.
        try:
            IntelligenceRecord(source_snapshot=snapshot, report=report)
        except ValueError as exc:
            raise _Rejected("invalid_report") from exc
        self._progress(attempt, stage="saving_report")
        _check_cancel(attempt.cancel)
        try:
            _commit(state, identifier, saved, snapshot, report)
        except (StudioRequestError, OSError, ValueError) as exc:
            raise _Rejected("persistence_failed") from exc

    def _run(self, attempt, provider):
        try:
            _check_cancel(attempt.cancel)
            self._progress(attempt, stage="releasing_asr")
            try:
                release_asr(self.state)
            except Exception as exc:
                raise _Rejected("asr_release_failed") from exc
            _check_cancel(attempt.cancel)
            provider.cancel = attempt.cancel
            provider.progress = lambda **fields: self._provider_progress(attempt, **fields)
            self._progress(attempt, stage="preparing_source")
            record = provider.infer_canonical(
                attempt.snapshot,
                overview=attempt.overview,
                presentation=PresentationWrite(quick_recap=(), topics=()),
                report_id=attempt.report_id,
                revision=attempt.revision,
                created_at=attempt.created_at,
            )
            self._progress(attempt, stage="checking_persistence")
        except RuntimeCleanupError:
            # A lingering native process must not overlap later ASR or analysis.
            self._finish(
                attempt, provider, "failed", error="runtime_cleanup_failed", retain_slot=True
            )
        except _Cancelled:
            self._finish(attempt, provider, "cancelled")
        except (_Rejected, AdaptationError, LocalInferenceError) as exc:
            if isinstance(exc, _Rejected):
                error = str(exc)
            elif isinstance(exc, AdaptationError):
                error = exc.code
            else:
                error = "ram_floor" if isinstance(exc, MemoryFloorError) else "provider_failed"
            with self.state.lock:
                if attempt.cancel.is_set():
                    self._finish(attempt, provider, "cancelled")
                else:
                    self._finish(attempt, provider, "failed", error=error)
        except BaseException:
            self._finish(attempt, provider, "failed", error="worker_interrupted")
            raise
        else:
            with self.state.lock:
                try:
                    _check_cancel(attempt.cancel)
                    self._save(attempt, provider, record)
                except _Cancelled:
                    self._finish(attempt, provider, "cancelled")
                except _Rejected as exc:
                    self._finish(attempt, provider, "failed", error=str(exc))
                except BaseException:
                    self._finish(attempt, provider, "failed", error="worker_interrupted")
                    raise
                else:
                    self._finish(attempt, provider, "completed")
        finally:
            provider.progress = lambda **fields: None

    def cancel_task(self, identifier):
        with self.state.lock:
            if self._active and self._active.identifier == identifier:
                self._active.cancel.set()
                return {"status": "cancelling"}
            status = self.status(identifier)
            if status["status"] in {"completed", "failed", "cancelled"}:
                return status
            raise StudioRequestError(409, "No controlled analysis for this job")

    def cancel_active(self):
        with self.state.lock:
            if self._active:
                self._active.cancel.set()

    def forget(self, identifier):
        with self.state.lock:
            self._statuses.pop(identifier, None)
