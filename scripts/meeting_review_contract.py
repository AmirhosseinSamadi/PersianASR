"""Offline human-review records. Null is unassessed; no inference or generated judgments."""

import hashlib
import json
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

DIMENSIONS = (
    "factual_correctness",
    "topic_coverage",
    "decision_correctness",
    "action_correctness",
    "owner_deadline_correctness",
    "evidence_relevance",
    "completeness",
    "persian_readability",
)
CRITICAL = {
    "fabricated_decision",
    "incorrect_owner",
    "unsupported_deadline",
    "incorrect_deadline",
    "contradictory_conclusion",
}


def content_hash(value):
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def validate_package(package):
    canonical_cases = sorted(package["cases"], key=lambda c: c["case_id"])
    if content_hash(canonical_cases) != package["dataset_sha256"]:
        raise ValueError("Frozen dataset digest mismatch")
    ids = [c["case_id"] for c in package["cases"]]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate package case IDs")
    for case in package["cases"]:
        if case["case_hash"] != content_hash({k: v for k, v in case.items() if k != "case_hash"}):
            raise ValueError("Frozen case digest mismatch")
        sources = {r["id"]: r["text"] for r in case["source"]}
        if len(sources) != len(case["source"]):
            raise ValueError("Duplicate source IDs")
        items = [x for rows in case["report"].values() for x in rows]
        if len({x["id"] for x in items}) != len(items):
            raise ValueError("Duplicate output item IDs")
        for item in items:
            if any(sources.get(e["region_id"]) != e["quote"] for e in item["evidence"]):
                raise ValueError("Evidence/source mismatch")
    return package


class StrictRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Rating(StrictRecord):
    choice: Literal["rated", "cannot_assess"] | None
    score: int | None = Field(ge=1, le=5)
    note: str


class Reference(StrictRecord):
    id: str
    text: str
    source_ids: list[str]
    owner: str | None
    deadline: str | None


class Topic(StrictRecord):
    id: str
    text: str
    source_ids: list[str]
    importance: Literal["essential", "secondary"] | None
    coverage: Literal["yes", "partial", "no", "uncertain"] | None


class Match(StrictRecord):
    item_id: str
    verdict: Literal["correct", "incorrect", "uncertain"] | None
    reference_id: str | None
    owner_correct: bool | None
    deadline_correct: bool | None
    note: str


class ClaimJudgment(StrictRecord):
    id: str
    text: str
    output_ids: list[str]
    source_ids: list[str]
    support: Literal["supported", "unsupported", "uncertain"] | None
    note: str


class ErrorJudgment(StrictRecord):
    id: str
    category: (
        Literal[
            "fabricated_decision",
            "incorrect_owner",
            "unsupported_deadline",
            "incorrect_deadline",
            "contradictory_conclusion",
            "missing_decision",
            "missing_action",
            "unsupported_statement",
            "evidence_mismatch",
            "topic_omission",
            "readability",
            "other",
        ]
        | None
    )
    severity: Literal["critical", "major", "minor"] | None
    description: str
    source_ids: list[str]
    output_ids: list[str]


class CaseReview(StrictRecord):
    case_id: str
    case_hash: str
    status: Literal["pending", "in_progress", "submitted"]
    source_confirmed: bool
    reference_saved_at: AwareDatetime | None
    source_revised_after_reveal: bool
    reference_decisions: list[Reference]
    reference_actions: list[Reference]
    reference_topics: list[Topic]
    ratings: dict[str, Rating]
    decisions: list[Match]
    actions: list[Match]
    claims: list[ClaimJudgment]
    claims_confirmed: bool
    no_claims_reason: str
    errors: list[ErrorJudgment]
    errors_confirmed: bool
    notes: str
    raw_viewed: bool
    reopened_after_raw: bool
    submitted_at: AwareDatetime | None
    resolution_notes: str


class Reviewer(StrictRecord):
    id: Literal["A", "B", "ADJUDICATOR"]
    name: str | None
    independent_of_development: bool | None
    persian_proficient: bool | None


