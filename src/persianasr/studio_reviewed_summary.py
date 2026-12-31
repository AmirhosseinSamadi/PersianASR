"""Atomic, versioned derivatives of approved reports. Canonical report storage is read-only here."""

import json
import re
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from persianasr.evaluation.inputs import strict_json
from persianasr.meeting import digest
from persianasr.meeting_finding_review import Report11
from persianasr.meeting_intelligence import Digest, RegionIds, SourceIdentity, Text, Timestamp
from persianasr.meeting_reviewed_summary import (
    MAX_CONTEXT,
    build_plan,
    compose,
    default_context,
    markdown,
)
from persianasr.schemas import Contract
from persianasr.studio_intelligence import _current, history
from persianasr.studio_storage import StudioRequestError, utc_now

FILENAME = "meeting-reviewed-summary.v1.json"
SCHEMA = "persianasr-meeting-reviewed-summary-history-1.0"
QUERY = re.compile(r"(revision|summary)=([1-9][0-9]{0,8})")


class SummaryVersion(Contract):
    revision: int = Field(ge=1)
    report_revision: int = Field(ge=1)
    report_id: UUID
    source: SourceIdentity
    created_at: Timestamp
    template_version: Literal[1]
    document_fingerprint: Digest
    method: Literal["evidence_composed", "native_context_selection"]
    model_id: Text | None
    context_regions: Annotated[RegionIds, Field(max_length=MAX_CONTEXT)]
    review_of: int | None = Field(ge=1)

    @model_validator(mode="after")
    def origin(self):
        if (self.method == "native_context_selection") != (self.model_id is not None):
            raise ValueError("Invalid synthesis provenance")
        return self


class SummaryHistory(Contract):
    schema_version: Literal["persianasr-meeting-reviewed-summary-history-1.0"]
    versions: tuple[SummaryVersion, ...] = Field(max_length=1024)

    @model_validator(mode="after")
    def sequence(self):
        for revision, version in enumerate(self.versions, 1):
            if (
                version.revision != revision
                or version.source.job_id != self.versions[0].source.job_id
            ):
                raise ValueError("Invalid derivative history")
            if (
                revision > 1
                and version.report_revision < self.versions[revision - 2].report_revision
            ):
                raise ValueError("Cannot append a summary to an older report")
            if version.review_of is None:
                continue
            if revision == 1 or version.review_of != revision - 1:
                raise ValueError("Summary confirmation requires the immediately preceding draft")
            draft = self.versions[revision - 2]
            unchanged = draft.model_copy(
                update={
                    "revision": revision,
                    "created_at": version.created_at,
                    "review_of": draft.revision,
                }
            )
            if draft.review_of is not None or unchanged != version:
                raise ValueError("Summary approval must preserve the draft content")
        return self


class SummaryWrite(Contract):
    expected_report_revision: int = Field(ge=1)
    expected_source_fingerprint: Digest
    expected_summary_revision: int = Field(ge=0)
    operation: Literal["generate", "review"]
    acknowledge_review: bool = False


def _saved(state, identifier):
    path = state.store.path(identifier, FILENAME)
    if not path.exists():
        return SummaryHistory(schema_version=SCHEMA, versions=())
    try:
        value = strict_json(state.store.read(path).decode("utf-8"))
        saved = SummaryHistory.model_validate_json(json.dumps(value))
        if not saved.versions or str(saved.versions[0].source.job_id) != identifier:
            raise ValueError("Unexpected job in summary history")
        return saved
    except (OSError, ValueError) as exc:
        raise StudioRequestError(
            409, "Summary history unreadable; existing file preserved"
        ) from exc


def _eligible(record):
    report = record.report
    return isinstance(report, Report11) and report.quality.review.status == "reviewed"


def _freshness(state, identifier, report):
    try:
        _, current = _current(state, identifier)
    except (OSError, ValueError, StudioRequestError):
        return "unavailable"
    return "current" if SourceIdentity.bind(current) == report.source else "stale"


def _check_bound(version, records):
    if version.report_revision > len(records):
        raise StudioRequestError(409, "Summary report revision unavailable")
    record = records[version.report_revision - 1]
    if (
        not _eligible(record)
        or version.report_id != record.report.report_id
        or version.source != record.report.source
    ):
        raise StudioRequestError(409, "Summary source no longer matches its approved report")
    return record


def _document(version, records):
    _check_bound(version, records)
    try:
        document = compose(build_plan(records, version.report_revision), version.context_regions)
    except ValueError as exc:
        raise StudioRequestError(409, "Saved summary has unauthorized source context") from exc
    if digest(document) != version.document_fingerprint:
        raise StudioRequestError(409, "Saved summary document differs from its reviewed content")
    return document


