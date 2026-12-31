"""In-memory extraction-to-W1 boundary. The adapter checks provenance, not entailment."""

import json
from typing import Literal
from uuid import UUID

from pydantic import Field, ValidationError

from persianasr.evaluation.inputs import strict_json
from persianasr.meeting import (
    AnalysisContent,
    AnalysisInput,
    MeetingReport,
    ProviderIdentity,
    verify,
    verify_quote,
)
from persianasr.meeting_intelligence import (
    Abstention,
    Fact,
    Facts,
    Generation,
    IntelligenceReport,
    Overview,
    Presentation,
    PresentationWrite,
    Quality,
    Recap,
    Reference,
    RegionId,
    RegionIds,
    Review,
    Snapshot,
    SourceIdentity,
    Topic,
)
from persianasr.meeting_intelligence_history import IntelligenceRecord
from persianasr.schemas import Contract

FailureCode = Literal[
    "malformed_extraction",
    "source_mismatch",
    "incomplete_coverage",
    "invalid_evidence",
    "missing_content",
    "unsupported_mapping",
]


class AdaptationError(ValueError):
    def __init__(self, code: FailureCode, message: str):
        super().__init__(message)
        self.code = code


class RegionOutcome(Contract):
    region_id: RegionId
    facts: Facts
    abstention: Abstention | None


class ExtractionBatch(Contract):
    outcomes: tuple[RegionOutcome, ...] = Field(min_length=1)
    context_region_ids: RegionIds


class EvidenceExtraction(Contract):
    source: SourceIdentity
    batches: tuple[ExtractionBatch, ...] = Field(min_length=1)
    presentation: PresentationWrite

    @classmethod
    def from_json(cls, raw: str | bytes):
        """Parse the internal extraction fixture shape with the existing strict JSON loader."""
        try:
            text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
            return cls.model_validate_json(json.dumps(strict_json(text)))
        except (ValueError, TypeError, RecursionError) as exc:
            raise AdaptationError("malformed_extraction", "Invalid extraction payload") from exc


def _snapshot(source):
    if not isinstance(source, AnalysisInput):
        raise AdaptationError("source_mismatch", "Expected an AnalysisInput snapshot")
    try:
        return Snapshot.model_validate(source.model_dump())
    except ValidationError as exc:
        raise AdaptationError("source_mismatch", "Input is not a valid canonical snapshot") from exc


def _quote(ref, texts):
    try:
        verify_quote(ref, texts)
    except ValueError as exc:
        raise AdaptationError("invalid_evidence", "Evidence does not match the snapshot") from exc


def _ledger(snapshot, batches):
    texts = {region.id: region.text for region in snapshot.regions}
    positions = {region_id: index for index, region_id in enumerate(texts)}
    processed = set()
    facts = {}
    abstentions = []
    for batch in batches:
        owned = {outcome.region_id for outcome in batch.outcomes}
        context = set(batch.context_region_ids)
        if len(owned) != len(batch.outcomes) or processed & owned:
            raise AdaptationError("incomplete_coverage", "Region has repeated ownership")
        if not (owned | context) <= texts.keys():
            raise AdaptationError("source_mismatch", "Batch refers to a foreign source region")
        if context & owned:
            raise AdaptationError("malformed_extraction", "A batch cannot own its context regions")
        authorized = owned | context
        processed.update(owned)
        for outcome in batch.outcomes:
            if outcome.abstention is not None:
                refs = set(outcome.abstention.region_ids)
                if outcome.region_id not in refs or not refs <= authorized:
                    raise AdaptationError("invalid_evidence", "Abstention points outside its scope")
                if outcome.abstention.code == "incomplete_coverage":
                    raise AdaptationError(
                        "incomplete_coverage", "Extraction reports missing coverage"
                    )
                abstentions.append(outcome.abstention)
            for fact in outcome.facts:
                if fact.id in facts:
                    raise AdaptationError("malformed_extraction", "Fact ID occurs more than once")
                if not any(
                    ref.role == "support" and ref.region_id == outcome.region_id
                    for ref in fact.evidence
                ):
                    raise AdaptationError("invalid_evidence", "A fact must cite its owned anchor")
                for ref in fact.evidence:
                    if ref.region_id not in authorized:
                        raise AdaptationError("invalid_evidence", "Citation is outside batch scope")
                    _quote(ref, texts)
                facts[fact.id] = fact
    if processed != texts.keys():
        raise AdaptationError("incomplete_coverage", "A source region has no extraction outcome")
    if not facts and not abstentions:
        raise AdaptationError("missing_content", "No grounded content or uncertainty was supplied")
    return positions, facts, tuple(abstentions)