class ReviewRecord(StrictRecord):
    schema_version: Literal[1]
    package_id: str
    dataset_sha256: str
    record_kind: Literal["independent_review", "adjudication"]
    reviewer: Reviewer
    test_only: bool
    exported_at: AwareDatetime | None
    cases: list[CaseReview]


def blank_record(package, reviewer):
    """Only identity/content keys are assigned; every human rating and verdict stays null."""
    cases = []
    for item in package["cases"]:
        cases.append(
            {
                "case_id": item["case_id"],
                "case_hash": item["case_hash"],
                "status": "pending",
                "source_confirmed": False,
                "reference_saved_at": None,
                "source_revised_after_reveal": False,
                "reference_decisions": [],
                "reference_actions": [],
                "reference_topics": [],
                "ratings": {k: {"choice": None, "score": None, "note": ""} for k in DIMENSIONS},
                **{
                    kind: [
                        {
                            "item_id": c["id"],
                            "verdict": None,
                            "reference_id": None,
                            "owner_correct": None,
                            "deadline_correct": None,
                            "note": "",
                        }
                        for c in item["report"][kind]
                    ]
                    for kind in ("decisions", "actions")
                },
                "claims": [],
                "claims_confirmed": False,
                "no_claims_reason": "",
                "errors": [],
                "errors_confirmed": False,
                "notes": "",
                "raw_viewed": False,
                "reopened_after_raw": False,
                "submitted_at": None,
                "resolution_notes": "",
            }
        )
    return {
        "schema_version": 1,
        "package_id": package["package_id"],
        "dataset_sha256": package["dataset_sha256"],
        "record_kind": "adjudication" if reviewer == "ADJUDICATOR" else "independent_review",
        "reviewer": {
            "id": reviewer,
            "name": None,
            "independent_of_development": None,
            "persian_proficient": None,
        },
        "test_only": package.get("test_only", False),
        "exported_at": None,
        "cases": cases,
    }


