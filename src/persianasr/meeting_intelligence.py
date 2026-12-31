"""Versioned Persian meeting intelligence. Evidence checks establish literal traceability."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, Field, field_validator, model_validator

from persianasr.meeting import (
    AnalysisInput,
    AnalysisRegion,
    Evidence,
    ProviderIdentity,
)
from persianasr.meeting_dates import CalendarDate
from persianasr.schemas import Contract


def nonblank(value: str) -> str:
    if not value.strip():
        raise ValueError("Expected nonblank text")
    return value


def unique(items):
    if len(set(items)) != len(items):
        raise ValueError("Duplicate references")
    return items


def utc(value: str) -> str:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() is None or parsed.utcoffset().total_seconds() != 0:
        raise ValueError("Expected UTC timestamp")
    return value


Text = Annotated[str, Field(min_length=1, max_length=20000), AfterValidator(nonblank)]
Id = Annotated[str, Field(min_length=1, max_length=128), AfterValidator(nonblank)]
RegionId = Annotated[str, Field(pattern=r"^r-[0-9a-f]{32}$")]
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Timestamp = Annotated[
    str,
    Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?(Z|\+00:00)$"),
    AfterValidator(utc),
]
Ids = Annotated[tuple[Id, ...], Field(max_length=4096), AfterValidator(unique)]
NonemptyIds = Annotated[Ids, Field(min_length=1)]
RegionIds = Annotated[tuple[RegionId, ...], AfterValidator(unique)]
Kind = Literal[
    "discussion",
    "proposal",
    "agreement",
    "confirmed_decision",
    "conditional_decision",
    "revised_decision",
    "cancelled_decision",
    "disputed_decision",
    "action_commitment",
    "suggested_action",
    "open_question",
    "risk",
    "blocker",
]
State = Literal[
    "active",
    "pending_condition",
    "superseded",
    "cancelled",
    "disputed",
    "committed",
    "conditional",
    "withdrawn",
    "open",
    "resolved",
]
STATES = {
    "confirmed_decision": {"active", "superseded", "cancelled"},
    "conditional_decision": {"pending_condition", "superseded", "cancelled"},
    "revised_decision": {"active", "pending_condition", "superseded", "cancelled"},
    "cancelled_decision": {"cancelled"},
    "disputed_decision": {"disputed"},
    "action_commitment": {"committed", "conditional", "withdrawn"},
    "open_question": {"open", "resolved"},
}


class SnapshotRegion(AnalysisRegion):
    id: RegionId
    start: float | None = Field(ge=0)
    end: float | None = Field(gt=0)


class Snapshot(AnalysisInput):
    regions: tuple[SnapshotRegion, ...]

    @model_validator(mode="after")
    def intervals(self):
        previous = 0.0
        for region in self.regions:
            if region.start is None and region.end is None:
                continue
            if (
                region.start is None
                or region.end is None
                or not previous <= region.start < region.end
            ):
                raise ValueError("Invalid canonical interval")
            previous = region.end
        return self


class SourceIdentity(Contract):
    job_id: UUID
    transcript_id: UUID
    draft_revision: int = Field(ge=0)
    fingerprint: Digest

    @classmethod
    def bind(cls, source):
        return cls(
            job_id=source.job_id,
            transcript_id=source.transcript_id,
            draft_revision=source.draft_revision,
            fingerprint=source.fingerprint,
        )


class Reference(Evidence):
    region_id: RegionId
    quote: Text
    role: Literal["support", "qualifies", "contradicts", "history", "answer"]


References = Annotated[
    tuple[Reference, ...], Field(min_length=1, max_length=128), AfterValidator(unique)
]


class Qualifier(Contract):
    text: Text
    evidence: References


class Deadline(Qualifier):
    normalized: CalendarDate | None

    @model_validator(mode="after")
    def normalized_matches(self):
        if self.normalized and not self.normalized.matches_deadline(self.text):
            raise ValueError("Normalized deadline requires an explicit matching date and calendar")
        return self


class Relation(Contract):
    type: Literal["supersedes", "cancels", "conflicts_with", "answers"]
    target_id: Id


class Fact(Contract):
    id: Id
    kind: Kind
    state: State | None
    text: Text
    evidence: References
    condition: Qualifier | None
    owner: Qualifier | None
    deadline: Deadline | None
    relations: Annotated[tuple[Relation, ...], Field(max_length=128), AfterValidator(unique)]

    @model_validator(mode="after")
    def typed(self):
        if self.state not in STATES.get(self.kind, {None}):
            raise ValueError("Invalid state for this kind of fact")
        if not any(ref.role == "support" for ref in self.evidence):
            raise ValueError("A fact requires supporting evidence")
        if self.kind != "action_commitment" and (self.owner or self.deadline):
            raise ValueError("Only committed actions carry ownership or deadline fields")
        required = self.kind == "conditional_decision" or self.state in (
            "pending_condition",
            "conditional",
        )
        historical = (
            self.kind == "revised_decision" and self.state in ("superseded", "cancelled")
        ) or self.state == "withdrawn"
        if (required and not self.condition) or (self.condition and not (required or historical)):
            raise ValueError("Condition inconsistent with fact state")
        for field in (self.condition, self.owner, self.deadline):
            if field is None:
                continue
            if any(
                ref not in self.evidence or ref.role not in ("support", "qualifies")
                for ref in field.evidence
            ):
                raise ValueError("Qualifier requires supporting evidence within its parent")
            if field is not self.condition and not any(
                field.text in ref.quote for ref in field.evidence
            ):
                raise ValueError("Owner and due phrase must be literal")
        return self


class OverviewWrite(Contract):
    title: Text | None = None
    meeting_date: CalendarDate | None
    context_fact_ids: Ids


class Overview(OverviewWrite):
    title: Text | None
    duration_seconds: float | None = Field(gt=0)


class Recap(Contract):
    text: Text
    fact_ids: NonemptyIds


class Topic(Contract):
    id: Id
    title: Text
    fact_ids: NonemptyIds


class PresentationWrite(Contract):
    quick_recap: tuple[Recap, ...] = Field(max_length=6)
    topics: tuple[Topic, ...] = Field(max_length=512)


class Presentation(PresentationWrite):
    template_id: Literal["fa-professional"]
    template_version: Literal[1]

    @field_validator("template_version", mode="before")
    @classmethod
    def strict_version(cls, value):
        if type(value) is not int:
            raise ValueError("Template version requires an integer")
        return value


class Generation(Contract):
    mode: Literal["manual", "free_prose", "evidence_composed"]
    provider: ProviderIdentity | None

    @model_validator(mode="after")
    def origin(self):
        if (self.mode == "manual") != (self.provider is None):
            raise ValueError("Provider inconsistent with origin")
        return self


class Abstention(Contract):
    code: Literal[
        "insufficient_evidence",
        "ambiguous_reference",
        "conflicting_source",
        "unreadable_source",
        "incomplete_coverage",
    ]
    region_ids: RegionIds


class Review(Contract):
    status: Literal["unreviewed", "needs_review", "reviewed"]
    reviewed_at: Timestamp | None
    reviewer_label: Text | None
    note: Text | None

    @classmethod
    def pending(cls, *, edited=False):
        return cls(
            status="needs_review" if edited else "unreviewed",
            reviewed_at=None,
            reviewer_label=None,
            note=None,
        )


class Quality(Contract):
    source_coverage: Literal["unknown", "partial", "complete"]
    abstentions: tuple[Abstention, ...] = Field(max_length=4096)
    review: Review


Facts = Annotated[tuple[Fact, ...], Field(max_length=4096)]


class IntelligenceReport(Contract):
    schema_version: Literal["persianasr-meeting-intelligence-1.0"]
    report_id: UUID
    revision: int = Field(ge=1)
    source: SourceIdentity
    created_at: Timestamp
    updated_at: Timestamp
    generation: Generation
    overview: Overview
    facts: Facts
    presentation: Presentation
    quality: Quality

    @model_validator(mode="after")
    def review_fields(self):
        review = self.quality.review
        if datetime.fromisoformat(self.updated_at.replace("Z", "+00:00")) < datetime.fromisoformat(
            self.created_at.replace("Z", "+00:00")
        ):
            raise ValueError("Revision predates creation")
        if review.status == "reviewed":
            if (
                review.reviewed_at != self.updated_at
                or self.quality.source_coverage != "complete"
                or (self.generation.provider and self.generation.provider.simulated)
            ):
                raise ValueError("Invalid reviewed revision")
        elif any(v is not None for v in (review.reviewed_at, review.reviewer_label, review.note)):
            raise ValueError("Review metadata requires explicit review")
        return self


class Preconditions(Contract):
    expected_revision: int = Field(ge=0)
    expected_source_fingerprint: Digest


class IntelligenceWrite(Preconditions):
    overview: OverviewWrite
    facts: Facts
    presentation: PresentationWrite
    assessed_region_ids: RegionIds | None = None
    abstentions: tuple[Abstention, ...] = Field(default=(), max_length=4096)


class ReviewWrite(Preconditions):
    acknowledge_uncertainty: bool
    reviewer_label: Text | None = None
    note: Text | None = None

    @model_validator(mode="after")
    def acknowledged(self):
        if not self.acknowledge_uncertainty:
            raise ValueError("Review requires acknowledgement of remaining uncertainty")
        return self
