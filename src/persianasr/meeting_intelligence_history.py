"""Validate a report against its immutable snapshot and derive the public read views."""

from collections import Counter
from itertools import chain
from typing import Literal

from pydantic import Field, model_validator

from persianasr.meeting import verify_quote
from persianasr.meeting_intelligence import (
    Digest,
    Ids,
    IntelligenceReport,
    RegionId,
    Snapshot,
    SourceIdentity,
    Text,
    unique,
)
from persianasr.schemas import Contract


def _citations(fact, role):
    return {(ref.region_id, ref.quote) for ref in fact.evidence if ref.role == role}


def _check_relations(facts, anchors):
    incoming = Counter()
    for fact in facts.values():
        types = Counter(link.type for link in fact.relations)
        if (
            fact.kind == "revised_decision"
            and types["supersedes"] != 1
            or fact.kind == "cancelled_decision"
            and types["cancels"] != 1
        ):
            raise ValueError("Lifecycle event requires one identified predecessor")
        for link in fact.relations:
            target = facts.get(link.target_id)
            if target is None or target == fact:
                raise ValueError("Unknown or self-referential relation target")
            if link.type == "answers":
                if (
                    target.state != "resolved"
                    or fact.kind == "open_question"
                    or anchors[fact.id] < anchors[target.id]
                    or not _citations(target, "answer") & _citations(fact, "support")
                ):
                    raise ValueError(
                        "Answer requires a resolved question and cited answer evidence"
                    )
            else:
                if anchors[fact.id] <= anchors[target.id]:
                    raise ValueError("Decision relation must point to an earlier event")
                if link.type == "conflicts_with":
                    if (
                        not fact.kind.endswith("_decision")
                        or not target.kind.endswith("_decision")
                        or fact.state == target.state == "active"
                    ):
                        raise ValueError("Incompatible decision conflict")
                else:
                    if target.kind not in (
                        "confirmed_decision",
                        "conditional_decision",
                        "revised_decision",
                    ):
                        raise ValueError("A lifecycle target must be an adopted decision")
                    if link.type == "cancels":
                        valid = fact.kind == "cancelled_decision" and target.state == "cancelled"
                    else:
                        activation = (
                            fact.kind == "confirmed_decision"
                            and target.kind == "conditional_decision"
                        )
                        valid = (
                            fact.kind == "revised_decision" or activation
                        ) and target.state == "superseded"
                    if (
                        not valid
                        or types[link.type] != 1
                        or not _citations(fact, "history") & _citations(target, "support")
                    ):
                        raise ValueError("Lifecycle link lacks compatible predecessor or evidence")
            incoming[target.id, link.type] += 1
    for fact in facts.values():
        if fact.state == "resolved" and not incoming[fact.id, "answers"]:
            raise ValueError("Resolved question requires an answer")
        if fact.state == "superseded" and incoming[fact.id, "supersedes"] != 1:
            raise ValueError("Superseded decision requires one replacement")
        if (
            fact.state == "cancelled"
            and fact.kind != "cancelled_decision"
            and incoming[fact.id, "cancels"] != 1
        ):
            raise ValueError("Cancelled decision requires one cancellation")


class IntelligenceRecord(Contract):
    source_snapshot: Snapshot
    report: IntelligenceReport

    @model_validator(mode="after")
    def grounded(self):
        source, report = self.source_snapshot, self.report
        if report.source != SourceIdentity.bind(source):
            raise ValueError("Report source identity differs from saved snapshot")
        positions = {region.id: idx for idx, region in enumerate(source.regions)}
        texts = {region.id: region.text for region in source.regions}
        duration = report.overview.duration_seconds
        if duration is not None and any(
            r.end is not None and r.end > duration for r in source.regions
        ):
            raise ValueError("Evidence interval exceeds meeting duration")
        for abstention in report.quality.abstentions:
            if not texts.keys() >= set(abstention.region_ids):
                raise ValueError("Unknown abstention region")
        facts = {fact.id: fact for fact in report.facts}
        if len(facts) != len(report.facts):
            raise ValueError("Duplicate fact ID")
        anchors = {}
        for fact in facts.values():
            for ref in fact.evidence:
                verify_quote(ref, texts)

            def evidence_order(ref):
                return positions[ref.region_id], ref.quote, ref.role

            if list(fact.evidence) != sorted(fact.evidence, key=evidence_order):
                raise ValueError("Evidence out of source order")
            anchors[fact.id] = min(
                (positions[ref.region_id], texts[ref.region_id].index(ref.quote))
                for ref in fact.evidence
                if ref.role == "support"
            )

        def fact_order(identifier):
            return anchors[identifier][0], identifier

        if list(facts) != sorted(facts, key=fact_order):
            raise ValueError("Facts out of source order")
        topics = report.presentation.topics
        unique(tuple(topic.id for topic in topics))
        for ids in chain(
            [report.overview.context_fact_ids],
            (item.fact_ids for item in report.presentation.quick_recap),
            (topic.fact_ids for topic in topics),
        ):
            if not facts.keys() >= set(ids):
                raise ValueError("Presentation references a missing fact")
        for topic in topics:
            if list(topic.fact_ids) != sorted(topic.fact_ids, key=fact_order):
                raise ValueError("Topic facts out of source order")
        if list(topics) != sorted(topics, key=lambda t: (anchors[t.fact_ids[0]][0], t.id)):
            raise ValueError("Topics out of source order")
        _check_relations(facts, anchors)
        return self


