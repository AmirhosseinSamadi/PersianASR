"""W1.1 finding provenance and review, separate from the meeting's semantic states."""

from dataclasses import dataclass, replace
from typing import Annotated, Literal

from pydantic import Field, model_validator

from persianasr.meeting_intelligence import (
    Deadline,
    Fact,
    Id,
    IntelligenceReport,
    Kind,
    Preconditions,
    Qualifier,
    References,
    RegionIds,
    Relation,
    State,
    Text,
    Timestamp,
)
from persianasr.meeting_intelligence_history import (
    IntelligenceHistory,
    IntelligenceRead,
    IntelligenceRecord,
)
from persianasr.schemas import Contract

SCHEMA = "persianasr-meeting-intelligence-1.1"
HISTORY = "persianasr-meeting-intelligence-history-1.1"


class HumanFact(Contract):
    kind: Kind
    state: State | None
    text: Text
    evidence: References
    condition: Qualifier | None = None
    owner: Qualifier | None = None
    deadline: Deadline | None = None
    relations: tuple[Relation, ...] = Field(default=(), max_length=128)


class Add(Contract):
    op: Literal["add"]
    fact: HumanFact


class Replace(Contract):
    op: Literal["replace"]
    target_fact_id: Id
    fact: HumanFact


class Accept(Contract):
    op: Literal["accept"]
    target_fact_id: Id


class Reject(Contract):
    op: Literal["reject"]
    target_fact_id: Id
    reason: Text | None = None


Operation = Annotated[Add | Replace | Accept | Reject, Field(discriminator="op")]


class FindingWrite(Preconditions):
    operations: tuple[Operation, ...] = Field(min_length=1, max_length=4096)
    reviewer_label: Text | None = None
    assessed_region_ids: RegionIds | None = None
    create_revision_from_reviewed: bool = False


class Event(Contract):
    actor: Literal["human"]
    at: Timestamp
    reviewer_label: Text | None


class Added(Event):
    op: Literal["add"]
    fact_id: Id


class Replaced(Event):
    op: Literal["replace"]
    target_fact_id: Id
    fact_id: Id


class Accepted(Event):
    op: Literal["accept"]
    target_fact_id: Id


class Rejected(Event):
    op: Literal["reject"]
    target_fact_id: Id
    reason: Text | None


Change = Annotated[Added | Replaced | Accepted | Rejected, Field(discriminator="op")]


class Report11(IntelligenceReport):
    schema_version: Literal["persianasr-meeting-intelligence-1.1"]
    finding_changes: tuple[Change, ...] = Field(max_length=4096)


ReportVersion = Annotated[IntelligenceReport | Report11, Field(discriminator="schema_version")]


class Record11(IntelligenceRecord):
    report: Report11


class History11(Contract):
    schema_version: Literal["persianasr-meeting-intelligence-history-1.1"]
    versions: tuple[IntelligenceRecord | Record11, ...] = Field(min_length=1, max_length=1024)

    @model_validator(mode="after")
    def verified_history(self):
        IntelligenceHistory.lineage(self)
        if not isinstance(self.versions[-1].report, Report11):
            raise ValueError("W1.1 history requires a W1.1 revision")
        finding_ledger(self.versions)
        return self


class FindingStatus(Contract):
    authorship: Literal["machine", "human", "legacy_unknown"]
    disposition: Literal["pending", "accepted", "rejected", "replaced"]
    text: Text
    first_revision: int = Field(ge=1)
    last_change_revision: int = Field(ge=1)
    last_active_revision: int = Field(ge=1)
    original_fact_id: Id | None
    replacement_id: Id | None
    last_event: Change | None


class Read11(IntelligenceRead):
    report: ReportVersion | None
    finding_review: dict[Id, FindingStatus]


