"""Meeting analysis contracts and deterministic, region-preserving preparation.

Evidence checks establish reference and quotation integrity, never semantic truth.
"""

import hashlib
import json
from typing import Literal, Protocol
from uuid import UUID, uuid4

from pydantic import Field, model_validator

from persianasr.schemas import Contract


class AnalysisRegion(Contract):
    id: str
    text: str
    start: float | None = None
    end: float | None = None


class AnalysisInput(Contract):
    job_id: UUID
    transcript_id: UUID
    draft_revision: int = Field(ge=0)
    original_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    regions: tuple[AnalysisRegion, ...]

    @model_validator(mode="after")
    def unique(self):
        if len({r.id for r in self.regions}) != len(self.regions):
            raise ValueError("Duplicate source region identity")
        return self

    @property
    def fingerprint(self):
        return digest(self.model_dump(mode="json"))


def digest(value):
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def chunks(source: AnalysisInput, budget: int = 12000):
    """Character budget, not a tokenizer estimate. Oversize regions fail explicitly."""
    if budget < 1:
        raise ValueError("Context character budget must be positive")
    output, current, size = [], [], 0
    for region in source.regions:
        cost = len(json.dumps(region.model_dump(mode="json"), ensure_ascii=False)) + 2
        if cost > budget:
            raise ValueError("One region exceeds context budget; cannot split its identity")
        if current and size + cost > budget:
            output.append(tuple(current))
            current, size = [], 0
        current.append(region)
        size += cost
    if current:
        output.append(tuple(current))
    return tuple(output)


class Evidence(Contract):
    region_id: str
    quote: str = Field(min_length=1, max_length=20000)


class Claim(Contract):
    text: str = Field(min_length=1, max_length=20000)
    evidence: tuple[Evidence, ...] = ()
    support: Literal["referenced", "unsupported"] = "unsupported"

    @model_validator(mode="after")
    def supported(self):
        if (self.support == "referenced") != bool(self.evidence):
            raise ValueError("Referenced claims require evidence; unsupported claims have none")
        return self


class Action(Claim):
    responsible_person: str | None = Field(default=None, min_length=1, max_length=300)
    due_date: str | None = Field(default=None, min_length=1, max_length=300)


class AnalysisContent(Contract):
    executive_summary: str = Field(max_length=50000)
    main_topics: tuple[Claim, ...] = ()
    decisions: tuple[Claim, ...] = ()
    action_items: tuple[Action, ...] = ()
    warnings: tuple[str, ...] = ()


class ProviderIdentity(Contract):
    provider: str
    model: str
    revision: str
    simulated: bool


class AnalysisProvider(Protocol):
    identity: ProviderIdentity
    context_characters: int

    def infer(
        self, source: AnalysisInput, source_chunks: tuple[tuple[AnalysisRegion, ...], ...]
    ) -> str: ...


class MockAnalysisProvider:
    """Test fixture only. No summarization or information extraction is performed."""

    identity = ProviderIdentity(
        provider="deterministic-test", model="mock", revision="1", simulated=True
    )
    context_characters = 12000

    def infer(self, source, source_chunks):
        return AnalysisContent(
            executive_summary="SIMULATED FOUNDATION TEST — no AI summary",
            warnings=("Mock output; no summarization quality acceptance.",),
        ).model_dump_json()


class MeetingReport(AnalysisContent):
    limitations: tuple[str, ...] = (
        "Reference integrity does not establish semantic truth; human review required.",
    )
    schema_version: Literal["persianasr-meeting-report-1.0"] = "persianasr-meeting-report-1.0"
    report_id: UUID = Field(default_factory=uuid4)
    source_job_id: UUID
    source_transcript_id: UUID
    source_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_draft_revision: int = Field(ge=0)
    generated_at: str
    updated_at: str
    processing_status: Literal["completed"] = "completed"
    provider: ProviderIdentity
    revision: int = Field(ge=1)
    review_status: Literal["unreviewed", "needs_review", "edited", "reviewed"] = "unreviewed"


class ReportWrite(AnalysisContent):
    revision: int = Field(ge=1)
    source_fingerprint: str
    review_status: Literal["unreviewed", "needs_review", "edited", "reviewed"] = "edited"


class ReportRecord(Contract):
    source: AnalysisInput
    report: MeetingReport

    @model_validator(mode="after")
    def valid(self):
        verify(self.report, self.source)
        return self


class ReportHistory(Contract):
    schema_version: Literal["persianasr-meeting-history-1.0"] = "persianasr-meeting-history-1.0"
    versions: tuple[ReportRecord, ...] = ()

    @model_validator(mode="after")
    def ordered(self):
        for i, record in enumerate(self.versions, 1):
            if record.report.revision != i:
                raise ValueError("Invalid report revision history")
        return self


def verify(content, source):
    if isinstance(content, MeetingReport) and (
        content.source_job_id != source.job_id
        or content.source_transcript_id != source.transcript_id
        or content.source_fingerprint != source.fingerprint
        or content.source_draft_revision != source.draft_revision
    ):
        raise ValueError("Report source identity mismatch")
    regions = {r.id: r.text for r in source.regions}
    for claim in (*content.main_topics, *content.decisions, *content.action_items):
        for ref in claim.evidence:
            if ref.region_id not in regions or ref.quote not in regions[ref.region_id]:
                raise ValueError("Evidence does not match source region")
        if isinstance(claim, Action):
            for value in (claim.responsible_person, claim.due_date):
                if value is not None and not any(value in e.quote for e in claim.evidence):
                    raise ValueError("Owner/date must be explicit in quoted evidence")
    return content


def analyze(provider, source):
    prepared = (
        ()
        if getattr(provider, "token_budgeted", False)
        else chunks(source, provider.context_characters)
    )
    raw = provider.infer(source, prepared)
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > 2_000_000:
        raise ValueError("Provider output must be bounded JSON text")
    from persianasr.evaluation.inputs import strict_json

    content = AnalysisContent.model_validate_json(json.dumps(strict_json(raw)))
    return verify(content, source)
