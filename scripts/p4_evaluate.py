"""Score the frozen P4 Persian scope with native excerpt selection and exact sources."""

import argparse
import json
import statistics
from pathlib import Path
from threading import Event
from time import monotonic

from persianasr.meeting_assistant import (
    CURRENT,
    LexicalIndex,
    Meeting,
    answer,
    prepare_question,
)
from persianasr.meeting_finding_review import Entry
from persianasr.meeting_intelligence import Fact, Reference, Snapshot, SourceIdentity
from persianasr.meeting_local import LocalInferenceError, RuntimeCleanupError, file_digest
from persianasr.studio_assistant import native_select, pinned_profile

ARTIFACTS = Path("docs/product/p4-assistant")
FIXTURE = ARTIFACTS / "qualification.fa.json"


def build(data):
    rows = list(data["regions"])
    rows[-2:-2] = [
        (
            f"routine-{i}",
            i % 4 + 1,
            f"در نوبت {i + 1} دفتر روزانه با نسخهٔ کاغذی تطبیق داده شد و ثبات بایگانی بررسی شد.",
        )
        for i in range(960)
    ]
    keys, originals, attribution = {}, {}, {}
    tracks = {str(i): {"label": name, "ordinal": i} for i, name in enumerate(data["speakers"], 1)}
    regions = []
    for i, (key, speaker, text) in enumerate(rows):
        identifier = f"r-{i:032x}"
        regions.append({"id": identifier, "start": i * 3, "end": i * 3 + 2.8, "text": text})
        keys[key], originals[identifier] = identifier, text
        attribution[identifier] = (
            {"state": "single", "speakers": [str(speaker)], "origin": "human"}
            if speaker
            else {"state": "overlap", "speakers": ["1", "3"], "origin": "model"}
        )
    snapshot = Snapshot.model_validate_json(
        json.dumps(
            {
                "job_id": "50d27fbc-9b25-47ec-8492-49e885f226a5",
                "transcript_id": "dd3d0db4-5c45-49cd-83e4-d6156a4ef35d",
                "original_fingerprint": "3" * 64,
                "draft_revision": 3,
                "regions": regions,
            }
        )
    )
    ledger = {}
    for row in data["findings"]:
        evidence = Reference(
            region_id=keys[row["region"]], quote=originals[keys[row["region"]]], role="support"
        )
        kwargs = {
            name: {"text": row[name], "evidence": (evidence,)}
            for name in ("owner", "deadline", "condition")
            if name in row
        }
        if "deadline" in kwargs:
            kwargs["deadline"]["normalized"] = None
        relation = row.get("relation")
        fact = Fact.model_validate(
            {
                "id": row["id"],
                "text": row["text"],
                "kind": row["kind"],
                "state": row["state"],
                "evidence": (evidence,),
                "owner": None,
                "deadline": None,
                "condition": None,
                "relations": ({"type": relation[0], "target_id": relation[1]},) if relation else (),
                **kwargs,
            }
        )
        ledger[fact.id] = Entry(fact, "human", 1, 3, 3, row["disposition"])
    binding = {
        "report_revision": 3,
        "speaker_revision": 2,
        "source": SourceIdentity.bind(snapshot).model_dump(mode="json"),
    }
    return Meeting(snapshot, binding, ledger, tracks, attribution), keys, originals