def _presentation(presentation, facts, ranks, overview):
    references = (
        *overview.context_fact_ids,
        *(identifier for line in presentation.quick_recap for identifier in line.fact_ids),
        *(identifier for topic in presentation.topics for identifier in topic.fact_ids),
    )
    if any(identifier not in facts for identifier in references):
        raise AdaptationError("missing_content", "A report section refers to a missing fact")
    for line in presentation.quick_recap:
        linked = [facts[identifier] for identifier in line.fact_ids]
        composed = "\n".join(
            fact.text
            + (
                "\n" + fact.condition.text
                if fact.condition and fact.condition.text not in fact.text
                else ""
            )
            for fact in linked
        )
        if line.text != composed:
            raise AdaptationError(
                "unsupported_mapping", "Recap cannot be composed from cited facts"
            )
    topics = [
        Topic(id=topic.id, title=topic.title, fact_ids=tuple(sorted(topic.fact_ids, key=ranks.get)))
        for topic in presentation.topics
    ]
    topics.sort(key=lambda topic: (ranks[topic.fact_ids[0]][0], topic.id))
    return Presentation(
        template_id="fa-professional",
        template_version=1,
        quick_recap=presentation.quick_recap,
        topics=tuple(topics),
    )


def assemble_report(
    source: AnalysisInput,
    extraction: EvidenceExtraction,
    *,
    overview: Overview,
    provider: ProviderIdentity,
    report_id: UUID,
    revision: int,
    created_at: str,
    progress=None,
) -> IntelligenceRecord:
    """Validate completed outcomes and assemble one uncommitted generated W1 record."""
    try:
        extraction = EvidenceExtraction.model_validate(extraction)
    except ValidationError as exc:
        raise AdaptationError("malformed_extraction", "Invalid extraction payload") from exc
    snapshot = _snapshot(source)
    binding = SourceIdentity.bind(snapshot)
    if extraction.source != binding:
        raise AdaptationError("source_mismatch", "Extraction belongs to a different snapshot")
    positions, findings, abstentions = _ledger(snapshot, extraction.batches)
    if progress is not None:
        progress(stage="reconciling")

    def evidence_order(ref):
        return positions[ref.region_id], ref.quote, ref.role

    facts = {
        key: fact.model_copy(update={"evidence": tuple(sorted(fact.evidence, key=evidence_order))})
        for key, fact in findings.items()
    }
    ranks = {
        key: (min(positions[ref.region_id] for ref in fact.evidence if ref.role == "support"), key)
        for key, fact in facts.items()
    }
    if progress is not None:
        progress(stage="assembling_report")
    try:
        report = IntelligenceReport(
            schema_version="persianasr-meeting-intelligence-1.0",
            report_id=report_id,
            revision=revision,
            source=binding,
            created_at=created_at,
            updated_at=created_at,
            generation=Generation(mode="evidence_composed", provider=provider),
            overview=overview,
            facts=tuple(facts[key] for key in sorted(facts, key=ranks.get)),
            presentation=_presentation(extraction.presentation, facts, ranks, overview),
            quality=Quality(
                source_coverage="complete",
                abstentions=tuple(
                    sorted(
                        abstentions,
                        key=lambda item: (
                            min(positions[region_id] for region_id in item.region_ids),
                            item.code,
                            item.region_ids,
                        ),
                    )
                ),
                review=Review(
                    status="needs_review", reviewed_at=None, reviewer_label=None, note=None
                ),
            ),
        )
        return IntelligenceRecord(source_snapshot=snapshot, report=report)
    except ValidationError as exc:
        raise AdaptationError(
            "unsupported_mapping", "Extraction violates the W1 report contract"
        ) from exc