class IntelligenceHistory(Contract):
    schema_version: Literal["persianasr-meeting-intelligence-history-1.0"]
    versions: tuple[IntelligenceRecord, ...] = Field(max_length=1024)

    @model_validator(mode="after")
    def lineage(self):
        previous = None
        lineages = set()
        meanings = {}
        for revision, record in enumerate(self.versions, 1):
            report = record.report
            if report.revision != revision:
                raise ValueError("Noncontiguous report history")
            if previous and previous.source.job_id != report.source.job_id:
                raise ValueError("Mixed job history")
            if previous and previous.report_id == report.report_id:
                if (
                    previous.source != report.source
                    or previous.created_at != report.created_at
                    or previous.generation != report.generation
                    or previous.overview.duration_seconds != report.overview.duration_seconds
                ):
                    raise ValueError("Immutable report lineage changed")
                if report.quality.review.status == "reviewed":
                    if previous.quality.review.status == "reviewed" or (
                        previous.facts,
                        previous.presentation,
                        previous.overview,
                        previous.quality.source_coverage,
                        previous.quality.abstentions,
                    ) != (
                        report.facts,
                        report.presentation,
                        report.overview,
                        report.quality.source_coverage,
                        report.quality.abstentions,
                    ):
                        raise ValueError("Review requires a separate unchanged saved revision")
                elif report.quality.review.status != "needs_review":
                    raise ValueError("Content edits require re-review")
            else:
                if report.report_id in lineages or (
                    previous and previous.quality.review.status == "reviewed"
                ):
                    raise ValueError("Cannot replace a protected report or reenter an old lineage")
                expected = "unreviewed" if report.generation.mode == "manual" else "needs_review"
                if report.quality.review.status != expected:
                    raise ValueError("Invalid initial review state")
                lineages.add(report.report_id)
                meanings = {}
            for fact in report.facts:
                meaning = (
                    fact.kind,
                    fact.text,
                    fact.condition.text if fact.condition else None,
                    fact.owner.text if fact.owner else None,
                    fact.deadline.text if fact.deadline else None,
                )
                if meanings.setdefault(fact.id, meaning) != meaning:
                    raise ValueError("A changed proposition requires a new fact ID")
            previous = report
        return self


class DecisionViews(Contract):
    current: Ids
    conditional: Ids
    unresolved: Ids
    history: Ids


class ActionViews(Contract):
    current: Ids
    conditional: Ids


class Views(Contract):
    decisions: DecisionViews
    actions: ActionViews
    open_questions: Ids


class EvidenceIndexEntry(Contract):
    number: int = Field(ge=1)
    region_id: RegionId
    quote: Text
    start: float | None = Field(ge=0)
    end: float | None = Field(gt=0)


class IntelligenceRead(Contract):
    report: IntelligenceReport | None
    current_source_fingerprint: Digest | None
    source_state: Literal["current", "stale", "unavailable"] | None
    views: Views | None
    evidence_index: tuple[EvidenceIndexEntry, ...]


def projections(record, *, timed):
    report = record.report
    decisions = {"current": [], "conditional": [], "unresolved": [], "history": []}
    actions = {"current": [], "conditional": []}
    questions = []
    groups = {
        "active": "current",
        "pending_condition": "conditional",
        "disputed": "unresolved",
        "cancelled": "history",
        "superseded": "history",
    }
    for fact in report.facts:
        if fact.kind.endswith("_decision"):
            decisions[groups[fact.state]].append(fact.id)
        elif fact.kind == "action_commitment" and fact.state != "withdrawn":
            actions["conditional" if fact.state == "conditional" else "current"].append(fact.id)
        elif fact.kind == "open_question" and fact.state == "open":
            questions.append(fact.id)
    views = Views(
        decisions=DecisionViews(**{key: tuple(ids) for key, ids in decisions.items()}),
        actions=ActionViews(**{key: tuple(ids) for key, ids in actions.items()}),
        open_questions=tuple(questions),
    )
    appearance = chain(
        report.overview.context_fact_ids,
        *(r.fact_ids for r in report.presentation.quick_recap),
        *(t.fact_ids for t in report.presentation.topics),
        *decisions.values(),
        *actions.values(),
        questions,
        (fact.id for fact in report.facts),
    )
    facts = {f.id: f for f in report.facts}
    regions = {r.id: r for r in record.source_snapshot.regions}
    index = {}
    for identifier in dict.fromkeys(appearance):
        for ref in facts[identifier].evidence:
            key = (ref.region_id, ref.quote)
            if key not in index:
                region = regions[ref.region_id]
                index[key] = EvidenceIndexEntry(
                    number=len(index) + 1,
                    region_id=region.id,
                    quote=ref.quote,
                    start=region.start if timed else None,
                    end=region.end if timed else None,
                )
    return views, tuple(index.values())