def assessment(case, reply, plan, meeting, keys, originals):
    expected = {keys[r] for r in case["refs"]}
    retrieved = set(plan.retrieved)
    for key in retrieved & meeting.ledger.keys():
        retrieved.update(ref.region_id for ref in meeting.ledger[key].fact.evidence)
    citations = [c for group in reply["groups"] for c in group["citations"]]
    covered = {c["region_id"] for c in citations}
    facts = {group["fact_id"] for group in reply["groups"] if group["fact_id"]}
    kind_ok = reply["kind"] == case["kind"]
    exact = all(c["quote"] in originals.get(c["region_id"], "") for c in citations)
    correct = (
        kind_ok
        and set(case.get("facts", ())) <= facts
        and (not expected or bool(expected & covered))
    )
    critical = []
    for group in reply["groups"]:
        if reply["kind"] != "reviewed":
            continue
        entry = meeting.ledger.get(group["fact_id"])
        if not entry or entry.disposition != "accepted" or entry.fact.state not in CURRENT:
            critical.append("non-effective finding shown as current")
            continue
        fact = entry.fact
        fields = dict(group["fields"])
        for field, attr in (("مسئول", "owner"), ("مهلت", "deadline"), ("شرط", "condition")):
            qualifier = getattr(fact, attr)
            if qualifier and fields.get(field) != qualifier.text:
                critical.append(f"incorrect {attr}")
            if not qualifier and fields.get(field) not in (None, "ثبت نشده"):
                critical.append(f"invented {attr}")
        if group["text"] != fact.text:
            critical.append("modified canonical finding")
    return {
        "correct": correct,
        "complete": correct and expected <= covered,
        "topical_citation_support": exact and bool(expected & covered) if expected else None,
        "all_quotes_exact": exact,
        "quote_count": len(citations),
        "retrieved_refs": len(expected & retrieved),
        "reference_count": len(expected),
        "critical_errors": critical,
        "unexpected_structured_results": sorted(facts - set(case.get("facts", ()))),
        "abstention_correct": (kind_ok and not reply["groups"])
        if case["kind"] in ("clarify", "insufficient")
        else None,
    }


def run(path, native):
    config = pinned_profile() if native else None
    if native and not config:
        raise RuntimeError("The exact previously installed runtime profile is unavailable")
    data = json.loads(FIXTURE.read_bytes())
    meeting, keys, originals = build(data)
    index = LexicalIndex(originals.items())
    prior, attempts = {}, []
    for case in data["questions"]:
        started = monotonic()
        plan = prepare_question(meeting, case["q"], prior.get(case.get("after")), index)
        metrics, selected, status = {}, (), "deterministic"
        if plan.use_model and native:
            try:
                selected = native_select(config, case["q"], plan.candidates, Event(), metrics)
                status = "native"
            except RuntimeCleanupError:
                raise
            except (LocalInferenceError, OSError, ValueError, KeyError) as exc:
                metrics["failure"] = str(exc)
                status = "extractive_fallback"
        reply = answer(plan, selected)
        prior[case["id"]] = reply
        attempts.append(
            {
                "id": case["id"],
                "q": case["q"],
                "expected": case,
                "method": status,
                "metrics": metrics,
                "elapsed_seconds": monotonic() - started,
                "retrieved": plan.retrieved,
                "answer": reply,
                "assessment": assessment(case, reply, plan, meeting, keys, originals),
            }
        )
        print(case["id"], status, attempts[-1]["assessment"]["correct"], flush=True)
    scores = [item["assessment"] for item in attempts]
    ref_total = sum(s["reference_count"] for s in scores)
    native_arms = [row for row in attempts if row["method"] != "deterministic"]
    waits = [row["elapsed_seconds"] for row in native_arms]
    output = {
        "fixture_sha256": file_digest(FIXTURE),
        "scope": len(attempts),
        "regions": len(originals),
        "retrieval": {
            "cutoff": data["cutoff"],
            "expected_source_references": ref_total,
            "retrieved_source_references": sum(s["retrieved_refs"] for s in scores),
            "all_reference_cases": sum(
                s["retrieved_refs"] == s["reference_count"] > 0 for s in scores
            ),
        },
        "answers": {
            "correct": sum(s["correct"] for s in scores),
            "complete": sum(s["complete"] for s in scores),
            "citation_support": sum(s["topical_citation_support"] is True for s in scores),
            "citation_support_cases": sum(
                s["topical_citation_support"] is not None for s in scores
            ),
            "quote_count": sum(s["quote_count"] for s in scores),
            "bad_quote_cases": sum(not s["all_quotes_exact"] for s in scores),
            "correct_abstentions": sum(s["abstention_correct"] is True for s in scores),
            "abstention_cases": sum(s["abstention_correct"] is not None for s in scores),
            "critical": sum(len(s["critical_errors"]) for s in scores),
            "failed_ids": [a["id"] for a in attempts if not a["assessment"]["correct"]],
            "incomplete_ids": [a["id"] for a in attempts if not a["assessment"]["complete"]],
        },
        "native": {
            "attempted": len(waits),
            "succeeded": sum(row["method"] == "native" for row in native_arms),
            "median_seconds": statistics.median(waits) if waits else None,
            "max_seconds": max(waits, default=None),
        },
        "attempts": attempts,
    }
    path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    run(args.receipt, args.native)
