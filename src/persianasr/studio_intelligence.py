"""Bounded, revision-checked local storage for canonical intelligence reports."""

import json
import re
import wave
from hashlib import sha256
from uuid import uuid4

from persianasr.evaluation.inputs import strict_json
from persianasr.meeting import verify_quote
from persianasr.meeting_finding_review import (
    HISTORY as FINDING_HISTORY,
)
from persianasr.meeting_finding_review import (
    SCHEMA as FINDING_SCHEMA,
)
from persianasr.meeting_finding_review import (
    Accept,
    Accepted,
    Add,
    Added,
    FindingWrite,
    History11,
    Read11,
    Record11,
    Reject,
    Rejected,
    Replace,
    Replaced,
    Report11,
    finding_ledger,
)
from persianasr.meeting_intelligence import (
    Fact,
    Generation,
    IntelligenceReport,
    IntelligenceWrite,
    Overview,
    Presentation,
    Quality,
    Review,
    ReviewWrite,
    Snapshot,
    SourceIdentity,
)
from persianasr.meeting_intelligence_history import (
    IntelligenceHistory,
    IntelligenceRead,
    IntelligenceRecord,
    projections,
)
from persianasr.studio_meeting import history as legacy_history
from persianasr.studio_meeting import prepare
from persianasr.studio_storage import StudioRequestError, utc_now
from persianasr.studio_transcript import region_draft, require_transcript

FILENAME = "meeting-intelligence.v1.json"
HISTORY = "persianasr-meeting-intelligence-history-1.0"


