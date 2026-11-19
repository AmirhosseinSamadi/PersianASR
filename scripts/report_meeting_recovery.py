"""Reproducible frozen-baseline analysis and explicitly automated C1.2C comparisons."""

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

from persianasr.meeting import AnalysisContent, AnalysisInput, verify

ROOT = Path(__file__).resolve().parents[1]
AREA = ROOT / "external-assets/diagnostics/c12c"
NOTES = {
    "short": {
        "missing_decisions": ["r1"],
        "missing_actions": [],
        "false_assignments": [
            "r2: Ali/Friday quoted for report preparation, attached to release wording"
        ],
        "unsupported_deadlines": [
            "r2: Friday is literal but not grounded for predicted release action"
        ],
        "incorrect_evidence": [
            "r2: ID/quote valid; action description belongs to release, not this quote"
        ],
        "root_cause": "Model omission/mismatched evidence; schema permits independent free text.",
    },
    "multi_topic": {
        "missing_decisions": ["r2"],
        "missing_actions": ["r3"],
        "root_cause": "Raw model omits findings; summary does not restore them.",
    },
    "no_decisions": {
        "contradictory_findings": ["r1/r2: ambiguous Persian summary wording requires review"],
        "root_cause": "No structured false decision; free-form prose is not semantically verified.",
    },
    "ambiguous": {
        "missing_actions": ["r1"],
        "root_cause": "Raw model drops task; empty actions vacuously pass null-owner checks.",
    },
    "revised": {
        "contradictory_findings": [
            "r1/r2: revoked Monday decision remains in unqualified decision list"
        ],
        "root_cause": "Both findings survive; pipeline lacks explicit supersession.",
    },
    "asr_errors": {
        "unsupported_prose": [
            "r1/r2: criticism/member-related wording is not established by source"
        ],
        "root_cause": "Model elaborates uncertain ASR; quote checks do not verify paraphrases.",
    },
    "unaligned": {
        "missing_decisions": ["r1"],
        "root_cause": "Explicit decision only in prose; null timing does not justify omission.",
    },
    "long": {
        "missing_decisions": ["r241"],
        "missing_actions": ["r242: intended training task"],
        "false_assignments": ["r242: purchase-stop statement attached to training-task quote"],
        "incorrect_evidence": ["r242: valid quote does not support purchase-stop action wording"],
        "root_cause": (
            "All inputs batched; terminal extraction fails before reduce, not truncation. "
            "Repeated prose and 31 reloads dominate latency."
        ),
    },
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def norm(text):
    text = text.replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ")
    return " ".join(re.findall(r"\w+", text, re.UNICODE))


def predictions(content, kind):
    if content.get("findings"):
        kinds = ("decision", "revision") if kind == "decision" else ("task",)
        return [
            f
            for f in content["findings"]
            if f["kind"] in kinds and f["verification"] == "supported"
        ]
    return content["decisions" if kind == "decision" else "action_items"]


def proxy(case, content, kind):
    expected = case["reference_decisions" if kind == "decision" else "reference_actions"]
    predicted = predictions(content, kind)
    matched, accepted, pairs = set(), set(), []
    for i, p in enumerate(predicted):
        literal = any(norm(p["text"]) in norm(e["quote"]) for e in p["evidence"])
        # Multi-region verbatim extraction also counts; never free paraphrase entailment.
        literal |= norm(p["text"]) == norm("\n".join(e["quote"] for e in p["evidence"]))
        for n, reference in enumerate(expected):
            if (
                n not in matched
                and literal
                and reference["region_id"] in {e["region_id"] for e in p["evidence"]}
            ):
                matched.add(n)
                accepted.add(i)
                pairs.append((p, reference))
                break
    return {
        "tp": len(matched),
        "fp": len(predicted) - len(accepted),
        "fn": len(expected) - len(matched),
    }, pairs


def baseline_native(case_id, baseline):
    cached = AREA / "baseline" / (case_id + "-native-metrics.json")
    if cached.exists():
        result = read(cached)
        for row in result["logs"]:
            data = (AREA / "baseline/native" / row["file"]).read_bytes()
            assert hashlib.sha256(data).hexdigest() == row["sha256"]
        return result
    original = ROOT / "external-assets/diagnostics" / f"{case_id}-37layers-4096ctx.json"
    end = original.stat().st_mtime
    begin = end - baseline["elapsed_seconds"]
    paths = sorted((ROOT / "external-assets/diagnostics/native-logs").glob("*.log"))
    logs = sorted(
        [p for p in paths if begin + 0.2 < p.stat().st_mtime <= end + 0.1],
        key=lambda p: p.stat().st_mtime,
    )
    prompt, generation, tokens, count = 0.0, 0.0, 0, 0
    index = []
    raw_predictions = []
    folder = AREA / "baseline/native"
    folder.mkdir(exist_ok=True)
    for p in logs:
        data = p.read_bytes()
        target = folder / p.name
        if not target.exists():
            target.write_bytes(data)
        else:
            assert target.read_bytes() == data
        index.append({"file": p.name, "sha256": hashlib.sha256(data).hexdigest()})
        for line in data.decode("utf-8", errors="replace").splitlines():
            if "Parsed message: " in line:
                message = json.loads(line.split("Parsed message: ", 1)[1])
                if message.get("role") == "assistant":
                    raw_predictions.append(json.loads(message["content"]))
            m = re.search(r"(?:prompt )?eval time =\s*([\d.]+) ms /\s*(\d+) tokens", line)
            if m and "print_timing" in line:
                if "prompt eval time" in line:
                    prompt += float(m[1]) / 1000
                    count += 1
                else:
                    generation += float(m[1]) / 1000
                    tokens += int(m[2])
    result = {
        "load_seconds": baseline["metrics"]["load_seconds"],
        "prompt_evaluation_seconds": prompt,
        "token_generation_seconds": generation,
        "generated_tokens": tokens,
        "inference_call_count": count,
        "native_log_count": len(logs),
        "logs": index,
        "raw_predictions": raw_predictions,
        "unattributed_seconds": baseline["elapsed_seconds"]
        - baseline["metrics"]["load_seconds"]
        - prompt
        - generation,
        "unavailable_historical_stage_timings": [
            "preparation",
            "consolidation",
            "validation",
            "persistence",
        ],
        "log_selection": "Owned logs closed inside original case interval; hashes frozen here",
    }
    cached.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", default="final-compact-ids")
    args = parser.parse_args()
    cases = read(AREA / "baseline/meeting-evaluation.fa.json")["cases"]
    matrix, comparisons, worksheet = [], [], []
    totals = {
        v: {k: {c: 0 for c in ("tp", "fp", "fn")} for k in ("decision", "action")}
        for v in ("baseline", "candidate")
    }
    attributes = {v: {k: [0, 0] for k in ("owner", "deadline")} for v in totals}
    for case in cases:
        name = case["id"]
        baseline = read(AREA / "baseline" / (name + "-37layers-4096ctx.json"))
        candidate = read(AREA / args.candidate / (name + ".json"))
        assert baseline["source"] == candidate["source"]
        source = AnalysisInput.model_validate_json(json.dumps(baseline["source"]))
        for value in (baseline, candidate):
            assert value["status"] == "completed", value.get("error")
            verify(AnalysisContent.model_validate_json(json.dumps(value["content"])), source)
        row = {
            "case_id": name,
            "source_regions": case["regions"],
            "assessment_author": "Codex agent analysis; not independent human verification",
            "missing_topics": "No semantic topic-span references; citation coverage is separate",
            **{
                k: []
                for k in [
                    "missing_decisions",
                    "missing_actions",
                    "false_decisions",
                    "false_assignments",
                    "unsupported_deadlines",
                    "incorrect_evidence",
                    "contradictory_findings",
                    "unsupported_prose",
                    "truncated_or_incomplete",
                ]
            },
            **NOTES[name],
            "raw_model_vs_pipeline": baseline_native(name, baseline),
        }
        matrix.append(row)
        comparison = {"case_id": name, "identical_inputs": True}
        for label, value in (("baseline", baseline), ("candidate", candidate)):
            c = value["content"]
            stats = {}
            for kind in ("decision", "action"):
                counts, pairs = proxy(case, c, kind)
                stats[kind] = counts
                for key in counts:
                    totals[label][kind][key] += counts[key]
                if kind == "action":
                    for p, r in pairs:
                        for metric, field in (
                            ("owner", "responsible_person"),
                            ("deadline", "due_date"),
                        ):
                            attributes[label][metric][0] += p.get(field) == r[field]
                            attributes[label][metric][1] += 1
            claims = (*c["main_topics"], *c["decisions"], *c["action_items"])
            refs = {
                e["region_id"]
                for claim in (*claims, *c.get("findings", []))
                for e in claim["evidence"]
            }
            stats.update(
                elapsed_seconds=value["elapsed_seconds"],
                metrics=value["metrics"],
                source_citation_regions=len(refs),
                source_region_count=len(case["regions"]),
                citation_ids_and_quotes_valid=True,
                active_decision_count=len(c["decisions"]),
                historical_and_active_decision_facts=len(predictions(c, "decision")),
                findings_count=len(c.get("findings", [])),
            )
            comparison[label] = stats
        comparisons.append(comparison)
        worksheet.append(
            {
                "case_id": name,
                "source": case["regions"],
                "reference_review_status": case["human_review_status"],
                "reference_decisions": case["reference_decisions"],
                "reference_actions": case["reference_actions"],
                "baseline_predictions": baseline["content"],
                "baseline_raw_model_calls": row["raw_model_vs_pipeline"]["raw_predictions"],
                "candidate_predictions": candidate["content"],
                "candidate_raw_classifications": [
                    {"source_slot_map": c.get("source_slot_map"), "raw": c["raw"]}
                    for c in candidate["metrics"]["calls"]
                ],
                "reviewer": None,
                "review_date": None,
                "independent_human_review": "pending",
                "judgments_to_complete": {
                    k: None
                    for k in [
                        "decision_tp",
                        "decision_fp",
                        "decision_fn",
                        "action_tp",
                        "action_fp",
                        "action_fn",
                        "owner_correct",
                        "owner_total",
                        "deadline_correct",
                        "deadline_total",
                        "topic_correct",
                        "topic_total",
                        "fact_correct",
                        "fact_total",
                        "citation_correct",
                        "citation_total",
                        "unsupported_claims",
                        "claim_total",
                        "persian_quality",
                        "modality_preserved",
                        "revised_decisions_correct",
                        "notes",
                    ]
                },
            }
        )
    for label, value in totals.items():
        for counts in value.values():
            counts["precision"] = (
                counts["tp"] / (counts["tp"] + counts["fp"])
                if counts["tp"] + counts["fp"]
                else None
            )
            counts["recall"] = (
                counts["tp"] / (counts["tp"] + counts["fn"])
                if counts["tp"] + counts["fn"]
                else None
            )
        value["attributes_on_matched_actions_including_nulls"] = {
            k: {"correct": v[0], "total": v[1], "accuracy": v[0] / v[1] if v[1] else None}
            for k, v in attributes[label].items()
        }
    summary = {
        "candidate": args.candidate,
        "metric_scope": (
            "AUTOMATED EXTRACTIVE PROXIES, not independent semantic accuracy: "
            "reference region/type + literal wording; historical and active decision facts; "
            "reference annotations unreviewed"
        ),
        "automated_extractive_proxy": totals,
        "cases": comparisons,
        "independent_human_review": "pending",
        "semantic_metrics": {
            k: None
            for k in [
                "decision_precision",
                "decision_recall",
                "action_precision",
                "action_recall",
                "owner_accuracy",
                "deadline_accuracy",
                "topic_coverage",
                "unsupported_claim_rate",
                "semantic_evidence_support",
            ]
        },
        "topic_reference_limit": "reference_topics are case titles, not semantic topic spans",
        "resource_thresholds_unchanged": {
            "vram_max_mib": 3584,
            "system_available_min_bytes": 2147483648,
        },
    }
    for name, value in (
        ("failure-matrix.json", matrix),
        ("comparison.json", summary),
        ("human-review-worksheet.json", worksheet),
    ):
        (AREA / name).write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    columns = [
        "case_id",
        "variant",
        "category",
        "index",
        "claim",
        "region_ids",
        "quotes",
        "owner",
        "deadline",
        "machine_status",
        "reviewer",
        "human_judgment",
        "notes",
    ]
    with (AREA / "human-review-worksheet.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        for case in worksheet:
            for variant in ("baseline_predictions", "candidate_predictions"):
                report = case[variant]
                for category in ("main_topics", "decisions", "action_items", "findings"):
                    for i, claim in enumerate(report.get(category, [])):
                        row = {
                            "case_id": case["case_id"],
                            "variant": variant,
                            "category": category,
                            "index": i,
                            "claim": claim["text"],
                            "region_ids": ";".join(e["region_id"] for e in claim["evidence"]),
                            "quotes": "\n".join(e["quote"] for e in claim["evidence"]),
                            "owner": claim.get("responsible_person"),
                            "deadline": claim.get("due_date"),
                            "machine_status": claim.get("verification", "unverified"),
                        }
                        # Spreadsheet clients must not execute transcript text as formulas.
                        for key, value in row.items():
                            if isinstance(value, str) and value.lstrip().startswith(
                                ("=", "+", "-", "@")
                            ):
                                row[key] = "'" + value
                        writer.writerow(row)
    lines = [
        "# C1.2C baseline failure matrix",
        "",
        "Agent analysis; independent human verification pending.",
        "",
        "| Case | Missing decisions | Missing actions | Cause |",
        "| --- | --- | --- | --- |",
    ]
    for row in matrix:
        lines.append(
            f"| {row['case_id']} | {', '.join(row['missing_decisions']) or 'none found'} "
            f"| {', '.join(row['missing_actions']) or 'none found'} | {row['root_cause']} |"
        )
    (ROOT / "docs/C1_2C_FAILURE_MATRIX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if (AREA / "real-report.json").exists():
        source_history = read(
            ROOT
            / ".test-temp/c12b-real-studio"
            / "1e717152-4824-4705-92c2-afcf88c687b4/meeting-report.v1.json"
        )
        real = {
            "case_id": "real_asr_software_test",
            "independent_human_review": "pending",
            "source_regions": source_history["versions"][-1]["source"]["regions"],
            "baseline_raw_ai": read(AREA / "baseline/first-real-report.json"),
            "baseline_agent_edit_not_gold": read(AREA / "baseline/edited-report.json"),
            "candidate_raw_ai": read(AREA / "real-report.json"),
            "candidate_agent_edit_not_gold": read(AREA / "real-report-agent-edited.json"),
            "investigation_guard": (
                "Earlier candidate listed 'must see' as a task. Final narrow question guard "
                "withholds it; native real-ASR rerun completed without active decisions/actions."
            ),
            "reviewer": None,
            "review_date": None,
            "human_judgments": None,
        }
        for name, key in (
            ("real-report-before-question-guard.json", "candidate_before_question_guard"),
            ("real-report-agent-edit-browser.json", "earlier_browser_agent_edit_not_gold"),
        ):
            if (AREA / name).exists():
                real[key] = read(AREA / name)
        (AREA / "real-human-review.json").write_text(
            json.dumps(real, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(totals, ensure_ascii=True))


if __name__ == "__main__":
    main()