def from_legacy(
    source: AnalysisInput,
    content: AnalysisContent,
    *,
    binding: SourceIdentity,
    processed_region_ids: RegionIds,
) -> EvidenceExtraction:
    """Lift a losslessly representable subset of the current AnalysisContent contract.

    Passing a legacy content value requires an explicit coverage receipt and source binding.
    """
    snapshot = _snapshot(source)
    if SourceIdentity.bind(snapshot) != binding:
        raise AdaptationError("source_mismatch", "Legacy extraction belongs to another snapshot")
    try:
        content_type = MeetingReport if isinstance(content, MeetingReport) else AnalysisContent
        content = content_type.model_validate(content)
    except ValidationError as exc:
        raise AdaptationError("malformed_extraction", "Invalid legacy extraction") from exc
    if isinstance(content, MeetingReport):
        reported = SourceIdentity(
            job_id=content.source_job_id,
            transcript_id=content.source_transcript_id,
            draft_revision=content.source_draft_revision,
            fingerprint=content.source_fingerprint,
        )
        if reported != binding:
            raise AdaptationError(
                "source_mismatch", "Legacy report identifies a different snapshot"
            )
        raise AdaptationError(
            "unsupported_mapping", "Persisted legacy report requires a migration policy"
        )
    try:
        verify(content, snapshot)
    except ValueError as exc:
        raise AdaptationError("invalid_evidence", "Invalid legacy evidence or references") from exc

    if content.decisions or content.action_items or content.warnings:
        raise AdaptationError(
            "unsupported_mapping", "Legacy claims or warnings require typed outcomes"
        )
    if content.synthesis_status not in ("extractive", "evidence_composed"):
        raise AdaptationError(
            "unsupported_mapping", "Legacy prose cannot be relabeled as composed evidence"
        )
    owned = {region_id: [] for region_id in processed_region_ids}
    if len(owned) != len(processed_region_ids) or set(owned) != {r.id for r in snapshot.regions}:
        raise AdaptationError(
            "incomplete_coverage", "Legacy extraction needs complete region coverage"
        )
    kinds = {
        "discussion": "discussion",
        "proposal": "proposal",
        "completed": "discussion",
        "no_decision": "discussion",
    }
    claim_ids = {}
    try:
        for item in content.findings:
            if (
                item.kind not in kinds
                or item.verification != "supported"
                or item.superseded_by
                or item.responsible_person is not None
                or item.due_date is not None
            ):
                raise AdaptationError(
                    "unsupported_mapping", "Legacy finding requires typed classification"
                )
            fact = Fact(
                id=item.finding_id,
                kind=kinds[item.kind],
                state=None,
                text=item.text,
                evidence=tuple(
                    Reference(**ref.model_dump(), role="support") for ref in item.evidence
                ),
                condition=None,
                owner=None,
                deadline=None,
                relations=(),
            )
            owned[fact.evidence[0].region_id].append(fact)
            claim_ids.setdefault((item.text, item.evidence), []).append(fact.id)

        def linked_ids(claim):
            ids = claim_ids.get((claim.text, claim.evidence))
            if not ids:
                raise AdaptationError(
                    "unsupported_mapping", "Legacy presentation lacks an exact finding"
                )
            return tuple(ids)

        recap = tuple(
            Recap(text=item.text, fact_ids=linked_ids(item)) for item in content.summary_evidence
        )
        recap_text = [item.text for item in recap]
        if content.executive_summary not in ("\n".join(recap_text), "\n\n".join(recap_text)):
            raise AdaptationError("unsupported_mapping", "Legacy summary has unmatched text")
        topics = tuple(
            Topic(id=f"legacy-topic-{index}", title=item.text, fact_ids=linked_ids(item))
            for index, item in enumerate(content.main_topics, 1)
        )
        return EvidenceExtraction(
            source=binding,
            batches=(
                ExtractionBatch(
                    outcomes=tuple(
                        RegionOutcome(region_id=r.id, facts=tuple(owned[r.id]), abstention=None)
                        for r in snapshot.regions
                    ),
                    context_region_ids=(),
                ),
            ),
            presentation=PresentationWrite(quick_recap=recap, topics=topics),
        )
    except ValidationError as exc:
        raise AdaptationError(
            "unsupported_mapping", "Legacy content cannot be represented in W1"
        ) from exc