def read(state, identifier, query=""):
    match = QUERY.fullmatch(query) if query else None
    if query and not match:
        raise StudioRequestError(400, "Expected one positive report or summary revision")
    with state.lock:
        records = history(state, identifier).versions
        saved = _saved(state, identifier).versions
        version = None
        revision = len(records)
        if match:
            key, number = match[1], int(match[2])
            if key == "summary":
                if number > len(saved):
                    raise StudioRequestError(404, "No such summary revision")
                version = saved[number - 1]
                _check_bound(version, records)
                revision = version.report_revision
            else:
                revision = number
                if revision > len(records):
                    raise StudioRequestError(404, "No such intelligence revision")
        record = records[revision - 1] if revision else None
        related = [item for item in saved if item.report_revision == revision]
        if version is None and related:
            version = related[-1]
        report = record.report if record else None
        freshness = _freshness(state, identifier, report) if report else "unavailable"
        can_write = bool(
            record
            and revision == len(records)
            and freshness == "current"
            and _eligible(record)
            and (version is None or version == related[-1])
        )
        return {
            "report_revision": revision,
            "source": report.source.model_dump(mode="json") if report else None,
            "source_state": freshness,
            "historical": bool(
                revision != len(records)
                or (version is not None and version != related[-1])
                or (version is not None and freshness != "current")
            ),
            "invalidated": bool(
                not version and any(item.report_revision < revision for item in saved)
            ),
            "can_generate": can_write,
            "can_review": bool(can_write and version and version.review_of is None),
            "latest_summary_revision": len(saved),
            "version": version.model_dump(mode="json") if version else None,
            "versions": [
                {"revision": item.revision, "reviewed": item.review_of is not None}
                for item in reversed(related)
            ],
            "document": _document(version, records) if version else None,
        }


def _preconditions(state, identifier, value):
    records = history(state, identifier).versions
    saved = _saved(state, identifier)
    if (
        not records
        or len(records) != value.expected_report_revision
        or len(saved.versions) != value.expected_summary_revision
        or records[-1].report.source.fingerprint != value.expected_source_fingerprint
        or _freshness(state, identifier, records[-1].report) != "current"
    ):
        raise StudioRequestError(409, "Report, source or summary changed; reopen before saving")
    record = records[-1]
    if not _eligible(record):
        raise StudioRequestError(409, "Approve the current W1.1 report before summarizing")
    return records, saved, record.report


def capture(state, identifier, value):
    """Capture a bounded plan for an explicitly authorized offline qualification job."""
    with state.lock:
        records, _, report = _preconditions(state, identifier, value)
        return build_plan(records, report.revision)


def save(state, identifier, value: SummaryWrite, *, native_context=None, model_id=None):
    with state.lock:
        records, saved, report = _preconditions(state, identifier, value)
        revision = len(saved.versions) + 1
        prior = saved.versions[-1] if saved.versions else None
        if prior:
            _document(prior, records)
        if value.operation == "generate":
            plan = build_plan(records, report.revision)
            selected = default_context(plan) if native_context is None else tuple(native_context)
            if native_context is not None and model_id is None:
                raise ValueError("Native context selection requires model provenance")
            document = compose(plan, selected)
            version = SummaryVersion(
                revision=revision,
                report_revision=report.revision,
                report_id=report.report_id,
                source=report.source,
                created_at=utc_now(),
                template_version=1,
                document_fingerprint=digest(document),
                method="evidence_composed"
                if native_context is None
                else "native_context_selection",
                model_id=model_id,
                context_regions=selected,
                review_of=None,
            )
        else:
            draft = prior
            if (
                not value.acknowledge_review
                or not draft
                or draft.review_of is not None
                or draft.report_revision != report.revision
            ):
                raise StudioRequestError(409, "Confirm the current summary draft before export")
            version = draft.model_copy(
                update={
                    "revision": revision,
                    "created_at": utc_now(),
                    "review_of": draft.revision,
                }
            )
        updated = SummaryHistory(schema_version=SCHEMA, versions=(*saved.versions, version))
        state.store.write(state.store.path(identifier, FILENAME), updated.model_dump(mode="json"))
        return version.model_dump(mode="json")


def export(state, identifier, query):
    match = QUERY.fullmatch(query)
    if not match or match[1] != "summary":
        raise StudioRequestError(400, "Expected a specific reviewed summary revision")
    with state.lock:
        records = history(state, identifier).versions
        versions = _saved(state, identifier).versions
        revision = int(match[2])
        if revision > len(versions):
            raise StudioRequestError(404, "No such summary revision")
        version = versions[revision - 1]
        if version.review_of is None:
            raise StudioRequestError(409, "Review this summary before exporting it")
        report = _check_bound(version, records).report
        historical = (
            version.report_revision != len(records)
            or version != versions[-1]
            or _freshness(state, identifier, report) != "current"
        )
        content = markdown(report, version, _document(version, records), historical=historical)
        if len(content.encode()) > state.store.limits.max_export_bytes:
            raise StudioRequestError(413, "Reviewed summary exceeds the export limit")
        return {"filename": identifier + f"-reviewed-summary-{revision}.md", "text": content}