@dataclass(frozen=True)
class Entry:
    fact: Fact
    authorship: Literal["machine", "human", "legacy_unknown"]
    first_revision: int
    last_active_revision: int
    last_change_revision: int
    disposition: Literal["pending", "accepted", "rejected", "replaced"] = "pending"
    original_fact_id: str | None = None
    replacement_id: str | None = None
    last_event: Change | None = None

    def projection(self):
        return FindingStatus(
            authorship=self.authorship,
            disposition=self.disposition,
            text=self.fact.text,
            first_revision=self.first_revision,
            last_active_revision=self.last_active_revision,
            last_change_revision=self.last_change_revision,
            original_fact_id=self.original_fact_id,
            replacement_id=self.replacement_id,
            last_event=self.last_event,
        )


def finding_ledger(records):
    """Reconstruct attribution from the saved prefix. Legacy approval supplies no events."""
    previous = None
    active, retired, seen = {}, {}, set()
    entered_v11 = False
    for record in records:
        report = record.report
        rev = report.revision
        first = previous is None or previous.report_id != report.report_id
        facts = {fact.id: fact for fact in report.facts}
        if not isinstance(report, Report11):
            if entered_v11:
                raise ValueError("A W1.0 report cannot follow W1.1")
            if first:
                active, seen = {}, set()
            next_active = {}
            for identifier, fact in facts.items():
                prior = active.get(identifier)
                if prior and prior.fact == fact:
                    next_active[identifier] = replace(prior, last_active_revision=rev)
                    continue
                origin = (
                    "human"
                    if report.generation.mode == "manual"
                    else "machine"
                    if first
                    else "legacy_unknown"
                )
                next_active[identifier] = Entry(fact, origin, rev, rev, rev)
            active = next_active
        else:
            if first and (previous is not None or report.generation.mode != "manual"):
                raise ValueError("W1.1 review must retain the existing lineage")
            entered_v11 = True
            active, newly_retired = _apply_changes(report, active, seen, facts)
            retired.update(newly_retired)
        seen.update(facts)
        previous = report
    return active | retired


def _apply_changes(report, active, seen, facts):
    rev = report.revision
    next_active = dict(active)
    retired, targets, issued = {}, set(), set()
    reviewed = report.quality.review.status == "reviewed"
    if reviewed and report.finding_changes:
        raise ValueError("Final approval requires a separate unchanged revision")
    for event in report.finding_changes:
        if event.at != report.updated_at:
            raise ValueError("Review event timestamp differs from its revision")
        if not isinstance(event, Added):
            target = event.target_fact_id
            if target not in active or target in targets:
                raise ValueError("Review target must be an active fact from the previous revision")
            targets.add(target)
            prior = next_active[target]
            if isinstance(event, Accepted):
                if prior.disposition != "pending":
                    raise ValueError("Finding is already accepted")
                next_active[target] = replace(
                    prior, disposition="accepted", last_change_revision=rev, last_event=event
                )
            else:
                del next_active[target]
                replaced = isinstance(event, Replaced)
                retired[target] = replace(
                    prior,
                    disposition="replaced" if replaced else "rejected",
                    replacement_id=event.fact_id if replaced else None,
                    last_change_revision=rev,
                    last_event=event,
                )
        if isinstance(event, (Added, Replaced)):
            identifier = event.fact_id
            if identifier in seen or identifier in issued or identifier not in facts:
                raise ValueError("Review event requires a new fact identity")
            if isinstance(event, Replaced) and facts[identifier].model_dump(
                exclude={"id"}
            ) == active[event.target_fact_id].fact.model_dump(exclude={"id"}):
                raise ValueError("A replacement must change finding content")
            issued.add(identifier)
            next_active[identifier] = Entry(
                facts[identifier],
                "human",
                rev,
                rev,
                rev,
                original_fact_id=event.target_fact_id if isinstance(event, Replaced) else None,
                last_event=event,
            )
    if {key: entry.fact for key, entry in next_active.items()} != facts:
        raise ValueError("Finding events do not match the saved ledger")
    if reviewed and any(entry.disposition != "accepted" for entry in next_active.values()):
        raise ValueError("Every active finding requires explicit acceptance before approval")
    return (
        {key: replace(entry, last_active_revision=rev) for key, entry in next_active.items()},
        retired,
    )