def validate_record(record, package, *, allow_test=False):
    """Check record/data integrity; never decide semantic truth on the reviewer's behalf."""
    if (record.test_only or package.get("test_only", False)) and not allow_test:
        raise ValueError("Synthetic QA records are not human evaluation responses")
    if record.test_only != package.get("test_only", False):
        raise ValueError("Response and package test-only markers disagree")
    if (
        record.package_id != package["package_id"]
        or record.dataset_sha256 != package["dataset_sha256"]
    ):
        raise ValueError("Response belongs to a different frozen package")
    role = record.reviewer.id
    if (role == "ADJUDICATOR") != (record.record_kind == "adjudication"):
        raise ValueError("Reviewer role and record kind disagree")
    source = {c["case_id"]: c for c in package["cases"]}
    ids = [c.case_id for c in record.cases]
    if len(ids) != len(set(ids)) or set(ids) != set(source):
        raise ValueError("Every package case must appear exactly once")
    for case in record.cases:
        item = source[case.case_id]
        if case.case_hash != item["case_hash"]:
            raise ValueError("Case hash mismatch: " + case.case_id)
        if set(case.ratings) != set(DIMENSIONS):
            raise ValueError("All eight rating dimensions are required")
        regions = {r["id"] for r in item["source"]}
        outputs = {r["id"] for group in item["report"].values() for r in group}
        submitted = case.status == "submitted"
        for refs in (
            case.reference_decisions,
            case.reference_actions,
            case.reference_topics,
            case.claims,
            case.errors,
        ):
            if len({r.id for r in refs}) != len(refs):
                raise ValueError("Duplicate annotation IDs: " + case.case_id)
            for entry in refs:
                if not set(entry.source_ids) <= regions:
                    raise ValueError("Foreign source reference: " + case.case_id)
                if hasattr(entry, "output_ids") and not set(entry.output_ids) <= outputs:
                    raise ValueError("Foreign report item reference: " + case.case_id)
                if submitted and hasattr(entry, "text") and not entry.text.strip():
                    raise ValueError("Empty human annotation: " + case.case_id)
        for group, refs in (
            ("decisions", case.reference_decisions),
            ("actions", case.reference_actions),
        ):
            matches = getattr(case, group)
            expected_ids = {r["id"] for r in item["report"][group]}
            if len(matches) != len(expected_ids) or {m.item_id for m in matches} != expected_ids:
                raise ValueError("Missing or duplicate report item judgment: " + case.case_id)
            ref_ids, used = {r.id for r in refs}, set()
            for match in matches:
                if match.reference_id and match.reference_id not in ref_ids:
                    raise ValueError("Unknown human reference ID: " + case.case_id)
                if match.verdict == "correct":
                    if not match.reference_id or match.reference_id in used:
                        raise ValueError("Correct matches must be one-to-one human references")
                    used.add(match.reference_id)
                    if group == "actions" and (
                        match.owner_correct is not True or match.deadline_correct is not True
                    ):
                        raise ValueError(
                            "Correct action requires correct owner/deadline, including nulls"
                        )
                if submitted and (
                    match.verdict is None
                    or (match.verdict in ("incorrect", "uncertain") and not match.note.strip())
                ):
                    raise ValueError(
                        "Assess every output item and explain incorrect/uncertain items"
                    )
                if submitted and group == "actions":
                    for field, categories in (
                        ("owner_correct", {"incorrect_owner"}),
                        ("deadline_correct", {"incorrect_deadline", "unsupported_deadline"}),
                    ):
                        if getattr(match, field) is False and not any(
                            e.category in categories
                            and match.item_id in e.output_ids
                            and e.severity == "critical"
                            for e in case.errors
                        ):
                            raise ValueError(
                                "Material owner/deadline error needs a critical error entry"
                            )
        if not submitted:
            continue
        if not (record.reviewer.name or "").strip() or (
            record.reviewer.independent_of_development is not True
            or record.reviewer.persian_proficient is not True
        ):
            raise ValueError(
                "Submitted reviews require named Persian-speaking independent reviewer"
            )
        if (
            not case.source_confirmed
            or case.reference_saved_at is None
            or case.submitted_at is None
        ):
            raise ValueError("Source-first confirmation and submission timestamps are required")
        if case.reference_saved_at > case.submitted_at:
            raise ValueError("Source confirmation cannot follow submission")
        if not case.claims_confirmed or (not case.claims and not case.no_claims_reason.strip()):
            raise ValueError("Confirm the complete claim inventory; explain any empty inventory")
        if not case.errors_confirmed:
            raise ValueError("Explicitly confirm the complete error inventory, even when empty")
        for rating in case.ratings.values():
            if rating.choice == "rated" and rating.score is not None:
                continue
            if (
                rating.choice != "cannot_assess"
                or rating.score is not None
                or not rating.note.strip()
            ):
                raise ValueError(
                    "Choose a score or explicitly explain cannot-assess for every dimension"
                )
        for ref in (*case.reference_decisions, *case.reference_actions, *case.reference_topics):
            if not ref.source_ids or not ref.text.strip():
                raise ValueError(
                    "Source references and text required for human reference inventory"
                )
        for topic in case.reference_topics:
            if topic.importance is None or topic.coverage is None:
                raise ValueError("Assess importance and coverage for every reference topic")
        for claim in case.claims:
            if claim.support is None or not claim.output_ids:
                raise ValueError("Assess each atomic claim and identify its output location")
            if claim.support == "supported" and not claim.source_ids:
                raise ValueError("Supported human claim judgment needs source references")
            if claim.support != "supported" and not claim.note.strip():
                raise ValueError("Explain unsupported or uncertain claims")
        normalized_claims = [" ".join(c.text.casefold().split()) for c in case.claims]
        if len(normalized_claims) != len(set(normalized_claims)):
            raise ValueError("Do not count an identical human claim twice")
        for error in case.errors:
            if error.category is None or error.severity is None or not error.description.strip():
                raise ValueError("Complete error category, severity and description")
            if error.category in CRITICAL and error.severity != "critical":
                raise ValueError(
                    "Material decision/owner/deadline/contradiction errors are critical"
                )
            if not error.source_ids and not error.output_ids:
                raise ValueError("Locate each error in the source or report")
        if role == "ADJUDICATOR" and not case.resolution_notes.strip():
            raise ValueError("Adjudication requires a human resolution rationale")
    return record