def history(state, identifier):
    state.get(identifier)
    path = state.store.path(identifier, FILENAME)
    if not path.exists():
        return IntelligenceHistory(schema_version=HISTORY, versions=())
    try:
        data = strict_json(state.store.read(path).decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Expected a report history object")
        contract = (
            History11 if data.get("schema_version") == FINDING_HISTORY else IntelligenceHistory
        )
        saved = contract.model_validate_json(json.dumps(data))
        if not saved.versions or str(saved.versions[0].source_snapshot.job_id) != identifier:
            raise ValueError("Unexpected job or empty persisted history")
        return saved
    except (ValueError, OSError) as exc:
        raise StudioRequestError(
            409, "Intelligence history unreadable; existing file preserved"
        ) from exc


def protect_reviewed(state, identifier):
    """Check the latest revision under the caller's Studio lock."""
    records = history(state, identifier).versions
    if records and records[-1].report.quality.review.status == "reviewed":
        raise StudioRequestError(
            409, "Reviewed report is protected; create a separate analysis job"
        )
    if records and isinstance(records[-1].report, Report11):
        raise StudioRequestError(
            409, "A finding review is in progress; use a separate analysis job"
        )
    return records[-1].report if records else None


def workspace_history(state, identifier):
    with state.lock:
        records = history(state, identifier).versions
        return {
            "revisions": [
                {
                    "revision": record.report.revision,
                    "source_draft_revision": record.report.source.draft_revision,
                    "updated_at": record.report.updated_at,
                    "review_status": record.report.quality.review.status,
                }
                for record in reversed(records)
            ],
        }


def workspace_region(state, identifier, query):
    match = re.fullmatch(r"revision=([1-9][0-9]{0,8})&region=(r-[0-9a-f]{32})", query)
    if match is None:
        raise StudioRequestError(400, "Expected one report revision and canonical region")
    revision, region_id = int(match[1]), match[2]
    with state.lock:
        records = history(state, identifier).versions
        if revision > len(records):
            raise StudioRequestError(404, "No such intelligence revision")
        record = records[revision - 1]
        for region in record.source_snapshot.regions:
            if region.id == region_id:
                return {
                    "source": record.report.source.model_dump(mode="json"),
                    "revision": revision,
                    "region": {"id": region.id, "text": region.text},
                }
        raise StudioRequestError(404, "No such region in this revision")


def _current(state, identifier):
    transcript = require_transcript(state, identifier)
    return transcript, Snapshot.model_validate_json(prepare(state, identifier).model_dump_json())


def _audio_matches(state, identifier, transcript):
    info = state.get(identifier)["result"]["audio"]
    try:
        path = state.store.path(identifier, "input.wav")
        if path.stat().st_size != info["size_bytes"]:
            return False
        with wave.open(str(path), "rb") as wav:
            return (
                wav.getnframes(),
                wav.getframerate(),
                wav.getnchannels(),
                wav.getsampwidth(),
            ) == (
                transcript.frames,
                transcript.sample_rate,
                info["channels"],
                info["sample_width_bytes"],
            )
    except (OSError, EOFError, wave.Error, StudioRequestError):
        return False


def read(state, identifier, query="", *, finding_review=False):
    if query and not re.fullmatch(r"revision=[1-9][0-9]{0,8}", query):
        raise StudioRequestError(400, "Expected a single positive revision")
    with state.lock:
        records = history(state, identifier).versions
        revision = int(query[9:]) if query else len(records)
        if revision > len(records):
            raise StudioRequestError(404, "No such intelligence revision")
        record = records[revision - 1] if revision else None
        try:
            transcript, current = _current(state, identifier)
        except (StudioRequestError, ValueError, OSError):
            transcript, current = None, None
        fingerprint = current.fingerprint if current else None
        freshness, views, evidence = None, None, ()
        if record:
            freshness = (
                "unavailable"
                if not current
                else "current"
                if fingerprint == record.report.source.fingerprint
                else "stale"
            )
            same_original = (
                current
                and current.original_fingerprint == record.source_snapshot.original_fingerprint
            )
            if same_original:
                original = [(r.id, r.start, r.end) for r in transcript.regions]
                saved = [(r.id, r.start, r.end) for r in record.source_snapshot.regions]
                if original != saved or record.report.overview.duration_seconds not in (
                    None,
                    transcript.duration_seconds,
                ):
                    raise StudioRequestError(
                        409, "Saved evidence geometry differs from the original"
                    )
            timed = bool(same_original and _audio_matches(state, identifier, transcript))
            views, evidence = projections(record, timed=timed)
        values = dict(
            report=record.report if record else None,
            current_source_fingerprint=fingerprint,
            source_state=freshness,
            views=views,
            evidence_index=evidence,
        )
        if finding_review or (record and isinstance(record.report, Report11)):
            ledger = finding_ledger(records[:revision])
            return Read11(
                **values, finding_review={key: entry.projection() for key, entry in ledger.items()}
            ).model_dump(mode="json")
        return IntelligenceRead(**values).model_dump(mode="json")


def _commit(state, identifier, saved, snapshot, report):
    path = state.store.path(identifier, FILENAME)
    if isinstance(report, Report11):
        record = Record11(source_snapshot=snapshot, report=report)
        new = History11(schema_version=FINDING_HISTORY, versions=(*saved.versions, record))
        if isinstance(saved, IntelligenceHistory) and saved.versions:
            original = state.store.read(path)
            if IntelligenceHistory.model_validate_json(original) != saved:
                raise StudioRequestError(409, "Original report changed during upgrade")
            backup = state.store.path(
                identifier, f"meeting-intelligence.v1.original-{sha256(original).hexdigest()}.json"
            )
            if not backup.exists():
                state.store.write_bytes(backup, original)
            elif state.store.read(backup) != original:
                raise StudioRequestError(409, "Original report backup does not match")
    else:
        if isinstance(saved, History11):
            raise StudioRequestError(409, "An older writer cannot append to finding review history")
        record = IntelligenceRecord(source_snapshot=snapshot, report=report)
        new = IntelligenceHistory(schema_version=HISTORY, versions=(*saved.versions, record))
    result = report.model_dump(mode="json")
    state.store.write(path, new.model_dump(mode="json"))
    return result


def _preconditions(state, identifier, value):
    saved = history(state, identifier)
    try:
        transcript, snapshot = _current(state, identifier)
    except StudioRequestError as exc:
        raise StudioRequestError(409, "Current canonical source is unavailable") from exc
    old = saved.versions[-1].report if saved.versions else None
    if (
        value.expected_revision != len(saved.versions)
        or value.expected_source_fingerprint != snapshot.fingerprint
        or (old and old.source.fingerprint != snapshot.fingerprint)
    ):
        raise StudioRequestError(409, "Report or source changed; reload before saving")
    return transcript, snapshot, saved, old


def _coverage(snapshot, assessed, fallback="unknown"):
    ids = {r.id for r in snapshot.regions}
    if assessed is None:
        return fallback
    if not ids.issuperset(assessed):
        raise ValueError("Unknown assessed region")
    return "complete" if ids == set(assessed) else "partial"


def _protect_legacy_review(state, identifier):
    legacy = legacy_history(state, identifier)
    if legacy.versions and legacy.versions[-1].report.review_status == "reviewed":
        raise StudioRequestError(409, "Reviewed legacy report requires a separate analysis job")


def save(state, identifier, value: IntelligenceWrite):
    with state.lock:
        transcript, snapshot, saved, old = _preconditions(state, identifier, value)
        if old is None:
            _protect_legacy_review(state, identifier)
        overview_data = value.overview.model_dump()
        if "title" not in value.overview.model_fields_set:
            title = old.overview.title if old else region_draft(state, identifier).get("title")
            overview_data["title"] = title if title and title.strip() else None
        overview = Overview(**overview_data, duration_seconds=transcript.duration_seconds)
        presentation = Presentation(
            **value.presentation.model_dump(), template_id="fa-professional", template_version=1
        )
        coverage = _coverage(snapshot, value.assessed_region_ids)
        migrated = isinstance(old, Report11)
        if (
            old
            and (migrated or old.generation.provider)
            and (
                old.quality.review.status == "reviewed"
                or value.facts != old.facts
                or value.abstentions != old.quality.abstentions
                or presentation != old.presentation
                or overview.context_fact_ids != old.overview.context_fact_ids
            )
        ):
            raise StudioRequestError(409, "Use explicit finding review to change this report")
        if old and (overview, presentation, value.facts, value.abstentions, coverage) == (
            old.overview,
            old.presentation,
            old.facts,
            old.quality.abstentions,
            old.quality.source_coverage,
        ):
            return old.model_dump(mode="json")
        now = utc_now()
        contract = Report11 if migrated else IntelligenceReport
        report = contract(
            schema_version=FINDING_SCHEMA if migrated else "persianasr-meeting-intelligence-1.0",
            report_id=old.report_id if old else uuid4(),
            revision=len(saved.versions) + 1,
            source=SourceIdentity.bind(snapshot),
            created_at=old.created_at if old else now,
            updated_at=now,
            generation=old.generation if old else Generation(mode="manual", provider=None),
            overview=overview,
            facts=value.facts,
            presentation=presentation,
            quality=Quality(
                source_coverage=coverage,
                abstentions=value.abstentions,
                review=Review.pending(edited=old is not None),
            ),
            **({"finding_changes": ()} if migrated else {}),
        )
        return _commit(state, identifier, saved, snapshot, report)


def _apply_operations(old, operations, actor):
    facts = {fact.id: fact for fact in old.facts} if old else {}
    touched = set()
    changes, creations, replacements = [], [], {}
    for operation in operations:
        if not isinstance(operation, Add):
            target = operation.target_fact_id
            if target not in facts or target in touched:
                raise StudioRequestError(409, "Finding is unavailable or targeted twice")
            touched.add(target)
        if isinstance(operation, (Add, Replace)):
            identifier = uuid4().hex
            creations.append((identifier, operation.fact))
            if isinstance(operation, Replace):
                replacements[target] = identifier
                del facts[target]
                changes.append(
                    Replaced(**actor, op="replace", target_fact_id=target, fact_id=identifier)
                )
            else:
                changes.append(Added(**actor, op="add", fact_id=identifier))
        elif isinstance(operation, Reject):
            del facts[target]
            changes.append(
                Rejected(**actor, op="reject", target_fact_id=target, reason=operation.reason)
            )
        elif isinstance(operation, Accept):
            changes.append(Accepted(**actor, op="accept", target_fact_id=target))
    for identifier, new in creations:
        data = new.model_dump()
        for relation in data["relations"]:
            key = relation["target_id"]
            relation["target_id"] = replacements.get(key, key)
        facts[identifier] = Fact(id=identifier, **data)
    return facts, tuple(changes), replacements


def _finding_content(snapshot, old, facts, replacements):
    positions = {region.id: pos for pos, region in enumerate(snapshot.regions)}
    texts = {region.id: region.text for region in snapshot.regions}
    ordered, anchors = {}, {}
    for key, fact in facts.items():
        for ref in fact.evidence:
            verify_quote(ref, texts)
        evidence = tuple(
            sorted(fact.evidence, key=lambda ref: (positions[ref.region_id], ref.quote, ref.role))
        )
        ordered[key] = fact.model_copy(update={"evidence": evidence})
        anchors[key] = min(positions[ref.region_id] for ref in evidence if ref.role == "support")

    def rank(key):
        return anchors[key], key

    def remap(ids):
        mapped = (replacements.get(key, key) for key in ids)
        return tuple(sorted({key for key in mapped if key in ordered}, key=rank))

    presentation = (
        old.presentation
        if old
        else Presentation(
            template_id="fa-professional", template_version=1, quick_recap=(), topics=()
        )
    )
    recap = tuple(
        line for line in presentation.quick_recap if all(key in ordered for key in line.fact_ids)
    )
    topics = [
        topic.model_copy(update={"fact_ids": ids})
        for topic in presentation.topics
        if (ids := remap(topic.fact_ids))
    ]
    topics.sort(key=lambda topic: (anchors[topic.fact_ids[0]], topic.id))
    return (
        tuple(ordered[key] for key in sorted(ordered, key=rank)),
        presentation.model_copy(update={"quick_recap": recap, "topics": tuple(topics)}),
        remap(old.overview.context_fact_ids) if old else (),
    )


def change_findings(state, identifier, value: FindingWrite):
    with state.lock:
        transcript, snapshot, saved, old = _preconditions(state, identifier, value)
        if old is None:
            _protect_legacy_review(state, identifier)
        if (
            old
            and old.quality.review.status == "reviewed"
            and not value.create_revision_from_reviewed
        ):
            raise StudioRequestError(
                409, "Confirm creation of a new draft from the reviewed report"
            )
        ledger = finding_ledger(saved.versions)
        for operation in value.operations:
            if isinstance(operation, Accept):
                entry = ledger.get(operation.target_fact_id)
                if entry is None or entry.disposition != "pending":
                    raise StudioRequestError(409, "Finding is unavailable or already decided")
        now = utc_now()
        actor = {"actor": "human", "at": now, "reviewer_label": value.reviewer_label}
        facts, events, replacements = _apply_operations(old, value.operations, actor)
        facts, presentation, context = _finding_content(snapshot, old, facts, replacements)
        if replacements:
            changed = {fact.id: fact for fact in facts}
            for target, new in replacements.items():
                if changed[new].model_dump(exclude={"id"}) == ledger[target].fact.model_dump(
                    exclude={"id"}
                ):
                    raise StudioRequestError(400, "A replacement must change finding content")
        if old:
            overview = old.overview.model_copy(update={"context_fact_ids": context})
        else:
            title = region_draft(state, identifier).get("title")
            overview = Overview(
                title=title if title and title.strip() else None,
                meeting_date=None,
                context_fact_ids=(),
                duration_seconds=transcript.duration_seconds,
            )
        report = Report11(
            schema_version=FINDING_SCHEMA,
            report_id=old.report_id if old else uuid4(),
            revision=len(saved.versions) + 1,
            source=SourceIdentity.bind(snapshot),
            created_at=old.created_at if old else now,
            updated_at=now,
            generation=old.generation if old else Generation(mode="manual", provider=None),
            overview=overview,
            facts=facts,
            presentation=presentation,
            quality=Quality(
                source_coverage=_coverage(
                    snapshot,
                    value.assessed_region_ids,
                    old.quality.source_coverage if old else "unknown",
                ),
                abstentions=old.quality.abstentions if old else (),
                review=Review.pending(edited=old is not None),
            ),
            finding_changes=events,
        )
        return _commit(state, identifier, saved, snapshot, report)


def review(state, identifier, value: ReviewWrite):
    with state.lock:
        _, snapshot, saved, old = _preconditions(state, identifier, value)
        if not old:
            raise StudioRequestError(404, "No intelligence report to review")
        if (
            old.quality.source_coverage != "complete"
            or old.quality.review.status == "reviewed"
            or (old.generation.provider and old.generation.provider.simulated)
        ):
            raise StudioRequestError(409, "This revision is ineligible for review")
        if isinstance(old, Report11):
            ledger = finding_ledger(saved.versions)
            if any(ledger[fact.id].disposition != "accepted" for fact in old.facts):
                raise StudioRequestError(409, "Accept or reject all pending findings before review")
        elif old.generation.provider:
            raise StudioRequestError(409, "Review generated findings individually before approval")
        now = utc_now()
        confirmed = Review(
            status="reviewed", reviewed_at=now, reviewer_label=value.reviewer_label, note=value.note
        )
        report = old.model_copy(
            update={
                "updated_at": now,
                "revision": old.revision + 1,
                "quality": old.quality.model_copy(update={"review": confirmed}),
                **({"finding_changes": ()} if isinstance(old, Report11) else {}),
            }
        )
        return _commit(state, identifier, saved, snapshot, report)
